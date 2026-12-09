"""Project Precision, the angler V0.2: the body dressed (clothes, skin, eyes, brows, lashes, hair).

    python -I tools/angler_factory/outfit.py tools/angler_factory/specs/angler_v02.json OUT_DIR [--size 2048]

Body from the body spec (body.py, the accepted V0.1), every item fitted by clothes.py, outer layers pushed clear of
the inner ones, the body's faces under the clothes removed (each garment's delete_verts, as MakeHuman does), pictures
painted by textures.py. Writes OUT_DIR/<id>.glb (meshes Body, Eyes, Brows, Lashes, Hair, Shirt, Trousers, Vest,
Boots, Hat on the game's 65-joint skeleton), <id>.json, textures/*.png (what the glb holds), outfit_report.json.
"""
import argparse
import io
import json
import os
import sys

import numpy as np
from PIL import Image
from scipy.spatial import cKDTree

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import body as bd  # noqa: E402
import clothes as cl  # noqa: E402
import textures as tx  # noqa: E402


def lbs(ctx, P, W):
    """Positions in the skeleton's rest (T-pose) for vertices with weights W over the MPFB bones."""
    M = np.stack([ctx["G"][k] for k in ctx["names"]])
    return np.einsum("vb,bij,vj->vi", W, M, np.c_[P, np.ones(len(P))])[:, :3]


def vertex_normals(P, tv):
    N = np.zeros_like(P)
    fn = np.cross(P[tv[:, 1]] - P[tv[:, 0]], P[tv[:, 2]] - P[tv[:, 0]])
    for c in range(3):
        np.add.at(N, tv[:, c], fn)
    return N / np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-12)


def push_clear(outer, inner, gap, reach=0.03, smooth=6, used=None):
    """Moves the outer layer's vertices out along the inner layer's normals until they are at least gap outside it
    (only where the inner layer is within reach), then spreads the displacement over the outer mesh's edges."""
    Pi, Ni = inner["P"], inner["N"]
    tree = cKDTree(Pi)
    d, j = tree.query(outer["P"])
    depth = np.einsum("ij,ij->i", outer["P"] - Pi[j], Ni[j])
    need = np.where((d < reach) & (depth < gap), gap - depth, 0.0)
    if used is not None:
        need[~used] = 0.0          # vertices of the source file no kept face uses (e.g. the jacket's own jeans)
    disp = need[:, None] * Ni[j]
    # spread: neighbours average (keeps the outer surface smooth); never less than what each vertex itself needed
    nb = outer["neighbours"]
    for _ in range(smooth):
        avg = np.array([disp[n].mean(0) if len(n) else disp[i] for i, n in enumerate(nb)])
        mag = np.linalg.norm(disp, axis=1)
        disp = np.where((np.linalg.norm(avg, axis=1) > mag)[:, None], avg, disp)
    outer["P"] = outer["P"] + disp
    return float(need.max() * 1000), int((need > 0).sum())


def open_edge(faces, P):
    """Vertices on the open edges of these polygons (hems, cuffs, collars, armholes); vertices at one place are
    welded first (the source meshes split some at seams, which are no edges)."""
    _, weld = np.unique(np.round(P / 1e-5).astype(np.int64), axis=0, return_inverse=True)
    weld = weld.ravel()
    cnt = {}
    for f in faces:
        f = weld[np.asarray(f)]
        for i in range(len(f)):
            a, b = int(f[i]), int(f[(i + 1) % len(f)])
            if a != b:
                e = (min(a, b), max(a, b))
                cnt[e] = cnt.get(e, 0) + 1
    bw = np.zeros(weld.max() + 1, bool)
    for e, c in cnt.items():
        if c == 1:
            bw[list(e)] = True
    return bw[weld]


def hide_under(inner, outer, reach=0.05, inside=-0.0005, margin=0.03, lip=0.002, mine=None, poke_mm=12.0, skin=None, sink=0.0):
    """The inner surface under the outer layer: vertices within reach, behind it, whose nearest outer points are not
    on its open edge. Those farther than margin from the outer layer's open edge are never seen: their faces go (as
    MakeHuman's delete_verts does for the skin; marked in inner["hidden"], removed by the caller after all pairs). The
    rest (near a cuff, a hem, an armhole) are skinned like the layer over them, so the two move together and the inner
    one stays inside."""
    ofaces = [outer["faces"][i] for i in outer["keep"]]
    used_o = np.unique(np.concatenate([np.asarray(f) for f in ofaces]))
    edge = open_edge(ofaces, outer["P"])
    Po, No = outer["P"][used_o], outer["N"][used_o]
    ifaces = [inner["faces"][i] for i in inner["keep"]]
    used_i = np.unique(np.concatenate([np.asarray(f) for f in ifaces]))
    Pi = inner["P"][used_i]
    # cloth holds coincident double layers (a lining, a collar's band) facing opposite ways: turn each outer normal
    # away from the surface under it
    # (away from the skin when given: hair poking out through a hat would otherwise turn the hat's normals inwards)
    ref = Pi if skin is None else skin
    _, jn = cKDTree(ref).query(Po)
    No = No * np.where(np.einsum("ij,ij->i", No, Po - ref[jn]) >= 0, 1.0, -1.0)[:, None]
    d, j = cKDTree(Po).query(Pi, k=3)
    depth = np.einsum("vkc,vkc->vk", Pi[:, None, :] - Po[j], No[j]).mean(1)
    under = (d[:, 0] < reach) & (depth < lip)      # up to lip outside: the skin at a cuff's or collar's very rim
    if mine is not None:
        under &= mine[used_i]                       # only where this layer is the nearest one over the point
    covered = under & (depth < inside) & ~edge[used_o[j]].any(1)
    de, _ = cKDTree(outer["P"][edge]).query(Pi)
    # poking through already in the modelled pose (hair through a hat's crown): just outside the outer surface, away
    # from its edges -> never meant to be seen either
    poke = (d[:, 0] < reach) & (depth >= lip) & (depth < poke_mm / 1000) & ~edge[used_o[j]].any(1)
    if mine is not None:
        poke &= mine[used_i]
    poke &= de > margin
    sunk = 0
    if sink > 0:
        # covered vertices lying just under the outer surface are set deeper (a trouser leg hugging a boot's shaft
        # would otherwise slip out where the two are skinned a little differently)
        nrm = No[j].mean(1)
        nrm /= np.maximum(np.linalg.norm(nrm, axis=1, keepdims=True), 1e-9)
        sel = under & (depth > -sink)
        inner["P"][used_i[sel]] -= (depth[sel] + sink)[:, None] * nrm[sel]
        sunk = int(sel.sum())
    hidden = np.zeros(len(inner["P"]), bool)
    hidden[used_i[(covered | poke) & (de > margin)]] = True
    w = 1.0 / np.maximum(d, 1e-6) ** 2
    w /= w.sum(1, keepdims=True)
    Wf = np.einsum("vk,vkb->vb", w, outer["W"][used_o[j]])
    fol = used_i[under]                 # at an armhole's or a cuff's lip too: the lip carries what is under it
    inner["W"][fol] = Wf[under]
    inner["hidden"] = inner.get("hidden", np.zeros(len(inner["P"]), bool)) | hidden
    ed = inner.get("edge_dist", np.full(len(inner["P"]), np.inf))
    mine_i = (d[:, 0] < reach) & (mine[used_i] if mine is not None else True)   # only the edge of the layer over it
    ed[used_i[mine_i]] = np.minimum(ed[used_i[mine_i]], de[mine_i])
    inner["edge_dist"] = ed
    return {"under_vertices": int(under.sum()), "covered_vertices": int(covered.sum()), "poking_vertices": int(poke.sum()), "sunk_vertices": sunk,
            "hidden_vertices": int(hidden.sum())}


def tuck_under(inner, outer, skinP, skinN, clear=0.005):
    """Loose strands (hair cards) that stand out through a hat: each vertex is drawn back towards its nearest scalp
    point until it lies clear under the hat (where the line from that scalp point through the vertex meets the hat).
    Strands whose line misses the hat (below the brim) stay as they are. Returns how many moved and the largest move (mm)."""
    tri = np.array([t for i in outer["keep"] for t in fan(outer["faces"][i])], np.int64)
    A, B, C = (outer["P"][tri[:, k]] for k in range(3))
    used = np.unique(np.concatenate([np.asarray(inner["faces"][i]) for i in inner["keep"]]))
    P = inner["P"][used]
    _, js = cKDTree(skinP).query(P)
    s = skinP[js]
    # the ray runs from the nearest scalp point through the strand's vertex (a slanted card crosses the hat beside
    # the scalp point's normal); a vertex at the scalp itself uses the normal
    off = P - s
    h = np.linalg.norm(off, axis=1)
    n = np.where((h > 1e-4)[:, None], off / np.maximum(h, 1e-9)[:, None], skinN[js])
    near = cKDTree(outer["P"][np.unique(tri)]).query(P)[0] < 0.06
    H = np.full(len(P), np.inf)
    e1, e2 = B - A, C - A
    for k in np.where(near)[0]:            # Moller-Trumbore
        pv = np.cross(n[k], e2)
        det = np.einsum("ij,ij->i", e1, pv)
        ok = np.abs(det) > 1e-12
        inv = np.where(ok, 1.0 / np.where(ok, det, 1.0), 0.0)
        tv = s[k] - A
        u = np.einsum("ij,ij->i", tv, pv) * inv
        qv = np.cross(tv, e1)
        v = (qv @ n[k]) * inv
        t = np.einsum("ij,ij->i", e2, qv) * inv
        hit = ok & (u >= 0) & (v >= 0) & (u + v <= 1) & (t > 0)
        if hit.any():
            H[k] = t[hit].min()
    target = np.maximum(H - clear, 0.001)
    move = np.where(np.isfinite(H) & (h > target), h - target, 0.0)
    inner["P"][used] = P - move[:, None] * n
    return {"tucked_vertices": int((move > 0).sum()), "max_tuck_mm": round(float(move.max() * 1000), 1)}


def fan(f):
    return [(f[0], f[k], f[k + 1]) for k in range(1, len(f) - 1)]


def remap(W, names, mapping):
    """Moves the weights of some bones onto others (a sleeve's cuff does not bend with the hand, a collar does not
    turn with the head): mapping {bone prefix: target or [target, share moved]}, the side suffix (_l/_r) kept when
    the target has none."""
    W = W.copy()
    idx = {n: k for k, n in enumerate(names)}
    for k, n in enumerate(names):
        base, side = (n[:-2], n[-2:]) if n.endswith(("_l", "_r")) else (n, "")
        for pre, tgt in mapping.items():
            if base == pre or base.startswith(pre + "_"):
                tgt, share = (tgt, 1.0) if isinstance(tgt, str) else tgt
                t = tgt if tgt in idx else tgt + side
                moved = W[:, k] * share
                W[:, idx[t]] += moved
                W[:, k] -= moved
                break
    return W


def smooth_cut_edge(g, before_keep, iterations=12):
    """A cut along whole faces leaves a stair-stepped edge: slide the new edge's vertices towards the middle of their
    two neighbours along the edge (the source file's own hems and openings stay where they are)."""
    old_edge = open_edge([g["faces"][i] for i in before_keep], g["P"])
    faces = [g["faces"][i] for i in g["keep"]]
    edge = open_edge(faces, g["P"]) & ~old_edge
    cnt = {}
    for f in faces:
        for k in range(len(f)):
            a, b = f[k], f[(k + 1) % len(f)]
            e = (min(a, b), max(a, b))
            cnt[e] = cnt.get(e, 0) + 1
    nb = {}
    for (a, b), c in cnt.items():
        if c == 1 and edge[a] and edge[b]:
            nb.setdefault(a, []).append(b)
            nb.setdefault(b, []).append(a)
    ids = np.array([v for v, n in nb.items() if len(n) == 2], np.int64)
    g["cut_edge"] = edge
    if not len(ids):
        return 0
    pairs = np.array([nb[v] for v in ids])
    P = g["P"].copy()
    for _ in range(iterations):
        P[ids] = 0.5 * P[ids] + 0.25 * (P[pairs[:, 0]] + P[pairs[:, 1]])
    g["P"] = P
    return int(len(ids))


def smooth_garment_weights(g, iterations, factor=0.5):
    """Laplacian smoothing of a garment's weights over its own surface, with the copies a seam splits welded (the
    crotch seam joins the two legs' pieces: one-sided weights there tore the seam apart when the thighs moved)."""
    _, weld = np.unique(np.round(g["P"] / 1e-5).astype(np.int64), axis=0, return_inverse=True)
    weld = weld.ravel()
    n = weld.max() + 1
    Ww = np.zeros((n, g["W"].shape[1]))
    np.add.at(Ww, weld, g["W"])
    Ww /= np.maximum(np.bincount(weld, minlength=n), 1)[:, None]
    nb = [set() for _ in range(n)]
    for i in g["keep"]:
        f = weld[np.asarray(g["faces"][i])]
        for k in range(len(f)):
            a, b = int(f[k]), int(f[(k + 1) % len(f)])
            if a != b:
                nb[a].add(b)
                nb[b].add(a)
    nb = [np.array(sorted(x), np.int64) for x in nb]
    for _ in range(iterations):
        avg = np.array([Ww[x].mean(0) if len(x) else Ww[i] for i, x in enumerate(nb)])
        Ww = (1 - factor) * Ww + factor * avg
    g["W"] = Ww[weld]


def neighbours(faces, n):
    nb = [set() for _ in range(n)]
    for f in faces:
        for i in range(len(f)):
            nb[f[i]].add(f[(i + 1) % len(f)])
            nb[f[(i + 1) % len(f)]].add(f[i])
    return [np.array(sorted(s), np.int64) for s in nb]


def m_per_uv(P, VT, tv, tt):
    a3 = 0.5 * np.linalg.norm(np.cross(P[tv[:, 1]] - P[tv[:, 0]], P[tv[:, 2]] - P[tv[:, 0]]), axis=1)
    u = VT[tt]
    a2 = 0.5 * np.abs((u[:, 1, 0] - u[:, 0, 0]) * (u[:, 2, 1] - u[:, 0, 1]) - (u[:, 2, 0] - u[:, 0, 0]) * (u[:, 1, 1] - u[:, 0, 1]))
    ok = a2 > 1e-9
    return float(np.median(np.sqrt(a3[ok] / a2[ok])))


def png(arr):
    b = io.BytesIO()
    Image.fromarray(arr).save(b, "PNG", optimize=True)
    return b.getvalue()


def paint(item, g, ctx, assets, size, out_tex):
    """The item's pictures: returns (albedo RGB(A) uint8, normal RGB uint8 or None)."""
    m = item["material"]
    alb = m["albedo"]
    tv, tt = tx.triangles([g["faces"][i] for i in g["keep"]], [g["fuv"][i] for i in g["keep"]])
    VT = g["VT"]
    normal = None
    if alb["kind"] == "file":
        im = Image.open(os.path.join(assets, alb["path"]))
        im = im.convert("RGBA" if m.get("alpha") else "RGB")
        rgb = np.asarray(im)
    else:
        mpu = m_per_uv(g["P"], VT, tv, tt)
        m_per_px = mpu / size
        attrs = np.c_[g["T_pose"], g["part"][:, None].astype(np.float32)]
        amap, mask = tx.rasterize(size, VT, tv, tt, attrs)
        if alb["kind"] == "flannel":
            part = np.rint(amap[..., 3]).astype(int)
            jp = ctx["jpos"]
            arm = 0.5 * (jp["upperarm_l"] + jp["hand_l"])
            col = tx.flannel(size, amap[..., :3], part, mask, alb, m_per_px, torso_z=float(jp["spine_02"][2]),
                             arm_yz=(float(arm[1]), float(arm[2])))
        elif alb["kind"] == "canvas":
            col = tx.canvas(size, mask, alb, m_per_px)
        elif alb["kind"] == "tint":
            col = tx.tint(os.path.join(assets, alb["path"]), alb["colour"], size)
        else:
            raise SystemExit("unknown albedo kind " + alb["kind"])
        if m.get("ao"):
            ao = tx.ao_map(os.path.join(assets, m["ao"]), size)
            col = col * (0.45 + 0.55 * ao[..., None])
        col = tx.dilate(col.astype(np.float32), mask)
        rgb = tx.to_srgb8(col)
        g["m_per_uv"] = round(mpu, 4)
    if m.get("normal"):
        nim = Image.open(os.path.join(assets, m["normal"])).convert("RGB")
        if nim.size[0] > size:
            nim = nim.resize((size, size), Image.LANCZOS)
        normal = np.asarray(nim)
    Image.fromarray(rgb).save(os.path.join(out_tex, item["id"] + "_a.png"))
    if normal is not None:
        Image.fromarray(normal).save(os.path.join(out_tex, item["id"] + "_n.png"))
    return rgb, normal


def build(spec_path, out_dir, size):
    spec = json.load(open(spec_path, encoding="utf-8"))
    body_spec = json.load(open(os.path.join(os.path.dirname(spec_path), spec["body_spec"]), encoding="utf-8"))
    assets = cl.DEFAULT_ASSETS
    ctx = bd.make_body(body_spec, bd.DEFAULT_SRC)
    V, nbody, Wb = ctx["V"], ctx["nbody"], ctx["W"]
    out_tex = os.path.join(out_dir, "textures")
    os.makedirs(out_tex, exist_ok=True)
    report = {"id": spec["id"], "items": {}}

    # fit every item
    garments = {}
    for item in spec["items"]:
        g = cl.load_garment(assets, item["source"])
        P = cl.fit(g, V)
        keep = list(range(len(g["faces"])))
        if "components" in item:
            lab = cl.components(g["faces"], len(P))
            keep = [i for i in keep if lab[g["faces"][i][0]] in item["components"]]
        W = cl.skin_weights_at(P, V, Wb, nbody)
        cut_from = None
        if "cut" in item:              # by the skin's own weights (before any reweight below)
            cols = [k for k, nm in enumerate(ctx["names"]) if nm.startswith(tuple(item["cut"]["bones"]))]
            share = W[:, cols].sum(1)
            cut_from = keep
            keep = [i for i in keep if share[g["faces"][i]].mean() <= item["cut"]["above"]]
        if "reweight" in item:
            W = remap(W, ctx["names"], item["reweight"])
        g.update(P=P, W=W, keep=keep)
        if cut_from is not None:
            report.setdefault("cut_edge_smoothed", {})[item["id"]] = smooth_cut_edge(g, cut_from)
            P = g["P"]
        tv, _ = tx.triangles([g["faces"][i] for i in keep], [g["fuv"][i] for i in keep])
        g["N"] = vertex_normals(P, tv)
        g["neighbours"] = neighbours([g["faces"][i] for i in keep], len(P))
        garments[item["id"]] = g

    # layers: each outer layer clear of everything under it (the body first: cuffs and collars stand off the skin
    # that stays visible), then skinned like the surface right under it, so the layers bend together
    order = spec.get("layers", {}).get("order", [])
    gap = spec.get("layers", {}).get("gap_mm", 2.0) / 1000
    body_faces = [f for f in ctx["faces"] if max(f) < nbody]
    btv, _ = tx.triangles(body_faces, body_faces)
    under = {"Body": {"P": V[:nbody], "N": vertex_normals(V[:nbody], btv), "W": Wb, "Pf": V[:nbody], "I": btv}}

    def weights_under(P):
        """The weight field of the surface right under each point (the nearest of the layers beneath)."""
        best_d = np.full(len(P), np.inf)
        W = np.zeros((len(P), Wb.shape[1]))
        for u in under.values():
            cand = cl.candidates(u["I"], u["Pf"], P, k=8)
            tri, bary = cl.partner(P, u["Pf"], u["I"], cand)
            q = np.einsum("vk,vkc->vc", bary, u["Pf"][u["I"][tri]])
            d = np.linalg.norm(P - q, axis=1)
            b = np.clip(bary, 0, None)
            b /= np.maximum(b.sum(1, keepdims=True), 1e-12)
            Wu = np.einsum("vk,vkb->vb", b, u["Wfull"][u["I"][tri]] if "Wfull" in u else u["W"][u["I"][tri]])
            better = d < best_d
            W[better] = Wu[better]
            best_d[better] = d[better]
        return W / np.maximum(W.sum(1, keepdims=True), 1e-12)

    def used_of(g):
        u = np.zeros(len(g["P"]), bool)
        u[[v for i in g["keep"] for v in g["faces"][i]]] = True
        return u

    for gid in order:
        outer = garments[gid]
        ou = used_of(outer)
        gap_v = gap
        item_l = next(it for it in spec["items"] if it["id"] == gid)
        if "cut_edge" in outer and "cut_edge_gap_mm" in item_l:
            # a cut armhole's rim stands farther off what is under it (the sleeve moves under it with the arm)
            de, _ = cKDTree(outer["P"][outer["cut_edge"]]).query(outer["P"])
            gap_v = gap + (item_l["cut_edge_gap_mm"] / 1000 - gap) * np.clip(1 - de / 0.04, 0, 1)
        for inner_id, inner in under.items():
            mx, n = push_clear(outer, inner, gap_v, used=ou)
            report.setdefault("layers", []).append({"outer": gid, "inner": inner_id, "pushed_vertices": n,
                                                     "max_push_mm": round(mx, 2)})
        outer["W"] = weights_under(outer["P"])
        item = next(it for it in spec["items"] if it["id"] == gid)
        if "reweight" in item:
            outer["W"] = remap(outer["W"], ctx["names"], item["reweight"])
        if item.get("smooth_weights"):
            smooth_garment_weights(outer, item["smooth_weights"])
        tv, _ = tx.triangles([outer["faces"][i] for i in outer["keep"]], [outer["fuv"][i] for i in outer["keep"]])
        outer["N"] = vertex_normals(outer["P"], tv)
        under[gid] = {"P": outer["P"][ou], "N": outer["N"][ou], "W": outer["W"][ou],
                      "Pf": outer["P"], "Wfull": outer["W"], "I": tv}

    # T-pose positions and body parts (for patterns that follow the grain)
    arm_cols = {1: [k for k, nm in enumerate(ctx["names"]) if nm.endswith("_l") and nm.startswith(("upperarm", "lowerarm", "hand"))],
                2: [k for k, nm in enumerate(ctx["names"]) if nm.endswith("_r") and nm.startswith(("upperarm", "lowerarm", "hand"))]}
    for g in garments.values():
        g["T_pose"] = lbs(ctx, g["P"], g["W"])
        part = np.zeros(len(g["P"]), int)
        for p, cols in arm_cols.items():
            part[g["W"][:, cols].sum(1) > 0.5] = p
        g["part"] = part

    # the body minus what the clothes hide
    deleted = set()
    for item in spec["items"]:
        if item["source"] in spec.get("delete_body_under", []):
            deleted.update(garments[item["id"]]["delete"].tolist())
    dele = np.zeros(len(V), bool)
    dele[list(deleted)] = True
    # MakeHuman's lists were made for the whole outfit (the suit's own collar sits higher than this shirt's): skin
    # within the keep band of a worn garment's open edge stays, and the hiding below decides about it
    band = spec.get("keep_band", {}).get("Body", 0.0)
    if band > 0:
        rims = []
        for item in spec["items"]:
            if item["id"] in spec.get("keep_band_rims_of", []):
                g = garments[item["id"]]
                e = open_edge([g["faces"][i] for i in g["keep"]], g["P"])
                rims.append(g["P"][e])
        rim_d, _ = cKDTree(np.concatenate(rims)).query(V[:nbody])
        kept_back = dele[:nbody] & (rim_d < band)
        dele[:nbody] &= ~kept_back
        report["delete_verts_kept_at_rims"] = int(kept_back.sum())
    keep_body = [i for i, f in enumerate(ctx["faces"]) if max(f) < nbody and not dele[f].any()]
    P_body = V[:nbody] if ctx["bind_modelled"] else ctx["posed"]
    body_g = {"P": V[:nbody], "faces": ctx["faces"], "keep": keep_body, "W": Wb.copy()}
    allg = dict(garments, Body=body_g)
    # each inner point follows only the layer nearest to it (the skin at the back of the neck lies within reach of
    # the hat's brim and the collar, the wrist of the trousers' hip: it must go with the collar and the cuff)
    def near(g_out, P):
        used = np.unique(np.concatenate([np.asarray(g_out["faces"][i]) for i in g_out["keep"]]))
        return cKDTree(g_out["P"][used]).query(P)[0]
    for pair in spec.get("tuck", []):
        a, b = pair.split(">")
        report.setdefault("tucked", {})[pair] = tuck_under(allg[a], allg[b], under["Body"]["P"], under["Body"]["N"])
    nearest = {}
    for inner_id in {i for i, _ in spec.get("hide", [])}:
        outs = [o for i, o in spec.get("hide", []) if i == inner_id]
        D = np.stack([near(allg[o], allg[inner_id]["P"]) for o in outs])
        nearest[inner_id] = (outs, D.argmin(0))
    for inner_id, outer_id in spec.get("hide", []):
        outs, arg = nearest[inner_id]
        r = hide_under(allg[inner_id], allg[outer_id], mine=arg == outs.index(outer_id),
                       reach=spec.get("hide_reach", {}).get(outer_id, 0.05),
                       margin=spec.get("hide_margin", {}).get(f"{inner_id}>{outer_id}", 0.03),
                       skin=None if inner_id == "Body" else body_g["P"],
                       sink=spec.get("sink", {}).get(f"{inner_id}>{outer_id}", 0.0))
        report.setdefault("hidden", []).append(dict(inner=inner_id, outer=outer_id, **r))
    # the faces go only now, after every pair has been weighed (a shirt hidden under the vest still decides how the
    # skin under it moves)
    for gid, g in allg.items():
        if "hidden" in g:
            n0 = len(g["keep"])
            # a face with any hidden corner goes (the ring at the border too), except on loose cards (hair), where
            # one card reaches from under the hat to the nape: those go only when wholly hidden
            whole = gid in spec.get("hide_whole_faces_only", [])
            # and never a face with a corner within band of an outer layer's open edge (skin at a cuff, a collar or a
            # brim: one ring of faces more would open a hole one sees into)
            band = spec.get("keep_band", {}).get(gid, 0.0)
            near_rim = g["edge_dist"] < band
            g["keep"] = [i for i in g["keep"]
                         if not ((g["hidden"][g["faces"][i]].all() if whole else g["hidden"][g["faces"][i]].any())
                                 and not near_rim[g["faces"][i]].any())]
            report.setdefault("faces_hidden", {})[gid] = n0 - len(g["keep"])
    keep_body = body_g["keep"]
    meshes = [bd.skinned_mesh(ctx, keep_body, P_body, body_g["W"], "Body", 0)]
    skin = spec["skin"]
    images = []
    skin_png = open(os.path.join(assets, skin["albedo"]), "rb").read()
    open(os.path.join(out_tex, "Body_a.png"), "wb").write(skin_png)
    images.append((skin_png, "image/png"))
    materials = [{"name": "skin", "pbrMetallicRoughness": {"baseColorTexture": {"index": 0}, "metallicFactor": 0,
                                                            "roughnessFactor": skin["roughness"]}}]
    report["body"] = {"faces_kept": len(keep_body), "vertices_deleted": int(dele[:nbody].sum())}

    for item in spec["items"]:
        g = garments[item["id"]]
        rgb, normal = paint(item, g, ctx, assets, size, out_tex)
        mat = {"name": item["id"].lower(), "pbrMetallicRoughness": {"baseColorTexture": {"index": len(images)},
                                                                     "metallicFactor": 0,
                                                                     "roughnessFactor": item["material"].get("roughness", 0.8)}}
        images.append((png(rgb), "image/png"))
        if normal is not None:
            mat["normalTexture"] = {"index": len(images)}
            images.append((png(normal), "image/png"))
        if item["material"].get("alpha") == "mask":
            mat["alphaMode"] = "MASK"
            mat["alphaCutoff"] = 0.5
            mat["doubleSided"] = True
        materials.append(mat)
        mesh = bd.skinned_mesh(ctx, g["keep"], g["P"], g["W"], item["id"], len(materials) - 1,
                               faces=g["faces"], fuv=g["fuv"], VT=g["VT"])
        meshes.append(mesh)
        report["items"][item["id"]] = {"source": item["source"], "vertices": mesh["vertices"],
                                       "triangles": int(len(mesh["T"])), "m_per_uv": g.get("m_per_uv")}
    path = os.path.join(out_dir, spec["id"] + ".glb")
    bd.write_glb(path, spec, ctx, meshes, materials, images)
    tgt, jpos = ctx["tgt"], ctx["jpos"]
    info = {"id": spec["id"], "sex": "M", "generator": spec["generator"], "generator_version": spec["generator_version"],
            "pelvis_scale": round(float(jpos["pelvis"][1] / tgt["pelvis"]["pos"][1]), 4),
            "meshes": [m["name"] for m in meshes],
            "materials": {m["name"]: {"alpha": m.get("alphaMode") == "MASK"} for m in materials}}
    json.dump(info, open(os.path.join(out_dir, spec["id"] + ".json"), "w"), indent=1)
    report["triangles"] = int(sum(len(m["T"]) for m in meshes))
    report["glb_bytes"] = os.path.getsize(path)
    json.dump(report, open(os.path.join(out_dir, "outfit_report.json"), "w"), indent=1)
    return report


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("spec")
    ap.add_argument("out")
    ap.add_argument("--size", type=int, default=2048)
    a = ap.parse_args()
    r = build(a.spec, a.out, a.size)
    print(json.dumps(r, indent=1))


if __name__ == "__main__":
    main()

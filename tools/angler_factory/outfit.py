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


def hide_under(inner, outer, reach=0.05, inside=-0.0005, margin=0.03, lip=0.002, mine=None, poke_mm=12.0, skin=None, sink=0.0,
               surface=False, gap_factor=0.0, follow=None):
    """The inner surface under the outer layer: vertices within reach, behind it, whose nearest outer points are not
    on its open edge. Those farther than margin from the outer layer's open edge are never seen: their faces go (as
    MakeHuman's delete_verts does for the skin; marked in inner["hidden"], removed by the caller after all pairs). The
    rest (near a cuff, a hem, an armhole) are skinned like the layer over them, so the two move together and the inner
    one stays inside. follow (near, far, m): only points within near of the outer layer take its weights wholly,
    fading to their own at far (the skin over the collar's fold, up the back of the head, lies behind the collar's
    plane within reach but is not under the cloth)."""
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
    # where the outer layer stands off (a vest's front panels hanging off the chest) one looks in under its edge
    # farther: the margin grows with the gap between the layers
    hidden[used_i[(covered | poke) & (de > margin + gap_factor * np.maximum(-depth, 0))]] = True
    w = 1.0 / np.maximum(d, 1e-6) ** 2
    w /= w.sum(1, keepdims=True)
    Wf = np.einsum("vk,vkb->vb", w, outer["W"][used_o[j]])
    fol = used_i[under]                 # at an armhole's or a cuff's lip too: the lip carries what is under it
    if surface and under.any():
        # exactly the weights of the outer surface's point over it (its triangle's barycentric blend)
        tri = np.array([t for i in outer["keep"] for t in fan(outer["faces"][i])], np.int64)
        cand = cl.candidates(tri, outer["P"], Pi[under])
        t, bary = cl.partner(Pi[under], outer["P"], tri, cand)
        Wf_s = np.einsum("vk,vkb->vb", bary, outer["W"][tri[t]])
        W_new = Wf_s
    else:
        W_new = Wf[under]
    if follow is not None and under.any():
        # distance to the outer surface itself (its vertices lie centimetres apart on a coarse shirt)
        tri_f = np.array([t for i in outer["keep"] for t in fan(outer["faces"][i])], np.int64)
        cand_f = cl.candidates(tri_f, outer["P"], Pi[under])
        t_f, b_f = cl.partner(Pi[under], outer["P"], tri_f, cand_f)
        q_f = np.einsum("vk,vkc->vc", b_f, outer["P"][tri_f[t_f]])
        ds = np.linalg.norm(Pi[under] - q_f, axis=1)
        h = np.clip((follow[1] - ds) / max(follow[1] - follow[0], 1e-9), 0, 1)[:, None]
        W_new = h * W_new + (1 - h) * inner["W"][fol]
    inner["W"][fol] = W_new
    inner["hidden"] = inner.get("hidden", np.zeros(len(inner["P"]), bool)) | hidden
    under_all = np.zeros(len(inner["P"]), bool)
    under_all[used_i[under]] = True
    inner["under_any"] = inner.get("under_any", np.zeros(len(inner["P"]), bool)) | under_all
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


def covered_by_ray(P, N, tris, reach=0.08):
    """Which points have a layer over them: the ray from the point along its outward normal meets one of the
    triangles (A, B, C arrays) within reach. Skin above a collar looks up past it and is not covered."""
    A, B, C = tris
    e1, e2 = B - A, C - A
    cen = (A + B + C) / 3
    tree = cKDTree(cen)
    out = np.zeros(len(P), bool)
    for k in range(len(P)):
        idx = tree.query_ball_point(P[k], reach + 0.05)
        if not idx:
            continue
        idx = np.asarray(idx)
        a, f1, f2 = A[idx], e1[idx], e2[idx]
        pv = np.cross(N[k], f2)
        det = np.einsum("ij,ij->i", f1, pv)
        ok = np.abs(det) > 1e-12
        inv = np.where(ok, 1.0 / np.where(ok, det, 1.0), 0.0)
        tv = P[k] - a
        u = np.einsum("ij,ij->i", tv, pv) * inv
        qv = np.cross(tv, f1)
        v = (qv @ N[k]) * inv
        t = np.einsum("ij,ij->i", f2, qv) * inv
        out[k] = bool((ok & (u >= 0) & (v >= 0) & (u + v <= 1) & (t > -0.002) & (t < reach)).any())
    return out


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


def tighten_cuffs(g, skinP, names, length=0.06, gap_mm=4.0, bones=("lowerarm", "hand"), skinW=None, follow=0.0,
                  follow_length=0.03, close=True):
    """Finds the cuff one sees: the sleeve's end along the arm (g["cuff_rim"], what the skin is kept inside of).
    With close, a buttoned cuff: the sleeve's last `length` closes in round the wrist (gap_mm off the skin at the rim,
    easing back to the sleeve's own width at `length` from it), and with follow its end takes part of the hand's
    weights. Tried and not used by angler_v02: the back of the hand came through the closed cuff whenever the wrist
    bent (up to 15 mm)."""
    gap = gap_mm / 1000
    used = np.unique(np.concatenate([np.asarray(g["faces"][i]) for i in g["keep"]]))
    # the sleeve's end along the arm (its open edge is the turned-back hem's, ~7 cm up inside the sleeve; the cuff
    # one sees is the fold beyond it)
    sel_l, s_l, rim_l = [], [], []
    for side in ("_l", "_r"):
        cols = [k for k, nm in enumerate(names) if nm.startswith(tuple(bones)) and nm.endswith(side)]
        S = used[g["W"][used][:, cols].sum(1) > 0.5]
        if len(S) < 10:
            continue
        X = g["P"][S]
        c = X.mean(0)
        ax = np.linalg.svd(X - c, full_matrices=False)[2][0]
        if ax[0] * (1 if side == "_l" else -1) < 0:      # towards the hand: away from the body's middle
            ax = -ax
        t = (X - c) @ ax
        end = np.percentile(t, 99.5)
        k = t > end - length
        sel_l.append(S[k])
        s_l.append(np.clip((end - t[k]) / length, 0, 1))
        rim_l.append(S[t > end - 0.01])
        info = g.setdefault("cuff_info", {})
        info[side] = {"end": [round(float(x), 3) for x in c + ax * end], "axis": [round(float(x), 2) for x in ax],
                      "n": int(k.sum())}
    if not sel_l:
        return {"vertices": 0}
    sel, s, rim = np.concatenate(sel_l), np.concatenate(s_l), np.concatenate(rim_l)
    g["cuff_rim"] = rim                  # the cuff one sees (the fold), for the skin kept inside it
    s_raw = s.copy()
    s = s * s * (3 - 2 * s)
    tree = cKDTree(skinP)
    moved = np.zeros(len(sel))
    for _ in range(4 if close else 0):  # the nearest skin point changes as the cloth comes in: a few small steps
        ds, js = tree.query(g["P"][sel])
        target = gap + np.maximum(ds - gap, 0) * s
        mv = np.maximum(ds - target, 0) * 0.5
        dirn = (skinP[js] - g["P"][sel]) / np.maximum(ds, 1e-9)[:, None]
        g["P"][sel] += dirn * mv[:, None]
        moved += mv
    if skinW is not None and follow > 0 and close:
        # the cuff's end is pushed about by the hand: over its last follow_length it takes up to `follow` of the
        # skin's own weights under it (the hand's), the rest stays with the forearm
        d_end = s_raw * length                              # distance from the end along the arm
        h = follow * np.clip(1 - d_end / follow_length, 0, 1)
        g["cuff_follow"] = (sel, h)       # applied once the layers have set the sleeve's weights
    ds, _ = tree.query(g["P"][rim])
    return {"sides": g.get("cuff_info"), "vertices": int(len(sel)), "max_move_mm": round(float(moved.max() * 1000), 1),
            "rim_gap_mm": [round(float(ds.min() * 1000), 1), round(float(np.median(ds) * 1000), 1)]}


def subdivide(g, P, keep):
    """One linear subdivision of the kept faces (an n-gon -> n quads through its edges' middles and its centre, UVs
    alike). The shape stays; the new vertices get their own place off the layers under them and their own weights, so
    a coarse garment over a finer one bends with it (a vest's big quads cut chords through the shirt over the belly
    when the body bent)."""
    P = [p for p in P]
    VT = [t for t in g["VT"]]
    mid_p, mid_t = {}, {}

    def mid(store, arr, a, b):
        k = (min(a, b), max(a, b))
        if k not in store:
            store[k] = len(arr)
            arr.append((np.asarray(arr[a], float) + np.asarray(arr[b], float)) / 2)
        return store[k]
    faces, fuv = [], []
    for i in keep:
        f, t = g["faces"][i], g["fuv"][i]
        n = len(f)
        c = len(P)
        P.append(np.mean([P[v] for v in f], 0))
        ct = len(VT)
        VT.append(np.mean([VT[v] for v in t], 0))
        mp = [mid(mid_p, P, f[k], f[(k + 1) % n]) for k in range(n)]
        mt = [mid(mid_t, VT, t[k], t[(k + 1) % n]) for k in range(n)]
        for k in range(n):
            faces.append([f[k], mp[k], c, mp[k - 1]])
            fuv.append([t[k], mt[k], ct, mt[k - 1]])
    g.update(faces=faces, fuv=fuv, VT=np.array(VT))
    return np.array(P), list(range(len(faces)))


def hug_edges(outer, layers, gap, band, skip=None):
    """Draw an outer garment's open edges in onto the layers under it: each vertex within band of an open edge (not
    the skip ones, e.g. a cut armhole that stands off on purpose) moves along the line to its closest point on those
    layers until it lies gap off them, fully at the edge and fading out over band. A vest's front panels stood 11-20
    mm off the shirt, and one saw in under their edges far past where the shirt under them was removed."""
    used = np.unique(np.concatenate([np.asarray(outer["faces"][i]) for i in outer["keep"]]))
    edge = open_edge([outer["faces"][i] for i in outer["keep"]], outer["P"])
    if skip is not None:
        edge &= ~skip
    if not edge.any():
        return {"moved_vertices": 0}
    de, _ = cKDTree(outer["P"][edge]).query(outer["P"][used])
    x = np.clip(1 - de / band, 0, 1)
    h = x * x * (3 - 2 * x)
    sel, h = used[h > 0], h[h > 0]
    P = outer["P"][sel]
    best_d = np.full(len(P), np.inf)
    Q = P.copy()
    for u in layers:
        cand = cl.candidates(u["I"], u["Pf"], P, k=8)
        tri, bary = cl.partner(P, u["Pf"], u["I"], cand)
        q = np.einsum("vk,vkc->vc", bary, u["Pf"][u["I"][tri]])
        d = np.linalg.norm(P - q, axis=1)
        better = d < best_d
        Q[better], best_d[better] = q[better], d[better]
    far = best_d > gap
    new_d = np.where(far, best_d - (best_d - gap) * h, best_d)
    outer["P"][sel] = Q + (P - Q) * (new_d / np.maximum(best_d, 1e-9))[:, None]
    mv = best_d - new_d
    return {"moved_vertices": int((mv > 1e-4).sum()), "max_move_mm": round(float(mv.max() * 1000), 1),
            "gap_at_edge_before_mm": round(float(np.median(best_d[h > 0.99]) * 1000), 1) if (h > 0.99).any() else None}


def fit_closer(outer, layers, knee, ratio, reach, smooth, skip=None, skip_band=0.04):
    """Bring a loose garment closer to the layers under it, keeping its own relief: the gap to them (each vertex's
    distance to its closest point there, within reach) is split into its smooth part (smooth Laplacian passes over
    the garment) and the detail on it (pockets, flaps, folds); the smooth part above knee is scaled by ratio, the
    detail kept, and each vertex moves along the line to its closest point to the new gap. Near the skip vertices (a
    cut armhole, standing off on purpose) the move fades out over skip_band. The MakeHuman vest stood 24 mm off the
    shirt in the middle, up to 75 mm: one saw far in under it, and kneeling folded its front panels through the
    shirt."""
    used = np.unique(np.concatenate([np.asarray(outer["faces"][i]) for i in outer["keep"]]))
    P = outer["P"][used]
    best_d = np.full(len(P), np.inf)
    Q = P.copy()
    for u in layers:
        cand = cl.candidates(u["I"], u["Pf"], P, k=8)
        tri, bary = cl.partner(P, u["Pf"], u["I"], cand)
        q = np.einsum("vk,vkc->vc", bary, u["Pf"][u["I"][tri]])
        d = np.linalg.norm(P - q, axis=1)
        better = d < best_d
        Q[better], best_d[better] = q[better], d[better]
    g = np.full(len(outer["P"]), np.nan)
    g[used] = best_d
    # the smooth part over the garment's own surface (seam copies welded: one value per place)
    _, weld = np.unique(np.round(outer["P"] / 1e-5).astype(np.int64), axis=0, return_inverse=True)
    weld = weld.ravel()
    nw = weld.max() + 1
    gw = np.zeros(nw)
    cnt = np.zeros(nw)
    np.add.at(gw, weld[used], best_d)
    np.add.at(cnt, weld[used], 1)
    ok = cnt > 0
    gw[ok] /= cnt[ok]
    nbw = [set() for _ in range(nw)]
    for f in (outer["faces"][i] for i in outer["keep"]):
        f = weld[np.asarray(f)]
        for i in range(len(f)):
            a, b = int(f[i]), int(f[(i + 1) % len(f)])
            if a != b:
                nbw[a].add(b)
                nbw[b].add(a)
    nbw = [np.array(sorted(n), np.int64) for n in nbw]
    low = gw.copy()
    for _ in range(smooth):
        low = np.array([low[n].mean() if len(n) and ok[i] else low[i] for i, n in enumerate(nbw)])
    lo = low[weld[used]]
    lo_new = np.where(lo > knee, knee + (lo - knee) * ratio, lo)
    new_d = np.maximum(best_d - (lo - lo_new), 0.0)
    w = (best_d < reach).astype(float)
    if skip is not None and skip.any():
        ds, _ = cKDTree(outer["P"][skip]).query(P)
        x = np.clip(ds / skip_band, 0, 1)
        w *= x * x * (3 - 2 * x)
    new_d = best_d + (new_d - best_d) * w
    outer["P"][used] = Q + (P - Q) * (new_d / np.maximum(best_d, 1e-9))[:, None]
    mv = best_d - new_d
    return {"moved_vertices": int((mv > 1e-4).sum()), "max_move_mm": round(float(mv.max() * 1000), 1),
            "gap_mm_before": [round(float(x), 1) for x in np.percentile(best_d[best_d < reach] * 1000, [50, 90, 100])],
            "gap_mm_after": [round(float(x), 1) for x in np.percentile(new_d[best_d < reach] * 1000, [50, 90, 100])]}


def crossings_below(Q, T):
    """How many of the triangles T (n, 3, 3) a ray straight down from each point Q crosses."""
    out = np.zeros(len(Q), int)
    a, b, c = T[:, 0][:, [0, 2]], T[:, 1][:, [0, 2]], T[:, 2][:, [0, 2]]
    den = (b[:, 1] - c[:, 1]) * (a[:, 0] - c[:, 0]) + (c[:, 0] - b[:, 0]) * (a[:, 1] - c[:, 1])
    ok = np.abs(den) > 1e-14
    T, a, b, c, den = T[ok], a[ok], b[ok], c[ok], den[ok]
    for s in range(0, len(Q), 256):
        q = Q[s:s + 256]
        x, z = q[:, 0, None], q[:, 2, None]
        w0 = ((b[:, 1] - c[:, 1]) * (x - c[:, 0]) + (c[:, 0] - b[:, 0]) * (z - c[:, 1])) / den
        w1 = ((c[:, 1] - a[:, 1]) * (x - c[:, 0]) + (a[:, 0] - c[:, 0]) * (z - c[:, 1])) / den
        w2 = 1 - w0 - w1
        y = w0 * T[:, 0, 1] + w1 * T[:, 1, 1] + w2 * T[:, 2, 1]
        out[s:s + 256] = ((w0 >= 0) & (w1 >= 0) & (w2 >= 0) & (y < q[:, 1, None])).sum(1)
    return out


def on_edge_line(e, bary):
    """e: (n, 3) open-edge flags of the corners of each closest triangle, bary: (n, 3) the closest points' weights.
    True where the closest point lies on a side whose two corners are both on the open edge, or on a corner on the
    open edge: the point is beside the garment's edge (a shirt corner past a vest's front edge), not under or over its
    surface."""
    on = np.zeros(len(e), bool)
    for x, y, z in ((0, 1, 2), (1, 2, 0), (2, 0, 1)):
        on |= e[:, x] & e[:, y] & (bary[:, z] < 1e-4)
        on |= e[:, x] & (bary[:, y] < 1e-4) & (bary[:, z] < 1e-4)
    return on


def settle_under(P, used, Pout, tri, n_out, edge, depth, reach=0.02):
    """Inner vertices that lie on the outer side of the layer over them, or less than depth under it, go in to depth
    under it (along the outer surface's normal at their closest point). A vertex whose closest point is on the outer
    layer's open edge line lies beside the layer (a sleeve past an armhole, the neck over a collar) and stays. The
    coarse outer layers cut chords between their vertices: inner points between them came through by a few mm in the
    modelled pose already. Returns how many moved and the largest move (mm)."""
    cand = cl.candidates(tri, Pout, P[used], k=8)
    t, bary = cl.partner(P[used], Pout, tri, cand)
    q = np.einsum("vk,vkc->vc", bary, Pout[tri[t]])
    d = np.linalg.norm(P[used] - q, axis=1)
    sd = np.einsum("ij,ij->i", P[used] - q, n_out[t])
    sel = (d < reach) & ~on_edge_line(edge[tri[t]], bary) & (sd > -depth)
    mv = sd[sel] + depth
    P[used[sel]] -= mv[:, None] * n_out[t[sel]]
    return {"moved_vertices": int(sel.sum()), "max_move_mm": round(float(mv.max() * 1000), 1) if sel.any() else 0.0}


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


def smooth_weights_near(g, centres, radius, iterations, factor=0.5):
    """smooth_garment_weights only round given points (m), fading out at radius: where one coarse garment triangle
    spans the arm's and the chest's weights (the front of the shoulder) its corners turn very differently when the arm
    reaches forward and up, the triangle folds over itself and the skin under it comes through (cloth_qa). Spreading
    the change over a few triangles keeps them from folding. Returns the vertices changed."""
    _, weld = np.unique(np.round(g["P"] / 1e-5).astype(np.int64), axis=0, return_inverse=True)
    weld = weld.ravel()
    n = weld.max() + 1
    Ww = np.zeros((n, g["W"].shape[1]))
    np.add.at(Ww, weld, g["W"])
    Ww /= np.maximum(np.bincount(weld, minlength=n), 1)[:, None]
    Pw = np.zeros((n, 3))
    Pw[weld] = g["P"]
    d, _ = cKDTree(np.asarray(centres, np.float64)).query(Pw)
    a = np.clip(1 - d / radius, 0, 1) ** 0.5
    nb = [set() for _ in range(n)]
    for i in g["keep"]:
        f = weld[np.asarray(g["faces"][i])]
        for k in range(len(f)):
            x, y = int(f[k]), int(f[(k + 1) % len(f)])
            if x != y:
                nb[x].add(y)
                nb[y].add(x)
    nb = [np.array(sorted(x), np.int64) for x in nb]
    for _ in range(iterations):
        avg = np.array([Ww[x].mean(0) if len(x) and a[i] > 0 else Ww[i] for i, x in enumerate(nb)])
        Ww = Ww + factor * a[:, None] * (avg - Ww)
    g["W"] = Ww[weld]
    return int((a[weld] > 0).sum())


def stiffen_collar(g, ctx, band=0.055, fade=0.03, sigma_deg=15.0, radius=0.14, bones=("neck",), source_mm=None,
                   sigma_h_mm=None):
    """A shirt's collar is a stiff band: its weights vary only round the neck, never across the band, so the stand
    and the fold turned down over it move as one piece. Each vertex within band below the collar's fold (the shirt's
    highest point at its angle round the neck, as for collar_band) and within radius of the neck's axis takes the
    Gaussian mean (sigma_deg round the neck) of the band's weights; over the next fade the share eases to 0. (The fold's
    top row had twice the neck weight of the row 5 mm under it, 0.35 vs 0.2: with the head down the fold turned over
    and the skin under it came 9 mm through.)"""
    nb = ctx["nbody"]
    Wb = ctx["W"][:nb]
    cols = [k for k, nm in enumerate(ctx["names"]) if nm.startswith(tuple(bones))]
    neck = ctx["V"][:nb][Wb[:, cols].sum(1) > 0.5]
    cx, cz = neck[:, 0].mean(), neck[:, 2].mean()
    used = np.unique(np.concatenate([np.asarray(g["faces"][i]) for i in g["keep"]]))
    P = g["P"][used]
    r = np.hypot(P[:, 0] - cx, P[:, 2] - cz)
    ang = np.arctan2(P[:, 0] - cx, P[:, 2] - cz)
    near = (r < radius) & (P[:, 1] > neck[:, 1].min() - 0.15)
    # the fold's height at every angle: the highest point in each of 48 sectors, interpolated round the neck
    nsec = 48
    sec = ((ang + np.pi) / (2 * np.pi) * nsec).astype(int) % nsec
    top = np.full(nsec, np.nan)
    for k in range(nsec):
        s = near & (sec == k)
        if s.any():
            top[k] = P[s, 1].max()
    ok = ~np.isnan(top)
    ca = (np.arange(nsec) + 0.5) / nsec * 2 * np.pi - np.pi
    top_at = np.interp(ang, np.r_[ca[ok] - 2 * np.pi, ca[ok], ca[ok] + 2 * np.pi], np.r_[top[ok], top[ok], top[ok]])
    h = top_at - P[:, 1]
    share = np.where(near, np.clip(1 - (h - band) / max(fade, 1e-6), 0, 1), 0.0)
    core = share >= 1
    if not core.any():
        return {"vertices": 0}
    # the weights it takes: the whole band's, or only those of its top within source_mm of the fold (the stand's edge
    # hugging the neck: the visible skin above it must not come out over a band that follows the neck less)
    src = core if source_mm is None else core & (h <= source_mm / 1000)
    W = g["W"][used]
    d = np.angle(np.exp(1j * (ang[:, None] - ang[src][None, :])))
    k = np.exp(-0.5 * (d / np.radians(sigma_deg)) ** 2)
    if sigma_h_mm is not None:
        # and by the height under the fold: the turned-down part takes the weights of the stand under it at the same
        # height (the two layers move as one; the neck's share still falls off downwards as the skin's does)
        k = k * np.exp(-0.5 * ((h[:, None] - h[src][None, :]) / (sigma_h_mm / 1000)) ** 2)
    Wt = (k @ W[src]) / np.maximum(k.sum(1, keepdims=True), 1e-12)
    Wn = (1 - share)[:, None] * W + share[:, None] * Wt
    Wn /= np.maximum(Wn.sum(1, keepdims=True), 1e-12)
    moved = np.abs(Wn - W).sum(1)
    g["W"][used] = Wn
    return {"band_vertices": int(core.sum()), "eased_vertices": int(((share > 0) & ~core).sum()),
            "max_weight_change": round(float(moved.max()), 3),
            "fold_height_m": [round(float(np.nanmin(top)), 3), round(float(np.nanmax(top)), 3)]}


def neighbours(faces, n):
    nb = [set() for _ in range(n)]
    for f in faces:
        for i in range(len(f)):
            nb[f[i]].add(f[(i + 1) % len(f)])
            nb[f[(i + 1) % len(f)]].add(f[i])
    return [np.array(sorted(s), np.int64) for s in nb]


def piece_check(size, g, VT, tt, lab, ip, tpos, torso_z, arm_yz):
    """The check's thread coordinates laid straight on each flat pattern piece, as on a cut shirt: per UV island the
    picture turned so its grain runs down (fabric.piece_angles) and scaled to metres, its middle anchored where the
    body-wrapped check (textures.flannel_coords) has it, so neighbouring pieces roughly meet. Painted round the body,
    the check's horizontal threads followed the height and bent into chevrons over the shoulders."""
    import fabric as fb
    import textures as tx
    info = fb.piece_angles(g, VT, lab)
    isl_tri = np.array([lab[t[0]] for t in tt], np.float32)
    flat = np.arange(3 * len(tt)).reshape(-1, 3)
    imap, _ = tx.rasterize(size, VT, flat, tt, np.repeat(isl_tri, 3)[:, None])
    isl = np.rint(imap[..., 0]).astype(int)
    yy, xx = np.mgrid[0:size, 0:size]
    uv = np.stack([(xx + 0.5) / size, 1 - (yy + 0.5) / size], -1)
    s = np.zeros((size, size), np.float64)
    t = np.zeros((size, size), np.float64)
    for i, o in info.items():
        m = isl == i
        if not m.any():
            continue
        ts = np.where(lab == i)[0]
        c0 = VT[ts].mean(0)
        phi = (-np.pi / 2 - o["angle"] + np.pi) % (2 * np.pi) - np.pi
        if o["along"] < 0.5:
            phi = 0.0
        c, s_ = np.cos(phi), np.sin(phi)
        q = (uv[m] - c0) @ np.array([[c, s_], [-s_, c]]) * o["m_per_uv"]     # x across, y up the grain (metres)
        # the anchor: the body-wrapped coordinates at the piece's middle texel
        mid = np.argmin(np.linalg.norm(uv[m] - c0, axis=1))
        p_ = int(ip.get(i, 0))
        s0, t0 = tx.flannel_coords(tpos[m][mid][None], np.array([p_]), torso_z, arm_yz)
        if p_ == 0:
            s[m], t[m] = q[:, 0] + s0[0], q[:, 1] + t0[0]
        else:
            s[m], t[m] = q[:, 0] + s0[0], -q[:, 1] + t0[0]          # along the sleeve: down the grain = to the hand
    return s, t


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


def normals_of(img_u8):
    n = img_u8[..., :3].astype(np.float32) / 127.5 - 1
    return n / np.maximum(np.linalg.norm(n, axis=2, keepdims=True), 1e-6)


def fine_detail(nrm, sigma_px):
    """A normal map's detail finer than sigma_px only (seams, stitching, pocket edges), its broad folds taken out: the
    slopes high-passed (the height's high-pass, differentiated; no integration needed). Texels outside the islands
    (black or flat) take their nearest island texel's slope first, so the borders do not ring."""
    from scipy.ndimage import distance_transform_edt, gaussian_filter
    z = np.maximum(nrm[..., 2], 0.2)
    sx, sy = -nrm[..., 0] / z, -nrm[..., 1] / z
    inside = nrm[..., 2] > 0.3
    _, (iy, ix) = distance_transform_edt(~inside, return_indices=True)
    sx, sy = sx[iy, ix], sy[iy, ix]
    sx = sx - gaussian_filter(sx, sigma_px)
    sy = sy - gaussian_filter(sy, sigma_px)
    out = np.dstack([-sx, -sy, np.ones_like(sx)])
    return out / np.linalg.norm(out, axis=2, keepdims=True)


def rnm(base, detail):
    """Reoriented normal mapping: detail laid over base (both unit tangent-space normals)."""
    t = base + np.array([0, 0, 1.0], np.float32)
    u = detail * np.array([-1, -1, 1.0], np.float32)
    r = t * (np.sum(t * u, axis=2, keepdims=True) / np.maximum(t[..., 2:3], 1e-6)) - u
    return r / np.maximum(np.linalg.norm(r, axis=2, keepdims=True), 1e-6)


_DETAIL = {}


def paint(item, g, ctx, assets, size, out_tex, folds=None):
    """The item's pictures: returns (albedo RGB(A) uint8, normal RGB uint8 or None, extras). With folds (folds.py's
    output folder) a garment simulated there gets its folds: the fold normal map under the picture's own fine detail,
    the fold AO over the colour. With material.photo (fabric.py) its pieces are turned upright first (the pictures made
    in MakeHuman's layout resampled), the photographed cloth's coarse variation goes into the colour, the normal map
    and a roughness map (extras["mr"]), its threads into an HDRP detail map (extras["detail"]) for a second UV set
    (g["VT1"])."""
    m = item["material"]
    alb = m["albedo"]
    ph = m.get("photo")
    extras = {}
    relay = None
    # only the kept faces have pictures (what lies under a vest or inside the trousers was removed): the pieces are laid
    # out, the second UV set and the resampling made over them alone (the shirt's tails took a third of the picture)
    kept_g = dict(g, faces=[g["faces"][i] for i in g["keep"]], fuv=[g["fuv"][i] for i in g["keep"]])
    if ph:
        import fabric as fb
        if ph.get("upright", True):
            VT_new, phi_vt, rr = fb.relayout(kept_g, size, ph)
            if rr["turned"]:
                relay = (np.asarray(g["VT"], np.float64), VT_new, phi_vt, fb.fan_uv(kept_g["fuv"]))
                g["VT_src"] = g["VT"]
                g["VT"] = VT_new
            extras["relayout"] = rr

    def moved(img, normal=False):
        """A picture made in MakeHuman's layout, in the turned one."""
        if relay is None:
            return img
        old, new, phi, tt_all = relay
        return fb.resample(img, old, new, tt_all, size, phi, normal=normal)

    tv, tt = tx.triangles([g["faces"][i] for i in g["keep"]], [g["fuv"][i] for i in g["keep"]])
    VT = g["VT"]
    normal = None
    fold_n = fold_ao = None
    if folds and os.path.exists(os.path.join(folds, item["id"] + "_fold_n.png")):
        fn = Image.open(os.path.join(folds, item["id"] + "_fold_n.png")).convert("RGB")
        fa = Image.open(os.path.join(folds, item["id"] + "_fold_ao.png")).convert("L")
        if fn.size[0] != size:
            fn, fa = fn.resize((size, size), Image.LANCZOS), fa.resize((size, size), Image.LANCZOS)
        fold_n = normals_of(moved(np.asarray(fn), normal=True))
        fold_ao = moved(np.asarray(fa)).astype(np.float32) / 255
    mask = None
    if alb["kind"] == "file":
        im = Image.open(os.path.join(assets, alb["path"]))
        im = im.convert("RGBA" if m.get("alpha") else "RGB")
        rgb = np.asarray(im)
        if alb.get("tint_colour"):
            # a picture's brightness (its strands, shading) in another colour, the alpha kept: MakeHuman's hair in the
            # spec's colour (sRGB 0..255; the brightness scaled so its 95th percentile gives the colour x lift)
            rgb = rgb.copy()
            lum = rgb[..., :3].astype(np.float32) @ np.array([0.299, 0.587, 0.114], np.float32)
            on = rgb[..., 3] > 32 if rgb.shape[2] == 4 else np.ones(lum.shape, bool)
            ref = max(float(np.percentile(lum[on], 95)), 1.0)
            k = np.clip(lum / ref, 0, 1.4) ** alb.get("tint_gamma", 1.0) * alb.get("tint_lift", 1.0)
            rgb[..., :3] = np.clip(np.asarray(alb["tint_colour"], np.float32)[None, None, :] * k[..., None], 0, 255
                                   ).astype(np.uint8)
        if alb.get("recolour") or alb.get("alpha_scale"):
            # e.g. MakeHuman's jet-black lashes in a dark brown, a little thinner
            rgb = rgb.copy()
            if alb.get("recolour"):
                rgb[..., :3] = np.asarray(alb["recolour"], np.uint8)
            if alb.get("alpha_scale") and rgb.shape[2] == 4:
                rgb[..., 3] = np.clip(rgb[..., 3] * alb["alpha_scale"], 0, 255).astype(np.uint8)
        col = None
    else:
        mpu = m_per_uv(g["P"], VT, tv, tt)
        m_per_px = mpu / size
        attrs = np.c_[g["T_pose"], g["part"][:, None].astype(np.float32)]
        amap, mask = tx.rasterize(size, VT, tv, tt, attrs)
        if alb["kind"] == "flannel":
            # the check follows the pattern piece: each UV island takes one body part (fabric.island_parts), flat over
            # its faces. Per texel (the corners' parts interpolated and rounded) the top of a sleeve was painted partly
            # as torso and the check turned in steps along a diagonal at the shoulders
            import fabric as fb
            lab = fb.islands(kept_g, len(VT))
            ip = fb.island_parts(kept_g, lab)
            part_tri = np.array([ip[int(lab[t[0]])] for t in tt], np.float32)
            flat = np.arange(3 * len(tt)).reshape(-1, 3)
            pmap, _ = tx.rasterize(size, VT, flat, tt, np.repeat(part_tri, 3)[:, None])
            part = np.rint(pmap[..., 0]).astype(int)
            jp = ctx["jpos"]
            arm = 0.5 * (jp["upperarm_l"] + jp["hand_l"])
            st = None
            if alb.get("grain") == "pieces":
                st = piece_check(size, kept_g, VT, tt, lab, ip, amap[..., :3], float(jp["spine_02"][2]),
                                 (float(arm[1]), float(arm[2])))
            col = tx.flannel(size, amap[..., :3], part, mask, alb, m_per_px, torso_z=float(jp["spine_02"][2]),
                             arm_yz=(float(arm[1]), float(arm[2])), st=st)
        elif alb["kind"] == "canvas":
            col = tx.canvas(size, mask, alb, m_per_px)
        elif alb["kind"] == "tint":
            col = tx.tint(os.path.join(assets, alb["path"]), alb["colour"], size)
            if relay is not None:
                col = moved(np.clip(col * 255, 0, 255).astype(np.uint8)).astype(np.float32) / 255
        else:
            raise SystemExit("unknown albedo kind " + alb["kind"])
        if m.get("ao"):
            ao = tx.ao_map(os.path.join(assets, m["ao"]), size)
            if relay is not None:
                ao = moved((ao * 255).astype(np.uint8)).astype(np.float32) / 255
            # MakeHuman's AO holds its own garment's folds (the jeans' painted creases): over our simulated folds
            # they read as smudges, so a spec may weaken it (ao_weight, 0.55 as before)
            aw = m.get("ao_weight", 0.55)
            col = col * ((1 - aw) + aw * ao[..., None])
        if fold_ao is not None:
            col = col * fold_ao[..., None]
        g["m_per_uv"] = round(mpu, 4)
    if m.get("normal"):
        nim = Image.open(os.path.join(assets, m["normal"])).convert("RGB")
        if nim.size[0] > size:
            nim = nim.resize((size, size), Image.LANCZOS)
        normal = moved(np.asarray(nim), normal=True)
        if fold_n is not None:
            px = m.get("fold_detail_mm", 6.0) / 1000 / (g.get("m_per_uv", 1.5) / size)
            normal = rnm(fold_n, fine_detail(normals_of(normal), px))
            normal = np.clip(normal * 127.5 + 128, 0, 255).astype(np.uint8)
    elif fold_n is not None:
        normal = np.clip(fold_n * 127.5 + 128, 0, 255).astype(np.uint8)
    if ph and col is not None:
        st = fb.load_set(ph["set"])
        key = (ph["set"], ph.get("detail_px", 1024), ph.get("lowpass_mm", 3.0), ph.get("detail_albedo", 1.0),
               ph.get("detail_normal", 1.0), ph.get("detail_smooth", 1.0))
        if key not in _DETAIL:
            _DETAIL[key] = fb.detail_map(st, ph)
        dimg, L, drep = _DETAIL[key]
        VT1, urep = fb.uv1_of(kept_g, np.asarray(VT, np.float64), st["tile_m"])
        g["VT1"] = VT1
        tt_all = fb.fan_uv(kept_g["fuv"])
        uvmap, umask = tx.rasterize(size, VT, tt_all, tt_all, VT1.astype(np.float32))
        mask = umask if mask is None else (mask | umask)
        col, normal, rough = fb.base_layer(col, normal, mask, uvmap, L, ph, m.get("roughness", 0.8))
        mr = np.zeros((size, size, 3), np.uint8)
        mr[..., 0] = 255
        mr[..., 1] = np.clip(rough * 255 + 0.5, 0, 255).astype(np.uint8)
        extras.update(mr=mr, detail=dimg,
                      report={"set": st["id"], "tile_m": round(st["tile_m"], 4), "detail": drep, **urep,
                              "roughness_p5_p95": [round(float(x), 2) for x in np.percentile(rough[mask], [5, 95])],
                              **({"relayout": extras["relayout"]} if "relayout" in extras else {})},
                      detail_opt={"tile_m": round(st["tile_m"], 4), "source": st["source"], "licence": st["licence"]})
        Image.fromarray(mr).save(os.path.join(out_tex, item["id"] + "_mr.png"))
        Image.fromarray(dimg).save(os.path.join(out_tex, item["id"] + "_d.png"))
    if col is not None:
        col = tx.dilate(col.astype(np.float32), mask)
        rgb = tx.to_srgb8(col)
    Image.fromarray(rgb).save(os.path.join(out_tex, item["id"] + "_a.png"))
    if normal is not None:
        Image.fromarray(normal).save(os.path.join(out_tex, item["id"] + "_n.png"))
    return rgb, normal, extras


def build(spec_path, out_dir, size, folds=None):
    spec = json.load(open(spec_path, encoding="utf-8"))
    body_spec = json.load(open(os.path.join(os.path.dirname(spec_path), spec["body_spec"]), encoding="utf-8"))
    body_spec.update(spec.get("body_override", {}))     # e.g. V0.3's smaller hands, without touching V0.1's spec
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
        for _ in range(item.get("subdivide", 0)):
            P, keep = subdivide(g, P, keep)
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
        if "tighten_cuffs" in item:
            report.setdefault("cuffs_tightened", {})[item["id"]] = tighten_cuffs(g, V[:nbody], ctx["names"], skinW=Wb[:nbody],
                                                                                 **item["tighten_cuffs"])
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
        if "fit_closer" in item_l:
            fc = item_l["fit_closer"]
            report.setdefault("fitted_closer", {})[gid] = fit_closer(
                outer, list(under.values()), fc.get("knee_mm", 8.0) / 1000, fc.get("ratio", 0.3), fc.get("reach", 0.1),
                fc.get("smooth", 30), skip=outer.get("cut_edge"), skip_band=fc.get("skip_band", 0.04))
        if "hug_edges" in item_l:
            hg = item_l["hug_edges"]
            report.setdefault("hugged", {})[gid] = hug_edges(
                outer, list(under.values()), hg.get("gap_mm", 4.0) / 1000, hg.get("band", 0.06),
                skip=outer.get("cut_edge") if hg.get("skip_cut", True) else None)
        for inner_id, inner in under.items():
            mx, n = push_clear(outer, inner, gap_v, used=ou)
            report.setdefault("layers", []).append({"outer": gid, "inner": inner_id, "pushed_vertices": n,
                                                     "max_push_mm": round(mx, 2)})
        outer["W"] = weights_under(outer["P"])
        W_under = outer["W"].copy()
        item = next(it for it in spec["items"] if it["id"] == gid)
        if "reweight" in item:
            outer["W"] = remap(outer["W"], ctx["names"], item["reweight"])
        if item.get("smooth_weights"):
            smooth_garment_weights(outer, item["smooth_weights"])
        if item.get("smooth_weights_near"):
            sw = item["smooth_weights_near"]
            jp = ctx["jpos"]
            centres = []
            for side in ("l", "r"):
                j = np.asarray(jp[f"{sw['joint']}_{side}"], np.float64)
                off = np.asarray(sw.get("offset_m", (0.0, 0.0, 0.0)), np.float64)
                centres.append(j + off)                     # offsets lie in front/above: the same on both sides
            report.setdefault("weights_smoothed_near", {})[gid] = smooth_weights_near(
                outer, centres, sw.get("radius_m", 0.08), sw.get("iterations", 40))
        if "stiff_collar" in item:
            report.setdefault("stiff_collar", {})[gid] = stiffen_collar(outer, ctx, **item["stiff_collar"])
        if "cuff_follow" in outer:
            sel, h = outer["cuff_follow"]
            outer["W"][sel] = (1 - h)[:, None] * outer["W"][sel] + h[:, None] * W_under[sel]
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
    rim_d = np.full(nbody, np.inf)
    if band > 0:
        rims = []
        for item in spec["items"]:
            if item["id"] in spec.get("keep_band_rims_of", []):
                g = garments[item["id"]]
                e = open_edge([g["faces"][i] for i in g["keep"]], g["P"])
                if "cuff_rim" in g:
                    # a sleeve's open edge is its turned-back hem, inside the sleeve: the cuff's rim is the fold
                    armw = g["W"][:, [k for k, nm in enumerate(ctx["names"]) if nm.startswith(("lowerarm", "hand"))]].sum(1)
                    e &= armw <= 0.5
                if spec.get("keep_band_not_bones"):
                    # a hem that hangs over another garment (the shirt's over the trousers) protects no skin: what is
                    # under it lies inside the trousers
                    low = g["W"][:, [k for k, nm in enumerate(ctx["names"]) if nm.startswith(tuple(spec["keep_band_not_bones"]))]].sum(1)
                    e &= low <= 0.5
                rims.append(g["P"][e])
        rim_d, _ = cKDTree(np.concatenate(rims)).query(V[:nbody])
        kept_back = dele[:nbody] & (rim_d < band)
        dele[:nbody] &= ~kept_back
        report["delete_verts_kept_at_rims"] = int(kept_back.sum())
    # cuffs: the skin stays further into a sleeve (seen up an open cuff, a forearm that ends 2.5 cm in leaves a dark
    # hollow); a rim vertex counts as a cuff's when its garment follows the forearm or the hand there
    cuff_band = spec.get("cuff_band", 0.0)
    cuff_d = np.full(nbody, np.inf)
    if cuff_band > 0:
        arm = [k for k, nm in enumerate(ctx["names"]) if nm.startswith(("lowerarm", "hand"))]
        cuffs = []
        for item in spec["items"]:
            if item["id"] in spec.get("keep_band_rims_of", []):
                g = garments[item["id"]]
                if "cuff_rim" in g:
                    cuffs.append(g["P"][g["cuff_rim"]])
                    continue
                e = np.where(open_edge([g["faces"][i] for i in g["keep"]], g["P"]))[0]
                e = e[g["W"][e][:, arm].sum(1) > 0.5]
                cuffs.append(g["P"][e])
        if cuffs and len(np.concatenate(cuffs)):
            cuff_d, _ = cKDTree(np.concatenate(cuffs)).query(V[:nbody])
    # the collar: its open edge is the turned-down collar's lower edge, outside and ~5 cm below the opening one looks
    # into (the fold on top of the collar stand, like a cuff's); the skin stays within collar_band of that fold, i.e.
    # of the garment's highest point in each direction round the neck
    collar_band = spec.get("collar_band", 0.0)
    collar_d = np.full(nbody, np.inf)
    if collar_band > 0:
        neck = [k for k, nm in enumerate(ctx["names"]) if nm.startswith(tuple(spec.get("collar_bones", ["neck"])))]
        skin_neck = V[:nbody][Wb[:nbody][:, neck].sum(1) > 0.5]
        cx, cz = skin_neck[:, 0].mean(), skin_neck[:, 2].mean()
        y0 = skin_neck[:, 1].min() - 0.06
        tops = []
        for item in spec["items"]:
            if item["id"] in spec.get("keep_band_rims_of", []):
                g = garments[item["id"]]
                u = np.unique(np.concatenate([np.asarray(g["faces"][i]) for i in g["keep"]]))
                Q = g["P"][u]
                r = np.hypot(Q[:, 0] - cx, Q[:, 2] - cz)
                Q = Q[(r < 0.13) & (Q[:, 1] > y0)]
                sector = ((np.arctan2(Q[:, 2] - cz, Q[:, 0] - cx) + np.pi) / (2 * np.pi) * 48).astype(int) % 48
                for k in np.unique(sector):
                    q = Q[sector == k]
                    tops.append(q[np.argmax(q[:, 1])])
        if tops:
            collar_d, _ = cKDTree(np.array(tops)).query(V[:nbody])
            report["collar_fold"] = {"points": len(tops), "y": [round(float(min(t[1] for t in tops)), 3),
                                                                 round(float(max(t[1] for t in tops)), 3)]}
    # MakeHuman's list goes only where a layer of this outfit really lies over the skin (decided with the pairs below)
    only_under = spec.get("delete_only_under", [])
    mh_dele = None
    if only_under:
        mh_dele = np.zeros(nbody, bool)
        for item in spec["items"]:
            if item["source"] in only_under:
                dv = np.asarray(garments[item["id"]]["delete"], int)
                mh_dele[dv[dv < nbody]] = True
        mh_dele &= dele[:nbody]
        dele[:nbody] &= ~mh_dele
    keep_body = [i for i, f in enumerate(ctx["faces"]) if max(f) < nbody and not dele[f].any()]
    P_body = V[:nbody] if ctx["bind_modelled"] else ctx["posed"]
    P_body0 = P_body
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
    nh = spec.get("never_hide_bones")
    W_bare = None
    if nh:
        cols = [k for k, nm in enumerate(ctx["names"]) if nm.startswith(tuple(nh))]
        bare_w = body_g["W"][:, cols].sum(1) > 0.5
        W_bare = body_g["W"][bare_w].copy()
    for inner_id, outer_id in spec.get("hide", []):
        outs, arg = nearest[inner_id]
        r = hide_under(allg[inner_id], allg[outer_id], mine=arg == outs.index(outer_id),
                       reach=spec.get("hide_reach", {}).get(outer_id, 0.05),
                       margin=spec.get("hide_margin", {}).get(f"{inner_id}>{outer_id}", 0.03),
                       gap_factor=spec.get("hide_gap_factor", {}).get(f"{inner_id}>{outer_id}", 0.0),
                       skin=None if inner_id == "Body" else body_g["P"],
                       sink=spec.get("sink", {}).get(f"{inner_id}>{outer_id}", 0.0),
                       surface=f"{inner_id}>{outer_id}" in spec.get("surface_weights", []),
                       follow=spec.get("follow_reach_m", {}).get(f"{inner_id}>{outer_id}"))
        report.setdefault("hidden", []).append(dict(inner=inner_id, outer=outer_id, **r))
    if W_bare is not None:
        # hands and head keep their own weights too (a hand's skin under a cuff followed the forearm while the rest
        # of the hand followed the hand: the thumb's root tore)
        body_g["W"][bare_w] = W_bare
    # the faces go only now, after every pair has been weighed (a shirt hidden under the vest still decides how the
    # skin under it moves)
    body_cov = None
    if mh_dele is not None or spec.get("body_hide_by_ray", False):
        # skin goes only where a layer of this outfit really lies over it: MakeHuman's list, and our own hiding too (a
        # turned-down collar's faces point every way and hid the nape above it)
        tvb = np.array([t for i in body_g["keep"] for t in fan(body_g["faces"][i])], np.int64)
        Nb = vertex_normals(body_g["P"], tvb)
        tris = [[], [], []]
        for gid2, g2 in garments.items():
            if gid2 in ("Hair", "Brows", "Lashes", "Eyes", "Teeth", "Tongue"):
                continue
            tg = np.array([t for i in g2["keep"] for t in fan(g2["faces"][i])], np.int64)
            for k in range(3):
                tris[k].append(g2["P"][tg[:, k]])
        tris = [np.concatenate(x) for x in tris]
        want = body_g.get("hidden", np.zeros(nbody, bool)).copy()
        if mh_dele is not None:
            want |= mh_dele
        sel = np.where(want)[0]
        body_cov = np.zeros(nbody, bool)
        body_cov[sel] = covered_by_ray(body_g["P"][sel], Nb[sel], tris)
        if mh_dele is not None:
            mh_cov = mh_dele & body_cov
            report["mh_delete_list"] = {"listed": int(mh_dele.sum()), "covered_and_removed": int(mh_cov.sum())}
        if spec.get("body_hide_by_ray", False):
            h0 = int(body_g["hidden"].sum())
            # only at the neck and the forearms, by the openings (in folds, an armpit, the skin's normal runs along the
            # cloth and misses it); a turned-down collar or a cuff's fold made skin beyond them look covered
            ray_b = tuple(spec.get("ray_bones", ["neck", "head"]))
            neck = body_g["W"][:, [k for k, nm in enumerate(ctx["names"]) if nm.startswith(ray_b)]].sum(1) > 0.2
            body_g["hidden"] &= body_cov | ~neck
            report["body_hidden_kept_uncovered"] = h0 - int(body_g["hidden"].sum())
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
            hid = g["hidden"]
            # MakeHuman's list (skin with a layer really over it) is kept back only at the visible rims: the shirt's
            # collar and cuffs (a trousers' waistband lies under the shirt; its skin goes)
            mh = mh_cov if (gid == "Body" and mh_dele is not None) else np.zeros(len(hid), bool)
            if gid == "Body" and spec.get("never_hide_bones"):
                # always bare: the hands and the head (a sleeve's cuff or a hat's brim reaching over them removed
                # skin one sees)
                cols = [k for k, nm in enumerate(ctx["names"]) if nm.startswith(tuple(spec["never_hide_bones"]))]
                bare = g["W"][:, cols].sum(1) > 0.5
                hid = hid & ~bare
                if mh_dele is not None:
                    mh_cov = mh_cov & ~bare
            if gid == "Body":
                if spec.get("body_rims_only", False):
                    # only the openings one looks into (collar, neckline, cuffs); an edge inside the clothes (a
                    # waistband under the shirt, a hem inside a sleeve) protects nothing
                    near_rim = (rim_d < band) | (cuff_d < cuff_band) | (collar_d < collar_band)
                else:
                    near_rim = near_rim | (cuff_d < cuff_band) | (collar_d < collar_band)
            mh_keep = (rim_d < band) | (cuff_d < cuff_band) | (collar_d < collar_band) if gid == "Body" else near_rim
            # a face reaching out from under the layer over it stays (a big shirt quad with one corner deep under the
            # vest and the others outside it left a hole one saw into beside the vest's edge)
            out_keep = g.get("under_any", np.ones(len(hid), bool)) if gid in spec.get("keep_faces_reaching_out", [])                 else np.ones(len(hid), bool)
            def gone(f):
                return (((hid[f].all() if whole else (hid[f].any() and out_keep[f].all())) and not near_rim[f].any())
                        or (mh[f].any() and not mh_keep[f].any()))
            g["removed"] = [i for i in g["keep"] if gone(g["faces"][i])]
            g["keep"] = [i for i in g["keep"] if not gone(g["faces"][i])]
            report.setdefault("faces_hidden", {})[gid] = n0 - len(g["keep"])
    # every removed face, sorted: under a layer, or out through it (a toe through a boot's cap, skin through a
    # sleeve: removed because it showed). A vertex is out where it lies more than 0.5 mm on the outer side of the
    # nearest garment surface within 2 cm (that surface's side away from the skin), unless that nearest point is at the
    # garment's open edge (a shirt corner beyond a vest's front edge is beside it, not through it). Only faces with no
    # vertex out can leave a hole one sees into; the others never come back
    ks = set(body_g["keep"])
    body_g["removed"] = [i for i, f in enumerate(ctx["faces"]) if max(f) < nbody and i not in ks]
    solid = [gid2 for gid2 in allg if gid2 not in ("Body", "Hair", "Brows", "Lashes", "Eyes", "Teeth", "Tongue")]
    skinP = body_g["P"]
    skin_tree = cKDTree(skinP)
    # a garment's outside agrees with the nearest skin point's outward normal (its position would turn a boot's
    # normals inwards wherever a toe came through it)
    tv_skin = np.array([t for f in ctx["faces"] if max(f) < nbody for t in fan(f)], np.int64)
    skinN = vertex_normals(skinP, tv_skin)
    layer_tris = {}
    for gid2 in solid:
        g2 = allg[gid2]
        if not g2["keep"]:
            continue
        tg = np.array([t for i in g2["keep"] for t in fan(g2["faces"][i])], np.int64)
        n = np.cross(g2["P"][tg[:, 1]] - g2["P"][tg[:, 0]], g2["P"][tg[:, 2]] - g2["P"][tg[:, 0]])
        c = g2["P"][tg].mean(1)
        _, js = skin_tree.query(c)
        n *= np.where(np.einsum("ij,ij->i", n, skinN[js]) >= 0, 1.0, -1.0)[:, None]
        n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
        layer_tris[gid2] = (tg, n, open_edge([g2["faces"][i] for i in g2["keep"]], g2["P"]))
    for gid, g in allg.items():
        rem = g.get("removed", [])
        if not rem:
            continue
        vs = np.unique(np.concatenate([np.asarray(g["faces"][i]) for i in rem]))
        Pv = g["P"][vs]
        best = np.full(len(vs), np.inf)
        out_v = np.zeros(len(vs), bool)
        for gid2, (tg, n, edge2) in layer_tris.items():
            if gid2 == gid:
                continue
            cand = cl.candidates(tg, allg[gid2]["P"], Pv, k=8)
            t, bary = cl.partner(Pv, allg[gid2]["P"], tg, cand)
            q = np.einsum("vk,vkc->vc", bary, allg[gid2]["P"][tg[t]])
            d = np.linalg.norm(Pv - q, axis=1)
            sd = np.einsum("ij,ij->i", Pv - q, n[t])
            better = (d < best) & (d < 0.02)
            out_v[better] = (sd[better] > 0.0005) & ~on_edge_line(edge2[tg[t]], bary)[better]
            best[better] = d[better]
        for it in spec["items"]:
            g2 = allg.get(it["id"])
            if not it.get("closed_below") or g2 is None or it["id"] == gid or not g2["keep"]:
                continue
            # a garment closed below (a boot: open only at its top) holds what a ray straight down from a point
            # crosses an odd number of times; below its opening's lowest point an even count is out through it (toes
            # through a boot's side: the nearest surface there was the insole, which read them as inside)
            tg = np.array([t for i in g2["keep"] for t in fan(g2["faces"][i])], np.int64)
            top = g2["P"][open_edge([g2["faces"][i] for i in g2["keep"]], g2["P"])][:, 1].min()
            lo, hi = g2["P"][np.unique(tg)].min(0), g2["P"][np.unique(tg)].max(0)
            near = (Pv[:, 1] < top - 0.005) & np.all((Pv >= lo - 0.02) & (Pv <= hi + 0.02), axis=1)
            if near.any():
                k = crossings_below(Pv[near], g2["P"][tg])
                out_v[np.where(near)[0][k % 2 == 0]] = True
        out = np.zeros(len(g["P"]), bool)
        out[vs] = out_v
        g["removed_out"] = [i for i in rem if out[g["faces"][i]].any()]
        g["removed"] = [i for i in rem if not out[g["faces"][i]].any()]
        report.setdefault("removed_out_through", {})[gid] = len(g["removed_out"])
    rv = spec.get("restore_visible")
    if rv:
        # what the rules above removed but one can still see into from some direction (beside a vest's front edge
        # standing off the shirt, up an armhole, under a hem from below) comes back, with the faces round it: a face
        # goes only where no view finds it in front of a cavity (see_qa.py, the same test)
        from see_qa import seen_through
        skip = set(rv.get("not_occluding", ["Hair", "Brows", "Lashes"]))
        restored = {}
        stages = [False] * rv.get("passes", 2) + [True] * rv.get("passes", 2)
        for body_stage in stages:
            vis = [g2["P"][np.array([t for i in g2["keep"] for t in fan(g2["faces"][i])], np.int64)]
                   for gid2, g2 in allg.items() if gid2 not in skip and g2["keep"]]
            # skin comes back only near the openings one looks into (collar, neckline, cuffs): elsewhere restored skin
            # under a garment came through it in the animations
            within = rv.get("body_within", np.inf)
            near_open = (np.minimum(rim_d, collar_d) < within) | (cuff_d < rv.get("cuff_within", within))
            # the garments first (their faces fill a hole over the skin), then the skin where one still sees in; a
            # garment face that came out through the layer over it (beside a vest's armhole) comes back too when one
            # sees into a hole through it: the settling below takes it in under that layer
            rem = [(gid2, kind, i, t) for gid2, g2 in allg.items() if gid2 in rv.get("layers", allg.keys())
                   and (gid2 == "Body") == body_stage
                   for kind in (("removed", "removed_out") if gid2 != "Body" and rv.get("garments_out", True) else ("removed",))
                   for i in g2.get(kind, []) for t in fan(g2["faces"][i])
                   if gid2 != "Body" or near_open[g2["faces"][i]].any()]
            if not rem:
                continue
            hid_T = np.stack([allg[gid2]["P"][np.asarray(t)] for gid2, _, _, t in rem])
            seen, per_view = seen_through(np.concatenate(vis), hid_T, rv.get("px_mm", 2.5) / 1000)
            back = {}
            for k in np.where(seen)[0]:
                back.setdefault(rem[k][0], set()).add(rem[k][2])
            if not back:
                continue
            for gid2, faces_back in back.items():
                g2 = allg[gid2]
                # and the removed faces sharing a corner with them (a slit narrower than a pixel, a view between two)
                ring = set(v for i in faces_back for v in g2["faces"][i])
                faces_back |= {i for i in g2["removed"] if ring.intersection(g2["faces"][i])}
                g2["keep"] = g2["keep"] + sorted(faces_back)
                g2["removed"] = [i for i in g2["removed"] if i not in faces_back]
                g2["removed_out"] = [i for i in g2.get("removed_out", []) if i not in faces_back]
                restored[gid2] = restored.get(gid2, 0) + len(faces_back)
            report.setdefault("restore_passes", []).append({"hole_pixels": int(sum(per_view)), "restored": {k: len(v) for k, v in back.items()}})
        report["restored_visible"] = restored
    keep_body = body_g["keep"]
    # skin left under the clothes (the ring of faces at a rim reaches in past the band, and the band itself) sinks in,
    # deeper the further it lies from the opening: unseen, and it keeps inside as the cloth and the limb turn apart
    sink_b = spec.get("under_sink", {}).get("Body", 0.0)
    if sink_b > 0 and ctx["bind_modelled"]:
        tvb = np.array([t for i in keep_body for t in fan(body_g["faces"][i])], np.int64)
        Nb = vertex_normals(P_body, tvb)
        hidb = body_g.get("hidden", np.zeros(nbody, bool)).copy()
        if mh_dele is not None:
            hidb |= mh_cov
        into = np.minimum(body_g.get("edge_dist", np.full(nbody, np.inf)), np.minimum(rim_d, cuff_d))
        amt = sink_b * np.clip(into / max(band, 1e-6), 0, 1) * hidb
        if spec.get("under_sink_bones"):
            cols = [k for k, nm in enumerate(ctx["names"]) if nm.startswith(tuple(spec["under_sink_bones"]))]
            amt = amt * np.clip(body_g["W"][:, cols].sum(1), 0, 1)
        P_body = P_body - Nb * amt[:, None]
        report["under_sink"] = {"vertices": int((amt > 0).sum()), "max_mm": round(float(amt.max() * 1000), 1)}
    st = spec.get("settle")
    if st:
        # inner layers settled under the outer ones (outer layers first, so a shirt settled under the vest then has
        # the skin settled under it)
        P_body = np.array(P_body, float)
        for pair in st["pairs"]:
            a_id, b_id = pair.split(">")
            gb = allg[b_id]
            if not gb["keep"]:
                continue
            tg = np.array([t for i in gb["keep"] for t in fan(gb["faces"][i])], np.int64)
            n = np.cross(gb["P"][tg[:, 1]] - gb["P"][tg[:, 0]], gb["P"][tg[:, 2]] - gb["P"][tg[:, 0]])
            _, js = skin_tree.query(gb["P"][tg].mean(1))
            n *= np.where(np.einsum("ij,ij->i", n, skinN[js]) >= 0, 1.0, -1.0)[:, None]
            n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
            edge_b = open_edge([gb["faces"][i] for i in gb["keep"]], gb["P"])
            ga = allg[a_id]
            Pa = P_body if a_id == "Body" else ga["P"]
            used = np.unique(np.concatenate([np.asarray(ga["faces"][i]) for i in ga["keep"]]))
            if a_id == "Body" and spec.get("never_hide_bones"):
                cols = [k for k, nm in enumerate(ctx["names"]) if nm.startswith(tuple(spec["never_hide_bones"]))]
                used = used[body_g["W"][used][:, cols].sum(1) <= 0.5]      # the hands and the head stay as they are
            depth = st.get("pair_depth_mm", {}).get(pair, st.get("depth_mm", 1.5)) / 1000
            report.setdefault("settled", {})[pair] = settle_under(Pa, used, gb["P"], tg, n, edge_b, depth)
    skin = spec["skin"]
    images = []
    lm = None
    if skin.get("layout") or any(it.get("procedural") in ("eye", "hair") for it in spec["items"]):
        import skin as sk
        lm = sk.landmarks(P_body0, ctx, garments)
    hair_cards = None
    hair_item = next((it for it in spec["items"] if it.get("procedural") == "hair"), None)
    if hair_item is not None:
        import hair as hr
        tb = np.array([t for i, f in enumerate(ctx["faces"]) if max(f) < nbody for t in fan(f)], np.int64)
        body_d = {"P": np.asarray(P_body0, np.float64), "T": tb, "W": body_g["W"]}
        gh = dict(garments[hair_item["id"]], texture=os.path.join(assets, hair_item["material"]["albedo"]["path"]))
        hat = garments.get(hair_item.get("hair", {}).get("hat", "Hat"))
        if hair_item.get("hair", {}).get("style") == "ponytail":
            # combed back into a ponytail: MakeHuman's shell gives the bundle's shape, the hair is cards
            if os.environ.get("HAIR_DUMP"):
                # the ponytail's inputs for working on hair.py alone (then the build stops)
                import pickle
                with open(os.environ["HAIR_DUMP"], "wb") as fh:
                    pickle.dump((hair_item, gh, body_d, ctx, lm), fh)
                sys.exit(0)
            hdata, report["hair"] = hr.build_ponytail(hair_item, gh, body_d, ctx, lm, hair_item["hair"])
        else:
            hdata, report["hair"] = hr.build_hair(hair_item, gh, hat, body_d, ctx, lm, hair_item.get("hair", {}))
        print("[outfit] hair:", report["hair"], flush=True)
        brow_item = next((it for it in spec["items"] if it.get("procedural") == "brows"), None)
        bdata = None
        if brow_item is not None:
            gb = dict(garments[brow_item["id"]], texture=os.path.join(assets, brow_item["material"]["albedo"]["path"]))
            bp_, ba_ = hr.brow_samples(gb)
            lm["brow_pts"], lm["brow_a"] = (bp_ - lm["mid"]) @ lm["R"].T, ba_     # painted into the skin too
            bdata, report["brows"] = hr.build_brows(brow_item, gb, body_d, ctx, lm, brow_item.get("brows", {}),
                                                    hdata["cells"], hdata["kinds"])
            print("[outfit] brows:", report["brows"], flush=True)
        hair_cards = (hdata, bdata, hair_item, brow_item)
    elif any(it.get("procedural") == "brows" for it in spec["items"]):
        # brows as strand cards under a MakeHuman hairstyle (the anglerka's ponytail): the strand atlas made for the
        # brows alone, in the brows' own colour (brows.colour, else hair.py's default)
        import hair as hr
        brow_item = next(it for it in spec["items"] if it.get("procedural") == "brows")
        bo = brow_item.get("brows", {})
        tb = np.array([t for i, f in enumerate(ctx["faces"]) if max(f) < nbody for t in fan(f)], np.int64)
        body_d = {"P": np.asarray(P_body0, np.float64), "T": tb, "W": body_g["W"]}
        rgba, cells, kinds = hr.atlas(bo.get("atlas_size", 2048), {k: bo[k] for k in ("colour", "grey", "grey_share")
                                                                     if k in bo})
        gb = dict(garments[brow_item["id"]], texture=os.path.join(assets, brow_item["material"]["albedo"]["path"]))
        bp_, ba_ = hr.brow_samples(gb)
        lm["brow_pts"], lm["brow_a"] = (bp_ - lm["mid"]) @ lm["R"].T, ba_
        bdata, report["brows"] = hr.build_brows(brow_item, gb, body_d, ctx, lm, bo, cells, kinds)
        print("[outfit] brows:", report["brows"], flush=True)
        hair_cards = ({"atlas": rgba}, bdata, None, brow_item)
    if skin.get("layout"):
        # V0.3 skin (skin.py): the body's UVs packed anew (head and hands bigger), colour, normal and roughness maps
        # computed per texel from its point on the modelled body
        import skin as sk
        if skin["layout"].get("split_exposed", True):
            # the neck and throat the clothes leave bare: off the torso's island (~1 px/mm) at the head's density
            cloth_ids = [it["id"] for it in spec["items"] if it["id"] in garments
                         and it["id"] not in ("Eyes", "Brows", "Lashes", "Teeth", "Tongue", "Hair")]
            ex = sk.exposed_faces(ctx, np.asarray(P_body0, np.float64), keep_body,
                                  [np.asarray(garments[c]["P"], np.float64) for c in cloth_ids], lm,
                                  skin["layout"].get("exposed", {}))
            report["skin_split"] = {"faces": len(ex), "uv_copies": sk.split_off(ctx, ex), "cloth": cloth_ids}
        VT_old = np.asarray(ctx["VT"], np.float64)
        VT_new, report["skin_layout"] = sk.repack(ctx, skin["layout"])
        skin_opt = dict(skin, hair=hair_item.get("hair", {})) if hair_item is not None else skin
        if spec.get("hands") and ctx["bind_modelled"]:
            skin_opt = dict(skin_opt, hands=spec["hands"])
        pngs, report["skin"] = sk.bake(ctx, P_body0, VT_old, VT_new, skin_opt, assets, lm, out_tex)
        ctx["VT"] = VT_new
        for b in pngs:
            images.append((b, "image/png"))
        materials = [{"name": "skin", "pbrMetallicRoughness": {"baseColorTexture": {"index": 0}, "metallicFactor": 1.0,
                                                                "roughnessFactor": 1.0,
                                                                "metallicRoughnessTexture": {"index": 2}},
                      "normalTexture": {"index": 1}, "occlusionTexture": {"index": 2}}]
    else:
        skin_png = open(os.path.join(assets, skin["albedo"]), "rb").read()
        open(os.path.join(out_tex, "Body_a.png"), "wb").write(skin_png)
        images.append((skin_png, "image/png"))
        materials = [{"name": "skin", "pbrMetallicRoughness": {"baseColorTexture": {"index": 0}, "metallicFactor": 0,
                                                                "roughnessFactor": skin["roughness"]}}]
    # the last say on the weights before they are written (weight_fit still refits the inner layers after): a garment's
    # smoothing among its layer passes was overwritten by the steps after it (the boots' toes and ankles tore in the
    # game's stance: 130 triangles of the 267 over the limit in hold_idle); {"mesh", "iterations"} over the whole mesh,
    # or with "centre" and "radius_m" faded out from that point
    for fs_ in spec.get("final_smooth", []):
        g_ = body_g if fs_["mesh"] == "Body" else garments[fs_["mesh"]]
        if "centre" in fs_:
            n_ = smooth_weights_near(g_, [np.asarray(fs_["centre"], np.float64)], fs_.get("radius_m", 0.08),
                                     fs_["iterations"])
        else:
            smooth_garment_weights(g_, fs_["iterations"])
            n_ = len(g_["W"])
        report.setdefault("final_smooth", []).append({"mesh": fs_["mesh"], "vertices": int(n_)})
    if spec.get("hands") and ctx["bind_modelled"]:
        # realism stage 1 (hands.py): the hands subdivided and sculpted (knuckles, tendons, veins, nails) in the
        # written mesh only; the hidden faces and the cloth's collider keep the body as modelled
        import hands as hd
        Ph, fh, th_, VTh, Wh, kh, report["hands"] = hd.sculpt(np.asarray(P_body, float), ctx["faces"], ctx["fuv"],
                                                              ctx["VT"], body_g["W"], ctx["names"], bd.bind_joints(ctx),
                                                              keep_body, spec["hands"])
        print("[outfit] hands:", report["hands"], flush=True)
        meshes = [bd.skinned_mesh(ctx, kh, Ph, Wh, "Body", 0, faces=fh, fuv=th_, VT=VTh)]
    else:
        meshes = [bd.skinned_mesh(ctx, keep_body, P_body, body_g["W"], "Body", 0)]
    report["body"] = {"faces_kept": len(keep_body), "mh_delete_list_vertices": int(dele[:nbody].sum())}

    # V0.3 hair and brows (hair.py): grown before the skin's bake (they fail fast), one atlas and one material for both
    cards = {}
    if hair_cards:
        hdata, bdata, hair_item, brow_item = hair_cards
        card_item = hair_item if hair_item is not None else brow_item
        Image.fromarray(hdata["atlas"]).save(os.path.join(out_tex, card_item["id"] + "_a.png"))
        mat_hair = len(materials)
        materials.append({"name": card_item["id"].lower(), "pbrMetallicRoughness": {"baseColorTexture": {"index": len(images)},
                                                                   "metallicFactor": 0,
                                                                   "roughnessFactor": card_item["material"].get("roughness", 0.45)},
                          "alphaMode": "MASK", "alphaCutoff": 0.4, "doubleSided": True})
        images.append((hr.png(hdata["atlas"]), "image/png"))
        if hair_item is not None:
            cards[hair_item["id"]] = (hdata, mat_hair)
        if bdata is not None:
            Image.fromarray(hdata["atlas"]).save(os.path.join(out_tex, brow_item["id"] + "_a.png"))
            cards[brow_item["id"]] = (bdata, mat_hair)

    for item in spec["items"]:
        g = garments[item["id"]]
        if item["id"] in cards:
            cd, mat_ = cards[item["id"]]
            fs = [list(t) for t in cd["T"]]
            mesh = bd.skinned_mesh(ctx, list(range(len(fs))), cd["P"], cd["W"], item["id"], mat_, faces=fs, fuv=fs,
                                   VT=cd["UV"])
            meshes.append(mesh)
            report["items"][item["id"]] = {"source": "hair.py", "vertices": mesh["vertices"],
                                           "triangles": int(len(mesh["T"]))}
            g.update(P=cd["P"], faces=fs, fuv=fs, VT=cd["UV"], keep=list(range(len(fs))), removed=[], removed_out=[])
            continue
        if item.get("procedural") == "eye":
            # V0.3 eyes (eyes.py): a ball with a set-back iris under a clear cornea, at the fitted MakeHuman eye
            import eyes as ey
            tb_ = np.array([t for i, f in enumerate(ctx["faces"]) if max(f) < nbody for t in fan(f)], np.int64)
            parts, imgs, mats, report["eyes"] = ey.build(item, g, ctx, lm, out_tex, len(images), len(materials),
                                                         body={"P": np.asarray(P_body0, np.float64), "T": tb_})
            images.extend(imgs)
            materials.extend(mats)
            head = ctx["names"].index("head")
            for name, (P_, T_, UV_, mat_) in parts.items():
                W_ = np.zeros((len(P_), ctx["W"].shape[1]))
                W_[:, head] = 1.0
                fs = [list(t) for t in T_]
                mesh = bd.skinned_mesh(ctx, list(range(len(fs))), P_, W_, name, mat_, faces=fs, fuv=fs, VT=UV_)
                meshes.append(mesh)
                report["items"][name] = {"source": "eyes.py", "vertices": mesh["vertices"],
                                         "triangles": int(len(mesh["T"]))}
                if name == item["id"]:           # the QA files (polygons, cloth input) get the new ball
                    g.update(P=P_, faces=fs, fuv=fs, VT=UV_, keep=list(range(len(fs))), removed=[], removed_out=[])
            continue
        rgb, normal, fx = paint(item, g, ctx, assets, size, out_tex, folds)
        mat = {"name": item["id"].lower(), "pbrMetallicRoughness": {"baseColorTexture": {"index": len(images)},
                                                                     "metallicFactor": 0,
                                                                     "roughnessFactor": item["material"].get("roughness", 0.8)}}
        images.append((png(rgb), "image/png"))
        if normal is not None:
            mat["normalTexture"] = {"index": len(images)}
            images.append((png(normal), "image/png"))
        if "mr" in fx:
            # roughness from the photographed cloth (G); and its threads as an HDRP detail map on TEXCOORD_1
            mat["pbrMetallicRoughness"]["roughnessFactor"] = 1.0
            mat["pbrMetallicRoughness"]["metallicRoughnessTexture"] = {"index": len(images)}
            images.append((png(fx["mr"]), "image/png"))
            mat["extras"] = {"detail_map": dict(
                texture=len(images), texCoord=1, **fx["detail_opt"],
                packing="Unity HDRP detail map, linear (no sRGB): R albedo (0.5 neutral), G normal Y, "
                        "B smoothness (0.5 neutral), A normal X; OpenGL normal; one tile of the photographed cloth "
                        "per UV unit of TEXCOORD_1",
                albedo_scale=1.0, normal_scale=1.0, smoothness_scale=1.0)}
            images.append((png(fx["detail"]), "image/png"))
        if item["material"].get("alpha") == "mask":
            mat["alphaMode"] = "MASK"
            mat["alphaCutoff"] = 0.5
            mat["doubleSided"] = True
        materials.append(mat)
        mesh = bd.skinned_mesh(ctx, g["keep"], g["P"], g["W"], item["id"], len(materials) - 1,
                               faces=g["faces"], fuv=g["fuv"], VT=g["VT"], VT1=g.get("VT1"))
        meshes.append(mesh)
        report["items"][item["id"]] = {"source": item["source"], "vertices": mesh["vertices"],
                                       "triangles": int(len(mesh["T"])), "m_per_uv": g.get("m_per_uv")}
        if "report" in fx:
            report["items"][item["id"]]["photo"] = fx["report"]
    path = os.path.join(out_dir, spec["id"] + ".glb")
    bd.write_glb(path, spec, ctx, meshes, materials, images)
    # the faces removed under the clothes, in the modelled pose: see_qa.py checks that none of them can be seen
    hid = {}
    for gid, g in allg.items():
        for key, rem in ((gid, g.get("removed", [])), (gid + "__out", g.get("removed_out", []))):
            if rem:
                Pg = P_body if gid == "Body" else g["P"]
                tv = np.array([t for i in rem for t in fan(g["faces"][i])], np.int64)
                hid[key] = Pg[tv].astype(np.float32)
    np.savez_compressed(os.path.join(out_dir, "hidden_faces.npz"), **hid)
    # the kept faces of every mesh as polygons (quads where MakeHuman made quads) with their UVs, in the modelled pose:
    # folds.py simulates the cloth on them
    # (whole garments, the faces hidden under other layers too, and the whole body as it was modelled: the collider)
    cin = {}
    for gid, g in allg.items():
        if not g["keep"]:
            continue
        if gid == "Body":
            full = [i for i, f in enumerate(ctx["faces"]) if max(f) < nbody]
        else:
            full = sorted(set(g["keep"]) | set(g.get("removed", [])) | set(g.get("removed_out", [])))
        Pg = P_body0 if gid == "Body" else g["P"]
        fs = [g["faces"][i] for i in full]
        fu = [(ctx["fuv"] if gid == "Body" else g["fuv"])[i] for i in full]
        cin[gid + "/P"] = np.asarray(Pg, np.float32)
        cin[gid + "/n"] = np.array([len(f) for f in fs], np.int32)
        cin[gid + "/f"] = np.concatenate([np.asarray(f) for f in fs]).astype(np.int32)
        cin[gid + "/fuv"] = np.concatenate([np.asarray(u) for u in fu]).astype(np.int32)
        # (MakeHuman's layout: folds.py's maps are made in it, paint() turns them into a relaid one)
        cin[gid + "/VT"] = np.asarray(ctx["VT"] if gid == "Body" else g.get("VT_src", g["VT"]), np.float32)
    np.savez_compressed(os.path.join(out_dir, "cloth_input.npz"), **cin)
    tgt, jpos = ctx["tgt"], ctx["jpos"]
    looks = {it["id"].lower(): it["material"]["render"] for it in spec["items"] if it.get("material", {}).get("render")}
    info = {"id": spec["id"], "sex": spec.get("sex", "M"), "generator": spec["generator"], "generator_version": spec["generator_version"],
            "pelvis_scale": round(float(jpos["pelvis"][1] / tgt["pelvis"]["pos"][1]), 4),
            "meshes": [m["name"] for m in meshes],
            "materials": {m["name"]: {"alpha": m.get("alphaMode") == "MASK", **looks.get(m["name"], {})} for m in materials}}
    json.dump(info, open(os.path.join(out_dir, spec["id"] + ".json"), "w"), indent=1)
    if spec.get("weight_fit"):
        # the skin's weights refitted where the blend brings it out through the shirt in the animations (weight_fit.py:
        # the glb's JOINTS_0/WEIGHTS_0 rewritten, positions and faces kept)
        import weight_fit
        # "passes": the fit again from the weights the last pass left (a vertex no weights over its own and its
        # partner's joints kept under can be held once its joints changed: the collar's skin in Walk_Carry_Loop)
        report["weight_fit"] = weight_fit.fit(path, spec["weight_fit"])
        for _ in range(int(spec["weight_fit"].get("passes", 1)) - 1):
            report.setdefault("weight_fit_more", []).append(weight_fit.fit(path, spec["weight_fit"]))
    report["triangles"] = int(sum(len(m["T"]) for m in meshes))
    report["glb_bytes"] = os.path.getsize(path)
    json.dump(report, open(os.path.join(out_dir, "outfit_report.json"), "w"), indent=1)
    return report


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("spec")
    ap.add_argument("out")
    ap.add_argument("--size", type=int, default=2048)
    ap.add_argument("--folds", default=None, help="folds.py's output folder: fold normal maps and AO for the garments")
    a = ap.parse_args()
    r = build(a.spec, a.out, a.size, a.folds)
    print(json.dumps(r, indent=1))


if __name__ == "__main__":
    main()

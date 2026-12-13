"""Project Precision, the angler V0.2-V0.3: does skin or an inner layer poke through the clothes in the animations?

    python -I tools/angler_factory/cloth_qa.py MODEL.glb [--frames 12] [--out DIR]

For every pair (inner, outer) of meshes the covered vertices are found in the modelled pose: inner vertices within
REACH of the outer layer and behind it (at least 0.5 mm inside along the outer layer's normal), whose partner is not
on the outer layer's open edge (a cuff, a collar, the hem: there the inner layer may show). In every animation frame
each covered vertex's signed distance is measured from its partner: the point of the outer surface nearest to it in
the modelled pose, followed as the same point of the cloth (its triangle and barycentric weights) into every pose; a face's outside is the side away from the inner layer in the modelled pose, or from the skeleton where that layer
is farther than 5 cm). A vertex more than 1 mm outside counts as poking through when it also lies more than 1 mm
outside the outer layer's nearest surface in that frame (outside_nearest: a point deep under a garment, partnered
to a small triangle of a fold, saw that plane turn round in a bend and counted as through while well inside; each
outer triangle's outside is decided once, in the modelled pose, against the whole skin incl. what outfit.py removed
under the clothes, from hidden_faces.npz next to the model). In the modelled pose every inner vertex
within reach is also checked: the line from where it grows (the nearest scalp point for hair, the nearest bone for skin
and cloth) must not cross the outer layer more than 1 mm before the vertex, confirmed the same way (leaving out 1.5 cm next to the
outer layer's open edges, where the order may turn round on purpose: a trouser hem over a boot).

Writes DIR/cloth_qa.json and cloth_qa.md; exit 1 when any frame has a vertex through by more than LIMIT_MM.
"""
import argparse
import json
import os
import sys

import numpy as np
from scipy.spatial import cKDTree

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "assets"))
import rig_qa as rq  # noqa: E402
from clothes import candidates, closest_on_triangles, partner  # noqa: E402,F401

REACH = {"*": 0.05, "Hat": 0.03}   # as outfit.hide_under: a loose vest stands up to 5 cm off the shirt; a brim is no cover
INSIDE = -0.0005
THROUGH = 0.001          # counted as poking through beyond 1 mm
LIMIT_MM = 1.0                # the V0.2 target: nothing through by more than 1 mm
RIM = 0.015                 # the modelled-pose check leaves out this much next to an outer layer's open edge
REVERSED = {("Trousers", "Boots")}   # trouser hems lie over the boots' shafts on purpose: no modelled-pose check
PAIRS = [("Body", "Shirt"), ("Body", "Trousers"), ("Body", "Vest"), ("Body", "Boots"), ("Body", "Hat"),
         ("Trousers", "Shirt"), ("Trousers", "Vest"), ("Shirt", "Vest"), ("Trousers", "Boots"), ("Boots", "Trousers"),
         ("Hair", "Hat")]


def boundary(I, P):
    """Vertices on the mesh's open edges, with the copies a UV seam splits welded back (else every seam is an edge)."""
    _, weld = np.unique(np.round(P / 1e-5).astype(np.int64), axis=0, return_inverse=True)
    weld = weld.ravel()
    W = weld[I]
    e = np.sort(np.concatenate([W[:, [0, 1]], W[:, [1, 2]], W[:, [2, 0]]]), 1)
    e = e[e[:, 0] != e[:, 1]]
    u, c = np.unique(e, axis=0, return_counts=True)
    bw = np.zeros(weld.max() + 1, bool)
    bw[u[c == 1].ravel()] = True
    return bw[weld]


def outward_from(P, I, inner, segs, near=0.05):
    """outward(), but away from the layer under it where that is within near (a vest's armhole lies nearer the arm's
    bone than the torso's, yet its outside faces away from the shirt)."""
    side = outward(P, I, segs)
    c = P[I].mean(1)
    n = np.cross(P[I[:, 1]] - P[I[:, 0]], P[I[:, 2]] - P[I[:, 0]])
    d, j = cKDTree(inner).query(c)
    s2 = np.where(np.einsum("ij,ij->i", n, c - inner[j]) >= 0, 1.0, -1.0)
    return np.where(d < near, s2, side)


def nearest_on_segments(X, segs):
    a, b = segs[:, 0], segs[:, 1]
    ab = b - a
    t = np.clip(np.einsum("tsi,si->ts", X[:, None, :] - a[None], ab) / np.maximum((ab * ab).sum(1), 1e-12), 0, 1)
    q = a[None] + t[..., None] * ab[None]
    k = np.linalg.norm(X[:, None, :] - q, axis=2).argmin(1)
    return q[np.arange(len(X)), k]


def crossing_beyond(A0, X, P, I, radius=0.08):
    """Per point: how far it lies beyond the first place where the segment A0 -> X crosses the mesh (0 = no
    crossing). Moller-Trumbore against the triangles near the point."""
    c = P[I].mean(1)
    tree = cKDTree(c)
    out = np.zeros(len(X))
    for k in range(len(X)):
        near = np.asarray(tree.query_ball_point(X[k], radius), np.int64)
        if not len(near):
            continue
        A, B, C = P[I[near, 0]], P[I[near, 1]], P[I[near, 2]]
        dvec = X[k] - A0[k]
        L = np.linalg.norm(dvec)
        if L < 1e-6:
            continue
        n = dvec / L
        e1, e2 = B - A, C - A
        pv = np.cross(n, e2)
        det = np.einsum("ij,ij->i", e1, pv)
        ok = np.abs(det) > 1e-12
        inv = np.where(ok, 1.0 / np.where(ok, det, 1.0), 0.0)
        tv = A0[k] - A
        u = np.einsum("ij,ij->i", tv, pv) * inv
        qv = np.cross(tv, e1)
        v = (qv @ n) * inv
        t = np.einsum("ij,ij->i", e2, qv) * inv
        hit = ok & (u >= 0) & (v >= 0) & (u + v <= 1) & (t > 0) & (t < L)
        if hit.any():
            out[k] = L - t[hit].min()
    return out


def outward(P, I, segs):
    """+1/-1 per triangle: the sign that turns its winding normal away from the skeleton (the nearest bone segment)
    in this pose. Cloth meshes hold coincident double layers (a collar's band, a lining) facing opposite ways, so
    neither the winding nor the shading normals say which side is out."""
    c = P[I].mean(1)
    n = np.cross(P[I[:, 1]] - P[I[:, 0]], P[I[:, 2]] - P[I[:, 0]])
    a, b = segs[:, 0], segs[:, 1]
    ab = b - a
    t = np.clip(np.einsum("tsi,si->ts", c[:, None, :] - a[None], ab) / np.maximum((ab * ab).sum(1), 1e-12), 0, 1)
    q = a[None] + t[..., None] * ab[None]
    d = np.linalg.norm(c[:, None, :] - q, axis=2)
    k = d.argmin(1)
    away = c - q[np.arange(len(c)), k]
    return np.where(np.einsum("ij,ij->i", n, away) >= 0, 1.0, -1.0)


def signed_depth(Pi, Po, I, cand, side):
    """Signed distance of each inner point to the nearest of its candidate triangles (I[cand], (n, k)), positive
    outside (side: outward(), fixed in the modelled pose)."""
    a, b, c = Po[I[cand, 0]], Po[I[cand, 1]], Po[I[cand, 2]]
    q = closest_on_triangles(Pi[:, None, :], a, b, c)
    dist = np.linalg.norm(Pi[:, None, :] - q, axis=2)
    k = dist.argmin(1)
    r = np.arange(len(Pi))
    n = np.cross(b[r, k] - a[r, k], c[r, k] - a[r, k]) * side[cand[r, k]][:, None]
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
    return np.einsum("ij,ij->i", Pi - q[r, k], n), dist[r, k]


def tracked_depth(Pi, Po, I, tri, bary, side):
    """Signed distance of each inner point from the plane of its partner's triangle at the partner point (the same
    material point of the cloth in any pose: no jumping to another fold, flap or brim)."""
    T = Po[I[tri]]
    q = np.einsum("vk,vkc->vc", bary, T)
    n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]) * side[tri][:, None]
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
    return np.einsum("ij,ij->i", Pi - q, n)


def whole_skin(model_path, meshes, bind):
    """The skin's points and outward normals in the modelled pose, with what outfit.py removed under the clothes put
    back from hidden_faces.npz (as face centres and normals): the kept skin alone has holes exactly under the clothes."""
    P, N = bind["Body"]
    hp = os.path.join(os.path.dirname(os.path.abspath(model_path)), "hidden_faces.npz")
    if not os.path.exists(hp):
        return P, N
    hz = np.load(hp)
    T = np.concatenate([hz[k] for k in ("Body", "Body__out") if k in hz.files]).astype(float)
    if not len(T):
        return P, N
    I = meshes["Body"]["I"]
    # which way the winding turns relative to outwards (the kept faces' corner normals tell)
    kn = np.cross(P[I[:, 1]] - P[I[:, 0]], P[I[:, 2]] - P[I[:, 0]])
    turn = 1.0 if np.einsum("ij,ij->i", kn, N[I].sum(1)).sum() >= 0 else -1.0
    fn = turn * np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
    fn /= np.maximum(np.linalg.norm(fn, axis=1, keepdims=True), 1e-12)
    return np.concatenate([P, T.mean(1)]), np.concatenate([N, fn])


def outer_sides(Po, I, skinP, skinN):
    """+1 or -1 per triangle of the outer mesh: its outside is where its winding's normal turns times this, the side
    that agrees with the nearest skin point's outward normal in the modelled pose (the whole skin: with the skin under
    a vest removed, the nearest skin to its armhole was the inner arm, which turned the vest inside out there). A
    triangle keeps its winding in every pose, so the sign holds in every frame."""
    n = np.cross(Po[I[:, 1]] - Po[I[:, 0]], Po[I[:, 2]] - Po[I[:, 0]])
    _, js = cKDTree(skinP).query(Po[I].mean(1))
    return np.where(np.einsum("ij,ij->i", n, skinN[js]) >= 0, 1.0, -1.0)


def outside_nearest(Pq, Po, I, edge, sides, reach=0.02):
    """Signed distance (m) of each point from the nearest point of the outer mesh within reach, positive outside
    (outer_sides). 0 where that nearest point is farther than reach or on the mesh's open edge itself (beside a hem,
    not through it). Confirms what tracked_depth finds: a point deep under a garment, partnered to a small triangle of
    a fold, saw that triangle's plane turn round in a bend and counted as through while it lay well inside."""
    cand = candidates(I, Po, Pq, k=8)
    tri, bary = partner(Pq, Po, I, cand)
    q = np.einsum("vk,vkc->vc", bary, Po[I[tri]])
    n = sides[tri, None] * np.cross(Po[I[tri, 1]] - Po[I[tri, 0]], Po[I[tri, 2]] - Po[I[tri, 0]])
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
    sd = np.einsum("ij,ij->i", Pq - q, n)
    d = np.linalg.norm(Pq - q, axis=1)
    # beside a hem: the nearest point lies on the open edge's line itself (on a triangle side whose two corners are
    # both on the edge); anywhere else on a rim triangle the point is through it
    e = edge[I[tri]]
    on_rim = np.zeros(len(Pq), bool)
    for x, y, z in ((0, 1, 2), (1, 2, 0), (2, 0, 1)):
        on_rim |= e[:, x] & e[:, y] & (bary[:, z] < 1e-4)
        on_rim |= e[:, x] & (bary[:, y] < 1e-4) & (bary[:, z] < 1e-4)
    return np.where((d < reach) & ~on_rim, sd, 0.0)


def pair_setup(meshes, bind, segs, skinP, skinN, inner, outer):
    """The inner layer's vertices covered by the outer one in the modelled pose, each with its partner point on the
    outer layer's surface (triangle, barycentric weights: the same material point in any pose), and what is already
    through in the modelled pose. Shared with weight_fit.py."""
    Pi = bind[inner][0]
    Po, No = bind[outer]
    edge = boundary(meshes[outer]["I"], Po)
    # one partner per place (a UV seam splits a vertex into copies at one point)
    _, first = np.unique(np.round(Po / 1e-5).astype(np.int64), axis=0, return_index=True)
    d, j = cKDTree(Po[first]).query(Pi, k=3)
    j = first[j]
    depth = np.einsum("vkc,vkc->vk", Pi[:, None, :] - Po[j], No[j]).mean(1)
    covered = (d[:, 0] < REACH.get(outer, REACH["*"])) & (depth < INSIDE) & ~edge[j].any(1)
    used_i = np.zeros(len(Pi), bool)
    used_i[meshes[inner]["I"].ravel()] = True
    covered &= used_i                   # a vertex no triangle uses is not part of the surface
    idx = np.where(covered)[0]
    I = meshes[outer]["I"]
    sides = outer_sides(Po, I, skinP, skinN) if skinP is not None else None
    # loose strands poking out would turn the hat's outside inwards: hair is judged against the scalp (or the head's
    # bone where the scalp under the hat was removed)
    side = outward_from(Po, I, bind["Body"][0] if inner == "Hair" and "Body" in bind else Pi, segs)
    cand = candidates(I, Po, Pi[idx]) if len(idx) else np.zeros((0, 1), np.int64)
    bd_, _ = signed_depth(Pi[idx], Po, I, cand, side) if len(idx) else (np.zeros(0), None)
    # already through in the modelled pose: the line from where the point grows (the nearest scalp point for
    # hair, the nearest bone for skin and cloth) to the point crosses the outer layer more than 1 mm before it
    # ends (hair hanging below a hat's brim is not through it)
    near_out = np.where((d[:, 0] < REACH.get(outer, REACH["*"])) & ~edge[j].any(1))[0]   # not at its hems
    root = (bind["Body"][0][cKDTree(bind["Body"][0]).query(Pi[near_out])[1]] if inner == "Hair" and "Body" in bind
            else nearest_on_segments(Pi[near_out], segs))
    beyond = crossing_beyond(root, Pi[near_out], Po, I) if (inner, outer) not in REVERSED else np.zeros(len(near_out))
    # within 1.5 cm of the outer layer's open edge the order may turn round on purpose (a trouser hem over a
    # boot's shaft): the check covers what lies well inside the outer garment
    if len(near_out) and edge.any():
        de, _ = cKDTree(Po[edge]).query(Pi[near_out])
        beyond = np.where(de > RIM, beyond, 0.0)
    flag = np.where(beyond > THROUGH)[0]
    if len(flag) and "Body" in bind:
        # and really outside the outer layer there (the line from a bone can cross a garment's inward fold)
        sd = outside_nearest(Pi[near_out[flag]], Po, I, edge, sides)
        beyond[flag] = np.where(sd > THROUGH, beyond[flag], 0.0)
    through_bind = int((beyond > THROUGH).sum())
    through_bind_at = [[round(float(x), 3) for x in Pi[v]] for v in near_out[beyond > THROUGH][:10]]
    through_bind_mm = round(float(beyond.max() * 1000), 2) if len(beyond) else 0.0
    ok = bd_ < INSIDE           # behind the surface by both measures (a lining's face can be nearer than the shell)
    tri, bary = partner(Pi[idx[ok]], Po, I, cand[ok]) if ok.any() else (np.zeros(0, int), np.zeros((0, 3)))
    return dict(inner=inner, outer=outer, idx=idx[ok], cand=cand[ok], side=side, bind_depth=bd_[ok], edge=edge,
                tri=tri, bary=bary, sides=sides, through_bind=through_bind, through_bind_at=through_bind_at,
                through_bind_mm=through_bind_mm, dropped=int((~ok).sum()))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("model")
    ap.add_argument("--frames", type=int, default=12)
    ap.add_argument("--out", default=None)
    ap.add_argument("--anims", default=None, help="a glb of clips for this skeleton (the factory's fishing clips) "
                                                  "instead of the shared villager animations (no pelvis scale)")
    ap.add_argument("--lod", type=int, default=0, help="check the game file's coarser level (Body_LOD1, Shirt_LOD1, ...): "
                                                       "a part without that level keeps its full mesh")
    a = ap.parse_args()
    out = a.out or os.path.join(os.path.dirname(os.path.abspath(a.model)), "qa")
    os.makedirs(out, exist_ok=True)
    model = rq.Model(a.model)
    anims = rq.Animations(model.info.get("sex", "M"), a.anims)
    meshes = {m["name"]: m for m in model.meshes}
    if a.lod:
        meshes = {k: meshes.get(f"{k}_LOD{a.lod}", m) for k, m in meshes.items() if "_LOD" not in k}
    else:
        meshes = {k: m for k, m in meshes.items() if "_LOD" not in k}
    pi = model.joints[model.names.index("pelvis")]
    par_world = model.world(model.rest_local)[model.parent[pi]]
    up = np.linalg.inv(par_world[:3, :3]) @ np.array([0.0, 1.0, 0.0])
    up /= np.linalg.norm(up)
    ps = float(model.info.get("pelvis_scale", 1.0)) if not a.anims else 1.0

    def posed_all(local):
        mats, _ = model.skin_matrices(local)
        return {k: model.posed(mats, m) for k, m in meshes.items()}

    bind_local = model.bind_local()
    bind = posed_all(bind_local)
    Wbind = model.world(bind_local)
    segs = np.array([[Wbind[model.parent[ni]][:3, 3], Wbind[ni][:3, 3]] for ni in model.joints
                     if model.parent.get(ni) in model.joints])
    skinP, skinN = whole_skin(a.model, meshes, bind) if "Body" in bind else (None, None)
    pairs = [pair_setup(meshes, bind, segs, skinP, skinN, inner, outer) for inner, outer in PAIRS
             if inner in meshes and outer in meshes]
    rows = {f"{p['inner']}>{p['outer']}": {"covered": int(len(p["idx"])), "not_behind_face": p["dropped"],
                                            "through_in_modelled_pose": p["through_bind"],
                                            "through_in_modelled_pose_at": p["through_bind_at"], "frames": 0, "frames_through": 0,
                                            "worst_mm": 0.0, "worst_at": None, "worst_count": 0,
                                            "by_animation": {}} for p in pairs}
    for name in anims.by_name:
        for f in np.linspace(0, 1, a.frames, endpoint=False):
            local = anims.sample(model, name, f, 1.0)
            t = local[pi][:3, 3]
            local[pi][:3, 3] = t + (ps - 1.0) * np.dot(t, up) * up
            P = posed_all(local)
            for p in pairs:
                key = f"{p['inner']}>{p['outer']}"
                r = rows[key]
                if not len(p["idx"]):
                    continue
                Pi = P[p["inner"]][0][p["idx"]]
                Po, No = P[p["outer"]]
                depth = tracked_depth(Pi, Po, meshes[p["outer"]]["I"], p["tri"], p["bary"], p["side"])
                flag = np.where(depth > THROUGH)[0]
                if len(flag) and p["sides"] is not None:
                    sd = outside_nearest(Pi[flag], Po, meshes[p["outer"]]["I"], p["edge"], p["sides"])
                    depth[flag] = np.where(sd > THROUGH, np.minimum(depth[flag], sd), 0.0)
                through = depth > THROUGH
                worst = float(depth.max() * 1000)
                r["frames"] += 1
                ba = r["by_animation"].setdefault(name, {"worst_mm": -1e9, "max_count": 0})
                ba["worst_mm"] = round(max(ba["worst_mm"], worst), 2)
                ba["max_count"] = max(ba["max_count"], int(through.sum()))
                if through.any():
                    r["frames_through"] += 1
                if worst > r["worst_mm"]:
                    r.update(worst_mm=round(worst, 2), worst_at=f"{name}@{f:.2f}", worst_count=int(through.sum()),
                             worst_where=[round(float(x), 3) for x in bind[p["inner"]][0][p["idx"][int(depth.argmax())]]])
                if through.any():
                    spots = r.setdefault("spots", {})
                    for v in p["idx"][through]:
                        spots[int(v)] = max(spots.get(int(v), 0.0), round(float(depth[list(p["idx"]).index(v)] * 1000), 1))
    ok = all(r["worst_mm"] <= LIMIT_MM and r["through_in_modelled_pose"] == 0 for r in rows.values())
    rep = {"model": a.model, "frames_per_animation": a.frames, "animations": len(anims.by_name),
           "through_mm": THROUGH * 1000, "limit_mm": LIMIT_MM, "pass": ok, "pairs": rows}
    json.dump(rep, open(os.path.join(out, "cloth_qa.json"), "w"), indent=1)
    lines = [f"# Cloth QA: {os.path.basename(a.model)}", "",
             f"{len(anims.by_name)} animations x {a.frames} frames. A covered vertex is 'through' when it lies more "
             f"than {THROUGH * 1000:.0f} mm outside the layer over it. Target: nothing through by more than "
             f"{LIMIT_MM} mm. Result: {'PASS' if ok else 'FAIL'}.", "",
             "| inner > outer | through in the modelled pose | covered vertices | frames with any through | worst mm | "
             "worst frame (vertices through) |",
             "|---|---|---|---|---|---|"]
    for k, r in rows.items():
        lines.append(f"| {k} | {r['through_in_modelled_pose']} | {r['covered']} | {r['frames_through']} / {r['frames']} | "
                     f"{r['worst_mm']} | {r['worst_at']} ({r['worst_count']}) |")
    lines += ["", "## Worst per animation (mm; vertices through in the worst frame)", ""]
    keys = list(rows)
    lines.append("| animation | " + " | ".join(keys) + " |")
    lines.append("|---|" + "---|" * len(keys))
    for name in anims.by_name:
        cells = []
        for k in keys:
            b = rows[k]["by_animation"].get(name)
            cells.append("-" if not b else f"{b['worst_mm']} ({b['max_count']})")
        lines.append(f"| {name} | " + " | ".join(cells) + " |")
    open(os.path.join(out, "cloth_qa.md"), "w", encoding="utf-8").write("\n".join(lines) + "\n")
    print("\n".join(lines[:8 + len(rows)]))
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()

"""Project Precision, the angler V0.3: skin weights refitted where linear blend skinning brings a layer out through the
one over it.

    python -I tools/angler_factory/weight_fit.py MODEL.glb [--pairs Body>Shirt] [--frames 24] [--out OUT.glb]

outfit.hide_under gives the skin left under a shirt the shirt's own weights at the point over it (barycentric), which
holds the two together in most poses, but not where one shirt triangle spans very different weights and the blend
collapses: at the front of the shoulder the upper arm's weight is 0.13 at two corners and 0.5 at the third, and when
the arm reaches forward and up (Fixing_Kneeling, Yes, Idle_Rail_Call) the blended transform there halves the volume
(determinant 0.49). The flat shirt triangle and the skin's blended transform then part by 2-3 mm and the skin comes
through (cloth_qa). Sinking the skin does not help (the collapse flattens the gap along the normal) and cutting it
opens a hole one sees down the collar (see_qa).

The inner point's signed depth under its partner point (cloth_qa's tracked depth: positive outside) is linear in its
own weights in any frame: depth_f(w) = sum_j w_j ((G_f[j] p - q_f) . n_f), with G_f the joints' skinning matrices,
q_f and n_f the partner point and its triangle's normal. Every inner vertex that comes nearer than select_mm to the
outer layer in any sampled frame (each animation at --frames even steps: cloth_qa's 12 are among the 24) gets the
weights closest to its own (least sum of absolute changes, a linear program) over its own joints and those of its
partner triangle's corners that keep it clear_mm under in every one of those frames; when no weights can, those that
keep it deepest. At most four joints stay (the program is solved again over the four strongest). Positions, faces and
the skeleton are unchanged; only the inner mesh's JOINTS_0 and WEIGHTS_0 are rewritten in the glb.
"""
import argparse
import json
import os
import struct
import sys

import numpy as np
from scipy.optimize import linprog

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "assets"))
import rig_qa as rq  # noqa: E402
import cloth_qa as cq  # noqa: E402

DEFAULTS = {"pairs": ["Body>Shirt"], "frames": 24, "select_mm": -0.5, "clear_mm": 1.0, "anims": {},
            "cut_through_mm": None, "cut_keep_from_edge_m": 0.05}


def frames_of(model, frames, extra=None):
    """Skinning matrices of every animation at `frames` even steps (pelvis scaled as cloth_qa does), then of every
    clip in the glbs of extra ({sex: [path, ...]}: the factory's fishing clips for this skeleton, no pelvis scale)."""
    G, names = [], []
    for path in (extra or {}).get(model.info.get("sex", "M"), []):
        clips = rq.Animations(model.info.get("sex", "M"), path)
        for name in clips.by_name:
            for f in np.linspace(0, 1, frames, endpoint=False):
                G.append(model.skin_matrices(clips.sample(model, name, f, 1.0))[0])
                names.append(f"{os.path.basename(path)}:{name}@{f:.3f}")
    anims = rq.Animations(model.info.get("sex", "M"))
    pi = model.joints[model.names.index("pelvis")]
    par_world = model.world(model.rest_local)[model.parent[pi]]
    up = np.linalg.inv(par_world[:3, :3]) @ np.array([0.0, 1.0, 0.0])
    up /= np.linalg.norm(up)
    ps = float(model.info.get("pelvis_scale", 1.0))
    for name in anims.by_name:
        for f in np.linspace(0, 1, frames, endpoint=False):
            local = anims.sample(model, name, f, 1.0)
            t = local[pi][:3, 3]
            local[pi][:3, 3] = t + (ps - 1.0) * np.dot(t, up) * up
            G.append(model.skin_matrices(local)[0])
            names.append(f"{name}@{f:.3f}")
    return np.stack(G), names


def posed_many(G, m, verts=None):
    """Positions of a mesh's vertices (all, or `verts`) in every frame: (F, n, 3)."""
    J = m["J"] if verts is None else m["J"][verts]
    W = m["W"] if verts is None else m["W"][verts]
    P = m["P"] if verts is None else m["P"][verts]
    W = W / np.maximum(W.sum(1, keepdims=True), 1e-9)
    out = np.zeros((len(G), len(P), 3))
    for f0 in range(0, len(G), 16):                         # in slices of frames: (F, n, 4, 4) at once is too big
        g = G[f0:f0 + 16]
        for k in range(J.shape[1]):
            M = g[:, J[:, k]]
            out[f0:f0 + 16] += W[None, :, k, None] * (np.einsum("fnab,nb->fna", M[..., :3, :3], P) + M[..., :3, 3])
    return out


def solve(A, w0, clear):
    """Weights w >= 0, sum 1, with A w <= -clear (every frame) and the least sum |w - w0|; None if none exist."""
    F, k = A.shape
    c = np.r_[np.zeros(k), np.ones(k)]
    I = np.eye(k)
    A_ub = np.r_[np.c_[A, np.zeros((F, k))], np.c_[I, -I], np.c_[-I, -I]]
    b_ub = np.r_[np.full(F, -clear), w0, -w0]
    A_eq = np.r_[np.ones(k), np.zeros(k)][None]
    r = linprog(c, A_ub=A_ub, b_ub=b_ub, A_eq=A_eq, b_eq=[1.0], bounds=[(0, None)] * (2 * k), method="highs")
    return r.x[:k] if r.status == 0 else None


def deepest(A):
    """The weights that keep the point deepest in its worst frame, and that depth."""
    F, k = A.shape
    c = np.r_[np.zeros(k), 1.0]
    A_ub = np.c_[A, -np.ones(F)]
    r = linprog(c, A_ub=A_ub, b_ub=np.zeros(F), A_eq=np.r_[np.ones(k), 0.0][None], b_eq=[1.0],
                bounds=[(0, None)] * k + [(None, None)], method="highs")
    return r.x[:k], float(r.x[k])


def fit_vertex(A, w0, clear):
    """Weights over A's columns (at most four non-zero) for one vertex; returns (w, worst depth after)."""
    w = solve(A, w0, clear)
    if w is None:
        wd, best = deepest(A)
        w = solve(A, w0, max(-best - 1e-5, 0.0) if best < 0 else -best - 1e-5)
        w = wd if w is None else w
    if (w > 1e-5).sum() > 4:
        keep = np.argsort(-w)[:4]
        sub = solve(A[:, keep], w0[keep], clear)
        if sub is None:
            sub, _ = deepest(A[:, keep])
        w = np.zeros_like(w)
        w[keep] = sub
    w = np.where(w > 1e-5, w, 0.0)
    w /= w.sum()
    return w, float((A @ w).max())


def patch_glb(src, dst, mesh_name, J, W):
    """Rewrite one mesh's JOINTS_0/WEIGHTS_0 in a glb (same sizes and types)."""
    raw = open(src, "rb").read()
    jl = struct.unpack_from("<I", raw, 12)[0]
    js = json.loads(raw[20:20 + jl])
    bl = struct.unpack_from("<I", raw, 20 + jl)[0]
    binb = bytearray(raw[28 + jl:28 + jl + bl])
    node = next(n for n in js["nodes"] if n.get("name") == mesh_name and "mesh" in n)
    prim = js["meshes"][node["mesh"]]["primitives"][0]
    for key, arr in (("JOINTS_0", J), ("WEIGHTS_0", W)):
        acc = js["accessors"][prim["attributes"][key]]
        bv = js["bufferViews"][acc["bufferView"]]
        dtype = {5121: np.uint8, 5123: np.uint16, 5126: np.float32}[acc["componentType"]]
        b = np.ascontiguousarray(arr, dtype=dtype).tobytes()
        assert len(b) == acc["count"] * 4 * np.dtype(dtype).itemsize and bv.get("byteStride") in (None, 4 * np.dtype(dtype).itemsize)
        off = bv.get("byteOffset", 0) + acc.get("byteOffset", 0)
        binb[off:off + len(b)] = b
    tmp = dst + ".tmp"
    with open(tmp, "wb") as f:
        f.write(raw[:28 + jl])
        f.write(binb)
        f.write(raw[28 + jl + bl:])
    os.replace(tmp, dst)


def cut_faces_glb(src, dst, mesh_name, keep):
    """Drop one mesh's triangles where keep (one bool per triangle of its first primitive) is False: the kept indices
    are written at the start of the same buffer view and the accessor's count shortened (the rest of the view is left
    unused); vertices stay, so the other attributes are untouched."""
    raw = open(src, "rb").read()
    jl = struct.unpack_from("<I", raw, 12)[0]
    js = json.loads(raw[20:20 + jl])
    bl = struct.unpack_from("<I", raw, 20 + jl)[0]
    binb = bytearray(raw[28 + jl:28 + jl + bl])
    node = next(n for n in js["nodes"] if n.get("name") == mesh_name and "mesh" in n)
    prim = js["meshes"][node["mesh"]]["primitives"][0]
    acc = js["accessors"][prim["indices"]]
    bv = js["bufferViews"][acc["bufferView"]]
    dtype = {5121: np.uint8, 5123: np.uint16, 5125: np.uint32}[acc["componentType"]]
    off = bv.get("byteOffset", 0) + acc.get("byteOffset", 0)
    I = np.frombuffer(bytes(binb[off:off + acc["count"] * np.dtype(dtype).itemsize]), dtype).reshape(-1, 3)
    assert len(I) == len(keep)
    kept = np.ascontiguousarray(I[keep], dtype=dtype).tobytes()
    binb[off:off + len(kept)] = kept
    acc["count"] = int(keep.sum()) * 3
    jb = json.dumps(js, separators=(",", ":")).encode("utf-8")
    jb += b" " * (-len(jb) % 4)
    rest = raw[28 + jl + bl:]
    tmp = dst + ".tmp"
    with open(tmp, "wb") as f:
        f.write(struct.pack("<4sII", b"glTF", 2, 12 + 8 + len(jb) + 8 + bl + len(rest)))
        f.write(struct.pack("<II", len(jb), 0x4E4F534A))
        f.write(jb)
        f.write(struct.pack("<II", bl, 0x004E4942))
        f.write(binb)
        f.write(rest)
    os.replace(tmp, dst)


def open_edge_points(m, P):
    """Points of a mesh's open edges (copies a seam splits welded)."""
    _, weld = np.unique(np.round(P / 1e-5).astype(np.int64), axis=0, return_inverse=True)
    weld = weld.ravel()
    W = weld[m["I"]]
    e = np.sort(np.concatenate([W[:, [0, 1]], W[:, [1, 2]], W[:, [2, 0]]]), 1)
    u, c = np.unique(e, axis=0, return_counts=True)
    Pw = np.zeros((weld.max() + 1, 3))
    Pw[weld] = P
    return Pw[np.unique(u[c == 1])]


def fit(model_path, opt=None, out=None):
    """Refit the inner layers' weights of model_path (opt: DEFAULTS' keys) and write out (default: in place)."""
    o = dict(DEFAULTS, **(opt or {}))
    out = out or model_path
    model = rq.Model(model_path)
    meshes = {m["name"]: m for m in model.meshes}
    mats0, _ = model.skin_matrices(model.bind_local())
    bind = {k: model.posed(mats0, m) for k, m in meshes.items()}
    Wbind = model.world(model.bind_local())
    segs = np.array([[Wbind[model.parent[ni]][:3, 3], Wbind[ni][:3, 3]] for ni in model.joints
                     if model.parent.get(ni) in model.joints])
    skinP, skinN = cq.whole_skin(model_path, meshes, bind)
    G, fnames = frames_of(model, o["frames"], o.get("anims"))
    rep = {"frames": len(G), "select_mm": o["select_mm"], "clear_mm": o["clear_mm"], "pairs": {}}
    changed = {}
    cut = {}
    for key in o["pairs"]:
        inner, outer = key.split(">")
        p = cq.pair_setup(meshes, bind, segs, skinP, skinN, inner, outer)
        mi, mo = meshes[inner], meshes[outer]
        idx, tri, bary, side = p["idx"], p["tri"], p["bary"], p["side"]
        cv, inv = np.unique(mo["I"][tri], return_inverse=True)      # the partner triangles' corners only
        T = posed_many(G, mo, cv)[:, inv.reshape(-1, 3)]             # F, n, 3, 3
        q = np.einsum("nk,fnkc->fnc", bary, T)
        n = np.cross(T[:, :, 1] - T[:, :, 0], T[:, :, 2] - T[:, :, 0]) * side[tri][None, :, None]
        n /= np.maximum(np.linalg.norm(n, axis=2, keepdims=True), 1e-12)
        Pi = posed_many(G, mi, idx)
        depth = np.einsum("fnc,fnc->fn", Pi - q, n)
        worst = depth.max(0)
        sel = np.where(worst > o["select_mm"] / 1000)[0]
        rows = []
        for s in sel:
            v = int(idx[s])
            corners = mo["I"][tri[s]]
            js_ = sorted({int(j) for j, w in zip(mi["J"][v], mi["W"][v]) if w > 0}
                         | {int(j) for c in corners for j, w in zip(mo["J"][c], mo["W"][c]) if w > 0})
            pv = mi["P"][v]
            Gj = G[:, js_]                                           # F, k, 4, 4
            A = np.einsum("fjc,fc->fj", np.einsum("fjab,b->fja", Gj[..., :3, :3], pv) + Gj[..., :3, 3] - q[:, s, None, :],
                          n[:, s])
            w0 = np.zeros(len(js_))
            for j, w in zip(mi["J"][v], mi["W"][v]):
                if w > 0:
                    w0[js_.index(int(j))] += w
            w0 /= w0.sum()
            w, after = fit_vertex(A, w0, o["clear_mm"] / 1000)
            nz = np.argsort(-w)[:4]
            Jn = np.zeros(4, np.int64)
            Wn = np.zeros(4)
            for k, c in enumerate(nz):
                if w[c] > 0:
                    Jn[k], Wn[k] = js_[c], w[c]
            changed.setdefault(inner, {})[v] = (Jn, Wn)
            mi["J"][v], mi["W"][v] = Jn, Wn
            rows.append({"vertex": v, "before_mm": round(float(worst[s] * 1000), 2), "after_mm": round(after * 1000, 2),
                         "worst_frame": fnames[int(depth[:, s].argmax())],
                         "change": round(float(np.abs(w - w0).sum()), 3),
                         "weights": {model.names[js_[c]]: round(float(w[c]), 3) for c in nz if w[c] > 0}})
        if o.get("cut_through_mm") is not None:
            # what no weights keep under (the outer triangle itself folds over: the front of the shoulder when the arm
            # reaches forward) is cut out of the inner layer, but only away from the outer layer's open edges (a
            # collar, a cuff, an armhole: one would look into the hole there); see_qa checks the result
            from scipy.spatial import cKDTree
            edge_d, _ = cKDTree(open_edge_points(mo, bind[outer][0])).query(bind[inner][0][[r["vertex"] for r in rows]]) \
                if rows else (np.zeros(0), None)
            bad = [r["vertex"] for r, d in zip(rows, edge_d)
                   if r["after_mm"] > o["cut_through_mm"] and d > o["cut_keep_from_edge_m"]]
            kept_near_edge = [r["vertex"] for r, d in zip(rows, edge_d)
                              if r["after_mm"] > o["cut_through_mm"] and d <= o["cut_keep_from_edge_m"]]
            if bad:
                cut.setdefault(inner, set()).update(bad)
            rows_cut = {"cut_vertices": bad, "through_kept_near_open_edge": kept_near_edge}
        else:
            rows_cut = {}
        rep["pairs"][key] = {"covered": int(len(idx)), "refitted": len(rows), **rows_cut,
                             "worst_before_mm": round(float(worst.max() * 1000), 2),
                             "worst_after_mm": round(max([r["after_mm"] for r in rows] +
                                                         [float(np.delete(worst, sel).max() * 1000) if len(sel) < len(worst) else -1e9]), 2),
                             "vertices": rows}
    src = model_path
    for inner in changed:
        patch_glb(src, out, inner, meshes[inner]["J"], meshes[inner]["W"])
        src = out
    if src != out:
        import shutil
        shutil.copy(src, out)
        src = out
    for inner, verts in cut.items():
        I = meshes[inner]["I"]
        keep = ~np.isin(I, sorted(verts)).any(1)
        cut_faces_glb(src, out, inner, keep)
        rep.setdefault("cut_faces", {})[inner] = int((~keep).sum())
    return rep


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("model")
    ap.add_argument("--pairs", default=",".join(DEFAULTS["pairs"]))
    ap.add_argument("--frames", type=int, default=DEFAULTS["frames"])
    ap.add_argument("--select", type=float, default=DEFAULTS["select_mm"])
    ap.add_argument("--clear", type=float, default=DEFAULTS["clear_mm"])
    ap.add_argument("--out", default=None)
    a = ap.parse_args()
    rep = fit(a.model, {"pairs": a.pairs.split(","), "frames": a.frames, "select_mm": a.select, "clear_mm": a.clear}, a.out)
    print(json.dumps(rep, indent=1))


if __name__ == "__main__":
    main()

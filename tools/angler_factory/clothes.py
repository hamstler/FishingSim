"""Project Precision, the angler: clothes (V0.2) fitted to the factory's body.

MakeHuman clothes (CC0, makehuman_system_assets: .mhclo + .obj + normal/ao maps) are fitted with their own anchors:
every garment vertex = w1 b1 + w2 b2 + w3 b3 + offset * scale, the b's being morphed base-mesh vertices (mostly the
"tights" helper), the offset scaled per axis by the ratio of two base-mesh distances (x_scale/y_scale/z_scale lines).
No MakeHuman code is used: this is the file format, implemented here.

Skin weights: every garment vertex takes the smoothed body weights of the skin nearest to it (skin_weights_at), so
cloth and skin move with the same weights.

Functions only; tools/angler_factory/outfit.py puts an outfit together from a spec.
"""
import os

import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree

DEFAULT_ASSETS = os.environ.get("ANGLER_ASSETS", "X:/Gra/angler-factory-src/mh_assets")


def parse_mhclo(path):
    refs, wts, offs, delete = [], [], [], []
    scales, meta = {}, {}
    mode = None
    for raw in open(path, encoding="utf-8", errors="replace"):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        p = line.split()
        if p[0] == "verts":
            mode = "verts"
            continue
        if p[0] == "delete_verts":
            mode = "delete"
            continue
        if mode == "verts" and len(p) == 9:
            refs.append([int(x) for x in p[:3]])
            wts.append([float(x) for x in p[3:6]])
            offs.append([float(x) for x in p[6:9]])
            continue
        if mode == "verts" and len(p) == 1 and p[0].isdigit():
            refs.append([int(p[0])] * 3)
            wts.append([1.0, 0.0, 0.0])
            offs.append([0.0, 0.0, 0.0])
            continue
        if mode == "delete":
            k = 0
            while k < len(p):
                if k + 2 < len(p) and p[k + 1] == "-":
                    delete.extend(range(int(p[k]), int(p[k + 2]) + 1))
                    k += 3
                elif p[k].isdigit():
                    delete.append(int(p[k]))
                    k += 1
                else:
                    break
            if p and not p[0].isdigit():
                mode = None
            else:
                continue
        if p[0] in ("x_scale", "y_scale", "z_scale"):
            scales[p[0][0]] = (int(p[1]), int(p[2]), float(p[3]))
        elif len(p) >= 2:
            meta[p[0]] = " ".join(p[1:])
    return dict(refs=np.array(refs), wts=np.array(wts), offs=np.array(offs), scales=scales,
                delete=np.array(sorted(set(delete)), np.int64), meta=meta, dir=os.path.dirname(path))


def load_garment(assets, name):
    """name: "clothes/<id>", "hair/<id>", "eyes/low-poly", ... (a bare id means clothes/<id>)."""
    rel = name if "/" in name else "clothes/" + name
    folder = os.path.join(assets, *rel.split("/"))
    name = rel.split("/")[-1]
    mhclo = [f for f in os.listdir(folder) if f.endswith(".mhclo")][0]
    clo = parse_mhclo(os.path.join(folder, mhclo))
    obj = os.path.join(folder, clo["meta"].get("obj_file", name + ".obj"))
    VT, faces, fuv, nverts = [], [], [], 0
    for line in open(obj, encoding="utf-8", errors="replace"):
        if line.startswith("v "):
            nverts += 1
        elif line.startswith("vt "):
            VT.append([float(x) for x in line.split()[1:3]])
        elif line.startswith("f "):
            idx = [q.split("/") for q in line.split()[1:]]
            faces.append([int(q[0]) - 1 for q in idx])
            fuv.append([int(q[1]) - 1 if len(q) > 1 and q[1] else 0 for q in idx])
    assert nverts == len(clo["refs"]), (name, nverts, len(clo["refs"]))
    clo.update(name=name, VT=np.array(VT), faces=faces, fuv=fuv, folder=folder)
    mat = os.path.join(folder, clo["meta"].get("material", name + ".mhmat"))
    tex = {}
    if os.path.exists(mat):
        for line in open(mat, encoding="utf-8", errors="replace"):
            p = line.split()
            if len(p) == 2 and p[0].endswith("Texture"):
                tex[p[0]] = os.path.join(folder, p[1])
    clo["textures"] = tex
    return clo


def fit(clo, V):
    """Garment vertices on the morphed base mesh V (all vertices incl. helpers, any units: the offsets scale by
    ratios of V's own distances)."""
    s = np.ones(3)
    for k, axis in (("x", 0), ("y", 1), ("z", 2)):
        if k in clo["scales"]:
            a, b, ref = clo["scales"][k]
            s[axis] = abs(V[a, axis] - V[b, axis]) / ref
    return np.einsum("vk,vkd->vd", clo["wts"], V[clo["refs"]]) + clo["offs"] * s


def skin_weights_at(P, V, W_body, nbody, k=4):
    """Weights for points near the body (a garment in the modelled pose, where the arms stand off the torso): the
    inverse-distance blend of the k nearest body vertices, so cloth moves like the skin under it. (The anchors'
    helper vertices are no good here: the tights helper does not follow the sole, and the heel of a boot took the
    calf's and toes' weights.)"""
    d, j = cKDTree(V[:nbody]).query(P, k=k)
    w = 1.0 / np.maximum(d, 1e-6) ** 2
    w /= w.sum(1, keepdims=True)
    W = np.einsum("hk,hkb->hb", w, W_body[j])
    return W / np.maximum(W.sum(1, keepdims=True), 1e-12)


def closest_on_triangles(p, a, b, c):
    """Closest points on triangles (a, b, c) to points p (all (..., 3)); Ericson, Real-Time Collision Detection 5.1.5."""
    ab, ac, ap = b - a, c - a, p - a
    d1 = np.einsum("...i,...i", ab, ap)
    d2 = np.einsum("...i,...i", ac, ap)
    bp = p - b
    d3 = np.einsum("...i,...i", ab, bp)
    d4 = np.einsum("...i,...i", ac, bp)
    cp = p - c
    d5 = np.einsum("...i,...i", ab, cp)
    d6 = np.einsum("...i,...i", ac, cp)
    va = d3 * d6 - d5 * d4
    vb = d5 * d2 - d1 * d6
    vc = d1 * d4 - d3 * d2
    den = np.where(np.abs(va + vb + vc) < 1e-18, 1e-18, va + vb + vc)
    v = vb / den
    w = vc / den
    res = a + ab * v[..., None] + ac * w[..., None]                        # inside the face
    with np.errstate(divide="ignore", invalid="ignore"):
        t_ab = np.clip(d1 / (d1 - d3), 0, 1)
        t_ac = np.clip(d2 / (d2 - d6), 0, 1)
        t_bc = np.clip((d4 - d3) / ((d4 - d3) + (d5 - d6)), 0, 1)
    e_ab = a + ab * np.nan_to_num(t_ab)[..., None]
    e_ac = a + ac * np.nan_to_num(t_ac)[..., None]
    e_bc = b + (c - b) * np.nan_to_num(t_bc)[..., None]
    m = (vc <= 0) & (d1 >= 0) & (d3 <= 0)
    res = np.where(m[..., None], e_ab, res)
    m = (vb <= 0) & (d2 >= 0) & (d6 <= 0)
    res = np.where(m[..., None], e_ac, res)
    m = (va <= 0) & ((d4 - d3) >= 0) & ((d5 - d6) >= 0)
    res = np.where(m[..., None], e_bc, res)
    res = np.where(((d1 <= 0) & (d2 <= 0))[..., None], a, res)
    res = np.where(((d3 >= 0) & (d4 <= d3))[..., None], b, res)
    res = np.where(((d6 >= 0) & (d5 <= d6))[..., None], c, res)
    return res


def partner(Pi, Po, I, cand):
    """The closest point on the outer surface in the modelled pose: its triangle and barycentric weights."""
    a, b, c = Po[I[cand, 0]], Po[I[cand, 1]], Po[I[cand, 2]]
    q = closest_on_triangles(Pi[:, None, :], a, b, c)
    k = np.linalg.norm(Pi[:, None, :] - q, axis=2).argmin(1)
    r = np.arange(len(Pi))
    t = cand[r, k]
    A, B, C, Q = a[r, k], b[r, k], c[r, k], q[r, k]
    v0, v1, v2 = B - A, C - A, Q - A
    d00, d01, d11 = (v0 * v0).sum(1), (v0 * v1).sum(1), (v1 * v1).sum(1)
    d20, d21 = (v2 * v0).sum(1), (v2 * v1).sum(1)
    den = np.maximum(d00 * d11 - d01 * d01, 1e-18)
    v = (d11 * d20 - d01 * d21) / den
    w = (d00 * d21 - d01 * d20) / den
    return t, np.c_[1 - v - w, v, w]


def candidates(I, Po_bind, Pi_bind, k=12):
    """For each inner point the triangles around its k nearest outer vertices (padded by repetition)."""
    from collections import defaultdict
    touch = defaultdict(list)
    for t, tri in enumerate(I):
        for v in tri:
            touch[int(v)].append(t)
    used = np.unique(np.asarray(I).ravel())          # only vertices some triangle uses
    _, j = cKDTree(Po_bind[used]).query(Pi_bind, k=k)
    j = used[j]
    out = []
    for row in j:
        s = sorted({t for v in row for t in touch.get(int(v), [])})
        out.append(s)
    width = max(len(s) for s in out)
    return np.array([s + [s[0]] * (width - len(s)) for s in out], np.int64)


def surface_weights(P, V, I, W_src):
    """Weights at the points of a surface (triangles I over V, weights W_src) nearest to P: the barycentric blend of
    the triangle's three vertices, so a garment takes exactly the weight field of the skin under it (the k nearest
    vertices mixed the buttock's and the thigh's weights: the trousers tore at the seat when the angler sat)."""
    cand = candidates(I, V, P, k=8)
    tri, bary = partner(P, V, I, cand)
    bary = np.clip(bary, 0, None)
    bary /= np.maximum(bary.sum(1, keepdims=True), 1e-12)
    Wt = np.einsum("vk,vkb->vb", bary, W_src[I[tri]])
    return Wt / np.maximum(Wt.sum(1, keepdims=True), 1e-12)


def components(faces, n):
    rows, cols = [], []
    for f in faces:
        for i in range(len(f)):
            rows.append(f[i])
            cols.append(f[(i + 1) % len(f)])
    A = coo_matrix((np.ones(len(rows)), (rows, cols)), shape=(n, n))
    return connected_components(A, directed=False)[1]

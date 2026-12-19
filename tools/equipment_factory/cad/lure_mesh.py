"""Mesh kit for the lure factory (numpy, millimetres).

Frame of every lure (the glTF frame, so the GLB needs no axis swap): +Y up, +Z forward (the nose, towards the line),
+X the lure's left side. Units in this module are millimetres; the GLB writer scales to metres.

What lives here:
  Mesh            triangles + optional UV + a material key
  grid()          a (nu, nv) grid of points -> triangles (periodic in v, poles collapsed)
  sweep()/tube()  a section swept along a 3D centreline with rotation-minimising frames (wire parts)
  smooth_joins()  rounds kinks of a centreline at given indices (a bend formed with pliers, radius ~ wire size)
  from_shape()    tessellates a build123d/OCC shape (stamped blanks, lips, revolved bodies)
  write_glb()     a node tree (pivots with TRS, meshes in pivot space, named materials, extras) as one GLB

Wire parts are swept here rather than in OCC on purpose: the reel's bail sweep took ~75 s and came out an invalid
solid (VISUAL_QA V0.2), while a wire's geometry is fully defined by its centreline and section, which this module
evaluates exactly to a chosen chord tolerance."""
import json
import math
import os
import struct

import numpy as np

# tessellation of wire parts for the game LODs: LURE_TESS < 1 keeps that share of a centreline's points (by index, so
# bends formed with dense points stay denser), sqrt(LURE_TESS) of the section's sides (at least 5, 4 below 0.15) and
# of a round cap's rings; hardware tables use it too (split rings, barbs); 1 = master
TESS = float(os.environ.get("LURE_TESS", "1"))


class Mesh:
    def __init__(self, V, F, UV=None, mat="default", name="mesh"):
        self.V = np.asarray(V, np.float64).reshape(-1, 3)
        self.F = np.asarray(F, np.int64).reshape(-1, 3)
        self.UV = None if UV is None else np.asarray(UV, np.float64).reshape(-1, 2)
        self.mat = mat
        self.name = name

    def copy(self):
        return Mesh(self.V.copy(), self.F.copy(), None if self.UV is None else self.UV.copy(), self.mat, self.name)

    def transformed(self, M):
        """M: 4x4 (or 3x4) affine in mm."""
        M = np.asarray(M, float)
        V = self.V @ M[:3, :3].T + M[:3, 3]
        F = self.F
        if np.linalg.det(M[:3, :3]) < 0:
            F = F[:, ::-1]
        return Mesh(V, F, self.UV, self.mat, self.name)

    def moved(self, d):
        m = self.copy()
        m.V = m.V + np.asarray(d, float)
        return m

    @property
    def tris(self):
        return len(self.F)

    def bbox(self):
        return self.V.min(axis=0), self.V.max(axis=0)

    def volume(self):
        """Signed volume (mm3) of a closed, outward-facing mesh."""
        a, b, c = self.V[self.F[:, 0]], self.V[self.F[:, 1]], self.V[self.F[:, 2]]
        return float(np.einsum("ij,ij->i", a, np.cross(b, c)).sum() / 6.0)

    def area(self):
        a, b, c = self.V[self.F[:, 0]], self.V[self.F[:, 1]], self.V[self.F[:, 2]]
        return float(np.linalg.norm(np.cross(b - a, c - a), axis=1).sum() / 2.0)


def merge(meshes, mat=None, name=None):
    meshes = [m for m in meshes if m is not None and len(m.F)]
    Vs, Fs, UVs = [], [], []
    off = 0
    has_uv = any(m.UV is not None for m in meshes)
    for m in meshes:
        Vs.append(m.V)
        Fs.append(m.F + off)
        if has_uv:
            UVs.append(m.UV if m.UV is not None else np.zeros((len(m.V), 2)))
        off += len(m.V)
    return Mesh(np.vstack(Vs), np.vstack(Fs), np.vstack(UVs) if has_uv else None,
                mat or meshes[0].mat, name or meshes[0].name)


# ------------------------------------------------------------------ frames and transforms

def rot(axis, deg):
    a = np.asarray(axis, float)
    a = a / np.linalg.norm(a)
    t = math.radians(deg)
    c, s = math.cos(t), math.sin(t)
    x, y, z = a
    return np.array([[c + x * x * (1 - c), x * y * (1 - c) - z * s, x * z * (1 - c) + y * s],
                     [y * x * (1 - c) + z * s, c + y * y * (1 - c), y * z * (1 - c) - x * s],
                     [z * x * (1 - c) - y * s, z * y * (1 - c) + x * s, c + z * z * (1 - c)]])


def affine(R=None, t=(0, 0, 0)):
    M = np.eye(4)
    if R is not None:
        M[:3, :3] = R
    M[:3, 3] = t
    return M


def basis_from(y_axis, x_hint):
    """A rotation whose local +Y is y_axis and local +X lies as close to x_hint as possible."""
    y = np.asarray(y_axis, float)
    y /= np.linalg.norm(y)
    x = np.asarray(x_hint, float)
    x = x - y * (x @ y)
    x /= np.linalg.norm(x)
    z = np.cross(x, y)
    return np.stack([x, y, z], axis=1)


def quat_from_matrix(R):
    """(x, y, z, w) of a rotation matrix."""
    R = np.asarray(R, float)
    t = np.trace(R)
    if t > 0:
        s = math.sqrt(t + 1.0) * 2
        w = 0.25 * s
        x = (R[2, 1] - R[1, 2]) / s
        y = (R[0, 2] - R[2, 0]) / s
        z = (R[1, 0] - R[0, 1]) / s
    elif R[0, 0] > R[1, 1] and R[0, 0] > R[2, 2]:
        s = math.sqrt(1.0 + R[0, 0] - R[1, 1] - R[2, 2]) * 2
        w = (R[2, 1] - R[1, 2]) / s
        x = 0.25 * s
        y = (R[0, 1] + R[1, 0]) / s
        z = (R[0, 2] + R[2, 0]) / s
    elif R[1, 1] > R[2, 2]:
        s = math.sqrt(1.0 + R[1, 1] - R[0, 0] - R[2, 2]) * 2
        w = (R[0, 2] - R[2, 0]) / s
        x = (R[0, 1] + R[1, 0]) / s
        y = 0.25 * s
        z = (R[1, 2] + R[2, 1]) / s
    else:
        s = math.sqrt(1.0 + R[2, 2] - R[0, 0] - R[1, 1]) * 2
        w = (R[1, 0] - R[0, 1]) / s
        x = (R[0, 2] + R[2, 0]) / s
        y = (R[1, 2] + R[2, 1]) / s
        z = 0.25 * s
    q = np.array([x, y, z, w])
    return (q / np.linalg.norm(q)).tolist()


# ------------------------------------------------------------------ grids

def grid(P, closed_v=True, pole_start=False, pole_end=False, uv=None):
    """P: (nu, nv, 3). Rows run along u, columns round v. Poles: row 0 / row -1 collapsed to its mean point.
    Faces wind so that a surface whose v runs anticlockwise round +u's direction faces outwards. With closed_v the
    seam column is duplicated so the UVs stay continuous (u in [0, 1], v in [0, 1])."""
    P = np.asarray(P, float)
    nu, nv, _ = P.shape
    if closed_v:
        P = np.concatenate([P, P[:, :1]], axis=1)
    cols = P.shape[1]
    if uv is None:
        uu, vv = np.meshgrid(np.linspace(0, 1, nu), np.linspace(0, 1, cols), indexing="ij")
        uv = np.stack([uu, vv], axis=-1)
    V = P.reshape(-1, 3).copy()
    UV = np.asarray(uv, float).reshape(-1, 2).copy()
    if pole_start:
        V[:cols] = P[0].mean(axis=0)
    if pole_end:
        V[-cols:] = P[-1].mean(axis=0)
    idx = np.arange(nu * cols).reshape(nu, cols)
    a = idx[:-1, :-1].ravel()
    b = idx[1:, :-1].ravel()
    c = idx[1:, 1:].ravel()
    d = idx[:-1, 1:].ravel()
    F = np.concatenate([np.stack([a, c, b], 1), np.stack([a, d, c], 1)])
    # drop the faces collapsed by the poles
    good = (V[F[:, 0]] != V[F[:, 1]]).any(1) & (V[F[:, 1]] != V[F[:, 2]]).any(1) & (V[F[:, 0]] != V[F[:, 2]]).any(1)
    return Mesh(V, F[good], UV)


# ------------------------------------------------------------------ centrelines

def resample(path, step):
    P = np.asarray(path, float)
    seg = np.linalg.norm(np.diff(P, axis=0), axis=1)
    s = np.concatenate([[0], np.cumsum(seg)])
    n = max(2, int(math.ceil(s[-1] / step)) + 1)
    t = np.linspace(0, s[-1], n)
    return np.stack([np.interp(t, s, P[:, k]) for k in range(3)], axis=1), t


def arc_points(centre, e1, e2, radius, a0, a1, n):
    """Points on the circle centre + r (cos a e1 + sin a e2), a from a0 to a1 (radians)."""
    a = np.linspace(a0, a1, n)
    c, e1, e2 = (np.asarray(v, float) for v in (centre, e1, e2))
    return c + radius * (np.cos(a)[:, None] * e1 + np.sin(a)[:, None] * e2)


def helix_points(centre, axis, e1, radius, pitch, a0, a1, n):
    """A helix round `axis` (unit) through centre: radius, axial advance `pitch` per turn (signed)."""
    ax = np.asarray(axis, float)
    ax /= np.linalg.norm(ax)
    e1 = np.asarray(e1, float)
    e1 = e1 - ax * (e1 @ ax)
    e1 /= np.linalg.norm(e1)
    e2 = np.cross(ax, e1)
    a = np.linspace(a0, a1, n)
    return (np.asarray(centre, float) + radius * (np.cos(a)[:, None] * e1 + np.sin(a)[:, None] * e2)
            + (pitch * a / (2 * math.pi))[:, None] * ax)


def join(*pieces):
    """Concatenates centreline pieces, dropping a repeated joint point. Returns (path, joint indices)."""
    out = [np.asarray(pieces[0], float)]
    joints = []
    for p in pieces[1:]:
        p = np.asarray(p, float)
        if np.linalg.norm(p[0] - out[-1][-1]) < 1e-9:
            p = p[1:]
        joints.append(sum(len(o) for o in out) - 1)
        out.append(p)
    return np.vstack(out), joints


def smooth_joins(path, joints, radius, step=None):
    """Resamples the path evenly and rounds it near each joint: a Gaussian average over +-radius of arc length,
    faded in and out, so a kink becomes a bend of about that radius and the rest stays exact."""
    P = np.asarray(path, float)
    seg = np.linalg.norm(np.diff(P, axis=0), axis=1)
    s = np.concatenate([[0], np.cumsum(seg)])
    sj = [s[j] for j in joints]
    step = step or radius / 6.0
    n = max(2, int(math.ceil(s[-1] / step)) + 1)
    t = np.unique(np.concatenate([np.linspace(0, s[-1], n), s]))
    Q = np.stack([np.interp(t, s, P[:, k]) for k in range(3)], axis=1)
    out = Q.copy()
    sig = radius * 0.7
    for sj0 in sj:
        near = np.abs(t - sj0) < 2.5 * radius
        for i in np.nonzero(near)[0]:
            w = np.exp(-0.5 * ((t - t[i]) / sig) ** 2)
            w[np.abs(t - t[i]) > 2.2 * sig] = 0
            # keep the end points exact
            if t[i] < 2.2 * sig or t[i] > t[-1] - 2.2 * sig:
                continue
            avg = (w[:, None] * Q).sum(0) / w.sum()
            fade = 0.5 + 0.5 * math.cos(math.pi * min(1.0, abs(t[i] - sj0) / (2.5 * radius)))
            out[i] = out[i] * (1 - fade) + avg * fade
    return out


def rmf(P, up=None):
    """Rotation-minimising frames (double reflection, Wang et al. 2008) along a polyline: T, N, B per point."""
    P = np.asarray(P, float)
    n = len(P)
    T = np.zeros_like(P)
    T[1:-1] = P[2:] - P[:-2]
    T[0] = P[1] - P[0]
    T[-1] = P[-1] - P[-2]
    T /= np.linalg.norm(T, axis=1)[:, None]
    N = np.zeros_like(P)
    u = np.asarray(up if up is not None else (0, 1, 0), float)
    if abs(u @ T[0]) > 0.95:
        u = np.array([1.0, 0, 0]) if abs(T[0][0]) < 0.9 else np.array([0, 0, 1.0])
    N[0] = u - T[0] * (u @ T[0])
    N[0] /= np.linalg.norm(N[0])
    for i in range(n - 1):
        v1 = P[i + 1] - P[i]
        c1 = v1 @ v1
        if c1 < 1e-18:
            N[i + 1] = N[i]
            continue
        rL = N[i] - (2 / c1) * (v1 @ N[i]) * v1
        tL = T[i] - (2 / c1) * (v1 @ T[i]) * v1
        v2 = T[i + 1] - tL
        c2 = v2 @ v2
        N[i + 1] = rL - (2 / c2) * (v2 @ rL) * v2 if c2 > 1e-18 else rL
        N[i + 1] /= np.linalg.norm(N[i + 1])
    B = np.cross(T, N)
    return T, N, B


def circle2d(r, n):
    a = np.linspace(0, 2 * math.pi, n, endpoint=False)
    return np.stack([r * np.cos(a), r * np.sin(a)], 1)


def rounded_rect2d(w, h, rc, n=8):
    """Closed outline w (first axis) x h, corner radius rc, anticlockwise; n = 0: the plain rectangle (game LODs)."""
    if n == 0:
        return np.array([(w / 2, h / 2), (-w / 2, h / 2), (-w / 2, -h / 2), (w / 2, -h / 2)])
    rc = min(rc, w / 2 - 1e-6, h / 2 - 1e-6)
    pts = []
    for cx, cy, a0 in ((w / 2 - rc, h / 2 - rc, 0), (-w / 2 + rc, h / 2 - rc, 90), (-w / 2 + rc, -h / 2 + rc, 180),
                       (w / 2 - rc, -h / 2 + rc, 270)):
        for k in range(n + 1):
            a = math.radians(a0 + 90 * k / n)
            pts.append((cx + rc * math.cos(a), cy + rc * math.sin(a)))
    return np.array(pts)


def sweep(path, section, caps=("round", "round"), up=None, twist=None, uv_scale=1.0):
    """Sweeps a closed 2D section (k, 2) along the path (n, 3); section may be (n, k, 2) to vary along it.
    caps: per end 'round' (hemisphere of the section's mean radius), 'flat', 'point' or None."""
    P = np.asarray(path, float)
    T, N, B = rmf(P, up)
    S = np.asarray(section, float)
    if S.ndim == 2:
        S = np.broadcast_to(S, (len(P),) + S.shape)
    if twist is not None:
        tw = np.asarray(twist, float)
        c, s = np.cos(tw)[:, None, None], np.sin(tw)[:, None, None]
        S = np.concatenate([S[..., :1] * c - S[..., 1:] * s, S[..., :1] * s + S[..., 1:] * c], -1)
    rings = P[:, None, :] + S[..., :1] * N[:, None, :] + S[..., 1:] * B[:, None, :]
    rows = [rings]
    seg = np.linalg.norm(np.diff(P, axis=0), axis=1)
    s = np.concatenate([[0], np.cumsum(seg)]) * uv_scale

    def cap_rows(end):
        i = 0 if end == 0 else -1
        kind = caps[end]
        sgn = -1.0 if end == 0 else 1.0
        if kind is None:
            return None
        sec = S[i]
        r = float(np.mean(np.linalg.norm(sec, axis=1)))
        if kind == "round" and TESS < 0.15:
            kind = "flat"       # LOD2-3: a wire's hemispherical end is under a pixel there
        if kind == "round":
            m = max(1, int(round(6 * min(TESS, 1.0) ** 0.5)))
            out = []
            for k in range(1, m + 1):
                a = (math.pi / 2) * k / m
                sc = math.cos(a)
                off = sgn * r * math.sin(a) * T[i]
                out.append(P[i] + off + sc * (sec[:, :1] * N[i] + sec[:, 1:] * B[i]))
            return np.array(out)
        if kind == "flat":
            ring = P[i] + 0.0 * sec[:, :1] * N[i]
            inner = P[i] + 0.35 * (sec[:, :1] * N[i] + sec[:, 1:] * B[i])
            return np.array([inner, np.broadcast_to(ring, inner.shape)])
        if kind == "point":
            tip = P[i] + sgn * 0.0 * T[i]
            return np.array([np.broadcast_to(tip, rings[i].shape)])
        return None

    c0 = cap_rows(0)
    c1 = cap_rows(1)
    all_rows = []
    pole_s = pole_e = False
    if c0 is not None:
        all_rows.append(c0[::-1])
        pole_s = True
    all_rows.append(rings)
    if c1 is not None:
        all_rows.append(c1)
        pole_e = True
    G = np.concatenate(all_rows, axis=0)
    nu = len(G)
    uvu = np.concatenate([np.full(len(c0), s[0]) if c0 is not None else np.zeros(0), s,
                          np.full(len(c1), s[-1]) if c1 is not None else np.zeros(0)])
    k = S.shape[1]
    uu, vv = np.meshgrid(uvu, np.linspace(0, 1, k + 1), indexing="ij")
    m = grid(G, True, pole_s, pole_e, np.stack([uu, vv], -1))
    # orientation: sections are anticlockwise in (N, B) and T = N x B, so faces point outwards
    return m


def tube(path, radius, n=16, caps=("round", "round"), up=None, n_min=None):
    """A wire of radius (scalar or per-point array) along the path. n_min: the fewest sides on the game LODs (a black
    polished single hook with 4 sides mirrored the studio's softbox off a whole face and read as a light wire)."""
    P = np.asarray(path, float)
    r = np.broadcast_to(np.asarray(radius, float), (len(P),))
    if TESS < 1.0:
        n = max(4 if TESS < 0.15 else 5, n_min or 0, int(round(n * TESS ** 0.5)))
        m = max(min(len(P), 3), int(round(len(P) * TESS)))
        if m < len(P):
            idx = np.unique(np.round(np.linspace(0, len(P) - 1, m)).astype(int))
            P, r = P[idx], r[idx]
    base = circle2d(1.0, n)
    S = r[:, None, None] * base[None]
    return sweep(P, S, caps, up)


# ------------------------------------------------------------------ B-rep tessellation

def from_shape(shape, tol=0.004, ang=0.08, mat="default", name="part"):
    """Tessellates an OCC shape (mm) to a Mesh (each B-rep face its own patch: Blender welds them)."""
    verts, tris = shape.tessellate(tol, ang)
    V = np.array([[v.X, v.Y, v.Z] for v in verts], np.float64)
    F = np.array(tris, np.int64).reshape(-1, 3)
    return Mesh(V, F, None, mat, name)


# ------------------------------------------------------------------ GLB

def vertex_normals(V, F):
    N = np.zeros_like(V)
    fn = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
    for k in range(3):
        np.add.at(N, F[:, k], fn)
    ln = np.linalg.norm(N, axis=1)
    ln[ln == 0] = 1
    return N / ln[:, None]


def write_glb(path, nodes, materials, extras=None):
    """nodes: list of dict(name, parent (index or None), t (mm), R (3x3) or None, meshes [Mesh...] in the node's
    space (mm), extras {}). materials: {key: dict(color=(r,g,b,a), metallic, roughness)} (factors only: the full
    look is the Blender material of the same name). Writes metres."""
    mat_keys = list(materials)
    blob = bytearray()
    views, accs, meshes_js = [], [], []

    def add(arr, target, comp, typ, minmax=False):
        b = arr.tobytes()
        off = len(blob)
        blob.extend(b)
        while len(blob) % 4:
            blob.append(0)
        views.append({"buffer": 0, "byteOffset": off, "byteLength": len(b), "target": target})
        acc = {"bufferView": len(views) - 1, "componentType": comp, "count": len(arr), "type": typ}
        if minmax:
            acc["min"] = arr.min(axis=0).tolist()
            acc["max"] = arr.max(axis=0).tolist()
        accs.append(acc)
        return len(accs) - 1

    gl_nodes = []
    for nd in nodes:
        g = {"name": nd["name"]}
        t = np.asarray(nd.get("t", (0, 0, 0)), float) * 0.001
        if np.any(t != 0):
            g["translation"] = t.tolist()
        if nd.get("R") is not None and not np.allclose(nd["R"], np.eye(3)):
            g["rotation"] = quat_from_matrix(nd["R"])
        if nd.get("extras"):
            g["extras"] = nd["extras"]
        prims = []
        for m in nd.get("meshes", []):
            if m is None or not len(m.F):
                continue
            P = (m.V * 0.001).astype(np.float32)
            Nn = vertex_normals(m.V, m.F).astype(np.float32)
            attrs = {"POSITION": add(P, 34962, 5126, "VEC3", True), "NORMAL": add(Nn, 34962, 5126, "VEC3")}
            if m.UV is not None:
                attrs["TEXCOORD_0"] = add(m.UV.astype(np.float32), 34962, 5126, "VEC2")
            ind = add(m.F.astype(np.uint32).ravel(), 34963, 5125, "SCALAR")
            prims.append({"attributes": attrs, "indices": ind, "material": mat_keys.index(m.mat)})
        if prims:
            meshes_js.append({"name": nd["name"], "primitives": prims})
            g["mesh"] = len(meshes_js) - 1
        gl_nodes.append(g)
    for i, nd in enumerate(nodes):
        if nd.get("parent") is not None:
            gl_nodes[nd["parent"]].setdefault("children", []).append(i)
    roots = [i for i, nd in enumerate(nodes) if nd.get("parent") is None]
    mats = []
    for k in mat_keys:
        m = materials[k]
        mats.append({"name": k, "pbrMetallicRoughness": {"baseColorFactor": list(m.get("color", (0.8, 0.8, 0.8, 1))),
                                                          "metallicFactor": float(m.get("metallic", 0.0)),
                                                          "roughnessFactor": float(m.get("roughness", 0.5))},
                     "doubleSided": bool(m.get("double", False))})
    gltf = {"asset": {"version": "2.0", "generator": "equipment_factory cad/lure_mesh.py"},
            "scene": 0, "scenes": [{"nodes": roots, "extras": extras or {}}], "nodes": gl_nodes,
            "meshes": meshes_js, "materials": mats, "buffers": [{"byteLength": len(blob)}],
            "bufferViews": views, "accessors": accs}
    js = json.dumps(gltf, separators=(",", ":")).encode()
    js += b" " * ((4 - len(js) % 4) % 4)
    with open(path, "wb") as f:
        f.write(struct.pack("<III", 0x46546C67, 2, 12 + 8 + len(js) + 8 + len(blob)))
        f.write(struct.pack("<II", len(js), 0x4E4F534A) + js)
        f.write(struct.pack("<II", len(blob), 0x004E4942) + bytes(blob))

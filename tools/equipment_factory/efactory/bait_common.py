"""Shared pieces of the hook-bait factory (runs inside Blender): importing the B-rep hook, tubes with UVs and per-vertex
attributes, curves through control points, a millimetre ruler for scale shots, clay/wire materials.

Units: the builders take millimetres (the hook's JSON is in mm) and write metres (geo.MM). The frame is the hook
generator's: +Z up the shank, +X across the gape to the point, +Y sideways. Deterministic: every random draw comes from
random.Random(seed) or mathutils.noise at a seeded offset.
"""
import json
import math
import os

import bmesh
import bpy
import numpy as np
from mathutils import Vector

from .geo import MM, TAU


# ---------------------------------------------------------------- the hook

class HookData:
    """The hook's JSON (cad/bait_hook.py): centreline, mount points, wire."""

    def __init__(self, path_json):
        self.info = json.load(open(path_json))
        c = np.array(self.info["centreline_mm"], float)
        self.P = c[:, :3]
        self.S = c[:, 3]
        self.total = self.S[-1]
        T = np.zeros_like(self.P)
        T[1:-1] = self.P[2:] - self.P[:-2]
        T[0] = self.P[1] - self.P[0]
        T[-1] = self.P[-1] - self.P[-2]
        self.T = T / np.linalg.norm(T, axis=1)[:, None]
        self.d = self.info["wire_mm"]
        self.pts = {k: np.array(v) for k, v in self.info["points_mm"].items()}
        parts = self.info["parts"]
        self.s_shank_top = self.S[parts["eye"]]
        self.s_bend_start = self.S[parts["eye"] + parts["shank"] - 1]
        self.s_bend_end = self.S[parts["eye"] + parts["shank"] + parts["bend"] - 1]

    def at(self, s):
        """Point and tangent on the centreline at arc length s (mm)."""
        s = min(max(s, 0.0), self.total)
        i = int(np.searchsorted(self.S, s))
        i = min(max(i, 1), len(self.S) - 1)
        t = (s - self.S[i - 1]) / max(1e-9, self.S[i] - self.S[i - 1])
        p = self.P[i - 1] * (1 - t) + self.P[i] * t
        tg = self.T[i - 1] * (1 - t) + self.T[i] * t
        return p, tg / np.linalg.norm(tg)

    def s_of_fraction(self, f, a="bend_start", b="tip"):
        sa = {"shank_top": self.s_shank_top, "bend_start": self.s_bend_start, "bend_end": self.s_bend_end,
              "tip": self.total, "start": 0.0}
        return sa[a] + (sa[b] - sa[a]) * f


def import_glb(path, name):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=path)
    new = [o for o in bpy.data.objects if o not in before]
    meshes = [o for o in new if o.type == 'MESH']
    bpy.ops.object.select_all(action='DESELECT')
    for o in meshes:
        o.select_set(True)
    bpy.context.view_layer.objects.active = meshes[0]
    if len(meshes) > 1:
        bpy.ops.object.join()
    ob = bpy.context.view_layer.objects.active
    for o in new:
        if o.type == 'MESH' and o is not ob:
            continue
        if o is not ob and o.name in bpy.data.objects:
            pass
    ob.parent = None
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    for o in new:
        if o.type == 'EMPTY' and o.name in bpy.data.objects:
            bpy.data.objects.remove(o)
    ob.name = name
    return ob


def weld_and_shade(ob, angle_deg=40.0):
    """OCC writes each B-rep face as its own patch: weld them, drop imported normals, smooth with real creases only."""
    me = ob.data
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-7)
    bmesh.ops.dissolve_degenerate(bm, edges=bm.edges, dist=1e-8)
    lim = math.radians(angle_deg)
    for f in bm.faces:
        f.smooth = True
    for e in bm.edges:
        e.smooth = not (len(e.link_faces) == 2 and e.calc_face_angle(0.0) > lim)
    bm.to_mesh(me)
    bm.free()
    if me.has_custom_normals:
        bpy.context.view_layer.objects.active = ob
        bpy.ops.mesh.customdata_custom_splitnormals_clear()


# ---------------------------------------------------------------- curves

def catmull(points, per=12, alpha=0.5):
    """Centripetal Catmull-Rom through 3D points (no overshoot loops), ends extrapolated."""
    P = [np.asarray(p, float) for p in points]
    P = [P[0] * 2 - P[1]] + P + [P[-1] * 2 - P[-2]]
    out = []
    for i in range(1, len(P) - 2):
        p0, p1, p2, p3 = P[i - 1], P[i], P[i + 1], P[i + 2]

        def tj(ti, a, b):
            return ti + max(np.linalg.norm(b - a), 1e-6) ** alpha
        t0 = 0.0
        t1 = tj(t0, p0, p1)
        t2 = tj(t1, p1, p2)
        t3 = tj(t2, p2, p3)
        for k in range(per):
            t = t1 + (t2 - t1) * k / per
            a1 = (t1 - t) / (t1 - t0) * p0 + (t - t0) / (t1 - t0) * p1
            a2 = (t2 - t) / (t2 - t1) * p1 + (t - t1) / (t2 - t1) * p2
            a3 = (t3 - t) / (t3 - t2) * p2 + (t - t2) / (t3 - t2) * p3
            b1 = (t2 - t) / (t2 - t0) * a1 + (t - t0) / (t2 - t0) * a2
            b2 = (t3 - t) / (t3 - t1) * a2 + (t - t1) / (t3 - t1) * a3
            out.append((t2 - t) / (t2 - t1) * b1 + (t - t1) / (t2 - t1) * b2)
    out.append(P[-2])
    return np.array(out)


def resample(P, step):
    P = np.asarray(P, float)
    seg = np.linalg.norm(np.diff(P, axis=0), axis=1)
    S = np.concatenate([[0], np.cumsum(seg)])
    n = max(2, int(round(S[-1] / step)) + 1)
    t = np.linspace(0, S[-1], n)
    return np.stack([np.interp(t, S, P[:, k]) for k in range(3)], axis=1), S[-1]


def length(P):
    return float(np.sum(np.linalg.norm(np.diff(np.asarray(P), axis=0), axis=1)))


def frames(P, up=(0, 0, 1)):
    """Parallel-transport frames along a polyline: tangents T, normals N, binormals B (numpy)."""
    P = np.asarray(P, float)
    T = np.zeros_like(P)
    T[1:-1] = P[2:] - P[:-2]
    T[0] = P[1] - P[0]
    T[-1] = P[-1] - P[-2]
    T /= np.linalg.norm(T, axis=1)[:, None]
    u = np.asarray(up, float)
    n = u - T[0] * (u @ T[0])
    if np.linalg.norm(n) < 1e-6:
        n = np.array([1.0, 0, 0]) - T[0] * T[0][0]
    n /= np.linalg.norm(n)
    N = [n]
    for i in range(1, len(P)):
        a, b = T[i - 1], T[i]
        v = np.cross(a, b)
        s = np.linalg.norm(v)
        c = float(a @ b)
        if s < 1e-9:
            N.append(N[-1])
            continue
        v /= s
        ang = math.atan2(s, c)
        x = N[-1]
        # Rodrigues
        x = x * math.cos(ang) + np.cross(v, x) * math.sin(ang) + v * (v @ x) * (1 - math.cos(ang))
        x -= b * (x @ b)
        N.append(x / np.linalg.norm(x))
    N = np.array(N)
    B = np.cross(T, N)
    return T, N, B


# ---------------------------------------------------------------- tubes with attributes

class Surface:
    """A grid surface (rings x around) built in numpy, written to a Blender mesh with UVs, a second UV set, a colour
    attribute and named float attributes. Poles close the ends."""

    def __init__(self, V, uv, ring_count, around, pole_a=None, pole_b=None, uv_a=None, uv_b=None):
        self.V = V                      # (rings, around, 3) mm
        self.uv = uv                    # (rings, around + 1, 2)
        self.n, self.k = ring_count, around
        self.pole_a, self.pole_b = pole_a, pole_b
        self.uv_a, self.uv_b = uv_a, uv_b
        self.col = None                 # (rings, around, 4) linear
        self.col_a = self.col_b = None
        self.uv2 = None                 # (rings, around + 1, 2) e.g. motion data
        self.uv2_a = self.uv2_b = None

    def to_bmesh(self, bm=None):
        bm = bm or bmesh.new()
        uvl = bm.loops.layers.uv.get("UVMap") or bm.loops.layers.uv.new("UVMap")
        uv2 = None
        if self.uv2 is not None:
            uv2 = bm.loops.layers.uv.get("Motion") or bm.loops.layers.uv.new("Motion")
        cl = None
        if self.col is not None:
            cl = bm.loops.layers.float_color.get("Col") or bm.loops.layers.float_color.new("Col")
        n, k = self.n, self.k
        vs = [[bm.verts.new(Vector(self.V[i, j]) * MM) for j in range(k)] for i in range(n)]

        def setl(loop, i, j, jj):
            loop[uvl].uv = self.uv[i, jj]
            if uv2 is not None:
                loop[uv2].uv = self.uv2[i, jj]
            if cl is not None:
                loop[cl] = self.col[i, j]
        for i in range(n - 1):
            for j in range(k):
                j2 = (j + 1) % k
                f = bm.faces.new((vs[i][j], vs[i][j2], vs[i + 1][j2], vs[i + 1][j]))
                for loop, (ii, jj, uj) in zip(f.loops, ((i, j, j), (i, j2, j + 1), (i + 1, j2, j + 1), (i + 1, j, j))):
                    setl(loop, ii, jj, uj)
        for pole, ring, uvp, uv2p, cp, rev in ((self.pole_a, 0, self.uv_a, self.uv2_a, self.col_a, True),
                                               (self.pole_b, n - 1, self.uv_b, self.uv2_b, self.col_b, False)):
            if pole is None:
                continue
            pv = bm.verts.new(Vector(pole) * MM)
            for j in range(k):
                j2 = (j + 1) % k
                tri = (vs[ring][j], vs[ring][j2], pv) if not rev else (vs[ring][j2], vs[ring][j], pv)
                f = bm.faces.new(tri)
                for loop in f.loops:
                    if loop.vert is pv:
                        loop[uvl].uv = uvp if uvp is not None else (0.5, 0.0)
                        if uv2 is not None:
                            loop[uv2].uv = uv2p if uv2p is not None else (0, 0)
                        if cl is not None:
                            loop[cl] = cp if cp is not None else self.col[ring, j]
                    else:
                        jj = j if loop.vert is vs[ring][j] else j2
                        uj = j if jj == j else j + 1
                        setl(loop, ring, jj, uj)
        return bm


def tube_surface(P, radius, around=24, up=(0, 0, 1), close_a=True, close_b=True, twist=None):
    """A tube along the polyline P (mm). radius(i, s, theta) -> (r_n, r_b) half sizes along the frame's N and B, or a
    scalar. UV: u round (0..1), v = arc length (mm) / 100 so textures keep a real scale along any body."""
    P = np.asarray(P, float)
    T, N, B = frames(P, up)
    seg = np.linalg.norm(np.diff(P, axis=0), axis=1)
    S = np.concatenate([[0], np.cumsum(seg)])
    n = len(P)
    V = np.zeros((n, around, 3))
    th = np.linspace(0, TAU, around, endpoint=False)
    for i in range(n):
        tw = twist(S[i]) if twist else 0.0
        for j, t in enumerate(th):
            r = radius(i, S[i], t)
            rn, rb = (r, r) if np.isscalar(r) else r
            V[i, j] = P[i] + N[i] * rn * math.cos(t + tw) + B[i] * rb * math.sin(t + tw)
    uv = np.zeros((n, around + 1, 2))
    for i in range(n):
        uv[i, :, 0] = np.linspace(0, 1, around + 1)
        uv[i, :, 1] = S[i] / 100.0
    pa = pb = None
    if close_a:
        pa = P[0] - T[0] * 0.0
    if close_b:
        pb = P[-1] + T[-1] * 0.0
    surf = Surface(V, uv, n, around, pa, pb, (0.5, 0.0), (0.5, S[-1] / 100.0))
    surf.S, surf.T, surf.N, surf.B, surf.theta = S, T, N, B, th
    return surf


def to_object(name, bm, coll, mats=(), smooth=True):
    me = bpy.data.meshes.new(name)
    bm.normal_update()
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    coll.objects.link(ob)
    for m in mats:
        me.materials.append(m)
    if smooth:
        for p in me.polygons:
            p.use_smooth = True
    return ob


# ---------------------------------------------------------------- scale ruler

def ruler(coll, mat_body, mat_ink, length_mm, origin_mm, along=(1, 0, 0), up=(0, 0, 1), face=(0, -1, 0)):
    """A steel rule in real scale: a 0.5 mm plate 6 mm wide, ticks every 1 mm (5 mm and 10 mm longer) cut as raised ink
    strips facing `face`. For the scale shots only (never exported)."""
    a, u, f = (np.asarray(v, float) for v in (along, up, face))
    o = np.asarray(origin_mm, float)
    bm = bmesh.new()

    def box(c, ha, hu, hf):
        vs = []
        for sa in (-1, 1):
            for su in (-1, 1):
                for sf in (-1, 1):
                    vs.append(bm.verts.new(Vector(c + a * ha * sa + u * hu * su + f * hf * sf) * MM))
        idx = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
        return [bm.faces.new([vs[i] for i in q]) for q in idx]
    body = box(o + a * length_mm / 2 - u * 3.0, length_mm / 2 + 2.0, 3.0, 0.25)
    ink = []
    for k in range(int(length_mm) + 1):
        h = 2.6 if k % 10 == 0 else 1.8 if k % 5 == 0 else 1.1
        ink += box(o + a * k - u * (0.0 + h / 2) + f * 0.27, 0.06, h / 2, 0.03)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    ob = to_object("Ruler", bm, coll, (mat_body, mat_ink), smooth=False)
    nb = len(body)
    for i, p in enumerate(ob.data.polygons):
        p.material_index = 0 if i < nb else 1
    # numbers every 10 mm
    for k in range(0, int(length_mm) + 1, 10):
        cu = bpy.data.curves.new("n%d" % k, 'FONT')
        cu.body = str(k // 10) if k else "0 cm"
        cu.size = 2.2 * MM
        cu.align_x = 'CENTER'
        tx = bpy.data.objects.new("RulerNum%d" % k, cu)
        coll.objects.link(tx)
        p = o + a * k - u * 4.4 + f * 0.27
        tx.location = Vector(p) * MM
        # text lies in its XY plane facing +Z: turn +Z to face, +X to along
        from mathutils import Matrix
        m = Matrix((tuple(a), tuple(np.cross(f, a)), tuple(f))).transposed()
        tx.rotation_euler = m.to_euler()
        tx.data.materials.append(mat_ink)
    return ob


# ---------------------------------------------------------------- materials for control renders

def clay(name="Clay", grey=0.42):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (grey, grey, grey, 1)
    b.inputs["Roughness"].default_value = 0.5
    b.inputs["Metallic"].default_value = 0.0
    return m


def flat(name, colour, rough=0.5, metallic=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*colour, 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metallic
    return m


def bounds(objs):
    lo = Vector((1e9, 1e9, 1e9))
    hi = -lo
    for ob in objs:
        if ob.type != 'MESH':
            continue
        for c in ob.bound_box:
            w = ob.matrix_world @ Vector(c)
            lo = Vector(map(min, lo, w))
            hi = Vector(map(max, hi, w))
    return lo, hi


def srgb(c):
    """sRGB 0..1 -> linear (specs give colours as seen; Blender works linear)."""
    return tuple(((v + 0.055) / 1.055) ** 2.4 if v > 0.04045 else v / 12.92 for v in c[:3])


def smoothstep(a, b, x):
    t = min(max((x - a) / (b - a), 0.0), 1.0) if b != a else float(x >= a)
    return t * t * (3 - 2 * t)


def ensure_dir(p):
    os.makedirs(p, exist_ok=True)
    return p

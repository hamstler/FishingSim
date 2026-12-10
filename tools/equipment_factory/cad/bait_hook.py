"""Hook generator (B-rep, build123d / OpenCASCADE). Millimetres everywhere.

    X:/Gra/FishingSim/build/venv/Scripts/python.exe -I tools/equipment_factory/cad/bait_hook.py SPEC.json OUT_DIR [hook ids...]

SPEC is specs/bait_hooks.json: patterns (shape ratios) and hooks (pattern + game size + finish). For each hook it writes
OUT_DIR/<id>.step (the solid), <id>.glb (tessellated, glTF metres, see cad/glb.py) and <id>.json (dimensions with their
status, mount points, the wire's centreline for threading baits, validity and volume).

Frame of the generator: the hook stands eye up. +Z along the shank towards the eye, +X from the shank across the gape
towards the point, +Y sideways (a kirbed point leans to +Y). The outer bottom of the bend is at z = 0, the shank's
centreline at x = 0.

The wire is ONE loft (BRepOffsetAPI_ThruSections) through cross sections placed along its centreline: round wire on the
shank, an oval where the bend is forged flat (wider in the hook's plane, thinner sideways), a spade flattened from the
wire at the top, a cone ground to a needle point at the other end. A ring eye is the same wire bent round, its cut end
stopping just short of the shank (no brazing). Barbs (the point's barb, a baitholder's shank slices) are their own
lofts fused onto the wire.
"""
import json
import math
import os
import sys

import numpy as np
from build123d import Edge, Plane, Solid, Vector, Vertex, Wire, export_step
from OCP.BRepOffsetAPI import BRepOffsetAPI_ThruSections

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from cad.glb import tessellate, write_glb  # noqa: E402

GENERATOR = "bait_hook"
VERSION = "0.3.0"


# ---------------------------------------------------------------- game scale (tools/tackle/generate_hooks.py)

GAME_SIZES = [24, 22, 20, 18, 16, 14, 12, 10, 8, 6, 4, 2, 1, -1, -2, -3, -4]


def game_dims(real):
    """Length and wire of the game's hook table: FloatRig.Dress's length law and generate_hooks.py's wire law, so a
    factory hook is exactly as big as the hook the game already draws for that number."""
    i = GAME_SIZES.index(real)
    t = i / (len(GAME_SIZES) - 1)
    wire = 0.16 + 0.84 * t ** 1.3
    length = (31.0 * 0.925 ** real) if real > 0 else 30.0 + 4.0 * -real
    return min(max(length, 4.0), 46.0), wire


def label(real):
    return "#%d" % real if real > 0 else "%d/0" % -real


# ---------------------------------------------------------------- centreline

def _arc(p, heading, radius, angle, n):
    """Turtle arc in the XZ plane from p with heading (radians from +X towards +Z); angle > 0 turns left (ccw)."""
    out = []
    side = 1.0 if angle > 0 else -1.0
    c = p + radius * np.array([math.cos(heading + side * math.pi / 2), math.sin(heading + side * math.pi / 2)])
    a0 = heading - side * math.pi / 2
    for k in range(1, n + 1):
        a = a0 + angle * k / n
        out.append(c + radius * np.array([math.cos(a), math.sin(a)]))
    return out, heading + angle



def _ellipse_from_n(c, t, n, a, b):
    """An exact ellipse (a along n, b across, a < b) as a periodic rational B-spline edge starting at c + a n,
    running towards c + b (t x n) like make_circle on a plane with x_dir n."""
    from OCP.gp import gp_Ax2, gp_Pnt, gp_Dir
    from OCP.Geom import Geom_Ellipse
    from OCP.GeomConvert import GeomConvert
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge
    w = np.cross(t, n)
    ax = gp_Ax2(gp_Pnt(*map(float, c)), gp_Dir(*map(float, t)), gp_Dir(*map(float, w)))   # major axis on w
    el = Geom_Ellipse(ax, float(b), float(a))
    bs = GeomConvert.CurveToBSplineCurve_s(el)
    if not bs.IsPeriodic():
        bs.SetPeriodic()
    # on this ellipse the point c + a n sits at parameter 3 pi / 2 (y axis = t x w = -n)
    u = 1.5 * math.pi
    bs.InsertKnot(u, 1, 1e-9)
    k = min(range(1, bs.NbKnots() + 1), key=lambda j: abs(bs.Knot(j) - u))
    bs.SetOrigin(k)
    return BRepBuilderAPI_MakeEdge(bs).Edge()

class Hook:
    def __init__(self, hook, pattern):
        self.h = hook
        # the game's items pick the eye of their series (a pattern's own eye otherwise)
        self.p = dict(pattern, eye=hook["eye"]) if hook.get("eye") else pattern
        real = hook["size"]
        L, d = game_dims(real)
        self.L = hook.get("length_mm", L)
        self.d = hook.get("wire_mm", d * pattern.get("wire_scale", 1.0))
        self.status = {"length_mm": "P (game table: FloatRig.Dress)", "wire_mm": "P (game table: generate_hooks.py)"
                       + (" x pattern wire_scale" if pattern.get("wire_scale", 1.0) != 1.0 else ""),
                       "gape_mm": "S (pattern ratio, typical of the pattern in makers' catalogues)",
                       "throat_mm": "S", "point": "P", "barb": "S", "eye": "S"}

    # -------------------------------------------------------- the wire's centreline (2D in XZ, then y for kirb)
    def centreline(self):
        p, d, L = self.p, self.d, self.L
        gc = p["gape"] * L + d                        # centreline gape
        hb = p.get("bend_depth", 0.5) * gc            # bend depth (round bend: half the gape)
        nsq = p.get("bend_square", 2.0)               # superellipse exponent: 2 round, > 2 squarer (crystal)
        tilt = p.get("bend_tilt", 0.0)                # sode: the bend's point side rises by tilt * hb
        throat = p["throat"] * L                      # inner bottom of the bend to the point's tip
        beak = math.radians(p.get("beak_deg", 0.0))
        kirb = math.radians(p.get("kirb_deg", 0.0))
        zb = d / 2 + hb
        self.gc, self.hb, self.zb = gc, hb, zb
        # bend from the shank's foot (0, zb) round the bottom to the point's base (gc, zb + tilt hb)
        bend = []
        n = 72
        for k in range(n + 1):
            phi = math.pi + math.pi * k / n
            s = abs(math.sin(phi))
            x = gc / 2 + gc / 2 * math.cos(phi)
            z = d / 2 + hb * (1.0 - s ** (2.0 / nsq)) + tilt * hb * (x / gc)
            bend.append(np.array([x, 0.0, z]))
        # point: up from the bend's end, curving in towards the shank (beak) and sideways (kirb), tangent continuous
        z0 = bend[-1][2]
        ztip = d + throat
        lp = max(ztip - z0, 2 * d)
        pts = []
        for k in range(1, 41):
            s = k / 40
            x = gc - lp * math.tan(beak) / 2 * s * s
            y = lp * math.tan(kirb) / 2 * s * s
            pts.append(np.array([x, y, z0 + lp * s]))
        point = pts
        # shank from the bend's top to the eye's foot; a curved shank leans its top towards the point
        top = self.L - (self.eye_height() if p["eye"] == "ring" else 0.0)
        cur = p.get("shank_curve", 0.0) * L
        crank = p.get("crank", 0.0) * L               # worm offset: the shank's top stepped towards the point
        shank = []
        m = 40 if crank else 30
        for k in range(m + 1):
            t = k / m
            z = zb + (top - zb) * t
            q = min(max((t - 0.74) / 0.12, 0.0), 1.0)
            step = crank * q * q * (3 - 2 * q)
            shank.append(np.array([cur * t * t + step, 0.0, z]))
        shank_down = list(reversed(shank))
        eye = []
        if p["eye"] == "ring":
            eye = self.ring_eye(shank[-1], shank)
        self.parts = {"eye": len(eye), "shank": len(shank_down), "bend": len(bend) - 1, "point": len(point)}
        P = eye + shank_down + bend[1:] + point
        self.top = top
        return np.array(P)

    def eye_height(self):
        p, d = self.p, self.d
        re = p.get("eye_inner", 1.4) * d / 2 + d / 2
        turn = math.radians(p.get("eye_turn_deg", 0.0))
        return 2 * re * math.cos(turn) * 0.98 + d / 2

    def ring_eye(self, top, shank):
        """The eye bent from the wire: a short turn towards the point (turned-down eye), then the ring curling back
        over the shank. Returned from the wire's cut end to the shank's top (the order the loft runs)."""
        p, d = self.p, self.d
        re = p.get("eye_inner", 1.4) * d / 2 + d / 2
        turn = math.radians(p.get("eye_turn_deg", 0.0))
        start = np.array([top[0], top[2]])
        pts = []
        h = math.pi / 2
        if abs(turn) > 1e-6:
            a, h = _arc(start, h, 1.5 * d, -turn, 10)
            pts += a
        cur = pts[-1] if pts else start
        sh = np.array([[q[0], q[2]] for q in shank])
        best = None
        # the ring's end stops where the cut face clears the shank by 15 % of the wire
        for deg in np.arange(355.0, 200.0, -1.0):
            ring, _ = _arc(cur, h, re, math.radians(deg), max(24, int(deg / 6)))
            end = ring[-1]
            if np.min(np.linalg.norm(sh - end, axis=1)) >= 1.15 * d and \
                    np.min(np.linalg.norm(np.array(pts or [start]) - end, axis=1)) >= 1.15 * d:
                best = ring
                break
        pts += best
        self.eye_centre2 = np.array(cur) + re * np.array([math.cos(h + math.pi / 2), math.sin(h + math.pi / 2)])
        self.eye_r = re
        out = [np.array([q[0], 0.0, q[1]]) for q in pts]
        return list(reversed(out))

    # -------------------------------------------------------- sections and the loft
    def radius_at(self, i, s, total, P):
        """(a, b): half sizes of the section across the hook's plane (a, in-plane normal) and sideways (b)."""
        p, d = self.p, self.d
        r = d / 2
        a = b = r
        nb, ns, ne = self.parts["bend"], self.parts["shank"], self.parts["eye"]
        # forged bend: oval through the bend (eased in and out)
        f = p.get("forged", 0.0)
        if f > 0 and ne + ns <= i < ne + ns + nb:
            t = (i - ne - ns) / nb
            w = math.sin(math.pi * t) ** 0.8
            a = r * (1 + 0.18 * f * w)
            b = r * (1 - 0.22 * f * w)
        # needle point: the last taper length goes to a 0.02 d tip (a ground cone, slightly convex)
        tail = total - s
        tl = p.get("point_taper", 5.0) * d
        if tail < tl:
            q = tail / tl
            k = q ** 0.85
            a *= k
            b *= k
        # spade: the top 1.6 d of the wire flattened: 2.6 d wide across, 0.42 d thick
        if p["eye"] == "spade":
            sl = p.get("spade_len", 1.7) * d
            if s < sl:
                q = 1.0 - s / sl                      # 1 at the top
                e = q ** 0.6
                b = r * (1 + (p.get("spade_width", 2.6) - 1) * e)    # spade_width: full width in wires
                a = r * (1 - (1 - p.get("spade_thick", 0.42)) * e)
                # the top edge rounded off (the spade's crown)
                if s < 0.35 * d:
                    c = math.sqrt(max(0.0, 1 - ((0.35 * d - s) / (0.35 * d)) ** 2))
                    a *= max(c, 0.12)
                    b *= max(c, 0.12) ** 0.5
        # ring eye: the cut end is filed slightly round
        if p["eye"] == "ring" and s < 0.25 * d:
            c = math.sqrt(max(0.0, 1 - ((0.25 * d - s) / (0.25 * d)) ** 2))
            a *= max(c, 0.55)
            b *= max(c, 0.55)
        return a, b

    def solid(self):
        P = self.centreline()
        seg = np.linalg.norm(np.diff(P, axis=0), axis=1)
        S = np.concatenate([[0.0], np.cumsum(seg)])
        total = S[-1]
        self.S, self.P, self.total = S, P, total
        T = np.zeros_like(P)
        T[1:-1] = P[2:] - P[:-2]
        T[0] = P[1] - P[0]
        T[-1] = P[-1] - P[-2]
        T /= np.linalg.norm(T, axis=1)[:, None]
        self.T = T
        # pick the sections: every 0.5 d on curves, every 1.5 d on straights, dense at the ends (spade, point)
        d = self.d
        keep = [0]
        last = 0
        tl = self.p.get("point_taper", 5.0) * d
        for i in range(1, len(P) - 1):
            ang = math.degrees(math.acos(max(-1.0, min(1.0, float(T[i] @ T[last])))))
            ds = S[i] - S[last]
            near_end = S[i] < 2.0 * d or total - S[i] < tl * 1.1
            # an even spacing: a jump from dense (eye) to sparse (shank) sections made the loft overshoot into an S
            step = 0.35 * d if near_end else 0.9 * d
            if ang > 7.0 or ds > step:
                keep.append(i)
                last = i
        keep.append(len(P) - 1)
        ts = BRepOffsetAPI_ThruSections(True, False, 1e-5)
        ts.CheckCompatibility(False)
        Y = np.array([0.0, 1.0, 0.0])
        for i in keep:
            a, b = self.radius_at(i, S[i], total, P)
            if i == len(P) - 1:
                ts.AddVertex(Vertex(*P[i]).wrapped)
                continue
            n = np.cross(Y, T[i])                     # in-plane normal (the hook's plane is XZ up to the kirb)
            n /= np.linalg.norm(n)
            pl = Plane(origin=Vector(*P[i]), x_dir=Vector(*n), z_dir=Vector(*T[i]))
            if abs(a - b) < 1e-6:
                e = Edge.make_circle(a, pl)
            elif a >= b:
                e = Edge.make_ellipse(a, b, pl)
            else:
                # the spade's ellipse lies across: an OCC ellipse starts on its major axis, 90 deg from the circles'
                # seam, which twisted the loft into a wavy shank; the same exact ellipse as a rational B-spline with
                # its origin moved onto +n keeps it in step (an interpolated spline here left holes in the mesh)
                e = Edge(_ellipse_from_n(P[i], T[i], n, a, b))
            ts.AddWire(Wire([e]).wrapped)
        self.n_sections = len(keep)
        ts.Build()
        wire = Solid(ts.Shape())
        parts = [wire]
        self.barbs = []
        bp = self.p.get("barb", True)
        if bp:
            parts.append(self.barb_point())
        for k in range(self.p.get("shank_barbs", 0)):
            parts.append(self.barb_shank(k))
        sol = parts[0]
        for q in parts[1:]:
            sol = sol.fuse(q).clean()
        if hasattr(sol, "solids") and len(sol.solids()) == 1:
            sol = sol.solids()[0]
        return sol

    def _barb(self, root, axis_back, out_dir, length, lift, base_a, base_b, side):
        """A slice barb: a slim wedge from a root inside the wire to a sharp tip lifted out of the surface.
        axis_back: unit along the wire the tip points to; out_dir: unit out of the wire on the barb's side."""
        tip = root + axis_back * length + out_dir * lift
        ax = tip - root
        ax /= np.linalg.norm(ax)
        ts = BRepOffsetAPI_ThruSections(True, False, 1e-5)
        n = 6
        for k in range(n):
            t = k / n
            c = root + (tip - root) * t
            sc = (1 - t) ** 0.9
            pl = Plane(origin=Vector(*c), x_dir=Vector(*np.cross(side, ax)), z_dir=Vector(*ax))
            ts.AddWire(Wire([Edge.make_ellipse(max(base_a * sc, 1e-3), max(base_b * sc, 0.7e-3), pl)]).wrapped)
        ts.AddVertex(Vertex(*tip).wrapped)
        ts.Build()
        self.barbs.append({"root": root.tolist(), "tip": tip.tolist(), "a": float(base_a), "b": float(base_b),
                           "x": np.cross(side, ax).tolist(), "ax": ax.tolist()})
        return Solid(ts.Shape())

    def barb_point(self):
        p, d = self.p, self.d
        S, P, T, total = self.S, self.P, self.T, self.total
        at = total - p.get("barb_from_tip", 2.4) * d
        i = int(np.searchsorted(S, at))
        t = T[i]
        inward = np.cross(t, np.array([0.0, 1.0, 0.0]))      # towards the shank (−X side of a vertical point)
        inward /= np.linalg.norm(inward)
        if inward[0] > 0:
            inward = -inward
        r = self.radius_at(i, S[i], total, P)[0]
        root = P[i] + inward * r * 0.2
        sol = self._barb(root, -t, inward, p.get("barb_len", 1.5) * d, r * 0.8 + p.get("barb_lift", 0.38) * d,
                         0.5 * r, 0.36 * r, np.array([0.0, 1.0, 0.0]))
        self.barbs[-1]["i"] = i                               # the centreline point it rides on (hook_series opens it)
        return sol

    def barb_shank(self, k):
        """Baitholder slices on the back of the shank, tips towards the eye (they stop a worm sliding down)."""
        p, d = self.p, self.d
        z = self.zb + (self.top - self.zb) * (0.42 + 0.3 * k)
        i = int(np.argmin(np.abs(self.P[:, 2] - z) + 1e3 * (np.arange(len(self.P)) >= self.parts["eye"]
                                                          + self.parts["shank"])))
        root = self.P[i] + np.array([-0.3 * d / 2, 0.0, 0.0])
        sol = self._barb(root, np.array([0.0, 0.0, 1.0]), np.array([-1.0, 0.0, 0.0]), 1.5 * d, 0.62 * d,
                         0.36 * d, 0.24 * d, np.array([0.0, 1.0, 0.0]))
        self.barbs[-1]["i"] = i
        return sol

    # -------------------------------------------------------- the game's LOD0: a light tube on the same centreline
    def lod0_mesh(self, sides=8, max_turn=14.0):
        """The wire as a tube mesh (not a tessellation of the solid: OCC packs ~4k triangles round a 0.3 mm wire):
        the same sections as the solid (forged oval, spade, needle point), a ring every max_turn degrees of bend or
        2.5 wires of straight, 0.7 wires near the ends; the barbs as 4-sided pyramids. ~1-2k triangles."""
        P, S, T, total, d = self.P, self.S, self.T, self.total, self.d
        tl = self.p.get("point_taper", 5.0) * d
        keep, last = [0], 0
        for i in range(1, len(P) - 1):
            ang = math.degrees(math.acos(max(-1.0, min(1.0, float(T[i] @ T[last])))))
            near_end = S[i] < 2.0 * d or total - S[i] < tl * 1.1
            if ang > max_turn or S[i] - S[last] > (0.7 * d if near_end else 2.5 * d):
                keep.append(i)
                last = i
        Y = np.array([0.0, 1.0, 0.0])
        V, F = [], []
        src = []                                      # each vertex's centreline point (self.lod0_src)
        th = np.linspace(0, 2 * math.pi, sides, endpoint=False)
        for i in keep:
            src += [i] * sides
            a, b = self.radius_at(i, S[i], total, P)
            n = np.cross(Y, T[i]); n /= np.linalg.norm(n)
            w = np.cross(T[i], n)
            for t in th:
                V.append(P[i] + a * math.cos(t) * n + b * math.sin(t) * w)
        R = len(keep)
        for r in range(R - 1):
            for k in range(sides):
                a0, a1 = r * sides + k, r * sides + (k + 1) % sides
                b0, b1 = a0 + sides, a1 + sides
                F += [(a0, a1, b0), (a1, b1, b0)]
        # start cap (the eye's cut end / the spade's crown): a fan round its centre
        c0 = len(V); V.append(P[0]); src.append(0)
        for k in range(sides):
            F.append((c0, (k + 1) % sides, k))
        # needle tip
        ct = len(V); V.append(P[-1]); src.append(len(P) - 1)
        base = (R - 1) * sides
        for k in range(sides):
            F.append((base + k, base + (k + 1) % sides, ct))
        for bb in self.barbs:
            root, tip = np.array(bb["root"]), np.array(bb["tip"])
            x = np.array(bb["x"]); ax = np.array(bb["ax"]); y = np.cross(ax, x)
            o = len(V)
            for t in (0, 0.5 * math.pi, math.pi, 1.5 * math.pi):
                V.append(root + bb["a"] * math.cos(t) * x + bb["b"] * math.sin(t) * y)
            V.append(tip)
            src += [bb.get("i", int(np.argmin(np.linalg.norm(P - root, axis=1))))] * 5
            for k in range(4):
                F.append((o + k, o + (k + 1) % 4, o + 4))
            F += [(o, o + 2, o + 1), (o, o + 3, o + 2)]
        V, F = np.array(V), np.array(F, np.uint32)
        self.lod0_src = np.array(src, int)
        # wind every triangle outwards from the wire's centreline
        from scipy.spatial import cKDTree
        cen = V[F].mean(axis=1)
        _, ci = cKDTree(P).query(cen)
        nrm = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
        flip = np.einsum('ij,ij->i', nrm, cen - P[ci]) < 0
        F[flip] = F[flip][:, [0, 2, 1]]
        return V, F

    # -------------------------------------------------------- points for the baits and the game
    def points(self):
        d = self.d
        P = self.P
        pts = {}
        if self.p["eye"] == "ring":
            c = self.eye_centre2
            pts["EyeCentre"] = [float(c[0]), 0.0, float(c[1])]
            pts["LineAttach"] = pts["EyeCentre"]
        else:
            # the knot sits on the shank just under the spade
            z = self.top - self.p.get("spade_len", 1.7) * d - 1.2 * d
            pts["LineAttach"] = [0.0, 0.0, float(z)]
            pts["SpadeTop"] = [0.0, 0.0, float(self.top)]
        pts["ShankTop"] = [float(P[self.parts["eye"]][0]), 0.0, float(self.top)]
        pts["BendBottom"] = [float(self.gc / 2), 0.0, 0.0]
        pts["PointTip"] = [float(v) for v in P[-1]]
        pts["GapeCentre"] = [float(self.gc / 2), 0.0, float(self.zb)]
        if self.barbs:
            pts["BarbTip"] = [float(v) for v in self.barbs[0]["tip"]]
        return pts


def build(spec, hid, out):
    hook = spec["hooks"][hid]
    pat = spec["patterns"][hook["pattern"]]
    H = Hook(hook, pat)
    sol = H.solid()
    valid = bool(sol.is_valid)
    os.makedirs(out, exist_ok=True)
    export_step(sol, os.path.join(out, hid + ".step"))
    # OCC keeps a face's first triangulation: clean it before each tessellation
    from OCP.BRepTools import BRepTools
    tol = 0.02 * H.d
    BRepTools.Clean_s(sol.wrapped)
    V, Tr = tessellate(sol, tol, 0.15)
    ntri = write_glb(os.path.join(out, hid + ".glb"), hid, V, Tr)
    # the game's LOD0: a tube mesh on the same centreline and sections (a tessellation of the solid was 3-6k)
    V0, T0 = H.lod0_mesh()
    ntri0 = write_glb(os.path.join(out, hid + "_lod0.glb"), hid, V0, T0)
    bb = sol.bounding_box()
    # measured from the solid (not the inputs): overall length, gape (inner), throat
    pts = H.points()
    gape_inner = H.gc - H.d
    info = {
        "id": hid, "generator": GENERATOR, "generator_version": VERSION, "pattern": hook["pattern"],
        "size": hook["size"], "label": label(hook["size"]), "finish": hook.get("finish"),
        "wire_mm": round(H.d, 3), "length_mm": round(bb.max.Z - bb.min.Z, 2), "gape_mm": round(gape_inner, 2),
        "throat_mm": round(pts["PointTip"][2] - H.d, 2), "status": H.status,
        "valid": valid, "volume_mm3": round(sol.volume, 4), "mass_g": round(sol.volume * 7.85e-3, 4),
        "sections": H.n_sections, "triangles": ntri, "triangles_lod0": ntri0,
        "bbox_mm": [[round(v, 3) for v in bb.min], [round(v, 3) for v in bb.max]],
        "points_mm": {k: [round(v, 4) for v in p] for k, p in pts.items()},
        # the wire's centreline from the eye's cut end to the point's tip: x, y, z, arc length (mm)
        "centreline_mm": [[round(float(v), 4) for v in list(H.P[i]) + [H.S[i]]] for i in range(0, len(H.P))],
        "parts": H.parts,
        "frame": "generator mm: +Z up the shank to the eye, +X across the gape to the point, +Y sideways; GLB in glTF "
                 "metres (x, z, -y) * 0.001",
    }
    json.dump(info, open(os.path.join(out, hid + ".json"), "w"), indent=1)
    print("[hook] %-22s %-5s L %.2f wire %.3f gape %.2f throat %.2f  valid=%s  %d sections  %d tris  %.4f g" % (
        hid, info["label"], info["length_mm"], H.d, gape_inner, info["throat_mm"], valid, H.n_sections, ntri,
        info["mass_g"]), flush=True)
    return info


def main():
    spec = json.load(open(sys.argv[1], encoding="utf-8"))
    out = sys.argv[2]
    want = sys.argv[3:] or list(spec["hooks"])
    for hid in want:
        build(spec, hid, out)


if __name__ == "__main__":
    main()

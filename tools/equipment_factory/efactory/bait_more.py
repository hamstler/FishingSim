"""More hook baits (v0.2, runs inside Blender): seeds and grains (hemp, pea, pearl barley, hook pellet), paste, a
piece of bread crust, the cockchafer grub (pędrak), a mayfly (jętka) and a cockchafer (chrabąszcz).

Same contract as bait_shapes: builder(spec, hook, coll, mats) -> {"objects", "points", "notes"}. Every part is built in
its own frame and moved onto the wire as one rigid body: the body point the wire passes through (A), the body's
direction the wire runs along there (D) and an "up" of the body (U) map onto the hook's point, tangent and a chosen
side (place "up": "out" = away from the gape, or a vector; "swing_deg" turns it about the wire).

Sizes are estimates (S) of typical specimens and products, colours chosen by eye from photographs (P): BAIT_GENERATOR_SPEC.md.
"""
import math
import random

import bmesh
import numpy as np
from mathutils import Vector, noise

from . import bait_common as bc
from .geo import MM, TAU


def lin(c):
    return np.array(bc.srgb(c))


def blob(fn, nu=48, nv=36):
    """A closed body from fn(unit direction) -> (point mm, linear rgb). Poles at -Z / +Z."""
    V = np.zeros((nv, nu, 3))
    uv = np.zeros((nv, nu + 1, 2))
    col = np.ones((nv, nu, 4))
    for i in range(nv):
        v = (i + 1) / (nv + 1)
        phi = math.pi * (1 - v)
        for j in range(nu):
            th = TAU * j / nu
            d = np.array([math.sin(phi) * math.cos(th), math.sin(phi) * math.sin(th), math.cos(phi)])
            p, c = fn(d)
            V[i, j] = p
            col[i, j, :3] = c
            uv[i, j] = (j / nu, v)
        uv[i, nu] = (1.0, v)
    pa, ca = fn(np.array([0.0, 0.0, -1.0]))
    pb, cb = fn(np.array([0.0, 0.0, 1.0]))
    s = bc.Surface(V, uv, nv, nu, np.asarray(pa, float), np.asarray(pb, float), (0.5, 0.0), (0.5, 1.0))
    s.col = col
    s.col_a = (*ca, 1)
    s.col_b = (*cb, 1)
    return s


def ellipsoid(c, a, b, h, colour, nu=24, nv=16, fn_col=None, lump=0.0, seed=0):
    """A small ellipsoid part (head, eye, lamella) at c with half sizes a, b, h along X, Y, Z."""
    off = Vector((seed * 1.3, seed * 0.7, 0.3))

    def f(d):
        p = d / math.sqrt((d[0] / a) ** 2 + (d[1] / b) ** 2 + (d[2] / h) ** 2)
        if lump:
            p = p * (1 + lump * noise.noise(Vector(p) * 0.8 + off))
        col = fn_col(d, p) if fn_col else colour
        return np.asarray(c, float) + p, col
    return blob(f, nu, nv)


def superq(d, a, b, c, e1, e2):
    """Point of a superellipsoid (half sizes a, b, c; e1 along Z, e2 round Z; 1 = ellipsoid, small = boxy) in the
    unit direction d."""
    x, y, z = abs(d[0]) + 1e-9, abs(d[1]) + 1e-9, abs(d[2]) + 1e-9
    F = ((x / a) ** (2 / e2) + (y / b) ** (2 / e2)) ** (e2 / e1) + (z / c) ** (2 / e1)
    return d * F ** (-e1 / 2)


def limb(points, r0, r1, colour, around=8, per=6, bumps=0, bump_amp=0.0):
    """A thin tapered tube through control points (legs, tails, antennae, mandibles)."""
    P = bc.catmull([np.asarray(p, float) for p in points], per)
    P, _ = bc.resample(P, max(0.04, min(r0, r1) * 0.8))
    L = bc.length(P)

    def rad(i, s, th):
        q = s / max(L, 1e-6)
        r = r0 + (r1 - r0) * q
        if bumps:
            r *= 1 + bump_amp * max(0.0, math.cos(math.pi * bumps * q * 2)) ** 4
        return r
    s = bc.tube_surface(P, rad, around, up=(0, 0, 1))
    s.pole_a = P[0] - s.T[0] * r0 * 0.6
    s.pole_b = P[-1] + s.T[-1] * r1 * 0.6
    s.col = np.ones((s.n, s.k, 4))
    s.col[:, :, :3] = colour
    s.col_a = s.col_b = (*colour, 1)
    return s


def sheet(V, col):
    """An open grid surface (n, m, 3) mm with colours (n, m, 3) -> bmesh with UVMap, Motion and Col (wings)."""
    bm = bmesh.new()
    uvl = bm.loops.layers.uv.new("UVMap")
    mo = bm.loops.layers.uv.new("Motion")
    cl = bm.loops.layers.float_color.new("Col")
    n, m = V.shape[:2]
    vs = [[bm.verts.new(Vector(V[i, j]) * MM) for j in range(m)] for i in range(n)]
    for i in range(n - 1):
        for j in range(m - 1):
            f = bm.faces.new((vs[i][j], vs[i][j + 1], vs[i + 1][j + 1], vs[i + 1][j]))
            for loop, (a, b) in zip(f.loops, ((i, j), (i, j + 1), (i + 1, j + 1), (i + 1, j))):
                loop[uvl].uv = (b / (m - 1), a / (n - 1))
                loop[mo].uv = (a / (n - 1) * 0.2, 0.25 * a / (n - 1))
                loop[cl] = (*col[a, b], 1.0)
    return bm


# ---------------------------------------------------------------- moving a body onto the wire

def hook_frame(hook, pl):
    s = hook.s_of_fraction(pl["at"], pl.get("from", "bend_start"), pl.get("to", "tip"))
    p, t = hook.at(s)
    up = pl.get("up", "out")
    if up == "out":
        up = p - hook.pts["GapeCentre"]
    up = np.asarray(up, float)
    z0 = up - t * (up @ t)
    if np.linalg.norm(z0) < 1e-6:
        z0 = np.array([1.0, 0.0, 0.0]) - t * t[0]
    z0 /= np.linalg.norm(z0)
    sw = math.radians(pl.get("swing_deg", 0.0))
    Z = z0 * math.cos(sw) + np.cross(t, z0) * math.sin(sw)
    return p, t, Z


def mover(A, D, U, p, t, Z):
    d = np.asarray(D, float) / np.linalg.norm(D)
    u = np.asarray(U, float) - d * (d @ np.asarray(U, float))
    u /= np.linalg.norm(u)
    Lb = np.stack([d, u, np.cross(d, u)])
    H = np.stack([t, Z, np.cross(t, Z)], axis=1)
    M = H @ Lb
    A = np.asarray(A, float)

    def f(q):
        return (np.asarray(q, float) - A) @ M.T + p
    return f


def move(surf, f):
    surf.V = f(surf.V.reshape(-1, 3)).reshape(surf.V.shape)
    if surf.pole_a is not None:
        surf.pole_a = f(surf.pole_a)
    if surf.pole_b is not None:
        surf.pole_b = f(surf.pole_b)


def motion(surf, held, free, grow=0.0):
    """Motion UV: x = mm from the hold / 100, y = freedom (free + grow per mm away from the hold, capped at 1)."""
    d = np.linalg.norm(surf.V - np.asarray(held), axis=2)
    uv2 = np.zeros((surf.n, surf.k + 1, 2))
    uv2[:, :surf.k, 0] = d / 100
    uv2[:, :surf.k, 1] = np.clip(free + grow * d, 0, 1)
    uv2[:, surf.k] = uv2[:, 0]
    surf.uv2 = uv2
    da = np.linalg.norm(surf.pole_a - held) if surf.pole_a is not None else 0
    db = np.linalg.norm(surf.pole_b - held) if surf.pole_b is not None else 0
    surf.uv2_a = (da / 100, min(1.0, free + grow * da))
    surf.uv2_b = (db / 100, min(1.0, free + grow * db))


def emit(spec, name, surf, coll, mat):
    return bc.to_object("%s_%s" % (spec["id"], name), surf.to_bmesh(), coll, (mat,))


def hair_tube(points, r, colour, around=3):
    """One fine hair (seta) through its control points: a thin tube of few rings, tapering to a point."""
    P = bc.catmull([np.asarray(q, float) for q in points], 3)
    L = bc.length(P)
    P, _ = bc.resample(P, max(L / 4.0, 1e-4))
    s = bc.tube_surface(P, lambda i, si, th: r * (1 - 0.7 * si / max(L, 1e-9)), around, up=(0, 0, 1))
    s.pole_a = P[0]
    s.pole_b = P[-1] + s.T[-1] * r * 0.3
    s.col = np.ones((s.n, s.k, 4))
    s.col[:, :, :3] = colour
    s.col_a = s.col_b = (*colour, 1)
    return s


def emit_many(spec, name, surfs, coll, mat):
    """Many small surfaces (hairs) as one mesh object."""
    bm = None
    for sf in surfs:
        bm = sf.to_bmesh(bm)
    return bc.to_object("%s_%s" % (spec["id"], name), bm, coll, (mat,))


# ---------------------------------------------------------------- seeds, grains, pellets

def _voronoi_edge(p, scale, off):
    dist, _ = noise.voronoi(Vector(p) * scale + off, distance_metric='DISTANCE', exponent=2.5)
    return (dist[1] - dist[0]) / scale


def seed_surface(g, seed, k):
    """One seed in its own frame: the wire runs along local Y, local Z is its 'up'. Returns (surface, A)."""
    rnd = random.Random(seed * 31 + k)
    jt = g.get("jitter", 0.06)

    def j():
        return 1 + rnd.uniform(-jt, jt)
    off = Vector((seed * 1.7 + k * 3.3, k * 2.1, 0.5))
    shape = g["shape"]
    nu, nv = g.get("around", 40), g.get("rings", 30)
    if shape == "hemp":
        # a hemp achene: lens-shaped (thickness X), the keel round its edge in the plane x = 0; cooked it splits
        # along the keel from the top and the white kernel bulges out
        a, b, c = g["thickness_mm"] / 2 * j(), g["width_mm"] / 2 * j(), g["length_mm"] / 2 * j()
        husk, vein, kern = lin(g["colour"]), lin(g["colour_vein"]), lin(g["colour_kernel"])
        split = g.get("split_mm", 0.9) * (0.7 + 0.6 * rnd.random())

        def f(d):
            p = d / math.sqrt((d[0] / a) ** 2 + (d[1] / b) ** 2 + (d[2] / c) ** 2)
            p[2] *= 1 + 0.08 * max(0.0, d[2]) ** 2                       # a little pointed at the top
            keel = math.exp(-(p[0] / 0.2) ** 2)
            p = p + d * 0.06 * keel
            opening = split * bc.smoothstep(-0.2, 0.8, p[2] / c)
            # the split: about 20 degrees each side of the keel is the white kernel showing between the husk halves
            gapf = 1 - bc.smoothstep(0.1, 0.38, abs(d[0]))
            p[0] += math.copysign(opening / 2 * (1 - gapf), p[0]) if abs(p[0]) > 1e-6 else 0.0
            p = p + d * 0.35 * opening * gapf
            e = _voronoi_edge(p, 1.6, off)
            marb = 1 - bc.smoothstep(0.0, 0.09, e)
            col = husk * (1 - 0.6 * marb) + vein * 0.6 * marb
            col = col * (1 + 0.12 * noise.noise(Vector(p) * 2.0 + off))
            white = gapf * bc.smoothstep(0.15, 0.4, opening)
            col = col * (1 - white) + kern * white
            return p, col
        return blob(f, nu, nv), np.array([0.0, 0.0, -g.get("pierce_from_centre_mm", 0.0)])
    if shape == "pea":
        R = g["diameter_mm"] / 2 * j()
        body, hil, hil_rim = lin(g["colour"]), lin(g.get("colour_hilum", (0.55, 0.45, 0.2))), lin(g.get(
            "colour_hilum_rim", (0.95, 0.88, 0.55)))

        def f(d):
            r = R * (1 + 0.07 * noise.noise(Vector(d) * 1.1 + off) + 0.02 * noise.noise(Vector(d) * 3.5 + off)
                     + 0.006 * noise.noise(Vector(d) * 14 + off))
            # a soaked pea is never round: one shallow dent where the cotyledons meet
            r *= 1 - 0.06 * math.exp(-((d[2] - 0.7) / 0.35) ** 2 - (d[1] / 0.5) ** 2)
            p = d * r
            p[1] *= g.get("flatten", 0.92)
            # the hilum: an oval scar on +X, a little sunk, with a pale rim
            hd = math.hypot((d[1]) / 0.18, (d[2]) / 0.32) if d[0] > 0 else 9
            if hd < 1.4:
                p = p - d * 0.12 * max(0.0, 1 - hd)
            col = body * (1 + 0.05 * noise.noise(Vector(d) * 4 + off))
            if hd < 1.45:
                rim = bc.smoothstep(1.0, 1.3, hd) - bc.smoothstep(1.3, 1.45, hd)
                col = col * (1 - rim) + hil_rim * rim
            if hd < 1.0:
                col = hil
            # a split in the skin of a soaked, cooked pea
            crack = math.exp(-((d[2] - 0.15 * d[1] + 0.05 * noise.noise(Vector(d) * 5 + off)) / 0.025) ** 2) *                 bc.smoothstep(-0.6, 0.2, -d[0])
            p = p - d * 0.08 * crack
            col = col * (1 - 0.2 * crack)
            return p, col
        return blob(f, nu, nv), np.array([0.0, 0.0, -g.get("pierce_from_centre_mm", 0.0)])
    if shape == "barley":
        # pearl barley cooked: an ovoid grain (length Z), the ventral crease a dark groove along the -X face
        a, b, c = g["width_mm"] / 2 * j(), g["thickness_mm"] / 2 * j(), g["length_mm"] / 2 * j()
        body, crease = lin(g["colour"]), lin(g["colour_crease"])

        def f(d):
            p = d / math.sqrt((d[0] / a) ** 2 + (d[1] / b) ** 2 + (d[2] / c) ** 2)
            if d[0] < 0:
                gr = math.exp(-(p[1] / 0.32) ** 2) * (1 - bc.smoothstep(0.7, 0.98, abs(d[2])))
                p = p - d * g.get("crease_mm", 0.35) * gr * min(1.0, -d[0] * 3)
            else:
                gr = 0.0
            p = p * (1 + 0.03 * noise.noise(Vector(p) * 1.5 + off))
            col = body * (1 + 0.06 * noise.noise(Vector(p) * 3 + off))
            col = col * (1 - 0.7 * gr) + crease * 0.7 * gr
            # the swollen, burst ends of a cooked grain are whiter
            col = col * (1 - 0.25 * abs(d[2]) ** 4) + lin((0.97, 0.96, 0.92)) * 0.25 * abs(d[2]) ** 4
            return p, col
        return blob(f, nu, nv), np.array([0.0, 0.0, -g.get("pierce_from_centre_mm", 0.0)])
    if shape == "pellet":
        R = g["diameter_mm"] / 2 * j()
        H = g["length_mm"] / 2 * j()
        body, dark, light = lin(g["colour"]), lin(g["colour_dark"]), lin(g["colour_light"])

        def f(d):
            # the cylinder's axis is local X: the mesh's poles (local Z) fall on the curved side, not on the flat ends
            # (a pole on a flat end drew a star)
            q = superq(np.array([d[1], d[2], d[0]]), R, R, H, g.get("edge", 0.35), 1.0)
            p = np.array([q[2], q[0], q[1]])
            # extruded and cut: fine pits, a few coarse fishmeal grains
            pit = 0.05 * noise.noise(Vector(p) * 3.0 + off) + 0.04 * (1 - bc.smoothstep(0.0, 0.08, _voronoi_edge(
                p, 2.6, off)))
            p = p - d * pit
            n = noise.noise(Vector(p) * 4.5 + off)
            col = body * (1 + 0.12 * noise.noise(Vector(p) * 1.3 + off))
            if n > 0.45:
                col = dark
            elif n < -0.55:
                col = light
            return p, col
        return blob(f, nu, nv), np.array([0.0, 0.0, -g.get("pierce_from_centre_mm", 0.0)])
    raise ValueError("unknown seed shape " + shape)


def seeds_on_hook(spec, hook, coll, mats):
    g = spec["seed_bait"]
    mat = mats[g.get("material", "grain")]
    objs = []
    held = None
    for k, pl in enumerate(spec["places"]):
        surf, A = seed_surface(g, spec.get("seed", 1), k)
        p, t, Z = hook_frame(hook, pl)
        f = mover(A, (0, 1, 0), (0, 0, 1), p, t, Z)
        move(surf, f)
        held = p if held is None else held
        motion(surf, p, 0.0)
        objs.append(emit(spec, "%s%d" % (g["shape"].capitalize(), k), surf, coll, mat))
    return {"objects": objs, "points": {"BaitHeld": held},
            "notes": ["%d x %s on the wire (%s)" % (len(spec["places"]), g["shape"], g.get("what", ""))]}


# ---------------------------------------------------------------- paste

def paste_on_hook(spec, hook, coll, mats):
    """A ball of paste moulded round the bend: the eye and the upper shank bare, the point just covered or peeping
    out (spec), finger-flattened faces and soft lumps."""
    g = spec["paste"]
    seed = spec.get("seed", 1)
    sc = hook.s_of_fraction(g.get("centre_at", 0.5), "bend_start", "bend_end")
    pc, _ = hook.at(sc)
    centre = pc + (hook.pts["GapeCentre"] - pc) * g.get("toward_gape", 0.4) + np.asarray(g.get("shift_mm", (0, 0, 0)))
    ax, ay, az = (np.asarray(g["size_mm"], float) / 2)
    off = Vector((seed * 2.2, 1.1, 0.4))
    body, fleck = lin(g["colour"]), lin(g.get("colour_fleck", g["colour"]))
    flats = [np.array(v, float) / np.linalg.norm(v) for v in g.get("finger_flats", [(0, 1, 0.2), (0, -1, 0.1)])]

    def f(d):
        p = d / math.sqrt((d[0] / ax) ** 2 + (d[1] / ay) ** 2 + (d[2] / az) ** 2)
        v = Vector(p)
        p = p * (1 + g.get("lump", 0.05) * noise.fractal(v * 0.35 + off, 0.5, 2.0, 3))
        for fl in flats:                          # pressed by a fingertip: a flat cap
            h = p @ fl
            lim = np.linalg.norm(p) * 0.82
            if h > lim:
                p = p - fl * (h - lim) * 0.85
        # fingerprint-scale smears (0.4 mm ridges, very faint)
        p = p + d * 0.02 * math.sin(np.linalg.norm(p - flats[0] * 3) * 15.0)
        col = body * (1 + 0.06 * noise.noise(v * 1.2 + off))
        if noise.noise(v * 3.5 + off) > g.get("fleck_level", 0.55):
            col = fleck
        return centre + p, col
    surf = blob(f, g.get("around", 72), g.get("rings", 56))
    motion(surf, centre, 0.0)
    ob = emit(spec, "Paste", surf, coll, mats["paste"])
    # QA: how far the point's tip is from the paste's skin (+ out, - buried); the eye must stay out
    def inside(q):
        r = (q - centre) / np.array([ax, ay, az])
        return float(np.linalg.norm(r))
    tip = hook.pts["PointTip"]
    eye = hook.pts.get("EyeCentre", hook.pts["LineAttach"])
    notes = ["paste ball %.0f x %.0f x %.0f mm on the bend; point tip at %.2f of the ball's radius (> 1 = out), "
             "eye at %.2f" % (2 * ax, 2 * ay, 2 * az, inside(tip), inside(eye))]
    return {"objects": [ob], "points": {"BaitHeld": centre}, "notes": notes}


# ---------------------------------------------------------------- bread crust

def crust_on_hook(spec, hook, coll, mats):
    """A torn square of crust with its crumb: the crust face (+Y local, the way the point comes out) golden brown
    and smooth with fine blisters, the crumb side open-pored; hooked once through near an edge."""
    g = spec["crust"]
    seed = spec.get("seed", 1)
    ax, ay, az = np.asarray(g["size_mm"], float) / 2           # x across, y thickness (crust at +y), z across
    tc = g.get("crust_mm", 1.3)
    off = Vector((seed * 3.1, 0.2, 1.7))
    crust, crust_dark, crumb, pore = (lin(g["colour_crust"]), lin(g["colour_crust_dark"]), lin(g["colour_crumb"]),
                                      lin(g.get("colour_pore", (0.66, 0.6, 0.48))))

    smooth_only = [False]

    def f(d):
        p = superq(d, ax, ay, az, 1.0, g.get("squareness", 0.35))     # square in plan, round edges in thickness
        v = Vector(p)
        torn = bc.smoothstep(0.6, 0.95, max(abs(d[0]), abs(d[2])))
        p = p * (1 + 0.09 * torn * noise.fractal(v * 0.6 + off, 0.5, 2.0, 2))
        if smooth_only[0]:
            return p, crumb                      # the game's mesh: the blisters, cracks and pores go to its maps
        top = p[1] > ay - tc
        if top:
            blister = 0.06 * max(0.0, noise.noise(v * 1.8 + off))
            p = p + d * blister
            k = bc.smoothstep(ay - tc, ay - 0.2 * tc, p[1])
            col = crumb * (1 - k) + (crust * (1 - 0.35 * max(0.0, noise.noise(v * 0.9 + off))) +
                                     crust_dark * 0.35 * max(0.0, noise.noise(v * 0.9 + off))) * k
            # hairline cracks in the crust
            e = _voronoi_edge(p, 0.45, off)
            crk = (1 - bc.smoothstep(0.0, 0.05, e)) * k
            p = p - d * 0.08 * crk
            col = col * (1 - 0.35 * crk)
        else:
            cav = 0.0
            for s_, dep in ((0.9, 0.22), (2.2, 0.07)):          # gentler than the flake's: the crumb was spiky
                e = _voronoi_edge(p, s_, off)
                cav += dep * bc.smoothstep(0.05, 0.3 / s_, e)
            p = p - d * cav
            fcav = min(1.0, cav / 0.35)
            col = crumb * (1 - 0.45 * fcav) + pore * 0.45 * fcav
        return p, col
    surf = blob(f, g.get("around", 120), g.get("rings", 96))
    pl = spec["place"]
    p, t, Z = hook_frame(hook, pl)
    A = np.array(pl.get("through_local_mm", (ax * 0.4, 0.0, az * 0.35)))
    fmv = mover(A, (0, 1, 0), (0, 0, 1), p, t, Z)
    move(surf, fmv)
    motion(surf, p, 0.0, 0.03)
    ob = emit(spec, "Crust", surf, coll, mats["bread"])
    low = {}
    if spec.get("_export"):
        smooth_only[0] = True
        sm = blob(f, g.get("around", 120), g.get("rings", 96))
        move(sm, fmv)
        motion(sm, p, 0.0, 0.03)
        low[ob.name] = emit(spec, "CrustSmooth", sm, coll, mats["bread"])
    return {"objects": [ob], "points": {"BaitHeld": p}, "low": low,
            "notes": ["crust piece %.0f x %.0f mm, %.0f mm thick (crust %.1f mm), hooked once through the crust"
                      % (2 * ax, 2 * az, 2 * ay, tc)]}


# ---------------------------------------------------------------- cockchafer grub (pędrak)

def grub_on_hook(spec, hook, coll, mats):
    """Melolontha larva: a C-curled soft body (3 thoracic + 10 abdominal segments, folds across the back), the
    darkened rear sac, spiracles along the sides, an orange-brown head capsule with dark mandibles, three pairs of
    legs. Hooked once through the side of the body."""
    g = spec["grub"]
    seed = spec.get("seed", 1)
    rnd = random.Random(seed)
    L = g["length_mm"]
    R = g["diameter_mm"] / 2
    sweep = math.radians(g.get("curl_deg", 250))
    Rc = L / sweep
    a0 = math.radians(g.get("start_deg", 120))
    n = int(L / 0.18) + 1
    s = np.linspace(0, L, n)
    ang = a0 - sweep * s / L
    P = np.stack([np.zeros(n), Rc * np.cos(ang), Rc * np.sin(ang)], axis=1)
    out = np.stack([np.zeros(n), np.cos(ang), np.sin(ang)], axis=1)
    nseg = 13
    bounds = np.concatenate([[0.0], np.cumsum([0.055] * 3 + [0.0855] * 10)])
    bounds = bounds / bounds[-1] * L
    cream, sac, crease_c = lin(g["colour"]), lin(g["colour_sac"]), lin(g.get("colour_crease", g["colour"]))
    spir = lin(g.get("colour_spiracle", (0.72, 0.42, 0.16)))

    def env(sn):
        if sn < 0.24:
            e = 0.62 + 0.3 * bc.smoothstep(0.0, 0.24, sn)
        elif sn < 0.7:
            e = 0.92 + 0.08 * bc.smoothstep(0.24, 0.7, sn)
        else:
            e = 1.0 + 0.04 * math.sin(math.pi * (sn - 0.7) / 0.3)
        if sn > 0.93:
            e *= math.sqrt(max(0.0, 1 - ((sn - 0.93) / 0.075) ** 2)) * 0.9 + 0.1
        if sn < 0.02:
            e *= 0.85 + 0.15 * sn / 0.02
        return e

    def segpos(si):
        k = int(np.searchsorted(bounds, si)) - 1
        k = min(max(k, 0), nseg - 1)
        return k, (si - bounds[k]) / (bounds[k + 1] - bounds[k])

    def radius(i, si, th):
        sn = si / L
        k, ph = segpos(si)
        dd = min(ph, 1 - ph)
        crease = math.exp(-(dd / 0.08) ** 2)
        # dorsal annulets: three folds per abdominal segment across the back only
        fold = 0.0
        if k >= 3:
            fold = 0.5 + 0.5 * math.cos(TAU * 3 * ph)
        r = R * env(sn) * (1 - 0.07 * crease)
        return r, r
    surf = bc.tube_surface(P, radius, g.get("around", 40), up=(1, 0, 0))
    surf.pole_a = P[0] - surf.T[0] * R * 0.35
    surf.pole_b = P[-1] + surf.T[-1] * R * 0.1
    # per vertex: dorsal folds, colours (computed from the real vertex direction)
    col = np.ones((surf.n, surf.k, 4))
    for i in range(surf.n):
        sn = s[i] / L
        k, ph = segpos(s[i])
        dd = min(ph, 1 - ph)
        crease = math.exp(-(dd / 0.08) ** 2)
        for jj in range(surf.k):
            dv = surf.V[i, jj] - P[i]
            r = np.linalg.norm(dv)
            dv /= max(r, 1e-9)
            dors = float(dv @ out[i])                 # 1 on the back (outside of the C)
            lat = abs(float(dv @ np.array([1.0, 0, 0])))
            if k >= 3 and dors > 0:
                fold = (0.5 + 0.5 * math.cos(TAU * 3 * ph)) * dors
                surf.V[i, jj] += dv * R * 0.035 * fold
            if dors < 0:                              # a flatter belly (inside of the C)
                surf.V[i, jj] -= dv * R * 0.1 * (-dors) ** 2
            c = cream.copy()
            sf = bc.smoothstep(0.66, 0.78, sn) * (0.55 + 0.45 * max(0.0, dors)) * (1 - bc.smoothstep(0.95, 1.0, sn))
            c = c * (1 - 0.75 * sf) + sac * 0.75 * sf
            c = c * (1 - 0.12 * crease) + crease_c * 0.12 * crease
            # spiracles: segment 1 and abdominal 1-8, on the flanks
            if k in (0, 3, 4, 5, 6, 7, 8, 9, 10):
                sd = ((ph - 0.5) / 0.09) ** 2 + ((1 - lat) / 0.022) ** 2
                if sd < 1:
                    c = spir
            # sparse short bristles read as faint brown specks on the back
            if dors > 0.3 and noise.noise(Vector(surf.V[i, jj]) * 3.0 + Vector((seed, 0, 0))) > 0.62:
                c = c * 0.85
            col[i, jj, :3] = c
    surf.col = col
    surf.col_a = (*cream, 1)
    surf.col_b = (*sac, 1)
    parts = [("Body", surf, mats["grub"])]
    # head capsule in front of the first segment, facing along -T (the mouth towards the belly)
    t0 = surf.T[0]
    hc = P[0] - t0 * R * 0.95
    head_col = lin(g["colour_head"])
    dark = lin((0.08, 0.05, 0.03))
    fwd = -t0
    belly = -out[0]

    def hcol(d, p):
        return head_col * (0.85 + 0.15 * d[2])
    head = ellipsoid((0, 0, 0), R * 0.78, R * 0.62, R * 0.7, head_col, 28, 20, hcol, 0.02, seed)
    # head local: x lateral, y = fwd, z = dorsal (out[0]) -> world
    Mh = np.stack([np.array([1.0, 0, 0]), fwd, out[0]], axis=1)
    head.V = head.V @ Mh.T + hc
    head.pole_a = head.pole_a @ Mh.T + hc
    head.pole_b = head.pole_b @ Mh.T + hc
    parts.append(("Head", head, mats["chitin"]))
    for sgn in (-1, 1):
        base = hc + fwd * R * 0.55 + belly * R * 0.2 + np.array([sgn * R * 0.3, 0, 0])
        mand = limb([base, base + fwd * R * 0.35 + belly * R * 0.1, base + fwd * R * 0.5 + belly * R * 0.25
                     - np.array([sgn * R * 0.22, 0, 0])], R * 0.13, R * 0.04, dark, 8, 5)
        parts.append(("Mandible" + "LR"[sgn > 0], mand, mats["chitin"]))
        ant = hc + fwd * R * 0.35 + out[0] * R * 0.25 + np.array([sgn * R * 0.6, 0, 0])
        parts.append(("Antenna" + "LR"[sgn > 0], limb([ant, ant + fwd * R * 0.3 + np.array([sgn * R * 0.4, 0, 0]),
                                                         ant + fwd * R * 0.55 + np.array([sgn * R * 0.6, 0, 0])
                                                         - out[0] * R * 0.2], R * 0.08, R * 0.05, head_col, 6, 5),
                      mats["chitin"]))
    # legs on the three thoracic segments, from the belly side out and forwards
    leg_col = lin(g.get("colour_leg", (0.82, 0.6, 0.32)))
    for k in range(3):
        sk = (bounds[k] + bounds[k + 1]) / 2
        i = int(np.argmin(np.abs(s - sk)))
        for sgn in (-1, 1):
            lat = np.array([sgn * 1.0, 0, 0])
            rr = R * env(sk / L)
            b0 = P[i] - out[i] * rr * 0.55 + lat * rr * 0.55
            t = surf.T[i]
            ln = g.get("leg_mm", 5.5) * (0.85 + 0.15 * k)
            pts = [b0, b0 + lat * ln * 0.35 - out[i] * ln * 0.12, b0 + lat * ln * 0.55 - out[i] * ln * 0.38 - t * ln * 0.05,
                   b0 + lat * ln * 0.55 - out[i] * ln * 0.68 - t * ln * (0.1 - 0.12 * k + rnd.uniform(-0.05, 0.05))]
            parts.append(("Leg%d%s" % (k, "LR"[sgn > 0]), limb(pts, R * 0.16, R * 0.06, leg_col, 8, 6, 3, 0.25),
                          mats["chitin"]))
    # onto the wire: through the side of the body at hook_at
    sh = g.get("hook_at", 0.3) * L
    i = int(np.argmin(np.abs(s - sh)))
    A = P[i] + out[i] * R * g.get("through_off", 0.15)
    p, t, Z = hook_frame(hook, spec["place"])
    fmv = mover(A, (1, 0, 0), out[i], p, t, Z)
    objs = []
    for name, sf, m in parts:
        move(sf, fmv)
        motion(sf, p, 0.05 if name == "Body" else 0.3, 0.02)
        objs.append(emit(spec, name, sf, coll, m))
    return {"objects": objs, "points": {"BaitHeld": p},
            "notes": ["Melolontha grub %.0f mm, %.1f mm thick, curled %d deg, hooked once through the side at %.0f %% "
                      "of its length" % (L, 2 * R, g.get("curl_deg", 250), 100 * g.get("hook_at", 0.3))]}


# ---------------------------------------------------------------- bloodworm details (ochotka)

def bloodworm_parts(spec, surf, held, mats):
    """Chironomus plumosus larva's hard and small parts on a worm body (bait_shapes.worm_body, head at ring 0):
    the head capsule (sclerotised, yellow-brown, two eyespots a side, dark mouthparts), the fused anterior prolegs under
    the first thoracic segment with a crown of claws, the posterior prolegs at the end with claws, four anal tubules
    between them, two pairs of long ventral tubules on abdominal segment 8 (the plumosus group's "blood gills") and the
    dorsal procerci with tufts of dark setae. Sizes in mm for a ~15 mm, 1.1 mm thick 4th-instar larva (S)."""
    g = spec["bloodworm"]
    L = surf.length
    R = spec["worm"]["diameter_mm"] / 2
    S = surf.S

    def frame(s):
        i = int(np.clip(np.searchsorted(S, s), 0, len(S) - 1))
        return surf.V[i].mean(axis=0), surf.T[i], surf.N[i], surf.B[i]
    body = lin(g.get("colour_tubule", spec["worm"]["colour_ventral"]))
    pale = lin(g.get("colour_anal", (0.82, 0.5, 0.46)))
    amber = lin(g.get("colour_claws", (0.55, 0.36, 0.12)))
    dark = lin(g.get("colour_setae", (0.12, 0.08, 0.05)))
    parts = []

    # head capsule: local X forward (-T), Y lateral (B), Z dorsal (N)
    c0, T0, N0, B0 = frame(0.0)
    hl, hw, hh = g.get("head_mm", (0.62, 0.5, 0.44))
    hc = lin(g.get("colour_head", (0.58, 0.4, 0.14)))
    mouth = lin(g.get("colour_mouth", (0.16, 0.09, 0.04)))

    def fhead(d, p):
        c = hc * (0.8 + 0.2 * d[2])                                   # darker underneath
        if d[0] > 0.93:                                               # mandibles and labium at the very front
            c = mouth
        elif d[0] > 0.78:
            c = hc * 0.55 + mouth * 0.45
        for ex in (0.05, 0.3):                                        # two eyespots behind each other, each side
            if abs(abs(d[1]) - 0.8) < 0.2 and abs(d[0] - ex) < 0.14 and d[2] > -0.1:
                c = dark * 0.5
        return c
    head = ellipsoid((0, 0, 0), hl / 2, hw / 2, hh / 2, hc, 36, 26, fn_col=fhead)
    X = -T0
    origin = c0 + X * (hl * 0.5 + 0.05)          # the neck at the body's first ring: the whole capsule shows
    M = np.stack([X, B0, N0], axis=1)
    head.V = head.V @ M.T + origin
    head.pole_a = head.pole_a @ M.T + origin
    head.pole_b = head.pole_b @ M.T + origin
    parts.append(("Head", head, mats["chitin"]))

    # anterior prolegs: one fused stalk down and forward under the first thoracic segment, split at the tip
    c, T, N, B = frame(g.get("proleg_front_mm", 0.55))
    a = c - N * R * 0.55
    stalk = [a, a - N * 0.28 - T * 0.1, a - N * 0.48 - T * 0.24]
    parts.append(("ProlegFront", limb(stalk, 0.21, 0.17, body * 1.08, 8, 4), mats["worm"]))
    for sg in (-1, 1):
        tip = stalk[-1] - N * 0.12 - T * 0.06 + B * sg * 0.1
        parts.append(("ProlegFront" + "LR"[sg > 0], limb([stalk[-1], tip], 0.12, 0.1, body * 1.1, 7, 3), mats["worm"]))
        parts.append(("ClawsFront" + "LR"[sg > 0], ellipsoid(tip - N * 0.04, 0.1, 0.1, 0.06, amber, 10, 6),
                      mats["chitin"]))

    # posterior prolegs: a pair off the last segment, backwards and down, claws on the tips
    ce, Te, Ne, Be = frame(L)
    for sg in (-1, 1):
        a = ce - Ne * R * 0.35 + Be * sg * R * 0.35 - Te * 0.15
        pts = [a, a + Te * 0.45 - Ne * 0.12 + Be * sg * 0.1, a + Te * 0.72 - Ne * 0.22 + Be * sg * 0.17]
        parts.append(("ProlegBack" + "LR"[sg > 0], limb(pts, 0.17, 0.14, body * 1.05, 8, 4), mats["worm"]))
        parts.append(("ClawsBack" + "LR"[sg > 0], ellipsoid(pts[-1] + Te * 0.07, 0.08, 0.13, 0.13, amber, 10, 6),
                      mats["chitin"]))
    # anal tubules: two pairs of pale fingers between and above the posterior prolegs
    for k, (off, up) in enumerate(((-0.18, 0.02), (-0.06, 0.1), (0.06, 0.1), (0.18, 0.02))):
        a = ce + Ne * R * 0.15 + Be * off - Te * 0.1
        ln = g.get("anal_mm", 0.55)
        pts = [a, a + Te * ln * 0.5 + Be * off * 0.6 + Ne * up, a + Te * ln + Be * off * 1.3 + Ne * up * 1.6]
        parts.append(("Anal%d" % k, limb(pts, 0.075, 0.055, pale, 6, 4), mats["worm"]))

    # ventral tubules: two pairs on abdominal segment 8 (the 11th of 12), long, curving back along the belly
    vt = g.get("ventral_mm", 2.2)
    for k, sn in enumerate(g.get("ventral_at", (0.84, 0.9))):
        c, T, N, B = frame(sn * L)
        for sg in (-1, 1):
            a = c - N * R * 0.6 + B * sg * R * 0.4
            pts = [a, a - N * vt * 0.25 + T * vt * 0.12 + B * sg * 0.12,
                   a - N * vt * 0.45 + T * vt * 0.45 + B * sg * 0.22,
                   a - N * vt * 0.5 + T * vt * 0.85 + B * sg * 0.3]
            parts.append(("Ventral%d%s" % (k, "LR"[sg > 0]), limb(pts, 0.1, 0.07, body, 7, 4), mats["worm"]))

    # procerci: two dorsal stubs before the end, each with a fan of dark setae pointing back
    c, T, N, B = frame(L * 0.965)
    rnd = random.Random(spec.get("seed", 1) + 31)
    for sg in (-1, 1):
        a = c + N * R * 0.7 + B * sg * R * 0.3
        top = a + N * 0.14 + T * 0.08
        parts.append(("Procercus" + "LR"[sg > 0], limb([a, top], 0.07, 0.06, dark * 2.2, 6, 2), mats["chitin"]))
        for j in range(g.get("setae", 6)):
            f = (j - 2.5) / 2.5
            d = T * 1.0 + N * (0.35 + 0.15 * f) + B * sg * (0.12 + 0.22 * f)
            d /= np.linalg.norm(d)
            ln = g.get("setae_mm", 0.65) * rnd.uniform(0.8, 1.1)
            pts = [top, top + d * ln * 0.5 + N * 0.03, top + d * ln]
            parts.append(("Seta%d%s" % (j, "LR"[sg > 0]), limb(pts, 0.014, 0.008, dark, 4, 3), mats["chitin"]))
    for _, surf_p, _ in parts:
        motion(surf_p, held, 1.0)
    return parts


# ---------------------------------------------------------------- mayfly (jętka)

def _wing(base, costa, back, length, chord, ns, nc, cols, spots, seed, shape="paddle"):
    """A wing sheet: costa = the leading edge's direction, back = towards the trailing edge. shape "paddle": broad
    from a quarter of the way out, rounded tip (tegmina, hind wings); "tri": a mayfly's forewing, a triangle widening
    steadily from the narrow base to the long outer margin, whose apex rounds off quickly."""
    V = np.zeros((ns, nc, 3))
    C = np.zeros((ns, nc, 3))
    memb, vein, costal, spot = cols
    for i in range(ns):
        u = i / (ns - 1)
        if shape == "tri":
            cw = chord * (0.1 + 0.9 * u ** 0.85)
            if u > 0.84:
                cw *= math.sqrt(max(0.0, 1 - ((u - 0.84) / 0.16) ** 2)) * 0.94 + 0.06
        else:
            cw = chord * (0.16 + 0.84 * bc.smoothstep(0.0, 0.75, u) ** 0.7)
            if u > 0.72:
                cw *= math.sqrt(max(0.0, 1 - ((u - 0.72) / 0.28) ** 2)) * 0.97 + 0.03
        tipback = 0.25 * chord * bc.smoothstep(0.7, 1.0, u)           # the apex rounds back
        for j in range(nc):
            v = j / (nc - 1)
            V[i, j] = base + costa * (u * length) + back * (v * cw + tipback * v * 0.2) - costa * (
                0.12 * length * v * bc.smoothstep(0.75, 1.0, u))
            # slight camber
            V[i, j] += np.cross(costa, back) * 0.25 * math.sin(math.pi * v) * cw / chord
            c = memb.copy()
            if v < 0.12:
                c = costal
            # longitudinal veins (8 across) and crossveins
            if abs(((v * 8) % 1.0) - 0.5) > 0.465 or abs(((u * 22) % 1.0) - 0.5) > 0.478:
                c = vein
            for (su, sv, sr) in spots:
                if ((u - su) / sr) ** 2 + ((v - sv) / (sr * 2.2)) ** 2 < 1:
                    c = spot
            C[i, j] = c
    return V, C


def mayfly_on_hook(spec, hook, coll, mats):
    """Ephemera (green drake) adult: slim body (thorax, ten abdominal segments curving up at the end), three long
    tails, big upright forewings with veins and dark spots, small hindwings, six legs, big eyes. Hooked through the
    thorax from side to side (local frame: head +X, back +Z)."""
    g = spec["mayfly"]
    seed = spec.get("seed", 1)
    Lb = g["body_mm"]
    th_len = Lb * 0.26
    ab_len = Lb * 0.74
    n = 90
    xs = np.linspace(th_len, -ab_len, n)                         # head end first
    zs = np.where(xs < -ab_len * 0.45, 0.018 * (xs + ab_len * 0.45) ** 2, 0.0)
    P = np.stack([xs, np.zeros(n), zs], axis=1)
    R = g["thorax_mm"] / 2
    yel, brown, dark = lin(g["colour_abdomen"]), lin(g["colour_thorax"]), lin(g["colour_marks"])

    def radius(i, si, th):
        x = xs[i]
        if x > 0:
            q = x / th_len
            r = R * (0.75 + 0.25 * math.sin(math.pi * min(1.0, q * 1.05)))
        else:
            q = -x / ab_len
            r = R * (0.78 - 0.48 * q)
            ph = (q * 10) % 1.0
            r *= 1 - 0.06 * math.exp(-(min(ph, 1 - ph) / 0.08) ** 2)
        return r * 0.95, r
    body = bc.tube_surface(P, radius, 24, up=(0, 0, 1))
    body.pole_a = P[0] + np.array([R * 0.4, 0, 0])
    body.pole_b = P[-1] - np.array([0.15, 0, 0])
    col = np.ones((body.n, body.k, 4))
    for i in range(body.n):
        x = xs[i]
        for jj in range(body.k):
            d = body.V[i, jj] - P[i]
            d /= max(np.linalg.norm(d), 1e-9)
            top = max(0.0, d[2])
            if x > 0:
                c = brown * (0.75 + 0.25 * (1 - top))
            else:
                q = -x / ab_len
                c = yel.copy()
                seg = int(q * 10)
                # dark dorsal marks on the hind segments, a dark band at each segment's back edge
                if seg >= 6 and top > 0.35:
                    c = c * 0.35 + dark * 0.65
                ph = (q * 10) % 1.0
                if ph > 0.85:
                    c = c * 0.7 + dark * 0.3
            col[i, jj, :3] = c
    body.col = col
    body.col_a = (*brown, 1)
    body.col_b = (*dark, 1)
    parts = [("Body", body, mats["soft"])]
    hc = np.array([th_len + R * 0.75, 0, R * 0.15])
    parts.append(("Head", ellipsoid(hc, R * 0.6, R * 0.75, R * 0.65, brown, 20, 14), mats["chitin"]))
    eye_c = lin((0.07, 0.07, 0.08))
    for sgn in (-1, 1):
        parts.append(("Eye" + "LR"[sgn > 0], ellipsoid(hc + np.array([R * 0.25, sgn * R * 0.62, R * 0.3]), R * 0.42,
                                                       R * 0.42, R * 0.48, eye_c, 16, 12), mats["chitin"]))
    tail_c = lin(g.get("colour_tails", (0.22, 0.16, 0.1)))
    tl = Lb * g.get("tails", 1.15)
    tip = P[-1]
    for k, ang in enumerate((-14, 0, 14)):
        a = math.radians(ang)
        dirv = np.array([-math.cos(a), math.sin(a), 0.18])
        pts = [tip, tip + dirv * tl * 0.35 + np.array([0, 0, 0.6]), tip + dirv * tl * 0.7 + np.array([0, 0, 0.5]),
               tip + dirv * tl + np.array([0, 0, -0.3])]
        parts.append(("Tail%d" % k, limb(pts, 0.11, 0.045, tail_c, 6, 8), mats["chitin"]))
    wcols = (lin(g["colour_wing"]), lin(g["colour_vein"]), lin(g.get("colour_costal", g["colour_wing"])),
             lin(g["colour_spot"]))
    wl = g["wing_mm"]
    for sgn in (-1, 1):
        base = np.array([th_len * 0.62, sgn * R * 0.35, R * 0.75])
        costa = np.array([0.32, sgn * 0.1, 1.0])
        costa /= np.linalg.norm(costa)
        back = np.array([-1.0, sgn * 0.12, 0.0])
        back -= costa * (costa @ back)
        back /= np.linalg.norm(back)
        Vw, Cw = _wing(base, costa, back, wl, wl * g.get("wing_chord", 0.36), 30, 14, wcols,
                       [(0.42, 0.45, 0.05), (0.58, 0.55, 0.045), (0.7, 0.35, 0.04)], seed, "tri")
        parts.append(("Wing" + "LR"[sgn > 0], (Vw, Cw), mats["wing"]))
        hb = base + np.array([-th_len * 0.45, sgn * 0.1, -0.2])
        hcos = np.array([-0.4, sgn * 0.3, 1.0])
        hcos /= np.linalg.norm(hcos)
        hbk = np.array([-1.0, 0, -0.2])
        hbk -= hcos * (hcos @ hbk)
        hbk /= np.linalg.norm(hbk)
        Vh, Ch = _wing(hb, hcos, hbk, wl * 0.3, wl * 0.16, 10, 6, wcols, [], seed)
        parts.append(("HindWing" + "LR"[sgn > 0], (Vh, Ch), mats["wing"]))
    leg_c = lin(g.get("colour_legs", (0.45, 0.36, 0.22)))
    for k, (x0, fwd) in enumerate(((th_len * 0.8, 1.0), (th_len * 0.5, -0.2), (th_len * 0.2, -0.8))):
        for sgn in (-1, 1):
            b0 = np.array([x0, sgn * R * 0.5, -R * 0.7])
            ln = g.get("leg_mm", 7.0) * (1.35 if k == 0 else 1.0)
            pts = [b0, b0 + np.array([fwd * ln * 0.2, sgn * ln * 0.35, ln * 0.05]),
                   b0 + np.array([fwd * ln * 0.45, sgn * ln * 0.55, -ln * 0.35]),
                   b0 + np.array([fwd * ln * 0.7, sgn * ln * 0.62, -ln * 0.55])]
            parts.append(("Leg%d%s" % (k, "LR"[sgn > 0]), limb(pts, 0.17, 0.06, leg_c, 6, 6), mats["chitin"]))
    A = np.array([th_len * g.get("hook_at", 0.45), 0, -R * 0.1])
    p, t, Z = hook_frame(hook, spec["place"])
    fmv = mover(A, (0, 1, 0), (0, 0, 1), p, t, Z)
    objs = []
    for name, sf, m in parts:
        if isinstance(sf, tuple):
            Vw, Cw = sf
            Vw = fmv(Vw.reshape(-1, 3)).reshape(Vw.shape)
            ob = bc.to_object("%s_%s" % (spec["id"], name), sheet(Vw, Cw), coll, (m,))
            objs.append(ob)
            continue
        move(sf, fmv)
        motion(sf, p, 0.0 if name in ("Body", "Head") else 0.3, 0.03)
        objs.append(emit(spec, name, sf, coll, m))
    return {"objects": objs, "points": {"BaitHeld": p},
            "notes": ["Ephemera adult: body %.0f mm, wings %.0f mm, tails %.0f mm; hooked through the thorax"
                      % (Lb, wl, tl), "wings see-through in the game (spec translucent: alpha baked from the veins' colour)"]}


# ---------------------------------------------------------------- cockchafer (chrabąszcz)

def chafer_on_hook(spec, hook, coll, mats):
    """Melolontha melolontha adult (local: head +X, back +Z): red-brown elytra with the suture and faint ribs, black
    flanks with the white triangular marks, the pointed pygidium, black hairy pronotum and head, fanned antennae
    (7 lamellae, male), six legs with toothed fore tibiae. Hooked through the thorax from side to side."""
    g = spec["chafer"]
    seed = spec.get("seed", 1)
    L = g["length_mm"]
    s = L / 26.0
    off = Vector((seed * 2.0, 0.5, 0.1))
    ely, ely_dk, black, white, hair = (lin(g["colour_elytra"]), lin(g.get("colour_suture", (0.3, 0.14, 0.05))),
                                       lin(g.get("colour_black", (0.07, 0.065, 0.06))),
                                       lin(g.get("colour_white", (0.9, 0.88, 0.83))), lin((0.35, 0.33, 0.3)))
    ax, ay, az = 9.6 * s, 6.0 * s, 4.3 * s
    cA = np.array([-3.6 * s, 0, 0])
    edge = -0.18

    def fa(d):
        p = d / math.sqrt((d[0] / ax) ** 2 + (d[1] / ay) ** 2 + (d[2] / az) ** 2)
        if d[2] < 0:
            p[2] *= 0.72                                 # flatter belly
        # the elytra end before the rear: the abdomen tapers into the pygidium point (rear, down)
        if d[0] < -0.55:
            q = bc.smoothstep(-0.55, -1.0, d[0])
            p[0] -= 1.8 * s * q * (1 - abs(d[1]))
            p[2] -= 1.0 * s * q
        zn = d[2]
        if zn > edge:
            p = p + d * 0.12 * s * bc.smoothstep(edge, edge + 0.05, zn) * (1 - bc.smoothstep(edge + 0.05, edge + 0.12, zn))
            # four faint ribs per elytron
            rib = math.cos(abs(p[1]) / (ay / 4.5) * TAU) * (1 - abs(d[1]))
            p = p + d * 0.07 * s * rib
            p = p + d * 0.015 * s * noise.noise(Vector(p) * 6 + off)          # fine punctures
            c = ely * (1 + 0.1 * noise.noise(Vector(p) * 0.6 + off)) * (1 - 0.12 * rib)
            if noise.noise(Vector(p) * 9 + off) > 0.5:                          # the grey bloom of fine hairs
                c = c * 0.75 + hair * 0.6
            if abs(p[1]) < 0.22 * s:
                c = ely_dk
            if d[0] < -0.7 and zn > 0:
                c = c * 0.85
        else:
            c = black.copy()
            # white triangles on the flanks: five, point up
            if zn > -0.75 and abs(d[1]) > 0.35 and d[0] < 0.6 and d[0] > -0.75:
                xk = (p[0] / (2.3 * s)) % 1.0
                hgt = (zn - (-0.75)) / (edge + 0.75)
                if abs(xk - 0.5) < 0.42 * (1 - hgt):
                    c = white
            else:
                c = black * 0.7 + hair * 0.3 * max(0.0, noise.noise(Vector(p) * 3 + off))
        return cA + p, c
    parts = [("Abdomen", blob(fa, 64, 48), mats.get("hairy", mats["chitin"]))]
    pc = np.array([3.8 * s, 0, 0.4 * s])

    def fp(d, p):
        return black * (1 + 0.25 * max(0.0, noise.noise(Vector(p) * 2.5 + off))) + hair * 0.08
    parts.append(("Pronotum", ellipsoid(pc, 2.9 * s, 4.3 * s, 2.7 * s, black, 36, 24, fp, 0.02, seed),
                  mats.get("hairy", mats["chitin"])))
    hc = np.array([7.3 * s, 0, -0.1 * s])
    parts.append(("Head", ellipsoid(hc, 1.9 * s, 2.3 * s, 1.7 * s, black, 24, 18), mats["chitin"]))
    eye_c = lin((0.12, 0.08, 0.05))
    for sgn in (-1, 1):
        parts.append(("Eye" + "LR"[sgn > 0], ellipsoid(hc + np.array([0.3 * s, sgn * 1.9 * s, 0.1 * s]), 0.7 * s,
                                                       0.6 * s, 0.8 * s, eye_c, 14, 10), mats["chitin"]))
    brown = lin(g.get("colour_legs", (0.45, 0.24, 0.09)))
    # antennae: a short stalk, then the club of seven fanned lamellae
    for sgn in (-1, 1):
        a0 = hc + np.array([1.4 * s, sgn * 1.2 * s, -0.3 * s])
        a1 = a0 + np.array([0.9 * s, sgn * 1.3 * s, 0.2 * s])
        parts.append(("Antenna" + "LR"[sgn > 0], limb([a0, a0 + (a1 - a0) * 0.5 + np.array([0, 0, 0.2 * s]), a1],
                                                       0.18 * s, 0.12 * s, brown, 6, 5), mats["chitin"]))
        for k in range(g.get("lamellae", 7)):
            ang = math.radians(-35 + 70 * k / 6)
            dirv = np.array([math.cos(ang), sgn * 0.45, math.sin(ang)])
            dirv /= np.linalg.norm(dirv)
            c = a1 + dirv * 1.25 * s
            lam = ellipsoid((0, 0, 0), 1.3 * s, 0.09 * s, 0.32 * s, brown, 12, 8)
            # lamella local x -> dirv, y -> lateral
            yv = np.array([0, 1.0, 0]) - dirv * dirv[1]
            yv /= np.linalg.norm(yv)
            M = np.stack([dirv, yv, np.cross(dirv, yv)], axis=1)
            lam.V = lam.V @ M.T + c
            lam.pole_a = lam.pole_a @ M.T + c
            lam.pole_b = lam.pole_b @ M.T + c
            parts.append(("Lamella%d%s" % (k, "LR"[sgn > 0]), lam, mats["chitin"]))
    # legs: femur, tibia, five tarsomeres and claws
    for k, (x0, fw) in enumerate(((4.2 * s, 1.0), (0.6 * s, -0.1), (-2.2 * s, -1.0))):
        for sgn in (-1, 1):
            b0 = np.array([x0, sgn * 1.6 * s, -2.4 * s])
            knee = b0 + np.array([fw * 1.5 * s, sgn * 4.0 * s, 0.6 * s])
            ankle = knee + np.array([fw * 3.2 * s, sgn * 2.0 * s, -2.8 * s])
            end = ankle + np.array([fw * 3.4 * s, sgn * 1.6 * s, -0.9 * s])
            parts.append(("Femur%d%s" % (k, "LR"[sgn > 0]), limb([b0, (b0 + knee) / 2 + np.array([0, 0, 0.3 * s]), knee],
                                                                 0.55 * s, 0.42 * s, brown * 0.8, 10, 5), mats["chitin"]))
            parts.append(("Tibia%d%s" % (k, "LR"[sgn > 0]), limb([knee, (knee + ankle) / 2, ankle], 0.32 * s, 0.4 * s,
                                                                 brown, 10, 5, 3 if k == 0 else 0, 0.35),
                          mats["chitin"]))
            parts.append(("Tarsus%d%s" % (k, "LR"[sgn > 0]), limb([ankle, (ankle + end) / 2 + np.array([0, 0, 0.2 * s]),
                                                                  end], 0.16 * s, 0.1 * s, brown, 8, 6, 5, 0.3),
                          mats["chitin"]))
    # hairs: short grey-white hairs lying back over the pronotum (denser at its sides and front), a fringe of longer
    # ones along its lateral margins, and the long pale yellow felt under the thorax between the legs
    rnd = random.Random(seed * 131)
    hairs, felt_back = [], []
    pa_, pb_, pc_ = 2.9 * s, 4.3 * s, 2.7 * s
    grey = lin(g.get("colour_hair", (0.74, 0.71, 0.64)))
    felt = lin(g.get("colour_felt", (0.86, 0.8, 0.6)))

    def on_pronotum(d):
        q = d / math.sqrt((d[0] / pa_) ** 2 + (d[1] / pb_) ** 2 + (d[2] / pc_) ** 2)
        n = np.array([q[0] / pa_ ** 2, q[1] / pb_ ** 2, q[2] / pc_ ** 2])
        return pc + q, n / np.linalg.norm(n)
    n_top, n_under = g.get("hairs_pronotum", 260), g.get("hairs_under", 120)
    # for the bake the hairs are drawn thicker (hair_bake_thicken): a 0.036 mm hair is a fraction of a texel of the game's
    # map (about 0.09 mm a texel on the pronotum) and would average away; at ~1 texel it reads as the hairs' streaks
    thick = g.get("hair_bake_thicken", 3.0) if spec.get("_export") else 1.0
    # ... and darker in proportion (a hair three times as wide covers three times the surface: its colour moves towards
    # the black chitin under it so the pronotum is about as grey overall as with the fine hairs)
    if thick > 1.0:
        grey = black + (grey - black) * (1.6 / thick)
        felt = black + (felt - black) * (1.6 / thick)
    while len(hairs) < n_top:
        d = np.array([rnd.gauss(0, 1), rnd.gauss(0, 1), rnd.gauss(0, 1)])
        d /= np.linalg.norm(d)
        if d[2] < -0.35 or d[0] < -0.75:            # not under it, not where the elytra cover its back edge
            continue
        if rnd.random() > 0.45 + 0.55 * abs(d[1]) + 0.3 * max(0.0, d[0]):
            continue                                # sparser on the disc, denser at the sides and front
        base, n = on_pronotum(d)
        back = np.array([-1.0, 0.25 * d[1], 0.0])
        back -= n * (n @ back)
        back /= np.linalg.norm(back)
        margin = bc.smoothstep(0.75, 0.95, abs(d[1])) * (1 - bc.smoothstep(0.1, 0.5, abs(d[2])))
        ln = s * (0.45 + 0.35 * rnd.random() + 0.7 * margin)
        tip = base + (back * 0.85 + n * (0.35 + 0.3 * margin)) * ln
        mid = base + n * ln * 0.25 + (tip - base) * 0.45
        hairs.append(hair_tube([base, mid, tip], 0.018 * s * thick, grey * (0.85 + 0.3 * rnd.random())))
    for _ in range(n_under):
        x = rnd.uniform(-1.2, 5.4) * s
        y = rnd.uniform(-1.6, 1.6) * s
        base = np.array([x, y, -2.0 * s - 0.25 * s * (abs(y) / (1.6 * s)) ** 2])
        ln = s * rnd.uniform(1.0, 1.7)
        dv = np.array([-0.45 + rnd.uniform(-0.2, 0.2), rnd.uniform(-0.35, 0.35), -1.0])
        dv /= np.linalg.norm(dv)
        tip = base + dv * ln
        (hairs if x >= 1.5 * s else felt_back).append(
            hair_tube([base, base + dv * ln * 0.5 + np.array([-0.1 * s, 0, 0]), tip], 0.022 * s * thick,
                      felt * (0.85 + 0.25 * rnd.random())))
    A = np.array([g.get("hook_x_mm", 3.4) * s, 0, g.get("hook_z_mm", -0.6) * s])
    p, t, Z = hook_frame(hook, spec["place"])
    fmv = mover(A, (0, 1, 0), (0, 0, 1), p, t, Z)
    objs = []
    for name, sf, m in parts:
        move(sf, fmv)
        motion(sf, p, 0.0 if name in ("Abdomen", "Pronotum", "Head") else 0.35, 0.02)
        objs.append(emit(spec, name, sf, coll, m))
    for sf in hairs + felt_back:
        move(sf, fmv)
        motion(sf, p, 0.0, 0.02)
    # the hairs are a picture in the game (baked into the colour and normal maps of the part they grow on): hundreds of
    # tubes in its mesh would take the body's triangles; in the factory's renders they are geometry
    groups = {part: emit_many(spec, name, group, coll, mats["chitin"])
              for part, name, group in (("Pronotum", "Hairs", hairs), ("Abdomen", "HairsBelly", felt_back)) if group}
    bake_only = {}
    for part, hob in groups.items():
        if spec.get("_export"):
            bake_only["%s_%s" % (spec["id"], part)] = hob
        else:
            objs.append(hob)
    return {"objects": objs, "points": {"BaitHeld": p}, "bake_only": bake_only,
            "notes": ["Melolontha melolontha %.0f mm, hooked through the thorax from side to side" % L,
                      "%d hairs on the pronotum and %d under the thorax (geometry in the renders, baked into the "
                      "game's maps)" % (n_top, n_under)]}


# ---------------------------------------------------------------- grasshopper (konik polny)

def grasshopper_on_hook(spec, hook, coll, mats):
    """Chorthippus-type field grasshopper (local: head +X, back +Z): segmented abdomen with a pale belly, the
    saddle-shaped pronotum with its pale lateral keels, a big head with the face sloping down and back, large eyes,
    short thread antennae, leathery forewings (tegmina) lying along the back, small fore and middle legs and the
    jumping hind legs: a club-shaped femur with the herringbone pattern and a dark knee, the thin spined tibia folded
    under it. Hooked through the thorax under the pronotum from side to side."""
    g = spec["grasshopper"]
    seed = spec.get("seed", 1)
    L = g["length_mm"]
    s = L / 20.0
    off = Vector((seed * 1.7, 0.3, 0.9))
    body, belly, dark, keel = (lin(g["colour_body"]), lin(g.get("colour_belly", (0.72, 0.68, 0.42))),
                               lin(g.get("colour_dark", (0.16, 0.12, 0.07))), lin(g.get("colour_keel", (0.8, 0.76, 0.6))))
    # abdomen + thorax as one tube, head end first
    n = 80
    x0, x1 = 4.6 * s, -11.0 * s
    xs = np.linspace(x0, x1, n)
    zs = np.where(xs < -7.0 * s, 0.05 * (xs + 7.0 * s) ** 2 / s, 0.0)
    P = np.stack([xs, np.zeros(n), zs], axis=1)

    def radius(i, si, th):
        x = xs[i]
        if x > 0:
            r = 2.0 * s
        else:
            q = -x / (11.0 * s)
            r = s * (2.0 - 1.15 * q ** 1.4)
            ph = (q * 9) % 1.0
            r *= 1 - 0.07 * math.exp(-(min(ph, 1 - ph) / 0.07) ** 2)
        return r * 0.9, r * 1.08
    tube = bc.tube_surface(P, radius, 24, up=(0, 0, 1))
    tube.pole_a = P[0] + np.array([0.6 * s, 0, 0])
    tube.pole_b = P[-1] - np.array([0.5 * s, 0, 0])
    col = np.ones((tube.n, tube.k, 4))
    for i in range(tube.n):
        x = xs[i]
        for jj in range(tube.k):
            d = tube.V[i, jj] - P[i]
            d /= max(np.linalg.norm(d), 1e-9)
            c = body * (1 + 0.12 * noise.noise(Vector(tube.V[i, jj]) * 0.9 + off))
            if d[2] < -0.35:
                c = c * 0.35 + belly * 0.65
            if x < 0:
                ph = ((-x / (11.0 * s)) * 9) % 1.0
                if ph > 0.86:
                    c = c * 0.75
                if abs(d[2]) < 0.35 and abs(d[1]) > 0.8:                      # dark flank line
                    c = c * 0.55 + dark * 0.45
            col[i, jj, :3] = c
    tube.col = col
    tube.col_a = (*body, 1)
    tube.col_b = (*dark, 1)
    parts = [("Body", tube, mats["soft"])]
    # pronotum: a boxy saddle over the thorax with pale keels where the back turns into the sides
    pc = np.array([2.8 * s, 0, 0.55 * s])

    def fpro(d):
        p = superq(d, 2.3 * s, 2.35 * s, 2.35 * s, 1.0, 0.45)
        if d[2] < -0.2:
            p[2] *= 0.6
        p[2] += 0.25 * s * (d[0] ** 2) * (d[2] > 0)                        # the saddle: front and back raised
        c = body * (0.95 + 0.15 * noise.noise(Vector(p) * 1.4 + off))
        side = abs(d[1]) / (abs(d[1]) + abs(d[2]) + 1e-9)
        if d[2] > 0 and 0.42 < side < 0.56:
            c = keel
        elif d[2] > 0 and side > 0.56:
            c = c * 0.6 + dark * 0.4
        return pc + p, c
    parts.append(("Pronotum", blob(fpro, 40, 28), mats["chitin"]))
    # head: tall, the face slanting down and back
    hc = np.array([6.0 * s, 0, 0.5 * s])

    def fhead(d):
        p = d / math.sqrt((d[0] / (1.8 * s)) ** 2 + (d[1] / (1.75 * s)) ** 2 + (d[2] / (2.4 * s)) ** 2)
        p[0] += -0.55 * p[2]                                                 # face leans back towards the mouth
        c = body * (1.0 + 0.1 * noise.noise(Vector(p) * 1.5 + off))
        if d[2] < -0.6:
            c = c * 0.6 + belly * 0.4
        if abs(d[1]) > 0.6 and d[0] < 0.1 and d[2] > -0.2:                 # dark band behind the eye
            c = c * 0.5 + dark * 0.5
        return hc + p, c
    parts.append(("Head", blob(fhead, 28, 20), mats["chitin"]))
    eye_c = lin(g.get("colour_eye", (0.3, 0.22, 0.13)))
    for sgn in (-1, 1):
        ec = hc + np.array([0.55 * s, sgn * 1.45 * s, 0.85 * s])
        parts.append(("Eye" + "LR"[sgn > 0], ellipsoid(ec, 0.75 * s, 0.55 * s, 1.05 * s, eye_c, 16, 12),
                      mats["chitin"]))
        a0 = hc + np.array([1.25 * s, sgn * 0.6 * s, 1.35 * s])
        al = g.get("antenna_mm", 8.0) * s * 20.0 / L
        pts = [a0, a0 + np.array([0.45 * al, sgn * 0.12 * al, 0.32 * al]),
               a0 + np.array([0.82 * al, sgn * 0.3 * al, 0.42 * al]), a0 + np.array([1.0 * al, sgn * 0.42 * al, 0.36 * al])]
        parts.append(("Antenna" + "LR"[sgn > 0], limb(pts, 0.17 * s, 0.1 * s, body * 0.7, 6, 8, 14, 0.18),
                      mats["chitin"]))
        # palps under the face
        m0 = hc + np.array([0.2 * s, sgn * 0.6 * s, -2.1 * s])
        parts.append(("Palp" + "LR"[sgn > 0], limb([m0, m0 + np.array([0.5 * s, sgn * 0.3 * s, -0.5 * s]),
                                                   m0 + np.array([0.7 * s, sgn * 0.4 * s, -1.0 * s])],
                                                  0.14 * s, 0.1 * s, belly, 6, 4), mats["chitin"]))
    # tegmina: narrow leathery forewings along the back, edges over the flanks
    tcols = (lin(g.get("colour_wing", (0.42, 0.38, 0.22))), lin(g.get("colour_vein", (0.24, 0.2, 0.11))),
             lin(g.get("colour_costal", (0.55, 0.52, 0.32))), dark)
    for sgn in (-1, 1):
        base = np.array([1.0 * s, sgn * 0.35 * s, 1.95 * s])
        costa = np.array([-1.0, sgn * 0.05, -0.1])
        costa /= np.linalg.norm(costa)
        back = np.array([0.0, sgn * 0.55, -1.0])
        back -= costa * (costa @ back)
        back /= np.linalg.norm(back)
        Vw, Cw = _wing(base, costa, back, g.get("wing_mm", 11.0) * s * 20.0 / L, 2.6 * s, 26, 8, tcols,
                       [(0.35, 0.55, 0.05), (0.55, 0.5, 0.04), (0.72, 0.6, 0.035)], seed)
        Vw = Vw + np.array([0, sgn * 0.15 * s, 0])
        parts.append(("Tegmen" + "LR"[sgn > 0], (Vw, Cw), mats["chitin"]))
    # fore and middle legs
    leg_c = body * 0.85
    for k, (lx, fw) in enumerate(((4.0 * s, 1.0), (1.6 * s, 0.2))):
        for sgn in (-1, 1):
            b0 = np.array([lx, sgn * 1.2 * s, -1.6 * s])
            knee = b0 + np.array([fw * 1.2 * s, sgn * 2.2 * s, 0.4 * s])
            ankle = knee + np.array([fw * 1.4 * s, sgn * 0.8 * s, -2.4 * s])
            end = ankle + np.array([fw * 1.6 * s + 0.4 * s, sgn * 0.5 * s, -0.5 * s])
            parts.append(("Femur%d%s" % (k, "LR"[sgn > 0]), limb([b0, (b0 + knee) / 2 + np.array([0, 0, 0.2 * s]),
                                                                 knee], 0.38 * s, 0.3 * s, leg_c, 8, 5),
                          mats["chitin"]))
            parts.append(("Tibia%d%s" % (k, "LR"[sgn > 0]), limb([knee, (knee + ankle) / 2, ankle], 0.22 * s,
                                                                 0.2 * s, leg_c, 8, 5, 4, 0.25), mats["chitin"]))
            parts.append(("Tarsus%d%s" % (k, "LR"[sgn > 0]), limb([ankle, (ankle + end) / 2, end], 0.16 * s,
                                                                  0.09 * s, leg_c * 0.8, 6, 5, 3, 0.3),
                          mats["chitin"]))
    # hind legs: club femur up along the flank to the knee near the abdomen's end, tibia folded under it
    fem_c = lin(g.get("colour_femur", g["colour_body"]))
    tib_c = lin(g.get("colour_tibia", (0.5, 0.36, 0.16)))
    for sgn in (-1, 1):
        b0 = np.array([0.2 * s, sgn * 1.7 * s, -1.0 * s])
        knee = np.array([-9.6 * s, sgn * 2.5 * s, 1.5 * s])
        fem = limb([b0, b0 + (knee - b0) * 0.35 + np.array([0, sgn * 0.5 * s, 0.4 * s]), knee], 1.2 * s, 0.42 * s,
                   fem_c, 14, 8)
        # herringbone: chevrons along the outer face, darker underside, the black knee crescent
        for i in range(fem.n):
            q = i / max(fem.n - 1, 1)
            for jj in range(fem.k):
                th = TAU * jj / fem.k
                c = fem_c * (1 + 0.1 * noise.noise(Vector(fem.V[i, jj]) * 1.2 + off))
                chev = (q * 11 + 0.9 * abs(math.cos(th))) % 1.0
                if chev < 0.16:
                    c = c * 0.62
                if math.sin(th) * sgn < -0.55:
                    c = c * 0.55 + belly * 0.45
                if q > 0.9:
                    c = dark
                fem.col[i, jj, :3] = c
        fem.col_b = (*dark, 1)
        parts.append(("HindFemur" + "LR"[sgn > 0], fem, mats["chitin"]))
        ankle = np.array([-0.6 * s, sgn * 2.75 * s, -1.9 * s])
        parts.append(("HindTibia" + "LR"[sgn > 0], limb([knee, knee + (ankle - knee) * 0.5 + np.array([0, sgn * 0.3 * s,
                                                                                                    -0.4 * s]), ankle],
                                                       0.3 * s, 0.24 * s, tib_c, 8, 8, 12, 0.28), mats["chitin"]))
        end = ankle + np.array([2.2 * s, sgn * 0.3 * s, -0.4 * s])
        parts.append(("HindTarsus" + "LR"[sgn > 0], limb([ankle, (ankle + end) / 2, end], 0.2 * s, 0.1 * s,
                                                        tib_c * 0.85, 6, 5, 3, 0.3), mats["chitin"]))
    A = np.array([g.get("hook_x_mm", 2.6) * s, 0, g.get("hook_z_mm", -0.3) * s])
    p, t, Z = hook_frame(hook, spec["place"])
    fmv = mover(A, (0, 1, 0), (0, 0, 1), p, t, Z)
    objs = []
    for name, sf, m in parts:
        if isinstance(sf, tuple):
            Vw, Cw = sf
            Vw = fmv(Vw.reshape(-1, 3)).reshape(Vw.shape)
            objs.append(bc.to_object("%s_%s" % (spec["id"], name), sheet(Vw, Cw), coll, (m,)))
            continue
        move(sf, fmv)
        motion(sf, p, 0.0 if name in ("Body", "Pronotum", "Head") else 0.3, 0.02)
        objs.append(emit(spec, name, sf, coll, m))
    return {"objects": objs, "points": {"BaitHeld": p},
            "notes": ["Chorthippus-type field grasshopper %.0f mm, hooked through the thorax under the pronotum" % L]}


BUILDERS = {"seeds": seeds_on_hook, "paste": paste_on_hook, "crust": crust_on_hook, "grub": grub_on_hook,
            "mayfly": mayfly_on_hook, "chafer": chafer_on_hook,
            "grasshopper": grasshopper_on_hook}

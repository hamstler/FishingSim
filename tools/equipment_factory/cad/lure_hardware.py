"""Lure hardware: trebles, jig hooks, split rings, wire eyes and wrapped loops, clevises, snaps and swivels.

Every hanging part is built in its own frame: the pivot (origin) is the inner top of its hole (where it rests on the
part it hangs from), local -Y is the hanging direction, and the plane of its hole is the local YZ plane (normal +X).
`hang_point` is the inner bottom of the part's own hole (where its child rests). Chained parts alternate their hole
planes (see chain()).

Sizes are tables of ESTIMATED dimensions (S): typical proportions of the size classes read from catalogue drawings
and measured samples in general; no maker's figures are copied and none is claimed as confirmed. Status per value in
docs/FishingEquipmentFactory/LURE_GENERATOR_SPEC.md."""
import math

import numpy as np

from cad.lure_mesh import (TESS, Mesh, merge, tube, sweep, join, smooth_joins, arc_points, helix_points, circle2d,
                           rounded_rect2d, rot, affine, basis_from)

# ------------------------------------------------------------------ size tables (S)
# treble: overall length eye top..bend bottom, gap (shank to point, inner), wire diameter, eye inner diameter
TREBLES = {
    "#14": (8.0, 2.6, 0.40, 1.2), "#12": (9.6, 3.2, 0.46, 1.3), "#10": (11.5, 4.0, 0.55, 1.5),
    "#8": (13.5, 4.8, 0.65, 1.7), "#6": (16.0, 5.8, 0.75, 2.0), "#4": (19.0, 7.0, 0.90, 2.3),
    "#2": (23.0, 8.5, 1.05, 2.7), "#1": (26.0, 9.5, 1.15, 3.0), "1/0": (29.0, 10.5, 1.30, 3.3),
}
# split ring: outer diameter, radial width of the flat wire, axial thickness of one turn
SPLIT_RINGS = {
    "#0": (4.2, 0.55, 0.32), "#1": (5.0, 0.65, 0.38), "#2": (5.7, 0.75, 0.42), "#3": (6.5, 0.85, 0.48),
    "#4": (7.5, 1.00, 0.55), "#5": (8.6, 1.15, 0.62), "#6": (10.0, 1.30, 0.72),
}
# jig hook (90 deg eye): shank length eye..bend, gap, wire diameter
JIG_HOOKS = {
    "#6": (14.5, 5.6, 0.66), "#4": (17.0, 6.5, 0.75),  # (S) small jig heads (4 cm twister, 3 g)
    "#2": (20.0, 7.5, 0.85), "#1": (23.0, 8.5, 0.95), "1/0": (26.0, 9.5, 1.05), "2/0": (30.0, 11.0, 1.15),
    "3/0": (34.0, 12.5, 1.25), "4/0": (38.0, 14.0, 1.35),
}
# snap (agrafka) with a barrel swivel: snap length, swivel length, wire diameter
SNAP_SWIVELS = {"#3": (18.0, 10.0, 0.55), "#2": (21.0, 11.5, 0.6), "#1": (24.0, 13.0, 0.7)}


class Part:
    """A built hardware part: meshes in its own frame, the hang point for a child, metadata."""

    def __init__(self, name, meshes, hang_point=None, info=None):
        self.name = name
        self.meshes = meshes
        self.hang_point = None if hang_point is None else np.asarray(hang_point, float)
        self.info = info or {}


# ------------------------------------------------------------------ treble

# single hooks (jig, offset) on the game LODs: at least 6 sides (see lure_mesh.tube)
SINGLE_HOOK_MIN_SIDES = 6


def treble(size="#6", mat="hook_black_nickel", phase_deg=0.0, seg=14, point_style="needle"):
    """A treble of three brazed hooks: the shank is three touching wires (centres 2r/sqrt(3) off the axis), one of
    them continuing into the eye loop; each hook bends in a round bend into an in-turned needle point with a barb on
    its inner side. Pivot = inner top of the eye."""
    L, gap, d, eye_id = TREBLES[size]
    r = d / 2
    re_in = eye_id / 2
    Re = re_in + r                        # eye centreline radius
    yc_eye = -re_in                       # eye centre (pivot at the inner top)
    y_eye_bot = yc_eye - Re               # eye centreline bottom
    R3 = 2 * r / math.sqrt(3)             # shank wire centres off the axis
    y_bot = 2 * r - L + (Re - re_in) * 0  # outer bottom of the bend (outer top of the eye at y = 2r)
    rho = (gap + d) / 2                   # bend centreline radius
    y_bc = y_bot + r + rho                # bend centre height
    tip_y = y_bot + 0.47 * L              # point tip height
    meshes = []
    # the eye: one wire round, closed into the shank
    eye_path = arc_points((0, yc_eye, 0), (0, -1, 0), (0, 0, 1), Re, 0.0, 2 * math.pi, 72)
    meshes.append(tube(eye_path, r, seg, caps=(None, None)))
    for k in range(3):
        a = math.radians(phase_deg + 120 * k)
        out = np.array([math.cos(a), 0, math.sin(a)])
        x0 = R3
        # shank (straight), bend (semicircle in the plane of out and -Y), point leg up, in-turned point
        shank = np.array([out * x0 + [0, y, 0] for y in np.linspace(y_eye_bot + 0.6 * r, y_bc, 12)])
        bend = np.array([out * (x0 + rho - rho * math.cos(t)) + [0, y_bc - rho * math.sin(t), 0]
                         for t in np.linspace(0, math.pi, 40)])
        xl = x0 + 2 * rho
        leg_top = tip_y - 2.6 * d
        leg = np.array([out * xl + [0, y, 0] for y in np.linspace(y_bc, leg_top, 10)])
        # the point: turns in by ~9 degrees over its last part (a "beak" point), tapering to a needle
        n_pt = 24
        inturn = math.radians(9.0)
        lp = tip_y - leg_top
        pts = []
        for i in range(n_pt + 1):
            s = i / n_pt
            ang = inturn * s * s
            pts.append(out * (xl - lp * s * math.sin(ang) * 0.9) + [0, leg_top + lp * s * math.cos(ang * 0.5), 0])
        point = np.array(pts)
        path, joints = join(shank, bend, leg, point)
        path = smooth_joins(path, joints, d * 0.6, step=d / 5)
        # radius: full wire, the needle taper over the point
        seglen = np.linalg.norm(np.diff(path, axis=0), axis=1)
        s = np.concatenate([[0], np.cumsum(seglen)])
        s_tip0 = s[-1] - lp
        rr = np.full(len(path), r)
        m = s > s_tip0
        u = (s[m] - s_tip0) / lp
        rr[m] = r * np.maximum(1 - u, 0.0) ** (0.75 if point_style == "needle" else 1.0) + 0.012 * d * (1 - u)
        meshes.append(tube(path, rr, seg, caps=("round", "point")))
        if TESS < 0.3:      # LOD2-3: a barb of 0.4 mm is below a pixel there
            continue
        # barb: a wedge cut up from the inner side, pointing back down and in
        sb = s_tip0 + 0.32 * lp
        ib = int(np.searchsorted(s, sb))
        pb = path[ib]
        tb = path[min(ib + 1, len(path) - 1)] - path[max(ib - 1, 0)]
        tb /= np.linalg.norm(tb)
        inward = -out
        rb = rr[ib]
        base = pb + inward * rb * 0.25
        bdir = -tb * 0.82 + inward * 0.57
        bdir /= np.linalg.norm(bdir)
        blen = 1.25 * d
        bp = np.array([base + bdir * blen * t for t in np.linspace(0, 1, 10)])
        side = np.cross(tb, inward)
        sec = []
        for i, t in enumerate(np.linspace(0, 1, 10)):
            a_w = rb * 0.95 * (1 - t) + 0.01       # across the hook plane
            b_w = rb * 0.55 * (1 - t) + 0.008      # in the plane
            sec.append(np.stack([a_w * np.cos(np.linspace(0, 2 * math.pi, 10, endpoint=False)),
                                 b_w * np.sin(np.linspace(0, 2 * math.pi, 10, endpoint=False))], 1))
        meshes.append(sweep(bp, np.array(sec), caps=("flat", "point"), up=side))
    m = merge(meshes, mat, "Treble")
    info = {"kind": "treble", "size": size, "length_mm": L, "gap_mm": gap, "wire_mm": d, "eye_id_mm": eye_id,
            "status": "S"}
    return Part("Treble", [m], hang_point=None, info=info)


# ------------------------------------------------------------------ split ring

def split_ring(size="#3", mat="steel_ring", seg_round=360, start_deg=-60.0):
    """A split ring: flat wire (radial width w, axial thickness t, rounded edges) wound two turns, the turns touching,
    both ends ground to a bevel. Plane YZ (axis X); pivot = inner top, hang point = inner bottom."""
    od, w, t = SPLIT_RINGS[size]
    ri = od / 2 - w
    Rc = ri + w / 2
    turns = 2.0 if TESS >= 0.1 else 1.0      # LOD2-3: one turn (the second is under a pixel there)
    corner = 4
    if TESS < 1.0:          # game LODs (cad/lure_mesh.py LURE_TESS)
        seg_round = max(12, int(round(seg_round * TESS ** 1.5)))
        corner = max(1, int(round(4 * TESS))) if TESS >= 0.15 else 0   # LOD2-3: a plain flat band
    a0 = math.radians(start_deg)
    a1 = a0 + 2 * math.pi * turns - 0.12
    n = int(seg_round * turns)
    pitch = t * 1.04
    # e1 = +Y (top), axis +X: the ring centre sits ri + w/2 below the centreline top -> pivot at the inner top
    cen = np.array([0.0, -ri, 0.0])
    path = helix_points(cen, (1, 0, 0), (0, 1, 0), Rc, pitch, a0, a1, n)
    path[:, 0] -= path[:, 0].mean()
    # section in the sweep's (N, B): N ~ radial (the RMF of a helix stays close to the principal normal)
    base = rounded_rect2d(t * 0.98, w, min(t, w) * 0.38, corner)
    sec = np.broadcast_to(base, (len(path),) + base.shape).copy()
    # bevelled ends: over the last ~35 degrees the radial width shrinks from the outside
    ang = np.linspace(a0, a1, n)
    for e, sgn in ((0, 1), (1, -1)):
        ae = a0 if e == 0 else a1
        u = np.clip(1 - np.abs(ang - ae) / math.radians(35), 0, 1)
        sec[:, :, 1] *= (1 - 0.55 * u)[:, None]
        sec[:, :, 0] *= (1 - 0.25 * u)[:, None]
    # orient the section so its "w" lies radially: fix N to point from the axis to the path
    radial = path - np.stack([path[:, 0], np.full(n, cen[1]), np.full(n, cen[2])], 1)
    radial /= np.linalg.norm(radial, axis=1)[:, None]
    m = _sweep_with_normals(path, sec, radial, caps=("flat", "flat"))
    m.mat = mat
    m.name = "SplitRing"
    hang = np.array([0.0, -2 * ri, 0.0])
    info = {"kind": "split_ring", "size": size, "od_mm": od, "wire_w_mm": w, "wire_t_mm": t, "turns": turns,
            "status": "S"}
    return Part("SplitRing", [m], hang_point=hang, info=info)


def _sweep_with_normals(P, S, Nvec, caps=("flat", "flat")):
    """A sweep with given frame normals (section first axis along B = T x N, second along N)."""
    P = np.asarray(P, float)
    T = np.gradient(P, axis=0)
    T /= np.linalg.norm(T, axis=1)[:, None]
    N = Nvec - T * np.einsum("ij,ij->i", Nvec, T)[:, None]
    N /= np.linalg.norm(N, axis=1)[:, None]
    B = np.cross(T, N)
    # (first axis, second axis) = (B, N): B x N = -T, so flip the section's winding to keep the faces outwards
    rings = P[:, None, :] + S[..., :1] * N[:, None, :] * 0 + S[..., :1] * B[:, None, :] + S[..., 1:] * N[:, None, :]
    from cad.lure_mesh import grid
    rows = [rings]
    pole_s = pole_e = False
    if caps[0] == "flat":
        rows.insert(0, np.broadcast_to(P[0], rings[0].shape)[None])
        pole_s = True
    if caps[1] == "flat":
        rows.append(np.broadcast_to(P[-1], rings[-1].shape)[None])
        pole_e = True
    G = np.concatenate(rows, 0)
    m = grid(G, True, pole_s, pole_e)
    if m.volume() < 0:
        m.F = m.F[:, ::-1]
    return m


# ------------------------------------------------------------------ wire eyes and loops

def wire_eye(inner_d, wire_d, stem=2.0, mat="steel_wire", name="WireEye", seg=14, boss=None):
    """A closed wire eye (a hanger or a line tie standing out of a body): a ring in the YZ plane whose stem runs up
    into the body (+Y). Origin = where the stem leaves the body surface; hang point = the ring's inner bottom."""
    r = wire_d / 2
    Re = inner_d / 2 + r
    c = np.array([0.0, -Re - r * 0.4, 0.0])
    ring = arc_points(c, (0, 1, 0), (0, 0, 1), Re, 0.35, 2 * math.pi - 0.35, 60)
    stem_l = np.array([[0, stem, r * 1.05], [0, -r * 0.2, r * 1.05]])
    stem_r = np.array([[0, -r * 0.2, -r * 1.05], [0, stem, -r * 1.05]])
    path, joints = join(stem_l, ring, stem_r)
    path = smooth_joins(path, joints, wire_d * 0.9, step=wire_d / 6)
    meshes = [tube(path, r, seg, caps=("flat", "flat"))]
    hang = c + np.array([0, -inner_d / 2, 0])
    return Part(name, [merge(meshes, mat, name)], hang_point=hang,
                info={"kind": "wire_eye", "inner_d_mm": inner_d, "wire_mm": wire_d})


def wrapped_loop(z0, direction, inner_d, wire_d, wraps=2.5, seg=12):
    """The centreline of a wire loop formed at the end of a straight shaft lying on the Z axis and wrapped round the
    shaft (a spinner's line eye or hook loop). direction +1: the loop beyond z0 towards +Z, -1 towards -Z. The loop
    lies in the YZ plane. Returns (path, joints, loop_inner_far_point)."""
    sgn = float(direction)
    r = wire_d / 2
    Re = inner_d / 2 + r
    zc = z0 + sgn * (Re + 0.25 * wire_d)
    # leave the axis at an angle up into the loop, round it, come back down across the shaft and wrap it
    a_in = math.radians(200)
    ring = arc_points((0, 0, zc), (0, 0, -sgn), (0, 1, 0), Re, math.radians(25), math.radians(335), 90)
    lead = np.array([[0, 0, z0 - sgn * 2.0 * wire_d], [0, 0, z0]])
    wrap_start = np.array([0, -wire_d * 0.98, z0 - sgn * 0.6 * wire_d])
    hel = helix_points((0, 0, z0 - sgn * 0.6 * wire_d), (0, 0, -sgn), (0, -1, 0), wire_d * 0.98, wire_d * 1.08, 0,
                       2 * math.pi * wraps, int(36 * wraps))
    path, joints = join(lead, ring, hel)
    path = smooth_joins(path, joints, wire_d * 0.8, step=wire_d / 5)
    far = np.array([0, 0, zc + sgn * (Re - r)])
    return path, far


def spinner_shaft(length, wire_d, front_eye_id, rear_eye_id, wraps=2.5, mat="steel_wire"):
    """A spinner's shaft on the Z axis from z = 0 (the front loop's wraps) back to z = -length, with a wrapped line
    eye at the front and a wrapped hook loop at the back. Returns the Part (origin = the line eye's inner far point,
    i.e. where the line or snap pulls) and the z of the front and rear loops."""
    r = wire_d / 2
    shaft = np.array([[0, 0, 0.0 - 0.3 * wire_d], [0, 0, -length + 0.3 * wire_d]])
    meshes = [tube(np.linspace(shaft[0], shaft[1], 40), r, 12, caps=(None, None))]
    pf, far_f = wrapped_loop(0.0, +1, front_eye_id, wire_d, wraps)
    pr, far_r = wrapped_loop(-length, -1, rear_eye_id, wire_d, wraps)
    meshes.append(tube(pf, r, 12, caps=("round", "flat")))
    meshes.append(tube(pr, r, 12, caps=("round", "flat")))
    m = merge(meshes, mat, "Shaft")
    return m, far_f, far_r


def clevis(wire_d, width=1.7, thick=0.28, reach=2.6, span=2.4, mat="steel_wire"):
    """A folded clevis: a thin strip bent into a U round the blade's hole, both legs threaded on the shaft (Z axis)
    at z = +span/2 and -span/2 (the strip's holes are hidden by the shaft). The U opens towards +Y; the blade's hole
    sits at (0, reach, 0)."""
    leg_y0 = wire_d * 0.6
    p0 = np.array([[0, leg_y0, span / 2], [0, reach - 0.9, span / 2]])
    bend = arc_points((0, reach - 0.9, 0), (0, 0, 1), (0, 1, 0), span / 2, 0, math.pi, 30)
    p1 = np.array([[0, reach - 0.9, -span / 2], [0, leg_y0, -span / 2]])
    path, joints = join(p0, bend, p1)
    path = smooth_joins(path, joints, 0.4, step=0.08)
    corner, nring = 3, 40
    if TESS < 1.0:
        # game LODs: the strip's path thinned like a wire's, square-ish corners, fewer points round the legs' rings
        m = max(8, int(round(len(path) * TESS)))
        path = path[np.unique(np.round(np.linspace(0, len(path) - 1, m)).astype(int))]
        corner, nring = (1 if TESS < 0.15 else 2), max(6, int(round(60 * TESS)))
    sec = rounded_rect2d(width, thick, thick * 0.45, corner)
    # rings round the shaft at both legs
    meshes = [sweep(path, sec, caps=("flat", "flat"), up=(1, 0, 0))]
    # (LOD3: no rings, a 1.7 mm band on the shaft is under a pixel there, like a split ring's second turn)
    for z in ((span / 2, -span / 2) if TESS >= 0.06 else ()):
        ring = arc_points((0, 0, z), (0, 1, 0), (1, 0, 0), wire_d / 2 + thick / 2 + 0.05, 0, 2 * math.pi, nring)
        meshes.append(sweep(ring, rounded_rect2d(thick, width * 0.9, thick * 0.45, corner), caps=(None, None),
                            up=(0, 0, 1)))
    return merge(meshes, mat, "Clevis"), np.array([0, reach, 0.0])


# ------------------------------------------------------------------ jig hook (moulded into a head)

def jig_hook(size="2/0", eye_angle_deg=90.0, mat="hook_black_nickel", collar_len=6.0, seg=14):
    """A jig hook as moulded into a lead head: the eye stands up out of the head at eye_angle (90 deg), the shank runs
    back along -Z from the head's centre (origin) into the soft bait, a round bend and a point pointing up (+Y)
    and forwards. The barb is on the point's inner side. Returns (Part, points{eye, point_tip, bend_bottom})."""
    Ls, gap, d = JIG_HOOKS[size]
    r = d / 2
    eye_in = max(1.6, 1.25 * d + 0.4)
    Re = eye_in / 2 + r
    # the eye: up out of the head; the 90 deg bend inside the lead
    rise = 4.2 + Re
    eye_c = np.array([0, rise, 1.2])
    eye = arc_points(eye_c, (0, -1, 0), (0, 0, 1), Re, math.radians(15), 2 * math.pi - math.radians(15), 60)
    up = np.array([[0, 0.0, 1.2 - Re * 0.0], [0, rise - Re, 1.2 - 0.0]])
    shank = np.array([[0, 0.0, 1.2], [0, 0, -Ls + gap * 0.5]])
    rho = (gap + d) / 2
    zc = -Ls + gap * 0.5
    # a jig hook's point rides up: the bend turns up from the shank (y = 0) to the point leg at y = 2 rho
    tb_ = np.linspace(0, math.pi, 40)
    bend = np.stack([np.zeros(40), rho * (1 - np.cos(tb_)), zc - rho * np.sin(tb_)], 1)
    leg_len = 0.42 * Ls
    leg = np.array([[0, 2 * rho, zc], [0, 2 * rho, zc + leg_len - 2.4 * d]])
    lp = 2.4 * d * 1.2
    pt = np.array([[0, 2 * rho - lp * math.sin(math.radians(8)) * s * s, zc + leg_len - 2.4 * d + lp * s]
                   for s in np.linspace(0, 1, 20)])
    path, joints = join(eye[::-1], up[::-1], shank, bend, leg, pt)
    path = smooth_joins(path, joints, d * 0.8, step=d / 5)
    seglen = np.linalg.norm(np.diff(path, axis=0), axis=1)
    s = np.concatenate([[0], np.cumsum(seglen)])
    rr = np.full(len(path), r)
    s0 = s[-1] - lp
    msk = s > s0
    u = (s[msk] - s0) / lp
    rr[msk] = r * np.maximum(1 - u, 0) ** 0.75 + 0.012 * d * (1 - u)
    meshes = [tube(path, rr, seg, caps=("flat", "point"), n_min=SINGLE_HOOK_MIN_SIDES)]
    # barb on the inner (lower) side of the point
    ib = int(np.searchsorted(s, s0 + 0.32 * lp))
    pb = path[ib]
    tb = path[min(ib + 1, len(path) - 1)] - path[max(ib - 1, 0)]
    tb /= np.linalg.norm(tb)
    inward = np.array([0, -1.0, 0])
    bdir = -tb * 0.82 + inward * 0.57
    bdir /= np.linalg.norm(bdir)
    bp = np.array([pb + inward * rr[ib] * 0.25 + bdir * 1.25 * d * t for t in np.linspace(0, 1, 10)])
    sec = [np.stack([(rr[ib] * 0.95 * (1 - t) + 0.01) * np.cos(np.linspace(0, 2 * math.pi, 10, endpoint=False)),
                     (rr[ib] * 0.55 * (1 - t) + 0.008) * np.sin(np.linspace(0, 2 * math.pi, 10, endpoint=False))], 1)
           for t in np.linspace(0, 1, 10)]
    if TESS >= 0.3:     # LOD2-3: a barb of 0.4 mm is below a pixel there
        meshes.append(sweep(bp, np.array(sec), caps=("flat", "point"), up=(1, 0, 0)))
    pts = {"eye": (eye_c + np.array([0, Re - r, 0])).tolist(), "eye_centre": eye_c.tolist(),
           "point_tip": path[-1].tolist(), "bend_bottom": [0.0, 0.0, float(zc - rho)]}
    return Part("JigHook", [merge(meshes, mat, "JigHook")],
                info={"kind": "jig_hook", "size": size, "shank_mm": Ls, "gap_mm": gap, "wire_mm": d,
                      "eye_angle_deg": eye_angle_deg, "status": "S"}), pts


# offset worm hooks (EWG): shank from the Z-bend to the bend, gap, wire, eye inner diameter, offset neck (S: the class)
# (S) 0.7.0: #4 and #2 for 3-5 cm baits on weedless heads
OFFSET_HOOKS = {"#4": (16.0, 6.0, 0.62, 1.4, 2.6), "#2": (19.0, 7.0, 0.72, 1.6, 2.9),
                "#1": (22.0, 8.0, 0.8, 1.8, 3.2), "1/0": (25.0, 9.0, 0.9, 2.0, 3.5), "2/0": (28.0, 10.0, 0.95, 2.1, 3.8),
                "3/0": (31.0, 11.0, 1.0, 2.2, 4.0), "4/0": (34.0, 12.5, 1.1, 2.4, 4.3)}


def offset_hook(size="3/0", drop=5.0, mat="hook_black_nickel", seg=14, neck=None):
    """An offset worm hook as Texas-rigged in a soft bait: the eye in line with the hook at the origin (the line
    pulls at +Z), a short neck back along -Z, the Z-bend dropping by drop (to the bait's belly) and turning back
    again, the shank along -Z under the belly, a round bend turning up and the point leg running forwards at the gap
    above the shank (inside the bait, its tip just under the back's skin). Returns (Part, points{eye, point_tip,
    bend_back})."""
    Ls, gap, d, eye_in, neck0 = OFFSET_HOOKS[size]
    neck = neck0 if neck is None else neck   # a longer neck carries a lead head (offset jig head)
    r = d / 2
    Re = eye_in / 2 + r
    c = np.array([0.0, 0.0, -r])                      # the eye's centre: its far (front) inner edge at z = Re - r
    eye = arc_points(c, (0, 0, -1), (0, 1, 0), Re, math.radians(20), 2 * math.pi - math.radians(20), 60)
    z0 = c[2] - Re * math.cos(math.radians(20))
    neck_p = np.array([[0, eye[-1][1], z0], [0, 0, z0 - neck]])
    zb = z0 - neck - drop * 0.55
    zbend = np.array([[0, 0, z0 - neck], [0, -drop, zb]])
    zs = zb - Ls
    shank = np.array([[0, -drop, zb], [0, -drop, zs]])
    rho = (gap + d) / 2
    tb_ = np.linspace(0, math.pi, 40)
    bend = np.stack([np.zeros(40), -drop + rho * (1 - np.cos(tb_)), zs - rho * np.sin(tb_)], 1)
    leg_len = 0.36 * Ls
    yl = -drop + 2 * rho
    leg = np.array([[0, yl, zs], [0, yl, zs + leg_len - 2.4 * d]])
    lp = 2.4 * d * 1.2
    pt = np.array([[0, yl - lp * math.sin(math.radians(10)) * q * q, zs + leg_len - 2.4 * d + lp * q]
                   for q in np.linspace(0, 1, 20)])
    path, joints = join(eye, neck_p, zbend, shank, bend, leg, pt)
    path = smooth_joins(path, joints, d * 1.1, step=d / 5)
    seglen = np.linalg.norm(np.diff(path, axis=0), axis=1)
    sarc = np.concatenate([[0], np.cumsum(seglen)])
    rr = np.full(len(path), r)
    s0 = sarc[-1] - lp
    msk = sarc > s0
    u = (sarc[msk] - s0) / lp
    rr[msk] = r * np.maximum(1 - u, 0) ** 0.75 + 0.012 * d * (1 - u)
    meshes = [tube(path, rr, seg, caps=("flat", "point"), n_min=SINGLE_HOOK_MIN_SIDES)]
    ib = int(np.searchsorted(sarc, s0 + 0.32 * lp))
    pb = path[ib]
    tb = path[min(ib + 1, len(path) - 1)] - path[max(ib - 1, 0)]
    tb /= np.linalg.norm(tb)
    inward = np.array([0, -1.0, 0])
    bdir = -tb * 0.82 + inward * 0.57
    bdir /= np.linalg.norm(bdir)
    bp = np.array([pb + inward * rr[ib] * 0.25 + bdir * 1.25 * d * t for t in np.linspace(0, 1, 10)])
    sec = [np.stack([(rr[ib] * 0.95 * (1 - t) + 0.01) * np.cos(np.linspace(0, 2 * math.pi, 10, endpoint=False)),
                     (rr[ib] * 0.55 * (1 - t) + 0.008) * np.sin(np.linspace(0, 2 * math.pi, 10, endpoint=False))], 1)
           for t in np.linspace(0, 1, 10)]
    if TESS >= 0.3:     # LOD2-3: a barb of 0.4 mm is below a pixel there
        meshes.append(sweep(bp, np.array(sec), caps=("flat", "point"), up=(1, 0, 0)))
    pts = {"eye": [0.0, 0.0, float(c[2] + Re - r)], "point_tip": path[-1].tolist(),
           "bend_back": [0.0, float(-drop + rho), float(zs - rho)], "shank_y": -drop}
    return Part("OffsetHook", [merge(meshes, mat, "OffsetHook")],
                info={"kind": "offset_hook", "size": size, "shank_mm": Ls, "gap_mm": gap, "wire_mm": d,
                      "drop_mm": drop, "status": "S"}), pts


# ------------------------------------------------------------------ snap with a barrel swivel

def snap_swivel(size="#2", mat="steel_wire", brass="brass_swivel"):
    """A barrel swivel with a safety snap (agrafka z kretlikiem). Hangs along -Y, origin = the inner top of the
    swivel's line eye.
      swivel: a brass barrel (rounded ends, a slight waist at each end where the wire goes in), a closed wire eye at
              each end on a short neck; the top eye in the YZ plane, the bottom one turned 90 deg (XY plane)
      snap:   one wire: a loop through the swivel's bottom eye (YZ plane), leg A down, a round bend at the bottom,
              leg B up with an outward bow, and the latch, a small hook that wraps leg A from behind."""
    Ls, Lb, d = SNAP_SWIVELS[size]
    r = d / 2
    meshes, brass_m = [], []
    eye_in = 1.5 * d / 0.6
    Re = eye_in / 2 + r
    # top eye (YZ plane): inner top at y = 0
    yc_top = -eye_in / 2
    meshes.append(tube(arc_points((0, yc_top, 0), (0, 1, 0), (0, 0, 1), Re, 0.0, 2 * math.pi, 64), r, 12,
                       caps=(None, None)))
    neck = 0.6
    y_bar0 = yc_top - Re - neck                       # barrel's top end
    meshes.append(tube(np.array([[0, yc_top - Re + 0.2, 0], [0, y_bar0 - 0.6, 0]]), r * 1.05, 12, ("flat", "flat")))
    Lbar = max(Lb - 2 * (2 * Re + neck), 3.0)
    Rb = 1.05 * d / 0.6 * 1.15
    prof = smooth_profile_pts([(0.0, 0.0), (r * 1.3, 0.0), (Rb * 0.62, -0.18), (Rb * 0.78, -0.5),
                               (Rb * 0.95, -Lbar * 0.3), (Rb, -Lbar * 0.5), (Rb * 0.95, -Lbar * 0.7),
                               (Rb * 0.78, -Lbar + 0.5), (Rb * 0.62, -Lbar + 0.18), (r * 1.3, -Lbar),
                               (0.0, -Lbar)])
    G = []
    ang = np.linspace(0, 2 * math.pi, 40, endpoint=False)
    for rad, yy in prof:
        G.append([[rad * math.cos(t), y_bar0 + yy, rad * math.sin(t)] for t in ang])
    from cad.lure_mesh import grid
    bar = grid(np.array(G), True, True, True)
    if bar.volume() < 0:
        bar.F = bar.F[:, ::-1]
    bar.mat, bar.name = brass, "Barrel"
    brass_m.append(bar)
    y_bar1 = y_bar0 - Lbar
    # bottom eye (XY plane, normal Z)
    yc_low = y_bar1 - neck - Re
    meshes.append(tube(np.array([[0, y_bar1 + 0.6, 0], [0, yc_low + Re - 0.2, 0]]), r * 1.05, 12, ("flat", "flat")))
    meshes.append(tube(arc_points((0, yc_low, 0), (0, 1, 0), (1, 0, 0), Re, 0.0, 2 * math.pi, 64), r, 12,
                       caps=(None, None)))
    # the snap: its loop (YZ plane) round the bottom eye's wire, through the eye
    path, hang = snap_wire(yc_low - Re, Re * 0.85, Ls, d)
    meshes.append(tube(path, r, 12, caps=("round", "round")))
    m = merge(meshes, mat, "Snap")
    return Part("SnapSwivel", [m, merge(brass_m, brass, "Barrel")], hang_point=hang,
                info={"kind": "snap_swivel", "size": size, "snap_mm": Ls, "swivel_mm": Lb, "wire_mm": d,
                      "status": "S"})


def snap_wire(ys, rl, Ls, d):
    """Centreline of a safety snap hung on a wire whose centre is at (0, ys, 0) running along X: its loop (YZ plane,
    radius rl) round that wire, leg A down, a round bend at the bottom, leg B up with an outward bow, and the latch,
    a small hook that wraps leg A from behind. Returns (path, hang point = the bend's inner bottom)."""
    r = d / 2
    loop_c = np.array([0, ys - r * 0.2 - rl + r, 0.0])
    loop = arc_points(loop_c, (0, 1, 0), (0, 0, -1), rl, -0.6, 2 * math.pi - 0.9, 60)
    H = Ls
    y_top = loop_c[1] - rl
    rb = 0.15 * Ls                                     # bottom bend radius
    yb = y_top - H + rb
    zA0, zA1 = -0.5 * d, -rb                           # leg A from under the loop out to the bend
    legA = np.array([[0, y_top - k * (y_top - yb) / 30, zA0 + (zA1 - zA0) * (k / 30) ** 1.6] for k in range(31)])
    bend = arc_points((0, yb, 0), (0, 0, -1), (0, -1, 0), rb, 0.0, math.pi, 40)
    # leg B back up with a slight outward bow, ending level with the latch
    y_latch = y_top - 0.32 * H
    legB = []
    for k in range(1, 31):
        q = k / 30
        y = yb + q * (y_latch - yb)
        z = rb * (1 - q) + (0.9 * d) * q + 0.08 * Ls * math.sin(math.pi * q)
        legB.append([0, y, z])
    legB = np.array(legB)
    # latch: across behind leg A (+X side) and round it
    zA_l = zA0 + (zA1 - zA0) * ((y_top - y_latch) / (y_top - yb)) ** 1.6
    cross = np.array([[d * 0.6 * k / 10, y_latch + 0.05 * k, legB[-1, 2] + (zA_l - legB[-1, 2]) * k / 10]
                      for k in range(1, 11)])
    rc = d * 1.08
    curl = arc_points((0, y_latch + 0.5, zA_l), (1, 0, 0), (0, 0, -1), rc, 0.0, math.pi * 1.25, 30)
    path, jn = join(loop, legA, bend, legB, cross, curl)
    path = smooth_joins(path, jn, 0.5)
    return path, np.array([0, yb - rb - r, 0.0])


def smooth_profile_pts(points, n=12):
    """A smooth (r, z) profile through control points (Catmull-Rom)."""
    P = np.asarray(points, float)
    out = []
    for i in range(len(P) - 1):
        p0, p1, p2, p3 = P[max(i - 1, 0)], P[i], P[i + 1], P[min(i + 2, len(P) - 1)]
        for k in range(n):
            t = k / n
            out.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t
                              + (-p0 + 3 * p1 - 3 * p2 + p3) * t ** 3))
    out.append(P[-1])
    return [tuple(map(float, p)) for p in out]



# ball-bearing swivel with welded rings (S): body length, body diameter, ring outer diameter, ring wire
BEARING_SWIVELS = {"#1": (5.6, 2.6, 4.2, 0.6), "#2": (6.4, 3.0, 4.8, 0.7), "#3": (7.2, 3.4, 5.4, 0.8),
                   "#4": (8.2, 3.9, 6.2, 0.9)}


def _torus(c, n1, n2, R, r, seg_big=64, seg=12):
    """A closed ring (welded): centre c, plane spanned by n1, n2, centreline radius R, wire radius r."""
    return tube(arc_points(c, n1, n2, R, 0.0, 2 * math.pi, seg_big), r, seg, caps=(None, None))


def _revolve(prof, y0, n=40):
    """A closed body of revolution about Y from an (r, dy) profile starting at the axis (poles at both ends)."""
    from cad.lure_mesh import grid
    ang = np.linspace(0, 2 * math.pi, n, endpoint=False)
    G = np.array([[[rad * math.cos(t), y0 + yy, rad * math.sin(t)] for t in ang] for rad, yy in prof])
    m = grid(G, True, True, True)
    if m.volume() < 0:
        m.F = m.F[:, ::-1]
    return m


def bearing_swivel(size="#3", mat="nickel_polished", ring_mat="steel_ring"):
    """A ball-bearing swivel with welded rings (kretlik lozyskowy): a polished stainless housing (a slight barrel,
    chamfered ends, the rolled cap at the bottom with its crimp groove), a pin with a small eye out of each end and
    a welded ring through each eye. Top ring in the YZ plane with its inner top at the origin, the pins' eyes turned
    90 deg to their rings, bottom ring in the XY plane; hang point = the bottom ring's inner bottom."""
    Lb, Db, Dr, w = BEARING_SWIVELS[size]
    rw = w / 2
    Rr = Dr / 2 - rw                    # ring centreline radius
    ri = Dr / 2 - w                     # ring inner radius
    rings, steel, housing = [], [], []
    # top ring (YZ plane): inner top at y = 0
    yc1 = -ri
    rings.append(_torus((0, yc1, 0), (0, 1, 0), (0, 0, 1), Rr, rw))
    y_rw = yc1 - Rr                      # the ring wire's centre at its bottom (a YZ ring: the wire runs along Z there)
    # pin eye (XY plane) hooked over the ring's bottom wire
    wp = 0.62 * w                        # pin eye wire
    e_in = w * 1.35
    Re = e_in / 2 + wp / 2
    ye = y_rw + rw - e_in / 2            # eye inner top on the ring wire's top
    steel.append(_torus((0, ye, 0), (0, 1, 0), (1, 0, 0), Re, wp / 2, 40, 10))
    y_pin0 = ye - Re
    rb = Db / 2
    y_b0 = y_pin0 - 0.55                 # housing top
    steel.append(tube(np.array([[0, y_pin0 + wp * 0.3, 0], [0, y_b0 - 0.3, 0]]), wp * 0.62, 12, ("flat", "flat")))
    # housing: chamfered top, a slight barrel, the rolled cap at the bottom with a groove above it
    L = Lb
    prof = smooth_profile_pts([(0.0, 0.0), (wp * 0.7, 0.0), (rb * 0.72, -0.05), (rb * 0.92, -0.22), (rb, -0.55),
                               (rb * 1.015, -L * 0.45), (rb, -L * 0.68), (rb * 0.9, -L * 0.71), (rb * 0.9, -L * 0.75),
                               (rb * 0.97, -L * 0.78), (rb * 0.95, -L + 0.35), (rb * 0.8, -L + 0.08),
                               (wp * 0.7, -L), (0.0, -L)], 8)
    housing.append(_revolve(prof, y_b0, 48))
    y_b1 = y_b0 - L
    # bottom pin and eye (YZ plane), bottom ring (XY plane) through it
    y_pin1 = y_b1 - 0.55
    ye2 = y_pin1 - Re
    steel.append(tube(np.array([[0, y_b1 + 0.3, 0], [0, y_pin1 - wp * 0.3, 0]]), wp * 0.62, 12, ("flat", "flat")))
    steel.append(_torus((0, ye2, 0), (0, 1, 0), (0, 0, 1), Re, wp / 2, 40, 10))
    y_rw2 = ye2 - e_in / 2 + rw          # ring 2's top wire resting in the eye's inner bottom
    yc2 = y_rw2 - Rr
    rings.append(_torus((0, yc2, 0), (0, 1, 0), (1, 0, 0), Rr, rw))
    hang = np.array([0, yc2 - ri, 0.0])
    meshes = [merge(housing, mat, "Housing"), merge(steel + rings, ring_mat, "Rings")]
    return Part("BearingSwivel", meshes, hang_point=hang,
                info={"kind": "bearing_swivel", "size": size, "body_mm": [Lb, Db], "ring_od_mm": Dr, "ring_wire_mm": w,
                      "length_mm": round(-hang[1], 2), "status": "S"})


# steel leader (S): nylon-coated 7x7 wire; crimp sleeve length, wall
LEADER_WIRES = {"9kg": 0.36, "12kg": 0.45, "18kg": 0.54, "27kg": 0.64}


def _crimp(y_top, y_bot, half_a, half_b, axis_a, flare=1.08):
    """A crimp sleeve along -Y: an oval section (half_a along axis_a, half_b across), flared and rounded ends,
    two crimp dents across the middle."""
    P = np.array([[0, y, 0] for y in np.linspace(y_top, y_bot, 28)])
    k = 20
    ang = np.linspace(0, 2 * math.pi, k, endpoint=False)
    S = []
    n = len(P)
    for i in range(n):
        u = i / (n - 1)
        f = 1 + (flare - 1) * (max(0, 1 - u / 0.12) ** 2 + max(0, 1 - (1 - u) / 0.12) ** 2)
        dent = 1 - 0.1 * (math.exp(-((u - 0.35) / 0.07) ** 2) + math.exp(-((u - 0.65) / 0.07) ** 2))
        S.append(np.stack([half_b * f * np.cos(ang), half_a * f * dent * np.sin(ang)], 1))
    Nvec = np.broadcast_to(np.asarray(axis_a, float), P.shape).copy()
    return _sweep_with_normals(P, np.array(S), Nvec, caps=("flat", "flat"))


def steel_leader(length=200.0, strength="12kg", swivel="#3", snap="#2", mat="leader_coated", crimp_mat="crimp_black"):
    """A spinning leader (przypon stalowy): a ball-bearing swivel at the top, the coated wire looped through its
    bottom ring and crimped, the wire down to a loop crimped through a safety snap's loop. length = from the swivel's
    ring to the snap's loop (mm). The wire hangs straight (rest pose): the game draws a bending leader itself.
    Origin = the swivel ring's inner top; hang point = the snap's bend (where the lure's line tie sits)."""
    d = LEADER_WIRES[strength]
    r = d / 2
    sw = bearing_swivel(swivel)
    _, _, Dr, w = BEARING_SWIVELS[swivel]
    y_ring_wire = sw.hang_point[1] - w / 2        # bottom ring's wire centre at its bottom (runs along X there)
    rho = w / 2 + r + 0.04                        # loop radius round that wire
    cl = 5.0 if d < 0.5 else 6.0                  # crimp length
    ca, cb = d + 0.22, r + 0.22                   # crimp half sizes: two wires side by side along the loop's plane
    # top loop in the YZ plane round the ring wire (which runs along X)
    yt0 = y_ring_wire - rho - 2.2                 # crimp top
    yt1 = yt0 - cl
    loop_t = arc_points((0, y_ring_wire, 0), (0, 0, 1), (0, 1, 0), rho, -math.radians(55), math.radians(235), 50)
    tag_t = np.array([[0, yt1 - 1.0, r * 1.05], [0, yt0, r * 1.05]])
    leg_in = np.array([[0, yt0, r * 1.05], [0, y_ring_wire - rho * 0.6, rho * 0.75]])
    leg_out = np.array([[0, y_ring_wire - rho * 0.6, -rho * 0.75], [0, yt0, -r * 1.05], [0, yt1, -r * 1.05]])
    # main span, easing from z = -r to x = -r for the bottom loop (XY plane)
    yb_c0 = -length + 2.2 + cl                    # bottom crimp top (the snap's loop wire sits at y = -length)
    span = np.array([[-r * 1.05 * q, y, -r * 1.05 * (1 - q)] for q, y in
                     zip(np.linspace(0, 1, 60) ** 2, np.linspace(yt1 - 0.5, yb_c0 + 0.5, 60))])
    yb_c1 = yb_c0 - cl
    y_snap_wire = -length
    rho2 = r + d * 0.6 + 0.6                      # the snap's loop wire is thinner than a ring: a looser loop
    leg_b_in = np.array([[-r * 1.05, yb_c0, 0], [-r * 1.05, yb_c1, 0], [-rho2 * 0.75, y_snap_wire + rho2 * 0.6, 0]])
    loop_b = arc_points((0, y_snap_wire, 0), (-1, 0, 0), (0, -1, 0), rho2, -math.radians(55), math.radians(235), 50)
    leg_b_out = np.array([[rho2 * 0.75, y_snap_wire + rho2 * 0.6, 0], [r * 1.05, yb_c1, 0], [r * 1.05, yb_c0 + 1.0, 0]])
    path, jn = join(tag_t, leg_in, loop_t, leg_out, span, leg_b_in, loop_b, leg_b_out)
    path = smooth_joins(path, jn, d * 1.2, step=d / 4)
    wire = tube(path, r, 10, caps=("flat", "flat"))
    crimps = [_crimp(yt0, yt1, ca, cb, (0, 0, 1)), _crimp(yb_c0, yb_c1, ca, cb, (1, 0, 0))]
    # the snap: its loop round the leader's bottom loop wire (an XY-plane loop: its wire runs along X at the bottom)
    Ls, _, ds = SNAP_SWIVELS[snap]
    sp, hang = snap_wire(y_snap_wire - rho2, ds * 1.6, Ls, ds)
    snap_m = tube(sp, ds / 2, 12, caps=("round", "round"))
    meshes = sw.meshes + [merge([wire], mat, "Wire"), merge(crimps, crimp_mat, "Crimps"),
                          merge([snap_m], "steel_wire", "Snap")]
    return Part("SteelLeader", meshes, hang_point=hang,
                info={"kind": "steel_leader", "length_mm": length, "strength": strength, "wire_mm": d,
                      "swivel": swivel, "snap": snap, "crimp_mm": cl, "status": "S"})

# ------------------------------------------------------------------ chains

def hang_frame(parent_R, parent_hang_local, parent_t, parent_plane_normal_world, down_world):
    """World pose of a child hanging from a parent: pivot at the parent's hang point, local -Y = down, hole plane
    perpendicular to the parent's (normal = parent normal x down)."""
    p = parent_t + parent_R @ parent_hang_local
    d = np.asarray(down_world, float)
    d /= np.linalg.norm(d)
    n_c = np.cross(parent_plane_normal_world, d)
    if np.linalg.norm(n_c) < 1e-6:
        n_c = np.array([1.0, 0, 0])
    R = basis_from(-d, n_c)
    return R, p


# ------------------------------------------------------------------ silicone / rubber skirt

def flat_ribbon(P, up, width):
    """A flat strip of width along the path (2 vertices a row), its face turned to up (the skirt's radial
    direction); UV u = the arc length (mm), as sweep's."""
    P = np.asarray(P, float)
    T = np.gradient(P, axis=0)
    T /= np.maximum(np.linalg.norm(T, axis=1, keepdims=True), 1e-9)
    side = np.cross(T, np.asarray(up, float)[None, :])
    side /= np.maximum(np.linalg.norm(side, axis=1, keepdims=True), 1e-9)
    V = np.empty((2 * len(P), 3))
    V[0::2] = P - side * width / 2
    V[1::2] = P + side * width / 2
    i = np.arange(len(P) - 1) * 2
    F = np.concatenate([np.stack([i, i + 1, i + 3], 1), np.stack([i, i + 3, i + 2], 1)])
    s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))])
    UV = np.stack([np.repeat(s, 2), np.tile([0.0, 1.0], len(P))], 1)
    return Mesh(V, F, UV)


def skirt(collar_r, length, strands=48, width=0.9, thick=0.3, flare_deg=14.0, sag=0.12, band_len=2.4, seed=1,
          mat="skirt", spread=None, name="Skirt", ribbon_tess=0.15, rows_scale=1.5, min_rows=4, cross=True):
    """A skirt as tied on a jig or spinnerbait collar: a rubber band round the collar (z from 0 back to -band_len)
    and flat silicone strands (width x thick) from under the band's rear edge, flaring back along -Z by flare_deg,
    sagging (sag x length at the tip) and wavering a little. UV u = the strand's index / strands (the material picks
    each strand's colour from it), v along the strand. spread: angles (deg) of a partial skirt (frog legs: two
    bunches), None = all round. Origin = the band's front centre on the axis. ribbon_tess: flat ribbons under this
    LURE_TESS (hair of 0.18 mm: from LOD1); rows_scale, min_rows: rows along a strand on the game levels (1.5: with
    16 x sqrt(TESS) rows, 4-5 on LOD2-3, the chords cut the strands' waves by 1-2 mm and moved their tips). cross: a
    ribbon strand gets a second strip across it as wide as the strand is thick (a lone flat ribbon seen edge-on
    vanished, where the master's strand still shows its thickness: frog legs lost whole strands on LOD2-3)."""
    rng = np.random.default_rng(seed)
    rows = max(min_rows, int(round(16 * rows_scale * TESS ** 0.5))) if TESS < 1.0 else 16
    # game levels keep every strand of the master on its own random path (a subset of wider strands moved the
    # outline 12-31 % in the game-distance check): fewer rows along each, a plain 4-sided strand from 0.15
    # (hero 0.4, LOD1), a flat double-sided ribbon under it (LOD2-3: the 0.3 mm thickness is under a pixel there)
    ribbon = TESS < ribbon_tess
    # sweep() lays the section's first axis along up (the radial direction here): thick radially, the width round the
    # collar, so a strand lies flat on the collar as one cut from a sheet does (until 0.8.0 the strands stood on edge,
    # and the LOD ribbons, lying flat, differed from them strand by strand)
    sec = rounded_rect2d(thick, width, thick * 0.45, 2 if TESS >= 1.0 else 0)
    meshes = []
    if spread is None:
        angs = (np.arange(strands) + 0.5 * (np.arange(strands) % 2)) * 2 * math.pi / strands
        angs = angs + rng.normal(0, 0.04, strands)
    else:
        angs = np.radians(np.concatenate([rng.normal(a, s, strands // len(spread)) for a, s in spread]))
    order = rng.permutation(len(angs))
    r0 = collar_r + thick * 0.6
    for k, a in enumerate(angs):
        L = length * (1 + rng.normal(0, 0.06))
        fl = math.radians(flare_deg) * (1 + rng.normal(0, 0.25))
        s = np.linspace(0, 1, rows)
        rad = r0 + np.sin(fl) * L * s + rng.normal(0, 0.15) * L * s ** 2 * 0.3
        wav = 0.04 * L * np.sin(math.pi * s * (1.3 + rng.random()) + rng.random() * 6) * s
        aa = a + wav / np.maximum(rad, 1e-3)
        x = rad * np.cos(aa)
        y = rad * np.sin(aa) - sag * L * s ** 2
        z = -band_len * 0.7 - np.cos(fl) * L * s
        P = np.stack([x, y, z], 1)
        radial = np.array([math.cos(a), math.sin(a), 0.0])
        if ribbon:
            # a w x t strand seen at an angle shows w|cos| + t|sin|, two crossed strips only the larger of the two:
            # on average 2/pi t less, so the ribbon is that much wider (LOD2 strands read a pixel thinner at 160 px)
            m = flat_ribbon(P, radial, width + (2 / math.pi) * thick if cross else width)
            if cross:
                T = np.gradient(P, axis=0)
                T /= np.maximum(np.linalg.norm(T, axis=1, keepdims=True), 1e-9)
                side = np.cross(T, radial[None, :]).mean(0)
                m = merge([m, flat_ribbon(P, side / max(np.linalg.norm(side), 1e-9), thick)], mat, name)
        else:
            m = sweep(P, sec, caps=("flat", "flat"), up=tuple(radial))
        m.UV = np.stack([np.full(len(m.V), (order[k] + 0.5) / len(angs)), np.clip(m.UV[:, 0] / max(L, 1e-3), 0, 1)],
                        1) if m.UV is not None else None
        meshes.append(m)
    band = tube(np.array([[0, 0, 0.0], [0, 0, -band_len]]), r0 + thick * 0.5,
                max(10, int(round(40 * min(TESS, 1.0) ** 0.5))), caps=(None, None))
    band.UV = np.zeros((len(band.V), 2))
    meshes.append(band)
    return Part(name, [merge(meshes, mat, name)],
                info={"kind": "skirt", "strands": len(angs), "length_mm": length, "strand_mm": [width, thick],
                      "status": "S"})

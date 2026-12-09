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

from cad.lure_mesh import (Mesh, merge, tube, sweep, join, smooth_joins, arc_points, helix_points, circle2d,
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
    turns = 2.0
    a0 = math.radians(start_deg)
    a1 = a0 + 2 * math.pi * turns - 0.12
    n = int(seg_round * turns)
    pitch = t * 1.04
    # e1 = +Y (top), axis +X: the ring centre sits ri + w/2 below the centreline top -> pivot at the inner top
    cen = np.array([0.0, -ri, 0.0])
    path = helix_points(cen, (1, 0, 0), (0, 1, 0), Rc, pitch, a0, a1, n)
    path[:, 0] -= path[:, 0].mean()
    # section in the sweep's (N, B): N ~ radial (the RMF of a helix stays close to the principal normal)
    base = rounded_rect2d(t * 0.98, w, min(t, w) * 0.38, 4)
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
    sec = rounded_rect2d(width, thick, thick * 0.45, 3)
    # rings round the shaft at both legs
    meshes = [sweep(path, sec, caps=("flat", "flat"), up=(1, 0, 0))]
    for z in (span / 2, -span / 2):
        ring = arc_points((0, 0, z), (0, 1, 0), (1, 0, 0), wire_d / 2 + thick / 2 + 0.05, 0, 2 * math.pi, 40)
        meshes.append(sweep(ring, rounded_rect2d(thick, width * 0.9, thick * 0.45, 3), caps=(None, None),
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
    meshes = [tube(path, rr, seg, caps=("flat", "point"))]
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
    meshes.append(sweep(bp, np.array(sec), caps=("flat", "point"), up=(1, 0, 0)))
    pts = {"eye": (eye_c + np.array([0, Re - r, 0])).tolist(), "eye_centre": eye_c.tolist(),
           "point_tip": path[-1].tolist(), "bend_bottom": [0.0, 0.0, float(zc - rho)]}
    return Part("JigHook", [merge(meshes, mat, "JigHook")],
                info={"kind": "jig_hook", "size": size, "shank_mm": Ls, "gap_mm": gap, "wire_mm": d,
                      "eye_angle_deg": eye_angle_deg, "status": "S"}), pts


# ------------------------------------------------------------------ snap with a barrel swivel

def snap_swivel(size="#2", mat="steel_wire", brass="brass_swivel"):
    """A barrel swivel with a safety snap (agrafka z kretlikiem): the swivel's line eye at the top (origin = its
    inner top), the barrel, the snap's eye below, the snap's bent wire with its hooked latch. Hangs along -Y."""
    Ls, Lb, d = SNAP_SWIVELS[size]
    r = d / 2
    meshes = []
    eye_in = 1.6
    Re = eye_in / 2 + r
    # top eye (plane YZ)
    top = arc_points((0, -Re + r - r, 0), (0, 1, 0), (0, 0, 1), Re, 0.4, 2 * math.pi - 0.4, 50)
    top[:, 1] -= 0.0
    meshes.append(tube(top, r, 12, caps=("round", "round")))
    # barrel: a revolved bead (brass), hole ends
    yb0 = -2 * Re - 0.2
    prof = []
    for t in np.linspace(0, 1, 30):
        y = yb0 - t * (Lb - 2 * 2 * Re)
        rad = 1.15 + 0.55 * math.sin(math.pi * t) ** 0.6
        prof.append((rad, y))
    from cad.lure_mesh import grid
    ang = np.linspace(0, 2 * math.pi, 40, endpoint=False)
    G = np.array([[[rad * math.cos(a), y, rad * math.sin(a)] for a in ang] for rad, y in prof])
    bar = grid(G[::-1], True, False, False)
    if bar.volume() < 0:
        bar.F = bar.F[:, ::-1]
    # close the barrel ends with small discs
    bar_m = bar
    bar_m.mat = brass
    meshes_b = [bar_m]
    for yy, rad in ((prof[0][1], prof[0][0]), (prof[-1][1], prof[-1][0])):
        disk = tube(np.array([[0, yy + 0.01, 0], [0, yy - 0.01, 0]]), rad, 40, caps=("flat", "flat"))
        disk.mat = brass
        meshes_b.append(disk)
    # lower eye
    y_bar_end = prof[-1][1]
    low_c = np.array([0, y_bar_end - Re - 0.1, 0])
    low = arc_points(low_c, (1, 0, 0), (0, -1, 0), Re, -math.pi / 2 + 0.4, 3 * math.pi / 2 - 0.4, 50)
    low = np.stack([np.zeros(len(low)), low[:, 1], low[:, 0]], 1)
    meshes.append(tube(low, r, 12, caps=("round", "round")))
    # the snap: a long loop of wire (pear shaped) hanging from the lower eye, closing with a hooked latch
    ys = low_c[1] - Re
    H = Ls
    W = 0.30 * Ls
    pts = []
    for t in np.linspace(0, 2 * math.pi, 140):
        y = ys - H * (0.5 - 0.5 * math.cos(t)) * 1.0
        x = (W / 2) * math.sin(t) * (0.55 + 0.45 * (0.5 - 0.5 * math.cos(t)))
        pts.append((x, y, 0.0))
    snap = np.array(pts)
    meshes.append(tube(snap[3:-3], r, 12, caps=("round", "round")))
    hang = np.array([0, ys - H, 0.0])
    m = merge(meshes, mat, "Snap")
    return Part("SnapSwivel", [m] + [merge(meshes_b, brass, "Barrel")], hang_point=hang,
                info={"kind": "snap_swivel", "size": size, "snap_mm": Ls, "swivel_mm": Lb, "wire_mm": d,
                      "status": "S"})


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

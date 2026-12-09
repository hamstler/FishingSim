"""Shape helpers for the B-rep generators (build123d / OpenCASCADE). Millimetres everywhere.

Outlines are dense 2D point lists that are turned into periodic B-spline wires, so every loft section is one smooth
curve (G2 inside a section) and lofts through them are smooth B-spline surfaces (ruled=False)."""
import math
import os

import numpy as np
from build123d import (Axis, Edge, Face, Plane, Solid, Transition, Vector, Wire, loft, revolve, Location)


# ---------------------------------------------------------------- 2D curves (numpy)

def catmull_closed(pts, per=24, tension=0.5):
    P = np.asarray(pts, float)
    n = len(P)
    out = []
    for i in range(n):
        p0, p1, p2, p3 = P[i - 1], P[i], P[(i + 1) % n], P[(i + 2) % n]
        m1 = (p2 - p0) * tension
        m2 = (p3 - p1) * tension
        for k in range(per):
            t = k / per
            h00 = 2 * t ** 3 - 3 * t ** 2 + 1
            h10 = t ** 3 - 2 * t ** 2 + t
            h01 = -2 * t ** 3 + 3 * t ** 2
            h11 = t ** 3 - t ** 2
            out.append(p1 * h00 + m1 * h10 + p2 * h01 + m2 * h11)
    return np.array(out)


def resample_closed(P, n):
    P = np.asarray(P, float)
    Q = np.vstack([P, P[:1]])
    seg = np.linalg.norm(np.diff(Q, axis=0), axis=1)
    s = np.concatenate([[0], np.cumsum(seg)])
    t = np.linspace(0, s[-1], n, endpoint=False)
    return np.stack([np.interp(t, s, Q[:, k]) for k in range(Q.shape[1])], axis=1)


def area(P):
    x, y = P[:, 0], P[:, 1]
    return 0.5 * np.sum(x * np.roll(y, -1) - np.roll(x, -1) * y)


def offset_closed(P, d):
    """Offsets a smooth closed outline inwards by d (outwards for d < 0) along its normals."""
    P = np.asarray(P, float)
    T = np.roll(P, -1, axis=0) - np.roll(P, 1, axis=0)
    T /= np.linalg.norm(T, axis=1)[:, None]
    N = np.stack([-T[:, 1], T[:, 0]], axis=1)
    if area(P) < 0:
        N = -N
    d = np.asarray(d, float)
    return P + N * (d[:, None] if d.ndim == 1 else d)


def superellipse(a, b, n=2.5, N=48, front=None):
    """Superellipse half sizes a (u) and b (v); front scales the +v half (an egg/airfoil section)."""
    pts = []
    for i in range(N):
        t = 2 * math.pi * i / N
        c, s = math.cos(t), math.sin(t)
        u = a * math.copysign(abs(c) ** (2 / n), c)
        v = b * math.copysign(abs(s) ** (2 / n), s)
        if front is not None and v > 0:
            v *= front
        pts.append((u, v))
    return np.array(pts)


# ---------------------------------------------------------------- wires and solids

def spline_wire(points3d):
    """Periodic B-spline wire through 3D points (for loft sections; a periodic spline revolved or extruded into a
    solid gave OCC wrong volumes and broken booleans: use closed_splines for those)."""
    return closed_splines(points3d, 4)


def closed_splines(points, parts=4):
    """A closed wire of `parts` open B-splines through the points (joined end to end)."""
    pts = [p if isinstance(p, Vector) else Vector(*map(float, p)) for p in points]
    n = len(pts)
    cuts = [round(i * n / parts) for i in range(parts)] + [n]
    edges = []
    for i in range(parts):
        seg = pts[cuts[i]:cuts[i + 1] + 1] if cuts[i + 1] < n else pts[cuts[i]:] + [pts[0]]
        edges.append(Edge.make_spline(seg))
    return Wire(edges)


def closed_splines_g1(points, parts=4):
    """Like closed_splines, but every joint gets the same tangent on both sides (central difference of its
    neighbours): the section is G1 everywhere. closed_splines leaves the joints G0, so a loft through such sections
    carried four faint creases along its whole length. Put the joints where the curve is symmetric (a
    superellipse's vertices, where its curvature is zero on both sides) and the section is G2 there as well."""
    pts = [p if isinstance(p, Vector) else Vector(*map(float, p)) for p in points]
    n = len(pts)
    cuts = [round(i * n / parts) for i in range(parts)]

    def tangent(i):
        t = pts[(i + 1) % n] - pts[(i - 1) % n]
        return t.normalized()

    edges = []
    for k in range(parts):
        i0, i1 = cuts[k], (cuts[k + 1] if k + 1 < parts else n)
        seg = [pts[j % n] for j in range(i0, i1 + 1)]
        edges.append(Edge.make_spline(seg, tangents=[tangent(i0 % n), tangent(i1 % n)], scale=True))
    return Wire(edges)


def section_on_plane_g1(P2, origin, x_dir, normal, parts=4):
    pl = Plane(origin=Vector(*origin), x_dir=Vector(*x_dir), z_dir=Vector(*normal))
    pts = [pl.from_local_coords(Vector(float(p[0]), float(p[1]), 0.0)) for p in P2]
    return closed_splines_g1(pts, parts)


def section_yz(P2, x):
    """A (y, z) outline placed in the plane X = x."""
    return spline_wire([(x, p[0], p[1]) for p in P2])


def section_xy(P2, z, centre=(0.0, 0.0)):
    """An (x, y) outline placed in the plane Z = z around centre (x, y)."""
    return spline_wire([(p[0] + centre[0], p[1] + centre[1], z) for p in P2])


def section_on_plane(P2, origin, x_dir, normal):
    pl = Plane(origin=Vector(*origin), x_dir=Vector(*x_dir), z_dir=Vector(*normal))
    pts = [pl.from_local_coords(Vector(float(p[0]), float(p[1]), 0.0)) for p in P2]
    return closed_splines(pts, 4)


def loft_wires(wires, ruled=False):
    out = loft([Face(w) for w in wires], ruled=ruled)
    return outward(out)


def outward(part):
    """A solid whose faces point inwards has a negative volume and breaks booleans and fillets: re-orient its shell
    (BRepLib::OrientClosedSolid fixes the faces themselves; reversing the whole solid, as V0.2 did, left a reversed
    TopoDS_Solid on which OCC's fillets fail)."""
    if part.volume < 0:
        from OCP.BRepLib import BRepLib
        from OCP.TopoDS import TopoDS
        sol = part.solids()[0] if hasattr(part, "solids") and part.solids() else part
        s2 = TopoDS.Solid_s(sol.wrapped.Reversed())
        s2.Orientation(sol.wrapped.Orientation())     # undo the solid-level flag ...
        fixed = TopoDS.Solid_s(sol.wrapped)
        try:
            from OCP.BRepBuilderAPI import BRepBuilderAPI_Copy
            cp = TopoDS.Solid_s(BRepBuilderAPI_Copy(sol.wrapped).Shape())
            if BRepLib.OrientClosedSolid_s(cp) and Solid(cp).volume > 0:
                return Solid(cp)
        except Exception:  # noqa: BLE001
            pass
        return Solid(TopoDS.Solid_s(sol.wrapped.Reversed()))
    return part


def lathe(profile, axis=Axis.Y):
    """Revolves a closed (r, a) profile about the axis (a along the axis, r in the X direction)."""
    if axis == Axis.Y:
        pts = [Vector(r, a, 0) for r, a in profile]
    elif axis == Axis.X:
        pts = [Vector(a, r, 0) for r, a in profile]
    else:
        pts = [Vector(r, 0, a) for r, a in profile]
    w = Wire.make_polygon(pts, close=True)
    return revolve(Face(w), axis=axis)


def lathe_spline(profile, axis=Axis.Y, smooth=True):
    """Revolves a closed profile whose points are joined by one smooth spline (open, closed by a straight edge on
    the axis side). profile: (r, a) points from the axis round the outside and back to the axis."""
    if axis == Axis.Y:
        P = [Vector(r, a, 0) for r, a in profile]
    elif axis == Axis.X:
        P = [Vector(a, r, 0) for r, a in profile]
    else:
        P = [Vector(r, 0, a) for r, a in profile]
    e1 = Edge.make_spline(P)
    e2 = Edge.make_line(P[-1], P[0])
    return revolve(Face(Wire([e1, e2])), axis=axis)


def fillet_profile(poly, radii, steps=6):
    """Rounds the corners of an open polyline with circular arcs (2D)."""
    out = []
    n = len(poly)
    for i in range(n):
        p = np.array(poly[i], float)
        r = radii[i] if isinstance(radii, (list, tuple)) else radii
        if i == 0 or i == n - 1 or r <= 0:
            out.append(tuple(p))
            continue
        a = np.array(poly[i - 1], float)
        b = np.array(poly[i + 1], float)
        v1, v2 = a - p, b - p
        l1, l2 = np.linalg.norm(v1), np.linalg.norm(v2)
        v1 /= l1
        v2 /= l2
        ang = math.acos(max(-1.0, min(1.0, float(v1 @ v2))))
        if ang < 1e-3 or ang > math.pi - 1e-3:
            out.append(tuple(p))
            continue
        t = min(r / math.tan(ang / 2), 0.45 * l1, 0.45 * l2)
        re = t * math.tan(ang / 2)
        p1, p2 = p + v1 * t, p + v2 * t
        bis = (v1 + v2) / np.linalg.norm(v1 + v2)
        c = p + bis * (re / math.sin(ang / 2))
        a1 = math.atan2(p1[1] - c[1], p1[0] - c[0])
        a2 = math.atan2(p2[1] - c[1], p2[0] - c[0])
        da = (a2 - a1 + math.pi) % (2 * math.pi) - math.pi
        for k in range(steps + 1):
            tt = a1 + da * k / steps
            out.append((c[0] + re * math.cos(tt), c[1] + re * math.sin(tt)))
    return out


def occ_fillet(part, edges, radius):
    """Rolling-ball fillet straight through OCC (BRepFilletAPI_MakeFillet on this very solid). build123d's fillet()
    picks the edges' 'topo_parent' as the target, which after booleans and one_solid() is not always this solid,
    and then failed on blends OCC itself builds without trouble. Returns the new solid or None."""
    from OCP.BRepFilletAPI import BRepFilletAPI_MakeFillet
    from OCP.TopAbs import TopAbs_SOLID
    from OCP.TopoDS import TopoDS
    if not edges:
        return None
    mk = BRepFilletAPI_MakeFillet(part.wrapped)
    radii = radius if isinstance(radius, (list, tuple)) else [radius] * len(edges)
    try:
        for e, r in zip(edges, radii):
            mk.Add(float(r), e.wrapped)
    except Exception:  # noqa: BLE001  (an edge OCC cannot blend at all: 'only 2 faces' and the like)
        return None
    try:
        mk.Build()
        if not mk.IsDone():
            return None
        sh = mk.Shape()
    except Exception:  # noqa: BLE001
        return None
    if sh.ShapeType() == TopAbs_SOLID:
        out = Solid(TopoDS.Solid(sh))
    else:
        from build123d import Compound
        out = one_solid(Compound(sh))
    return out if out.is_valid else None


def try_fillet(part, edges, radius, label=""):
    """OCC fillets can fail on some edge sets: keep the unfilleted part then (and say so)."""
    out = occ_fillet(part, edges, radius)
    if out is not None:
        return out, True
    print("[cad] fillet %s r=%s failed (%d edges)" % (label, radius, len(edges)))
    return part, False


def erode_outline(P, dfun, n=None, ppmm=20.0, smooth=2):
    """A robust inward offset: rasterises the outline, takes the distance transform and keeps what lies at least
    dfun(u, v) mm inside (dfun may vary over the plane), then traces the contour back. Never folds over itself
    where the offset exceeds the outline's curvature radius (that is where a normal offset loops)."""
    import cv2
    P = np.asarray(P, float)
    n = n or len(P)
    lo = P.min(axis=0) - 2.0
    hi = P.max(axis=0) + 2.0
    W, H = (np.ceil((hi - lo) * ppmm)).astype(int) + 1
    img = np.zeros((H, W), np.uint8)
    pts = np.round((P - lo) * ppmm).astype(np.int32)
    cv2.fillPoly(img, [pts], 255)
    dist = cv2.distanceTransform(img, cv2.DIST_L2, 5) / ppmm
    vv, uu = np.mgrid[0:H, 0:W]
    du = uu / ppmm + lo[0]
    dv = vv / ppmm + lo[1]
    keep = (dist >= dfun(du, dv)).astype(np.uint8) * 255
    cs, _ = cv2.findContours(keep, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    c = max(cs, key=cv2.contourArea)[:, 0, :].astype(float) / ppmm + lo
    if area(c) * area(P) < 0:
        c = c[::-1]
    c = resample_closed(c, n * 4)
    for _ in range(smooth):          # light smoothing of the pixel steps (circular moving average)
        k = 7
        c = np.stack([np.convolve(np.concatenate([c[-k:, j], c[:, j], c[:k, j]]), np.ones(2 * k + 1) / (2 * k + 1),
                                  'same')[k:-k] for j in range(2)], axis=1)
    c = resample_closed(c, n)
    # start the point list at the point nearest the source's first point, so lofted sections stay in phase
    i = int(np.argmin(np.linalg.norm(c - P[0], axis=1)))
    return np.roll(c, -i, axis=0)


def smooth_closed(P, k=3, passes=1):
    """Circular moving average (evens out curvature steps where straight runs meet arcs)."""
    P = np.asarray(P, float)
    for _ in range(passes):
        P = np.stack([np.convolve(np.concatenate([P[-k:, j], P[:, j], P[:k, j]]), np.ones(2 * k + 1) / (2 * k + 1),
                                  'same')[k:-k] for j in range(P.shape[1])], axis=1)
    return P


def fillet_each(part, edges, radius, label=""):
    """Fillets the edges together, else one at a time (keeping each that works); reports what was skipped."""
    out = occ_fillet(part, edges, radius)
    if out is not None:
        return out, len(edges), 0
    done = skipped = 0
    for e in edges:
        c = e.center()
        cand = [x for x in part.edges() if (x.center() - c).length < 1e-3]
        nxt = occ_fillet(part, cand[:1], radius) if cand else None
        if nxt is not None:
            part = nxt
            done += 1
        else:
            skipped += 1
    print("[cad] fillet %s: %d edges rounded one by one, %d skipped" % (label, done, skipped))
    return part, done, skipped


def lathe_closed(profile, axis=Axis.Y, step=0.3):
    """Revolves a closed (r, a) profile through one B-spline (the corners filleted beforehand, the points resampled
    evenly so the spline does not overshoot): one smooth face of revolution, not a facet per segment. A profile that
    runs along the axis (r = 0) keeps that run as a straight edge (a spline there would dip below the axis)."""
    P = np.array(profile, float)
    on = P[:, 0] < 1e-6
    if on.any():
        # rotate so the list starts at the last axis point of the axis run and ends at its first one
        n = len(P)
        idx = [i for i in range(n) if on[i] and not on[(i + 1) % n]]
        start = idx[0]
        P = np.roll(P, -start, axis=0)
        on = np.roll(on, -start)
        end = max(i for i in range(1, n) if on[i] and not on[i - 1]) if (~on[1:]).all() is False else None
        # the outside run: from P[0] (on the axis) to the next axis point
        k = 1
        while k < n and not on[k]:
            k += 1
        Q = P[:k + 1]
        Q = resample_open(Q, max(16, int(perimeter_open(Q) / step)))
        Q[0, 0] = 0.0
        Q[-1, 0] = 0.0
        pts = [_ax(axis, r, a) for r, a in Q]
        e1 = Edge.make_spline(pts)
        e2 = Edge.make_line(pts[-1], pts[0])
        return outward(revolve(Face(Wire([e1, e2])), axis=axis))
    P = resample_closed(P, max(24, int(perimeter(P) / step)))
    return outward(revolve(Face(closed_splines([_ax(axis, r, a) for r, a in P])), axis=axis))


def _ax(axis, r, a):
    if axis == Axis.Y:
        return Vector(float(r), float(a), 0.0)
    if axis == Axis.X:
        return Vector(float(a), float(r), 0.0)
    return Vector(float(r), 0.0, float(a))


def resample_open(P, n):
    P = np.asarray(P, float)
    seg = np.linalg.norm(np.diff(P, axis=0), axis=1)
    s_ = np.concatenate([[0], np.cumsum(seg)])
    t = np.linspace(0, s_[-1], n)
    return np.stack([np.interp(t, s_, P[:, k]) for k in range(P.shape[1])], axis=1)


def perimeter_open(P):
    P = np.asarray(P, float)
    return float(np.sum(np.linalg.norm(np.diff(P, axis=0), axis=1)))


def perimeter(P):
    P = np.asarray(P, float)
    return float(np.sum(np.linalg.norm(np.diff(np.vstack([P, P[:1]]), axis=0), axis=1)))


def fillet_closed(poly, radii, steps=8):
    """fillet_profile for a closed polygon: every corner gets its arc."""
    n = len(poly)
    ext = [poly[-1]] + list(poly) + [poly[0]]
    rr = [0] + list(radii) + [0]
    pts = fillet_profile(ext, rr, steps)
    # drop the two helper ends (they are the neighbours repeated, unrounded)
    return pts[1:-1]


def bezier(p0, p1, p2, n):
    p0, p1, p2 = (np.array(p, float) for p in (p0, p1, p2))
    t = np.linspace(0, 1, n)[:, None]
    pts = (1 - t) ** 2 * p0 + 2 * t * (1 - t) * p1 + t ** 2 * p2
    tan = 2 * (1 - t) * (p1 - p0) + 2 * t * (p2 - p1)
    tan /= np.linalg.norm(tan, axis=1)[:, None]
    return pts, tan


def rounded_rect(w, h, r, n=40):
    """Rounded rectangle (full width w, height h, corner radius r) as a superellipse-like point list centred on 0."""
    r = min(r, w / 2 - 1e-3, h / 2 - 1e-3)
    pts = []
    corners = [(w / 2 - r, h / 2 - r, 0), (-w / 2 + r, h / 2 - r, 90), (-w / 2 + r, -h / 2 + r, 180),
               (w / 2 - r, -h / 2 + r, 270)]
    k = n // 4
    for cx, cy, a0 in corners:
        for i in range(k):
            a = math.radians(a0 + 90.0 * i / (k - 1))
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    P = resample_closed(np.array(pts), n)
    i = int(np.argmax(P[:, 0] - 1e-3 * np.abs(P[:, 1])))
    return np.roll(P, -i, axis=0)


def loft_along(path_pts, tangents, sections, up=(0, 0, 1)):
    """Loft through 2D sections placed normal to a path (each section's local x along `up` projected off the
    tangent): arms, levers, crank bars."""
    wires = []
    upv = np.array(up, float)
    for p, t, sec in zip(path_pts, tangents, sections):
        x = upv - t * (upv @ t)
        x /= np.linalg.norm(x)
        wires.append(section_on_plane(sec, tuple(p), tuple(x), tuple(t)))
    return loft_wires(wires)


def tube(path_pts, radius, n=24):
    """A round wire swept along a smooth path (a spline through the points)."""
    from build123d import sweep
    path = Wire([Edge.make_spline([Vector(*map(float, p)) for p in path_pts])])
    t0 = path.tangent_at(0)
    p0 = path.position_at(0)
    circ = Wire([Edge.make_circle(radius, Plane(origin=p0, z_dir=t0))])
    return sweep(Face(circ), path=path, is_frenet=False, transition=Transition.ROUND)


# ---------------------------------------------------------------- V0.3 hard-surface helpers
def outline_wire(segs, to3d):
    """A closed wire of exact lines and circular arcs: segs[0] = ('P', start), then ('L', end) or ('A', mid, end);
    closed back to the start by a line. to3d maps a 2D point to a Vector. Planar and cylindrical faces from such
    outlines keep crisp, exact edges, so OCC fillets of chosen radii hold on them (the hard-surface method)."""
    start = segs[0][1]
    cur = start
    edges = []
    for s in list(segs[1:]) + [('L', start)]:
        if s[0] == 'L':
            if math.dist(cur, s[1]) > 1e-6:
                edges.append(Edge.make_line(to3d(cur), to3d(s[1])))
            cur = s[1]
        else:
            edges.append(Edge.make_three_point_arc(to3d(cur), to3d(s[1]), to3d(s[2])))
            cur = s[2]
    return Wire(edges)


def prism(segs, axis, a0, a1):
    """Extrudes an outline across an axis: 'x' -> outline in (y, z), 'y' -> (x, z), 'z' -> (x, y), from a0 to a1."""
    if axis == 'x':
        w = outline_wire(segs, lambda p: Vector(a0, p[0], p[1]))
        d = Vector(a1 - a0, 0, 0)
    elif axis == 'y':
        w = outline_wire(segs, lambda p: Vector(p[0], a0, p[1]))
        d = Vector(0, a1 - a0, 0)
    else:
        w = outline_wire(segs, lambda p: Vector(p[0], p[1], a0))
        d = Vector(0, 0, a1 - a0)
    return outward(Solid.extrude(Face(w), d))


def one_solid(shape):
    """The largest solid of a boolean's result."""
    sols = shape.solids() if hasattr(shape, "solids") else [shape]
    big = [s for s in sols if abs(s.volume) > 0.5]
    if len(big) > 1:
        import traceback
        where = traceback.extract_stack()[-2]
        print("[cad] WARNING: boolean left %d separate solids (%s) at %s:%d; keeping the largest" % (
            len(big), [round(abs(s.volume)) for s in big], os.path.basename(where.filename), where.lineno))
    return max(sols, key=lambda s: abs(s.volume)) if sols else shape


def _edge_faces(solid):
    """Edge -> the faces it bounds (build123d shapes hash and compare as the same OCC sub-shape)."""
    m = {}
    for f in solid.faces():
        for e in f.edges():
            m.setdefault(e, []).append(f)
    return m


def edge_angle(solid, e, m=None):
    """Angle (deg) between the normals of the two faces meeting at an edge, at its middle (0 = tangent)."""
    m = m if m is not None else _edge_faces(solid)
    faces = m.get(e, [])
    if len(faces) < 2:
        return 0.0
    c = e.center()
    try:
        n1 = faces[0].normal_at(c)
        n2 = faces[1].normal_at(c)
    except Exception:  # noqa: BLE001
        return 0.0
    d = max(-1.0, min(1.0, n1.dot(n2)))
    return math.degrees(math.acos(d))


def sharp_edges(solid, min_deg=12.0, where=None):
    """Edges where faces meet at more than min_deg (real creases), optionally filtered by where(edge centre)."""
    m = _edge_faces(solid)
    out = []
    for e in solid.edges():
        c = e.center()
        if where is not None and not where(c):
            continue
        if edge_angle(solid, e, m) > min_deg:
            out.append(e)
    return out


def fillet_classes(solid, classes, label=""):
    """Fillets edge classes in order: [(radius, where(centre) -> bool, min_deg), ...]. Each class is chosen anew on
    the current solid (earlier fillets replace edges); a class that fails as a set is rounded edge by edge."""
    # first all classes in one OCC operation (corners between radii solved together)
    joint_e, joint_r, counts = [], [], []
    for r, where, min_deg in classes:
        es = [e for e in sharp_edges(solid, min_deg, where) if e not in joint_e]
        joint_e += es
        joint_r += [r] * len(es)
        counts.append((r, len(es), 0))
    out = occ_fillet(solid, joint_e, joint_r) if joint_e else None
    if out is not None:
        return out, counts
    report = []
    for r, where, min_deg in classes:
        edges = sharp_edges(solid, min_deg, where)
        if not edges:
            report.append((r, 0, 0))
            continue
        solid, done, skipped = fillet_each(solid, edges, r, "%s r%.2f" % (label, r))
        report.append((r, done, skipped))
    return solid, report


def chamfer_each(part, edges, d, label=""):
    from build123d import chamfer
    try:
        out = chamfer(edges, d)
        if out.is_valid:
            return out, True
    except Exception as e:  # noqa: BLE001
        print("[cad] chamfer %s failed: %s" % (label, str(e)[:80]))
    return part, False


def fillet_multi(solid, classes, min_deg=12.0, label=""):
    """One OCC fillet operation with a radius per edge: classes = [(radius, test(edge, faces) -> bool), ...]; each
    sharp edge takes the first class whose test passes (unmatched sharp edges are left). Corners where blends of
    different radii meet are solved together, which sequential fillets could not do. Falls back to fillet_classes
    style (largest radius first, edge by edge) when the joint operation fails. Returns (solid, {radius: count})."""
    from OCP.BRepFilletAPI import BRepFilletAPI_MakeFillet
    m = _edge_faces(solid)
    chosen = []
    for e in solid.edges():
        if edge_angle(solid, e, m) <= min_deg:
            continue
        for r, test in classes:
            if test(e, m.get(e, [])):
                chosen.append((e, r))
                break
    counts = {}
    for _, r in chosen:
        counts[r] = counts.get(r, 0) + 1
    mk = BRepFilletAPI_MakeFillet(solid.wrapped)
    for e, r in chosen:
        mk.Add(float(r), e.wrapped)
    try:
        mk.Build()
        if mk.IsDone():
            out = one_solid(Solid(mk.Shape()) if mk.Shape().ShapeType() == 2 else
                            __import__('build123d').Shape.cast(mk.Shape()))
            out = outward(out)
            if out.is_valid:
                return out, counts
    except Exception as ex:  # noqa: BLE001
        print("[cad] fillet_multi %s: joint fillet failed (%s)" % (label, str(ex)[:60]))
    print("[cad] fillet_multi %s: joint fillet failed, rounding by class" % label)
    done = {}
    for r in sorted(counts, reverse=True):
        cur = [e for e, rr in chosen if rr == r]
        cur_now = []
        for e in cur:
            c = e.center()
            cand = [x for x in solid.edges() if (x.center() - c).length < 1e-3]
            cur_now += cand[:1]
        solid, d, _ = fillet_each(solid, cur_now, r, "%s r%.2f" % (label, r))
        done[r] = d
    return solid, done


def face_kind(f):
    return f.geom_type if not callable(getattr(f, "geom_type", None)) else f.geom_type()


def rounded_segs(points, radii):
    """A closed polygon with an exact circular arc of the given radius at each corner (0 = sharp), as outline_wire
    segments: lines tangent to arcs, so the extruded faces join tangentially (G1) and the fillets are exact."""
    n = len(points)
    P = [np.array(p, float) for p in points]
    corners = []
    for i in range(n):
        p, a, b = P[i], P[i - 1], P[(i + 1) % n]
        r = radii[i]
        if r <= 0:
            corners.append((p, None, None))
            continue
        d1 = (a - p) / np.linalg.norm(a - p)
        d2 = (b - p) / np.linalg.norm(b - p)
        th = math.acos(max(-1.0, min(1.0, float(d1 @ d2)))) / 2.0
        t = r / math.tan(th)
        t = min(t, 0.49 * np.linalg.norm(a - p), 0.49 * np.linalg.norm(b - p))
        rr = t * math.tan(th)
        bis = (d1 + d2) / np.linalg.norm(d1 + d2)
        c = p + bis * rr / math.sin(th)
        corners.append((p + d1 * t, c - bis * rr, p + d2 * t))
    segs = []
    for i, (t1, mid, t2) in enumerate(corners):
        if mid is None:
            segs.append(('L' if segs else 'P', tuple(t1)))
        else:
            segs.append(('L' if segs else 'P', tuple(t1)))
            segs.append(('A', tuple(mid), tuple(t2)))
    return segs


def path_frames(points, n):
    """Positions and unit tangents at n even parameters along a spline through the points."""
    path = Edge.make_spline([Vector(*map(float, p)) for p in points])
    pts, tans = [], []
    for i in range(n):
        t = i / (n - 1)
        p = path.position_at(t)
        d = path.tangent_at(t)
        pts.append((p.X, p.Y, p.Z))
        tans.append((d.X, d.Y, d.Z))
    T = np.array(tans, float)
    T /= np.linalg.norm(T, axis=1)[:, None]
    return np.array(pts, float), T


def tube_loft(points, radius, n=26, up=(0, 0, 1), seg=32):
    """A round wire as a loft of circles normal to a spline path (valid B-rep, unlike a sweep with round
    transitions, which OCC returned as an invalid solid for the bail wire); the ends are flat."""
    P, T = path_frames(points, n)
    circ = [(radius * math.cos(2 * math.pi * k / seg), radius * math.sin(2 * math.pi * k / seg)) for k in range(seg)]
    # a slowly turning reference so the sections never flip
    secs = [np.array(circ)] * n
    upv = np.array(up, float)
    wires = []
    prev = None
    for p, t, sec in zip(P, T, secs):
        x = upv - t * (upv @ t)
        if np.linalg.norm(x) < 1e-6:
            x = np.cross(t, [1.0, 0, 0])
        x /= np.linalg.norm(x)
        if prev is not None and x @ prev < 0:
            x = -x
        prev = x
        wires.append(section_on_plane(sec, tuple(p), tuple(x), tuple(t)))
    return loft_wires(wires)

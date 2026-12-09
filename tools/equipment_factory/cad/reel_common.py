"""Shared helpers of the new reel families (baitcasters, centrepin). Beside the V0.4 modules, which stay untouched.
Millimetres; outlines are numpy point lists turned into B-spline wires by cad/shapes.py."""
import math

import numpy as np
from build123d import Axis, Location, Plane, Solid, Vector

from . import shapes as S
from .reel_front import FrontDragReel


def smooth_outline(ctrl, n=160, per=24):
    """A smooth closed outline (Catmull-Rom through control points, resampled evenly), counter-clockwise."""
    P = S.resample_closed(S.catmull_closed(ctrl, per), n)
    if S.area(P) < 0:
        P = P[::-1]
    return P


def side_section(P, x):
    """An outline in (y, z) placed in the plane X = x (local u -> +Y, v -> +Z)."""
    return S.section_on_plane(P, (x, 0.0, 0.0), (0, 1, 0), (1, 0, 0))


def dome(P, x0, sign, layers):
    """A domed cover on an (y, z) outline: a loft from the outline at x0 out along sign*X through inset outlines.
    layers = [(dx, inset), ...] from the base outwards (inset > 0 shrinks the outline: the dome's shoulder)."""
    wires = [side_section(P, x0)]
    for dx, ins in layers:
        Q = S.offset_closed(P, ins) if ins else P
        wires.append(side_section(Q, x0 + sign * dx))
    return S.one_solid(S.loft_wires(wires))


def slab(P, x0, x1):
    """A flat plate of an (y, z) outline between X = x0 and X = x1 (ruled loft of two equal sections)."""
    return S.one_solid(S.loft_wires([side_section(P, x0), side_section(P, x1)], ruled=True))


def ray_hit(solid, origin, direction):
    """The first point where a ray from origin along direction meets the solid's surface (or None)."""
    from OCP.BRepIntCurveSurface import BRepIntCurveSurface_Inter
    from OCP.gp import gp_Dir, gp_Lin, gp_Pnt
    it = BRepIntCurveSurface_Inter()
    it.Init(solid.wrapped, gp_Lin(gp_Pnt(*origin), gp_Dir(*direction)), 1e-6)
    best = None
    while it.More():
        w = it.W()
        if w > 0 and (best is None or w < best[0]):
            p = it.Pnt()
            best = (w, (p.X(), p.Y(), p.Z()))
        it.Next()
    return None if best is None else best[1]


def screw(at, normal, head_r=1.75, head_h=1.05):
    return FrontDragReel.screw(None, at, normal, head_r, head_h)


def star_outline(R, r, arms, tip_r=1.6, root_r=2.4, phase=0.0):
    """A star wheel's outline: arms with rounded tips and rounded roots (exact arcs, rounded_segs)."""
    pts, radii = [], []
    for i in range(arms):
        a = phase + 2 * math.pi * i / arms
        b = a + math.pi / arms
        for ang, rad, fr in ((a - 0.16, R, tip_r), (a + 0.16, R, tip_r), (b, r, root_r)):
            pts.append((rad * math.cos(ang), rad * math.sin(ang)))
            radii.append(fr)
    return S.rounded_segs(pts, radii)


def lathe_poly(poly, axis=Axis.X, steps=8):
    """A lathe from a (r, a, corner_radius) list."""
    prof = S.fillet_closed([(r, a) for r, a, _ in poly], [c for _, _, c in poly], steps)
    return S.lathe_closed([(max(0.0, r), a) for r, a in prof], axis)


def ribs_cut(body, axis, centre, R, n, length, a0, cutter_r=0.8, sink=0.35):
    """Knurl a turned grip: n round cutters along the axis ('x' or 'y') through [a0, a0 + length] at radius R."""
    tools = None
    for i in range(n):
        t = 2 * math.pi * (i + 0.5) / n
        if axis == 'x':
            d = Vector(0, math.cos(t), math.sin(t))
            o = Vector(a0, centre[1], centre[2]) + d * (R + sink)
            zd = Vector(1, 0, 0)
        else:
            d = Vector(math.cos(t), 0, math.sin(t))
            o = Vector(centre[0], a0, centre[2]) + d * (R + sink)
            zd = Vector(0, 1, 0)
        c = Solid.make_cylinder(cutter_r, length, Plane(origin=o, z_dir=zd))
        tools = c if tools is None else tools.fuse(c)
    return S.one_solid(body - tools)


def common_volume(a, b):
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Common
    from OCP.BRepGProp import BRepGProp
    from OCP.GProp import GProp_GProps
    op = BRepAlgoAPI_Common(a.wrapped, b.wrapped)
    op.Build()
    if not op.IsDone():
        return -1.0
    g = GProp_GProps()
    BRepGProp.VolumeProperties_s(op.Shape(), g)
    return abs(g.Mass())


def min_distance(a, b):
    from OCP.BRepExtrema import BRepExtrema_DistShapeShape
    d = BRepExtrema_DistShapeShape(a.wrapped, b.wrapped)
    d.Perform()
    return d.Value() if d.IsDone() else -1.0

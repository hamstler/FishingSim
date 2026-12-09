"""Spinning-reel families from the catalogue (docs/katalog_modeli/kolowrotki_100.*) on the accepted V0.4.1 generator.

The V0.4.1 benchmark (cad/reel_front.py, specs/reel_spin_3000_v041.json) is a 3000-class reel whose parts are drawn
in absolute millimetres; that module is shared and stays untouched. This file builds on it without changing it:

  * the family spec names a base spec and overrides some of its fields in the base's own units (the spool's depth,
    width and taper, the rotor's pivot, the crank's length...), so the whole V0.4.1 construction runs unchanged;
  * the parts are then scaled uniformly to the catalogue's real size: scale = the manufacturer's spool diameter (or,
    where none is published, the winding diameter estimated from line per turn and gear ratio) / the base's 48 mm;
  * the family's own parts are added in the base frame before scaling: the free-spool (baitrunner) rear knob and
    lever on a lug of the body (FREESPOOL_*), a long-cast big-pit spool (BIGPIT, by the overrides alone).

Derived base-unit fields (`derive`): the winding width follows the spool's real stroke (+2 mm of lip clearance);
the rotor's pivot moves forward with the winding so the roller stays 1.5 mm behind the front lip at rest (rest =
spool fully back, as in V0.4.1); the stroke is the winding width less 2 mm. Everything else is the base's.

Frame and units as reel_front.py: mm, spool axis +Y forward, +Z towards the foot, crank on -X."""
import copy
import json
import math
import os

from build123d import Axis, Location, Plane, Solid, Vector

from . import shapes as S
from .reel_front import FrontDragReel

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def merge(a, b):
    out = copy.deepcopy(a)
    for k, v in b.items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = merge(out[k], v)
        else:
            out[k] = copy.deepcopy(v)
    return out


def base_spec(spec):
    base = json.load(open(os.path.join(HERE, spec['base_spec']), encoding='utf-8'))
    s = merge(base, spec.get('overrides', {}))
    d = spec.get('derive', {})
    R0 = base['spool']['lip_radius']
    scale = spec['real']['spool_diameter_mm'] / (2.0 * R0)
    if 'stroke_mm' in d:
        ww = (d['stroke_mm'] + 2.0) / scale
        s['spool']['winding_width'] = round(ww, 2)
    ww = s['spool']['winding_width']
    dww = ww - base['spool']['winding_width']
    s['rotor']['pivot_y'] = round(base['rotor']['pivot_y'] + dww + d.get('pivot_extra', 0.0), 2)
    s['gear']['oscillation_stroke'] = round(ww - 2.0, 2)
    return s, scale


class SpinFamilyReel(FrontDragReel):
    def __init__(self, spec):
        self.family = spec
        b, self.scale = base_spec(spec)
        super().__init__(b)
        self.kind = spec['category']

    # ------------------------------------------------------------------ free spool (baitrunner)
    def tail_frame(self):
        h = self.s['body']['housing']
        yt = h['tail_y'] + h.get('tail_cap', 0.4)
        a, zt, zb, zc, nt, nb = self.housing_profile(yt + 2.0)
        return yt, a, zt, zb, zc

    def rear_knob(self):
        """The free-spool tension knob behind the tail: a turned body (seat ring, ribbed grip band, domed end with a
        machined index ring), on the spool's axis line moved down to the tail's centre; ribs cut by an arrayed
        rounded cutter like the drag knob's."""
        fs = self.family['freespool']
        yt, a, zt, zb, zc = self.tail_frame()
        R, L = fs['knob_radius'], fs['knob_length']
        zc = zc + fs.get('knob_drop', 0.0)
        y0 = yt - fs.get('knob_gap', 0.4)
        poly = [(0.0, y0, 0), (R - 2.2, y0, 0.3), (R - 1.6, y0 - 1.4, 0.4), (R, y0 - 2.4, 0.4),
                (R, y0 - L + 2.6, 0.6), (R - 1.2, y0 - L + 0.7, 0.6), (R - 3.2, y0 - L, 1.2), (0.0, y0 - L, 0)]
        prof = S.fillet_closed([(r, y) for r, y, _ in poly], [c for _, _, c in poly], 8)
        knob = S.lathe_closed([(max(0.0, r), y) for r, y in prof], Axis.Y)
        n = fs.get('knob_ribs', 16)
        tools = None
        for i in range(n):
            ang = 2 * math.pi * (i + 0.5) / n
            d = Vector(math.cos(ang), 0, math.sin(ang))
            cyl = Solid.make_cylinder(0.85, L - 5.6, Plane(origin=d * (R + 0.35) + Vector(0, y0 - L + 2.9, 0),
                                                          z_dir=Vector(0, 1, 0)))
            tools = cyl if tools is None else tools.fuse(cyl)
        knob = S.one_solid(knob - tools)
        knob, _ = S.fillet_classes(knob, [(0.25, lambda c: math.hypot(c.X, c.Z) > R - 1.2 and
                                           y0 - L + 2.0 < c.Y < y0 - 2.0, 30.0)], "rear knob ribs")
        ring = Solid.make_cylinder(R - 4.6, 0.35, Plane(origin=(0, y0 - L - 0.05, 0), z_dir=(0, 1, 0)))
        ring = ring - Solid.make_cylinder(R - 5.2, 0.5, Plane(origin=(0, y0 - L - 0.1, 0), z_dir=(0, 1, 0)))
        knob = S.one_solid(knob - ring)
        knob = knob.moved(Location((0, 0, zc)))
        self.points['RearKnobPivot'] = (0.0, y0, zc)
        self.points['RearKnobAxis'] = (0.0, -1.0, 0.0)
        self.freespool_knob = (y0, zc, R, L)
        return knob

    def lever_lug(self):
        """Two ears under the tail (cast with the body) that carry the free-spool lever's pin."""
        fs = self.family['freespool']
        yp = fs['lever_pivot_y']
        a, zt, zb, zc, nt, nb = self.housing_profile(yp)
        zp = zb + fs.get('lever_pivot_drop', 2.4)
        w, slot = fs.get('lug_width', 11.0), fs.get('lever_width', 5.2) + 0.6
        lug = S.prism(S.rounded_segs([(yp - 4.2, zb - 3.0), (yp + 4.2, zb - 3.0), (yp + 3.4, zp + 1.2),
                                      (yp, zp + 3.4), (yp - 3.4, zp + 1.2)], [0.0, 0.0, 2.0, 3.0, 2.0]),
                      'x', -w / 2, w / 2)
        lug = S.one_solid(lug - S.prism(S.rounded_segs([(yp - 6, zb - 0.5), (yp + 6, zb - 0.5), (yp + 6, zp + 6),
                                                        (yp - 6, zp + 6)], [0, 0, 0, 0]), 'x', -slot / 2, slot / 2))
        lug, _ = S.fillet_classes(lug, [(0.5, lambda c: c.Z > zb + 0.3, 20.0)], "lug")
        pin = Solid.make_cylinder(1.25, w + 0.6, Plane(origin=(-(w + 0.6) / 2, yp, zp), z_dir=(1, 0, 0)))
        self.points['LeverPivot'] = (0.0, yp, zp)
        self.points['LeverAxis'] = (1.0, 0.0, 0.0)
        self.lever_at = (yp, zp, zb)
        return lug.fuse(pin).clean()

    def lever(self):
        """The free-spool lever: a hub on the lug's pin and a curved paddle running back under the rear knob, with
        a finger scoop (a lofted plate of lens sections along a curved path), its end rounded."""
        fs = self.family['freespool']
        yp, zp, zb = self.lever_at
        lw = fs.get('lever_width', 5.2)
        y0, zk, Rk, Lk = self.freespool_knob
        ye = y0 - Lk * fs.get('lever_reach', 0.75)
        ze = max(zk + Rk + fs.get('lever_clear', 1.6), zp + 2.0)
        hub = S.lathe_closed(S.fillet_closed([(1.3, -lw / 2), (3.0, -lw / 2), (3.0, lw / 2), (1.3, lw / 2)],
                                             [0, 0.5, 0.5, 0], 6), Axis.X).moved(Location((0, yp, zp)))
        pts, tans = S.path_frames([(0, yp - 1.0, zp + 1.0), (0, yp - 6.0, zp + 2.6),
                                   (0, (yp + ye) / 2 - 2.0, (zp + ze) / 2 + 2.2), (0, ye, ze)], 9)
        secs = []
        for i in range(len(pts)):
            u = i / (len(pts) - 1)
            w = lw + (fs.get('paddle_width', 9.0) - lw) * min(1.0, u * 1.6)
            t = 2.6 - 0.6 * u
            secs.append(S.superellipse(w / 2, t / 2, 3.2, 48))
        paddle = S.loft_along(pts, tans, secs, up=(1, 0, 0))
        lever = S.one_solid(hub.fuse(paddle).clean())
        end = pts[-1]
        lever, _ = S.fillet_classes(lever, [(0.9, lambda c: math.dist((c.X, c.Y, c.Z), end) < 5.5, 20.0)],
                                    "lever end")
        return lever

    # ------------------------------------------------------------------ components
    def components(self):
        comps = super().components()
        if self.kind.startswith('freespool'):
            comps.append(("freespool", self.c_freespool))
        return comps

    def c_body(self):
        out = super().c_body()
        if self.kind.startswith('freespool'):
            body, piv = out['Body']
            out['Body'] = (S.one_solid(body.fuse(self.lever_lug()).clean()), piv)
        return out

    def c_freespool(self):
        knob = self.rear_knob()
        if not hasattr(self, 'lever_at'):
            self.lever_lug()
        return {"RearKnob": (knob, "RearKnobPivot"), "FreeSpoolLever": (self.lever(), "LeverPivot")}

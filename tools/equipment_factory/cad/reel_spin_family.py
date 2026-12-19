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

Two V0.4.1 faults are mended here, in the family's own overrides (CHANGELOG, stage 1, items 6 and 8):
  * crank(): the arm steps out so it clears the rotor's and closed bail's swept envelope (the benchmark's arm
    passes through the rotor arms when the crank points forwards);
  * c_bail(): the bail opens to a stop where its arm meets the rotor (less 2 deg), and the wire's hoop is widened
    and leaned forwards (fit_bail) until the opening swing clears the spool, line clip and drag knob over the
    whole stroke and the rotor itself; the wire runs into its holder over the holder (wire_control), not over
    the rotor arm's hinge boss.
The free-spool lever's pin sits below the tail's lowest point over the hub's width (lever_lug).

Frame and units as reel_front.py: mm, spool axis +Y forward, +Z towards the foot, crank on -X."""
import copy
import json
import math
import os

import numpy as np
from build123d import Axis, Box, Location, Plane, Solid, Vector

from . import shapes as S
from .glb import tessellate
from .reel_common import common_volume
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
    ROTOR_CLEAR = 0.2      # base mm: the bail wire from the rotor, rest and opening (V0.4.1's own end: 0.35)
    HUB_CLEAR = 0.45       # base mm: the free-spool lever's hub from the housing
    ROOT_TRIM = 0.05       # base mm: the rotor arms' roots trimmed this far behind the back plate (housing 0.4 behind)
    WIRE_FLUSH = 0.02      # base mm: the bail wire's end cut this far inside the holder's inner face
    PIN_CLEAR = 0.25       # real mm: the free-spool lever's bore round its pin (QA gate 0.1, see lever())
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
        # the hub (radius 3) clear of the housing's underside over its whole width along Y (the tail tapers, so
        # the housing at yp +- 3.4 reaches lower than at yp: a 2.4 mm drop put the hub 1-2 mm into the body)
        zlow = max(self.housing_profile(yp + d)[2] for d in np.linspace(-3.4, 3.4, 9))
        zp = max(zb + fs.get('lever_pivot_drop', 2.4), zlow + 3.0 + self.HUB_CLEAR)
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
        rb = max(1.3, 1.25 + self.PIN_CLEAR / self.scale)
        hub = S.lathe_closed(S.fillet_closed([(rb, -lw / 2), (3.0, -lw / 2), (3.0, lw / 2), (rb, lw / 2)],
                                             [0, 0.5, 0.5, 0], 6), Axis.X).moved(Location((0, yp, zp)))
        pts, tans = S.path_frames([(0, yp - 1.0, zp + 1.0), (0, yp - 6.0, zp + 2.6),
                                   (0, (yp + ye) / 2 - 2.0, (zp + ze) / 2 + 2.2), (0, ye, ze)], 9)
        secs = []
        for i in range(len(pts)):
            u = i / (len(pts) - 1)
            out_of_lug = max(0.0, (yp - 4.8) - pts[i][1])       # the lug's ears end 4.2 behind the pin
            w = lw + (fs.get('paddle_width', 9.0) - lw) * min(1.0, out_of_lug / 6.0)
            t = 2.6 - 0.6 * u
            secs.append(S.superellipse(w / 2, t / 2, 3.2, 48))
        paddle = S.loft_along(pts, tans, secs, up=(1, 0, 0))
        lever = S.one_solid(hub.fuse(paddle).clean())
        # the paddle's first section crosses the hub's bore 1.257 from the axis (the pin is 1.25: 0.02 mm at R018
        # 2500), and the lathe's bore left the pin 0.05 base mm: the bore cut again after the fuse, PIN_CLEAR in
        # real mm round the pin
        lever = S.one_solid(lever.cut(Solid.make_cylinder(rb, lw + 2.0, Plane(origin=(-(lw + 2.0) / 2, yp, zp),
                                                                             z_dir=(1, 0, 0)))).clean())
        if lever is None or not lever.is_valid:
            raise RuntimeError("free-spool lever: the bore cut failed")
        # PIN_CLEAR 0.15 left the batch QA's dense clearance at 0.02 mm: at the bore's edge a sample's normal is the
        # next face's, the tangent-plane distance fails and the estimate falls to its floor (point distance less
        # 0.13 mm); 0.25 keeps that floor above 0.1. The loft also bulges past the hub's width between the ears
        # (0.116 mm from them at R018 2500 by BRepExtrema, 0.3 base mm by design): trimmed back to the hub's faces
        # within the ears (they end 4.2 behind the pin).
        v0 = lever.volume
        for sx in (1.0, -1.0):
            x0 = lw / 2 if sx > 0 else -lw / 2 - 6.0
            lever = S.one_solid(lever.cut(Solid.make_box(6.0, 10.5, 14.0, Plane(origin=(x0, yp - 4.5, zp - 6.0))))
                                .clean())
            if lever is None or not lever.is_valid:
                raise RuntimeError("free-spool lever: the trim between the ears failed")
        if not 0.0 <= v0 - lever.volume <= 6.0:
            raise RuntimeError("free-spool lever: the trim between the ears took %.2f mm3" % (v0 - lever.volume))
        print("[family] free-spool lever trimmed to the hub's width between the ears: %.2f base mm3"
              % (v0 - lever.volume), flush=True)
        end = pts[-1]
        lever, _ = S.fillet_classes(lever, [(0.9, lambda c: math.dist((c.X, c.Y, c.Z), end) < 5.5, 20.0)],
                                    "lever end")
        return lever

    # ------------------------------------------------------------------ crank clear of the rotor
    def sweep_envelope(self):
        """The rotor's and the closed bail's swept radius about the spool axis (Y) in 0.5 mm steps of y: (y0, r)
        with r[i] the largest radius in [y0 + 0.5 i - 0.5, y0 + 0.5 i + 1.0]."""
        P = np.concatenate([tessellate(sh, 0.1, 0.5)[0] for sh in self.swept_solids])
        rho = np.hypot(P[:, 0], P[:, 2])
        y0 = P[:, 1].min()
        k = np.floor((P[:, 1] - y0) / 0.5).astype(int)
        r = np.zeros(k.max() + 1)
        np.maximum.at(r, k, rho)
        env = r.copy()
        for sh in (1, 2):
            env[sh:] = np.maximum(env[sh:], r[:-sh])
        env[:-1] = np.maximum(env[:-1], r[1:])
        return y0, env

    def crank(self):
        """V0.4.1's crank (nut-capped hub, folding knuckle, S-curved lens-section arm, end boss, T-paddle knob) with
        the arm stepped out so that, turned forward, it passes beside the turning rotor and bail instead of through
        them: the arm's centre keeps `rotor_clear` + its half thickness outside their swept radius wherever its
        point comes level with them (and the end boss keeps it too). The path is the least one that does so with
        an outward bend of at most 35 deg; the hub's nut cap grows longer by what that bend cannot step out on its
        own. The spline through the path's samples is checked against the need and lifted if it cuts a corner."""
        b, ck = self.s['body'], self.s['crank']
        cy, cz = b['crank_axis']
        x0 = -(self.boss_seat_x() + 3.6)
        L = ck['arm_length']
        cl = ck.get('rotor_clear', 1.8)
        ey0, env = self.sweep_envelope()

        def env_at(y0, y1):
            i0 = int(math.floor((y0 - ey0) / 0.5))
            i1 = int(math.floor((y1 - ey0) / 0.5))
            i0, i1 = max(i0, 0), min(i1, len(env) - 1)
            return float(env[i0:i1 + 1].max()) if i1 >= i0 else 0.0

        # |x| the arm's centre needs at r from the drive axis (turned forward, +Y, its point level with y = cy + r):
        # the swept radius + the clearance + the arm's half thickness; the arm's edges (width w across it) reach
        # w^2 / 8r further forward when it is turned a little past forward; the end boss (radius 4, 2.4 mm inwards
        # of the arm's centre) over the last 4.5 mm
        rs = np.linspace(10.4, L, 161)
        u = (rs - 10.4) / (L - 10.4)
        half = (4.4 - 1.4 * u) / 2
        w = 8.6 - 3.0 * u + 1.6 * np.exp(-u / 0.08)
        nd = np.array([env_at(cy + r - 0.3, cy + r + 0.3 + ww * ww / (8 * r)) for r, ww in zip(rs, w)]) + cl + half
        boss = rs >= L - 4.5
        nd[boss] = np.maximum(nd[boss], env_at(cy + L - 4.5, cy + L + 4.5) + cl + 2.4)
        k = math.tan(math.radians(35))
        xk0 = x0 - 4.4
        xs0 = abs(xk0) + 0.6
        for margin in (0.4, 0.9, 1.4, 2.0):
            M = np.maximum.accumulate(nd + margin)
            # the least path that meets M with an outward slope of at most 35 deg: X(r) = max over r' >= r of
            # M(r') - k (r' - r)
            X = np.array([np.max(M[i:] - k * (rs[i:] - rs[i])) for i in range(len(rs))])
            dx = max(0.0, float(X[0]) - xs0)
            xs = xs0 + dx
            P = np.maximum.accumulate(np.maximum(X, xs))
            idx = np.unique(np.round(np.linspace(0, len(rs) - 1, 10)).astype(int))
            ctrl = [(float(P[i]), float(rs[i])) for i in idx]
            pts, tans = S.path_frames([(-xx, cy, cz + rr) for xx, rr in ctrl], 25)
            got = np.interp(rs, pts[:, 2] - cz, -pts[:, 0])
            if np.all(got >= nd - 0.02):
                break
        N = float(P[-1])
        xk = xk0 - dx
        zk = cz + 8.2
        self.crank_step = dict(swept_radius=round(float(env.max()), 2), arm_out=round(N, 2),
                               hub_longer=round(dx, 2), margin=margin,
                               arm_clear_min=round(float((got - nd).min() + cl), 2))
        hub = S.lathe_closed(S.fillet_closed([(0, 0.0), (6.2, 0.0), (6.2, 2.4), (5.4, 3.2), (5.4, 6.6 + dx),
                                              (4.2, 7.6 + dx), (0, 7.6 + dx)], [0, 0.3, 0.4, 0.3, 0.6, 0.6, 0], 6),
                             Axis.X)
        hub = hub.mirror(Plane.YZ).moved(Location((x0 - 0.3, cy, cz)))
        knuckle = Solid.make_cylinder(3.3, 9.6, Plane(origin=(xk, cy - 4.8, zk), z_dir=(0, 1, 0)))
        kn, _ = S.fillet_classes(knuckle, [(0.6, None, 20.0)], "knuckle")
        pin = S.lathe_closed(S.fillet_closed([(0, -5.4), (1.7, -5.4), (1.7, 5.4), (0, 5.4)], [0, 0.4, 0.4, 0], 6),
                             Axis.Y).moved(Location((xk, cy, zk)))
        fork_gap = Box(4.0, 3.0, 8.0).moved(Location((xk - 1.2, cy, zk + 1.5)))
        kn = S.one_solid(kn - fork_gap)
        link = S.prism(S.rounded_segs([(-4.2, cz - 2.0), (4.2, cz - 2.0), (3.6, zk), (-3.6, zk)],
                                      [1.0, 1.0, 0.8, 0.8]), 'x', x0 - 6.0 - dx, x0 - 2.2 - dx)
        link = link.moved(Location((0, cy, 0)))
        # the arm: the path found above, sampled for 13 sections
        pts, tans = S.path_frames([(-xx, cy, cz + rr) for xx, rr in ctrl], 13)
        secs = []
        for i in range(len(pts)):
            u = i / (len(pts) - 1)
            w = 8.6 - 3.0 * u + 1.6 * math.exp(-u / 0.08)
            t = 4.4 - 1.4 * u
            sec = []
            for k in range(48):
                a = 2 * math.pi * k / 48
                c, s_ = math.cos(a), math.sin(a)
                yy = (w / 2) * math.copysign(abs(c) ** 0.7, c)
                xx = (t / 2) * math.copysign(abs(s_) ** (0.55 if s_ > 0 else 0.35), s_)
                sec.append((yy, xx))
            secs.append(np.array(sec))
        arm = S.loft_along(pts, tans, secs, up=(0, 1, 0))
        end = Vector(*pts[-1])
        ebs = S.lathe_closed(S.fillet_closed([(0, -2.6), (4.0, -2.6), (4.0, 2.4), (0, 2.4)], [0, 1.0, 1.0, 0], 6),
                             Axis.X).moved(Location(end))
        crank = S.one_solid(hub.fuse(link).fuse(kn).fuse(pin).fuse(arm).fuse(ebs).clean())
        kl = ck['knob_length']
        collar = S.lathe_closed(S.fillet_closed([(0, 0.0), (3.0, 0.0), (3.0, 1.6), (2.2, 2.6), (0, 2.6)],
                                                [0, 0.3, 0.4, 0.3, 0], 6), Axis.X).mirror(Plane.YZ)
        wires = []
        sm = lambda e0, e1, x: min(1.0, max(0.0, (x - e0) / (e1 - e0))) ** 2 * (3 - 2 * min(1.0, max(0.0, (x - e0) / (e1 - e0))))
        for i in range(9):
            u = i / 8
            xg = -(2.2 + (kl - 2.6) * u)
            blade = sm(0.05, 0.55, u) * (1.0 - 0.45 * sm(0.82, 1.0, u))
            a = max(2.4 + 8.6 * blade, 1.2)
            bb = max(2.4 + 2.5 * blade, 1.2)
            wires.append(S.section_on_plane(S.superellipse(a, bb, 2.4, 64), (xg, 0, 0), (0, 0, 1), (-1, 0, 0)))
        grip = S.loft_wires(wires)
        capn = S.lathe_closed(S.fillet_closed([(0, kl - 0.8), (2.2, kl - 0.8), (2.2, kl + 0.4), (0, kl + 0.4)],
                                              [0, 0.3, 0.5, 0], 6), Axis.X).mirror(Plane.YZ)
        knob = S.one_solid(collar.fuse(grip).fuse(capn).clean()).moved(Location(end + Vector(-2.4, 0, 0)))
        self.points['HandlePivot'] = (0.0, cy, cz)
        self.points['KnobPivot'] = (float(end.X), float(end.Y), float(end.Z))
        self.points['CrankFoldPivot'] = (xk, cy, zk)
        print("[family] crank stepped out: %s" % json.dumps(self.crank_step), flush=True)
        return crank, knob

    # ------------------------------------------------------------------ bail opening and wire
    def bail_open_limit(self, parts, rotor, top):
        """The largest opening (deg, <= top) at which the bail arm and holder still clear the rotor (B-rep common
        volume 0): coarse 5-deg steps down from the top, then 1-deg steps."""
        py = self.s['rotor']['pivot_y']
        ax = Axis(Vector(0, py, 0), Vector(1, 0, 0))

        def hits(a):
            return any(common_volume(parts[n].rotate(ax, -a), rotor) > 0.0 for n in ('BailArm', 'BailHolder'))
        a = top
        while a > 60 and hits(a):
            a -= 5
        if a == top:
            return top
        b = a + 5
        while b - a > 1:
            m = (a + b) // 2
            a, b = (a, m) if hits(m) else (m, b)
        return a

    def wire_control(self, A, lean):
        """The wire's control points: reel_front.bail_parts' own (roller cap, the hoop of radius A leaning forwards),
        except the run into the holder. There V0.4.1 passes (-(x0 - 0.2), py + 5, 6), right over the rotor arm's
        hinge boss (outer face at x0 - 0.15): with its 29 mm hoop the tube grazes the boss 0.03 mm clear, and any
        wider hoop pulls the spline's last bend into it (0.2-2.5 mm3). The family runs in over the holder instead,
        x0 + the wire's radius + 0.4 out, so the tube stays off the boss whatever the hoop."""
        ro, bl, rl, sp = self.s['rotor'], self.s['bail'], self.s['roller'], self.s['spool']
        py = ro['pivot_y']
        rx = sp['lip_radius'] + rl.get('offset', 3.9)
        ry = py + rl.get('ahead', 9.6)
        zt = 0.6 + rl['length'] + 0.15
        x0 = ro['arm_radius'] + 1.9 + 0.15
        th = bl.get('arm_thickness', 2.6)
        wp = [(rx, ry, zt + 1.2), (rx - 0.5, ry + 1.0, zt + 4.0)]
        for t in np.linspace(0.42, math.pi - 0.42, 9):
            wp.append((A * math.cos(t), ry + 0.6 + lean * math.sin(t) ** 1.5, A * math.sin(t)))
        wp += [(-(x0 + bl['wire_diameter'] / 2 + 0.4), py + 5.0, 6.0), (-(x0 + th / 2), py + 3.4, 2.6)]
        return wp

    def wire_points(self, A, lean):
        """The wire's path (wire_control's spline) every 0.4 mm."""
        wp = np.array(self.wire_control(A, lean))
        c = np.concatenate([[0.0], np.cumsum(np.linalg.norm(np.diff(wp, axis=0), axis=1))])
        u = np.linspace(0.0, c[-1], int(c[-1] / 0.4) + 2)
        from scipy.interpolate import CubicSpline
        return CubicSpline(c, wp)(u)

    def bail_parts(self):
        """V0.4.1's bail with the wire rebuilt along wire_control (its cap over the roller as reel_front makes it)."""
        out = super().bail_parts()
        bl, rl = self.s['bail'], self.s['roller']
        rx = self.s['spool']['lip_radius'] + rl.get('offset', 3.9)
        ry = self.s['rotor']['pivot_y'] + rl.get('ahead', 9.6)
        rr, zt = rl['radius'], 0.6 + rl['length'] + 0.15
        cap = S.lathe_closed(S.fillet_closed([(0, zt), (rr + 0.5, zt), (rr + 0.5, zt + 1.4), (rr - 0.4, zt + 2.6),
                                              (0, zt + 2.6)], [0, 0.3, 0.6, 0.6, 0], 6), Axis.Z).moved(
            Location((rx, ry, 0)))
        wp = self.wire_control(bl['apex_radius'], bl.get('lean', 14.0))
        wire = S.one_solid(S.tube_loft(wp, bl['wire_diameter'] / 2, n=30, up=(0, 1, 0)).fuse(cap).clean())
        out['BailWire'] = self.trim_wire_end(wire, wp[-1])
        return out

    def trim_wire_end(self, wire, end):
        """The loft of the wire's last tight bend bulges off its path, out of the holder's inner face (x = -x0)
        towards the rotor arm's hinge boss 0.15 base mm beyond that face: R022's fitted 47.5 mm hoop came within
        0.04 mm of the boss, R054's within 0.08 (the QA's running clearance is 0.1). Cut flush with the holder's
        inner face (WIRE_FLUSH inside it) in a box round the last bend only (y < pivot + 4.6, z < 5.2: the approach
        from the hoop keeps out of it), checked: one valid solid, at most 1 base mm3 removed, its centre within
        4 mm of the wire's end."""
        ro = self.s['rotor']
        py = ro['pivot_y']
        xf = -(ro['arm_radius'] + 1.9 + 0.15 + self.WIRE_FLUSH)
        y0, y1, z0, z1 = py - 6.0, py + 4.6, -4.0, 5.2
        box = Solid.make_box(8.0, y1 - y0, z1 - z0, Plane(origin=(xf, y0, z0)))
        v = common_volume(wire, box)
        if v <= 1e-4:
            return wire
        piece = wire.intersect(box)
        c = piece.center() if piece is not None else None
        trimmed = S.one_solid(wire.cut(box).clean())
        ok = (trimmed is not None and trimmed.is_valid and v <= 1.0 and c is not None and
              math.dist((c.X, c.Y, c.Z), end) <= 4.0)
        if not ok:
            raise RuntimeError("bail wire end trim failed (%.3f mm3 at %s)" % (v, c))
        print("[family] bail wire end trimmed flush with the holder: %.3f base mm3" % v, flush=True)
        return trimmed

    def fit_bail(self, open_deg, rotor=None):
        """Hoop radius A and forward lean (base mm) whose swing to `open_deg` keeps `bail.swing_clear` (+ the wire's
        radius) from the spool, its line clip and the drag knob with the spool at 0, 1/4 .. 1 of its stroke, and
        ROTOR_CLEAR from the rotor (a wide hoop's end curls back into the rotor's arm beside the bail holder): the
        least change dA^2 + dlean^2 that does (A + 0..20 in 0.5, lean + 0..32 in 1: a long-stroke big pit needs a
        far-reaching hoop, as the real ones have)."""
        bl = self.s['bail']
        py = self.s['rotor']['pivot_y']
        stroke = self.s['gear']['oscillation_stroke']
        wr = bl['wire_diameter'] / 2
        cl = bl.get('swing_clear', 0.8) + 0.3          # + the spline's distance from the lofted tube's path
        ob = math.radians(open_deg)
        O = np.concatenate([tessellate(sh, 0.08, 0.4)[0] for sh in self.stroke_solids])
        poses = []
        shifts = [(O, stroke * k / 4, 0.0) for k in range(5)]
        rtree = None
        if rotor is not None:          # the rotor by true distance: its arm's hinge boss lies beside the wire's end
            from scipy.spatial import cKDTree
            rtree = cKDTree(tessellate(rotor, 0.05, 0.3)[0])
            turns = [(math.cos(-a), math.sin(-a)) for a in np.radians(np.arange(0.0, open_deg + 0.1, 4.0))]
        for O_, sh, extra in shifts:
            Ob = O_ + np.array([0.0, sh, 0.0])
            r = np.hypot(Ob[:, 1] - py, Ob[:, 2])
            a = np.arctan2(Ob[:, 2], Ob[:, 1] - py)
            bins = {}
            key = np.floor(Ob[:, 0] / 0.5).astype(int)
            order = np.argsort(key)
            ks, starts = np.unique(key[order], return_index=True)
            ends = list(starts[1:]) + [len(order)]
            for kk, s0, s1 in zip(ks, starts, ends):
                idx = order[s0:s1]
                bins[int(kk)] = (r[idx], a[idx])
            poses.append((bins, extra))

        def clear(A, lean):
            W = self.wire_points(A, lean)
            rw = np.hypot(W[:, 1] - py, W[:, 2])
            aw = np.arctan2(W[:, 2], W[:, 1] - py)
            best = 1e9
            for bins, extra in poses:
                for i in range(len(W)):
                    k0 = int(math.floor((W[i, 0] - wr - 0.3) / 0.5))
                    k1 = int(math.floor((W[i, 0] + wr + 0.3) / 0.5))
                    for kk in range(k0, k1 + 1):
                        if kk not in bins:
                            continue
                        r, a = bins[kk]
                        da = (-(a - aw[i])) % (2 * math.pi)          # the bail opens with sign -1 about +X
                        on = da <= ob
                        if on.any():
                            best = min(best, float(np.min(np.abs(r[on] - rw[i]))) - wr + extra)
            if rtree is not None:      # counted against the spool's bar: + (cl - ROTOR_CLEAR)
                y, z = W[:, 1] - py, W[:, 2]
                for c, s_ in turns:
                    d = rtree.query(np.c_[W[:, 0], py + c * y - s_ * z, s_ * y + c * z])[0]
                    best = min(best, float(d.min()) - wr + cl - self.ROTOR_CLEAR)
            return best
        A0, L0 = bl['apex_radius'], bl.get('lean', 14.0)
        # for each hoop radius (ascending) the least lean that clears; the least lean only falls as the hoop widens,
        # so each search starts from the last one's and steps down. Of these, the one with the least
        # dA^2 + dlean^2 (the change spread over both, neither a far-forward loop nor a very wide hoop)
        best, lean = None, L0 + 32
        for dA in np.arange(0.0, 20.01, 0.5):
            A = A0 + dA
            if clear(A, lean) < cl:
                continue                                  # not even the last lean: a wider hoop
            while lean - 1 >= L0 and clear(A, lean - 1) >= cl:
                lean -= 1
            c = clear(A, lean)
            cost = dA * dA + (lean - L0) ** 2
            if best is None or cost < best[0]:
                best = (cost, A, lean, c)
            if lean == L0:
                break
        if best is None:
            raise RuntimeError("no bail wire within A + 20, lean + 32 clears the spool's stroke")
        return best[1], best[2], best[3] - 0.3

    # ------------------------------------------------------------------ components
    def c_spool(self):
        out = super().c_spool()
        self.stroke_solids = [out['Spool'][0], out['LineClip'][0]]
        return out

    def c_drag(self):
        out = super().c_drag()
        self.stroke_solids = getattr(self, 'stroke_solids', []) + [out['DragKnob'][0]]
        return out

    def c_bail(self):
        bl = self.s['bail']
        top = bl.get('open_angle_deg', 130.0)
        out = super().c_bail()
        rotor = self.swept_solids[0]
        open_deg = self.bail_open_limit({k: v[0] for k, v in out.items()}, rotor, top)
        if open_deg < top:
            open_deg -= 2
        A, lean, c = self.fit_bail(open_deg, rotor)
        self.bail_fit = dict(open_deg=open_deg, apex_radius=round(float(A), 2), lean=round(float(lean), 2),
                             swing_clear=round(float(c), 2), base=dict(open_deg=top, apex_radius=bl['apex_radius'],
                                                                      lean=bl.get('lean', 14.0)))
        print("[family] bail fitted: %s" % json.dumps(self.bail_fit), flush=True)
        if (A, lean) != (bl['apex_radius'], bl.get('lean', 14.0)):
            bl['apex_radius'], bl['lean'] = float(A), float(lean)
            out = super().c_bail()
            v = common_volume(out['BailWire'][0], rotor)
            if v > 0:
                print("[family] WARNING: the fitted bail wire meets the rotor at rest: %.3f mm3" % v, flush=True)
        self.points['BailOpenDeg'] = float(open_deg)
        self.swept_solids = self.swept_solids + [v[0] for v in out.values()]
        return out

    def c_rotor(self):
        """V0.4.1's rotor with the arms' roots trimmed flat ROOT_TRIM behind the back plate: the root loft (19.5 mm
        wide where it leaves the cup) bows back past the back plate to y ~1.2 and once a turn met the housing's top
        edge (radius ~24, front y 1.2): 0.005 mm on the sampled mesh, a 0.4 mm3 overlap to the boolean, caught only
        after family_qa's pair loop was mended. Moving the back plate forwards (back_y 2.0) squeezed the cup's back
        corner between its fillets (the arm's fuse came out null on R014) and moving the housing's front back made
        the body's fuse with the foot null, so the trim cuts the overhang alone: a ring behind y = back_y - ROOT_TRIM
        outside the back plate (radius > cup - 4), nothing of the cup's own profile lies there."""
        out = super().c_rotor()
        rotor, pivot = out['Rotor']
        ro = self.s['rotor']
        y1 = ro.get('back_y', 1.6) - self.ROOT_TRIM
        pl = Plane(origin=(0, y1 - 4.0, 0), z_dir=(0, 1, 0))
        ring = Solid.make_cylinder(ro['arm_radius'] + 12.0, 4.0, pl).cut(
            Solid.make_cylinder(ro['cup_radius'] - 4.0, 4.0, pl))
        v = common_volume(rotor, ring)
        if v > 1e-4:
            trimmed = S.one_solid(rotor.cut(ring).clean())
            # checked on the mesh: OCC's volume of these lofts is ~4 % off (R001 4000: 8905 vs 9292 mm3 at 0.01 mm
            # chord), so a volume balance of the cut against the common does not close
            ok = trimmed is not None and trimmed.is_valid
            if ok:
                def mesh(sh):
                    V, T, _ = tessellate(sh, 0.02, 0.2)
                    return V, np.einsum('ij,ij->i', V[T[:, 0]], np.cross(V[T[:, 1]], V[T[:, 2]])).sum() / 6.0
                V0, m0 = mesh(rotor)
                V1, m1 = mesh(trimmed)
                out_r = np.hypot(V1[:, 0], V1[:, 2]) > ro['cup_radius'] - 4.0
                ok = V1[out_r, 1].min() >= y1 - 0.02 and 0.5 * v <= m0 - m1 <= 1.5 * v
            if not ok:
                raise RuntimeError("rotor root trim failed (overhang %.3f mm3)" % v)
            print("[family] rotor arm roots trimmed at y %.2f: %.1f base mm3 (mesh %.1f)" % (y1, v, m0 - m1),
                  flush=True)
            rotor = trimmed
            out['Rotor'] = (rotor, pivot)
        self.swept_solids = [rotor]
        return out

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

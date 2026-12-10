"""Ice reels as B-rep solids. Catalogue families ICE_INLINE and ICE_STRAIGHT (ICE_SPIN, the mini spinning reels, are
specs of the spinning family generator, cad/reel_spin_family.py).

No free-licence photographs of ice reels were found: every proportion below comes from the catalogue's numbers
(mass, line capacity, the published diameter of the straight reel) or is the generator's own design (W).

Frame (mm) as the centrepin and the baitcasters: the spool turns about X, the crank / handle on -X (the angler's left),
the line leaves the spool's +Z side (towards the rod) forwards (+Y), +Z towards the foot: the reel hangs under the
rod. Origin = the spool's centre.

InlineIceReel (ICE_INLINE): the spool is in line with the rod's guides (no line twist), geared to a crank.
  Frame      a turned backplate on -X with its spindle, a partial guard barrel round the spool's lower front (W), the
             seat bar and the foot (+Z), a line guide eye in front of the spool's top (W), the gear boss on the
             backplate's -X face (turned about the crank axis, which sits below and behind the spool's: W), and the
             tongue that carries the free-fall trigger (W)
  Spool      large arbor: a thin core (the core radius from the published capacity, D), rimmed flanges, the outer
             (+X) face a ported web with a turned cap; it turns about X, gear_ratio turns per crank turn
  StarDrag   a star wheel on the crank axis; Crank: one arm and a knob (Knob)
  Trigger    the free-fall lever on a fork round the tongue at the backplate's rear-top edge (pressed: the spool runs
             free), when the spec has one
JiggerReel (ICE_STRAIGHT): the simplest reel: a plastic spool turning on an axle that a flat bracket carries, one
  handle knob on the spool's face (direct drive, 1:1), a wing nut setting the axle's friction.
  Bracket    a flat plate on +X: a disc round the axle and a bar up to the foot, the axle
  Spool      two flanges and a core, the front (-X) flange ported (W); Handle: a knob on the front flange
  TensionNut a wing nut on the axle's -X end
"""
import math

import numpy as np
from build123d import Axis, Location, Plane, Solid

from . import shapes as S
from . import reel_common as C
from .reel_spincast import arm_loft, fork_lever, knob_loft, lathe_at


def port_ring(x0, length, rr, pr, n, phase=0.0):
    tools = None
    for i in range(n):
        a = phase + 2 * math.pi * i / n
        c = Solid.make_cylinder(pr, length, Plane(origin=(x0, rr * math.cos(a), rr * math.sin(a)), z_dir=(1, 0, 0)))
        tools = c if tools is None else tools.fuse(c)
    return tools


def seat_foot(x_mid, fz, g, ys=0.0):
    """The foot (shaped to the rod blank) centred on x_mid at height fz (its underside)."""
    fl, fw, ft = g.get('foot_length', 46.0), g.get('foot_width', 8.5), g.get('foot_thickness', 2.4)
    foot = S.prism(S.rounded_segs([(x_mid - fw / 2, ys - fl / 2), (x_mid + fw / 2, ys - fl / 2),
                                   (x_mid + fw / 2, ys + fl / 2), (x_mid - fw / 2, ys + fl / 2)],
                                  [fw / 2 - 0.3] * 4), 'z', fz, fz + ft)
    seat = Solid.make_cylinder(11.0, fl + 4, Plane(origin=(x_mid, ys - fl / 2 - 2, fz + ft + 11.0 - 0.8),
                                                   z_dir=(0, 1, 0)))
    foot = S.one_solid(foot - seat)
    foot, _ = S.fillet_classes(foot, [(0.55, None, 20.0)], "foot")
    return foot, (x_mid, ys, fz + ft)


class InlineIceReel:
    def __init__(self, spec):
        self.s = spec
        g = self.g = spec['geometry']
        self.R = spec['real']['spool_diameter_mm'] / 2.0
        self.W = g['spool_width']
        self.core = g['core_radius']
        self.points = {}
        self.report = {}
        self.scale = 1.0
        self.motions = []
        self.ff = g.get('flange_thickness', 1.6)
        self.x0, self.x1 = -self.W / 2.0, self.W / 2.0
        self.tb = g.get('plate_thickness', 4.0)
        self.xb1 = self.x0 - g.get('plate_gap', 0.7)                # backplate's spool-side face
        self.xb0 = self.xb1 - self.tb
        self.Rb = self.R + g.get('plate_margin', 2.2)
        self.cy, self.cz = (g['crank_axis'][0] * self.R, g['crank_axis'][1] * self.R)

    # ------------------------------------------------------------------ spool
    def spool(self):
        g, R, rc, ff = self.g, self.R, self.core, self.ff
        x0, x1 = self.x0, self.x1
        bore, hub = 2.6, 4.6
        prof = [(bore, x1 - 0.2, 0.0), (R - 0.8, x1, 0.6), (R, x1 - 0.8, 0.6), (R, x1 - ff, 0.4),
                (rc + 1.0, x1 - ff - 0.5, 0.6), (rc, x1 - ff - 1.5, 0.8), (rc, x0 + ff + 1.5, 0.8),
                (rc + 1.0, x0 + ff + 0.5, 0.6), (R, x0 + ff, 0.4), (R, x0 + 0.8, 0.6), (R - 0.8, x0, 0.6),
                (rc - 1.5, x0, 0.4), (rc - 1.5, x1 - ff - 0.2, 0.8), (hub + 1.5, x1 - ff - 0.2, 0.6),
                (hub, x1 - ff - 2.0, 0.4), (hub, x0 + 1.6, 0.3), (bore, x0 + 1.6, 0.0)]
        sp = C.lathe_poly(prof, Axis.X)
        n = g.get('ports', 6)
        if n:
            rr = (hub + 1.5 + rc - 1.5) / 2
            band = (rc - 1.5) - (hub + 1.5)
            pr = min(g.get('port_radius', 0.36) * band, band / 2 - 0.9)
            sp = S.one_solid(sp - port_ring(x1 - ff - 2.0, ff + 3.0, rr, pr, n))
            sp, _ = S.fillet_classes(sp, [(0.45, lambda c: c.X > x1 - ff - 0.3 and
                                           rr - pr - 0.8 < math.hypot(c.Y, c.Z) < rr + pr + 0.8, 25.0)], "ports")
        cap = C.lathe_poly([(0, x1 - 0.6, 0), (hub + 0.6, x1 - 0.6, 0.0), (hub + 0.6, x1 + 1.6, 0.5),
                            (hub - 0.6, x1 + 2.4, 0.6), (0, x1 + 2.4, 0)], Axis.X)
        sp = S.one_solid(sp.fuse(cap).clean())
        self.points['SpoolPivot'] = (0.0, 0.0, 0.0)
        self.points['SpoolAxis'] = (-1.0, 0.0, 0.0)
        w0, w1 = x0 + ff + 1.5, x1 - ff - 1.5
        self.winding = dict(Axis="X", CoreRadius=round(rc, 3), MaxWindingRadius=round(R - 1.0, 3),
                            WindingWidth=round(w1 - w0, 3), WindingStartX=round(w0, 3), WindingEndX=round(w1, 3),
                            FrontLipRadius=R, RearLipRadius=R, WindingTaper=0.0)
        self.motions.append({"label": "spool turn", "poses": [
            {"SpoolPivot": ["rot", [0, 0, 0], [1, 0, 0], a]} for a in range(20, 360, 20)]})
        return sp

    # ------------------------------------------------------------------ frame
    def frame(self):
        g, R, Rb = self.g, self.R, self.Rb
        xb0, xb1, tb = self.xb0, self.xb1, self.tb
        prof = [(0, xb0, 0), (Rb - 1.4, xb0, 0.6), (Rb, xb0 + 1.0, 0.8), (Rb, xb1 - 0.8, 0.6), (Rb - 1.0, xb1, 0.4),
                (Rb * 0.7, xb1, 0.4), (Rb * 0.7 - 0.6, xb1 - 0.7, 0.3), (6.0, xb1 - 0.7, 0.3), (6.0, xb1, 0.0),
                (0, xb1, 0)]
        fr = C.lathe_poly(prof, Axis.X)
        spindle = C.lathe_poly([(0, xb1 - 0.5, 0), (2.0, xb1 - 0.5, 0), (2.0, self.x1 - 1.3, 0.3),
                                (0, self.x1 - 1.3, 0)], Axis.X)
        fr = fr.fuse(spindle)
        # lightening windows in the backplate (W)
        n = g.get('plate_ports', 5)
        if n:
            rr = (6.0 + Rb * 0.7) / 2
            pr = min(g.get('plate_port_radius', 0.16) * R, (Rb * 0.7 - 6.0) / 2 - 1.2)
            fr = S.one_solid(fr - port_ring(xb0 - 1, tb + 2, rr, pr, n, math.pi / n))
        # guard barrel round the lower front and the bottom (angles from +Y towards +Z)
        t = g.get('guard_wall', 1.6)
        r_in = R + g.get('guard_gap', 1.4)
        ring = C.lathe_poly([(r_in, xb1 - 0.5, 0), (r_in + t, xb1 - 0.5, 0), (r_in + t, self.x1 + 0.6, 0.6),
                             (r_in, self.x1 + 0.6, 0.6)], Axis.X)
        a0, a1 = (math.radians(a) for a in g.get('guard_span', [205.0, 345.0]))
        pts = [(0.0, 0.0)] + [(3 * Rb * math.cos(a0 + (a1 - a0) * k / 24), 3 * Rb * math.sin(a0 + (a1 - a0) * k / 24))
                              for k in range(25)]
        wedge = S.prism(S.rounded_segs(pts, [0.0] * len(pts)), 'x', xb1 - 1, self.x1 + 2)
        guard = S.one_solid(ring & wedge)
        guard, _ = S.fillet_classes(guard, [(0.6, lambda c: c.X > xb1 + 0.5, 20.0)], "guard")
        fr = fr.fuse(guard)
        # seat bar up to the foot (+Z) across the backplate's thickness, the foot centred over the spool (x = 0)
        fz = R + g.get('foot_gap', 9.0)
        bw = g.get('bar_width', 11.0)
        bar = S.prism(S.rounded_segs([(-bw / 2, Rb - 5.0), (bw / 2, Rb - 5.0), (bw * 0.36, fz), (-bw * 0.36, fz)],
                                     [1.5, 1.5, 0.8, 0.8]), 'x', xb0 + 0.3, xb1 - 0.3)
        bridge = S.prism(S.rounded_segs([(-bw * 0.36, fz - 4.5), (bw * 0.36, fz - 4.5), (bw * 0.36, fz + 0.5),
                                         (-bw * 0.36, fz + 0.5)], [0.8, 0.8, 0.0, 0.0]), 'x', xb0 + 0.3,
                         g.get('foot_x', 0.0) + 3.0)
        foot, rf = seat_foot(g.get('foot_x', 0.0), fz, g)
        fr = S.one_solid(fr.fuse(bar).fuse(bridge).fuse(foot).clean())
        self.points['ReelFoot'] = tuple(round(v, 3) for v in rf)
        # line guide eye in front of the spool's top: a bar from the backplate along +X with a bore along Y
        ey, ez = R + g.get('eye_out', 3.8), R + g.get('eye_up', 2.0)
        er = g.get('eye_radius', 2.6)
        post = S.prism(S.rounded_segs([(ey - er, ez - er), (ey + er, ez - er), (ey + er, ez + er), (ey - er, ez + er)],
                                      [er - 0.2] * 4), 'x', xb0 + 0.4, er * 0.8)
        post = S.one_solid(post - Solid.make_cylinder(1.4, 3 * er, Plane(origin=(0, ey - 1.5 * er, ez),
                                                                         z_dir=(0, 1, 0))))
        post, _ = S.fillet_classes(post, [(0.4, lambda c: abs(c.Y - ey) < er + 0.1 and abs(c.X) < er + 0.5, 30.0)],
                                   "eye")
        # the eye's arm from the backplate's rim out to the post (over the plate's thickness)
        e = np.array([ey, ez])
        u = e / np.linalg.norm(e)
        nrm = np.array([-u[1], u[0]])
        q = u * (Rb - 4.0)
        aw = g.get('eye_arm_width', 5.0) / 2
        arm = S.prism(S.rounded_segs([tuple(q - nrm * aw * 1.5), tuple(e - nrm * aw), tuple(e + nrm * aw),
                                      tuple(q + nrm * aw * 1.5)], [0, 1.0, 1.0, 0]), 'x', xb0 + 0.4, xb1 - 0.4)
        fr = S.one_solid(fr.fuse(arm).fuse(post).clean())
        self.points['LineExitPoint'] = (0.0, round(ey + er, 3), round(ez, 3))
        # gear boss on the backplate's -X face (turned about the crank axis)
        rg = g.get('gear_radius', 0.5) * R
        gh = g.get('gear_out', 6.0)
        self.x_gear = xb0 - gh
        gb = lathe_at([(0, xb0 + 0.6, 0), (rg, xb0 + 0.6, 0), (rg, self.x_gear + 1.6, 1.2), (rg - 1.6, self.x_gear, 0.8),
                       (0, self.x_gear, 0)], Axis.X, (0, self.cy, self.cz))
        fr = fr.fuse(gb)
        if g.get('trigger'):
            fr = fr.fuse(self.trigger_tongue())
        fr = S.one_solid(fr.clean())
        self.points['ReelRoot'] = (0.0, 0.0, 0.0)
        return fr

    # ------------------------------------------------------------------ free-fall trigger
    def trigger_pivot(self):
        g = self.g
        a = math.radians(g.get('trigger_angle', 155.0))       # from +Y towards +Z: rear-top
        r = self.Rb + g.get('trigger_out', 3.2)
        return (0.5 * (self.xb0 + self.xb1), r * math.cos(a), r * math.sin(a)), a

    def trigger_tongue(self):
        (px, py, pz), a = self.trigger_pivot()
        hr = self.g.get('trigger_hub', 2.8)
        d = np.array([math.cos(a), math.sin(a)])
        n = np.array([-d[1], d[0]])
        p = np.array([py, pz])
        q = p - d * (self.g.get('trigger_out', 3.2) + 3.0)            # back into the plate
        pts = [q - n * (hr - 0.4), p - n * (hr - 0.4), p + n * (hr - 0.4), q + n * (hr - 0.4)]
        tw = self.tb
        tongue = S.prism(S.rounded_segs([tuple(v) for v in pts], [0, 0, 0, 0]), 'x', px - tw / 2, px + tw / 2)
        end = Solid.make_cylinder(hr - 0.4, tw, Plane(origin=(px - tw / 2, py, pz), z_dir=(1, 0, 0)))
        return S.one_solid(tongue.fuse(end).clean())

    def trigger(self):
        g = self.g
        (px, py, pz), a = self.trigger_pivot()
        L = g.get('trigger_length', 22.0)
        # the blade runs on outwards, then bends back (-Y) under the rod's line: a thumb paddle behind the reel (W)
        d = np.array([math.cos(a), math.sin(a)])
        back = np.array([-1.0, 0.0])
        path = [(0.0, 0.0), tuple(d * L * 0.3), tuple(d * L * 0.48 + back * L * 0.15),
                tuple(d * L * 0.56 + back * L * 0.4), tuple(d * L * 0.58 + back * L * 0.66)]
        lev, _ = fork_lever((px, py, pz), path, g.get('trigger_width', 9.0), g.get('trigger_thick', 2.8),
                            tongue_w=self.tb, hub_r=g.get('trigger_hub', 2.8), cheek=2.2, start=3.2)
        self.points['TriggerPivot'] = (round(px, 3), round(py, 3), round(pz, 3))
        self.points['TriggerAxis'] = (1.0, 0.0, 0.0)
        th = g.get('trigger_throw_deg', -12.0)
        self.points['TriggerThrowDeg'] = th
        self.motions.append({"label": "free-fall trigger", "poses": [
            {"TriggerPivot": ["rot", [px, py, pz], [1, 0, 0], v]} for v in (th / 2, th)]})
        return lev

    # ------------------------------------------------------------------ star drag, crank
    def drive(self):
        g = self.g
        cy, cz = self.cy, self.cz
        x0 = self.x_gear - 0.4
        sr = g.get('star_radius', 11.0)
        th = g.get('star_thickness', 3.0)
        st = S.prism(C.star_outline(sr, sr * 0.6, g.get('star_arms', 5), 1.3, 1.9), 'x', x0, x0 - th)
        st = st.moved(Location((0, cy, cz)))
        st = S.one_solid(st - Solid.make_cylinder(2.6, 10, Plane(origin=(x0 + 1, cy, cz), z_dir=(-1, 0, 0))))
        st, _ = S.fillet_classes(st, [(0.45, None, 25.0)], "star")
        self.points['StarPivot'] = (round(x0, 3), round(cy, 3), round(cz, 3))
        self.motions.append({"label": "star turn", "poses": [
            {"StarPivot": ["rot", list(self.points['StarPivot']), [1, 0, 0], v]} for v in (18, 36, 54)]})
        hx0 = x0 - th - 0.5
        hub = lathe_at([(0, hx0, 0), (4.2, hx0, 0.3), (4.2, hx0 - 2.4, 0.6), (3.4, hx0 - 5.0, 0.8), (0, hx0 - 5.0, 0)],
                       Axis.X, (0, cy, cz))
        La = g.get('crank_arm', 30.0)
        ang = math.radians(g.get('crank_rest_deg', 250.0))
        d = np.array([0.0, math.cos(ang), math.sin(ang)])
        c = np.array([hx0 - 2.6, cy, cz])
        arm = arm_loft(c, d, La, g.get('arm_width', 7.5), 5.2, 3.6, 2.8)
        e = c + d * La
        boss = Solid.make_cylinder(2.8, 2.2, Plane(origin=tuple(e + np.array([0.6, 0, 0])), z_dir=(-1, 0, 0)))
        crank = S.one_solid(hub.fuse(arm).fuse(boss).clean())
        knob = knob_loft(e, d, g.get('knob_length', 18.0), g.get('knob_a', 6.2), g.get('knob_b', 5.0), 2.6)
        collar = lathe_at([(0, -1.8, 0), (2.4, -1.8, 0.3), (2.4, -2.5, 0.2), (0, -2.5, 0)], Axis.X, tuple(e))
        knob = S.one_solid(knob.fuse(collar).clean())
        self.points['HandlePivot'] = (round(x0 - th, 3), round(cy, 3), round(cz, 3))
        self.points['HandleAxis'] = (-1.0, 0.0, 0.0)
        self.points['KnobPivot'] = tuple(round(float(v), 3) for v in e)
        self.points['KnobAxis'] = (-1.0, 0.0, 0.0)
        self.motions.append({"label": "crank turn", "poses": [
            {"HandlePivot": ["rot", list(self.points['HandlePivot']), [1, 0, 0], v]} for v in range(30, 360, 30)]})
        return st, crank, knob

    # ------------------------------------------------------------------ components
    def components(self):
        return [("spool", self.c_spool), ("frame", self.c_frame), ("drive", self.c_drive),
                ("trigger", self.c_trigger), ("motions", self.c_motions)]

    def c_spool(self):
        return {"Spool": (self.spool(), "SpoolPivot")}

    def c_frame(self):
        return {"Frame": (self.frame(), "ReelRoot")}

    def c_drive(self):
        st, crank, knob = self.drive()
        return {"StarDrag": (st, "StarPivot"), "Crank": (crank, "HandlePivot"), "Knob": (knob, "KnobPivot")}

    def c_trigger(self):
        return {"Trigger": (self.trigger(), "TriggerPivot")} if self.g.get('trigger') else {}

    def c_motions(self):
        self.report['motions'] = self.motions
        self.report['layout_mm'] = {k: round(float(v), 3) for k, v in dict(
            R=self.R, Rb=self.Rb, W=self.W, core=self.core, plate_x0=self.xb0, plate_x1=self.xb1, crank_y=self.cy,
            crank_z=self.cz).items()}
        return {}


class JiggerReel:
    def __init__(self, spec):
        self.s = spec
        g = self.g = spec['geometry']
        self.R = spec['real']['spool_diameter_mm'] / 2.0
        self.W = spec['real']['spool_width_mm']
        self.core = g['core_radius']
        self.points = {}
        self.report = {}
        self.scale = 1.0
        self.motions = []
        self.ff = g.get('flange_thickness', 2.2)
        self.xr = self.W / 2.0                                       # rear (+X) flange's outer face
        self.xf = -self.W / 2.0                                      # front (-X) flange's outer face
        self.xb = self.xr + g.get('bracket_gap', 0.7)
        self.tb = g.get('bracket_thickness', 3.2)

    def spool(self):
        g, R, rc, ff = self.g, self.R, self.core, self.ff
        xf, xr = self.xf, self.xr
        hub = g.get('hub_radius', 7.0)
        prof = [(3.0, xf, 0.3), (R - 1.2, xf, 0.8), (R, xf + 1.0, 0.8), (R, xf + ff - 0.6, 0.6),
                (R - 1.0, xf + ff, 0.4), (rc + 1.2, xf + ff + 0.4, 1.0), (rc, xf + ff + 1.8, 1.4),
                (rc, xr - ff - 1.8, 1.4), (rc + 1.2, xr - ff - 0.4, 1.0), (R - 1.0, xr - ff, 0.4),
                (R, xr - ff + 0.6, 0.6), (R, xr - 1.0, 0.8), (R - 1.2, xr, 0.8), (rc - 2.0, xr, 0.6),
                (rc - 2.0, xf + ff, 0.8), (hub + 2.0, xf + ff, 0.8), (hub, xf + ff + 2.0, 0.5), (hub, xr - 0.8, 0.3),
                (3.0, xr - 0.8, 0.3)]
        sp = C.lathe_poly(prof, Axis.X)
        n = g.get('ports', 5)
        rr = (hub + 2.0 + rc - 2.0) / 2
        band = (rc - 2.0) - (hub + 2.0)
        pr = min(g.get('port_radius', 0.42) * band, band / 2 - 1.0)
        sp = S.one_solid(sp - port_ring(xf - 1, ff + 2, rr, pr, n))
        sp, rep = S.fillet_classes(sp, [(0.6, lambda c: c.X < xf + ff + 0.1 and
                                         rr - pr - 1 < math.hypot(c.Y, c.Z) < rr + pr + 1, 25.0)], "ports")
        self.port_ring = (rr, pr, n)
        self.points['SpoolPivot'] = (0.0, 0.0, 0.0)
        self.points['SpoolAxis'] = (-1.0, 0.0, 0.0)
        w0, w1 = xf + ff + 1.8, xr - ff - 1.8
        self.winding = dict(Axis="X", CoreRadius=round(rc, 3), MaxWindingRadius=round(R - 1.5, 3),
                            WindingWidth=round(w1 - w0, 3), WindingStartX=round(w0, 3), WindingEndX=round(w1, 3),
                            FrontLipRadius=R, RearLipRadius=R, WindingTaper=0.0)
        return sp

    def handle(self):
        g, R = self.g, self.R
        rr, pr, n = self.port_ring
        a = math.pi / n
        rh = g.get('handle_radius', 0.8) * R
        kl, kr = g.get('handle_length', 20.0), g.get('handle_knob_radius', 5.5)
        knob = C.lathe_poly([(0, 0.0, 0), (2.6, 0.0, 0.2), (2.6, -2.2, 0.4), (kr - 0.6, -3.4, 1.0),
                             (kr, -kl * 0.55, 3.0), (kr - 0.8, -kl + 0.3, 1.5), (0, -kl, 0)], Axis.X)
        knob = knob.moved(Location((self.xf - 0.15, rh * math.cos(a), rh * math.sin(a))))
        self.points['HandleRadius'] = round(rh, 3)
        return knob

    def bracket(self):
        g, R = self.g, self.R
        xb, tb = self.xb, self.tb
        fz = R + g.get('foot_gap', 8.0)
        hr = g.get('plate_hub', 0.34) * R
        bw = g.get('bar_width', 12.0)
        # a disc round the axle and a tapering bar up to the foot: one rounded outline in (y, z)
        pts = [(-hr, 0.0), (-hr * 0.7, -hr * 0.7), (0.0, -hr), (hr * 0.7, -hr * 0.7), (hr, 0.0),
               (bw * 0.5, fz * 0.55), (bw * 0.36, fz), (-bw * 0.36, fz), (-bw * 0.5, fz * 0.55)]
        rad = [hr * 0.3, hr * 0.5, hr * 0.5, hr * 0.5, hr * 0.3, 6.0, 0.8, 0.8, 6.0]
        plate = S.prism(S.rounded_segs(pts, rad), 'x', xb, xb + tb)
        plate, _ = S.fillet_classes(plate, [(0.6, lambda c: abs(c.X - xb - tb) < 0.05, 25.0)], "bracket")
        axle = C.lathe_poly([(0, xb + 0.5, 0), (2.4, xb + 0.5, 0), (2.4, self.xf - 4.5, 0.3), (0, self.xf - 4.5, 0)],
                            Axis.X)
        boss = C.lathe_poly([(0, xb + 0.5, 0), (5.5, xb + 0.5, 0), (5.5, self.xr + 0.25, 0.3), (2.4, self.xr + 0.25, 0),
                             (0, self.xr + 0.25, 0)], Axis.X)
        foot, rf = seat_foot(xb + tb / 2, fz, g)
        neck = S.prism(S.rounded_segs([(-bw * 0.36, fz - 3.0), (bw * 0.36, fz - 3.0), (bw * 0.5, fz + 0.4),
                                       (-bw * 0.5, fz + 0.4)], [0.8, 0.8, 0.3, 0.3]), 'x', xb + 0.2, xb + tb - 0.2)
        br = S.one_solid(plate.fuse(axle).fuse(boss).fuse(neck).fuse(foot).clean())
        # line keeper: a hook on the bracket's front edge (W)
        ky, kz = hr * 0.9 + 4.0, R * 0.55
        hook = S.prism(S.rounded_segs([(ky - 3.0, kz - 2.2), (ky + 3.5, kz - 2.2), (ky + 3.5, kz + 5.0),
                                       (ky + 1.6, kz + 5.0), (ky + 1.6, kz), (ky - 3.0, kz)],
                                      [0.6, 1.0, 0.6, 0.5, 0.4, 0.0]), 'x', xb + 0.3, xb + tb - 0.3)
        hook_bar = S.prism(S.rounded_segs([(hr * 0.5, kz - 2.2), (ky, kz - 2.2), (ky, kz), (hr * 0.5, kz + 2.0)],
                                          [0, 0, 0, 0]), 'x', xb + 0.3, xb + tb - 0.3)
        br = S.one_solid(br.fuse(hook).fuse(hook_bar).clean())
        self.points['ReelRoot'] = (0.0, 0.0, 0.0)
        self.points['ReelFoot'] = tuple(round(v, 3) for v in rf)
        self.points['LineExitPoint'] = (0.0, 0.0, round(R, 3))
        return br

    def nut(self):
        xf = self.xf
        nut = C.lathe_poly([(2.5, xf - 0.6, 0), (4.5, xf - 0.6, 0.3), (4.5, xf - 5.5, 0.5), (2.5, xf - 5.5, 0)], Axis.X)
        wings = S.prism(S.rounded_segs([(xf - 5.3, -11.0), (xf - 1.2, -9.0), (xf - 1.2, 9.0), (xf - 5.3, 11.0)],
                                       [1.2, 1.5, 1.5, 1.2]), 'y', -1.4, 1.4)
        nut = S.one_solid(nut.fuse(wings).clean())
        nut = S.one_solid(nut - Solid.make_cylinder(2.5, 8, Plane(origin=(xf, 0, 0), z_dir=(-1, 0, 0))))
        nut, _ = S.fillet_classes(nut, [(0.5, None, 25.0)], "nut")
        return nut

    def components(self):
        return [("spool", self.c_spool), ("bracket", self.c_bracket), ("motions", self.c_motions)]

    def c_spool(self):
        return {"Spool": (self.spool(), "SpoolPivot"), "Handle": (self.handle(), "SpoolPivot")}

    def c_bracket(self):
        return {"Bracket": (self.bracket(), "ReelRoot"), "TensionNut": (self.nut(), "ReelRoot")}

    def c_motions(self):
        self.motions.append({"label": "spool turn (handle)", "poses": [
            {"SpoolPivot": ["rot", [0, 0, 0], [1, 0, 0], a]} for a in range(20, 360, 20)]})
        self.report['motions'] = self.motions
        return {}

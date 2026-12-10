"""Centrepin (float / trotting) reel as B-rep solids. Catalogue family CENTERPIN.

Frame (mm): the spool turns about X (across the rod), its face with the handles towards -X (the angler's left, like
every crank in the game), the line leaves the drum's top forwards (+Y), +Z towards the foot: the reel hangs under the
rod, the foot on the seat bar at the top of the backplate. Origin = the spool's centre on its spindle.

Architecture (no gearing: one turn of the drum = one turn of the handles):
  Backplate   a turned disc (+X side) with a rim, a recessed face and the spindle's boss, a seat bar running up to
              the foot (the reel's stem), the foot, the line guard pin on its front edge and the check button
  Spool       the drum: two flanges with crowned rims, a narrow winding channel, the front flange ported (round
              windows between spokes, turned), a hub on the spindle; it turns on the spindle
  Handles     two handles on the front flange, opposite each other: turned knobs on axles (each its own part, they
              turn about their axles)
  SpindleNut  the knurled nut that holds the drum (quick release); CheckButton (the ratchet's slider)
Sizes: drum diameter and width from the catalogue (P: Okuma's leaflet); everything else (S) proportioned to the drum
from free-licence photos of centrepins (build/reel_refs/R083, R084, R100) or (W) the generator's own design."""
import math

from build123d import Axis, Location, Plane, Solid

from . import shapes as S
from . import reel_common as C


class CenterpinReel:
    def __init__(self, spec):
        self.s = spec
        self.g = spec['geometry']
        self.R = spec['real']['spool_diameter_mm'] / 2.0
        self.W = spec['real']['spool_width_mm']
        self.points = {}
        self.report = {}
        self.scale = 1.0

    # x layout (from the back, +X, to the face, -X): backplate | gap | rear flange | channel | front flange
    def layout(self):
        g, W = self.g, self.W
        ff = g.get('flange_thickness', 3.2)
        x_rear = W / 2.0           # outer face of the rear flange
        x_front = -W / 2.0         # outer face of the front flange (the drum's width includes both flanges)
        x_bp = x_rear + g.get('backplate_gap', 0.6)
        return ff, x_rear, x_front, x_bp

    def backplate(self):
        g, R = self.g, self.R
        ff, xr, xf, xb = self.layout()
        Rb = R + g.get('backplate_margin', 1.5)
        t = g.get('backplate_thickness', 4.5)
        prof = [(0, xb, 0), (Rb - 1.2, xb, 0.6), (Rb, xb + 1.0, 0.8), (Rb, xb + t - 1.0, 0.8), (Rb - 1.5, xb + t, 0.6),
                (Rb * 0.72, xb + t, 0.3), (Rb * 0.72 - 0.6, xb + t - 0.8, 0.3), (Rb * 0.3, xb + t - 0.8, 0.3),
                (Rb * 0.3 - 0.6, xb + t, 0.3), (0, xb + t, 0)]
        bp = C.lathe_poly(prof, Axis.X)
        # spindle boss on the front (a standoff 0.35 mm proud, clear of the drum's hub) and the spindle itself
        boss = C.lathe_poly([(0, xb + 0.5, 0), (7.5, xb + 0.5, 0), (7.5, xb - 0.15, 0.3), (6.2, xb - 0.35, 0.2),
                             (0, xb - 0.35, 0)], Axis.X)
        spindle = C.lathe_poly([(0, xb, 0), (3.0, xb, 0), (3.0, xf - 6.0, 0.4), (0, xf - 6.0, 0)], Axis.X)
        bp = S.one_solid(bp.fuse(boss).fuse(spindle).clean())
        # lightening ports in the backplate (round windows on a ring)
        n, pr = g.get('back_ports', 6), g.get('back_port_radius', 0.17) * R
        rr = (Rb * 0.3 + Rb * 0.72) / 2
        tools = None
        for i in range(n):
            a = 2 * math.pi * (i + 0.5) / n
            c = Solid.make_cylinder(pr, t + 4, Plane(origin=(xb - 2, rr * math.cos(a), rr * math.sin(a)),
                                                    z_dir=(1, 0, 0)))
            tools = c if tools is None else tools.fuse(c)
        bp = S.one_solid(bp - tools)
        bp, _ = S.fillet_classes(bp, [(0.5, lambda c: rr - pr - 1 < math.hypot(c.Y, c.Z) < rr + pr + 1, 25.0)],
                                 "back ports")
        # the seat bar up to the foot (+Z), the foot
        fz = R + g.get('foot_gap', 9.0)
        bw = g.get('bar_width', 12.0)
        bar = S.prism(S.rounded_segs([(-bw / 2, Rb - 6.0), (bw / 2, Rb - 6.0), (bw * 0.36, fz), (-bw * 0.36, fz)],
                                     [1.5, 1.5, 1.2, 1.2]), 'x', xb + 0.8, xb + t - 0.3)
        fl, fw, ft = g.get('foot_length', 50.0), g.get('foot_width', 9.0), g.get('foot_thickness', 2.6)
        fx = xb + t / 2 - 0.5
        foot = S.prism(S.rounded_segs([(fx - fw / 2, -fl / 2), (fx + fw / 2, -fl / 2), (fx + fw / 2, fl / 2),
                                       (fx - fw / 2, fl / 2)], [fw / 2 - 0.3] * 4), 'z', fz, fz + ft)
        seat = Solid.make_cylinder(13.0, fl + 4, Plane(origin=(fx, -fl / 2 - 2, fz + ft + 13.0 - 0.9),
                                                       z_dir=(0, 1, 0)))
        foot = S.one_solid(foot - seat)
        foot, _ = S.fillet_classes(foot, [(0.6, None, 20.0)], "foot")
        neck = S.prism(S.rounded_segs([(-bw * 0.36, fz - 3.0), (bw * 0.36, fz - 3.0), (bw * 0.6, fz + 0.4),
                                       (-bw * 0.6, fz + 0.4)], [0.8, 0.8, 0.4, 0.4]), 'x', fx - fw / 2 + 0.6,
                       fx + fw / 2 - 0.6)
        bp = S.one_solid(bp.fuse(bar).fuse(neck).fuse(foot).clean())
        # line guard: a stainless pin across the drum's front edge, on a post from the backplate
        gy = R + g.get('guard_out', 4.0)
        post = S.prism(S.rounded_segs([(gy - 3.0, -4.0), (gy + 2.5, -4.0), (gy + 2.5, 4.0), (gy - 3.0, 4.0)],
                                      [1.2] * 4), 'x', xb + 0.5, xb + t - 0.5)
        bp = S.one_solid(bp.fuse(post).clean())
        bp, rep = S.fillet_classes(bp, [(0.6, lambda c: c.X > xb + t - 0.05 and math.hypot(c.Y, c.Z) > Rb - 2, 25.0)],
                                   "backplate")
        self.report['backplate_fillets'] = rep
        pin = C.lathe_poly([(0, xb + 0.5, 0), (1.3, xb + 0.5, 0.3), (1.3, xf - 1.0, 0.6), (0, xf - 1.0, 0)], Axis.X)
        pin = pin.moved(Location((0, gy, 0)))
        # check button: a slider on the backplate's rear face
        cb = S.prism(S.rounded_segs([(-4.5, -R * 0.5 - 3), (4.5, -R * 0.5 - 3), (4.5, -R * 0.5 + 3),
                                     (-4.5, -R * 0.5 + 3)], [2.5] * 4), 'x', xb + t + 0.2, xb + t + 2.6)
        cb, _ = S.fillet_classes(cb, [(0.7, lambda c: c.X > xb + t + 2.5, 20.0)], "check")
        self.points['ReelRoot'] = (0.0, 0.0, 0.0)
        self.points['ReelFoot'] = (fx, 0.0, fz + ft)
        self.points['LineGuard'] = (0.0, gy, 0.0)
        self.points['CheckButtonPivot'] = (xb + t + 0.2, 0.0, -R * 0.5)
        return bp, pin, cb

    def spool(self):
        g, R = self.g, self.R
        ff, xr, xf, xb = self.layout()
        ch = g.get('channel_depth', 0.2) * R             # the winding channel's depth
        rc = R - ch
        hub_r = g.get('hub_radius', 10.0)
        prof = [(hub_r, xf, 0.5), (R - 1.0, xf, 0.6), (R, xf + 0.8, 0.8), (R, xf + ff - 0.8, 0.8),
                (R - 0.9, xf + ff, 0.5), (rc, xf + ff + 1.4, 1.2), (rc, xr - ff - 1.4, 1.2), (R - 0.9, xr - ff, 0.5),
                (R, xr - ff + 0.8, 0.8), (R, xr - 0.8, 0.8), (R - 1.0, xr, 0.6), (rc - 2.2, xr, 0.6),
                (rc - 2.2, xf + ff, 0.8), (hub_r + 2.0, xf + ff, 0.8), (hub_r, xf + ff + 2.0, 0.5),
                (hub_r, xr - 1.0, 0.3), (3.3, xr - 1.0, 0.3), (3.3, xf - 1.0, 0.3), (hub_r - 1.0, xf - 1.0, 0.4)]
        drum = C.lathe_poly(prof, Axis.X)
        # ported front flange: round windows between the spokes (through the face, inside the channel's floor)
        n, pr = g.get('ports', 6), g.get('port_radius', 0.2) * R
        rr = (hub_r + 2.0 + rc - 2.2) / 2
        tools = None
        for i in range(n):
            a = 2 * math.pi * i / n
            c = Solid.make_cylinder(pr, ff + 2, Plane(origin=(xf - 1, rr * math.cos(a), rr * math.sin(a)),
                                                     z_dir=(1, 0, 0)))
            tools = c if tools is None else tools.fuse(c)
        drum = S.one_solid(drum - tools)
        drum, rep = S.fillet_classes(drum, [(0.6, lambda c: c.X < xf + ff + 0.1 and
                                             rr - pr - 1 < math.hypot(c.Y, c.Z) < rr + pr + 1, 25.0)], "ports")
        self.report['spool_port_fillets'] = rep
        self.points['SpoolPivot'] = (0.0, 0.0, 0.0)
        self.points['SpoolAxis'] = (-1.0, 0.0, 0.0)
        self.winding = dict(Axis="X", CoreRadius=round(rc, 3), MaxWindingRadius=round(R - 1.2, 3),
                            WindingWidth=round((xr - ff - 1.4) - (xf + ff + 1.4), 3),
                            WindingStartX=round(xf + ff + 1.4, 3), WindingEndX=round(xr - ff - 1.4, 3),
                            FrontLipRadius=R, RearLipRadius=R, WindingTaper=0.0)
        self.port_ring = (rr, pr, n)
        return drum

    def handles(self):
        """Two handles on the front flange, half a turn apart, between the ports, each a knob turning on an axle."""
        g, R = self.g, self.R
        ff, xr, xf, xb = self.layout()
        rr, pr, n = self.port_ring
        rh = g.get('handle_radius', 0.78) * R
        kl, kr = g.get('handle_length', 22.0), g.get('handle_knob_radius', 5.0)
        out = {}
        for i, a in enumerate([math.pi / n + 0.0, math.pi / n + math.pi]):
            y, z = rh * math.cos(a), rh * math.sin(a)
            knob = C.lathe_poly([(0, -0.0, 0), (2.4, 0.0, 0.2), (2.4, -2.0, 0.4), (kr - 0.6, -3.2, 1.0),
                                 (kr, -kl * 0.55, 3.0), (kr - 0.7, -kl + 0.3, 1.5), (0, -kl, 0)], Axis.X)
            knob = knob.moved(Location((xf - 0.15, y, z)))
            out["Handle%d" % (i + 1)] = (knob, "SpoolPivot")
        self.points['HandleRadius'] = round(rh, 3)
        return out

    def nut(self):
        ff, xr, xf, xb = self.layout()
        r = self.g.get('nut_radius', 7.5)
        # its rear face 0.25 mm in front of the drum's hub (xf - 1.0): at xf - 1.1 the running gap was 0.09-0.1 mm,
        # under the batch QA's 0.1 mm
        nut = C.lathe_poly([(3.1, xf - 1.25, 0), (r, xf - 1.25, 0.4), (r, xf - 5.0, 0.6), (r - 1.6, xf - 6.4, 0.8),
                            (3.1, xf - 6.4, 0)], Axis.X)
        nut = C.ribs_cut(nut, 'x', (0, 0, 0), r, 18, 3.0, xf - 4.6, 0.55, 0.2)
        return nut

    def components(self):
        return [("backplate", self.c_back), ("spool", self.c_spool), ("handles", self.c_handles)]

    def c_back(self):
        bp, pin, cb = self.backplate()
        return {"Backplate": (bp, "ReelRoot"), "LineGuard": (pin, "ReelRoot"), "CheckButton": (cb, "CheckButtonPivot")}

    def c_spool(self):
        return {"Spool": (self.spool(), "SpoolPivot"), "SpindleNut": (self.nut(), "ReelRoot")}

    def c_handles(self):
        return self.handles()

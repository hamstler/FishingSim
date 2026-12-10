"""KAMINARI RAIDEN 3000, generator V0.2: front-drag spinning reel as B-rep solids (build123d / OpenCASCADE).

Frame (mm): spool axis +Y (forward, towards the rod tip), +Z towards the foot (the rod), crank on -X (angler's left).
Origin = the rotor's pivot on the spool axis, where the rotor's back plate meets the body's collar.

Proportions come from the reference study (docs/FishingEquipmentFactory/REFERENCE_STUDY.md): the gearbox spans the
spool's diameter around the axis (it does not hang under it), the stem grows out of its foot-side lower front, the foot
lies ~1.8 D from the axis and forward over the rotor's rear, the crank axis is near the spool axis' height, the back of
the gearbox runs out into a tail. Every number is (S) estimated for the 3000 class or (P)/(W) the generator's own
design; none is a manufacturer's figure.

Technology per component (CAD_STANDARDS.md):
  gearbox housing   multi-section loft across X through side-profile outlines (B-spline surface, domed sides)
  stem              loft through airfoil sections along a curved spine, flaring into the housing and the foot
  foot              plan-outline prism intersected with a curved slab (cylindrical seat), filleted
  side covers       domed lofts on the housing's flats (separate solids: real parting lines)
  rotor             lathe (spline profile) + lofted arms on path-normal sections, fused and filleted, windows cut
  spool             lathe of the empty spool (core, lips, skirt), drilled skirt; NO line
  drag knob         lathe + ribs cut by an arrayed rounded tool, filleted
  bail wire         swept tube along a 3D spline; roller and bushings: lathes; bail arm: loft
  crank             lofted arm on path-normal sections; knob: lathe, scaled to an oval
"""
import math

import numpy as np
from build123d import (Axis, Box, Cylinder, Edge, Face, GeomType, Kind, Location, Plane, Pos, Rot, Solid, Vector,
                       Wire, fillet, loft, revolve, scale, sweep)

from . import shapes as S


class FrontDragReel:
    def __init__(self, spec):
        self.s = spec
        self.parts = {}      # name -> (Solid/Part, pivot name)
        self.points = {}     # mount points (mm)
        self.report = {}     # what the generator did (fillets rounded/skipped, clearances)

    # ------------------------------------------------------------------ gearbox housing (V0.3: hard surface)
    # The housing is the intersection of three exact prisms (side, front and plan outlines of lines and arcs): its
    # faces are planes and cylinders meeting in crisp edges, which are then rounded class by class with chosen
    # radii (a die-cast body: generous blends on the top, tighter ones on the flats' borders), never one global
    # smoothing. Parting lines (the side plate's pocket, the rear protector) are real gaps between solids.
    def outlines(self):
        """Side (y, z), front (x, z) and plan (x, y) outlines as polygons with an exact arc at every corner. The
        corner radii are the housing's blends along each view's direction: the front outline's corners are the
        top's blend into the chamfers (r_top) and the character line between chamfer and flat (r_char); the plan's
        the tail's taper; only the edges where two views' faces cross are left to 3D fillets."""
        b = self.s['body']
        half = b['width'] / 2.0
        h = b.get('housing', {})
        fr = b.get('fillets', {})
        top = h.get('top_z', -25.0)
        cz = h.get('chamfer_z', -19.5)
        tw, bh, tail = h.get('top_half', 9.0), h.get('bottom_half', 7.5), h.get('tail_half', 11.0)
        pad = h.get('pad', [-25.0, -1.5, 24.0])         # the stem's mounting pad under the housing: y0, y1, z
        side = S.rounded_segs([(1.0, top - 4.0), (-31.0, top - 4.0), (-44.0, top + 1.8), (-36.5, -4.0),
                               (pad[0] - 1.5, pad[2] - 5.0), (pad[0], pad[2]), (pad[1], pad[2]), (1.2, 12.0)],
                              [2.0, 4.0, fr.get('tail_tip', 1.6), 10.0, 4.0, 1.2, 1.2, 8.0])
        front = S.rounded_segs([(-tw, top), (tw, top), (half, cz), (half, 8.0), (bh, pad[2] + 1.0),
                                (-bh, pad[2] + 1.0), (-half, 8.0), (-half, cz)],
                               [fr.get('top', 2.6), fr.get('top', 2.6), fr.get('character', 1.2), 3.0, 1.2, 1.2,
                                3.0, fr.get('character', 1.2)])
        plan = S.rounded_segs([(-half, 3.0), (half, 3.0), (half, -29.0), (tail, -46.0), (-tail, -46.0),
                               (-half, -29.0)], [0, 0, 6.0, 2.0, 2.0, 6.0])
        return side, front, plan

    def housing(self):
        b = self.s['body']
        fr = b.get('fillets', {})
        side, front, plan = self.outlines()
        h = S.one_solid(S.prism(side, 'x', -40, 40) & S.prism(front, 'y', 12, -60) & S.prism(plan, 'z', -40, 40))
        # 3D fillets only where two views' faces cross (the outline's border on the flats and chamfers)
        rb = fr.get('border', 0.7)
        h, ok = S.try_fillet(h, S.sharp_edges(h, 12.0), rb, "housing border")
        rep = {'border': [rb, ok]}
        # the stem stands on the mounting pad; its root blend is part of its own loft (stem_spine)
        h2 = S.one_solid(self.stem().fuse(h).clean())
        self.report['housing_fillets'] = rep
        self.report['housing_sharp_left'] = len(S.sharp_edges(h2, 12.0))
        return h2

    # ------------------------------------------------------------------ V0.4: one G2 housing surface
    # The V0.3 housing (three prisms intersected, faces planes and cylinders, edges rounded class by class) read as a
    # faceted block: zebra stripes jumped at every chamfer. V0.4 lofts it through sections perpendicular to the
    # spool axis; each section is two superellipse halves on one centre line (a crowned top, exponent n_top, and a
    # fuller lower half, exponent n_bot), joined at their side vertices where both have zero curvature, and every
    # spline joint is tangent-matched (closed_splines_g1): one smooth B-spline skin, curvature-continuous across the
    # shoulders (the character reads from the tight but continuous shoulder curvature, not from an edge). Under the
    # stem's pad the lower exponent rises (a flat bottom the stem's root flare sits on); the back sweeps up from the
    # pad along a quarter ellipse to the tail; the plan tapers towards the tail.
    def housing_profile(self, y, grow=0.0):
        """Section at y: (a, z_top, z_bot, zc, n_top, n_bot) with `grow` added all round (an approximate offset:
        exact on the axes, within ~0.1 mm at the shoulders for the sub-millimetre grows used here)."""
        h = self.s['body']['housing']
        ztop, zpad = h['top_z'], h['pad'][2]
        yf, yb, ytail = h['front_y'], h['pad'][0] + h.get('pad_margin', 0.5), h['tail_y']
        a0, at = self.s['body']['width'] / 2.0, h['tail_half']

        def ss(t):
            t = min(max(t, 0.0), 1.0)
            return t * t * t * (t * (6 * t - 15) + 10)          # smootherstep: C2 at both ends

        a = a0 - (a0 - at) * ss((yb + 2.0 - y) / (yb + 2.0 - ytail))
        # V0.4.1: the sides barrel out in plan (side_bulge at the middle, zero at both ends)
        ul = min(max((yf - y) / (yf - ytail), 0.0), 1.0)
        a += h.get('side_bulge', 0.0) * 4.0 * ul * (1.0 - ul)
        rt = h.get('rear_top')
        if rt:
            # V0.4.1: the top rolls down into the tail along a superellipse quarter (no beak: the tail's end sits
            # well below the top line, and the back's lower sweep meets it there)
            ut = min(max((rt['from_y'] - y) / (rt['from_y'] - ytail), 0.0), 1.0)
            pt = rt.get('p', 2.0)
            zt = ztop + rt['drop'] * (1.0 - max(0.0, 1.0 - ut ** pt) ** (1.0 / pt))
        else:
            zt = ztop + h.get('tail_drop', 1.5) * ss((yb - y) / (yb - ytail))
        if y > h['pad'][1] - 1.0:                              # the front's lower edge: an easy round up
            u = (y - (h['pad'][1] - 1.0)) / (yf - (h['pad'][1] - 1.0))
            zb = zpad - h.get('front_lift', 5.0) * (1.0 - math.sqrt(max(0.0, 1.0 - u * u)))
        elif y < yb:                                           # the back: a superellipse quarter up to the tail
            u = min((yb - y) / (yb - ytail), 1.0)              # (back_p 2 = a quarter ellipse, a boxy back; ~1.3
            p = h.get('back_p', 1.3)                           # a sloping back, still convex and smooth)
            hm = h.get('tail_height', 9.0)                     # the tail's end stays this tall (the tail's round
            if rt:                                             # must fit, or the loft folds over)
                zend = ztop + rt['drop'] + hm                  # the back sweeps up to the tail end's lower edge
                zb = zend + (zpad - zend) * max(0.0, 1.0 - u ** p) ** (1.0 / p)
            else:                                              # V0.4: a smooth max over the top line
                d = (zpad - zt) * max(0.0, 1.0 - u ** p) ** (1.0 / p)
                zb = zt + (d ** 4 + hm ** 4) ** 0.25
        else:
            zb = zpad
        zc = zt + min(h.get('top_depth', 17.0), 0.5 * (zb - zt))
        n_bot = h.get('n_bot', 3.4) + (h.get('n_pad', 6.0) - h.get('n_bot', 3.4)) * (
            ss((y - yb + 1.5) / 2.5) * ss((h['pad'][1] + 0.5 - y) / 2.5))
        return a + grow, zt - grow, zb + grow, zc, h.get('n_top', 3.2), n_bot

    def housing_section(self, y, grow=0.0, N=96):
        """Section points (u = x, v = -z) starting at the +x side vertex, counter-clockwise; joints of the four
        splines at the four vertices."""
        a, zt, zb, zc, nt, nb = self.housing_profile(y, grow)
        pts = []
        for i in range(N):
            t = 2 * math.pi * i / N
            c, s_ = math.cos(t), math.sin(t)
            if s_ >= 0:                                        # v >= 0: towards -z, the top half
                b, n = zc - zt, nt
            else:
                b, n = zb - zc, nb
            x = a * math.copysign(abs(c) ** (2 / n), c)
            z = zc - b * math.copysign(abs(s_) ** (2 / n), s_)
            pts.append((x, -z))
        return pts

    def housing_stations(self):
        """(y, extra grow) per loft section. The front's and the tail's edge rounds are part of the loft (OCC's
        rolling-ball fillet failed on the B-spline skin's cap edges and took minutes trying): the last sections
        shrink along a quarter circle of the round's radius, so the skin turns into the flat cap smoothly."""
        h = self.s['body']['housing']
        fr = self.s['body'].get('fillets', {})
        rf, rt = fr.get('front', 1.2), fr.get('tail_tip', 2.0)
        yf, ytail = h['front_y'], h['tail_y'] + h.get('tail_cap', 0.4)
        angles = [0.0, 25.0, 45.0, 60.0, 72.0, 82.0, 90.0]
        out = [(yf - rf + rf * math.sin(math.radians(a)), -rf * (1 - math.cos(math.radians(a))))
               for a in reversed(angles)]
        y0, y1 = yf - rf, ytail + rt
        # denser where the back sweeps up (the sections change fastest there)
        for t in np.linspace(0.0, 1.0, h.get('stations', 22))[1:-1]:
            out.append((y0 + (y1 - y0) * (t ** 0.75), 0.0))
        out += [(ytail + rt - rt * math.sin(math.radians(a)), -rt * (1 - math.cos(math.radians(a))))
                for a in angles]
        return out

    def housing_skin(self, grow=0.0):
        wires = [S.section_on_plane_g1(self.housing_section(y, grow + g), (0.0, y, 0.0), (1, 0, 0), (0, 1, 0))
                 for y, g in self.housing_stations()]
        return S.one_solid(S.loft_wires(wires))

    def side_point(self, y, z, grow=0.0):
        """The housing's +x surface point at (y, z) and its outward normal in the section plane."""
        a, zt, zb, zc, nt, nb = self.housing_profile(y, grow)
        b, n = (zc - zt, nt) if z < zc else (zb - zc, nb)
        w = min(abs(z - zc) / b, 0.999)
        x = a * (1.0 - w ** n) ** (1.0 / n)
        # gradient of |x/a|^n + |(z-zc)/b|^n
        gx = n * (x / a) ** (n - 1) / a
        gz = n * w ** (n - 1) / b * (1 if z > zc else -1)
        L = math.hypot(gx, gz)
        return (x, y, z), (gx / L, 0.0, gz / L)

    def housing_loft(self):
        b = self.s['body']
        fr = b.get('fillets', {})
        h = self.housing_skin()
        self.report['housing_fillets'] = {
            'front': [fr.get('front', 1.2), 'in the loft'], 'tail': [fr.get('tail_tip', 2.0), 'in the loft'],
            'skin': 'one loft through superellipse sections (G1 spline joints at their zero-curvature vertices)'}
        h2 = S.one_solid(self.stem().fuse(h).clean())
        self.report['housing_sharp_left'] = len(S.sharp_edges(h2, 12.0))
        return h2

    def rear_protector_region(self, grow):
        """The rear protector's outline (y, z): the housing's tail behind a line parallel to the back edge."""
        poly = [('P', (-30.6, -40.0)), ('L', (-32.4, -6.2)), ('L', (-50.0, 0.5)), ('L', (-60.0, -40.0))]
        w = S.outline_wire(poly, lambda p: Vector(-40.0, p[0], p[1]))
        if grow:
            w = w.offset_2d(grow, kind=Kind.INTERSECTION)
        return S.outward(Solid.extrude(Face(w), Vector(80, 0, 0)))

    def cover_outline(self, inset=0.0):
        """The right side plate's outline (y, z) on the flat: under the character line, in front of the rear
        protector, round the drive gear's bearing, above the stem's root; corners rounded in 2D."""
        cz = self.s['body'].get('housing', {}).get('chamfer_z', -19.5)
        zt = cz + 1.8
        poly = [('P', (-6.6, zt)), ('L', (-29.4, zt)), ('L', (-27.6, -4.0)), ('A', (-21.0, 9.4), (-9.4, 10.6))]
        w = S.outline_wire(poly, lambda p: Vector(0.0, p[0], p[1]))
        f = Face(w)
        f = fillet(f.vertices(), 3.2)
        w = f.faces()[0].outer_wire()
        if inset:
            w = w.offset_2d(-inset, kind=Kind.ARC)
        return w

    def collar(self):
        """The rotor's shoulder: a turned ring on the housing's front (lathe about Y), a crisp step where the rotor's
        back plate runs over it."""
        cr = self.s['body']['collar_radius']
        poly = [(0.0, -7.0, 0), (cr - 3.0, -7.0, 0), (cr - 0.4, -3.2, 1.6), (cr, -1.2, 0.5), (cr - 1.4, -0.5, 0.3),
                (9.8, -0.4, 0.4), (9.6, 3.2, 0.5), (8.4, 4.0, 0.4), (0.0, 4.0, 0)]
        prof = S.fillet_closed([(r, y) for r, y, _ in poly], [c for _, _, c in poly], 6)
        return S.lathe_closed(prof, Axis.Y)

    def stem_spine(self, n=10):
        """Stem sections (z, y, half width, half length, squareness). The stem stands on the housing's mounting pad
        (a plane): its root flares out along a quarter circle of the root blend's radius, built into the loft (OCC's
        rolling-ball fillet would not walk round this junction), and meets the pad at ~20 degrees, so the blend reads
        as cast; the leg then follows a quadratic Bezier spine, a hexagonal forged section, and flares into the foot."""
        st = self.s['stem']
        b = self.s['body']
        H, fy = st['foot_z'], st['foot_y']
        pad = b.get('housing', {}).get('pad', [-25.0, -1.5, 24.0])
        rb = b.get('fillets', {}).get('stem_root', 2.6)
        zp = pad[2]
        z1 = H + 1.2
        y0, y1 = (pad[0] + pad[1]) / 2.0, fy
        yc = y0 + st.get('bow', 2.5)          # the spine's control point: < y0 bows the leg back, then forwards
        hw, hl = st.get('half_width', 3.4), st.get('half_length', 6.9)
        axt, ayt = hw + 1.4, hl + 2.8          # the leg's top, just under the blend: broad in side view

        def flare(z):
            t = (z - zp) / rb
            if t >= 1.0:
                return 0.0
            if t < 0.06:                       # above the pad (inside the housing): continue the tangent
                o6 = rb * (1 - math.sqrt(1 - 0.94 ** 2))
                return o6 + (0.06 - t) * rb * (0.94 / math.sqrt(1 - 0.94 ** 2)) / rb * rb / rb
            u = 1.0 - t
            return rb * (1.0 - math.sqrt(max(0.0, 1.0 - u * u)))

        zs = [zp - 0.3, zp + 0.06 * rb, zp + 0.2 * rb, zp + 0.42 * rb, zp + 0.7 * rb, zp + rb]
        rest = n
        for i in range(1, rest + 1):
            t = i / rest
            zs.append(zp + rb + (z1 - zp - rb) * (0.5 - 0.5 * math.cos(math.pi * t)))
        out = []
        for z in zs:
            u = (z - zp) / (z1 - zp)
            u = min(max(u, 0.0), 1.0)
            y = (1 - u) ** 2 * y0 + 2 * u * (1 - u) * yc + u ** 2 * y1
            top = math.exp(-max(0.0, z - zp - rb) / 13.0)
            bot = math.exp(-(z1 - z) / 5.5)
            o = flare(z)
            ax = hw + (axt - hw) * top + 1.8 * bot + o
            ay = hl + (ayt - hl) * top + 13.0 * bot + o
            sq = 0.55 * math.exp(-max(0.0, z - zp) / 6.0)
            out.append((z, y, ax, ay, sq))
        return out

    @staticmethod
    def stem_section(ax, ay, sq=0.0, N=72):
        """A forged leg's section: a long hexagon (sharp-ish leading edge towards the rotor, flat flanks, a finer
        trailing edge), morphing towards a rounded rectangle by sq (1 at the housing's root); starts at the leading
        edge, points matched by arc length so the loft's sections correspond."""
        poly = [(0.0, ay), (ax, 0.3 * ay), (0.72 * ax, -0.55 * ay), (0.0, -ay), (-0.72 * ax, -0.55 * ay),
                (-ax, 0.3 * ay)]
        radii = [0.35 * ax, 0.55 * ax, 0.5 * ax, 0.3 * ax, 0.5 * ax, 0.55 * ax]
        P = np.array(S.fillet_closed(poly, radii, 10))
        P = S.resample_closed(P, N)
        P = np.roll(P, -int(np.argmax(P[:, 1] - 1e-3 * np.abs(P[:, 0]))), axis=0)
        if sq > 1e-3:
            R = np.array(S.rounded_rect(2 * ax, 2 * ay, 0.25 * min(ax, ay), 4 * N))
            R = S.resample_closed(R, N)
            R = np.roll(R, -int(np.argmax(R[:, 1] - 1e-3 * np.abs(R[:, 0]))), axis=0)
            # same winding as the hexagon
            if np.sign(S.area(R)) != np.sign(S.area(P)):
                R = np.roll(R[::-1], 1, axis=0)
            P = (1 - sq) * P + sq * R
        return P

    def stem(self):
        wires = [S.section_xy(self.stem_section(ax, ay, sq), z, (0.0, cy)) for z, cy, ax, ay, sq in self.stem_spine()]
        return S.loft_wires(wires)

    def foot(self):
        """The reel foot: a lens-shaped plan cut by the seat (a cylinder concave to the rod), the parallel
        underside and a long-radius cylinder that thins it towards both tips; seat edges get a small round (a
        machined face), the underside a larger one (cast)."""
        st = self.s['stem']
        L, W, T = st['foot_length'], st['foot_width'], st['foot_thickness']
        H, fy = st['foot_z'], st['foot_y']
        r = st['seat_radius']
        zc = H + T + r
        plan = []
        for i in range(64):
            a = 2 * math.pi * i / 64
            c, s_ = math.cos(a), math.sin(a)
            plan.append((W / 2 * math.copysign(abs(c) ** 0.8, c), fy + L / 2 * math.copysign(abs(s_) ** 1.15, s_)))
        prism = Solid.extrude(Face(S.section_xy(np.array(plan), H - 8.0)), Vector(0, 0, 16.0))
        axis_pl = Plane(origin=(0, fy - L, zc), z_dir=(0, 1, 0))
        seat = Solid.make_cylinder(r, 2 * L, axis_pl)
        under = Solid.make_cylinder(r + T, 2 * L, axis_pl)
        rb = (L / 2) ** 2 / (2 * T * 0.5)
        thin = Solid.make_cylinder(rb, 4 * W, Plane(origin=(-2 * W, fy, H + rb), z_dir=(1, 0, 0)))
        foot = S.one_solid(((prism & under) - seat) & thin)
        # the seat's edges: a small round (machined); the underside's: larger (cast)
        T_ = st['foot_thickness']
        foot, rep = S.fillet_classes(foot, [(0.75, lambda c: c.Z < H + T_ * 0.6, 20.0),
                                            (0.5, lambda c: c.Z >= H + T_ * 0.6, 20.0)], "foot")
        self.report['foot_fillets'] = rep
        return foot

    def boss_seat_x(self):
        """|x| of the crank side's skin at the drive gear's axis: the bearing boss sits there and the crank's hub
        follows it (V0.4.1: the barrelled side moved the boss out 0.8 mm and the hub, still at the flat side's
        width, sank 10 mm^3 into it)."""
        b = self.s['body']
        if b.get('housing', {}).get('side_bulge'):        # (V0.4 keeps the flat width: same parts as tagged)
            cy, cz = b['crank_axis']
            return self.side_point(cy, cz)[0][0]
        return b['width'] / 2.0

    def bearing_boss_left(self):
        """Crank side: the drive gear's bearing housing machined out of the body's flat: a faced ring, a conical
        step, the bearing seat and the shaft's bore (lathe about X)."""
        b = self.s['body']
        cy, cz = b['crank_axis']
        half = b['width'] / 2.0
        t = self.boss_seat_x()
        L = S.fillet_profile([(0.0, t - 1.0), (13.2, t - 1.0), (13.2, t + 0.6), (12.6, t + 0.9), (9.8, t + 1.2),
                              (9.2, t + 3.0), (8.4, t + 3.3), (4.3, t + 3.3), (4.3, t + 2.4), (0.0, t + 2.4)],
                             [0, 0, 0.3, 0.35, 1.2, 0.5, 0.3, 0.2, 0.2, 0], 6)
        return S.lathe([(r, -a) for r, a in L], Axis.X).moved(Location((0, cy, cz)))

    def cap_boss_right(self, x0):
        """Right side plate: the screw-in cap over the drive gear's other bearing (lathe about X)."""
        cy, cz = self.s['body']['crank_axis']
        t = x0
        R = S.fillet_profile([(0.0, t - 0.6), (10.0, t - 0.6), (10.0, t + 0.2), (9.3, t + 0.8), (8.2, t + 1.1),
                              (7.9, t + 2.3), (7.2, t + 2.6), (3.2, t + 2.6), (2.6, t + 2.1), (0.0, t + 2.1)],
                             [0, 0, 0.3, 0.6, 0.6, 0.35, 0.35, 0.25, 0.25, 0], 6)
        return S.lathe(R, Axis.X).moved(Location((0, cy, cz)))

    def screw(self, at, normal, head_r=1.75, head_h=1.05):
        """A stainless pan-head screw with a hex socket, its underside on `at`, axis along `normal`."""
        prof = S.fillet_profile([(0.0, -0.4), (head_r, -0.4), (head_r, head_h * 0.45), (head_r * 0.75, head_h),
                                 (0.0, head_h)], [0, 0, 0.35, 0.3, 0], 6)
        head = S.lathe(prof, Axis.Z)
        hexw = Solid.extrude(Face(Wire.make_polygon(
            [Vector(0.78 * math.cos(math.radians(60 * k + 30)), 0.78 * math.sin(math.radians(60 * k + 30)),
                    head_h - 0.75) for k in range(6)], close=True)), Vector(0, 0, 2.0))
        head = head - hexw
        n = Vector(*normal).normalized()
        pl = Plane(origin=Vector(*at), z_dir=n)
        return head.moved(pl.location)

    def body_parts(self):
        """Body casting (housing + collar + bearing boss + stem + foot, blended), the right side plate with its cap
        boss, the rear protector and the screws: separate solids with real gaps between them."""
        b = self.s['body']
        half = b['width'] / 2.0
        gap = b.get('cover_gap', 0.25)
        depth = b.get('pocket_depth', 0.9)
        proud = b.get('cover_proud', 0.7)
        self.report = getattr(self, 'report', {})
        loft = b.get('housing', {}).get('kind') == 'loft'
        hous = self.housing_loft() if loft else self.housing()
        # rear protector: the housing's tail, cut off with a gap
        rp_out = self.rear_protector_region(gap / 2)
        rp_in = self.rear_protector_region(-gap / 2)
        protector = S.one_solid(hous & rp_in)
        hous = S.one_solid(hous - rp_out)
        # the side plate's pocket in the right side (V0.4: its floor follows the curved skin, `depth` under it)
        pw = self.cover_outline(0.0)
        if loft:
            inner = self.housing_skin(-depth)
            pocket = S.one_solid(Solid.extrude(Face(pw), Vector(40, 0, 0)) - inner)
        else:
            pocket = Solid.extrude(Face(pw.moved(Location((half - depth, 0, 0)))), Vector(6, 0, 0))
        hous = S.one_solid(hous - pocket)
        # blend the parting lines a hair (no real edge is knife sharp)
        x_part = 11.0 if loft else half - depth - 0.1
        hous, _ = S.fillet_classes(hous, [(0.25, lambda c: c.Y < -29.0 or c.X > x_part, 30.0)], "parting")
        body = hous.fuse(self.collar()).fuse(self.bearing_boss_left().moved(Location((0, 0, 0)))).clean()
        foot = self.foot()
        body = S.one_solid(body.fuse(foot).clean())
        st = self.s['stem']
        H = st['foot_z']
        # the side plate: the pocket's outline less the gap, standing proud, its outer edge rounded
        cw = self.cover_outline(gap)
        cy, cz = b['crank_axis']
        if loft:
            # a shell on the pocket's floor, `proud` over the skin, its outer face the skin grown by `proud`
            plate = S.one_solid((Solid.extrude(Face(cw), Vector(40, 0, 0)) & self.housing_skin(proud)) - inner)
            outer = lambda c: c.X > self.side_point(c.Y, c.Z, 0.0)[0][0] + 0.1
            plate, _ = S.fillet_classes(plate, [(0.55, outer, 20.0)], "plate")
            x_cap = self.side_point(cy, cz, proud)[0][0]
            plate = plate.fuse(self.cap_boss_right(x_cap)).clean()
        else:
            plate = Solid.extrude(Face(cw.moved(Location((half - depth, 0, 0)))), Vector(depth + proud, 0, 0))
            plate, _ = S.fillet_classes(plate, [(0.55, lambda c: c.X > half + proud - 0.05, 20.0)], "plate")
            plate = plate.fuse(self.cap_boss_right(half + proud)).clean()
        # counterbores and screws on the plate (front-top, rear-top, front-low) and one on the protector
        zt = b.get('housing', {}).get('chamfer_z', -19.5) + 1.8
        # (V0.4: the low screw moved clear of the cap boss: on the curved plate its counterbore grazed the boss's
        # ring and left an invalid solid)
        holes = [(-9.6, zt + 3.2), (-26.4, zt + 3.2), (-12.0, 8.6) if loft else (-11.6, 7.0)]
        screws = []
        for y, z in holes:
            if loft:
                (px, _, pz), nrm = self.side_point(y, z, proud)
                at = (px - 0.55 * nrm[0], y, pz - 0.55 * nrm[2])
            else:
                at, nrm = (half + proud - 0.55, y, z), (1, 0, 0)
            cb = Solid.make_cylinder(2.15, 3.0, Plane(origin=at, z_dir=nrm))
            plate = plate - cb
            screws.append(self.screw(at, nrm))
        # the protector's screw: on its top face, into the body
        protector = S.one_solid(protector)
        screw_set = screws[0]
        for sc in screws[1:]:
            screw_set = screw_set.fuse(sc)
        self.points['ReelRoot'] = (0.0, 0.0, 0.0)
        self.points['ReelFoot'] = (0.0, st['foot_y'], H + st['foot_thickness'])
        return dict(Body=body, SidePlate=S.one_solid(plate), RearProtector=protector, Screws=screw_set)

    # ------------------------------------------------------------------ spool (empty: no line in the model)
    def spool_stations(self):
        """Axial stations (y, mm, at mid-stroke) shared by the spool, the rotor's arms, the bail and the winding."""
        sp = self.s['spool']
        y_rl = sp['skirt_y'] + 5.0                       # rear lip's back face
        y_w0 = y_rl + 1.6                                # winding space starts (front face of the rear lip)
        y_w1 = y_w0 + sp['winding_width']                # winding space ends (back face of the front lip)
        y_fr = y_w1 + 2.8                                # front face (the front lip is a thick rounded ring)
        return dict(y_sk0=y_rl - sp['skirt_length'], y_rl=y_rl, y_w0=y_w0, y_w1=y_w1, y_fr=y_fr)

    def spool_profile(self):
        """The empty spool's exact half-section (r, y) with corner radii: skirt, two turned grooves, rear lip, the
        bare metal core of the winding space, the front lip's thick rounded crown (the line slides off it), the
        front face's step and the dish the drag knob sits in, the hub and its bore. Used for the solid (lathe) and
        for the dimensioned section drawing."""
        sp = self.s['spool']
        st = self.spool_stations()
        y_sk0, y_rl, y_w0, y_w1, y_fr = (st[k] for k in ('y_sk0', 'y_rl', 'y_w0', 'y_w1', 'y_fr'))
        R, Rr, core, tap = sp['lip_radius'], sp['rear_lip_radius'], sp['core_radius'], sp['winding_taper']
        sk, wall = sp['skirt_radius'], sp['skirt_wall']
        g = 0.3                                   # turned grooves' depth
        poly = [
            (sk - wall, y_sk0, 0.2), (sk - 0.45, y_sk0, 0.2), (sk, y_sk0 + 0.45, 0.15),   # chamfered skirt edge
            (sk, y_sk0 + 1.6, 0.05), (sk - g, y_sk0 + 1.75, 0.05), (sk - g, y_sk0 + 2.25, 0.05), (sk, y_sk0 + 2.4, 0.05),
            (sk, y_sk0 + 3.0, 0.05), (sk - g, y_sk0 + 3.15, 0.05), (sk - g, y_sk0 + 3.65, 0.05), (sk, y_sk0 + 3.8, 0.05),
            (sk, y_rl - 2.2, 1.6),                # skirt shoulder
            (Rr + 0.25, y_rl, 0.6),
            (Rr, y_rl + 0.8, 0.7),                # rear lip crown
            (Rr - 0.55, y_w0, 0.35),
            (core + 2.4, y_w0 + 0.35, 1.2),       # rear flank down to the core
            (core, y_w0 + 1.3, 1.6),
            (core - tap, y_w1 - 1.3, 1.6),        # the metal core (winding space over it)
            (core + 2.2, y_w1 - 0.35, 1.2),       # front flank
            (R - 0.6, y_w1, 0.4),
            (R, y_w1 + 1.3, 1.25),                # front lip crown: a full round
            (R - 0.7, y_fr - 0.2, 0.6),
            (R - 1.6, y_fr, 0.2),                 # a crisp step onto the front face (machined)
            (18.4, y_fr, 0.05), (18.2, y_fr - 0.3, 0.05), (17.6, y_fr - 0.3, 0.05), (17.4, y_fr, 0.05),  # turned groove
            (14.6, y_fr, 0.3),                    # the drag chamber's mouth (the knob's skirt enters it)
            (14.6, y_fr - 5.0, 0.5),              # chamber wall: the drag washers sit in here
            (5.6, y_fr - 5.0, 0.3),               # chamber floor
            (5.6, y_fr - 3.4, 0.25),              # hub boss round the spool shaft
            (4.3, y_fr - 3.0, 0.2),
            (4.3, y_fr - 7.2, 0.3),               # bore
            (core - 1.3, y_fr - 7.2, 1.0),        # front bulkhead's back face (2.2 mm wall)
            (core - 1.3, y_rl + 1.0, 1.0),        # inside of the core, open to the rear
            (sk - wall, y_rl - 1.0, 1.0),         # under the rear lip, into the skirt
        ]
        return poly

    def spool(self):
        sp = self.s['spool']
        st = self.spool_stations()
        y_sk0, y_rl, y_w0, y_w1, y_fr = (st[k] for k in ('y_sk0', 'y_rl', 'y_w0', 'y_w1', 'y_fr'))
        R, Rr, core, tap = sp['lip_radius'], sp['rear_lip_radius'], sp['core_radius'], sp['winding_taper']
        sk = sp['skirt_radius']
        poly = self.spool_profile()
        prof = S.fillet_closed([(r, y) for r, y, _ in poly], [c for _, _, c in poly], 8)
        body = S.lathe_closed(prof, Axis.Y)
        # lightening holes through the skirt (milled, 12 x r1.7), their edges broken
        n, hr = sp.get('skirt_holes', 12), sp.get('skirt_hole_radius', 1.7)
        yh = y_sk0 + 6.6
        tools = None
        for i in range(n):
            a = 2 * math.pi * (i + 0.5) / n
            d = Vector(math.cos(a), 0, math.sin(a))
            cyl = Solid.make_cylinder(hr, 4.0, Plane(origin=(d * (sk - 2.5)) + Vector(0, yh, 0), z_dir=d))
            tools = cyl if tools is None else tools.fuse(cyl)
        body = S.one_solid(body - tools)
        holes = [e for e in body.edges() if e.geom_type != GeomType.CIRCLE or True]
        H = S.sharp_edges(body, 30.0, lambda c: abs(c.Y - yh) < hr + 0.3 and math.hypot(c.X, c.Z) > sk - 0.2)
        body, ok = S.try_fillet(body, H, 0.2, "skirt holes")
        self.report['spool_hole_edges'] = [len(H), ok]
        # the line clip: an elastomer block in a pocket of the skirt (flush within 0.4 mm: the rotor's arms pass
        # over it at 27.4 mm)
        ca = math.radians(sp.get('clip_angle', 90.0))
        d = Vector(math.cos(ca), 0, math.sin(ca))
        t = Vector(-math.sin(ca), 0, math.cos(ca))
        pl = Plane(origin=d * (sk - 0.5) + Vector(0, y_sk0 + 5.2, 0), x_dir=Vector(0, 1, 0), z_dir=d)
        pocket = Box(7.0, 4.2, 1.2).moved(pl.location)
        body = S.one_solid(body - pocket)
        clip = S.prism(S.rounded_segs([(-3.3, -1.9), (3.3, -1.9), (3.3, 1.9), (-3.3, 1.9)], [1.2, 1.2, 1.2, 1.2]),
                       'z', -0.55, 0.9)
        clip, _ = S.fillet_classes(clip, [(0.35, lambda c: c.Z > 0.85, 20.0)], "clip")
        slot = Box(5.2, 0.45, 2.0).moved(Location((-0.8, 0, 0.9)))
        clip = S.one_solid(clip - slot).moved(pl.location)
        self.line_clip = clip
        self.points['SpoolPivot'] = (0.0, 0.0, 0.0)
        self.points['DragPivot'] = (0.0, y_fr, 0.0)
        _lc = d * (sk + 0.4) + Vector(0, y_sk0 + 5.2, 0)
        self.points['LineClip'] = (round(_lc.X, 3), round(_lc.Y, 3), round(_lc.Z, 3))
        self.winding = dict(CoreRadius=core, MaxWindingRadius=round(R - sp['front_lip_clearance'], 3),
                            WindingWidth=round((y_w1 - 1.3) - (y_w0 + 1.3), 3), WindingStartY=round(y_w0 + 1.3, 3),
                            WindingEndY=round(y_w1 - 1.3, 3), WindingTaper=tap,
                            FrontLipClearance=sp['front_lip_clearance'], RearLipClearance=sp['rear_lip_clearance'],
                            RearLipRadius=Rr, FrontLipRadius=R)
        return body

    def drag_knob(self):
        """Front drag knob: a turned aluminium body (skirt into the spool's dish, a chamfered top edge, a dished top
        with a raised centre cap and a fine turned ring), knurled by an arrayed rounded cutter (scallops whose
        edges are broken by a 0.25 mm round) and one engraved index notch."""
        dk = self.s['drag_knob']
        st = self.spool_stations()
        y0 = st['y_fr'] + 0.15
        R, h = dk['radius'], dk['height']
        poly = [(0.0, y0 - 1.0, 0), (14.0, y0 - 1.0, 0.2), (14.0, y0 + 1.0, 0.3), (R - 0.4, y0 + 1.6, 0.3),
                (R, y0 + 2.2, 0.3), (R, y0 + h - 2.1, 0.4), (R - 1.3, y0 + h - 0.6, 0.3),   # 45 deg top chamfer
                (R - 2.4, y0 + h - 0.6, 0.3), (R - 2.6, y0 + h - 0.85, 0.1), (8.2, y0 + h - 1.3, 1.6),
                (6.4, y0 + h - 1.3, 0.2), (6.4, y0 + h - 0.35, 0.3), (5.1, y0 + h - 0.1, 0.5),
                (0.0, y0 + h - 0.1, 0)]
        prof = S.fillet_closed([(r, y) for r, y, _ in poly], [c for _, _, c in poly], 8)
        prof = [(max(0.0, r), y) for r, y in prof]
        knob = S.lathe_closed(prof, Axis.Y)
        # knurling: an exact 2D gear outline (flat lands, round-bottomed flutes, every corner an exact arc) extruded
        # along the axis over the grip band; the knob keeps its turned body outside the band
        n = dk['ribs']
        Ri, Ro = R - 0.95, R + 0.05
        pts, rad = [], []
        for i in range(n):
            a0 = 2 * math.pi * i / n
            hw_land, hw_fl = 0.30 * 2 * math.pi / n, 0.20 * 2 * math.pi / n
            for ang, rr_, cr_ in ((a0 - hw_land, Ro, 0.22), (a0 + hw_land, Ro, 0.22),
                                  (a0 + hw_land + hw_fl * 0.5, Ri, 0.45), (a0 + hw_land + hw_fl * 1.5, Ri, 0.45)):
                pts.append((rr_ * math.cos(ang), rr_ * math.sin(ang)))
                rad.append(cr_)
        ya, yb = y0 + 2.6, y0 + h - 2.3
        gear = S.prism(S.rounded_segs(pts, rad), 'y', ya - 0.6, yb + 0.6)
        band = Solid.make_cylinder(R + 2.0, yb - ya, Plane(origin=(0, ya, 0), z_dir=(0, 1, 0)))
        ring = band - Solid.make_cylinder(Ri - 0.5, yb - ya, Plane(origin=(0, ya, 0), z_dir=(0, 1, 0)))
        cutter = S.one_solid(ring - gear)
        knob = S.one_solid(knob - cutter)
        self.report['drag_knurl'] = dict(flute_root_r=0.45, land_r=0.22, flute_runout='sharp, as cut')
        # the index notch on the chamfer
        notch = Box(0.6, 2.0, 1.6).moved(Location((0, y0 + h - 1.0, -(R - 0.9))))
        knob = S.one_solid(knob - notch)
        return knob

    # ------------------------------------------------------------------ rotor (V0.3)
    def rotor(self):
        """Moulded composite rotor: a turned cup (crisp steps, a machined band, chamfered rim) and two arms lofted on
        path-normal sections, flat-faced with a structural recess on the outer face (lightening a moulded arm, not a
        decoration), flaring into the cup's back; the arms run outside the skirt's sweep at full stroke; each ends in
        a hinge boss with a faced seat for the bail arm (+X) or the bail holder (-X)."""
        ro = self.s['rotor']
        cr, wall, L = ro['cup_radius'], ro['wall'], ro['cup_length']
        py, ar = ro['pivot_y'], ro['arm_radius']
        b0 = ro.get('back_y', 1.6)                 # the back plate: clear of the housing's front (y 1.2) by 0.4
        poly = [(10.3, b0, 0.2), (19.6, b0, 0.5), (20.4, b0 + 0.8, 0.3), (cr - 0.9, b0 + 1.2, 2.0), (cr, 4.6, 1.0),
                (cr, 7.2, 0.15), (cr - 0.35, 7.55, 0.1), (cr - 0.35, 8.45, 0.1), (cr, 8.8, 0.15),
                (cr, L - 0.7, 0.2), (cr - 0.6, L, 0.15), (cr - wall, L, 0.2), (cr - wall, 5.0, 1.2),
                (12.5, 5.0, 1.0), (7.0, 7.6, 0.6), (4.7, 7.6, 0.25), (4.7, 4.4, 0.25), (10.3, 4.4, 0.2)]
        prof = S.fillet_closed([(r, y) for r, y, _ in poly], [c for _, _, c in poly], 6)
        cup = S.lathe_closed(prof, Axis.Y)
        rotor = cup
        depth = ro.get('recess_depth', 1.0)
        for sgn in (1.0, -1.0):
            # path in the X-Y plane (radial, axial); sections across: width along Z (tangential), thickness radial
            # the arm leaves the cup's back rim radially (a flange behind the skirt's rearmost reach), turns
            # forwards on a ~4 mm radius and runs out to the hinge boss outside the skirt and the lips
            ya = b0 + 1.9
            pts, tans = S.path_frames([(sgn * (cr - 1.6), ya, 0.0), (sgn * (cr + 1.6), ya, 0.0),
                                       (sgn * (ar - 0.9), ya + 1.4, 0.0), (sgn * ar, ya + 4.2, 0.0),
                                       (sgn * ar, ya + 9.0, 0.0), (sgn * ar, ya + 15.0, 0.0),
                                       (sgn * ar, py - 3.0, 0.0)], 17)   # extra stations: the spline must not bow in
            W = lambda u: 11.5 - 3.4 * u + 8.0 * math.exp(-u / 0.13)
            Tk = lambda u: 3.1 + 0.7 * math.exp(-u / 0.1)
            secs = []
            for i in range(len(pts)):
                u = i / (len(pts) - 1)
                secs.append(S.rounded_rect(W(u), Tk(u), 0.75, 48))
            arm = S.loft_along(pts, tans, secs, up=(0, 0, 1))
            # the structural recess on the outer face of the axial run (moulded lightening, 1.7 mm rim)
            rp, rt, rs = [], [], []
            for i in range(len(pts)):
                u = i / (len(pts) - 1)
                t = tans[i]
                if abs(t[1]) > 0.97 and u < 0.9:
                    nrm = np.array([sgn, 0.0, 0.0])
                    rp.append(pts[i] + nrm * (Tk(u) / 2 - depth + 2.0))
                    rt.append(t)
                    rs.append(S.rounded_rect(W(u) - 3.4, 4.0, 1.0, 48))
            pocket = S.loft_along(np.array(rp), np.array(rt), rs, up=(0, 0, 1))
            arm = S.one_solid(arm - pocket)
            # hinge boss: faced seat outside, radial axis; clear of the spool's rear lip at full forward stroke
            x_in, x_out = ro.get('boss_inner', 26.2), ar + 1.9
            boss = S.lathe_closed(S.fillet_closed([(0, x_in), (5.2, x_in), (5.2, x_out), (0, x_out)],
                                                  [0, 0.6, 0.5, 0], 6), Axis.X)
            hole = Solid.make_cylinder(1.25, 4.0, Plane(origin=(x_out - 3.5, 0, 0), z_dir=(1, 0, 0)))
            boss = S.one_solid(boss - hole)
            if sgn < 0:
                boss = boss.mirror(Plane.YZ)
            boss = boss.moved(Location((0, py, 0)))
            rotor = S.one_solid(rotor.fuse(arm).fuse(boss).clean())
        # no 3D blend at the arm roots: OCC's rolling-ball fillet between the arms' B-spline lofts and the turned cup
        # failed (21 edges) and took 17 min; the arm's own loft flares into the cup instead (W(u), Tk(u) at u -> 0)
        self.report['rotor_arm_root'] = 'flare in the loft, no 3D fillet (OCC fails on B-spline/turned junctions)'
        self.points['RotorPivot'] = (0.0, 0.0, 0.0)
        self.points['BailPivot'] = (0.0, py, 0.0)
        # opening swings the wire forwards over the spool's face: a turn of -open_angle about +X
        self.points['BailAxis'] = (1.0, 0.0, 0.0)
        self.points['BailOpenSign'] = -1.0
        return rotor

    # ------------------------------------------------------------------ bail, roller (V0.3)
    def bail_parts(self):
        """The bail as separate parts on one hinge axis (X through both arm bosses): the bail arm (a plate lever with
        exact-arc outline and the roller's bridge), the roller (grooved, turning about its own axis), the wire (a
        lofted round wire from the roller's cap round the spool's foot side to the holder), the holder and the two
        pivot screws."""
        ro, bl, rl = self.s['rotor'], self.s['bail'], self.s['roller']
        py, ar = ro['pivot_y'], ro['arm_radius']
        R = self.s['spool']['lip_radius']
        rx = R + rl.get('offset', 3.9)
        ry = py + rl.get('ahead', 9.6)            # the seat (r 4.0) clears the arm's hinge boss (r 5.2) by 0.4
        rr, rlen = rl['radius'], rl['length']
        z0 = 0.6
        x0 = ar + 1.9 + 0.15                       # the boss' seat + a running gap
        th = bl.get('arm_thickness', 2.6)
        # bail arm: the lever plate
        lever = S.rounded_segs([(py - 4.6, -3.4), (py + 2.0, -5.0), (ry + 3.0, -3.8), (ry + 3.3, -0.6),
                                (ry - 1.0, 0.8), (py + 1.2, 4.8), (py - 3.9, 3.4)],
                               [3.2, 4.0, 1.6, 1.4, 3.0, 4.0, 3.2])
        plate = S.prism(lever, 'x', x0, x0 + th)
        plate, _ = S.fillet_classes(plate, [(0.6, lambda c: c.X > x0 + th - 0.05, 20.0),
                                            (0.35, lambda c: c.X < x0 + 0.05, 20.0)], "bail plate")
        # the roller's bridge from the plate in under the roller, and its lower bearing seat
        bridge = S.prism(S.rounded_segs([(ry - 3.4, -2.2), (ry + 3.4, -2.2), (ry + 3.4, 0.2), (ry - 3.4, 0.2)],
                                        [0.8, 0.8, 0.8, 0.8]), 'x', rx - 1.0, x0 + 0.6)
        seat = S.lathe_closed(S.fillet_closed([(0, -2.65), (rr + rl.get('seat_over', 0.7), -2.65), (rr + rl.get('seat_over', 0.7), z0 - 0.15), (0, z0 - 0.15)],
                                              [0, 0.5, 0.3, 0], 6), Axis.Z).moved(Location((rx, ry, 0)))
        arm = S.one_solid(plate.fuse(bridge).fuse(seat).clean())
        # the roller (turns about Z at rx, ry): flanges, a shallow V running into a flat for the line
        g = rl['groove_depth']
        roller = S.lathe_closed(S.fillet_closed(
            [(1.5, 0.0), (rr, 0.0), (rr, 0.9), (rr - g, rlen * 0.42), (rr - g, rlen * 0.58), (rr, rlen - 0.9),
             (rr, rlen), (1.5, rlen)], [0, 0.25, 0.5, 0.6, 0.6, 0.5, 0.25, 0], 6), Axis.Z).moved(
            Location((rx, ry, z0)))
        # the cap over the roller's top end (where the wire is fixed)
        zt = z0 + rlen + 0.15
        cap = S.lathe_closed(S.fillet_closed([(0, zt), (rr + 0.5, zt), (rr + 0.5, zt + 1.4), (rr - 0.4, zt + 2.6),
                                              (0, zt + 2.6)], [0, 0.3, 0.6, 0.6, 0], 6), Axis.Z).moved(
            Location((rx, ry, 0)))
        # holder on the far arm
        holder_o = S.rounded_segs([(py - 4.2, -3.0), (py + 2.0, -4.4), (py + 5.6, 1.2), (py + 4.0, 5.0),
                                   (py - 3.8, 3.2)], [3.0, 3.0, 1.6, 2.0, 3.0])
        holder = S.prism(holder_o, 'x', -(x0 + th), -x0)
        holder, _ = S.fillet_classes(holder, [(0.6, lambda c: c.X < -(x0 + th) + 0.05, 20.0),
                                              (0.35, lambda c: c.X > -x0 - 0.05, 20.0)], "bail holder")
        # the wire: from inside the cap, round the spool on the foot side (+Z), into the holder's tab
        A = bl['apex_radius']
        wp = [(rx, ry, zt + 1.2), (rx - 0.5, ry + 1.0, zt + 4.0)]
        lean = bl.get('lean', 14.0)              # the wire leans forwards: it clears the drag knob when swung open
        for t in np.linspace(0.42, math.pi - 0.42, 9):
            wp.append((A * math.cos(t), ry + 0.6 + lean * math.sin(t) ** 1.5, A * math.sin(t)))
        wp += [(-(x0 - 0.2), py + 5.0, 6.0), (-(x0 + th / 2), py + 3.4, 2.6)]
        wire = S.one_solid(S.tube_loft(wp, bl['wire_diameter'] / 2, n=30, up=(0, 1, 0)).fuse(cap).clean())
        screws = self.screw((x0 + th, py, 0), (1, 0, 0), 2.1, 1.2).fuse(self.screw((-(x0 + th), py, 0), (-1, 0, 0),
                                                                                       2.1, 1.2))
        self.points['LineExitPoint'] = (rx - rr + g, ry, z0 + rlen / 2)
        self.points['RollerAxis'] = (0.0, 0.0, 1.0)
        self.points['RollerPivot'] = (rx, ry, z0)
        return dict(BailArm=arm, Roller=roller, BailWire=wire, BailHolder=holder, BailScrews=screws)

    # ------------------------------------------------------------------ crank and knob
    def crank(self):
        """Machined crank: a nut-capped hub on the drive shaft, a folding knuckle (a cross pin in a forked joint), an
        S-curved arm lofted through lens sections (a ridge along its outer face, thinning to the end), the knob's
        axle boss; the knob an ergonomic flattened grip (lofted superellipse sections, a T-shape seen edge on) on a
        turned axle with an end cap."""
        b, ck = self.s['body'], self.s['crank']
        cy, cz = b['crank_axis']
        half = b['width'] / 2.0
        x0 = -(self.boss_seat_x() + 3.6)       # the bearing boss' face (the side's skin + boss)
        L = ck['arm_length']
        # hub: a turned nut cap on the shaft (lathe about X, outwards = -X)
        hub = S.lathe_closed(S.fillet_closed([(0, 0.0), (6.2, 0.0), (6.2, 2.4), (5.4, 3.2), (5.4, 6.6), (4.2, 7.6),
                                              (0, 7.6)], [0, 0.3, 0.4, 0.3, 0.6, 0.6, 0], 6), Axis.X)
        hub = hub.mirror(Plane.YZ).moved(Location((x0 - 0.3, cy, cz)))
        # knuckle: a cross pin (axis along Y) just outside the hub, in a forked joint
        xk = x0 - 4.4
        zk = cz + 8.2
        knuckle = Solid.make_cylinder(3.3, 9.6, Plane(origin=(xk, cy - 4.8, zk), z_dir=(0, 1, 0)))
        kn, _ = S.fillet_classes(knuckle, [(0.6, None, 20.0)], "knuckle")
        pin = S.lathe_closed(S.fillet_closed([(0, -5.4), (1.7, -5.4), (1.7, 5.4), (0, 5.4)], [0, 0.4, 0.4, 0], 6),
                             Axis.Y).moved(Location((xk, cy, zk)))
        fork_gap = Box(4.0, 3.0, 8.0).moved(Location((xk - 1.2, cy, zk + 1.5)))
        kn = S.one_solid(kn - fork_gap)
        link = S.prism(S.rounded_segs([(-4.2, cz - 2.0), (4.2, cz - 2.0), (3.6, zk), (-3.6, zk)],
                                      [1.0, 1.0, 0.8, 0.8]), 'x', x0 - 6.0, x0 - 2.2)
        link = link.moved(Location((0, cy, 0)))
        # the arm: S-curve in the crank's plane (x outwards, z along the arm), lens sections
        pts, tans = S.path_frames([(xk - 0.6, cy, zk + 2.2), (xk - 1.2, cy, zk + 0.3 * L), (xk - 4.4, cy, cz + 0.62 * L),
                                   (xk - 6.6, cy, cz + 0.9 * L), (xk - 6.8, cy, cz + L)], 11)
        secs = []
        for i in range(len(pts)):
            u = i / (len(pts) - 1)
            w = 8.6 - 3.0 * u + 1.6 * math.exp(-u / 0.08)      # across (Y)
            t = 4.4 - 1.4 * u                                   # thickness (X)
            # a lens: flat inner face, ridged outer face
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
        # knob: axle collar + flattened grip, outwards along -X from the arm's end
        kl = ck['knob_length']
        collar = S.lathe_closed(S.fillet_closed([(0, 0.0), (3.0, 0.0), (3.0, 1.6), (2.2, 2.6), (0, 2.6)],
                                                [0, 0.3, 0.4, 0.3, 0], 6), Axis.X).mirror(Plane.YZ)
        wires = []
        for i in range(9):
            u = i / 8
            xg = -(2.2 + (kl - 2.6) * u)
            # a T-paddle: a waisted neck off the collar, flaring to a broad flat blade, the outer end rounded off
            sm = lambda e0, e1, x: min(1.0, max(0.0, (x - e0) / (e1 - e0))) ** 2 * (3 - 2 * min(1.0, max(0.0, (x - e0) / (e1 - e0))))
            blade = sm(0.05, 0.55, u) * (1.0 - 0.45 * sm(0.82, 1.0, u))
            a = 2.4 + 8.6 * blade                                  # across: along the arm, the grip's width
            bb = 2.4 + 2.5 * blade                                 # thickness: a flat paddle
            a, bb = max(a, 1.2), max(bb, 1.2)
            sec = S.superellipse(a, bb, 2.4, 64)
            wires.append(S.section_on_plane(sec, (xg, 0, 0), (0, 0, 1), (-1, 0, 0)))
        grip = S.loft_wires(wires)
        capn = S.lathe_closed(S.fillet_closed([(0, kl - 0.8), (2.2, kl - 0.8), (2.2, kl + 0.4), (0, kl + 0.4)],
                                              [0, 0.3, 0.5, 0], 6), Axis.X).mirror(Plane.YZ)
        knob = S.one_solid(collar.fuse(grip).fuse(capn).clean()).moved(Location(end + Vector(-2.4, 0, 0)))
        self.points['HandlePivot'] = (0.0, cy, cz)
        self.points['KnobPivot'] = (float(end.X), float(end.Y), float(end.Z))
        self.points['CrankFoldPivot'] = (xk, cy, zk)
        return crank, knob

    # ------------------------------------------------------------------ component registry
    def components(self):
        return [("body", self.c_body), ("spool", self.c_spool), ("drag", self.c_drag), ("rotor", self.c_rotor),
                ("bail", self.c_bail), ("crank", self.c_crank)]

    def c_spool(self):
        sp = self.spool()
        return {"Spool": (sp, "SpoolPivot"), "LineClip": (self.line_clip, "SpoolPivot")}

    def c_drag(self):
        return {"DragKnob": (self.drag_knob(), "DragPivot")}

    def c_rotor(self):
        return {"Rotor": (self.rotor(), "RotorPivot")}

    def c_bail(self):
        return {k: (v, "BailPivot") for k, v in self.bail_parts().items()}

    def c_crank(self):
        crank, knob = self.crank()
        return {"Crank": (crank, "HandlePivot"), "Knob": (knob, "KnobPivot")}

    def c_body(self):
        parts = self.body_parts()
        return {k: (v, "ReelRoot") for k, v in parts.items()}

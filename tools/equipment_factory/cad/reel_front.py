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
from build123d import (Axis, Box, Cylinder, Edge, Face, GeomType, Location, Plane, Pos, Rot, Solid, Vector, Wire,
                       fillet, loft, revolve, scale, sweep)

from . import shapes as S


class FrontDragReel:
    def __init__(self, spec):
        self.s = spec
        self.parts = {}      # name -> (Solid/Part, pivot name)
        self.points = {}     # mount points (mm)

    # ------------------------------------------------------------------ gearbox housing
    def side_outline(self):
        """The housing's side profile (y, z), +z towards the foot: straight runs joined by arcs of chosen radii (an
        industrial outline: flat top, a crisp tail, a long concave sweep into the stem), lightly smoothed so the
        curvature has no steps where a line meets an arc (close to G2)."""
        b = self.s['body']
        R = self.s['spool']['lip_radius']
        top = -R * b.get('top_reach', 1.04)          # the housing reaches the spool lip's height (away from the foot)
        # (y, z, corner radius)
        corners = [
            (0.8, top, 5.0),            # top front, behind the rotor's back plate
            (-27.0, top - 0.8, 16.0),   # the top edge rises a little towards the tail
            (-44.5, top + 3.0, 2.6),    # the tail: a crisp point at the top rear
            (-37.5, 1.0, 9.0),          # the rear edge falls forward
            (-30.0, 11.0, 9.0),         # sweep down to the stem
            (-21.0, 19.5, 6.0),         # the stem's root, rear (the stem's loft carries on from here)
            (-6.0, 20.5, 6.0),          # the stem's root, front
            (1.2, 13.0, 8.0),           # lower front corner
        ]
        poly = [(y, z) for y, z, _ in corners]
        radii = [r for _, _, r in corners]
        # closed fillet: repeat the ends so every corner gets its arc
        ext = [poly[-1]] + poly + [poly[0]]
        pts = S.fillet_profile(ext, [0] + radii + [0], 10)[1:-1] if False else None
        pts = S.fillet_profile(ext, [0] + radii + [0], 10)
        P = S.resample_closed(np.array(pts[1:-1] if np.allclose(pts[0], ext[0]) else pts), 400)
        P = S.smooth_closed(P, 3, 2)
        return S.resample_closed(P, 120)

    def housing_section(self, d, side):
        """The housing's outline offset in by d at a side station (side 0 = the middle plane, 1 = at the flats).
        Towards the side flats the top (away from the foot) rolls in further than the bottom, so the housing seen
        from the front is a tapered shield, not a box."""
        b = self.s['body']
        P = self.side_outline()
        taper = b.get('top_taper', 3.2)

        def dfun(y, z):
            top = np.clip((-z - 2.0) / 20.0, 0.0, 1.0)      # 0 at the axis, 1 at the top edge
            stem = np.clip((z - 14.0) / 10.0, 0.0, 1.0)      # into the stem's base the sides roll in too
            return d + side * (taper * top ** 1.5 + 1.2 * stem)
        if d == 0 and side == 0:
            return P
        return S.erode_outline(P, dfun)

    def housing(self):
        b = self.s['body']
        half = b['width'] / 2.0
        # sections across X: full outline in the middle, rolled in towards the flats where the covers sit
        prof = [(-half, b['flat_inset'], 1.0), (-half + 1.2, 1.6, 0.8), (-half + 3.5, 0.45, 0.45), (0.0, 0.0, 0.0),
                (half - 3.5, 0.45, 0.45), (half - 1.2, 1.6, 0.8), (half, b['flat_inset'], 1.0)]
        wires = [S.section_yz(self.housing_section(d, sd), x) for x, d, sd in prof]
        return S.loft_wires(wires)

    def collar(self):
        """The round shoulder the rotor turns on and the nose that carries it (lathe about Y)."""
        cr = self.s['body']['collar_radius']
        prof = [(0.0, -6.0), (cr + 1.2, -6.0), (cr + 1.0, -3.0), (cr, -1.4), (cr - 1.6, -0.6), (9.8, -0.4),
                (9.6, 3.2), (8.4, 4.0), (0.0, 4.0)]
        prof = S.fillet_profile(prof, [0, 0, 2.0, 0.8, 0.6, 0.4, 0.6, 0.4, 0], 6)
        return S.lathe(prof, Axis.Y)

    def stem_spine(self, n=8):
        """Sections of the stem from smooth functions of u (0 in the housing, 1 in the foot), so the loft has no
        waves: the spine is a quadratic Bezier leaning forward to the foot; the section is a slim airfoil (rounded
        front, finer back) that flares at both roots with exponential blends."""
        st = self.s['stem']
        H, fy = st['foot_z'], st['foot_y']
        z0, z1 = 8.0, H + 1.2
        y0, y1 = -15.5, fy
        yc = -9.5                     # the Bezier's middle control pulls the spine back: a gentle S into the foot
        out = []
        for i in range(n):
            u = i / (n - 1)
            u = u ** 0.85             # more sections near the housing, where it flares most
            z = z0 + (z1 - z0) * u
            y = (1 - u) ** 2 * y0 + 2 * u * (1 - u) * yc + u ** 2 * y1
            top = math.exp(-u / 0.16)
            bot = math.exp(-(1 - u) / 0.09)
            ax = 3.7 + 7.0 * top + 1.6 * bot
            ay = 6.9 + 7.0 * top + 13.0 * bot
            out.append((z, y, ax, ay, 1.1 - 0.1 * top - 0.1 * bot))
        return out

    def stem(self):
        wires = []
        for z, cy, ax, ay, fr in self.stem_spine():
            sec = S.superellipse(ax, ay, 2.3, 48, front=fr)
            wires.append(S.section_xy(sec, z, (0.0, cy)))
        return S.loft_wires(wires)

    def foot(self):
        """The reel foot: a lens-shaped plan (one B-spline edge) cut by the seat (a cylinder concave to the rod),
        the parallel underside and a long-radius cylinder that thins it towards both tips; then the seat and
        underside edges are rounded. Few, clean faces, so OCC's fillets hold."""
        st = self.s['stem']
        L, W, T = st['foot_length'], st['foot_width'], st['foot_thickness']
        H, fy = st['foot_z'], st['foot_y']
        r = st['seat_radius']
        zc = H + T + r                       # the rod's axis
        plan = []
        for i in range(64):
            a = 2 * math.pi * i / 64
            c, s_ = math.cos(a), math.sin(a)
            # a superellipse lens: long along Y, pointed-round tips
            plan.append((W / 2 * math.copysign(abs(c) ** 0.8, c), fy + L / 2 * math.copysign(abs(s_) ** 1.15, s_)))
        prism = Solid.extrude(Face(S.section_xy(np.array(plan), H - 8.0)), Vector(0, 0, 16.0))
        axis_pl = Plane(origin=(0, fy - L, zc), z_dir=(0, 1, 0))
        seat = Solid.make_cylinder(r, 2 * L, axis_pl)
        under = Solid.make_cylinder(r + T, 2 * L, axis_pl)
        rb = (L / 2) ** 2 / (2 * T * 0.5)    # the underside rises by half the thickness at the tips
        thin = Solid.make_cylinder(rb, 4 * W, Plane(origin=(-2 * W, fy, H + rb), z_dir=(1, 0, 0)))
        foot = ((prism & under) - seat) & thin
        foot, _, _ = S.fillet_each(foot, list(foot.edges().filter_by(GeomType.LINE, reverse=True)), 0.9, "foot")
        return foot

    @staticmethod
    def _crescent(w, t, r, zc, N=40):
        """A band's cross-section: the seat arc (radius r about the rod at z = zc) on top, the parallel arc below,
        half-round ends. Points in a fixed order and count, so loft sections stay in phase."""
        pts = []
        q = N // 4
        a_max = math.asin(min(0.95, w / r))
        for k in range(q + 1):              # seat, from -x to +x
            a = -a_max + 2 * a_max * k / q
            pts.append((r * math.sin(a), zc - r * math.cos(a)))
        ex, ez = (r + t / 2) * math.sin(a_max), zc - (r + t / 2) * math.cos(a_max)
        for k in range(1, q):               # +x end, half round
            ang = math.pi * k / q
            nx, nz = math.sin(a_max), -math.cos(a_max)
            # rotate from the seat side (towards the rod) to the underside about the end's centre
            tx, tz = math.cos(a_max), math.sin(a_max)
            pts.append((ex + (t / 2) * (-nx * math.cos(ang) + tx * math.sin(ang)),
                        ez + (t / 2) * (-nz * math.cos(ang) + tz * math.sin(ang))))
        for k in range(q + 1):              # underside, from +x to -x
            a = a_max - 2 * a_max * k / q
            pts.append(((r + t) * math.sin(a), zc - (r + t) * math.cos(a)))
        ex = -ex
        for k in range(1, q):               # -x end
            ang = math.pi * k / q
            nx, nz = -math.sin(a_max), -math.cos(a_max)
            tx, tz = -math.cos(a_max), math.sin(a_max)
            pts.append((ex + (t / 2) * (nx * math.cos(ang) + tx * math.sin(ang)),
                        ez + (t / 2) * (nz * math.cos(ang) + tz * math.sin(ang))))
        # even spacing from the seat's middle: loft sections then correspond point for point
        P = S.resample_closed(np.roll(np.array(pts), -(q // 2), axis=0), 48)
        return [tuple(p) for p in P]

    def side_covers(self):
        """Domed covers on both flats, each a separate solid (the parting line is real geometry)."""
        b = self.s['body']
        half = b['width'] / 2.0
        base = b['flat_inset'] + b['cover_gap']
        out = {}
        # the cover's rim follows the housing's outline (offset in by the flat's inset and the gap); the dome is made
        # by shrinking that rim towards its centroid (an offset of ~10 mm would fold over in the narrow tail)
        rim = self.housing_section(base, 1.0)
        c = rim.mean(axis=0)
        for side in (-1.0, 1.0):
            prof = [(half - 0.4, 1.0), (half + 0.6, 0.985), (half + 1.35, 0.93), (half + 1.9, 0.78)]
            wires = [S.section_yz(c + (rim - c) * k, side * x) for x, k in prof]
            out['cover_' + ('L' if side < 0 else 'R')] = S.loft_wires(wires)
        return out

    def crank_boss(self):
        """Crank-side bearing boss (left) and the screw-in cap boss (right), lathes about X."""
        b = self.s['body']
        cy, cz = b['crank_axis']
        half = b['width'] / 2.0
        top = half + 1.9
        # crank side: the bearing housing, a flange blending out of the cover, a conical step, a bore for the shaft
        L = S.fillet_profile([(0.0, top - 1.6), (13.8, top - 1.6), (13.8, top - 0.2), (12.6, top + 0.7),
                              (9.6, top + 1.3), (9.0, top + 3.1), (8.2, top + 3.4), (4.3, top + 3.4),
                              (4.3, top + 2.5), (0.0, top + 2.5)], [0, 0, 0.8, 1.6, 1.2, 0.5, 0.4, 0.3, 0.3, 0], 6)
        left = S.lathe([(r, -a) for r, a in L], Axis.X).moved(Location((0, cy, cz)))
        # right: the screw-in cap over the drive gear's other bearing, a recessed centre
        Rr = S.fillet_profile([(0.0, top - 1.6), (11.6, top - 1.6), (11.6, top - 0.1), (10.6, top + 0.6),
                               (8.8, top + 1.0), (8.4, top + 2.4), (7.6, top + 2.8), (3.2, top + 2.8),
                               (2.6, top + 2.2), (0.0, top + 2.2)], [0, 0, 0.8, 1.4, 1.0, 0.5, 0.5, 0.3, 0.3, 0], 6)
        right = S.lathe(Rr, Axis.X).moved(Location((0, cy, cz)))
        return left, right

    def body(self):
        h = self.housing()
        c = self.collar()
        st = self.stem()
        ft = self.foot()
        body = h.fuse(c).fuse(st).fuse(ft).clean()
        return body, dict(housing=h, collar=c, stem=st, foot=ft)

    # ------------------------------------------------------------------ spool (empty: no line in the model)
    def spool_stations(self):
        """Axial stations (y, mm, at mid-stroke) shared by the spool, the rotor's arms, the bail and the winding."""
        sp = self.s['spool']
        y_rl = sp['skirt_y'] + 5.0                       # rear lip's back face
        y_w0 = y_rl + 1.6                                # winding space starts (front face of the rear lip)
        y_w1 = y_w0 + sp['winding_width']                # winding space ends (back face of the front lip)
        y_fr = y_w1 + 2.8                                # front face (the front lip is a thick rounded ring)
        return dict(y_sk0=y_rl - sp['skirt_length'], y_rl=y_rl, y_w0=y_w0, y_w1=y_w1, y_fr=y_fr)

    def spool(self):
        sp = self.s['spool']
        st = self.spool_stations()
        y_sk0, y_rl, y_w0, y_w1, y_fr = (st[k] for k in ('y_sk0', 'y_rl', 'y_w0', 'y_w1', 'y_fr'))
        R, Rr, core, tap = sp['lip_radius'], sp['rear_lip_radius'], sp['core_radius'], sp['winding_taper']
        sk, wall = sp['skirt_radius'], sp['skirt_wall']
        # (r, y, corner radius): outside from the skirt's rear edge to the front face, then the inside back
        poly = [
            (sk - wall, y_sk0, 0.3), (sk, y_sk0, 0.3),
            (sk, y_rl - 2.2, 1.6),                # skirt shoulder
            (Rr + 0.25, y_rl, 0.6),               # into the rear lip
            (Rr, y_rl + 0.8, 0.7),                # rear lip crown
            (Rr - 0.55, y_w0, 0.35),              # rear lip, front edge
            (core + 2.4, y_w0 + 0.35, 1.2),       # lip flank down to the core
            (core, y_w0 + 1.3, 1.6),
            (core - tap, y_w1 - 1.3, 1.6),        # the metal core: bare, the winding space over it
            (core + 2.2, y_w1 - 0.35, 1.2),       # front lip flank
            (R - 0.6, y_w1, 0.4),
            (R, y_w1 + 1.3, 1.25),                # front lip crown (line slides off here: a full round)
            (R - 0.9, y_fr, 0.9),
            (R - 3.0, y_fr + 0.35, 1.0),          # front face
            (14.6, y_fr + 0.9, 1.4),              # a shallow dish towards the drag knob
            (13.2, y_fr + 0.1, 0.4),              # recess the knob's skirt sits in
            (6.2, y_fr + 0.1, 0.4),
            (4.3, y_fr + 1.0, 0.3),               # hub boss round the spool shaft
            (4.3, y_fr - 4.2, 0.3),               # bore
            (core - 1.3, y_fr - 4.2, 1.0),        # front bulkhead's back face
            (core - 1.3, y_rl + 1.0, 1.0),        # inside of the core, open to the rear
            (sk - wall, y_rl - 1.0, 1.0),         # under the rear lip, into the skirt
        ]
        prof = S.fillet_closed([(r, y) for r, y, _ in poly], [c for _, _, c in poly], 8)
        body = S.lathe_closed(prof, Axis.Y)
        # lightening holes through the skirt (a ring of round holes, like a machined spool; 12 x r1.7)
        n, hr = sp.get('skirt_holes', 12), sp.get('skirt_hole_radius', 1.7)
        yh = (y_sk0 + y_rl) / 2 - 0.8
        for i in range(n):
            a = 2 * math.pi * (i + 0.5) / n
            d = Vector(math.cos(a), 0, math.sin(a))
            cyl = Solid.make_cylinder(hr, 4.0, Plane(origin=(d * (sk - 2.5)) + Vector(0, yh, 0), z_dir=d))
            body = body - cyl
        self.points['SpoolPivot'] = (0.0, 0.0, 0.0)
        self.points['DragPivot'] = (0.0, y_fr, 0.0)
        # WindingWidth = the run the turns can lie on (between the lips' flanks), not the gap between the lips
        self.winding = dict(CoreRadius=core, MaxWindingRadius=round(R - sp['front_lip_clearance'], 3),
                            WindingWidth=round((y_w1 - 1.3) - (y_w0 + 1.3), 3), WindingStartY=round(y_w0 + 1.3, 3),
                            WindingEndY=round(y_w1 - 1.3, 3), WindingTaper=tap,
                            FrontLipClearance=sp['front_lip_clearance'], RearLipClearance=sp['rear_lip_clearance'],
                            RearLipRadius=Rr, FrontLipRadius=R)
        return body

    def drag_knob(self):
        dk = self.s['drag_knob']
        st = self.spool_stations()
        y0 = st['y_fr'] + 0.15
        R, h = dk['radius'], dk['height']
        poly = [(0.0, y0 - 1.0, 0), (12.9, y0 - 1.0, 0.2), (12.9, y0 + 1.2, 0.4), (R + 0.2, y0 + 2.4, 0.8),
                (R, y0 + h - 3.0, 2.2), (R - 2.2, y0 + h - 0.6, 1.6), (6.5, y0 + h, 1.0), (3.0, y0 + h - 0.6, 0.6),
                (0.0, y0 + h - 0.6, 0)]
        prof = S.fillet_closed([(r, y) for r, y, _ in poly], [c for _, _, c in poly], 8)
        prof = [(max(0.0, r), y) for r, y in prof]
        knob = S.lathe_closed(prof, Axis.Y)
        # finger grip: rounded flutes round the side (a ring of cylinders along the axis)
        n = dk['ribs']
        for i in range(n):
            a = 2 * math.pi * i / n
            c = Vector(math.cos(a), 0, math.sin(a)) * (R + 0.75)
            fl = Solid.make_cylinder(1.25, h - 4.5, Plane(origin=c + Vector(0, y0 + 2.6, 0), z_dir=(0, 1, 0)))
            knob = knob - fl
        return knob

    # ------------------------------------------------------------------ rotor
    def rotor(self):
        ro = self.s['rotor']
        cr, wall, L = ro['cup_radius'], ro['wall'], ro['cup_length']
        poly = [(10.3, 0.4, 0.3), (21.0, 0.4, 0.6), (cr, 4.2, 3.6), (cr, L, 0.4), (cr - wall, L, 0.4),
                (cr - wall, 5.0, 1.6), (12.5, 5.0, 1.2), (7.0, 7.6, 0.8), (4.7, 7.6, 0.3), (4.7, 4.4, 0.3),
                (10.3, 4.4, 0.3)]
        prof = S.fillet_closed([(r, y) for r, y, _ in poly], [c for _, _, c in poly], 8)
        cup = S.lathe_closed(prof, Axis.Y)
        py, ar = ro['pivot_y'], ro['arm_radius']
        arms = []
        for sgn in (1.0, -1.0):
            pts, tans = S.bezier((sgn * (cr - 2.2), 0.0, 2.6), (sgn * (ar + 2.8), 0.0, 11.0),
                                 (sgn * (ar + 0.4), 0.0, py), 9)
            # Bezier above is (x, z, y): reorder to (x, y, z)
            pts = pts[:, [0, 2, 1]]
            tans = tans[:, [0, 2, 1]]
            secs = []
            for i in range(len(pts)):
                u = i / (len(pts) - 1)
                w = 14.5 - 6.0 * u ** 0.8 + 7.0 * math.exp(-u / 0.14)          # across (z), flares at the cup
                t = 4.6 - 1.4 * u + 2.0 * math.exp(-u / 0.12)                   # radial thickness
                secs.append(S.rounded_rect(w, t, min(t / 2 - 0.05, 1.4), 48))
            arm = S.loft_along(pts, tans, secs, up=(0, 0, 1))
            # the pivot boss the bail arm turns on (axis radial)
            boss = S.lathe_closed(S.fillet_closed([(0, -3.2), (5.2, -3.2), (5.2, 2.2), (0, 2.2)],
                                                  [0, 0.9, 0.9, 0], 6), Axis.X)
            if sgn < 0:
                boss = boss.mirror(Plane.YZ)
            boss = boss.moved(Location((sgn * ar, py, 0)))
            arms.append(arm.fuse(boss))
        rotor = cup
        for a in arms:
            rotor = rotor.fuse(a)
        rotor = rotor.clean()
        self.points['RotorPivot'] = (0.0, 0.0, 0.0)
        self.points['BailPivot'] = (ar, py, 0.0)
        return rotor

    # ------------------------------------------------------------------ bail, roller
    def bail(self):
        ro, bl, rl = self.s['rotor'], self.s['bail'], self.s['roller']
        py, ar = ro['pivot_y'], ro['arm_radius']
        R = self.s['spool']['lip_radius']
        rx = R + 3.9                         # roller axis' distance from the spool axis
        ry = py + 3.2
        rr, rlen = rl['radius'], rl['length']
        # the roller turns about an axis along Z (the wire's tangent at the roller)
        roller = S.lathe_closed(S.fillet_closed(
            [(2.0, 0.0), (rr, 0.0), (rr, rlen * 0.3), (rr - rl['groove_depth'], rlen / 2), (rr, rlen * 0.7),
             (rr, rlen), (2.0, rlen)], [0, 0.4, 0.8, 1.2, 0.8, 0.4, 0], 6), Axis.Z).moved(Location((rx, ry, 0.6)))
        # roller housing: an arm from the pivot boss forward to the roller's lower end, and a cap at the top end
        pts, tans = S.bezier((ar + 2.2, py, -1.2), (ar + 2.6, py + 2.0, -1.0), (rx + 0.6, ry, -0.7), 5)
        secs = [S.rounded_rect(9.0 - 2.0 * i / 4, 2.6, 1.0, 40) for i in range(5)]
        housing = S.loft_along(pts, tans, secs, up=(0, 1, 0))
        under = Solid.make_cylinder(rr + 0.6, 1.4, Plane(origin=(rx, ry, -1.0), z_dir=(0, 0, 1)))
        cap = S.lathe_closed(S.fillet_closed([(0, 0), (rr + 0.4, 0), (rr + 0.4, 1.6), (rr - 0.6, 2.6), (0, 2.6)],
                                             [0, 0.3, 0.6, 0.5, 0], 6), Axis.Z).moved(Location((rx, ry, rlen + 0.6)))
        # the wire: from the cap round the spool's foot side to the other arm's bail arm
        A = bl['apex_radius']
        wp = [(rx - 0.4, ry, rlen + 2.4), (rx - 1.5, ry + 1.6, rlen + 6.0)]
        for th in np.linspace(0.45, math.pi - 0.18, 9):
            wp.append((A * math.cos(th), py + 3.0 + 3.6 * math.sin(th), A * math.sin(th)))
        wp.append((-(ar + 2.2), py + 1.2, 1.8))
        wire = S.tube(wp, bl['wire_diameter'] / 2)
        # the other bail arm: a short lever on the far pivot boss holding the wire's end
        pts2, tans2 = S.bezier((-(ar + 2.2), py, 0.0), (-(ar + 2.6), py + 0.8, 1.2), (-(ar + 2.2), py + 1.2, 2.4), 4)
        secs2 = [S.rounded_rect(8.0 - 1.5 * i / 3, 2.6, 1.0, 40) for i in range(4)]
        lever = S.loft_along(pts2, tans2, secs2, up=(0, 1, 0))
        bail = housing.fuse(under).fuse(cap).fuse(wire).fuse(lever).clean()
        self.points['LineExitPoint'] = (rx - rr, ry, 0.6 + rlen / 2)
        self.points['RollerAxis'] = (0.0, 0.0, 1.0)
        return bail, roller

    # ------------------------------------------------------------------ crank and knob
    def crank(self):
        b, ck = self.s['body'], self.s['crank']
        cy, cz = b['crank_axis']
        half = b['width'] / 2.0
        x0 = -(half + 1.9 + 3.4)              # the bearing boss' face
        L = ck['arm_length']
        hub = S.lathe_closed(S.fillet_closed([(0, 0.0), (6.4, 0.0), (6.4, 3.0), (5.0, 6.8), (0, 6.8)],
                                             [0, 0.6, 1.5, 1.2, 0], 6), Axis.X)
        hub = hub.mirror(Plane.YZ).moved(Location((x0 - 0.3, cy, cz)))
        # the arm, in the crank's own plane (x outward, r along the arm): drawn with the arm pointing along +Z
        # (towards the foot) and turned to the pose angle by the pivot
        pts, tans = S.bezier((x0 - 4.0, 0.0, 0.0), (x0 - 4.0, 0.0, L * 0.55), (x0 - 10.0, 0.0, L), 9)
        pts[:, 1] += cy
        pts[:, 2] += cz
        secs = []
        for i in range(len(pts)):
            u = i / (len(pts) - 1)
            secs.append(S.rounded_rect(9.0 - 3.2 * u + 3.0 * math.exp(-u / 0.1), 4.4 - 1.2 * u, 1.6, 48))
        arm = S.loft_along(pts, tans, secs, up=(0, 1, 0))
        end = Vector(*pts[-1])
        ebs = S.lathe_closed(S.fillet_closed([(0, -2.6), (4.2, -2.6), (4.2, 2.6), (0, 2.6)], [0, 1.2, 1.2, 0], 6),
                             Axis.X).moved(Location(end))
        crank = hub.fuse(arm).fuse(ebs).clean()
        # the knob: a barrel along the axle (outward, -X), slim neck at the arm, full in the middle, domed end
        kl = ck['knob_length']
        kp = [(0, 0.0), (2.2, 0.0), (3.0, 2.0), (6.4, 6.0), (8.6, 13.0), (8.9, 19.0), (8.2, 25.5), (6.0, kl - 1.0),
              (3.0, kl), (0, kl)]
        knob = S.lathe_closed(S.fillet_closed(kp, [0, 0.4, 1.6, 4.0, 6.0, 6.0, 4.0, 2.6, 1.2, 0], 8), Axis.X)
        knob = knob.mirror(Plane.YZ).moved(Location(end + Vector(-2.8, 0, 0)))
        self.points['HandlePivot'] = (0.0, cy, cz)
        self.points['KnobPivot'] = (float(end.X), float(end.Y), float(end.Z))
        return crank, knob

    # ------------------------------------------------------------------ component registry
    def components(self):
        return [("body", self.c_body), ("spool", self.c_spool), ("drag", self.c_drag), ("rotor", self.c_rotor),
                ("bail", self.c_bail), ("crank", self.c_crank)]

    def c_spool(self):
        return {"Spool": (self.spool(), "SpoolPivot")}

    def c_drag(self):
        return {"DragKnob": (self.drag_knob(), "DragPivot")}

    def c_rotor(self):
        return {"Rotor": (self.rotor(), "RotorPivot")}

    def c_bail(self):
        bail, roller = self.bail()
        return {"Bail": (bail, "BailPivot"), "Roller": (roller, "BailPivot")}

    def c_crank(self):
        crank, knob = self.crank()
        return {"Crank": (crank, "HandlePivot"), "Knob": (knob, "KnobPivot")}

    def c_body(self):
        body, _ = self.body()
        covers = self.side_covers()
        bl, br = self.crank_boss()
        out = {"Body": (body, "ReelRoot")}
        out["CoverL"] = (covers['cover_L'].fuse(bl).clean(), "ReelRoot")
        out["CoverR"] = (covers['cover_R'].fuse(br).clean(), "ReelRoot")
        return out

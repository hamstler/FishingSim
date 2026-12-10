"""Low-profile baitcasting reel as B-rep solids (build123d / OpenCASCADE). Catalogue family BC_LP.

Frame (mm): spool axis = X (crank on -X: the left-hand model, the angler cranks with the left hand as with every reel
in the game), the line leaves forwards (+Y) through the level wind, +Z towards the foot (the rod lies under the reel).
Origin = the spool's centre.

Architecture (a real low profile, not a scaled spinning reel):
  Frame        two cast side frames on one side outline (teardrop: narrow nose round the level wind, a flat top over
               the spool, the rear swelling round the drive gear), joined by the level-wind tube, a rear cross bar
               and a bottom bridge that carries the stem and the foot; bored for the spool's shaft
  CoverPalm    the palming side cover (+X): a dome lofted through inset outlines, a recessed seat for the brake dial
  CoverCrank   the crank side cover (-X): a dome with the drive gear's stepped housing (turned) round the crank axis
  Spool        turned: flanges with crowned rims, a bare core, drilled side walls, the shaft
  LevelWindBar the worm's cover tube slot (part of the frame) / LineGuide: the carriage sleeve, post and oval eye
  ThumbBar     the clutch bar behind and over the spool (a lofted curved plate), on its own pivot
  StarDrag     a star wheel on the crank axis; Crank: a double handle (lofted arm) and two knobs
  BrakeDial, CastControl, Screws
Sizes: spool diameter and width are the catalogue's (P, Shimano JP); everything else is (S) proportioned from them
or (W) the generator's own design: listed in the spec's dimension_status."""
import math

import numpy as np
from build123d import Axis, Location, Plane, Solid, Vector

from . import shapes as S
from . import reel_common as C


class LowProfileReel:
    def __init__(self, spec):
        self.s = spec
        g = spec['geometry']
        self.R = spec['real']['spool_diameter_mm'] / 2.0
        self.W = spec['real']['spool_width_mm']
        self.g = g
        self.x_in = self.W / 2.0 + g.get('flange_gap', 1.0)
        self.x_f = self.x_in + g.get('frame_thickness', 3.0)
        self.points = {}
        self.report = {}
        self.scale = 1.0

    # ------------------------------------------------------------------ outline
    def outline(self, grow=0.0):
        """Side outline (y, z) round the spool (R) from the spec's control points in spool radii."""
        R = self.R
        ctrl = [(u * R, v * R) for u, v in self.g['outline']]
        P = C.smooth_outline(ctrl)
        return S.offset_closed(P, -grow) if grow else P

    # ------------------------------------------------------------------ frame
    def frame(self):
        g, R = self.g, self.R
        P = self.outline(-g.get('frame_inset', 1.4))
        right = C.slab(P, self.x_in, self.x_f)
        left = C.slab(P, -self.x_f, -self.x_in)
        frame = right.fuse(left)
        # level-wind tube (the worm's housing): a tube between the frames, slotted along its top-front
        ly, lz = g['levelwind'][0] * R, g['levelwind'][1] * R
        tr = g.get('lw_radius', 4.2)
        tube = Solid.make_cylinder(tr, 2 * self.x_f, Plane(origin=(-self.x_f, ly, lz), z_dir=(1, 0, 0)))
        bore = Solid.make_cylinder(tr - 1.2, 2 * self.x_f + 2, Plane(origin=(-self.x_f - 1, ly, lz), z_dir=(1, 0, 0)))
        slot = S.prism(S.rounded_segs([(-self.x_in + 1.0, -1.3), (self.x_in - 1.0, -1.3), (self.x_in - 1.0, 1.3),
                                       (-self.x_in + 1.0, 1.3)], [1.2, 1.2, 1.2, 1.2]), 'z', lz - tr - 1, lz)
        slot = slot.moved(Location((0, ly, 0)))
        tube = S.one_solid((tube - bore) - slot)
        frame = frame.fuse(tube)
        # rear cross bar behind the spool
        ry, rz = g['rear_bar'][0] * R, g['rear_bar'][1] * R
        frame = frame.fuse(Solid.make_cylinder(g.get('rear_bar_radius', 3.2), 2 * self.x_in + 2,
                                               Plane(origin=(-self.x_in - 1, ry, rz), z_dir=(1, 0, 0))))
        # the bottom bridge under the spool (foot side), the stem and the foot
        b0, b1 = g['bridge_y'][0] * R, g['bridge_y'][1] * R
        bz = R + g.get('bridge_gap', 1.6)
        bt = g.get('bridge_thickness', 3.4)
        bridge = S.prism(S.rounded_segs([(b0, bz), (b1, bz), (b1, bz + bt), (b0, bz + bt)], [1.2, 1.2, 1.2, 1.2]),
                         'x', -self.x_in - 1, self.x_in + 1)
        frame = frame.fuse(bridge)
        st = self.stem_foot(bz + bt)
        frame = S.one_solid(frame.fuse(st).clean())
        # the spool shaft's bores through both frames
        for sg in (1, -1):
            frame = S.one_solid(frame - Solid.make_cylinder(2.5, 4.0, Plane(origin=(sg * (self.x_in - 0.5), 0, 0),
                                                                            z_dir=(sg, 0, 0))))
        frame, rep = S.fillet_classes(frame, [(0.6, lambda c: abs(abs(c.X) - self.x_f) < 0.05, 25.0)],
                                      "frame outer edges")
        self.report['frame_fillets'] = rep
        self.points['ReelRoot'] = (0.0, 0.0, 0.0)
        return frame

    def stem_foot(self, z0):
        g, R = self.g, self.R
        fz = g['foot_z']
        fl, fw, ft = g.get('foot_length', 50.0), g.get('foot_width', 9.0), g.get('foot_thickness', 2.6)
        fy = g.get('foot_y', -0.2) * R
        wires = []
        for k, (z, w, l) in enumerate([(z0 - 0.8, 11.0, 0.95 * (g['bridge_y'][1] - g['bridge_y'][0]) * R),
                                       ((z0 + fz) / 2, 8.4, 22.0), (fz + 0.4, fw - 0.4, fl * 0.55)]):
            sec = S.rounded_rect(w, l, min(w, l) * 0.45, 64)
            wires.append(S.section_on_plane(sec, (0, fy + (g['bridge_y'][0] + g['bridge_y'][1]) / 2 * R * (1 - k / 2)
                                                  , z), (1, 0, 0), (0, 0, 1)))
        stem = S.one_solid(S.loft_wires(wires))
        foot = S.prism(S.rounded_segs([(-fw / 2, fy - fl / 2), (fw / 2, fy - fl / 2), (fw / 2, fy + fl / 2),
                                       (-fw / 2, fy + fl / 2)], [fw / 2 - 0.3] * 4), 'z', fz, fz + ft)
        seat = Solid.make_cylinder(13.0, fl + 4, Plane(origin=(0, fy - fl / 2 - 2, fz + ft + 13.0 - 0.9),
                                                       z_dir=(0, 1, 0)))
        foot = S.one_solid(foot - seat)
        foot, _ = S.fillet_classes(foot, [(0.6, None, 20.0)], "foot")
        self.points['ReelFoot'] = (0.0, fy, fz + ft)
        return S.one_solid(stem.fuse(foot).clean())

    # ------------------------------------------------------------------ covers
    def cover(self, sign):
        g = self.g
        P = self.outline()
        x0 = sign * (self.x_f + g.get('cover_gap', 0.25))
        lay = g['dome_palm'] if sign > 0 else g['dome_crank']
        cov = C.dome(P, x0, sign, [tuple(l) for l in lay])
        return cov, x0

    def cover_palm(self):
        g, R = self.g, self.R
        cov, x0 = self.cover(1)
        # the brake dial's seat: a counterbore at the spool axis
        dx = g.get('dial_seat', 6.5)
        rd = g.get('dial_radius', 0.42) * R
        seat = Solid.make_cylinder(rd + 0.4, 20, Plane(origin=(x0 + dx, 0, 0), z_dir=(1, 0, 0)))
        cov = S.one_solid(cov - seat)
        cov, rep = S.fillet_classes(cov, [(0.4, lambda c: c.X > x0 + 1.0 and math.hypot(c.Y, c.Z) < rd + 1.0, 20.0),
                                          (0.8, lambda c: abs(c.X - x0) < 0.05, 25.0)], "palm cover")
        self.report['palm_cover_fillets'] = rep
        # dial: a turned knob with a knurled skirt and an index notch (separate part)
        dial = C.lathe_poly([(0, 0.0, 0), (rd, 0.0, 0.3), (rd, 2.6, 0.5), (rd - 0.9, 3.4, 0.6), (rd * 0.35, 3.6, 0.6),
                             (0, 3.4, 0)], Axis.X)
        dial = C.ribs_cut(dial, 'x', (0, 0, 0), rd, 24, 2.0, 0.5, 0.45, 0.2)
        notch = S.prism(S.rounded_segs([(-0.5, rd * 0.4), (0.5, rd * 0.4), (0.5, rd - 0.6), (-0.5, rd - 0.6)],
                                       [0.2] * 4), 'x', 3.0, 4.0)
        dial = S.one_solid(dial - notch).moved(Location((x0 + dx + 0.2, 0, 0)))
        self.points['BrakeDialPivot'] = (x0 + dx + 0.2, 0.0, 0.0)
        return cov, dial

    def cover_crank(self):
        g, R = self.g, self.R
        cov, x0 = self.cover(-1)
        cy, cz = g['crank_axis'][0] * R, g['crank_axis'][1] * R
        # the dome's surface over the crank axis: the gear housing grows out of it
        hit = C.ray_hit(cov, (-200.0, cy, cz), (1, 0, 0))
        xs = hit[0] if hit else x0 - 8.0
        gh = g.get('gear_housing', [[17.0, 0.0], [16.0, 2.0], [12.0, 5.5], [10.5, 7.0]])
        r0 = gh[0][0]
        prof = [(0, xs + 3.0, 0), (r0, xs + 3.0, 0.0)] + [(r, xs - d, 1.4 if i else 0.6) for i, (r, d) in enumerate(gh)]             + [(0, xs - gh[-1][1], 0)]
        house = C.lathe_poly(prof, Axis.X).moved(Location((0, cy, cz)))
        cov = S.one_solid(cov.fuse(house).clean())
        # cast control seat at the spool axis
        hit0 = C.ray_hit(cov, (-200.0, 0.0, 0.0), (1, 0, 0))
        xc = (hit0[0] if hit0 else x0 - 6.0) + 1.2
        rc = g.get('cast_radius', 0.36) * R
        cov = S.one_solid(cov - Solid.make_cylinder(rc + 0.4, 20, Plane(origin=(xc, 0, 0), z_dir=(-1, 0, 0))))
        cov, rep = S.fillet_classes(cov, [(0.8, lambda c: abs(c.X - x0) < 0.05, 25.0),
                                          (0.4, lambda c: math.hypot(c.Y, c.Z) < rc + 1.0 and c.X < x0 - 1.0, 20.0)],
                                    "crank cover")
        self.report['crank_cover_fillets'] = rep
        cast = C.lathe_poly([(0, 0.0, 0), (rc, 0.0, 0.3), (rc, -3.2, 0.6), (rc - 1.0, -4.2, 0.8), (0, -4.2, 0)],
                            Axis.X)
        cast = C.ribs_cut(cast, 'x', (0, 0, 0), rc, 18, 2.4, -3.0, 0.5, 0.2)
        cast = cast.moved(Location((xc - 0.2, 0, 0)))
        self.points['CastControlPivot'] = (xc - 0.2, 0.0, 0.0)
        self.x_gear = xs - gh[-1][1]
        self.crank_yz = (cy, cz)
        # screws round the gear housing (three, on the dome, normal to it)
        screws = None
        for ang in g.get('screw_angles', [140.0, 215.0, 290.0]):
            rs_ = gh[0][0] + 3.6
            for step in (0, 8, -8, 16, -16, 24, -24, 32, -32):      # off the cast-control knob (2 mm clear)
                a = math.radians(ang + step)
                yy, zz = cy + rs_ * math.cos(a), cz + rs_ * math.sin(a)
                if math.hypot(yy, zz) > rc + 1.6 + 2.0:
                    break
            h = C.ray_hit(cov, (-200.0, yy, zz), (1, 0, 0))
            if not h:
                continue
            cov = S.one_solid(cov - Solid.make_cylinder(2.05, 3.0, Plane(origin=(h[0] + 0.55, yy, zz),
                                                                         z_dir=(-1, 0, 0))))
            cov = S.one_solid(cov - Solid.make_cylinder(1.75, 1.2, Plane(origin=(h[0] + 0.5, yy, zz),
                                                                         z_dir=(1, 0, 0))))   # the head's stub
            sc = C.screw((h[0] + 0.55, yy, zz), (-1, 0, 0), 1.6, 0.95)
            screws = sc if screws is None else screws.fuse(sc)
        return cov, cast, screws

    # ------------------------------------------------------------------ spool
    def spool(self):
        g, R, W = self.g, self.R, self.W
        x0 = W / 2.0
        rc = g.get('core_radius', 0.7) * R
        poly = [(3.2, -x0 + 0.4, 0.3), (R - 0.7, -x0, 0.4), (R, -x0 + 0.55, 0.5), (R, -x0 + 1.25, 0.5),
                (R - 0.9, -x0 + 1.75, 0.6), (rc + 1.4, -x0 + 2.2, 1.2), (rc, -x0 + 3.4, 1.0),
                (rc, x0 - 3.4, 1.0), (rc + 1.4, x0 - 2.2, 1.2), (R - 0.9, x0 - 1.75, 0.6), (R, x0 - 1.25, 0.5),
                (R, x0 - 0.55, 0.5), (R - 0.7, x0, 0.4), (3.2, x0 - 0.4, 0.3), (3.2, x0 - 1.5, 0.3),
                (rc - 1.0, x0 - 1.8, 0.5), (rc - 1.0, -x0 + 1.8, 0.5), (3.2, -x0 + 1.5, 0.3)]
        body = C.lathe_poly(poly, Axis.X)
        shaft = C.lathe_poly([(0, -self.x_in - 2.4, 0), (1.6, -self.x_in - 2.4, 0.3), (1.6, self.x_in + 2.4, 0.3),
                              (0, self.x_in + 2.4, 0)], Axis.X)
        hub = C.lathe_poly([(1.5, -x0 + 0.2, 0), (3.4, -x0 + 0.2, 0.2), (3.4, x0 - 0.2, 0.2), (1.5, x0 - 0.2, 0)],
                           Axis.X)
        sp = S.one_solid(body.fuse(hub).fuse(shaft).clean())
        # drilled side walls (inside the core): n holes each side
        n, hr = g.get('spool_holes', 7), g.get('spool_hole_radius', 0.11) * R
        rr = (3.4 + rc - 1.0) / 2
        tools = None
        for i in range(n):
            a = 2 * math.pi * i / n
            c = Solid.make_cylinder(hr, W + 2, Plane(origin=(-x0 - 1, rr * math.cos(a), rr * math.sin(a)),
                                                    z_dir=(1, 0, 0)))
            tools = c if tools is None else tools.fuse(c)
        sp = S.one_solid(sp - tools)
        self.points['SpoolPivot'] = (0.0, 0.0, 0.0)
        self.points['SpoolAxis'] = (1.0, 0.0, 0.0)
        self.winding = dict(Axis="X", CoreRadius=round(rc, 3), MaxWindingRadius=round(R - 1.0, 3),
                            WindingWidth=round(W - 2 * 3.4, 3), WindingStartX=round(-x0 + 3.4, 3),
                            WindingEndX=round(x0 - 3.4, 3), FrontLipRadius=R, RearLipRadius=R, WindingTaper=0.0)
        return sp

    # ------------------------------------------------------------------ level wind
    def line_guide(self):
        g, R = self.g, self.R
        ly, lz = g['levelwind'][0] * R, g['levelwind'][1] * R
        tr = g.get('lw_radius', 4.2)
        L = g.get('guide_length', 9.0)
        sleeve = C.lathe_poly([(tr + 0.25, -L / 2, 0), (tr + 1.5, -L / 2, 0.5), (tr + 1.5, L / 2, 0.5),
                               (tr + 0.25, L / 2, 0)], Axis.X).moved(Location((0, ly, lz)))
        ez = lz - tr - g.get('eye_height', 4.4)
        post = S.prism(S.rounded_segs([(-2.6, ez + 1.6), (2.6, ez + 1.6), (3.2, lz - tr - 0.6), (-3.2, lz - tr - 0.6)],
                                      [0.6, 0.6, 0.4, 0.4]), 'y', ly - 1.4, ly + 1.4)
        eye = C.lathe_poly([(1.5, -1.3, 0), (2.9, -1.3, 0.5), (2.9, 1.3, 0.5), (1.5, 1.3, 0)], Axis.Y)
        eye = eye.moved(Location((0, ly, ez)))
        guide = S.one_solid(sleeve.fuse(post).fuse(eye).clean())
        guide = S.one_solid(guide - Solid.make_cylinder(1.5, 6, Plane(origin=(0, ly - 3, ez), z_dir=(0, 1, 0))))
        self.points['LineGuidePivot'] = (0.0, ly, lz)
        self.points['LineExitPoint'] = (0.0, ly, ez)
        self.points['LevelWindTravel'] = round(self.W - L, 2)
        return guide

    # ------------------------------------------------------------------ thumb bar
    def thumb_bar(self):
        g, R = self.g, self.R
        ty, tz = g['thumb_bar'][0] * R, g['thumb_bar'][1] * R
        w = self.x_in - 0.5
        pts, tans = S.path_frames([(-w, ty - 1.5, tz + 1.0), (-w * 0.5, ty + 0.6, tz - 0.2), (0, ty + 1.2, tz - 0.6),
                                   (w * 0.5, ty + 0.6, tz - 0.2), (w, ty - 1.5, tz + 1.0)], 13)
        secs = [S.superellipse(g.get('thumb_width', 9.0) / 2, 1.7, 2.6, 48) for _ in pts]
        bar = S.loft_along(pts, tans, secs, up=(0, 1, 0))
        # the end sections lean with the path: trim the ends square, 0.4 mm inside the side plates
        bar = bar & Solid.make_box(2 * (self.x_in - 0.4), 200, 200, Plane(origin=(-(self.x_in - 0.4), -100, -100)))
        self.points['ThumbBarPivot'] = (0.0, ty - 4.0, tz + 3.0)
        self.points['ThumbBarAxis'] = (1.0, 0.0, 0.0)
        return S.one_solid(bar)

    # ------------------------------------------------------------------ star drag, crank
    def star_and_crank(self):
        g, R = self.g, self.R
        cy, cz = self.crank_yz
        xg = self.x_gear
        sr = g.get('star_radius', 13.0)
        sx0, sx1 = xg - 0.4, xg - 0.4 - g.get('star_thickness', 3.4)
        star = S.prism(C.star_outline(sr, sr * 0.62, g.get('star_arms', 5)), 'x', sx0, sx1)
        star = star.moved(Location((0, cy, cz)))
        star = S.one_solid(star - Solid.make_cylinder(3.6, 10, Plane(origin=(sx0 + 1, cy, cz), z_dir=(-1, 0, 0))))
        star, _ = S.fillet_classes(star, [(0.5, None, 25.0)], "star")
        # crank: hub nut, a double arm lofted through lens sections, knob bosses
        hx0 = sx1 - 0.6
        hub = C.lathe_poly([(0, hx0, 0), (5.6, hx0, 0.3), (5.6, hx0 - 3.0, 0.6), (4.4, hx0 - 6.2, 0.8),
                            (0, hx0 - 6.2, 0)], Axis.X).moved(Location((0, cy, cz)))
        span = g.get('handle_span', 84.0) / 2
        ang = math.radians(g.get('handle_angle', 70.0))
        d = np.array([0.0, math.cos(ang), math.sin(ang)])
        xa = hx0 - 3.6
        c = np.array([xa, cy, cz])
        path = [c - d * span + np.array([1.6, 0, 0]), c - d * span * 0.5, c, c + d * span * 0.5,
                c + d * span + np.array([1.6, 0, 0])]
        pts, tans = S.path_frames([tuple(p) for p in path], 15)
        secs = []
        for i in range(len(pts)):
            u = abs(i / (len(pts) - 1) * 2 - 1)
            wd = 10.5 - 4.0 * u
            th = 4.2 - 1.2 * u
            secs.append(S.superellipse(th / 2, wd / 2, 2.4, 48))     # local x = up = the crank axis: thickness
        arm = S.loft_along(pts, tans, secs, up=(1, 0, 0))
        crank = S.one_solid(hub.fuse(arm).clean())
        knobs = None
        kl = g.get('knob_length', 22.0)
        for sg in (-1, 1):
            e = c + d * span * sg + np.array([1.6, 0, 0])
            boss = Solid.make_cylinder(3.2, 2.2, Plane(origin=tuple(e - np.array([1.6, 0, 0])),
                                                        z_dir=(-1, 0, 0)))
            crank = S.one_solid(crank.fuse(boss).clean())
            wires = []
            for k in range(9):
                u = k / 8
                xg_ = e[0] - 4.1 - (kl - 1.0) * u
                bl = math.sin(math.pi * min(1.0, 0.15 + 0.85 * u)) ** 0.6
                a_ = 3.0 + 5.6 * bl if u > 0.05 else 3.0
                b_ = 3.0 + 3.0 * bl if u > 0.05 else 3.0
                a_, b_ = max(a_, 1.0), max(b_, 1.0)
                wires.append(S.section_on_plane(S.superellipse(a_, b_, 2.2, 64), (xg_, e[1], e[2]),
                                                tuple(d), (-1, 0, 0)))
            kn = S.one_solid(S.loft_wires(wires))
            collar = C.lathe_poly([(0, e[0] - 4.1, 0), (2.8, e[0] - 4.1, 0.3), (2.8, e[0] - 6.2, 0.3),
                                   (0, e[0] - 6.2, 0)], Axis.X).moved(Location((0, e[1], e[2])))
            kn = S.one_solid(kn.fuse(collar).clean())
            knobs = kn if knobs is None else knobs.fuse(kn)
        self.points['HandlePivot'] = (0.0, cy, cz)
        self.points['StarPivot'] = (sx0, cy, cz)
        self.points['HandleAxis'] = (-1.0, 0.0, 0.0)
        return star, crank, knobs

    # ------------------------------------------------------------------ components
    def components(self):
        return [("frame", self.c_frame), ("covers", self.c_covers), ("spool", self.c_spool),
                ("levelwind", self.c_levelwind), ("thumb", self.c_thumb), ("crank", self.c_crank)]

    def c_frame(self):
        return {"Frame": (self.frame(), "ReelRoot")}

    def c_covers(self):
        palm, dial = self.cover_palm()
        crank, cast, screws = self.cover_crank()
        out = {"CoverPalm": (palm, "ReelRoot"), "BrakeDial": (dial, "BrakeDialPivot"),
               "CoverCrank": (crank, "ReelRoot"), "CastControl": (cast, "CastControlPivot")}
        if screws is not None:
            out["Screws"] = (screws, "ReelRoot")
        return out

    def c_spool(self):
        return {"Spool": (self.spool(), "SpoolPivot")}

    def c_levelwind(self):
        return {"LineGuide": (self.line_guide(), "LineGuidePivot")}

    def c_thumb(self):
        return {"ThumbBar": (self.thumb_bar(), "ThumbBarPivot")}

    def c_crank(self):
        star, crank, knobs = self.star_and_crank()
        return {"StarDrag": (star, "StarPivot"), "Crank": (crank, "HandlePivot"), "Knob": (knobs, "HandlePivot")}

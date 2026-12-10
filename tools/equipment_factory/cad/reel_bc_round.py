"""Round-profile baitcasting reel (multiplier) as B-rep solids. Catalogue family BC_ROUND (and the round catfish /
trolling bodies later).

Same frame as reel_bc_lowprofile.py (spool axis X, crank on -X, line out +Y, +Z towards the foot; origin = spool
centre) and the same spool, level wind, thumb bar, star drag, crank and foot (inherited), but the round reel's own
body, not the low profile's teardrop:
  Frame       one machined frame: two round frame plates on the spool axis joined by a cylindrical barrel that wraps
              the spool's underside and back (open on top for the thumb and in front for the level wind), the
              level-wind tube, the stem and the foot
  CoverPalm   a turned side plate (lathe about X): flat rim, a domed face with two machined rings, the brake dial's
              recess in the middle
  CoverCrank  the same turned plate with the drive gear's stepped housing (turned about the crank axis, which sits
              behind and below the spool axis inside the plate's circle) and three screws round it
Sizes: the spool's diameter and width are the catalogue's (P); the plate radius, barrel span, crank axis and handle
span are (S) proportioned to the spool; the profiles are the generator's own (W)."""
import math

from build123d import Axis, Location, Plane, Solid

from . import shapes as S
from . import reel_common as C
from .reel_bc_lowprofile import LowProfileReel


class RoundReel(LowProfileReel):
    def __init__(self, spec):
        super().__init__(spec)
        self.Rs = self.R + self.g.get('plate_margin', 6.5)

    def frame(self):
        g, R, Rs = self.g, self.R, self.Rs
        xi, xf = self.x_in, self.x_f
        plates = None
        for sg in (1, -1):
            p = Solid.make_cylinder(Rs - 0.6, xf - xi, Plane(origin=(sg * xi, 0, 0), z_dir=(sg, 0, 0)))
            p = S.one_solid(p - Solid.make_cylinder(2.5, 10, Plane(origin=(sg * (xi - 1), 0, 0), z_dir=(sg, 0, 0))))
            plates = p if plates is None else plates.fuse(p)
        # the barrel: a ring between the plates, kept only over the swept span (front-low, under, back, up behind)
        t = g.get('barrel_wall', 2.2)
        ring = C.lathe_poly([(Rs - 0.6 - t, -xi - 0.5, 0), (Rs - 0.6, -xi - 0.5, 0), (Rs - 0.6, xi + 0.5, 0),
                             (Rs - 0.6 - t, xi + 0.5, 0)], Axis.X)
        a0, a1 = (math.radians(a) for a in g.get('barrel_span', [25.0, 235.0]))
        pts = [(0.0, 0.0)]
        for k in range(25):
            a = a0 + (a1 - a0) * k / 24
            pts.append((2 * Rs * math.cos(a), 2 * Rs * math.sin(a)))     # (y, z): angle from +Y towards +Z (down)
        wedge = S.prism(S.rounded_segs(pts, [0.0] * len(pts)), 'x', -xi - 1, xi + 1)
        barrel = S.one_solid(ring & wedge)
        barrel, _ = S.fillet_classes(barrel, [(0.8, lambda c: math.hypot(c.Y, c.Z) < Rs - 0.6 - 0.2, 20.0)],
                                     "barrel ends")
        frame = plates.fuse(barrel)
        ly, lz = g['levelwind'][0] * R, g['levelwind'][1] * R
        tr = g.get('lw_radius', 4.0)
        tube = Solid.make_cylinder(tr, 2 * xf, Plane(origin=(-xf, ly, lz), z_dir=(1, 0, 0)))
        bore = Solid.make_cylinder(tr - 1.2, 2 * xf + 2, Plane(origin=(-xf - 1, ly, lz), z_dir=(1, 0, 0)))
        slot = S.prism(S.rounded_segs([(-xi + 1.0, -1.3), (xi - 1.0, -1.3), (xi - 1.0, 1.3), (-xi + 1.0, 1.3)],
                                      [1.2] * 4), 'z', lz - tr - 1, lz).moved(Location((0, ly, 0)))
        frame = frame.fuse(S.one_solid((tube - bore) - slot))
        # bridges from the plates out to the level-wind tube (the round frame's front arms)
        for sg in (1, -1):
            arm = S.prism(S.rounded_segs([(Rs * 0.55, lz - tr * 0.9), (ly, lz - tr * 0.9), (ly, lz + tr * 0.9),
                                          (Rs * 0.55, lz + tr * 0.9 + 3.0)], [0, 0, 0, 0]), 'x',
                          sg * xi, sg * xf)
            frame = frame.fuse(arm)
        st = self.stem_foot(Rs - 1.0)
        frame = S.one_solid(frame.fuse(st).clean())
        frame, rep = S.fillet_classes(frame, [(0.5, lambda c: abs(abs(c.X) - xf) < 0.05, 25.0)], "frame edges")
        self.report['frame_fillets'] = rep
        self.points['ReelRoot'] = (0.0, 0.0, 0.0)
        return frame

    def cover(self, sign):
        """A turned side plate: a flat rim, a dome with two machined rings."""
        g, Rs = self.g, self.Rs
        x0 = sign * (self.x_f + g.get('cover_gap', 0.25))
        h = g.get('plate_height', 7.5)
        prof = [(0, 0.0, 0), (Rs + 0.4, 0.0, 0.3), (Rs + 0.4, 1.6, 0.6), (Rs - 0.6, 2.6, 1.0),
                (Rs * 0.82, h * 0.62, 0.3), (Rs * 0.82 - 0.5, h * 0.62 - 0.25, 0.1),
                (Rs * 0.78, h * 0.68, 0.2), (Rs * 0.55, h * 0.93, 0.3), (Rs * 0.55 - 0.4, h * 0.93 - 0.2, 0.1),
                (Rs * 0.5, h, 0.3), (0, h, 0)]
        cov = C.lathe_poly([(r, sign * a, c) for r, a, c in prof], Axis.X).moved(Location((x0, 0, 0)))
        return cov, x0

    def components(self):
        return super().components()

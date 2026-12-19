"""Spincast (closed-face) reel and its underspin variant as B-rep solids. Catalogue families SPINCAST, UNDERSPIN.

Frame (mm) as the spinning reels (cad/reel_front.py): the spool's axis +Y (forwards, towards the rod tip), +Z towards
the foot (the rod), the crank on -X (the angler's left hand, like every reel in the game). Origin = the pickup head's
pivot on the axis (its rear plane). A spincast sits on top of the rod (render with the foot down, --up +z); an
underspin hangs under it like a spinning reel (--up -z).

Architecture (a real closed-face reel, not a spinning reel with a cap):
  Body       the turned rear housing (lathe about Y): a collar the front cover screws onto, the deck the spool sits in
             front of, the rear taper; the gear boss on -X (turned about the crank axis), a cap boss on +X, the stem
             and the foot (+Z), the centre shaft. Spincast: the counterbore of the thumb button in the rear face.
             Underspin: a tongue on the stem's front that carries the trigger.
  Cover      the front cone (lathe about Y): a cylinder over the head, a superelliptic dome to a flat nose with the
             line hole; optional turned grooves (W)
  LineRing   the polished line-hole insert (a turned ring with a lip over the nose)
  Spool      fixed while reeling (it slips only under the drag): a short spool with rounded flanges behind the head
  Rotor      the pickup head: a cup whose skirt covers the spool's front flange, two pickup pins on its rim; turns
             about Y, gear ratio turns per crank turn
  Button     spincast: the thumb button in the rear face, pressed forwards along +Y (ButtonTravel)
  Trigger    underspin: a lever forked round the stem's tongue, pulled up-back about X
  StarDrag   (drag "star") a star wheel on the crank axis between the gear boss and the crank
  DragDial   (drag "dial") a knurled wheel on the +X boss, turned about the crank axis
  Crank      one arm and a knob (Knob, turning freely), turned forwards (the knob over the top towards the tip)
Sizes: the winding diameter is the catalogue's (P: retrieve per turn / gear ratio / pi, or (S) where none is given);
the spool's width and core are derived from the published line capacity (D, packing 0.85); the head, cover, body,
stem and crank are (S) proportions from free-licence photos (build/reel_refs/R078, R080) or (W) the generator's own
design. All parts are built at the real size (scale 1)."""
import math

import numpy as np
from build123d import Axis, Location, Plane, Solid

from . import shapes as S
from . import reel_common as C


def superellipse_arc(r0, y0, r1, y1, n=2.4, k=14):
    """Points from (r0, y0) (the dome's shoulder) to (r1, y1) (its crown): r falls from r0 to r1 and y rises from y0
    to y1 along a superelliptic quarter (exponent n), the shoulder's tangent along +y, the crown's along -r."""
    pts = []
    for i in range(1, k):
        t = (math.pi / 2) * i / k
        c, s = math.cos(t), math.sin(t)
        pts.append((r1 + (r0 - r1) * c ** (2.0 / n), y0 + (y1 - y0) * s ** (2.0 / n)))
    return pts


def lathe_at(poly, axis, origin):
    """lathe_poly about an axis through `origin` (Axis.X or Axis.Y)."""
    return C.lathe_poly(poly, axis).moved(Location(tuple(origin)))


def arm_loft(c, d, length, w0, w1, t0, t1, up=(1, 0, 0), n=9):
    """A straight arm from c along the unit vector d: superellipse sections tapering from (w0, t0) to (w1, t1), the
    thickness t along `up` (the crank axis), the width w across it."""
    c, d = np.array(c, float), np.array(d, float)
    path = [tuple(c + d * length * k / 4) for k in range(5)]
    pts, tans = S.path_frames(path, n)
    secs = []
    for i in range(n):
        u = i / (n - 1)
        secs.append(S.superellipse((t0 + (t1 - t0) * u) / 2, (w0 + (w1 - w0) * u) / 2, 2.4, 48))
    return S.loft_along(pts, tans, secs, up=up)


def knob_loft(e, d, length, a_max, b_max, neck=3.0, along=(-1, 0, 0)):
    """A crank knob from the arm's end e outwards along `along`: lofted superellipse sections (a barrel, widest at
    the middle), the long axis of the section along d (the arm's direction). Plus a turned collar at the root."""
    e = np.array(e, float)
    ax = np.array(along, float)
    wires = []
    for k in range(9):
        u = k / 8
        p = e + ax * (2.2 + (length - 1.0) * u)
        bl = math.sin(math.pi * min(1.0, 0.15 + 0.85 * u)) ** 0.6
        a_ = neck + (a_max - neck) * bl if u > 0.05 else neck
        b_ = neck + (b_max - neck) * bl if u > 0.05 else neck
        wires.append(S.section_on_plane(S.superellipse(max(a_, 1.0), max(b_, 1.0), 2.2, 64), tuple(p), tuple(d),
                                        tuple(ax)))
    kn = S.one_solid(S.loft_wires(wires))
    return kn


def fork_lever(pivot, path_yz, width, thick, tongue_w=3.2, hub_r=3.0, cheek=2.4, gap=0.35, start=3.4):
    """A lever on a fork round a tongue (the tongue belongs to the body): two cheek discs about the pivot (axis X)
    beside the tongue, a lofted blade from `start` mm off the pivot along path_yz [(y, z), ...] (relative to the
    pivot). Returns (lever, tongue_end) where tongue_end is the disc of the tongue (radius hub_r - 0.4) the body
    fuses to its tongue."""
    px, py, pz = pivot
    discs = None
    for sg in (1, -1):
        x0 = px + sg * (tongue_w / 2 + gap)
        d = Solid.make_cylinder(hub_r, cheek, Plane(origin=(x0, py, pz), z_dir=(sg, 0, 0)))
        discs = d if discs is None else discs.fuse(d)
    # the blade: from the pivot out along the path; its root bridges the two cheeks beyond the tongue's round end
    P = [(px, py + y, pz + z) for y, z in path_yz]
    pts, tans = S.path_frames(P, 13)
    secs = []
    for i in range(len(pts)):
        u = i / (len(pts) - 1)
        w = width * (1.0 - 0.25 * u) if u > 0.1 else width
        secs.append(S.superellipse(w / 2, thick / 2, 2.6, 48))
    blade = S.loft_along(pts, tans, secs, up=(1, 0, 0))
    # keep only what lies start mm or more from the pivot (the tongue's round end turns in that space)
    keep = Solid.make_cylinder(start, width + 4, Plane(origin=(px - width / 2 - 2, py, pz), z_dir=(1, 0, 0)))
    blade = S.one_solid(blade - keep)
    lever = discs.fuse(blade)
    # two side plates (outside the tongue's slot) join the cheek discs to the blade, along its first direction
    u = np.array(path_yz[1], float) - np.array(path_yz[0], float)
    u /= np.linalg.norm(u)
    nrm = np.array([-u[1], u[0]])
    p = np.array([py, pz])
    q = p + u * (start + 2.0)
    outline = [tuple(p - nrm * hub_r), tuple(q - nrm * thick / 2), tuple(q + nrm * thick / 2), tuple(p + nrm * hub_r)]
    sides = None
    for sg in (1, -1):
        x0 = px + sg * (tongue_w / 2 + gap)
        x1 = x0 + sg * cheek
        b = S.prism(S.rounded_segs(outline, [0.0, 0.5, 0.5, 0.0]), 'x', min(x0, x1), max(x0, x1))
        sides = b if sides is None else sides.fuse(b)
    lever = S.one_solid(lever.fuse(sides).clean())
    tongue_end = Solid.make_cylinder(hub_r - 0.4, tongue_w, Plane(origin=(px - tongue_w / 2, py, pz),
                                                                  z_dir=(1, 0, 0)))
    return lever, tongue_end


class SpincastReel:
    def __init__(self, spec):
        self.s = spec
        g = self.g = spec['geometry']
        self.points = {}
        self.report = {}
        self.scale = 1.0
        self.Rs = spec['real']['spool_diameter_mm'] / 2.0          # spool flange radius
        self.Wsp = g['spool_width']                                 # (D)
        self.core = g['core_radius']                                # (D)
        self.ft = g.get('flange_thickness', 1.4)
        self.under = g.get('mount', 'over') == 'under'
        self.y_sf = -0.6                                            # spool's front face (behind the head's plane)
        self.y_sr = self.y_sf - self.Wsp
        self.y_d = self.y_sr - g.get('deck_gap', 0.8)               # the body's deck
        self.Rh = self.Rs + g.get('head_over', 1.4)                 # head rim
        self.Hd = g.get('head_depth', 0.5) * self.Rh                # head dome ahead of y = 0
        self.Rci = self.Rh + g.get('pin_out', 0.9) + g.get('cover_clear', 1.4)
        self.tc = g.get('cover_wall', 1.5)
        self.Rc = self.Rci + self.tc
        self.Rb = g.get('body_radius', 0.86) * self.Rc
        self.Lb = g.get('body_length', 0.95) * self.Rc
        self.y_b = self.y_d - self.Lb                               # rear face
        self.yc = self.y_d - g.get('crank_y', 0.42) * self.Lb       # crank axis (y, z)
        self.zc = g.get('crank_z', 0.08) * self.Rb
        self.ys = self.y_d - g.get('stem_y', 0.5) * self.Lb         # stem's middle
        self.fz = self.Rb + (g.get('stem_height', 0.85) * self.Rc if self.under else g.get('foot_gap', 6.0))
        self.motions = []

    # ------------------------------------------------------------------ spool and head (inside the cover)
    def spool(self):
        Rs, r, ft = self.Rs, self.core, self.ft
        y0, y1 = self.y_sr, self.y_sf
        bore = 2.7
        prof = [(bore, y0, 0.0), (Rs - 0.5, y0, 0.4), (Rs, y0 + 0.5, 0.3), (Rs, y0 + ft, 0.3),
                (r + 1.0, y0 + ft + 0.4, 0.6), (r, y0 + ft + 1.3, 0.8), (r, y1 - ft - 1.3, 0.8),
                (r + 1.0, y1 - ft - 0.4, 0.6), (Rs - 0.3, y1 - ft, 0.3), (Rs - 0.3, y1 - 0.8, 0.7),
                (Rs - 1.3, y1, 0.6), (r - 1.6, y1, 0.4), (r - 1.6, y0 + ft + 0.8, 0.5),
                (bore + 1.8, y0 + ft + 0.8, 0.5), (bore + 1.8, y0 + ft + 2.2, 0.3), (bore, y0 + ft + 2.2, 0.0)]
        sp = C.lathe_poly(prof, Axis.Y)
        self.points['SpoolPivot'] = (0.0, 0.0, 0.0)
        self.points['SpoolAxis'] = (0.0, 1.0, 0.0)
        w0, w1 = y0 + ft + 1.3, y1 - ft - 1.3
        self.winding = dict(Axis="Y", CoreRadius=round(r, 3), MaxWindingRadius=round(Rs - 1.0, 3),
                            WindingWidth=round(w1 - w0, 3), WindingStartY=round(w0, 3), WindingEndY=round(w1, 3),
                            FrontLipRadius=round(Rs - 0.3, 3), RearLipRadius=round(Rs, 3), WindingTaper=0.0)
        return sp

    def head(self):
        """The pickup head: a cup (skirt over the spool's front flange, a dome forwards), a hub on the shaft, two
        pickup pins out of the rim."""
        g, Rh, Hd = self.g, self.Rh, self.Hd
        t = 1.1
        hub_in, hub_out = 2.5, 4.2
        sk = self.y_sf - 1.6                                          # skirt's rear edge (over the front flange)
        outer = [(Rh, 0.0)] + superellipse_arc(Rh, 0.0, hub_in, Hd, 2.0, 16)
        # the inner surface (the same ellipse less the wall) down to the hub
        inner = superellipse_arc(Rh - t, 0.0, hub_out, Hd - t, 2.0, 16)[::-1]
        y_top_in = Hd - t - 0.2
        prof = [(Rh - t, sk, 0.0), (Rh, sk, 0.3)] + [(r, y, 0.0) for r, y in outer] + \
               [(hub_in, Hd, 0.0), (hub_in, y_top_in - 4.0, 0.3), (hub_out, y_top_in - 4.0, 0.4)] + \
               [(r, y, 0.0) for r, y in inner if r > hub_out + 0.3] + [(Rh - t, 0.0, 0.0)]
        hd = C.lathe_poly(prof, Axis.Y)
        pins = None
        po = g.get('pin_out', 0.9)
        for a in (0.0, math.pi):
            d = (math.cos(a), 0.0, math.sin(a))
            p = Solid.make_cylinder(0.75, po + 1.0, Plane(origin=(d[0] * (Rh - 1.0), sk + 1.0, d[2] * (Rh - 1.0)),
                                                         z_dir=d))
            pins = p if pins is None else pins.fuse(p)
        hd = S.one_solid(hd.fuse(pins).clean())
        self.points['RotorPivot'] = (0.0, 0.0, 0.0)
        self.points['RotorAxis'] = (0.0, 1.0, 0.0)
        self.shaft_end = y_top_in - 1.0
        return hd

    # ------------------------------------------------------------------ cover and line ring
    def cover(self):
        g, Rc, Rci, tc = self.g, self.Rc, self.Rci, self.tc
        yj = self.y_d + 0.3
        y_cyl = g.get('cover_cyl', 0.25) * self.Rh
        y_nose = self.Hd + g.get('nose_out', 0.3) * Rc
        rh = g.get('nose_hole', 3.6)
        rn = rh + g.get('nose_flat', 3.4)
        n = g.get('dome_n', 2.6)
        out = [(Rc - 0.2, yj, 0.2), (Rc, yj + 0.5, 0.3), (Rc, y_cyl, 0.0)] + \
              [(r, y, 0.0) for r, y in superellipse_arc(Rc, y_cyl, rn, y_nose, n, 18)] + \
              [(rn, y_nose, 1.0), (rh, y_nose, 0.4)]
        inn = [(rh, y_nose - tc - 0.6, 0.3), (rn - 1.0, y_nose - tc, 0.0)] + \
              [(r, y, 0.0) for r, y in superellipse_arc(Rci, y_cyl, rn - 1.0, y_nose - tc, n, 18)[::-1]] + \
              [(Rci, y_cyl, 0.0), (Rci, yj, 0.0)]
        cov = C.lathe_poly(out + inn, Axis.Y)
        grooves = g.get('cover_grooves', [])
        tools = None
        for gy in grooves:
            yy = yj + gy * (y_cyl - yj) if gy < 1.0 else y_cyl + (gy - 1.0)
            ring = C.lathe_poly([(Rc - 0.35, yy - 0.45, 0.2), (Rc + 1.0, yy - 0.9, 0), (Rc + 1.0, yy + 0.9, 0),
                                 (Rc - 0.35, yy + 0.45, 0.2)], Axis.Y)
            tools = ring if tools is None else tools.fuse(ring)
        if tools is not None:
            cov = S.one_solid(cov - tools)
        ring = C.lathe_poly([(rh - 1.3, y_nose - tc - 0.3, 0.3), (rh - 0.08, y_nose - tc - 0.3, 0.2),
                             (rh - 0.08, y_nose + 0.08, 0.0), (rh + 1.5, y_nose + 0.08, 0.3),
                             (rh + 1.5, y_nose + 0.9, 0.4), (rh - 1.3, y_nose + 0.9, 0.5)], Axis.Y)
        self.points['LineExitPoint'] = (0.0, round(y_nose + 0.9, 3), 0.0)
        self.points['CoverFront'] = round(y_nose, 3)
        return cov, ring

    # ------------------------------------------------------------------ body
    def body(self):
        g, Rb, Rc = self.g, self.Rb, self.Rc
        yd, yb = self.y_d, self.y_b
        rbk = g.get('rear_face', 0.62) * Rb
        taper = g.get('rear_taper', 0.38) * self.Lb
        prof = [(0, yb, 0), (rbk, yb, 2.0), (Rb, yb + taper, 5.0), (Rb, yd - 5.0, 2.0),
                (Rc + 0.4, yd - 3.0, 0.6), (Rc + 0.4, yd, 0.4), (0, yd, 0)]
        body = C.lathe_poly(prof, Axis.Y)
        shaft = C.lathe_poly([(0, yd - 1.0, 0), (2.0, yd - 1.0, 0), (2.0, self.shaft_end, 0.4),
                              (0, self.shaft_end, 0)], Axis.Y)
        body = body.fuse(shaft)
        # gear boss (-X) and cap boss (+X), turned about the crank axis
        rg = g.get('gear_radius', 0.42) * Rb
        gh = g.get('gear_out', 5.0)
        # the star / crank / dial on the crank axis stand outside the cover's collar (radius Rc + 0.4), 1 mm clear
        self.x_gear = -max(Rb + gh, Rc + 1.4)
        gb = lathe_at([(0, -Rb * 0.4, 0), (rg, -Rb * 0.4, 0), (rg, self.x_gear + 1.6, 1.4),
                       (rg - 1.6, self.x_gear, 0.8), (0, self.x_gear, 0)], Axis.X, (0, self.yc, self.zc))
        rcap = g.get('cap_radius', 0.34) * Rb
        co = g.get('cap_out', 2.6)
        self.x_cap = max(Rb + co, Rc + 1.0)
        cb = lathe_at([(0, Rb * 0.4, 0), (rcap, Rb * 0.4, 0), (rcap, self.x_cap - 1.2, 1.0),
                       (rcap - 1.2, self.x_cap, 0.6), (0, self.x_cap, 0)], Axis.X, (0, self.yc, self.zc))
        body = body.fuse(gb).fuse(cb)
        body = S.one_solid(body.fuse(self.stem_foot()).clean())
        if not self.under:
            rbt = g.get('button_radius', 0.42) * Rb
            zb = g.get('button_z', -0.08) * Rb
            rec = Solid.make_cylinder(rbt + 0.45, 6.0, Plane(origin=(0, yb - 1.5, zb), z_dir=(0, 1, 0)))
            body = S.one_solid(body - rec)
            self.button_at = (rbt, zb, yb + 4.5)          # radius, z, recess floor
        self.points['ReelRoot'] = (0.0, 0.0, 0.0)
        return body

    def stem_foot(self):
        g, Rb = self.g, self.Rb
        fz = self.fz
        fl, fw, ft = g.get('foot_length', 52.0), g.get('foot_width', 9.0), g.get('foot_thickness', 2.6)
        z0 = Rb * 0.55
        sl0 = g.get('stem_root', 0.62) * self.Lb
        sw0 = g.get('stem_width', 0.55) * Rb
        secs = [(z0, sw0, sl0), ((z0 + fz) / 2 + (2.0 if self.under else 0.5), max(7.0, sw0 * 0.55),
                                  max(16.0, sl0 * 0.6)),
                (fz + 0.4, fw - 0.4, fl * 0.5)]
        if self.under:
            secs.insert(2, (fz - 5.0, max(7.0, sw0 * 0.5), max(15.0, sl0 * 0.5)))
        self.stem_secs = secs
        wires = [S.section_on_plane(S.rounded_rect(w, l, min(w, l) * 0.45, 64), (0, self.ys, z), (1, 0, 0),
                                    (0, 0, 1)) for z, w, l in secs]
        stem = S.one_solid(S.loft_wires(wires))
        foot = S.prism(S.rounded_segs([(-fw / 2, self.ys - fl / 2), (fw / 2, self.ys - fl / 2),
                                       (fw / 2, self.ys + fl / 2), (-fw / 2, self.ys + fl / 2)],
                                      [fw / 2 - 0.3] * 4), 'z', fz, fz + ft)
        seat = Solid.make_cylinder(13.0, fl + 4, Plane(origin=(0, self.ys - fl / 2 - 2, fz + ft + 13.0 - 0.9),
                                                       z_dir=(0, 1, 0)))
        foot = S.one_solid(foot - seat)
        foot, _ = S.fillet_classes(foot, [(0.6, None, 20.0)], "foot")
        self.points['ReelFoot'] = (0.0, round(self.ys, 3), round(fz + ft, 3))
        sf = S.one_solid(stem.fuse(foot).clean())
        if self.under:
            sf = S.one_solid(sf.fuse(self.trigger_tongue()).clean())
        return sf

    # ------------------------------------------------------------------ release: button or trigger
    def button(self):
        g = self.g
        rbt, zb, floor = self.button_at
        yb = self.y_b
        travel = g.get('button_travel', 2.6)
        y_front = floor - travel - 0.7
        prof = [(0, y_front, 0), (rbt, y_front, 0.3), (rbt, yb - 1.2, 0.8), (rbt * 0.82, yb - 3.6, 2.0),
                (rbt * 0.35, yb - 4.4, 1.5), (0, yb - 4.5, 0)]
        b = lathe_at(prof, Axis.Y, (0, 0, zb))
        # three shallow ribs across the thumb pad (W)
        tools = None
        for k in (-1, 0, 1):
            r = S.prism(S.rounded_segs([(-rbt, zb + k * rbt * 0.34 - 0.5), (rbt, zb + k * rbt * 0.34 - 0.5),
                                        (rbt, zb + k * rbt * 0.34 + 0.5), (-rbt, zb + k * rbt * 0.34 + 0.5)],
                                       [0.2] * 4), 'y', yb - 6.0, yb - 4.1)
            r = r.moved(Location((0, 0, 0)))
            tools = r if tools is None else tools.fuse(r)
        b = S.one_solid(b - tools)
        self.points['ButtonPivot'] = (0.0, round(y_front, 3), round(zb, 3))
        self.points['ButtonAxis'] = (0.0, 1.0, 0.0)
        self.points['ButtonTravel'] = round(travel, 3)
        self.motions.append({"label": "button press", "poses": [
            {"ButtonPivot": ["shift", [0, travel * k / 2, 0]]} for k in (1, 2)]})
        return b

    def trigger_pivot(self):
        g = self.g
        zp = self.Rb + g.get('trigger_z', 0.5) * (self.fz - self.Rb)
        sl = g.get('trigger_tongue', 4.0)
        # the stem's front face at that height (its sections' half lengths, interpolated), then the tongue's length
        zs = [z for z, w, l in self.stem_secs]
        half = float(np.interp(zp, zs, [l / 2 for z, w, l in self.stem_secs]))
        width = float(np.interp(zp, zs, [w / 2 for z, w, l in self.stem_secs]))
        hub = g.get('trigger_hub', 3.0)
        yp = self.ys + half + max(sl, hub + 1.2 if width > 1.9 else 0.0) + g.get('trigger_y', 0.0)
        return (0.0, yp, zp), sl

    def trigger_tongue(self):
        (px, py, pz), sl = self.trigger_pivot()
        tw, hr = 3.2, self.g.get('trigger_hub', 3.0)
        tongue = S.prism(S.rounded_segs([(py - sl - 8.0, pz - hr + 0.4), (py, pz - hr + 0.4), (py, pz + hr - 0.4),
                                         (py - sl - 8.0, pz + hr - 0.4)], [0, 0, 0, 0]), 'x', -tw / 2, tw / 2)
        end = Solid.make_cylinder(hr - 0.4, tw, Plane(origin=(-tw / 2, py, pz), z_dir=(1, 0, 0)))
        return S.one_solid(tongue.fuse(end).clean())

    def trigger(self):
        g = self.g
        piv, sl = self.trigger_pivot()
        L = g.get('trigger_length', 30.0)
        rise = g.get('trigger_rise', 6.0)
        path = [(0.0, 0.0), (L * 0.3, rise * 0.35), (L * 0.62, rise * 0.75), (L * 0.88, rise * 0.95),
                (L, rise * 1.35)]
        lev, _ = fork_lever(piv, path, g.get('trigger_width', 8.0), g.get('trigger_thick', 3.0),
                            hub_r=g.get('trigger_hub', 3.0))
        self.points['TriggerPivot'] = tuple(round(v, 3) for v in piv)
        self.points['TriggerAxis'] = (1.0, 0.0, 0.0)
        th = g.get('trigger_throw_deg', 12.0)
        self.points['TriggerThrowDeg'] = th
        self.motions.append({"label": "trigger pull", "poses": [
            {"TriggerPivot": ["rot", list(piv), [1, 0, 0], a]} for a in (th / 2, th)]})
        return lev

    # ------------------------------------------------------------------ drag, crank
    def star(self, x0):
        g = self.g
        sr = g.get('star_radius', 0.5) * self.Rb
        th = g.get('star_thickness', 3.2)
        st = S.prism(C.star_outline(sr, sr * 0.6, g.get('star_arms', 5), 1.4, 2.0), 'x', x0, x0 - th)
        st = st.moved(Location((0, self.yc, self.zc)))
        st = S.one_solid(st - Solid.make_cylinder(2.6, 10, Plane(origin=(x0 + 1, self.yc, self.zc), z_dir=(-1, 0, 0))))
        st, _ = S.fillet_classes(st, [(0.45, None, 25.0)], "star")
        self.points['StarPivot'] = (round(x0, 3), round(self.yc, 3), round(self.zc, 3))
        self.motions.append({"label": "star turn", "poses": [
            {"StarPivot": ["rot", list(self.points['StarPivot']), [1, 0, 0], a]} for a in (18, 36, 54)]})
        return st, x0 - th

    def dial(self):
        g = self.g
        rd = g.get('dial_radius', 0.3) * self.Rb
        x0 = self.x_cap + 0.4
        d = C.lathe_poly([(0, 0.0, 0), (rd, 0.0, 0.3), (rd, 3.0, 0.5), (rd - 0.9, 3.8, 0.6), (0, 3.9, 0)], Axis.X)
        d = C.ribs_cut(d, 'x', (0, 0, 0), rd, 20, 2.4, 0.4, 0.5, 0.2)
        d = d.moved(Location((x0, self.yc, self.zc)))
        self.points['DragDialPivot'] = (round(x0, 3), round(self.yc, 3), round(self.zc, 3))
        self.points['DragDialAxis'] = (1.0, 0.0, 0.0)
        self.motions.append({"label": "drag dial turn", "poses": [
            {"DragDialPivot": ["rot", list(self.points['DragDialPivot']), [1, 0, 0], a]} for a in (40, 80, 120)]})
        return d

    def crank(self, x0):
        g = self.g
        yc, zc = self.yc, self.zc
        hx0 = x0 - 0.5
        hub = lathe_at([(0, hx0, 0), (4.4, hx0, 0.3), (4.4, hx0 - 2.6, 0.6), (3.6, hx0 - 5.2, 0.8), (0, hx0 - 5.2, 0)],
                       Axis.X, (0, yc, zc))
        La = g.get('crank_arm', 40.0)
        ang = math.radians(g.get('crank_rest_deg', 115.0))
        d = np.array([0.0, math.cos(ang), math.sin(ang)])
        xa = hx0 - 2.8
        c = np.array([xa, yc, zc])
        arm = arm_loft(c, d, La, g.get('arm_width', 8.0), 5.6, 3.8, 3.0)
        e = c + d * La
        boss = Solid.make_cylinder(3.0, 2.4, Plane(origin=tuple(e + np.array([0.6, 0, 0])), z_dir=(-1, 0, 0)))
        crank = S.one_solid(hub.fuse(arm).fuse(boss).clean())
        kl = g.get('knob_length', 20.0)
        knob = knob_loft(e - np.array([0.0, 0, 0]), d, kl, g.get('knob_a', 7.0), g.get('knob_b', 5.2), 2.8)
        collar = lathe_at([(0, -1.9, 0), (2.6, -1.9, 0.3), (2.6, -2.6, 0.2), (0, -2.6, 0)], Axis.X, tuple(e))
        knob = S.one_solid(knob.fuse(collar).clean())
        self.points['HandlePivot'] = (round(x0, 3), round(yc, 3), round(zc, 3))
        self.points['HandleAxis'] = (-1.0, 0.0, 0.0)
        self.points['KnobPivot'] = tuple(round(float(v), 3) for v in e)
        self.points['KnobAxis'] = (-1.0, 0.0, 0.0)
        self.motions.append({"label": "crank turn", "poses": [
            {"HandlePivot": ["rot", list(self.points['HandlePivot']), [1, 0, 0], a]} for a in range(30, 360, 30)]})
        return crank, knob

    # ------------------------------------------------------------------ components
    def components(self):
        return [("inside", self.c_inside), ("body", self.c_body), ("cover", self.c_cover), ("drive", self.c_drive),
                ("release", self.c_release), ("motions", self.c_motions)]

    def c_inside(self):
        sp = self.spool()
        hd = self.head()
        self.motions.append({"label": "rotor turn", "poses": [
            {"RotorPivot": ["rot", [0, 0, 0], [0, 1, 0], a]} for a in range(30, 360, 30)]})
        self.motions.append({"label": "spool slip (drag)", "poses": [
            {"SpoolPivot": ["rot", [0, 0, 0], [0, 1, 0], a]} for a in (60, 150, 240)]})
        return {"Spool": (sp, "SpoolPivot"), "Rotor": (hd, "RotorPivot")}

    def c_body(self):
        return {"Body": (self.body(), "ReelRoot")}

    def c_cover(self):
        cov, ring = self.cover()
        return {"Cover": (cov, "ReelRoot"), "LineRing": (ring, "ReelRoot")}

    def c_drive(self):
        out = {}
        x0 = self.x_gear - 0.4
        if self.g.get('drag', 'star') == 'star':
            st, x0 = self.star(x0)
            out["StarDrag"] = (st, "StarPivot")
        else:
            out["DragDial"] = (self.dial(), "DragDialPivot")
        crank, knob = self.crank(x0)
        out["Crank"] = (crank, "HandlePivot")
        out["Knob"] = (knob, "KnobPivot")
        return out

    def c_release(self):
        if self.under:
            return {"Trigger": (self.trigger(), "TriggerPivot")}
        return {"Button": (self.button(), "ButtonPivot")}

    def c_motions(self):
        self.report['motions'] = self.motions
        self.report['layout_mm'] = {k: round(float(v), 3) for k, v in dict(
            Rs=self.Rs, Rh=self.Rh, Rc=self.Rc, Rb=self.Rb, Lb=self.Lb, y_deck=self.y_d, y_rear=self.y_b,
            crank_y=self.yc, crank_z=self.zc, foot_z=self.fz).items()}
        return {}

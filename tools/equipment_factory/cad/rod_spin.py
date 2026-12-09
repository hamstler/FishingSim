"""Spinning rod, B-rep (build123d / OpenCASCADE), millimetres, the game's RodRig frame:
the blank along +Y (butt at frame.butt_y, reel seat centre at frame.seat_centre_y, the exposed blank from
frame.blank_start_y in `joints` bending sections), the guides and the reel on the -Z side.

Every part is its own solid with a material class; parts never fill each other: grips, trims, the seat and the hoods
have bores that follow the blank's taper, the whippings are shells over the blank and the guide foot.

    rod = SpinningRod(spec); parts = rod.build()   # name -> Part(solid, material, y)  (+ rod.points, rod.guides)
"""
import math
from dataclasses import dataclass, field

import numpy as np
from build123d import (Axis, Box, Cylinder, Edge, Face, Helix, Location, Sphere, Torus, Vector, Wire, extrude,
                       revolve, sweep)

from cad import shapes as S


@dataclass
class Part:
    solid: object
    material: str
    y: float                     # where it sits along the rod (assigns it to a bending section)
    meta: dict = field(default_factory=dict)


def smoothstep(x):
    x = min(1.0, max(0.0, x))
    return x * x * (3 - 2 * x)


def one(shape):
    """A boolean may hand back a ShapeList: one solid stays itself, several become a Compound."""
    from build123d import Compound, ShapeList
    if isinstance(shape, ShapeList):
        return shape[0] if len(shape) == 1 else Compound(children=list(shape))
    return shape


def V(r, a):
    """(radius, along) of a lathe profile -> a point in the XY plane (revolved about Y)."""
    return Vector(float(r), float(a), 0.0)


def catmull_open(P, per=16):
    """Catmull-Rom through open control points (ends repeated)."""
    P = np.asarray(P, float)
    Q = np.vstack([P[:1], P, P[-1:]])
    out = []
    for i in range(1, len(Q) - 2):
        p0, p1, p2, p3 = Q[i - 1], Q[i], Q[i + 1], Q[i + 2]
        for k in range(per):
            t = k / per
            out.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t
                              + (-p0 + 3 * p1 - 3 * p2 + p3) * t ** 3))
    out.append(P[-1])
    return np.array(out)


class SpinningRod:
    def __init__(self, spec):
        self.spec = spec
        fr = spec["frame"]
        self.butt = fr["butt_y"]
        self.seat_y = fr["seat_centre_y"]
        self.blank0 = fr["blank_start_y"]
        self.joints = fr["joints"]
        rod = spec["rod"]
        self.L = rod["length"]
        self.tip_y = self.butt + self.L
        bl = spec["blank"]
        self.db, self.dt = bl["butt_diameter"], bl["tip_diameter"]
        self.q = bl["action_exponent"][rod["action"]]
        self.fe = bl["ferrule"]
        self.section = (self.tip_y - self.blank0) / self.joints
        self.parts = {}
        self.points = {}
        self.guides = []
        self.log = []

    # ------------------------------------------------------------------ the blank's profile

    def rb(self, y):
        """The blank profile's radius at y: d = tip + (butt - tip) (1 - t)^q, t = s / L (q < 1: the taper
        steepens towards the tip, a faster action)."""
        t = np.clip((np.asarray(y, float) - self.butt) / self.L, 0.0, 1.0)
        return 0.5 * (self.dt + (self.db - self.dt) * (1.0 - t) ** self.q)

    def female_outer(self, y):
        """The tip section's outer radius: the profile plus the female ferrule's wall over the overlap, easing back
        into the profile over flare_run."""
        f = self.fe
        y_m = self.butt + f["female_s"] + f["overlap"]
        add = f["wall"] + f["clearance"]
        return self.rb(y) + add * (1.0 - smoothstep((y - y_m) / f["flare_run"]))

    # ------------------------------------------------------------------ lathe helpers

    @staticmethod
    def revolve_runs(runs):
        """runs: [("L", [p0, p1]) | ("S", [pts])] in (r, a), joined end to end into a closed profile."""
        edges = []
        for kind, pts in runs:
            vs = [V(r, a) for r, a in pts]
            if kind == "L":
                for p, q in zip(vs[:-1], vs[1:]):
                    if (p - q).length > 1e-6:
                        edges.append(Edge.make_line(p, q))
            else:
                edges.append(Edge.make_spline(vs))
        return S.outward(revolve(Face(Wire(edges)), axis=Axis.Y))

    def lathe_part(self, y0, y1, outer, inner, e0=0.0, e1=0.0, n=None):
        """A ring of revolution from y0 to y1: outer(y) radius with rounded ends (quarter ellipses e0, e1), a bore
        inner(y) (a straight run between its end radii: hidden against the blank)."""
        n = n or int(min(90, max(12, (y1 - y0) / 1.5)))
        pts = []
        if e0 > 0:
            re = float(outer(y0 + e0))
            for k in range(7):
                ph = math.pi / 2 * k / 6
                pts.append((re - e0 + e0 * math.sin(ph), y0 + e0 - e0 * math.cos(ph)))
        else:
            pts.append((float(outer(y0)), y0))
        for y in np.linspace(y0 + e0, y1 - e1, n)[1:-1]:
            pts.append((float(outer(y)), float(y)))
        if e1 > 0:
            re = float(outer(y1 - e1))
            for k in range(7):
                ph = math.pi / 2 * (1 - k / 6)
                pts.append((re - e1 + e1 * math.sin(ph), y1 - e1 + e1 * math.cos(ph)))
        else:
            pts.append((float(outer(y1)), y1))
        ri0, ri1 = float(inner(y0)), float(inner(y1))
        return self.revolve_runs([("L", [(ri0, y0), pts[0]]), ("S", pts), ("L", [pts[-1], (ri1, y1), (ri0, y0)])])

    def bore(self, extra=0.05):
        return lambda y: float(self.rb(y)) + extra

    def profile_fn(self, ctrl, y0, y1):
        """A grip's outer radius from (t, diameter) control points (Catmull-Rom, smooth)."""
        P = np.array([(y0 + t * (y1 - y0), d / 2) for t, d in ctrl])
        C = catmull_open(P, 24)
        order = np.argsort(C[:, 0])
        ys, rs = C[order, 0], C[order, 1]
        return lambda y: float(np.interp(y, ys, rs))

    def add(self, name, solid, material, y, **meta):
        if not solid.is_valid:
            try:
                fixed = solid.fix()
                self.log.append("%s: invalid after booleans, ShapeFix -> valid=%s" % (name, fixed.is_valid))
                if fixed.is_valid:
                    solid = fixed
            except Exception as e:  # noqa: BLE001
                self.log.append("%s: invalid, ShapeFix failed (%s)" % (name, str(e)[:60]))
        self.parts[name] = Part(solid, material, float(y), meta)
        return solid

    # ------------------------------------------------------------------ blank

    def build_blank(self):
        f = self.fe
        bl = self.spec["blank"]
        ya = self.butt + bl["butt_end_s"]
        y_f = self.butt + f["female_s"]
        y_m = y_f + f["overlap"]
        c = 0.4
        # butt section: from inside the butt cap to the male end (inside the tip section's bore)
        ys = np.linspace(ya + c, y_m - c, 56)
        outer = [(float(self.rb(y)), float(y)) for y in ys]
        butt = self.revolve_runs([("L", [(0, ya), (float(self.rb(ya)) - c, ya), outer[0]]), ("S", outer),
                                  ("L", [outer[-1], (float(self.rb(y_m)) - c, y_m), (0, y_m), (0, ya)])])
        self.add("Blank_Butt", butt, "blank", (ya + y_m) / 2)
        # tip section: the female ferrule's bore over the male end, the flare, the profile to the tip
        cl = f["clearance"]
        mr = f["mouth_round"]
        y_be = y_m + 2.5
        rin_f = float(self.rb(y_f)) + cl
        ys = np.unique(np.concatenate([np.linspace(y_f + mr, y_m + f["flare_run"] * 1.2, 26),
                                       np.linspace(y_m + f["flare_run"] * 1.2, self.tip_y - 0.3, 40)]))
        outer = [(float(self.female_outer(y)), float(y)) for y in ys]
        rt = float(self.rb(self.tip_y))
        inner = [(float(self.rb(y)) + cl, float(y)) for y in np.linspace(y_be, y_f, 6)]
        tip = self.revolve_runs([
            ("L", [(rin_f, y_f), (float(self.female_outer(y_f)) - mr, y_f), outer[0]]),
            ("S", outer),
            ("L", [outer[-1], (rt - 0.15, self.tip_y), (0, self.tip_y), (0, y_be + 1.2), inner[0]]),
            ("S", inner)])
        self.add("Blank_Tip", tip, "blank", (y_f + self.tip_y) / 2)
        # the female end's reinforcing whipping (thread under epoxy) and a trim band at its mouth
        w, t = f["whip_width"], f["whip_thickness"]
        fo = lambda y: float(self.female_outer(y)) + t  # noqa: E731
        fi = lambda y: float(self.female_outer(y))  # noqa: E731
        y0 = y_f + 0.8
        self.add("Ferrule_Whip", self.lathe_part(y0 + 1.4, y0 + w, fo, fi, 0.0, 0.25), "thread", y0 + w / 2)
        self.add("Ferrule_WhipTrim", self.lathe_part(y0, y0 + 1.4, fo, fi, 0.2, 0.0), "thread_trim", y0 + 0.7)
        self.points["FerruleFemale"] = [0.0, y_f, 0.0]
        self.points["FerruleMaleEnd"] = [0.0, y_m, 0.0]

    # ------------------------------------------------------------------ handle

    def build_handle(self):
        h = self.spec["handle"]
        bc = h["butt_cap"]
        y0, y1 = bc["y0"], bc["y1"]
        R = bc["diameter"] / 2
        e = bc["end_round"]
        pr, pd = bc["logo_pocket_d"] / 2, bc["logo_pocket_depth"]
        ya = self.butt + self.spec["blank"]["butt_end_s"]
        rin = float(self.rb(ya)) + 0.05
        arc = []
        for k in range(9):
            ph = math.pi / 2 * k / 8
            arc.append((R - e + e * math.sin(ph), y0 + e - e * math.cos(ph)))
        side = [(R - 0.02 * (y - y0 - e) / (y1 - y0 - e) * R, y) for y in np.linspace(y0 + e, y1 - 0.4, 8)][1:]
        cap = self.revolve_runs([
            ("L", [(0, y0 + pd), (pr - 0.25, y0 + pd), (pr, y0 + pd - 0.25), (pr, y0), arc[0]]),
            ("S", arc + side + [(side[-1][0] - 0.4, y1)]),
            ("L", [(side[-1][0] - 0.4, y1), (rin, y1), (rin, ya), (0, ya), (0, y0 + pd)])])
        self.add("ButtCap", cap, "rubber", (y0 + y1) / 2)
        t = bc["logo_disc_t"]
        disc = self.revolve_runs([("L", [(0, y0 + pd - t), (pr - 0.35, y0 + pd - t), (pr - 0.2, y0 + pd - t + 0.15),
                                         (pr - 0.2, y0 + pd), (0, y0 + pd), (0, y0 + pd - t)])])
        self.add("LogoDisc", disc, "metal_alu", y0)
        self.points["RodRoot"] = [0.0, y0, 0.0]

        for key, name in (("rear_grip", "RearGrip"), ("lower_grip", "LowerGrip"), ("fore_grip", "ForeGrip")):
            g = h[key]
            fn = self.profile_fn(g["profile"], g["y0"], g["y1"])
            self.add(name, self.lathe_part(g["y0"], g["y1"], fn, self.bore(), g["end_round"], g["end_round"]),
                     g["material"], (g["y0"] + g["y1"]) / 2)
        for i, tr in enumerate(h["trims"]):
            r = tr["diameter"] / 2
            self.add("Trim%d" % i, self.lathe_part(tr["y0"], tr["y1"], lambda y, r=r: r, self.bore(), tr["round"],
                                                   tr["round"]), "metal_alu", (tr["y0"] + tr["y1"]) / 2)
        wc = h["winding_check"]
        f = lambda y: wc["d0"] / 2 + (wc["d1"] - wc["d0"]) / 2 * smoothstep((y - wc["y0"]) / (wc["y1"] - wc["y0"]))  # noqa
        self.add("WindingCheck", self.lathe_part(wc["y0"], wc["y1"], f, self.bore(0.03), 0.3, wc["round"]),
                 "metal_alu", wc["y0"])

    # ------------------------------------------------------------------ reel seat

    def build_seat(self):
        st = self.spec["seat"]
        th = st["thread"]
        rc, rmaj = th["core_diameter"] / 2, th["major_diameter"] / 2
        rbody = st["body_diameter"] / 2
        y0, y1 = st["body_y0"], st["body_y1"]
        ri0, ri1 = float(self.rb(y0)) + 0.05, float(self.rb(y1)) + 0.05
        ys = th["y1"]
        body = self.revolve_runs([("L", [(ri0, y0), (rc, y0), (rc, ys), (rbody, ys + 0.8), (rbody, y1 - 0.5),
                                         (rbody - 0.4, y1), (ri1, y1), (ri0, y0)])])
        g = st["grip_grooves"]
        rings = []
        for yg in np.linspace(g["y0"], g["y1"], g["count"]):
            rr = g["width"] / 2
            tor = Torus(rbody + rr - g["depth"], rr).rotate(Axis.X, -90).translate((0, float(yg), 0))
            half = math.radians(g["sector_deg"] / 2)
            zcut = rbody * math.cos(half)
            rings.append(one(tor.intersect(Box(60, 10, 30).translate((0, float(yg), zcut + 15)))))
        body = body.cut(*rings)
        self.add("SeatBody", body, "seat", (y0 + y1) / 2)

        # the thread: a truncated 60-degree profile swept along a helix (real geometry, pitch th.pitch)
        depth = rmaj - rc + 0.1
        half = depth * math.tan(math.radians(th["flank_deg"] / 2)) + 0.07
        crest = 0.07
        prof = [(rc - 0.1, 0, -half), (rmaj, 0, -crest), (rmaj, 0, crest), (rc - 0.1, 0, half)]
        hl = th["y1"] - th["y0"] - 2 * half
        helix = Helix(th["pitch"], hl, (rc - 0.1 + rmaj) / 2)
        face = Face(Wire.make_polygon([Vector(*p) for p in prof], close=True))
        thread = sweep(face, path=helix, is_frenet=True).rotate(Axis.X, -90).translate((0, th["y0"] + half, 0))
        self.add("SeatThread", thread, "seat", (th["y0"] + th["y1"]) / 2, pitch=th["pitch"])

        # the lock nut: a ring with rounded ends and milled flutes (capsule cutters)
        n = st["nut"]
        rn = n["diameter"] / 2
        nut = self.lathe_part(n["y0"], n["y1"], lambda y: rn, lambda y: rmaj + 0.05, n["round"], n["round"] * 0.6)
        # flutes milled by a side-and-face disc cutter (axis tangential): full depth in the middle, a shallow
        # run-out arc at both ends, as on a machined nut (ball-end cutters at the ends gave OCC an invalid solid)
        cut = []
        d = n["flute_depth"]
        half = (n["y1"] - n["y0"]) / 2 - n["round"] - 1.0
        Rd = half * half / (2 * d)
        for k in range(n["flutes"]):
            a = 2 * math.pi * k / n["flutes"]
            rr = rn - d + Rd
            cut.append(Cylinder(Rd, n["flute_width"]).rotate(Axis.Y, math.degrees(a) + 90).translate(
                (rr * math.sin(a), (n["y0"] + n["y1"]) / 2, rr * math.cos(a))))
        nut = nut.cut(*cut)
        self.add("Nut", nut, "metal_alu", (n["y0"] + n["y1"]) / 2)

        foot = st["foot"]
        self.reel_mount_z = -rbody
        self.points["ReelMount"] = [0.0, self.seat_y, -rbody]
        self.add("SlidingHood", self.hood(st["sliding_hood"], +1, rbody, foot), "seat", st["sliding_hood"]["y1"])
        self.add("FixedHood", self.hood(st["fixed_hood"], -1, rbody, foot), "seat", st["fixed_hood"]["y0"])

    def hood_outline(self, hd, t, rback, y, n=96):
        """A hood's section at y: a circle (rback) at its back, growing (t 0..1) into an egg that reaches further on
        the foot's (-Z) side (mouth_half_width, mouth_up, mouth_down; exponent 2.6 squares it off a little)."""
        e = 2.6
        pts = []
        for k in range(n):
            th = 2 * math.pi * k / n
            c, s = math.cos(th), math.sin(th)
            ex = hd["mouth_half_width"] * math.copysign(abs(c) ** (2 / e), c)
            ez = (hd["mouth_up"] if s > 0 else hd["mouth_down"]) * math.copysign(abs(s) ** (2 / e), s)
            cx, cz = rback * c, rback * s
            pts.append((cx + (ex - cx) * t, y, cz + (ez - cz) * t))
        return pts

    def foot_slot(self, foot, rbody, y_from, y_to):
        """The prism the reel's foot end slides into: the band between the foot's underside (R seat_radius, touching
        the body at its bottom) and its top (+ thickness), |x| <= width/2, with clearance."""
        cl = foot["clearance"]
        R1 = foot["seat_radius"] - cl
        R2 = foot["seat_radius"] + foot["thickness"] + cl
        zc = -rbody + foot["seat_radius"]
        hw = foot["width"] / 2 + cl
        p2 = math.asin(hw / R2)
        p1 = math.asin(hw / R1)
        poly = []
        for k in range(13):
            ph = -p2 + 2 * p2 * k / 12
            poly.append((R2 * math.sin(ph), zc - R2 * math.cos(ph)))
        for k in range(13):
            ph = p1 - 2 * p1 * k / 12
            poly.append((R1 * math.sin(ph), zc - R1 * math.cos(ph)))
        rad = [0.0] * len(poly)
        for i in (0, 12, 13, 25):
            rad[i] = 0.5
        P = S.resample_closed(np.array(S.fillet_closed(poly, rad, 5)), 120)
        y_lo, y_hi = min(y_from, y_to), max(y_from, y_to)
        wire = S.spline_wire([(float(x), y_lo, float(z)) for x, z in P])
        return extrude(Face(wire), amount=y_hi - y_lo, dir=(0, 1, 0))

    def hood(self, hd, sign, rbody, foot):
        """sign +1: the mouth faces +Y (the sliding hood, back at y0); -1: the mouth faces -Y (fixed, back at y1)."""
        y_back, y_mouth = (hd["y0"], hd["y1"]) if sign > 0 else (hd["y1"], hd["y0"])
        rback = hd["back_diameter"] / 2
        wires = []
        for u in (0.0, 0.08, 0.25, 0.45, 0.65, 0.82, 0.93, 1.0):
            y = y_back + (y_mouth - y_back) * u
            t = smoothstep(u / 0.85) ** 0.8
            wires.append(S.spline_wire(self.hood_outline(hd, t, rback, y)))
        shell = S.loft_wires(wires)
        mouth_edges = [e for e in shell.edges() if abs(e.center().Y - y_mouth) < 1e-3]
        back_edges = [e for e in shell.edges() if abs(e.center().Y - y_back) < 1e-3]
        shell, done, skipped = S.fillet_each(shell, mouth_edges, 0.7, "hood mouth")
        shell, d2, s2 = S.fillet_each(shell, back_edges, 0.35, "hood back")
        self.log.append("hood %s: mouth fillet %d/%d, back %d/%d" % ("sliding" if sign > 0 else "fixed", done,
                                                                      done + skipped, d2, d2 + s2))
        bore = Cylinder(rbody + 0.06, abs(y_mouth - y_back) + 2).rotate(Axis.X, -90).translate(
            (0, (y_mouth + y_back) / 2, 0))
        slot = self.foot_slot(foot, rbody, y_mouth - sign * hd["depth"], y_mouth + sign * 1.0)
        return shell.cut(bore, slot)

    # ------------------------------------------------------------------ guides

    def guide_layout(self):
        g = self.spec["guides"]
        n = len(g["sizes"])
        D = self.tip_y - (self.seat_y + g["stripper_from_seat"])
        a = g["first_gap"]
        lo, hi = 1.0001, 3.0
        for _ in range(80):
            q = (lo + hi) / 2
            if a * (q ** n - 1) / (q - 1) > D:
                hi = q
            else:
                lo = q
        q = (lo + hi) / 2
        dist = [a * (q ** k - 1) / (q - 1) for k in range(1, n + 1)]      # from the tip, nearest first
        ys = [self.tip_y - d for d in reversed(dist)]                     # from the butt: the stripper first
        self.guide_ratio = q
        return ys

    def foot_section(self, y, half_w, t, n=40):
        """A guide foot's section at y: a band on the blank under -Z, angular half width half_w / r, thickness t,
        rounded edges."""
        r = float(self.rb(y)) + 0.005
        a = half_w / r
        pts = []
        tr = t / 2
        for k in range(n):                                   # outer arc
            ph = -a + 2 * a * k / (n - 1)
            rr = r + t
            pts.append((rr * math.sin(ph), y, -rr * math.cos(ph)))
        for k in range(1, 6):                                # the +x edge rounded
            ph = math.pi * k / 6
            rr = r + tr + tr * math.cos(ph)
            pts.append((rr * math.sin(a), y, -rr * math.cos(a)))
        for k in range(n):                                   # inner arc back
            ph = a - 2 * a * k / (n - 1)
            pts.append((r * math.sin(ph), y, -r * math.cos(ph)))
        for k in range(1, 6):
            ph = math.pi + math.pi * k / 6
            rr = r + tr + tr * math.cos(ph)
            pts.append((rr * math.sin(-a), y, -rr * math.cos(-a)))
        return S.spline_wire(pts)

    def foot(self, y_toe, y_heel, half_w, t):
        """The foot: a ground strip, thin and narrow at the toe."""
        wires = []
        for u in (0.0, 0.12, 0.3, 0.55, 0.8, 1.0):
            y = y_toe + (y_heel - y_toe) * u
            wires.append(self.foot_section(y, half_w * (0.5 + 0.5 * u ** 0.6), 0.14 + (t - 0.14) * u ** 0.7))
        return S.loft_wires(wires)

    def whipping(self, y0, y1, foot_range, half_w, t_foot, coat, trim, shoulder):
        """Thread under epoxy from y0 to y1 over the blank and the foot (foot_range = toe, heel), as a shell: the
        section's radius r(phi) = blank + coat + the foot's thickness under it, with epoxy shoulders of `shoulder`
        degrees each side; the ends taper. Returns (main, trim band at the y0 end)."""
        toe, heel = foot_range
        sh = math.radians(shoulder)
        wires = []
        ys = np.concatenate([[y0, y0 + 0.25], np.linspace(y0 + 0.6, y1 - 0.6, 12), [y1 - 0.25, y1]])
        for i, y in enumerate(ys):
            r = float(self.rb(y))
            u = (y - toe) / max(1e-6, heel - toe)
            on = 0.0 <= u <= 1.0
            tf = (0.14 + (t_foot - 0.14) * u ** 0.7) if on else 0.0
            hw = half_w * (0.5 + 0.5 * max(0.0, u) ** 0.6) if on else 0.0
            a = hw / r
            c = coat * (0.45 if i in (0, len(ys) - 1) else (0.8 if i in (1, len(ys) - 2) else 1.0))
            pts = []
            for k in range(96):
                ph = -math.pi + 2 * math.pi * k / 96          # 0 = straight down (-Z)
                d = abs(ph)
                bump = 1.0 if d <= a else (math.cos(min(1.0, (d - a) / sh) * math.pi / 2) ** 2 if d < a + sh else 0.0)
                rr = r + c + tf * bump
                pts.append((rr * math.sin(ph), float(y), -rr * math.cos(ph)))
            wires.append(S.spline_wire(pts))
        solid = S.loft_wires(wires)
        core = self.lathe_part(y0 - 0.5, y1 + 0.5, lambda y: float(self.rb(y)) + 0.002, lambda y: 0.0)
        return solid, core

    def guide(self, k, y_r, size, height, frame, last=False):
        g = self.spec["guides"]
        w = self.spec["whipping"]
        Ro = size / 2
        band = max(0.45, g["band_ratio"] * size)
        Ri = Ro - band
        rid = g["insert_id_ratio"] * size / 2
        wdt = max(1.0, g["ring_width_ratio"] * size)
        rb_r = float(self.rb(y_r))
        zc = -(rb_r + height)
        name = "Guide%d" % k
        # ring holder (a channel with lips over the insert's faces) and the ceramic insert
        lip = min(0.35 * (Ri - rid), 0.5)
        lt = 0.16 * wdt
        poly = [(Ri - lip, -wdt / 2), (Ro, -wdt / 2), (Ro, wdt / 2), (Ri - lip, wdt / 2), (Ri - lip, wdt / 2 - lt),
                (Ri, wdt / 2 - lt), (Ri, -wdt / 2 + lt), (Ri - lip, -wdt / 2 + lt)]
        rr = min(0.3 * wdt, 0.35 * band)
        holder = S.lathe_closed(S.fillet_closed(poly, [rr * 0.4, rr, rr, rr * 0.4, 0.04, 0.0, 0.0, 0.04], 5),
                                step=max(0.05, 0.02 * size))
        holder = holder.translate((0, y_r, zc))
        wi = wdt - 2 * lt - 0.02
        ins = [(Ri - 0.01, -wi / 2), (Ri - 0.01, wi / 2), (rid, wi / 2), (rid, -wi / 2)]
        insert = S.lathe_closed(S.fillet_closed(ins, [0.06 * wi, 0.06 * wi, 0.47 * wi, 0.47 * wi], 7),
                                step=max(0.04, 0.015 * size)).translate((0, y_r, zc))
        # foot and frame: one stamped strip. The foot lies on the blank, the strip carries on from it along the blank
        # and bends away (a quadratic curve whose first tangent is the blank's axis) to the ring holder, so the foot
        # rises into the leg instead of ending in a block with a leg stuck on it
        foot_len = 2.0 + g["foot_length_ratio"] * size
        half_w = max(0.8, (g["foot_width_ratio"] * size + 0.6) / 2)
        tf = g["foot_thickness"] * (0.7 + 0.3 * min(1.0, size / 16))
        lean = 0.25 * height
        y_b = y_r - lean                       # where the strip leaves the blank
        y_toe = y_b - foot_len
        ft = self.foot(y_toe, y_b - 0.2, half_w, tf)
        sc = 0.55 + 0.45 * size / 25.0
        lth = max(tf * 0.95, g["leg_section"][1] * sc)
        z_mid = -(float(self.rb(y_b)) + tf * 0.5)
        legs = []
        if frame == "two_leg":
            psi = math.radians(40)
            wl0 = half_w * 0.92
            for sgn in (-1, 1):
                x0 = sgn * (half_w - wl0 / 2)
                p0 = np.array([x0, y_b - 1.6, z_mid])
                p2 = np.array([sgn * (Ro - 0.2) * math.sin(psi), y_r, zc + (Ro - 0.2) * math.cos(psi)])
                p1 = np.array([x0 * 1.3, y_b + 0.55 * lean, z_mid])
                pts, tan = S.bezier(p0, p1, p2, 12)
                wl1 = g["leg_section"][0] * sc
                secs = [S.rounded_rect(wl0 + (wl1 - wl0) * smoothstep(i / 11), lth, 0.3 * lth, 32) for i in range(12)]
                legs.append(S.loft_along(pts, tan, secs, up=(1, 0, 0)))
        else:
            wl0 = 2 * half_w * 0.9
            wl1 = max(0.75, 0.1 * size + 0.35)
            p0 = np.array([0.0, y_b - 1.6, z_mid])
            p1 = np.array([0.0, y_b + 0.5 * lean, z_mid])
            p2 = np.array([0.0, y_r, zc + Ro - 0.15])
            pts, tan = S.bezier(p0, p1, p2, 12)
            secs = [S.rounded_rect(wl0 + (wl1 - wl0) * smoothstep(i / 11), lth, 0.3 * lth, 32) for i in range(12)]
            legs.append(S.loft_along(pts, tan, secs, up=(1, 0, 0)))
        frame_solid = holder
        ok = True
        for part in [ft] + legs:
            try:
                fused = frame_solid.fuse(part)
                frame_solid = fused.clean() if hasattr(fused, "clean") else fused
            except Exception as e:  # noqa: BLE001
                ok = False
                self.log.append("%s: fuse failed (%s), kept as compound" % (name, str(e)[:60]))
        self.add(name + "_Frame", frame_solid, "metal_frame", y_r, guide=k)
        self.add(name + "_Insert", insert, "ceramic", y_r, guide=k)
        # whipping over the foot and the strip's flat start, from before the toe to where the strip lifts off
        y0 = y_toe - w["before_toe"]
        y1 = y_b - w["leg_gap"] * 0.5
        whip, core = self.whipping(y0, y1, (y_toe, y_b), half_w, tf, w["thread_coat"], w["trim_band"],
                                   w["shoulder_deg"])
        whip = one(whip.cut(core, ft, *legs))
        main = one(whip.intersect(Box(80, y1 - y0 - w["trim_band"], 80).translate((0, (y0 + w["trim_band"] + y1) / 2, 0))))
        trim = one(whip.intersect(Box(80, w["trim_band"], 80).translate((0, y0 + w["trim_band"] / 2, 0))))
        self.add(name + "_Whip", main, "thread", y_r, guide=k)
        self.add(name + "_WhipTrim", trim, "thread_trim", y_r, guide=k)
        self.points["LineGuidePoint%d" % k] = [0.0, y_r, zc]
        self.guides.append({"index": k, "y": round(y_r, 2), "size": size, "height": height, "frame": frame,
                            "ring_od": size, "insert_id": round(2 * rid, 2), "ring_width": round(wdt, 2),
                            "foot_length": round(foot_len, 2), "centre_z": round(zc, 2), "fused": ok})

    def build_guides(self):
        g = self.spec["guides"]
        ys = self.guide_layout()
        for k, (y, s, h, fr) in enumerate(zip(ys, g["sizes"], g["heights"], g["frames"])):
            self.guide(k, y, s, h, fr)

    def build_tip_top(self):
        g = self.spec["guides"]
        tt = g["tip_top"]
        size = tt["size"]
        Ro = size / 2
        band = max(0.45, g["band_ratio"] * size)
        Ri = Ro - band
        rid = g["insert_id_ratio"] * size / 2
        wdt = max(1.0, g["ring_width_ratio"] * size)
        y_end = self.tip_y
        tl = tt["tube_length"]
        ri = float(self.rb(y_end - tl)) + 0.02
        ro = ri + tt["tube_wall"]
        # the tube over the blank's end, its nose closed and rounded
        nose = []
        for k in range(8):
            ph = math.pi / 2 * k / 7
            nose.append((ro - 0.35 + 0.35 * math.cos(ph), y_end + 0.25 + 0.35 * math.sin(ph) - 0.35 * 0))
        tube = self.revolve_runs([("L", [(ri, y_end - tl), (ro - 0.12, y_end - tl), (ro, y_end - tl + 0.25),
                                         nose[0]]), ("S", nose),
                                  ("L", [nose[-1], (0, nose[-1][1]), (0, y_end + 0.01), (ri - 0.02, y_end),
                                         (ri, y_end - tl)])])
        zc = -(Ro - 0.45)
        y_r = y_end + 0.25 + wdt / 2
        lip = min(0.35 * (Ri - rid), 0.5)
        lt = 0.16 * wdt
        poly = [(Ri - lip, -wdt / 2), (Ro, -wdt / 2), (Ro, wdt / 2), (Ri - lip, wdt / 2), (Ri - lip, wdt / 2 - lt),
                (Ri, wdt / 2 - lt), (Ri, -wdt / 2 + lt), (Ri - lip, -wdt / 2 + lt)]
        rr = min(0.3 * wdt, 0.35 * band)
        holder = S.lathe_closed(S.fillet_closed(poly, [rr * 0.4, rr, rr, rr * 0.4, 0.04, 0, 0, 0.04], 5),
                                step=0.05).translate((0, y_r, zc))
        wi = wdt - 2 * lt - 0.02
        ins = [(Ri - 0.01, -wi / 2), (Ri - 0.01, wi / 2), (rid, wi / 2), (rid, -wi / 2)]
        insert = S.lathe_closed(S.fillet_closed(ins, [0.06 * wi, 0.06 * wi, 0.47 * wi, 0.47 * wi], 7),
                                step=0.04).translate((0, y_r, zc))
        # the gusset: a stamped plate from under the tube to the ring holder's lower side
        p0 = np.array([0.0, y_end - tl * 0.7, -(ro - 0.1)])
        p2 = np.array([0.0, y_r - 0.1, zc - Ro * 0.62])
        p1 = np.array([0.0, y_r - 0.6, -(ro + 0.3)])
        pts, tan = S.bezier(p0, p1, p2, 8)
        secs = [S.rounded_rect(1.3 - 0.4 * i / 7, 0.5, 0.15, 28) for i in range(8)]
        gus = S.loft_along(pts, tan, secs, up=(1, 0, 0))
        frame = tube.fuse(holder).fuse(gus)
        self.add("TipTop_Frame", frame, "metal_frame", y_end, guide="tip")
        self.add("TipTop_Insert", insert, "ceramic", y_end, guide="tip")
        self.points["RodTip"] = [0.0, y_r, zc]
        self.guides.append({"index": "tip", "y": round(y_r, 2), "size": size, "ring_od": size,
                            "insert_id": round(2 * rid, 2), "centre_z": round(zc, 2)})

    def build_hook_keeper(self):
        hk = self.spec["handle"]["hook_keeper"]
        w = self.spec["whipping"]
        y = hk["y"]
        fl = hk["foot_length"]
        half_w, tf = 0.9, 0.45
        y_toe, y_heel = y - fl / 2, y + fl / 2
        ft = self.foot(y_toe, y_heel, half_w, tf)
        R = hk["loop_diameter"] / 2
        wr = hk["wire"] / 2
        rb = float(self.rb(y_heel - 1.2))
        zc = -(rb + tf + R - 0.25)
        ring = Torus(R, wr).rotate(Axis.Y, 90).translate((0, y_heel - 1.2, zc))
        frame = ft.fuse(ring)
        self.add("HookKeeper_Frame", frame, "metal_frame", y)
        whip, core = self.whipping(y_toe - 1.5, y_heel - 2.4 - wr, (y_toe, y_heel), half_w, tf, w["thread_coat"],
                                   w["trim_band"], w["shoulder_deg"])
        self.add("HookKeeper_Whip", one(whip.cut(core, ft)), "thread", y)

    # ------------------------------------------------------------------ all

    def build(self):
        import time
        for fn in (self.build_blank, self.build_handle, self.build_seat, self.build_hook_keeper, self.build_guides,
                   self.build_tip_top):
            t0 = time.time()
            fn()
            self.log.append("%s %.1f s" % (fn.__name__, time.time() - t0))
            print("[rod] %s %.1f s" % (fn.__name__, time.time() - t0), flush=True)
        self.split_blank()
        self.points["GripPoint"] = [0.0, 30.0, 0.0]
        self.points["RodBendReference"] = [0.0, self.blank0, 0.0]
        self.points["Joints"] = [[0.0, self.blank0 + i * self.section, 0.0] for i in range(self.joints + 1)]
        return self.parts

    def split_blank(self):
        """Cuts the blank's two pieces at the bending joints (planes y = blank_start + i x section): the handle's
        part and one piece per section, so each bends with its joint (a part that crosses a joint is not split
        otherwise: it goes with the section its middle lies in)."""
        cuts = [self.butt - 50.0] + [self.blank0 + i * self.section for i in range(self.joints + 1)]
        cuts[-1] = self.tip_y + 50.0
        for name in ("Blank_Butt", "Blank_Tip"):
            p = self.parts.pop(name)
            for i in range(len(cuts) - 1):
                a, b = cuts[i], cuts[i + 1]
                piece = one(p.solid.intersect(Box(60, b - a, 60).translate((0, (a + b) / 2, 0))))
                if piece is None or (hasattr(piece, "volume") and piece.volume < 1e-6):
                    continue
                tag = "Handle" if i == 0 else "S%d" % (i - 1)
                self.add("%s_%s" % (name, tag), piece, "blank", (max(a, self.butt) + min(b, self.tip_y)) / 2)

    def segment_of(self, y):
        """-1 = the handle (below the exposed blank), else the bending section 0 .. joints-1."""
        if y < self.blank0:
            return -1
        return int(min(self.joints - 1, (y - self.blank0) // self.section))

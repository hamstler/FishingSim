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
from build123d import (Axis, Box, Cylinder, Edge, Face, Helix, Keep, Location, Plane, ShapeList, Sphere, Torus,
                       Vector, Wire, extrude, revolve, sweep)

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


def band_section(w, t, kappa, rib=0.0, n=56):
    """A stamped strip's section (2D, local y = away from the blank): width w, thickness t, bent about a centre
    1/kappa below it (kappa = 1/radius: the foot hugging the blank; 0 = flat), fully rounded edges, and an optional
    pressed rib: the outer face raised by rib x t in the middle (a stiffening bead). Counter-clockwise from +x."""
    ue = max(1e-3, w / 2 - t / 2)

    def frame(u):
        if kappa < 1e-6:
            return np.array([u, 0.0]), np.array([1.0, 0.0]), np.array([0.0, 1.0])
        a = kappa * u
        c = np.array([math.sin(a) / kappa, (math.cos(a) - 1) / kappa])
        return c, np.array([math.cos(a), -math.sin(a)]), np.array([math.sin(a), math.cos(a)])

    def outer(u):
        b = max(0.0, 1 - (u / ue) ** 2) ** 2 if rib > 0 else 0.0
        return t / 2 + rib * t * b

    pts = []
    m = 9
    c, tg, nr = frame(ue)
    for k in range(m):                                  # +x edge: tip -> outer face
        th = math.pi / 2 * k / m
        pts.append(c + t / 2 * (math.cos(th) * tg + math.sin(th) * nr))
    for u in np.linspace(ue, -ue, 30):                  # outer face
        c, tg, nr = frame(u)
        pts.append(c + outer(u) * nr)
    c, tg, nr = frame(-ue)
    for k in range(1, 2 * m):                           # -x edge round: outer -> tip (-tg) -> inner
        ph = math.pi * k / (2 * m)
        pts.append(c + t / 2 * (math.cos(ph) * nr - math.sin(ph) * tg))
    for u in np.linspace(-ue, ue, 30):                  # inner face
        c, tg, nr = frame(u)
        pts.append(c - t / 2 * nr)
    c, tg, nr = frame(ue)
    for k in range(1, m):                               # back to the tip
        th = -math.pi / 2 + math.pi / 2 * k / m
        pts.append(c + t / 2 * (math.cos(th) * tg + math.sin(th) * nr))
    P = S.resample_closed(np.array(pts), n)
    i = int(np.argmax(P[:, 0] - 1e-3 * np.abs(P[:, 1])))
    return np.roll(P, -i, axis=0)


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
        self.proxies = {}        # name -> a plainer solid for the LODs (no grooves, flutes, window)
        self.profiles = {}       # name -> closed (r, y) profile of a part of revolution (LODs lathe it as a mesh)
        self._last_profile = None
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
        self._last_profile = [(ri0, y0)] + pts + [(ri1, y1)]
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
        if solid is None or not hasattr(solid, "volume") or abs(solid.volume) < 1e-4:
            self.log.append("%s: empty after booleans, left out" % name)
            return solid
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
        self.profiles["ButtCap"] = [(0.0, y0)] + arc + side + [(side[-1][0] - 0.4, y1), (rin, y1), (rin, ya), (0.0, ya)]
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
            self.profiles[name] = self._last_profile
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
        self.proxies["SeatBody"] = body
        g = st["grip_grooves"]
        rings = []
        for yg in np.linspace(g["y0"], g["y1"], g["count"]):
            rr = g["width"] / 2
            tor = Torus(rbody + rr - g["depth"], rr).rotate(Axis.X, -90).translate((0, float(yg), 0))
            half = math.radians(g["sector_deg"] / 2)
            zcut = rbody * math.cos(half)
            rings.append(one(tor.intersect(Box(60, 10, 30).translate((0, float(yg), zcut + 15)))))
        body = body.cut(*rings)
        # the reel's channel: a trough the foot's concave underside (R seat_radius) lies in, channel.depth below the
        # barrel, from inside the sliding hood to inside the fixed one (the foot sits lower, the hoods' slots follow)
        foot = st["foot"]
        ch = st.get("channel")
        self.channel_depth = ch["depth"] if ch else 0.0
        cuts = []
        if ch:
            Rs = foot["seat_radius"]
            ya, yb = st["sliding_hood"]["y1"] - st["sliding_hood"]["depth"], st["fixed_hood"]["y0"] + st["fixed_hood"]["depth"]
            under = Cylinder(Rs, yb - ya + 2).rotate(Axis.X, -90).translate((0, (ya + yb) / 2, -(rbody - ch["depth"]) + Rs))
            low = Box(2 * rbody + 4, yb - ya, rbody + 2).translate((0, (ya + yb) / 2, -(rbody + 2) / 2))
            cuts.append(one(low.cut(under)))            # what lies below the foot's concave underside
        # a window on the top (+Z) showing the blank through the barrel: a slot with round ends through the wall
        win = st.get("window")
        if win:
            wy0, wy1, ww = win["y0"], win["y1"], win["width"]
            ext = rbody + 2
            slot = Box(ww, wy1 - wy0 - ww, ext).translate((0, (wy0 + wy1) / 2, ext / 2))
            ends = [Cylinder(ww / 2, ext).translate((0, yy, ext / 2)) for yy in (wy0 + ww / 2, wy1 - ww / 2)]
            cuts.append(one(slot.fuse(*ends)))
        if cuts:
            body = body.cut(*cuts)
            if win and win.get("edge_round"):
                body, d, sk = S.fillet_each(body, [e for e in body.edges() if e.center().Z > 0.5 * rbody and
                                                   win["y0"] - 0.1 < e.center().Y < win["y1"] + 0.1],
                                            win["edge_round"], "seat window")
                self.log.append("seat window rounds %d/%d" % (d, d + sk))
        self.add("SeatBody", body, "seat", (y0 + y1) / 2)

        # the thread: a truncated 60-degree profile swept along a helix (real geometry, pitch th.pitch)
        depth = rmaj - rc + 0.1
        half = depth * math.tan(math.radians(th["flank_deg"] / 2)) + 0.07
        crest = 0.07
        prof = [(rc - 0.1, 0, -half), (rmaj, 0, -crest), (rmaj, 0, crest), (rc - 0.1, 0, half)]
        n_ = st["nut"]
        t_end = min(th["y1"], n_["y0"] + th.get("hidden_run", 99.0))      # under the nut it is never seen
        hl = t_end - th["y0"] - 2 * half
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
        self.proxies["Nut"] = nut
        nut = nut.cut(*cut)
        self.add("Nut", nut, "metal_alu", (n["y0"] + n["y1"]) / 2)

        rfoot = rbody - self.channel_depth                 # where the foot's underside touches (the channel floor)
        self.reel_mount_z = -rfoot
        self.points["ReelMount"] = [0.0, self.seat_y, -rfoot]
        self.add("SlidingHood", self.hood(st["sliding_hood"], +1, rbody, foot, rfoot), "seat", st["sliding_hood"]["y1"])
        self.add("FixedHood", self.hood(st["fixed_hood"], -1, rbody, foot, rfoot), "seat", st["fixed_hood"]["y0"])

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

    def hood(self, hd, sign, rbody, foot, rfoot=None):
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
        slot = self.foot_slot(foot, rfoot or rbody, y_mouth - sign * hd["depth"], y_mouth + sign * 1.0)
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

    @staticmethod
    def foot_shape(u, half_w, t, heel_taper=False):
        """(half width, thickness) of a foot at u = 0 (toe) .. 1 (heel): ground thin and narrow at the toe (and at
        the heel too for a part that ends there, the hook keeper)."""
        if heel_taper:
            # toe ground thin like a guide's; towards the heel only thinner (its half round in plan is cut by
            # foot(): a loft narrowed to a point was degenerate)
            if u > 0.7:
                return half_w, t - (t - 0.22) * smoothstep((u - 0.7) / 0.3)
            v = min(1.0, u / 0.7) if u >= 0 else 0.0
        else:
            v = u
        v = max(0.0, v)
        return half_w * (0.5 + 0.5 * v ** 0.6), 0.14 + (t - 0.14) * v ** 0.7

    def foot(self, y_toe, y_heel, half_w, t, heel_taper=False):
        """The foot: a ground strip on the blank, thin and narrow at the toe."""
        wires = []
        us = (0.0, 0.12, 0.3, 0.55, 0.8, 1.0) if not heel_taper else (0.0, 0.15, 0.4, 0.7, 0.85, 1.0)
        for u in us:
            y = y_toe + (y_heel - y_toe) * u
            hw, tt = self.foot_shape(u, half_w, t, heel_taper)
            wires.append(self.foot_section(y, hw, tt))
        ft = S.loft_wires(wires)
        if heel_taper:                       # the heel's half round in plan
            hw = half_w + 0.3
            yc = y_heel - half_w
            keep = Box(4 * hw, yc - y_toe + 1, 40).translate((0, (yc + y_toe - 1) / 2, 0)).fuse(
                Cylinder(half_w, 40).translate((0, yc, 0)))
            ft = one(ft.intersect(keep))
        return ft

    def whipping(self, y0, y1, foot_range, half_w, t_foot, coat, trim, shoulder, resin=None, heel_taper=False,
                 cover=None):
        """Thread under epoxy from y0 to y1 over the blank and the foot (foot_range = toe, heel), as a shell: the
        section's radius r(phi) = blank + coat + the foot's thickness under it, with epoxy shoulders of `shoulder`
        degrees each side; the ends taper.

        resin = (y_end, strip_half_width): the epoxy carries on past the thread's end as a wedge where the strip
        lifts off the blank: a ridge as wide as the strip, as high as the foot at the heel, falling to nothing at
        y_end (the strip itself is cut out of it later, so the resin fills the gap under the strip's start and
        wraps its sides). cover(y) -> (height over the blank, half width) of a frame strip the thread must wrap
        over (it starts lifting before the thread ends). Returns (shell, core to cut)."""
        toe, heel = foot_range
        sh = math.radians(shoulder)
        y_end = resin[0] if resin else y1

        def raw(y):
            """(half width, height over the blank) wanted at y, before smoothing."""
            u = (y - toe) / max(1e-6, heel - toe)
            if 0.0 <= u <= 1.0:
                hw, tf = self.foot_shape(u, half_w, t_foot, heel_taper)
            elif resin and y > heel:
                # starts as high and wide as the thread at the heel (over the lifting strip), falls to nothing
                f = 1.0 - smoothstep((y - heel) / max(1e-3, y_end - heel))
                h0, w0 = t_foot, resin[1]
                if cover is not None:
                    ch, chw = cover(heel)
                    h0, w0 = max(h0, ch + 0.02), max(w0, chw + 0.03)
                return w0 * (0.85 + 0.15 * f), h0 * f
            else:
                hw, tf = 0.0, 0.0
            if cover is not None and y <= heel:
                ch, chw = cover(y)
                tf, hw = max(tf, ch + 0.02), max(hw, chw + 0.03)
            return hw, tf

        # the height and width along y as a smooth upper envelope (max over +-0.3 mm, then a Gaussian of 0.25 mm):
        # kinks in them (the toe, where the strip's cover starts, the heel) made the loft ring into lumps
        def envelope(lo, hi):
            fy = np.arange(lo - 0.6, hi + 0.6, 0.02)
            R = np.array([raw(float(y)) for y in fy])
            k = 15
            out = []
            for col in (0, 1):
                v = R[:, col]
                pad = np.pad(v, k, mode="edge")
                mx = np.max(np.lib.stride_tricks.sliding_window_view(pad, 2 * k + 1), axis=1)
                g = np.exp(-0.5 * (np.arange(-3 * k, 3 * k + 1) * 0.02 / 0.25) ** 2)
                g /= g.sum()
                out.append(np.convolve(np.pad(mx, 3 * k, mode="edge"), g, mode="valid"))
            return lambda y: (float(np.interp(y, fy, out[0])), float(np.interp(y, fy, out[1])))

        def section(y, hw, tf, c, shf):
            r = float(self.rb(y))
            a = (hw + 0.6 * tf) / r          # the plateau covers the foot's rounded edges too (they poked through)
            sh_i = sh * shf
            # one smooth (analytic) bump instead of a plateau with cos^2 shoulders: the shoulders' joins moved between
            # the fixed samples from section to section and the interpolating splines rang there (the lumps along
            # the whipping's flanks: up to ~10 deg of normal wobble on a surface smooth to 5 um)
            q = a + 0.5 * sh_i
            pts = []
            for k in range(144):
                ph = -math.pi + 2 * math.pi * k / 144         # 0 = straight down (-Z)
                d = abs(ph)
                bump = 1.0 / (1.0 + (d / q) ** 8)
                rr = r + c + tf * bump
                pts.append((rr * math.sin(ph), float(y), -rr * math.cos(ph)))
            return S.spline_wire(pts)

        # thread: evenly spaced sections from y0 to y1, the coat eased in at both ends
        env = envelope(y0, y1)
        n = max(10, int(round((y1 - y0) / 0.55)) + 1)
        wires = []
        for y in np.linspace(y0, y1, n):
            hw, tf = env(float(y))
            ease = 0.45 + 0.55 * smoothstep(min(y - y0, (y1 - y) if not resin else 9.0) / 0.5)
            wires.append(section(float(y), hw, tf, coat * ease, 1.0))
        thread = S.loft_wires(wires)
        if resin:
            # the resin: its own loft from y1 (as the thread ends) to y_end (two lofts: one through both rang where
            # the section's width jumps)
            renv = envelope(heel, y_end)
            m = max(5, int(round((y_end - y1) / 0.4)) + 1)
            rw = [wires[-1]]
            for y in np.linspace(y1, y_end, m)[1:]:
                hw, tf = renv(float(y)) if y > heel else env(float(y))
                f = 1.0 - smoothstep((y - y1) / max(1e-3, y_end - y1))
                rw.append(section(float(y), hw, tf, coat * (0.45 + 0.55 * f), 0.4 + 0.6 * f))
            solid = one(ShapeList([thread, S.loft_wires(rw)]))
        else:
            solid = thread
        core = self.lathe_part(y0 - 0.5, y_end + 0.5, lambda y: float(self.rb(y)) + 0.002, lambda y: 0.0)
        return solid, core

    def strip(self, y_s, y_b, q1, q2, w, t, kappa0, rib=0.0, n_flat=4, n_curve=12, along_flat=None):
        """A stamped strip: flat along the foot from y_s to y_b (its section bent round the blank like the foot,
        so it never pokes out of it), then a quadratic curve q(y_b) -> q1 -> q2 whose first tangent is the blank's
        axis. w(s), t(s), rib(s): width, thickness and rib over s = 0..1 along the whole strip; kappa0 fades to flat
        as it lifts. Returns (solid, points, tangents)."""
        # one cubic: P0, P1 on the foot (so it hugs it: the lift grows with the cube of the parameter), P2 = q1, P3
        # = q2; sampled evenly by arc length (a loft through unevenly spaced sections loops and breaks booleans)
        af = along_flat or 0.0
        P = np.array([[0.0, y_s, -(float(self.rb(y_s)) + af)], [0.0, y_b, -(float(self.rb(y_b)) + af)], q1, q2])
        tt = np.linspace(0, 1, 400)[:, None]
        C = ((1 - tt) ** 3 * P[0] + 3 * tt * (1 - tt) ** 2 * P[1] + 3 * tt ** 2 * (1 - tt) * P[2] + tt ** 3 * P[3])
        D = 3 * (1 - tt) ** 2 * (P[1] - P[0]) + 6 * tt * (1 - tt) * (P[2] - P[1]) + 3 * tt ** 2 * (P[3] - P[2])
        L = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(C, axis=0), axis=1))])
        N = n_flat + n_curve
        idx = [int(np.searchsorted(L, L[-1] * i / (N - 1)).clip(0, len(L) - 1)) for i in range(N)]
        pts = C[idx]
        tans = D[idx] / np.linalg.norm(D[idx], axis=1)[:, None]
        z_line = lambda y: -(float(self.rb(y)) + af)  # noqa: E731
        s_b = float(L[int(np.searchsorted(C[:, 1], y_b).clip(0, len(L) - 1))] / L[-1])
        secs = []
        self.last_cover = []
        for i in range(N):
            s = i / (N - 1)
            lift = abs(pts[i][2] - z_line(pts[i][1])) if pts[i][1] <= y_b + 1e-6 else \
                abs(pts[i][2] - z_line(y_b)) + max(0.0, pts[i][1] - y_b) * 0.2
            kap = kappa0 * (1.0 - smoothstep(lift / 1.2))
            rb_i = rib(s, s_b) if rib else 0.0
            secs.append(band_section(w(s, s_b), t(s, s_b), kap, rb_i))
            yy = float(pts[i][1])
            self.last_cover.append((yy, math.hypot(pts[i][0], pts[i][2]) + t(s, s_b) / 2 + rb_i - float(self.rb(yy)),
                                    w(s, s_b) / 2))
        return S.loft_along(list(pts), list(tans), secs, up=(1, 0, 0)), pts, tans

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
        # foot and frame: one stamped strip. The foot is ground onto the blank; the strip runs inside it (bent round
        # the blank like the foot, so it never shows through) and carries on from the heel, lifting off along a
        # curve whose first tangent is the blank's axis, flattening as it rises, to the ring holder.
        #   one_leg: the strip narrows from the foot's width to the leg (stamped, wider than a wire).
        #   two_leg (KL-like, a stripper): a wide web with a pressed rib rises from the foot and splits into two legs
        #   that wrap the holder's sides; the web is the frame's middle support.
        foot_len = 2.0 + g["foot_length_ratio"] * size
        half_w = max(0.8, (g["foot_width_ratio"] * size + 0.6) / 2)
        tf = g["foot_thickness"] * (0.7 + 0.3 * min(1.0, size / 16))
        lean = 0.25 * height
        y_b = y_r - lean                       # where the strip leaves the blank
        y_toe = y_b - foot_len
        ft = self.foot(y_toe, y_b, half_w, tf)
        sc = 0.55 + 0.45 * size / 25.0
        lw = g.get("leg_width", [0.12, 0.4])               # one leg's width at the holder = a x size + b
        lth = max(tf * 0.95, g["leg_section"][1] * sc)
        y_s = y_b - min(2.5, 0.35 * foot_len)
        us = (y_s - y_toe) / foot_len
        hw_s, t_s = self.foot_shape(us, half_w, tf)
        r_s = float(self.rb(y_b))
        kap = 1.0 / (r_s + 0.5 * t_s)
        nf, nc = 5, 13
        z_mid = -(r_s + 0.5 * t_s)

        def thick(s, s_b, top):
            return t_s * 0.85 + (top - t_s * 0.85) * smoothstep((s - s_b) / max(1e-3, 1 - s_b) / 0.35)
        legs = []
        if frame == "two_leg":
            wweb = 2 * hw_s * 0.92
            # the web: from the foot up to a split point a third of the way to the ring
            split = np.array([0.0, y_b + 0.62 * lean, z_mid - 0.36 * (height - Ro)])
            q1 = np.array([0.0, y_b + 0.4 * lean, z_mid])
            web_t = max(lth, 0.62 * sc + 0.3)
            # the web's end narrows and thins into the legs (its end face showed as a seam at the fork)
            fade = lambda s: smoothstep((s - 0.8) / 0.2)  # noqa: E731
            web, wp, wt = self.strip(y_s, y_b, q1, split,
                                     lambda s, sb: wweb * (1 - 0.12 * smoothstep(s)) * (1 - 0.32 * fade(s)),
                                     lambda s, sb: thick(s, sb, web_t) * (1 - 0.3 * fade(s)), kap,
                                     rib=lambda s, sb: g.get("rib", 0.35) * smoothstep((s - sb) / 0.3) * (1 - fade(s)),
                                     n_flat=nf, n_curve=nc, along_flat=0.5 * t_s)
            cover_pts = self.last_cover
            legs.append(web)
            d_end = wt[-1]
            psi = math.radians(g.get("two_leg_psi", 52))
            lw2 = g.get("two_leg_width", [0.06, 0.7])
            wl1 = lw2[0] * size + lw2[1]
            for sgn in (-1, 1):
                # starts inside the web (narrower and thinner than it, so no face meets the web's faces: those
                # showed as a seam) and ends half way into the holder's band (its end face hidden)
                a0 = split - d_end * 1.6 + np.array([sgn * wweb * 0.18, 0, 0])
                rin = Ro - 0.5 * band
                a2 = np.array([sgn * rin * math.sin(psi), y_r, zc + rin * math.cos(psi)])
                a1 = split + d_end * 0.45 * np.linalg.norm(a2 - split) + np.array([sgn * wweb * 0.3, 0, 0])
                pts, tan = S.bezier(a0, a1, a2, 12)
                w0 = wweb * 0.36
                secs = [band_section(w0 + (wl1 - w0) * smoothstep(i / 11),
                                     web_t * (0.84 + 0.16 * smoothstep(i / 3.0) - 0.15 * i / 11), 0.0,
                                     0.25 * smoothstep(i / 3.0) * (1 - i / 11)) for i in range(12)]
                legs.append(S.loft_along(pts, tan, secs, up=(1, 0, 0)))
        else:
            wl0 = 2 * hw_s * 0.92
            wl1 = max(0.85, lw[0] * size + lw[1])
            q1 = np.array([0.0, y_b + 0.5 * lean, z_mid])
            leg = None
            for depth in (0.5 * band, 0.3 * band, 0.15):      # end face inside the holder; the loft may refuse
                q2 = np.array([0.0, y_r, zc + Ro - depth])
                try:
                    leg, _, _ = self.strip(y_s, y_b, q1, q2,
                                           lambda s, sb: wl0 + (wl1 - wl0) * smoothstep((s - sb) / max(1e-3, 1 - sb)),
                                           lambda s, sb: thick(s, sb, lth), kap, n_flat=nf, n_curve=nc,
                                           along_flat=0.5 * t_s)
                    break
                except Exception:  # noqa: BLE001
                    self.log.append("%s leg: loft refused the end %.2f mm in the holder" % (name, depth))
            cover_pts = self.last_cover
            legs.append(leg)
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
        # whipping over the foot, from before the toe to where the strip lifts off; past the thread the epoxy runs
        # on as a wedge under and round the strip's start (GuideN_Resin)
        y0 = y_toe - w["before_toe"]
        y1 = y_b - w["leg_gap"] * 0.5
        y_res = y_b + min(3.5, max(0.9, w.get("resin_run", 0.35) * lean))
        cy = np.array([c[0] for c in cover_pts])
        o = np.argsort(cy)
        ch_ = np.array([c[1] for c in cover_pts])[o]
        cw_ = np.array([c[2] for c in cover_pts])[o]
        cy = cy[o]
        cover = lambda y: ((float(np.interp(y, cy, ch_)), float(np.interp(y, cy, cw_))) if y >= cy[0]  # noqa: E731
                           else (0.0, 0.0))
        whip, core = self.whipping(y0, y1, (y_toe, y_b), half_w, tf, w["thread_coat"], w["trim_band"],
                                   w["shoulder_deg"], resin=(y_res, hw_s * 0.95), cover=cover)
        # cut by the blank, then split into thread / trim / resin, each cut by the frame on its own
        base = whip.cut(core)

        def pieces(sh):
            return [x for x in (sh.solids() if hasattr(sh, "solids") else [sh]) if abs(x.volume) > 1e-5]

        def clip(sh, lo, hi):
            """The part of sh between the planes y = lo and y = hi (plane splits: intersecting with a box came back
            empty for some whippings)."""
            got = []
            for so in pieces(sh):
                try:
                    r_ = so.split(Plane(origin=(0, lo, 0), z_dir=(0, 1, 0)), keep=Keep.TOP)
                    r_ = r_.split(Plane(origin=(0, hi, 0), z_dir=(0, 1, 0)), keep=Keep.BOTTOM)
                except Exception:  # noqa: BLE001
                    continue
                got += pieces(r_)
            return got[0] if len(got) == 1 else (one(ShapeList(got)) if got else None)

        def less_frame(sh, label):
            """sh minus the frame. Split first (thread, trim, resin) and cut each piece on its own: cutting the whole
            shell, OCC dropped the resin wedge of some guides. A result is kept when it lost no more than the
            frame's overlap; else the next way is tried."""
            if sh is None:
                return None
            v0 = vol(sh)
            ways = [("frame", lambda: sh.cut(frame_solid)), ("staged", lambda: _staged(sh, [ft] + legs)),
                    ("all", lambda: sh.cut(ft, *legs))]
            for way, fn in ways:
                try:
                    got = fn()
                except Exception as e:  # noqa: BLE001
                    self.log.append("%s %s: %s cut failed (%s)" % (name, label, way, str(e)[:40]))
                    continue
                v = vol(got)
                # the frame only dips into a piece; a cut that took most of it went wrong
                if v >= 0.35 * v0 and v <= v0 + 1e-3 and all(x.is_valid for x in pieces(got)):
                    return got
                self.log.append("%s %s: %s cut gave %.2f of %.2f%s" % (name, label, way, v, v0,
                                "" if all(x.is_valid for x in pieces(got)) else ", invalid"))
            self.log.append("%s %s: kept uncut (overlaps the frame)" % (name, label))
            return sh

        def vol(sh):
            try:
                return sum(abs(x.volume) for x in pieces(sh))
            except Exception:  # noqa: BLE001
                return 0.0

        def _staged(sh, tools):
            for tool in tools:
                sh = sh.cut(tool)
            return sh
        main = less_frame(clip(base, y0 + w["trim_band"], y1), "whip")
        trim = less_frame(clip(base, y0 - 1, y0 + w["trim_band"]), "trim")
        res = less_frame(clip(base, y1, y_res + 1), "resin")
        self.add(name + "_Whip", main, "thread", y_r, guide=k)
        self.add(name + "_WhipTrim", trim, "thread_trim", y_r, guide=k)
        self.add(name + "_Resin", res, "epoxy", y_r, guide=k)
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
        ft = self.foot(y_toe, y_heel, half_w, tf, heel_taper=True)
        R = hk["loop_diameter"] / 2
        wr = hk["wire"] / 2
        y_loop = y_heel - 0.3 * fl          # on the foot's thick part (the heel is ground thin like the toe)
        rb = float(self.rb(y_loop))
        zc = -(rb + tf + R - 0.35)
        ring = Torus(R, wr).rotate(Axis.Y, 90).translate((0, y_loop, zc))
        frame = ft.fuse(ring)
        self.add("HookKeeper_Frame", frame, "metal_frame", y)
        whip, core = self.whipping(y_toe - 1.5, y_loop - wr - 0.5, (y_toe, y_heel), half_w, tf, w["thread_coat"],
                                   w["trim_band"], w["shoulder_deg"], heel_taper=True)
        self.add("HookKeeper_Whip", one(whip.cut(core, ft, ring)), "thread", y)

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

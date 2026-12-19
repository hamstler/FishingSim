"""Bending of a rod blank (pure numpy): a tapered tube clamped at the fore grip (the game's BlankStart), loaded
at the tip. Gives the test curve (the tip load that turns the tip 80 degrees from the level handle, see TEST_ANGLE), the action (where
the blank bends), deflected shapes and the stiffness of RodBendModel's ten joints.

Geometry (the same profile rod_spin.SpinningRod.rb draws): outer diameter
    d(t) = d_tip + (d_butt - d_tip) (1 - t)^q,  t = s / L from the butt cap,
wall w(t) = w_butt + (w_tip - w_butt) t (thin walls of a rolled prepreg), a solid tip over its last solid_len mm
(trout, drop shot, quiver tips) of its own modulus. EI = E pi/64 (D^4 - (D - 2w)^4).

Large-deflection elastica, load hanging vertically from the tip of a rod held horizontally (how a test curve is
measured): dM/ds = -F cos(theta), dtheta/ds = M / EI, shot from the free tip (M = 0) to the clamp (theta = 0).
(W) everywhere: derived from the model, not measured on a real blank.
"""
import math

import numpy as np

LB = 4.4482216                # N per lbf
# laminate moduli along the blank (GPa), (W) typical of rod laminates (fibre ~55-60 %, some hoop plies)
MODULUS = {"glass": 32.0, "composite": 62.0, "carbon": 105.0, "carbon_im7": 120.0, "carbon_im8": 135.0,
           "carbon_hm": 150.0, "ash": 11.0}
DENSITY = {"glass": 1.95, "composite": 1.75, "carbon": 1.55, "carbon_im7": 1.55, "carbon_im8": 1.55,
           "carbon_hm": 1.55, "ash": 0.68}       # g/cm3
HANDLE = 580.0                # mm from the butt cap to BlankStart (the game's RodRig frame)
N = 240                       # elements along the bending part
# A dead load hanging from the tip of a level rod turns the tip towards 90 degrees only asymptotically (real tests
# reach 90 because the butt is raised or the line pulls at an angle): the model's test curve is the load that turns
# the tip 80 degrees (W).
TEST_ANGLE = 80.0


class Blank:
    def __init__(self, L, d_butt, d_tip, q, fibre, wall_butt_ratio=0.085, wall_tip=0.42, solid_len=0.0,
                 tip_fibre=None, quiver=None):
        """q: a taper exponent (the old one-formula profile) or (p, fm): the blank tapers gently to fm of the
        butt-to-tip difference at p of its length, then steeply to the tip (a fast blank turns late)."""
        self.L, self.db, self.dt, self.q = float(L), float(d_butt), float(d_tip), q
        if isinstance(q, (tuple, list)):
            pt, fm = q
            t = np.linspace(0.0, 1.0, 401)
            f = np.where(t < pt, 1.0 - (1.0 - fm) * t / pt, fm * (1.0 - t) / (1.0 - pt))
            k = np.exp(-0.5 * (np.linspace(-3, 3, 49)) ** 2)     # smooth the knee over ~ +-0.04 of the length
            fp = np.concatenate([2 * f[0] - f[24:0:-1], f, 2 * f[-1] - f[-2:-26:-1]])
            f = np.convolve(fp, k / k.sum(), mode="valid")
            self.shape_t, self.shape_f = t, np.clip(f, 0.0, 1.0)
        else:
            self.shape_t = None
        self.fibre, self.tip_fibre = fibre, tip_fibre or fibre
        self.wbr, self.wt, self.solid_len = wall_butt_ratio, wall_tip, solid_len
        # a quiver tip (feeders, pickers): solid, its own taper from the blank's diameter to quiver[1] over the
        # last quiver[0] mm, of tip_fibre (glass)
        self.quiver = quiver
        if quiver:
            self.solid_len = quiver[0]
        self.s = np.linspace(HANDLE, self.L, N + 1)          # nodes from BlankStart to the tip (mm from the butt)
        self.ds = (self.L - HANDLE) / N
        sm = 0.5 * (self.s[1:] + self.s[:-1])
        self.sm = sm
        self.D = self.diameter(sm)
        self.EI = self.stiffness(sm)

    def diameter(self, s):
        s = np.asarray(s, float)
        d = self.main_diameter(s)
        if self.quiver:
            lq, dq = self.quiver
            s0 = self.L - lq
            d0 = float(self.main_diameter(np.array(s0)))
            u = np.clip((s - s0) / lq, 0.0, 1.0)
            d = np.where(s > s0, d0 + (dq - d0) * u, d)
        return d

    def main_diameter(self, s):
        t = np.clip(np.asarray(s, float) / self.L, 0.0, 1.0)
        if self.shape_t is not None:
            return self.dt + (self.db - self.dt) * np.interp(t, self.shape_t, self.shape_f)
        return self.dt + (self.db - self.dt) * (1.0 - t) ** self.q

    def profile(self, n=41):
        """[[t, d]] samples of the outer diameter for the CAD generator (rod_spin.rb interpolates them)."""
        t = np.linspace(0.0, 1.0, n)
        return [[round(float(a), 4), round(float(d), 3)] for a, d in zip(t, self.diameter(t * self.L))]

    def wall(self, s):
        t = np.clip(np.asarray(s, float) / self.L, 0.0, 1.0)
        D = self.diameter(s)
        w = self.wbr * self.db + (self.wt - self.wbr * self.db) * t
        w = np.minimum(w, D / 2)
        if self.solid_len > 0:
            w = np.where(s >= self.L - self.solid_len, D / 2, w)
        return w

    def modulus(self, s):
        e = np.full(np.shape(s), MODULUS[self.fibre] * 1e3)
        if self.solid_len > 0:
            e = np.where(np.asarray(s) >= self.L - self.solid_len, MODULUS[self.tip_fibre] * 1e3, e)
        return e                                   # N/mm2

    def stiffness(self, s):
        D = self.diameter(s)
        Di = np.maximum(D - 2 * self.wall(s), 0.0)
        return self.modulus(s) * math.pi / 64.0 * (D ** 4 - Di ** 4)     # N mm2

    def mass_g(self):
        s = np.linspace(0, self.L, 600)
        D = self.diameter(s)
        Di = np.maximum(D - 2 * self.wall(s), 0.0)
        rho = np.where(s >= self.L - self.solid_len, DENSITY[self.tip_fibre], DENSITY[self.fibre]) if \
            self.solid_len > 0 else np.full_like(s, DENSITY[self.fibre])
        A = math.pi / 4 * (D ** 2 - Di ** 2)
        return float(np.trapezoid(A * rho * 1e-3, s))

    # ------------------------------------------------------------------ elastica

    def from_tip(self, F, alpha):
        """Integrates from the free tip (moment 0, angle alpha) back to the fore grip: dM/ds = -F cos(theta),
        dtheta/ds = M / EI. Returns the element angles (downwards positive), base first."""
        th = np.empty(N)
        t, M = alpha, 0.0
        for i in range(N - 1, -1, -1):
            # half step to the element's middle, then on to its lower end
            Mm = M + 0.5 * F * math.cos(t) * self.ds
            tm = t - 0.5 * Mm / self.EI[i] * self.ds
            th[i] = tm
            M = M + F * math.cos(tm) * self.ds
            t = t - Mm / self.EI[i] * self.ds
        return th, t                                  # t = the angle at the fore grip (must be 0)

    def shape(self, F):
        """Element angles under a vertical tip load F (N), rod held level: the tip angle that makes the clamped
        end level, by bisection."""
        if F <= 0:
            return np.zeros(N)
        lo, hi = 0.0, math.pi
        for _ in range(40):
            mid = 0.5 * (lo + hi)
            _, base = self.from_tip(F, mid)
            if base > 0:
                hi = mid
            else:
                lo = mid
        return self.from_tip(F, 0.5 * (lo + hi))[0]

    def test_curve(self):
        """Tip load (N) that turns the tip TEST_ANGLE from the handle: with the tip at that angle the clamped end's
        angle falls as the load grows; bisect it to 0."""
        a = math.radians(TEST_ANGLE)
        lo, hi = 0.0, 1.0
        while self.from_tip(hi, a)[1] > 0 and hi < 1e5:
            lo, hi = hi, hi * 2
        for _ in range(50):
            mid = 0.5 * (lo + hi)
            if self.from_tip(mid, a)[1] > 0:
                lo = mid
            else:
                hi = mid
        return 0.5 * (lo + hi)

    def points(self, th):
        x = np.concatenate([[0.0], np.cumsum(np.cos(th) * self.ds)])
        y = np.concatenate([[0.0], -np.cumsum(np.sin(th) * self.ds)])
        return x, y

    def action(self, F):
        """Where the blank bends at load F: the share of the total rotation taken by the top third, and the point
        (fraction of the bending length from the fore grip) by which half the rotation is reached."""
        th = self.shape(F)
        tot = th[-1]
        n3 = int(N * 2 / 3)
        top = 1.0 - th[n3] / tot
        half = float(np.searchsorted(th, 0.5 * tot)) / N
        return top, half, th

    def joints(self, n=10):
        """RodBendModel's joints: each section's rotational stiffness k = EI_harm / length (N m / rad)."""
        k = []
        per = N // n
        for i in range(n):
            e = self.EI[i * per:(i + 1) * per]
            harm = len(e) / np.sum(1.0 / e)
            k.append(harm / (per * self.ds) / 1000.0)
        return k


# Action (W): calibrated on the benchmark rod (2.7 m, 10-30 g, d 12.4/1.7 mm): the tip diameter (x the benchmark's
# 1.7 mm, scaled with the rod's size) and the taper exponent that keep its butt at 12.4 mm and its test curve
# (0.905 lb) while the top third takes 80 / 72 / 64 / 55 / 46 % of the rotation under a light load (10 % of the
# test curve). A slow blank has a thicker tip and a convex taper (the butt thins early: the whole rod works).
ACTION_SHAPE = {"ExtraFast": (0.5, 0.78), "Fast": (0.85, 0.92), "ModerateFast": (1.2, 1.14),
                "Moderate": (1.5, 1.41), "Slow": (1.8, 1.79)}
ACTION_TOP = {"ExtraFast": 0.80, "Fast": 0.72, "ModerateFast": 0.64, "Moderate": 0.55, "Slow": 0.46}
BENCH_TC_LB, BENCH_L, BENCH_DT = 0.905, 2700.0, 1.7
WALL_RATIO = {"glass": 0.12, "composite": 0.1, "ash": 0.5}          # butt wall / butt diameter, default 0.085


SEAT_S, SEAT_D = 360.0, 16.6       # the seat's thread core (17.4 mm) starts 352 mm from the butt: the blank under it
WALL_MAX = 0.16                    # thickest wall / butt diameter before the rod is left softer than rated


def light_top(b, tc_N):
    th = b.shape(0.1 * tc_N)
    return 1.0 - th[int(N * 2 / 3)] / th[-1]


def solve_blank(L, tc_N, action, fibre, dt_range=(0.8, 5.0), db_max=22.0, tip="tubular", quiver_tip=None):
    """The blank for a rated test curve and action (W).

    Tip diameter: the action's share of the benchmark's 1.7 mm, scaled self-similarly with the rod (k^4 ~ test
    curve x length^2), within the family's limits. Then, for a taper exponent q, the butt diameter that gives the
    test curve (limited so the blank still passes the reel seat's thread core, then a thicker wall up to WALL_MAX);
    q is searched so the top third takes the action's share of the rotation (ACTION_TOP). A solid tip (350 mm, same
    fibre) bends with it; a quiver tip is left out of the solve (the blank's power is rated with its stiffest tip)
    and fitted afterwards (b.base keeps the tubular blank). Returns the blank; b.capped = the test curve it reaches
    / the rated one when the handle's limits leave it softer."""
    f, q0 = ACTION_SHAPE[action]
    target = ACTION_TOP[action]
    k = ((tc_N / LB) / BENCH_TC_LB * (L / BENCH_L) ** 2) ** 0.25
    dt = float(np.clip(BENCH_DT * f * k, *dt_range))
    wr0 = WALL_RATIO.get(fibre, 0.085)
    solid = 350.0 if tip == "solid" else 0.0
    wt = min(0.42 * max(1.0, dt / 1.7), dt / 2)

    def build(q):
        dbm = min(db_max, dt + (SEAT_D - dt) / (1.0 - SEAT_S / L) ** q)
        make = lambda db, wr: Blank(L, db, dt, q, fibre, wr, wt, solid)  # noqa: E731
        wr = wr0
        while make(dbm, wr).test_curve() < tc_N and wr < WALL_MAX and fibre != "ash":
            wr = min(WALL_MAX, wr * 1.12)
        top_b = make(dbm, wr)
        tc_top = top_b.test_curve()
        if tc_top < tc_N:
            top_b.capped = round(tc_top / tc_N, 3)
            return top_b
        lo, hi = dt + 1.0, dbm
        for _ in range(22):
            mid = 0.5 * (lo + hi)
            if make(mid, wr).test_curve() < tc_N:
                lo = mid
            else:
                hi = mid
        bb = make(0.5 * (lo + hi), wr)
        bb.capped = None
        return bb

    def score(bb):
        # first reach the rated test curve (a rod the handle leaves softer: the stiffest taper), then the action
        return abs(light_top(bb, tc_N) - target) + (1.0 + 3.0 * (1.0 - bb.capped) if bb.capped else 0.0)
    qs = sorted(set([round(float(v), 3) for v in np.linspace(0.45, 2.6, 12)] + [q0]))
    cands = [(score(bb), q, bb) for q in qs for bb in [build(q)]]
    cands.sort(key=lambda c: c[0])
    best = cands[0]
    step = 0.1
    for _ in range(4):
        for q in (best[1] - step, best[1] + step):
            if q > 0.3:
                bb = build(q)
                sc = score(bb)
                if sc < best[0]:
                    best = (sc, q, bb)
        step /= 2
    b = best[2]
    if tip == "quiver" and quiver_tip:
        base = b
        b = Blank(L, base.db, dt, base.q, fibre, base.wbr, base.wt, 0.0, "glass", quiver=quiver_tip)
        b.base, b.capped = base, base.capped
    return b


def quiver_rating_oz(b):
    """A quiver tip's rating (W): the load that would turn its end 45 degrees in small-deflection theory, the
    quiver clamped at its base (oz)."""
    if not b.quiver:
        return None
    lq = b.quiver[0]
    s = np.linspace(b.L - lq, b.L, 200)
    sm = 0.5 * (s[1:] + s[:-1])
    D = b.diameter(sm)
    EI = MODULUS[b.tip_fibre] * 1e3 * math.pi / 64.0 * D ** 4
    rot_per_N = float(np.sum((b.L - sm) / EI * np.diff(s)))
    return round(math.radians(45) / rot_per_N / 9.80665 * 1000 / 28.3495, 2)


def classify(top):
    """The action word for a top-third share (the calibration's midpoints)."""
    for name, lim in (("ExtraFast", 0.76), ("Fast", 0.68), ("ModerateFast", 0.595), ("Moderate", 0.505)):
        if top >= lim:
            return name
    return "Slow"


def bend_report(b, tc_N=None):
    """Everything the catalogue keeps about a blank's bending (all (W))."""
    tc = tc_N or b.test_curve()
    base = getattr(b, "base", b)            # a quiver rod's action is its blank's (rated with the stiffest tip)
    th = base.shape(0.1 * tc)
    top = 1.0 - th[int(N * 2 / 3)] / th[-1]
    half = float(np.searchsorted(th, 0.5 * th[-1])) / N
    thq = b.shape(0.1 * tc)
    top_q = 1.0 - thq[int(N * 2 / 3)] / thq[-1]
    curves = {}
    for frac in (0.25, 0.5, 1.0):
        x, y = b.points(b.shape(frac * tc))
        idx = np.linspace(0, N, 25).astype(int)
        curves["%d" % int(frac * 100)] = [[round(float(x[i]) / 1000, 4), round(float(y[i]) / 1000, 4)] for i in idx]
    return {
        "test_curve_N": round(tc, 3), "test_curve_lb": round(tc / LB, 3), "test_curve_kg": round(tc / 9.80665, 3),
        "test_angle_deg": TEST_ANGLE,
        "top_third_share": round(float(top), 3), "half_rotation_point": round(half, 3),
        "action_measured": classify(top),
        "butt_diameter": round(b.db, 2), "tip_diameter": round(float(b.diameter(np.array(b.L))), 2),
        "taper_exponent": round(float(b.q), 3),
        "wall_butt": round(b.wbr * b.db, 3), "wall_tip": round(min(b.wt, b.dt / 2), 3),
        "solid_tip_mm": b.solid_len, "fibre": b.fibre, "tip_fibre": b.tip_fibre,
        "quiver": [round(v, 1) for v in b.quiver] if b.quiver else None, "quiver_rating_oz": quiver_rating_oz(b),
        "top_third_share_with_quiver": round(float(top_q), 3) if b.quiver else None,
        "test_curve_reached": getattr(b, "capped", None) or 1.0,
        "blank_mass_g": round(b.mass_g(), 1),
        "joint_stiffness_Nm_per_rad": [round(float(k), 3) for k in b.joints()],
        "ei_Nm2": [round(float(e) * 1e-6, 5) for e in b.EI[:: N // 24]],
        "curves_m": curves,
    }

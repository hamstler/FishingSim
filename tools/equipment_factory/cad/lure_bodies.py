"""Lure bodies (mm, lure frame: +Y up, +Z nose, +X left).

  HardBody     a moulded/turned body as a parametric surface: stations of (top, bottom, half width, section exponent)
               along the length, smooth (PCHIP) between them, elliptically rounded ends, a cupped mouth (poppers),
               eye dimples; UV = (along, round) for the painted skin
  SoftBody     soft plastic: the same surface with moulded rings, a thin wrist and a paddle (kopyto)
  blank()      a stamped metal or polycarbonate blank (B-rep, build123d): outline, holes, rounded edges
  press()      forms a flat blank onto a dished mid-surface along the normals (how spoons and blades are made)
  lathe_part() a turned/moulded part of revolution (spinner bodies, beads, jig heads), B-rep with a through hole
"""
import math

import numpy as np

from cad.lure_mesh import Mesh, grid, merge, from_shape


# ------------------------------------------------------------------ interpolation

def pchip(x, y, xq):
    """Monotone cubic interpolation (Fritsch-Carlson), no overshoot between stations."""
    x = np.asarray(x, float)
    y = np.asarray(y, float)
    xq = np.asarray(xq, float)
    h = np.diff(x)
    dlt = np.diff(y) / h
    n = len(x)
    m = np.zeros(n)
    m[0], m[-1] = dlt[0], dlt[-1]
    for k in range(1, n - 1):
        if dlt[k - 1] * dlt[k] <= 0:
            m[k] = 0
        else:
            w1 = 2 * h[k] + h[k - 1]
            w2 = h[k] + 2 * h[k - 1]
            m[k] = (w1 + w2) / (w1 / dlt[k - 1] + w2 / dlt[k])
    idx = np.clip(np.searchsorted(x, xq) - 1, 0, n - 2)
    t = (xq - x[idx]) / h[idx]
    h00 = 2 * t ** 3 - 3 * t ** 2 + 1
    h10 = t ** 3 - 2 * t ** 2 + t
    h01 = -2 * t ** 3 + 3 * t ** 2
    h11 = t ** 3 - t ** 2
    return h00 * y[idx] + h10 * h[idx] * m[idx] + h01 * y[idx + 1] + h11 * h[idx] * m[idx + 1]


def end_round(t, t0, t1, a, b, power=0.5):
    """1 inside, falling elliptically to 0 at t = t0 over a (nose) and at t = t1 over b (tail)."""
    f = np.ones_like(t)
    if a > 0:
        s = np.clip((t - t0) / a, 0, 1)
        f *= (1 - (1 - s) ** 2) ** power
    if b > 0:
        s = np.clip((t1 - t) / b, 0, 1)
        f *= (1 - (1 - s) ** 2) ** power
    return f


# ------------------------------------------------------------------ hard bodies

class HardBody:
    """stations: list of (t, top, bottom, half_width, exponent) in units of the length L (t 0 nose .. 1 tail; bottom
    negative). The body's axis runs along -Z from the nose at z = nose_z."""

    def __init__(self, length, stations, nose_round=0.06, tail_round=0.02, nose_z=0.0, cup=None):
        self.L = float(length)
        st = np.array(stations, float)
        self.t = st[:, 0]
        self.top = st[:, 1]
        self.bot = st[:, 2]
        self.hw = st[:, 3]
        self.ex = st[:, 4]
        self.nose_round = nose_round
        self.tail_round = tail_round
        self.nose_z = nose_z
        self.cup = cup              # popper mouth: dict(depth (of L), rim (of the local half size))
        self.dimples = []           # (t, phi, radius_mm, depth_mm)
        self.slots = []             # plate pockets (lip): see add_slot
        self.gill = None            # moulded gill cover: dict(u, bulge, height mm, edge (of L))

    def sizes(self, t):
        t = np.asarray(t, float)
        f = end_round(t, 0.0, 1.0, 0.0 if self.cup else self.nose_round, self.tail_round)
        top = pchip(self.t, self.top, t) * f * self.L
        bot = pchip(self.t, self.bot, t) * f * self.L
        hw = pchip(self.t, self.hw, t) * f * self.L
        ex = pchip(self.t, self.ex, t)
        return top, bot, hw, ex

    def section(self, top, bot, hw, ex, phi):
        """phi 0 = top, increasing towards +X (the left side), pi = belly."""
        c, s = np.cos(phi), np.sin(phi)
        ac = np.abs(c) ** (2.0 / ex)
        as_ = np.abs(s) ** (2.0 / ex)
        y = np.where(c >= 0, top * ac, bot * ac)
        x = hw * np.sign(s) * as_
        return x, y

    def point(self, t, phi):
        top, bot, hw, ex = self.sizes(np.atleast_1d(t))
        x, y = self.section(top, bot, hw, ex, np.atleast_1d(phi))
        z = self.nose_z - np.atleast_1d(t) * self.L
        p = np.stack([x, y, z], -1)
        return p[0] if np.ndim(t) == 0 else p

    def normal(self, t, phi, eps=1e-3):
        a = self.point(t, phi - eps)
        b = self.point(t, phi + eps)
        c = self.point(max(t - eps, 1e-4), phi)
        d = self.point(min(t + eps, 1 - 1e-4), phi)
        n = np.cross(b - a, d - c)
        n /= np.linalg.norm(n)
        cen = np.array([0, 0.5 * (self.sizes(np.array([t]))[0][0] + self.sizes(np.array([t]))[1][0]), a[2]])
        if n @ (a - cen) < 0:
            n = -n
        return n

    def phi_at_height(self, t, h):
        """The side angle (on +X) whose point lies at h x the local half height above the centre line."""
        top, bot, hw, ex = self.sizes(np.array([t]))
        c = abs(h) ** (ex[0] / 2.0)
        phi = math.acos(min(1.0, c))
        return phi if h >= 0 else math.pi - phi

    def relief(self, P, T, phi):
        """Moulded relief on the side surface P (rows along t, columns round phi): the gill cover stands `height` mm
        proud of the body ahead of its edge, an arc convex towards the tail (u = u0 + bulge sin^2 phi) that fades out
        towards the back and the belly."""
        if not self.gill:
            return P
        g = self.gill
        T = np.broadcast_to(np.asarray(T, float).reshape(len(P), -1), P.shape[:2])
        ph = np.broadcast_to(phi[None, :], P.shape[:2])
        ug = g["u"] + g.get("bulge", 0.05) * np.sin(ph) ** 2
        e = g.get("edge", 0.0045)
        ahead = np.clip((ug - T) / e, 0, 1)
        ahead = ahead * ahead * (3 - 2 * ahead)
        # only on the head: fade in from the snout over the first 40 % of the cover
        ahead = ahead * np.clip((T - g.get("from", 0.04)) / 0.05, 0, 1)
        side = np.clip((0.86 - np.abs(np.cos(ph))) / 0.25, 0, 1)
        h = g.get("height", 0.12) * ahead * side
        top, bot, hw, ex = self.sizes(T[:, 0])
        yc = (0.5 * (top + bot))[:, None]
        rx, ry = P[..., 0], P[..., 1] - yc
        rr = np.maximum(np.hypot(rx, ry), 1e-6)
        out = P.copy()
        out[..., 0] += h * rx / rr
        out[..., 1] += h * ry / rr
        return out

    def add_dimple(self, t, phi, radius, depth):
        self.dimples.append((t, phi, radius, depth))

    def add_slot(self, centre, e_width, e_normal, e_in, half_width, half_thick, depth, reach=3.0, soft=0.12):
        """A moulded pocket for a plate (the lip): the surface within half_thick of the plate's mid-plane
        (normal e_normal through centre) and half_width across it (along e_width), within reach of the centre
        along the plate (e_in, pointing into the body), is pushed depth mm into the body along e_in, so the plate
        stands in a slot a little wider than itself instead of piercing a smooth skin."""
        self.slots.append(tuple(np.asarray(v, float) for v in (centre, e_width, e_normal, e_in))
                          + (half_width, half_thick, depth, reach, soft))

    def apply_slots(self, G):
        for (c, ew, en, ei, a, b, d, reach, sw) in self.slots:
            q = G - c
            sx, sn, si = q @ ew, q @ en, q @ ei

            def box(v, h):
                m = np.clip((h + sw - np.abs(v)) / (2 * sw), 0, 1)
                return m * m * (3 - 2 * m)
            m = box(sx, a) * box(sn, b) * box(si, reach)
            G = G + (m * d)[..., None] * ei
        return G

    def mesh(self, nu=240, nv=112, t0=0.0, t1=1.0, round0=None, round1=None, mat="body_paint", name="Body"):
        """The surface from t0 to t1. round0/round1 (in units of L) round a cut end (segments of a jointed body)."""
        s = np.linspace(0, 1, nu)
        t = t0 + (t1 - t0) * (0.5 - 0.5 * np.cos(math.pi * s))
        top, bot, hw, ex = self.sizes(t)
        if round0 or round1:
            f = end_round(t, t0, t1, round0 or 0.0, round1 or 0.0)
            top, bot, hw = top * f, bot * f, hw * f
        phi = np.linspace(0, 2 * math.pi, nv, endpoint=False)
        X, Y = self.section(top[:, None], bot[:, None], hw[:, None], ex[:, None], phi[None, :])
        Z = np.broadcast_to((self.nose_z - t * self.L)[:, None], X.shape)
        P = np.stack([X, Y, Z], -1)
        P = self.relief(P, t, phi)
        rows_pre = []
        if self.cup and t0 == 0.0:
            # the cupped mouth: from the centre of the cup out to the rim (row 0 of the body)
            depth = self.cup["depth"] * self.L
            k = 28
            cup = []
            for j in range(k):
                q = j / (k - 1)                   # 0 centre .. 1 rim
                rim = P[0]
                c0 = np.array([0, 0.5 * (top[0] + bot[0]) * 0.9, self.nose_z])
                pt = c0 + (rim - c0) * q
                pt[..., 2] = self.nose_z - depth * (1 - q ** 2) ** 1.0
                cup.append(pt)
            # a rounded lip: push the first body rows back a little
            rows_pre = cup
        G = np.concatenate([np.array(rows_pre), P], 0) if rows_pre else P
        nu_all = len(G)
        # eye dimples: push the surface in along its normal
        for (td, pd, rd, dd) in self.dimples:
            cpt = self.point(td, pd)
            nrm = self.normal(td, pd)
            dist = np.linalg.norm(G - cpt, axis=-1)
            w = np.clip(1 - (dist / rd) ** 2, 0, 1) ** 2
            G = G - (w * dd)[..., None] * nrm
        G = self.apply_slots(G)
        u_all = np.concatenate([np.zeros(len(rows_pre)), t]) if rows_pre else t
        uu, vv = np.meshgrid(u_all, np.linspace(0, 1, nv + 1), indexing="ij")
        pole_s = not rows_pre and t0 == 0.0 and not round0 and self.nose_round > 0
        pole_s = pole_s or bool(round0) or bool(rows_pre)
        pole_e = (t1 == 1.0 and self.tail_round > 0) or bool(round1)
        m = grid(G, True, pole_s, pole_e, np.stack([uu, vv], -1))
        if m.volume() < 0:
            m.F = m.F[:, ::-1]
        m.mat, m.name = mat, name
        return m


    def segment_mesh(self, t0, t1, cut0=None, cut1=None, nu=200, nv=112, edge_r=0.6, ncap=14, mat="body_paint",
                     name="Seg"):
        """One segment of a jointed body whose cut ends follow the joint's faces instead of shrinking the section.

        cut0 (front end) / cut1 (rear end): None = the body's own end (nose/tail rounding, or a flat end with a small
        rounded edge when the body is still full there), or dict(zh, R, side) = the face is a vertical cylinder of
        radius R about the hinge axis (x = 0, z = zh): side "convex" keeps the part with z <= zh + sqrt(R^2 - x^2)
        (the rear segment's rounded nose), "concave" keeps z >= zh + sqrt(R^2 - x^2) (the front segment's socket).
        Yawing about the hinge keeps the gap between a convex face of R and a concave face of R + gap constant.
        edge_r (mm) rounds the edge between the side and a cut face."""
        L = self.L
        phi = np.linspace(0, 2 * math.pi, nv, endpoint=False)

        def side(t):
            top, bot, hw, ex = self.sizes(np.atleast_1d(t))
            x, y = self.section(top[:, None], bot[:, None], hw[:, None], ex[:, None], phi[None, :])
            return x, y, top, bot

        def face_z(cut, x):
            return cut["zh"] + np.sqrt(np.maximum(cut["R"] ** 2 - x ** 2, 0.0))

        def t_on_face(cut, t_guess):
            """Per column: the t where the body's side meets the cut face (bisection, z decreases with t)."""
            lo = np.full(nv, max(t_guess - 0.15, 0.0))
            hi = np.full(nv, min(t_guess + 0.15, 1.0))
            for _ in range(40):
                mid = 0.5 * (lo + hi)
                top, bot, hw, ex = self.sizes(mid)
                x, _ = self.section(top, bot, hw, ex, phi)
                f = (self.nose_z - mid * L) - face_z(cut, x)          # > 0: in front of the face
                lo = np.where(f > 0, mid, lo)
                hi = np.where(f > 0, hi, mid)
            return 0.5 * (lo + hi)

        ta = t_on_face(cut0, t0) if cut0 else np.full(nv, t0)
        tb = t_on_face(cut1, t1) if cut1 else np.full(nv, t1)
        s = np.linspace(0, 1, nu)
        w = 0.5 - 0.5 * np.cos(math.pi * s)
        T = ta[None, :] + (tb - ta)[None, :] * w[:, None]               # (nu, nv)
        top, bot, hw, ex = self.sizes(T.ravel())
        top, bot, hw, ex = (a.reshape(T.shape) for a in (top, bot, hw, ex))
        X, Y = self.section(top, bot, hw, ex, phi[None, :])
        Z = self.nose_z - T * L
        yc = 0.5 * (top + bot)
        # round the edges at cut ends: pull the side in towards the section's centre within edge_r of the face
        flat0 = cut0 is None and (t0 > 0.0 or self.cup is None and self.nose_round <= 0)
        flat1 = cut1 is None and (t1 < 1.0 or self.tail_round <= 0)
        for cut, flat, zend in ((cut0, flat0, Z[0]), (cut1, flat1, Z[-1])):
            if not (cut or flat):
                continue
            d = np.abs(Z - zend[None, :]) / edge_r
            ins = edge_r * (1 - np.sqrt(np.clip(1 - (1 - np.clip(d, 0, 1)) ** 2, 0, 1)))
            rad = np.maximum(np.hypot(X, Y - yc), 1e-6)
            k = np.maximum(1 - ins / rad, 0.0)
            X, Y = X * k, yc + (Y - yc) * k
        P = self.relief(np.stack([X, Y, Z], -1), T, phi)
        UV = np.stack([T, np.broadcast_to(np.linspace(0, 1, nv + 1)[None, :-1], T.shape)], -1)

        def cap(row, uvrow, cut, centre_z, inward):
            """Rows from the edge loop to the face's centre, on the face. cut["slot"] = dict(h, xw, depth, soft) cuts
            a horizontal slot into the face round its centre height (the link's pocket: the wire of the other
            segment's eye swings in it), `inward` = the z direction into this segment."""
            c = row.mean(axis=0)
            c[2] = centre_z
            slot = cut.get("slot") if cut else None
            n = ncap * 3 if slot else ncap
            rows, uvs = [], []
            for j in range(1, n + 1):
                q = 1 - j / n
                pr = c + (row - c) * q
                if cut:
                    pr[:, 2] = face_z(cut, pr[:, 0])
                else:
                    pr[:, 2] = row[:, 2]
                if slot:
                    sw = slot.get("soft", 0.25)
                    my = np.clip((slot["h"] / 2 + sw - np.abs(pr[:, 1] - c[1])) / (2 * sw), 0, 1)
                    mx = np.clip((slot["xw"] + sw - np.abs(pr[:, 0])) / (2 * sw), 0, 1)
                    m = (my * my * (3 - 2 * my)) * (mx * mx * (3 - 2 * mx))
                    pr[:, 2] += inward * slot["depth"] * m
                rows.append(pr)
                uvs.append(uvrow)
            return rows, uvs
        if cut0:
            P[0, :, 2] = face_z(cut0, P[0, :, 0])
        if cut1:
            P[-1, :, 2] = face_z(cut1, P[-1, :, 0])
        rows = list(P)
        uvr = list(UV)
        pole0 = pole1 = False
        if cut0 or flat0:
            cr, cu = cap(P[0], UV[0], cut0, face_z(cut0, np.array([0.0]))[0] if cut0 else P[0, 0, 2], -1.0)
            rows = cr[::-1] + rows
            uvr = cu[::-1] + uvr
            pole0 = True
        else:
            pole0 = True       # the nose's own rounding ends in a point
        if cut1 or flat1:
            cr, cu = cap(P[-1], UV[-1], cut1, face_z(cut1, np.array([0.0]))[0] if cut1 else P[-1, 0, 2], 1.0)
            rows = rows + cr
            uvr = uvr + cu
            pole1 = True
        else:
            pole1 = True
        G = np.array(rows)
        # eye dimples, as in mesh()
        for (td, pd, rd, dd) in self.dimples:
            cpt = self.point(td, pd)
            nrm = self.normal(td, pd)
            dist = np.linalg.norm(G - cpt, axis=-1)
            wgt = np.clip(1 - (dist / rd) ** 2, 0, 1) ** 2
            G = G - (wgt * dd)[..., None] * nrm
        G = self.apply_slots(G)
        uv = np.array(uvr)
        uv = np.concatenate([uv, np.stack([uv[:, :1, 0], np.ones((len(uv), 1))], -1)], 1)
        m = grid(G, True, pole0, pole1, uv)
        if m.volume() < 0:
            m.F = m.F[:, ::-1]
        m.mat, m.name = mat, name
        return m


# ------------------------------------------------------------------ soft bodies

class SoftBody(HardBody):
    """Soft plastic: a HardBody with moulded rings over [ring_t0, ring_t1] (count, depth as a share of the local
    radius), a thin wrist and a paddle tail (built separately by paddle())."""

    def __init__(self, length, stations, rings=None, **kw):
        super().__init__(length, stations, **kw)
        self.rings = rings

    def sizes(self, t):
        top, bot, hw, ex = super().sizes(t)
        if self.rings:
            r = self.rings
            t = np.asarray(t, float)
            u = (t - r["t0"]) / (r["t1"] - r["t0"])
            inside = (u > 0) & (u < 1)
            # rounded rings with sharper grooves: 1 - depth * groove(phase)
            ph = (u * r["count"]) % 1.0
            groove = np.exp(-((ph - 0.5) / r.get("width", 0.16)) ** 2)
            fade = np.clip(np.minimum(u, 1 - u) / 0.04, 0, 1)
            k = 1 - np.where(inside, r["depth"] * groove * fade, 0.0)
            top, bot, hw = top * k, bot * k, hw * k
        return top, bot, hw, ex


def paddle(centre, width, height, thick, tilt_deg=0.0, nv=72, nr=20, mat="soft_plastic", name="Paddle"):
    """A paddle (kopyto): a thick rounded disc facing backwards (-Z) whose outline is a hoof (flatter top, fuller
    bottom); edges rounded like a moulded soft bait. centre = middle of the disc."""
    c = np.asarray(centre, float)
    phi = np.linspace(0, 2 * math.pi, nv, endpoint=False)
    # hoof outline in (x, y): superellipse, fuller below
    ox = (width / 2) * np.sign(np.sin(phi)) * np.abs(np.sin(phi)) ** (2 / 2.6)
    oy = np.where(np.cos(phi) > 0, 0.42, 0.58) * height * np.sign(np.cos(phi)) * np.abs(np.cos(phi)) ** (2 / 2.4)
    oy = oy + height * 0.08
    rows = []
    # a lens through the thickness: from the back face centre round the rim to the front face centre
    for j in range(nr + 1):
        a = math.pi * j / nr                       # 0 back pole .. pi front pole
        rad = math.sin(a) ** 0.35
        z = -math.cos(a) * thick / 2
        rows.append(np.stack([ox * rad, oy * rad, np.full(nv, z)], -1))
    G = np.array(rows)
    # tilt about X (the paddle's bottom forwards)
    tl = math.radians(tilt_deg)
    R = np.array([[1, 0, 0], [0, math.cos(tl), -math.sin(tl)], [0, math.sin(tl), math.cos(tl)]])
    G = G @ R.T + c
    m = grid(G, True, True, True)
    if m.volume() < 0:
        m.F = m.F[:, ::-1]
    m.mat, m.name = mat, name
    return m


# ------------------------------------------------------------------ stamped blanks (B-rep)

# half-width of each outline kind over the length (u 0 front .. 1 rear): 0.5 x width x sin(pi u^a)^b
OUTLINES = {"classic": (0.78, 0.62), "narrow": (0.85, 0.72), "wide": (0.9, 0.5), "round_blade": (0.72, 0.5),
            "willow_blade": (1.0, 0.85)}


def outline_halfwidth(u, kind):
    """The outline's half-width as a share of the width at u (0 front .. 1 rear)."""
    a, b = OUTLINES[kind]
    return 0.5 * np.sin(math.pi * np.asarray(u, float) ** a) ** b


def outline_spoon(length, width, kind="classic", n=120):
    """A spoon/blade outline in the plate's XY plane: length along -Y from y = 0 (the front), width along X.
    kind: classic (teardrop, widest behind the middle), narrow, wide, round_blade (French), willow_blade."""
    if kind not in OUTLINES:
        raise ValueError(kind)
    u = 0.5 - 0.5 * np.cos(np.linspace(0, math.pi, n))
    hw = width * outline_halfwidth(u, kind)
    y = -u * length
    right = np.stack([hw, y], 1)
    left = np.stack([-hw[::-1], y[::-1]], 1)
    P = np.concatenate([right[:-1], left[:-1]], 0)
    return P


def refine(mesh, max_edge, rounds=12):
    """Splits every edge longer than max_edge at its middle (shared edges once, so the mesh stays watertight) and
    re-triangulates each triangle by its split edges (1 -> 2, 3 or 4), until none is longer. For a flat face whose
    tessellation spans it with long chords (OCC leaves a planar face with few inner points): press() moves only
    vertices, so a chord 22 mm long stayed a straight line across the cup."""
    V = [tuple(v) for v in mesh.V]
    F = mesh.F.copy()
    for _ in range(rounds):
        Va = np.asarray(V)
        e = np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]])
        ln = np.linalg.norm(Va[e[:, 0]] - Va[e[:, 1]], axis=1)
        if not (ln > max_edge).any():
            break
        mid = {}
        for (a, b), l in zip(e, ln):
            if l > max_edge:
                k = (a, b) if a < b else (b, a)
                if k not in mid:
                    mid[k] = len(V)
                    V.append(tuple((Va[a] + Va[b]) / 2))
        out = []
        for a, b, c in F:
            ab = mid.get((a, b) if a < b else (b, a))
            bc = mid.get((b, c) if b < c else (c, b))
            ca = mid.get((c, a) if c < a else (a, c))
            n = (ab is not None) + (bc is not None) + (ca is not None)
            if n == 0:
                out.append((a, b, c))
            elif n == 3:
                out += [(a, ab, ca), (ab, b, bc), (ca, bc, c), (ab, bc, ca)]
            elif n == 1:
                if ab is not None:
                    out += [(a, ab, c), (ab, b, c)]
                elif bc is not None:
                    out += [(a, b, bc), (a, bc, c)]
                else:
                    out += [(a, b, ca), (ca, b, c)]
            else:
                # two split edges: the corner between them cut off, the rest a quad split along a diagonal
                if ca is None:
                    out += [(ab, b, bc), (a, ab, bc), (a, bc, c)]
                elif ab is None:
                    out += [(bc, c, ca), (b, bc, ca), (b, ca, a)]
                else:
                    out += [(ca, a, ab), (c, ca, ab), (c, ab, b)]
        F = np.array(out, np.int64)
    m = mesh.copy()
    m.V = np.asarray(V, float)
    m.F = F
    return m


def blank(outline, thickness, holes=(), edge_r=None, tol=0.006, ang=0.1, max_edge=None):
    """A flat blank: the closed outline (XY, mm) extruded over z in [0, thickness], round holes (x, y, d) cut through,
    edges rounded with edge_r (default 0.35 x thickness). max_edge (mm): long edges split (refine) so a later
    press() forms the cup across the flat faces. Returns the Mesh and the solid."""
    from build123d import Plane, extrude, Cylinder, Location, Face, Wire, Edge, Vector
    from cad.shapes import closed_splines, try_fillet
    pts = [(float(x), float(y), 0.0) for x, y in outline]
    w = closed_splines(pts, 8)
    f = Face(w)
    solid = extrude(f, amount=thickness)
    for (hx, hy, hd) in holes:
        cyl = Cylinder(hd / 2, thickness * 4).moved(Location((hx, hy, thickness / 2)))
        solid = solid - cyl
    r = edge_r if edge_r is not None else 0.35 * thickness
    if r > 0:
        # only the outline's and the holes' edges on the two flat faces (the spline joints between the side faces
        # are tangent seams, not edges to round)
        flat = [e for e in solid.edges() if e.bounding_box().size.Z < 1e-6]
        solid, ok = try_fillet(solid, flat, r, "blank")
        if not ok:
            solid, ok = try_fillet(solid, flat, r * 0.6, "blank")
    m = from_shape(solid, tol, ang)
    # build123d extrudes this face along -Z (the outline winds clockwise), so the solid lies in z [-t, 0]: moved to
    # z [0, t] as press() and the plate frames expect. Up to 0.5.0 it was not, and every stamped plate (spoons,
    # spinner blades, wobbler lips) sat one thickness below the mid-surface its holes and rings are placed on
    # (found by the v0.6 game-distance check: the rebuilt LOD plates, made right, did not match the hero).
    zmin = float(m.V[:, 2].min())
    if abs(zmin + thickness) < 0.05 * thickness:
        m.V[:, 2] -= zmin
        solid = solid.moved(Location((0, 0, -zmin)))
    if max_edge:
        m = refine(m, max_edge)
    return m, solid


def blank_lod(outline, thickness, n_around, n_rings):
    """A game-LOD blank with the same outline as blank(): the outline resampled by arc length to n_around points,
    each face a fan of n_rings rings shrinking to the centroid (evenly spread vertices, so press() keeps the cup and
    a mirror face reflects smoothly); the last but one ring lies 0.6 x thickness inside the outline (an edge strip:
    the outline's vertices are shared with the rim and their normals lean 45 deg out, which tilted the bake rays
    over the whole last ring and baked it black), then a square rim. No holes (under a pixel at LOD2-3: the bake rays find no metal
    there and leave the hole dark). Same frame and z range as blank() (z [0, t])."""
    P = np.asarray(outline, float)
    seg = np.linalg.norm(np.roll(P, -1, 0) - P, axis=1)
    s = np.concatenate([[0], np.cumsum(seg)])
    # both tips kept (front = the first point, rear = the farthest back): an even resampling cut the rear tip,
    # 1.2 mm off a 65 mm spoon
    tip = int(np.argmin(P[:, 1]))
    half = n_around // 2
    q = np.concatenate([np.linspace(0, s[tip], half, endpoint=False),
                        np.linspace(s[tip], s[-1], n_around - half, endpoint=False)])
    Pc = np.concatenate([P, P[:1]], 0)
    O = np.stack([np.interp(q, s, Pc[:, 0]), np.interp(q, s, Pc[:, 1])], 1)
    c = O.mean(axis=0)
    r_mean = float(np.mean(np.linalg.norm(O - c, axis=1)))
    n_rings = max(3, n_rings)
    rings = [(k / (n_rings - 1)) ** 0.85 for k in range(1, n_rings - 1)] + [1.0 - 0.6 * thickness / r_mean, 1.0]
    V, F = [], []
    for z, up in ((thickness, True), (0.0, False)):
        base = len(V)
        V.append([c[0], c[1], z])
        for f in rings:
            for p in O:
                V.append([c[0] + (p[0] - c[0]) * f, c[1] + (p[1] - c[1]) * f, z])

        def ix(k, i):
            return base if k == 0 else base + 1 + (k - 1) * n_around + i % n_around
        for k in range(n_rings):
            for i in range(n_around):
                a, b, cc, d = ix(k, i), ix(k, i + 1), ix(k + 1, i), ix(k + 1, i + 1)
                tri = [(a, cc, d)] if k == 0 else [(a, cc, d), (a, d, b)]
                for t in tri:
                    F.append(t if not up else (t[0], t[2], t[1]))
    nv = 1 + n_rings * n_around
    for i in range(n_around):
        t0, t1 = nv - n_around + i, nv - n_around + (i + 1) % n_around
        b0, b1 = t0 + nv, t1 + nv
        F += [(t0, t1, b1), (t0, b1, b0)]
    m = Mesh(np.array(V, float), np.array(F, np.int64), None, "default", "blank_lod")
    if m.volume() < 0:
        m.F = m.F[:, ::-1]
    return m


def resample_profile(profile, n):
    """An (r, z) profile resampled to n points by arc length, ends kept (game LODs of turned parts)."""
    P = np.asarray(profile, float)
    s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))])
    q = np.linspace(0, s[-1], n)
    return np.stack([np.interp(q, s, P[:, 0]), np.interp(q, s, P[:, 1])], 1)


def press(mesh, dish, thickness):
    """Forms a flat blank (z in [0, t]) onto the mid-surface z = dish(x, y): every point moves to the mid-surface
    point above its (x, y), offset along that surface's normal by its height over the blank's middle. dish returns
    the height (mm) of the mid-surface; positive = towards +Z."""
    V = mesh.V.copy()
    x, y, z = V[:, 0], V[:, 1], V[:, 2] - thickness / 2
    e = 1e-3
    h = dish(x, y)
    hx = (dish(x + e, y) - dish(x - e, y)) / (2 * e)
    hy = (dish(x, y + e) - dish(x, y - e)) / (2 * e)
    n = np.stack([-hx, -hy, np.ones_like(hx)], 1)
    n /= np.linalg.norm(n, axis=1)[:, None]
    mid = np.stack([x, y, h], 1)
    out = mesh.copy()
    out.V = mid + n * z[:, None]
    return out


def split_faces(mesh, thickness, paint_mat, metal_mat):
    """Splits a (flat, not yet pressed) blank's triangles into the painted top side and the bare metal rest."""
    c = mesh.V[mesh.F].mean(axis=1)
    fn = np.cross(mesh.V[mesh.F[:, 1]] - mesh.V[mesh.F[:, 0]], mesh.V[mesh.F[:, 2]] - mesh.V[mesh.F[:, 0]])
    fn /= np.maximum(np.linalg.norm(fn, axis=1), 1e-12)[:, None]
    top = (fn[:, 2] > 0.35) & (c[:, 2] > thickness * 0.5)
    a = Mesh(mesh.V, mesh.F[top], mesh.UV, paint_mat, "face")
    b = Mesh(mesh.V, mesh.F[~top], mesh.UV, metal_mat, "back")
    return a, b


def planar_uv(mesh, length, width):
    """UV of a blank in its flat state: u across (0..1 over the width), v along (0 front .. 1 rear)."""
    m = mesh.copy()
    m.UV = np.stack([mesh.V[:, 0] / width + 0.5, -mesh.V[:, 1] / length], 1)
    return m


# ------------------------------------------------------------------ turned / moulded parts

def lathe_part(profile, hole_r=0.0, fillet=0.0, axis="Z", tol=0.003, ang=0.06):
    """A part of revolution about the Z axis: profile = [(r, z), ...] along the outside from the front (high z) to the
    back; closed along the hole (radius hole_r) or the axis. B-rep (revolve), optional fillet of all edges."""
    from build123d import Axis
    from cad.shapes import lathe, try_fillet
    prof = [(max(r, hole_r), z) for r, z in profile]
    closed = [(hole_r, prof[0][1])] + prof + [(hole_r, prof[-1][1])]
    if hole_r <= 0:
        closed = [(0.0, prof[0][1])] + prof + [(0.0, prof[-1][1])]
    # remove consecutive duplicates
    out = [closed[0]]
    for p in closed[1:]:
        if abs(p[0] - out[-1][0]) > 1e-9 or abs(p[1] - out[-1][1]) > 1e-9:
            out.append(p)
    solid = lathe(out, axis=Axis.Z)
    if fillet > 0:
        solid, ok = try_fillet(solid, solid.edges(), fillet, "lathe")
    return from_shape(solid, tol, ang), solid


def smooth_profile(points, n=60):
    """A smooth (r, z) profile through control points (Catmull-Rom, open)."""
    P = np.asarray(points, float)
    out = []
    for i in range(len(P) - 1):
        p0 = P[max(i - 1, 0)]
        p1, p2 = P[i], P[i + 1]
        p3 = P[min(i + 2, len(P) - 1)]
        for k in range(n):
            t = k / n
            t2, t3 = t * t, t * t * t
            out.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t2
                              + (-p0 + 3 * p1 - 3 * p2 + p3) * t3))
    out.append(P[-1])
    return [tuple(map(float, p)) for p in out]


def revolve_mesh(profile, segments=96, mat="metal", name="part", closed_ends=True):
    """A mesh of revolution about Z from an (r, z) profile running from the front (on or near the axis) to the back.
    Profile points with r ~ 0 at the ends make poles."""
    prof = np.asarray(profile, float)
    a = np.linspace(0, 2 * math.pi, segments, endpoint=False)
    G = np.stack([prof[:, 0:1] * np.cos(a)[None], prof[:, 0:1] * np.sin(a)[None],
                  np.broadcast_to(prof[:, 1:2], (len(prof), segments))], -1)
    m = grid(G, True, prof[0, 0] < 1e-6, prof[-1, 0] < 1e-6)
    if m.volume() < 0:
        m.F = m.F[:, ::-1]
    m.mat, m.name = mat, name
    return m


def curl_tail(start, width, length, turn_deg=210.0, thick_root=1.6, thick_tip=0.5, nu=120, nv=40, power=1.5,
              mat="soft_plastic", name="CurlTail"):
    """A twister's sickle tail: a flat ribbon (thin across X) whose centreline leaves the body's end backwards (-Z)
    and curls down and forwards in the side plane, turning by turn_deg, tighter towards the tip (angle ~ s^power).
    The ribbon is a sickle: a narrow neck (0.45 x width) widening over the first third, then tapering to a point;
    its inner edge runs close to the centreline, the outer edge bulges. Sections are flattened lenses (superellipse).
    start = the centreline's first point (inside the body's end). Returns (mesh, centreline points (nu, 3))."""
    s = np.linspace(0.0, 1.0, nu)
    th = np.radians(turn_deg) * s ** power
    d = np.stack([np.zeros(nu), -np.sin(th), -np.cos(th)], -1)          # tangent: -Z turning down to +Z
    ds = length / (nu - 1)
    C = np.asarray(start, float) + np.concatenate([[np.zeros(3)], np.cumsum(d[:-1] * ds, axis=0)])
    n_in = np.stack([np.zeros(nu), -np.cos(th), np.sin(th)], -1)        # in-plane normal towards the curl's centre
    F = width * (0.45 + 0.55 * np.sin(np.pi / 2 * np.clip(s / 0.35, 0, 1))) * (1 - s) ** 0.85
    inner, outer = -0.22 * F, 0.78 * F                                    # offsets along -n_in (outwards)
    mid, half = (inner + outer) / 2, (outer - inner) / 2
    T = thick_root + (thick_tip - thick_root) * s
    v = np.linspace(0, 2 * math.pi, nv, endpoint=False)
    e = 2.6
    cv = np.sign(np.cos(v)) * np.abs(np.cos(v)) ** (2 / e)
    sv = np.sign(np.sin(v)) * np.abs(np.sin(v)) ** (2 / e)
    a = mid[:, None] + half[:, None] * cv[None, :]                       # outwards from the centreline
    x = (T / 2)[:, None] * sv[None, :]
    P = C[:, None, :] - n_in[:, None, :] * a[..., None]
    P[..., 0] += x
    m = grid(P, True, False, True)
    if m.volume() < 0:
        m.F = m.F[:, ::-1]
    m.mat, m.name = mat, name
    return m, C

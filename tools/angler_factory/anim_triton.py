"""Project Precision, the clip factory's swivel search as fused Triton kernels (used by anim_gpu.py when Triton is there).

anim_gpu's best_pole search ran as ~900 small PyTorch kernels a call (~180 per cost evaluation): the GPU waited on
their launches, not on the arithmetic. Here the whole search is a kernel for the grid and two per round of the
ternary tree (5 kernels for one frame: 8 + 8 steps; 9 for the butt roll's batches: 4 x 4 steps):

  k_cost  MODE 0   the grid's swivel angles -> their costs (one lane per angle)
  k_cost  MODE 1   the grid's least cost (first on ties) -> the ternary search's interval (+-st, clamped to the
                   window), then every angle the next D steps of the ternary search could visit, and their costs
  k_select         follows the comparisons through those D steps -> the new interval
  k_cost  MODE 2   the same from that interval; FINAL adds every leaf's middle (the search's last evaluation)
  k_select FINAL   -> the angle 0.5 (lo + hi) and its cost

The cost is anim_build.best_pole's cost term for term in float64 (as anim_gpu._cost_dev), each lane one angle; the
torso's and the rod's nearest points as anim_gpu.nearest (a float32 distance from the set's centre for the two
nearest candidates, the nearer of them in float64). Divisions are correctly rounded (libdevice div_rn, as numpy's;
PyTorch divides by a scalar through its reciprocal) and the kernels are compiled without FMA contraction, so the
numbers follow numpy's order of operations as closely as the GPU allows. Constants come from a float64 buffer
(Triton passes Python floats to kernels as float32).
"""
import math
import os

import numpy as np
import torch
import triton
import triton.language as tl
from triton.language.extra import libdevice

BLOCK = int(os.environ.get("ANIM_TRITON_BLOCK", 16))   # angles per program
PB = int(os.environ.get("ANIM_TRITON_PB", 64))         # points of the torso / rod per step of the nearest search
OPTS = dict(enable_fp_fusion=False, num_warps=int(os.environ.get("ANIM_TRITON_WARPS", 4)))

# the parameter buffer (float64)
P_FLEX, P_EXT, P_RAD, P_ULN, P_EXF, P_EXW, P_CHR, P_EO0, P_EO1, P_EOS, P_STEADY, P_SHARE, P_PN = range(13)
P_TS, P_FR0, P_FR1, P_TS2, P_RR0, P_RR1, P_REST = 13, 17, 18, 19, 25, 26, 27
N_PRM = 36


def params(wl, side, share, rest, eo):
    p = np.zeros(N_PRM)
    p[P_FLEX], p[P_EXT], p[P_RAD], p[P_ULN] = wl["flex"], wl["ext"], wl["radial"], wl["ulnar"]
    p[P_EXF], p[P_EXW], p[P_CHR] = wl.get("excess_from", 9.0), wl.get("excess_weight", 0.0), wl["chest_r"]
    if eo:
        e = wl[f"elbow_out_{side}"]
        p[P_EO0], p[P_EO1] = e[0], e[1]
    p[P_EOS] = 1.0 if side == "r" else -1.0
    p[P_STEADY] = wl.get("steady", 0.0)
    p[P_SHARE] = share
    p[P_PN] = -1.0 if side == "r" else 1.0
    p[P_TS:P_TS + 4] = [0.0, 0.33, 0.66, 0.9]
    fr = wl.get("forearm_radius") or [0.0, 0.0]
    p[P_FR0], p[P_FR1] = fr[0], fr[1]
    p[P_TS2:P_TS2 + 6] = np.linspace(0.0, wl.get("rod_along", 0.8), 6)
    rr = wl.get("rod_radius") or [0.0, 0.0]
    p[P_RR0], p[P_RR1] = rr[0], rr[1]
    p[P_REST:P_REST + 9] = np.asarray(rest, np.float64).reshape(9)
    return p


@triton.jit
def _div(a, b):
    return libdevice.div_rn(a, b)


@triton.jit
def _unit(x, y, z):
    n = tl.sqrt(x * x + y * y + z * z)
    n = tl.maximum(n, 1e-12)
    return _div(x, n), _div(y, n), _div(z, n)


@triton.jit
def _nearest(x, y, z, P, Pa, c, n, BLK: tl.constexpr, PB: tl.constexpr):
    """anim_gpu.nearest for query points (x, y, z) (BLK lanes, float64): the index of the nearest of the n points P
    (n, 3 float64; Pa (n, 4) float32 = -2 (p - c), |p - c|^2) and its float64 distance. The two least float32
    distances (the lower index on a tie, as argmin) are kept per lane and column across the chunks (no reduction in
    the loop), then reduced once."""
    cx = tl.load(c + 0)
    cy = tl.load(c + 1)
    cz = tl.load(c + 2)
    qx = (x - cx).to(tl.float32)
    qy = (y - cy).to(tl.float32)
    qz = (z - cz).to(tl.float32)
    INF: tl.constexpr = float("inf")
    BIG: tl.constexpr = 2147483647
    a1 = tl.full([BLK, PB], INF, tl.float32)
    a2 = tl.full([BLK, PB], INF, tl.float32)
    i1 = tl.full([BLK, PB], BIG, tl.int32)
    i2 = tl.full([BLK, PB], BIG, tl.int32)
    cols = tl.arange(0, PB)
    for s in range(0, n, PB):
        j = s + cols
        mj = j < n
        p0 = tl.load(Pa + 4 * j + 0, mask=mj, other=0.0)
        p1 = tl.load(Pa + 4 * j + 1, mask=mj, other=0.0)
        p2 = tl.load(Pa + 4 * j + 2, mask=mj, other=0.0)
        p3 = tl.load(Pa + 4 * j + 3, mask=mj, other=INF)
        # (float32 only picks the candidates: FMA as in the matrix product)
        d = tl.fma(qz[:, None], p2[None, :],
                   tl.fma(qy[:, None], p1[None, :], tl.fma(qx[:, None], p0[None, :], p3[None, :])))
        d = tl.where(mj[None, :], d, INF)
        jj = j[None, :] + tl.zeros([BLK, PB], tl.int32)
        # a later chunk has the higher index: it displaces only a strictly smaller distance
        b1 = d < a1
        b2 = d < a2
        a2 = tl.where(b1, a1, tl.where(b2, d, a2))
        i2 = tl.where(b1, i1, tl.where(b2, jj, i2))
        a1 = tl.where(b1, d, a1)
        i1 = tl.where(b1, jj, i1)
    m1 = tl.min(a1, 1)
    k1 = tl.min(tl.where(a1 == m1[:, None], i1, BIG), 1)
    # the second: the winner's column offers its second, every other column its first
    win = i1 == k1[:, None]
    bv = tl.where(win, a2, a1)
    bi = tl.where(win, i2, i1)
    m2 = tl.min(bv, 1)
    k2 = tl.min(tl.where(bv == m2[:, None], bi, BIG), 1)
    k2 = tl.where(m2 < INF, k2, k1)
    dx = x - tl.load(P + 3 * k1 + 0)
    dy = y - tl.load(P + 3 * k1 + 1)
    dz = z - tl.load(P + 3 * k1 + 2)
    d1 = tl.sqrt(dx * dx + dy * dy + dz * dz)
    ex = x - tl.load(P + 3 * k2 + 0)
    ey = y - tl.load(P + 3 * k2 + 1)
    ez = z - tl.load(P + 3 * k2 + 2)
    d2_ = tl.sqrt(ex * ex + ey * ey + ez * ez)
    second = d2_ < d1
    return tl.where(second, k2, k1), tl.where(second, d2_, d1)


@triton.jit
def _cost(ph, pk, sc, prm, Pt, Nt, Pat, ct, nt, Pr, Par, cr, nr,
          TW: tl.constexpr, EO: tl.constexpr, TORSO: tl.constexpr, ROD: tl.constexpr, PREV: tl.constexpr,
          BLK: tl.constexpr, PB: tl.constexpr):
    """best_pole's cost of the swivel angles ph (BLK lanes) for the frame whose 35 numbers start at pk."""
    ux = tl.load(pk + 0)
    uy = tl.load(pk + 1)
    uz = tl.load(pk + 2)
    e1x = tl.load(pk + 3)
    e1y = tl.load(pk + 4)
    e1z = tl.load(pk + 5)
    e2x = tl.load(pk + 6)
    e2y = tl.load(pk + 7)
    e2z = tl.load(pk + 8)
    tcx = tl.load(pk + 9)
    tcy = tl.load(pk + 10)
    tcz = tl.load(pk + 11)
    tpx = tl.load(pk + 12)
    tpy = tl.load(pk + 13)
    tpz = tl.load(pk + 14)
    a = tl.load(pk + 15)
    h = tl.load(pk + 16)
    h00 = tl.load(pk + 17)
    h01 = tl.load(pk + 18)
    h02 = tl.load(pk + 19)
    h10 = tl.load(pk + 20)
    h11 = tl.load(pk + 21)
    h12 = tl.load(pk + 22)
    h20 = tl.load(pk + 23)
    h21 = tl.load(pk + 24)
    h22 = tl.load(pk + 25)
    sx = tl.load(pk + 26)
    sy = tl.load(pk + 27)
    sz = tl.load(pk + 28)
    cph = tl.cos(ph)
    sph = tl.sin(ph)
    pvx = cph * e1x + sph * e2x
    pvy = cph * e1y + sph * e2y
    pvz = cph * e1z + sph * e2z
    ex_ = sx + a * ux + h * pvx
    ey_ = sy + a * uy + h * pvy
    ez_ = sz + a * uz + h * pvz
    fx, fy, fz = _unit(tcx - ex_, tcy - ey_, tcz - ez_)
    yx, yy, yz = _unit(ex_ - sx, ey_ - sy, ez_ - sz)
    fd = fx * yx + fy * yy + fz * yz
    zx = fx - fd * yx
    zy = fy - fd * yy
    zz = fz - fd * yz
    pd = pvx * yx + pvy * yy + pvz * yz
    ok = tl.sqrt(zx * zx + zy * zy + zz * zz) > 1e-6
    zx = tl.where(ok, zx, pvx - pd * yx)
    zy = tl.where(ok, zy, pvy - pd * yy)
    zz = tl.where(ok, zz, pvz - pd * yz)
    zx, zy, zz = _unit(zx, zy, zz)
    xx = yy * zz - yz * zy
    xy = yz * zx - yx * zz
    xz = yx * zy - yy * zx
    # Rl's columns: x_u, f, x_u x f; M = Rl^T H (M[i][j] = column i of Rl . column j of H)
    wx = xy * fz - xz * fy
    wy = xz * fx - xx * fz
    wz = xx * fy - xy * fx
    m00 = xx * h00 + xy * h10 + xz * h20
    m01 = xx * h01 + xy * h11 + xz * h21
    m02 = xx * h02 + xy * h12 + xz * h22
    m10 = fx * h00 + fy * h10 + fz * h20
    m11 = fx * h01 + fy * h11 + fz * h21
    m12 = fx * h02 + fy * h12 + fz * h22
    m20 = wx * h00 + wy * h10 + wz * h20
    m21 = wx * h01 + wy * h11 + wz * h21
    m22 = wx * h02 + wy * h12 + wz * h22
    # twist about +Y (scipy's from_matrix: the largest of the diagonal and the trace picks the formula)
    tr = m00 + m11 + m22
    best = m00
    ch = tl.zeros(ph.shape, tl.int32)
    ch = tl.where(m11 > best, 1, ch)
    best = tl.maximum(best, m11)
    ch = tl.where(m22 > best, 2, ch)
    best = tl.maximum(best, m22)
    ch = tl.where(tr > best, 3, ch)
    qy = tl.where(ch == 0, m10 + m01, tl.where(ch == 1, 1.0 - tr + 2.0 * m11, tl.where(ch == 2, m21 + m12, m02 - m20)))
    qw = tl.where(ch == 0, m21 - m12, tl.where(ch == 1, m02 - m20, tl.where(ch == 2, m10 - m01, 1.0 + tr)))
    tw = 2.0 * libdevice.atan2(qy, qw)
    TWO_PI: tl.constexpr = 6.283185307179586
    if TW:
        tw = tw + TWO_PI * libdevice.rint(_div(tl.load(sc + 4) - tw, tl.full(ph.shape, TWO_PI, tl.float64)))
    ang = tl.load(prm + 11) * tw
    ca = tl.cos(ang)
    sa = tl.sin(ang)
    w0 = ca * m01 - sa * m21
    w1 = m11
    w2 = sa * m01 + ca * m21
    y0 = w0 * tl.load(prm + 27) + w1 * tl.load(prm + 30) + w2 * tl.load(prm + 33)
    y1 = w0 * tl.load(prm + 28) + w1 * tl.load(prm + 31) + w2 * tl.load(prm + 34)
    y2 = w0 * tl.load(prm + 29) + w1 * tl.load(prm + 32) + w2 * tl.load(prm + 35)
    DEG: tl.constexpr = 57.29577951308232
    flex = libdevice.atan2(tl.load(prm + 12) * y0, y1) * DEG
    dv = libdevice.atan2(y2, y1) * DEG
    r1 = tl.where(flex > 0, _div(flex, tl.load(prm + 0) + 0.0 * flex), _div(flex, tl.load(prm + 1) + 0.0 * flex))
    r2 = tl.where(dv > 0, _div(dv, tl.load(prm + 2) + 0.0 * dv), _div(dv, tl.load(prm + 3) + 0.0 * dv))
    c = r1 * r1 + r2 * r2
    exf = tl.load(prm + 4)
    e1_ = tl.maximum(tl.abs(r1) - exf, 0.0)
    e2_ = tl.maximum(tl.abs(r2) - exf, 0.0)
    c = c + tl.load(prm + 5) * (e1_ * e1_ + e2_ * e2_)
    chx = tl.load(pk + 32)
    chz = tl.load(pk + 34)
    r = libdevice.hypot(ex_ - chx, ez_ - chz)
    t = tl.maximum(_div(tl.load(prm + 6) - r, tl.full(ph.shape, 0.03, tl.float64)), 0.0)
    c = c + t * t
    if EO:
        out = ((ex_ - sx) * tl.load(pk + 29) + (ey_ - sy) * tl.load(pk + 30) + (ez_ - sz) * tl.load(pk + 31)) * \
            tl.load(prm + 9)
        t = tl.maximum(_div(tl.load(prm + 7) - out, tl.load(prm + 8) + 0.0 * out), 0.0)
        c = c + t * t
    if TORSO:
        fr0 = tl.load(prm + 17)
        fr1 = tl.load(prm + 18)
        acc = tl.zeros(ph.shape, tl.float64)
        for q in tl.static_range(4):
            tq = tl.load(prm + 13 + q)
            qx = ex_ + tq * (tpx - ex_)
            qy_ = ey_ + tq * (tpy - ey_)
            qz = ez_ + tq * (tpz - ez_)
            jq, dq = _nearest(qx, qy_, qz, Pt, Pat, ct, nt, BLK, PB)
            dep = -((qx - tl.load(Pt + 3 * jq)) * tl.load(Nt + 3 * jq) +
                    (qy_ - tl.load(Pt + 3 * jq + 1)) * tl.load(Nt + 3 * jq + 1) +
                    (qz - tl.load(Pt + 3 * jq + 2)) * tl.load(Nt + 3 * jq + 2)) + (fr0 + tq * (fr1 - fr0))
            dep = tl.where(dq > 0.12, 0.0, dep)
            t = _div(tl.maximum(dep, 0.0), tl.full(ph.shape, 0.01, tl.float64))
            acc = acc + t * t
        c = c + acc
    if ROD:
        rr0 = tl.load(prm + 25)
        rr1 = tl.load(prm + 26)
        acc = tl.zeros(ph.shape, tl.float64)
        for q in tl.static_range(6):
            tq = tl.load(prm + 19 + q)
            qx = ex_ + tq * (tpx - ex_)
            qy_ = ey_ + tq * (tpy - ey_)
            qz = ez_ + tq * (tpz - ez_)
            jq, dq = _nearest(qx, qy_, qz, Pr, Par, cr, nr, BLK, PB)
            t = _div(tl.maximum((rr0 + tq * (rr1 - rr0)) - dq, 0.0), tl.full(ph.shape, 0.01, tl.float64))
            acc = acc + t * t
        c = c + acc
    if PREV:
        c = c + tl.load(prm + 10) * (1.0 - tl.cos(ph - tl.load(sc + 3)))
    return c


@triton.jit
def k_cost(pk, sc, prm, grid, ng, C0, LH, C, npts,
           Pt, Nt, Pat, ct, nt, Pr, Par, cr, nr,
           MODE: tl.constexpr, D: tl.constexpr, FINAL: tl.constexpr, WIN: tl.constexpr, GB: tl.constexpr,
           TW: tl.constexpr, EO: tl.constexpr, TORSO: tl.constexpr, ROD: tl.constexpr, PREV: tl.constexpr,
           BLK: tl.constexpr, PB: tl.constexpr):
    b = tl.program_id(0)
    j = tl.program_id(1) * BLK + tl.arange(0, BLK)
    if MODE == 0:
        m = j < ng
        ph = tl.load(grid + b * ng + j, mask=m, other=0.0)
        n_out = ng
    else:
        if MODE == 1:
            g = tl.arange(0, GB)
            mg = g < ng
            cg = tl.load(C0 + b * ng + g, mask=mg, other=float("inf"))
            _, kbest = tl.min(cg, 0, return_indices=True, return_indices_tie_break_left=True)
            p0 = tl.load(grid + b * ng + kbest)
            st = tl.load(sc + 0)
            lo = p0 - st
            hi = p0 + st
            if WIN:
                lo = tl.maximum(lo, tl.load(sc + 1))
                hi = tl.minimum(hi, tl.load(sc + 2))
            if tl.program_id(1) == 0:
                tl.store(LH + 2 * b, lo)
                tl.store(LH + 2 * b + 1, hi)
        else:
            lo = tl.load(LH + 2 * b)
            hi = tl.load(LH + 2 * b + 1)
        m = j < npts
        n_out = npts
        # lane j -> level k, interval i (ternary_round's layout: per level its m1s then its m2s; FINAL: the leaves)
        k = tl.zeros([BLK], tl.int32)
        for l in tl.static_range(1, D + 1):
            k = k + (j >= 2 * ((1 << l) - 1)).to(tl.int32)
        o = 2 * ((1 << k) - 1)
        w = 1 << k
        r = j - o
        is2 = (r >= w) & (k < D)
        i = tl.where(is2, r - w, r)
        L = tl.zeros([BLK], tl.float64) + lo
        H = tl.zeros([BLK], tl.float64) + hi
        three = tl.full([BLK], 3.0, tl.float64)
        for l in tl.static_range(D):
            act = l < k
            bit = (i >> tl.maximum(k - 1 - l, 0)) & 1
            m1 = L + _div(H - L, three)
            m2 = H - _div(H - L, three)
            L = tl.where(act & (bit == 1), m1, L)
            H = tl.where(act & (bit == 0), m2, H)
        m1 = L + _div(H - L, three)
        m2 = H - _div(H - L, three)
        ph = tl.where(k == D, 0.5 * (L + H), tl.where(is2, m2, m1))
        ph = tl.where(m, ph, 0.0)
    c = _cost(ph, pk + 35 * b, sc, prm, Pt, Nt, Pat, ct, nt, Pr, Par, cr, nr, TW, EO, TORSO, ROD, PREV, BLK, PB)
    tl.store(C + b * n_out + j, c, mask=m)


@triton.jit
def k_select(C, LH, out, npts, D: tl.constexpr, FINAL: tl.constexpr):
    b = tl.program_id(0)
    lo = tl.load(LH + 2 * b)
    hi = tl.load(LH + 2 * b + 1)
    idx = 0
    o = 0
    for k in tl.static_range(D):
        w = 1 << k
        c1 = tl.load(C + b * npts + o + idx)
        c2 = tl.load(C + b * npts + o + w + idx)
        o += 2 * w
        bit = (c1 < c2) == 0
        d3 = libdevice.div_rn(hi - lo, lo * 0.0 + 3.0)
        m1 = lo + d3
        m2 = hi - d3
        lo = tl.where(bit, m1, lo)
        hi = tl.where(bit, hi, m2)
        idx = 2 * idx + bit.to(tl.int32)
    tl.store(LH + 2 * b, lo)
    tl.store(LH + 2 * b + 1, hi)
    if FINAL:
        tl.store(out + 2 * b, 0.5 * (lo + hi))
        tl.store(out + 2 * b + 1, tl.load(C + b * npts + o + idx))


def rounds(B, cap):
    """The ternary search's 16 steps split into rounds of at most d steps, d the largest with B (2^(d+2) - 2) angles
    (the last round's leaves included) within cap."""
    d = 1
    while d < 16 and B * (2 ** (d + 2) - 2) <= cap:
        d += 1
    out, left = [], 16
    while left:
        k = min(d, left)
        # an even split (8 + 8 rather than 9 + 7): the same work, the biggest batch smaller
        n = math.ceil(left / d)
        k = math.ceil(left / n)
        out.append(k)
        left -= k
    return out


def search(pk, grid, sc, prm, torso, rod, cf, cap):
    """The swivel search for B frames: pk (B, 35), grid (B, ng), sc (5,), prm (N_PRM,) float64 device tensors;
    torso / rod = (P, N or None, Pa, c, n) or None. Returns (B, 2): the angle and its cost."""
    B, ng = grid.shape
    dev = pk.device
    dummy64 = sc
    dummy32 = sc.float()[:1] if torso is None or rod is None else None
    Pt, Nt, Pat, ct, nt = torso if torso is not None else (dummy64, dummy64, dummy32, dummy64, 0)
    Pr, _, Par, cr, nr = rod if rod is not None else (dummy64, None, dummy32, dummy64, 0)
    flags = dict(TW=cf["tw"], EO=cf["eo"], TORSO=torso is not None, ROD=rod is not None, PREV=cf["prev"],
                 BLK=BLOCK, PB=PB)
    geo = (Pt, Nt, Pat, ct, nt, Pr, Par, cr, nr)
    GB = triton.next_power_of_2(max(ng, 2))
    C0 = torch.empty((B, ng), dtype=torch.float64, device=dev)
    LH = torch.empty((B, 2), dtype=torch.float64, device=dev)
    out = torch.empty((B, 2), dtype=torch.float64, device=dev)
    k_cost[(B, triton.cdiv(ng, BLOCK))](pk, sc, prm, grid, ng, C0, LH, C0, 0, *geo, MODE=0, D=1, FINAL=False,
                                       WIN=cf["win"], GB=GB, **flags, **OPTS)
    rs = rounds(B, cap)
    for n_, d in enumerate(rs):
        final = n_ == len(rs) - 1
        npts = 2 ** (d + 1) - 2 + (2 ** d if final else 0)
        C = torch.empty((B, npts), dtype=torch.float64, device=dev)
        k_cost[(B, triton.cdiv(npts, BLOCK))](pk, sc, prm, grid, ng, C0, LH, C, npts, *geo,
                                              MODE=1 if n_ == 0 else 2, D=d, FINAL=final, WIN=cf["win"], GB=GB,
                                              **flags, **OPTS)
        k_select[(B,)](C, LH, out, npts, D=d, FINAL=final, **OPTS)
    return out

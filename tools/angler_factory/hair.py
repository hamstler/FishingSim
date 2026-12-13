"""Project Precision, the angler V0.3: hair and brows as strand cards instead of MakeHuman's painted shells.

MakeHuman's short02 is one shell over the head with a photo of hair painted on it (a helmet with frayed edges), and
eyebrow002 a strip with painted brows. Here the hair is cards: narrow ribbons with many single strands painted in
their alpha (atlas), grown from the scalp along a combing flow (from the crown down and back) in three layers.
Where hair grows is a short men's cut drawn from the face's landmarks (skin.hair_region: hairline, temples and
sideburns, an arc round each ear, the tapered nape), not the shell's painted alpha (that gave map-like patches);
the last 2 cm towards the edge are shorter and flatter. Under the hat only a band above its rim grows (hat_rim: the
band's lower edge round the head), pressed under it. Brows: short cards of two or three thick hairs grown from the
skin under MakeHuman's painted brow (brow_samples), the inner hairs rising, the outer ones pointing outwards and
down; the skin bake paints a soft shade under them and darkens the scalp under the cut.

Each card is skinned like the skin at its root. Sizes and counts are (W) working values judged on Cycles close-ups.
"""
import io
import os

import numpy as np
from PIL import Image
from scipy.spatial import cKDTree


# ---------------------------------------------------------------- the strand atlas

def atlas(size, opt, seed=7):
    """RGBA picture of strand cards: a grid of cols x rows cells; each cell one card variant, v along the strands
    (root at the bottom: v 0). Returns (rgba uint8, [(u0, v0, u1, v1)] cells, kinds) where the last row's second half
    holds brow cells (two or three thick strands, darker)."""
    cols, rows = opt.get("atlas_cols", 4), opt.get("atlas_rows", 2)
    cw, ch = size // cols, size // rows
    rng = np.random.default_rng(seed)
    base = np.asarray(opt.get("colour", (98, 76, 58)), np.float64)
    grey = np.asarray(opt.get("grey", (168, 160, 150)), np.float64)
    img = np.zeros((size, size, 4), np.float64)
    cells, kinds = [], []
    yy = np.arange(ch)[:, None].astype(np.float64)
    xx = np.arange(cw)[None, :].astype(np.float64)
    for r in range(rows):
        for c in range(cols):
            sparse = r == rows - 1 and c >= cols // 2
            n = rng.integers(2, 4) if sparse else rng.integers(opt.get("strands_min", 26), opt.get("strands_max", 40))
            cell = np.zeros((ch, cw, 4))
            for _ in range(n):
                x0 = rng.uniform(0.08, 0.92) * cw
                root = rng.uniform(0.0, opt.get("root_max", 0.12)) * ch
                tip = rng.uniform(opt.get("tip_min", 0.55), 1.0) * ch
                amp = rng.uniform(0.0, opt.get("wave", 0.05)) * cw
                lam = rng.uniform(0.6, 1.6) * ch
                ph = rng.uniform(0, 2 * np.pi)
                drift = rng.normal(0, 0.06) * cw
                w0 = rng.uniform(0.035, 0.055) * cw if sparse else rng.uniform(0.7, 1.2) * cw / 256
                t = np.clip((yy - root) / max(tip - root, 1), 0, 1)
                xs = x0 + drift * t + amp * np.sin(2 * np.pi * yy / lam + ph)
                w = w0 * (1 - 0.65 * t ** 1.5)
                a = np.clip(w - np.abs(xx - xs) + 0.5, 0, 1) * ((yy >= root) & (yy <= tip))
                a *= np.clip((tip - yy) / (0.08 * ch), 0, 1)            # the tip thins out
                g = rng.random() < opt.get("grey_share", 0.08)
                col = (grey if g else base * (opt.get("brow_shade", 0.6) if sparse else 1)) * rng.uniform(0.75, 1.3)
                shade = (0.7 + 0.45 * t)[..., None]                     # darker at the root, lighter (sunned) ends
                rgb = np.clip(col * shade, 0, 255)
                cell[..., :3] = cell[..., :3] * (1 - a[..., None]) + rgb * a[..., None]
                cell[..., 3] = cell[..., 3] + a * (1 - cell[..., 3])
            img[r * ch:(r + 1) * ch, c * cw:(c + 1) * cw] = cell[::-1]   # picture rows run down; v runs up
            # UV of the cell (v up from the picture's bottom)
            u0, u1 = c / cols, (c + 1) / cols
            v1, v0 = 1 - r / rows, 1 - (r + 1) / rows
            cells.append((u0, v0, u1, v1))
            kinds.append("brow" if sparse else "dense")
    rgba = np.clip(img, 0, 255).astype(np.uint8)
    rgba[..., 3] = np.clip(img[..., 3] * 255, 0, 255).astype(np.uint8)
    # colour bled into the empty texels (no dark fringes when the alpha is filtered)
    from scipy.ndimage import distance_transform_edt
    empty = img[..., 3] < 0.02
    if empty.any():
        _, (iy, ix) = distance_transform_edt(empty, return_indices=True)
        rgba[..., :3] = rgba[iy, ix, :3]
    return rgba, cells, kinds


# ---------------------------------------------------------------- surfaces

def sample_tris(P, T, n, rng):
    """n area-weighted random points on triangles: (points, normals, triangle index, barycentrics)."""
    a, b, c = P[T[:, 0]], P[T[:, 1]], P[T[:, 2]]
    cr = np.cross(b - a, c - a)
    area = 0.5 * np.linalg.norm(cr, axis=1)
    t = rng.choice(len(T), n, p=area / area.sum())
    r1, r2 = np.sqrt(rng.random(n)), rng.random(n)
    bary = np.c_[1 - r1, r1 * (1 - r2), r1 * r2]
    p = bary[:, :1] * a[t] + bary[:, 1:2] * b[t] + bary[:, 2:] * c[t]
    nrm = cr[t] / np.maximum(np.linalg.norm(cr[t], axis=1), 1e-12)[:, None]
    return p, nrm, t, bary


def alpha_of(tex, UVt, t, bary):
    """The picture's alpha (0..1) at points given by triangle UVs (OBJ, v up) and barycentrics."""
    uv = (bary[:, :, None] * UVt[t]).sum(1)
    h, w = tex.shape[:2]
    x = np.clip((uv[:, 0] % 1) * w, 0, w - 1).astype(int)
    y = np.clip((1 - uv[:, 1] % 1) * h, 0, h - 1).astype(int)
    return tex[y, x, 3] / 255.0


def tangent(v, n):
    v = v - (v * n).sum(1, keepdims=True) * n
    return v / np.maximum(np.linalg.norm(v, axis=1, keepdims=True), 1e-12)


class Scalp:
    """Dense samples of the skin for projecting strand paths onto it."""

    def __init__(self, P, n):
        self.P, self.N, self.kd = P, n, cKDTree(P)

    def project(self, x):
        _, j = self.kd.query(x, k=6)
        p = self.P[j].mean(1)
        nrm = self.N[j].mean(1)
        nrm /= np.maximum(np.linalg.norm(nrm, axis=1, keepdims=True), 1e-12)
        h = ((x - p) * nrm).sum(1)
        return x - h[:, None] * nrm, nrm


def ribbons(paths, normals, widths, cells, rng, twist=0.25):
    """Ribbons along paths (k, m, 3) lying across their normal (k, m, 3): vertices (2 per path point), UVs from each
    card's cell, triangles."""
    k, m, _ = paths.shape
    d = np.gradient(paths, axis=1)
    d /= np.maximum(np.linalg.norm(d, axis=2, keepdims=True), 1e-12)
    b = np.cross(normals, d)
    b /= np.maximum(np.linalg.norm(b, axis=2, keepdims=True), 1e-12)
    # a little twist: the card's plane turns about the strand (cards do not all lie flat)
    ang = rng.normal(0, twist, (k, 1)) * np.linspace(0.3, 1, m)[None, :]
    nn = normals * np.cos(ang)[..., None] + np.cross(d, normals) * np.sin(ang)[..., None]
    b = np.cross(nn, d)
    b /= np.maximum(np.linalg.norm(b, axis=2, keepdims=True), 1e-12)
    half = 0.5 * widths[..., None]
    L, R = paths - b * half, paths + b * half
    V = np.stack([L, R], 2).reshape(k * m * 2, 3)
    Nv = np.stack([nn, nn], 2).reshape(k * m * 2, 3)
    cell = np.asarray(cells)                                           # (k, 4) u0 v0 u1 v1
    tt = np.linspace(0, 1, m)
    uL = np.repeat(cell[:, 0:1], m, 1)
    uR = np.repeat(cell[:, 2:3], m, 1)
    vv = cell[:, 1:2] + (cell[:, 3:4] - cell[:, 1:2]) * tt[None, :] * 0.985 + 0.004
    UV = np.stack([np.stack([uL, vv], -1), np.stack([uR, vv], -1)], 2).reshape(k * m * 2, 2)
    T = []
    base = (np.arange(k) * m * 2)[:, None]
    for i in range(m - 1):
        a, b_, c, d_ = base + 2 * i, base + 2 * i + 1, base + 2 * i + 2, base + 2 * i + 3
        T.append(np.c_[a, c, b_])
        T.append(np.c_[b_, c, d_])
    T = np.concatenate(T)
    return V, Nv, UV, T


# ---------------------------------------------------------------- hair

def grow(roots, rn, dirs, lengths, heights, scalp, flow, m, rng):
    """Strand paths over the scalp: m points from each root along the flow, each point projected back onto the scalp
    and lifted by heights(t) (k, m)."""
    k = len(roots)
    paths = np.zeros((k, m, 3))
    nrms = np.zeros((k, m, 3))
    x, d, nrm = roots.copy(), dirs.copy(), rn.copy()
    step = lengths / (m - 1)
    for i in range(m):
        s, nrm = scalp.project(x)
        paths[:, i] = s + nrm * heights[:, i:i + 1]
        nrms[:, i] = nrm
        if i == m - 1:
            break
        f = flow(s, nrm)
        d = tangent(0.55 * d + 0.45 * f + rng.normal(0, 0.06, d.shape), nrm)
        x = s + d * step[:, None]
    return paths, nrms


def hat_rim(g_hat, sp, loc, opt):
    """The hat's band seen from the head: (rim_y(points), clearance(points)) - the height of the band's lower edge
    round the head (by azimuth about the head's vertical axis, head-local) and the gap from the scalp to the hat."""
    import textures as tx
    Pk = np.asarray(g_hat["P"], np.float64)
    tv, _ = tx.triangles([g_hat["faces"][i] for i in g_hat["keep"]], [g_hat["fuv"][i] for i in g_hat["keep"]])
    hp, _, _, _ = sample_tris(Pk, tv, opt.get("hat_samples", 60000), np.random.default_rng(3))
    d_scalp, _ = cKDTree(sp).query(hp)
    band = loc(hp[d_scalp < opt.get("band_gap_m", 0.015)])               # the hat's parts that sit on the head
    ls = loc(sp)
    zc = 0.5 * (ls[:, 2].max() + ls[:, 2].min())
    nb = 72
    bins = lambda q: ((np.arctan2(q[:, 0], q[:, 2] - zc) + np.pi) / (2 * np.pi) * nb).astype(int) % nb
    rim = np.full(nb, np.nan)
    bb = bins(band)
    for b in range(nb):
        if (bb == b).any():
            rim[b] = band[bb == b, 1].min()
    ok = np.isfinite(rim)
    if not ok.any():
        return lambda q: np.full(len(q), np.inf), lambda p: np.full(len(p), 1.0)
    idx = np.arange(nb)
    rim = np.interp(idx, idx[ok], rim[ok], period=nb)
    kd = cKDTree(hp)
    return (lambda q: rim[bins(q)]), (lambda p: kd.query(p)[0])


def build_hair(item, g_hair, g_hat, body, ctx, lm, opt, seed=5):
    """Hair cards for a short men's cut (skin.hair_region: hairline, temples, sideburns, round the ears, tapered
    nape) grown over the skin of the head; under the hat only a band above its rim, pressed flat by it:
    (P, N, UV, T, W, report)."""
    rng = np.random.default_rng(seed)
    import skin as sk
    Pb, Tb, Wb = body["P"], body["T"], body["W"]
    R, mid = lm["R"], lm["mid"]
    up, fwd = R[1], R[2]
    loc = lambda p: (p - mid) @ R.T
    names = ctx["names"]
    cols = [i for i, nm in enumerate(names) if nm.startswith(("head", "neck"))]
    keep = Wb[Tb][:, :, cols].sum(2).min(1) > 0.5
    sp, sn, st, sb = sample_tris(Pb, Tb[keep], opt.get("scalp_samples", 160000), rng)
    scalp = Scalp(sp, sn)
    ls = loc(sp)
    dens, inside = sk.hair_region(ls, lm, opt.get("region", {}))
    covered = np.zeros(len(sp), bool)
    above_rim = np.full(len(sp), -1.0)
    clear = np.full(len(sp), 1.0)
    if g_hat is not None:
        rim_of, clear_of = hat_rim(g_hat, sp, loc, opt)
        above_rim = ls[:, 1] - rim_of(ls)
        covered = above_rim > 0
        clear[covered] = clear_of(sp[covered])
    usable = (dens > 0.02) & (~covered | (above_rim < opt.get("under_hat_band_m", 0.022)))
    # flow: away from the crown whorl, combed down; the sides swept back a little
    top = ls[dens > 0.5, 1].max() if (dens > 0.5).any() else 0.1
    ear_z = 0.5 * (lm["ear_l"][2] + lm["ear_r"][2])
    crown = mid + R.T @ np.array([0.0, top, ear_z + opt.get("crown_back_m", -0.01)])

    def flow(p, nrm):
        a = p - crown
        a /= np.maximum(np.linalg.norm(a, axis=1, keepdims=True), 1e-12)
        return tangent(a + opt.get("comb_down", 0.8) * (-up) + opt.get("sweep_back", 0.5) * (-fwd), nrm)
    layers = opt.get("layers", [{"height": 0.15, "density_cm2": 11, "width_mm": 4.5, "length": 1.0},
                                {"height": 0.45, "density_cm2": 8, "width_mm": 5, "length": 1.1},
                                {"height": 0.8, "density_cm2": 5, "width_mm": 5.5, "length": 1.2}])
    rgba, cells, kinds = atlas(opt.get("atlas_size", 2048), opt)
    dense = [c for c, k in zip(cells, kinds) if k == "dense"]
    area = 0.5 * np.linalg.norm(np.cross(Pb[Tb[keep][:, 1]] - Pb[Tb[keep][:, 0]],
                                         Pb[Tb[keep][:, 2]] - Pb[Tb[keep][:, 0]]), axis=1).sum()
    m = opt.get("segments", 7)
    rep = {"scalp_cm2": round(float(area * 1e4), 1), "hair_cm2": round(float(area * 1e4 * dens.mean()), 1),
           "under_hat_band": int((usable & covered).sum()), "usable": int(usable.sum())}
    allV, allN, allUV, allT, allW = [], [], [], [], []
    nverts = 0
    kd_body = cKDTree(Pb)
    for li, L in enumerate(layers):
        cell = 0.01 / np.sqrt(L["density_cm2"])                      # one root per cell^2 of scalp
        cand = np.flatnonzero(usable)
        cand = cand[rng.permutation(len(cand))]
        key = np.floor((sp[cand] + rng.uniform(0, cell, 3)) / cell).astype(np.int64)
        _, first = np.unique(key, axis=0, return_index=True)
        idx = cand[first]
        idx = idx[rng.random(len(idx)) < dens[idx]]                      # thinning out over the edge
        if not len(idx):
            continue
        taper = np.clip(inside[idx] / opt.get("taper_m", 0.02), 0.25, 1)  # shorter and flatter over the last 2 cm
        th = opt.get("thickness_m", 0.008) * taper
        pressed = covered[idx]
        th = np.where(pressed, np.clip(clear[idx] - 0.0015, 0.0006, th), th)
        length = (opt.get("base_length_m", 0.01) + opt.get("length_per_thickness", 1.4) * th) * L["length"]
        length *= taper * rng.uniform(0.75, 1.25, len(idx))
        length = np.clip(length, 0.004, opt.get("max_length_m", 0.04))
        tt_ = np.linspace(0, 1, m)[None, :]
        lift = (L["height"] * th)[:, None] * np.clip(tt_ * 3, 0, 1) + opt.get("root_lift_m", 0.0004)
        d0 = flow(sp[idx], sn[idx])
        paths, nrms = grow(sp[idx], sn[idx], d0, length, lift, scalp, flow, m, rng)
        w = (L["width_mm"] / 1000) * rng.uniform(0.75, 1.25, len(idx))
        widths = w[:, None] * (1 - 0.45 * tt_)
        cc = np.asarray(dense)[rng.integers(0, len(dense), len(idx))]
        V, Nv, UV, T = ribbons(paths, nrms, widths, cc, rng)
        _, jb = kd_body.query(sp[idx])                                  # skinned like the skin at the root
        Wv = np.repeat(Wb[jb], m * 2, axis=0)
        allV.append(V)
        allN.append(Nv)
        allUV.append(UV)
        allT.append(T + nverts)
        allW.append(Wv)
        nverts += len(V)
        rep[f"layer{li}_cards"] = int(len(idx))
        rep[f"layer{li}_pressed"] = int(pressed.sum())
    rep["triangles"] = int(sum(len(t) for t in allT))
    return dict(P=np.concatenate(allV), N=np.concatenate(allN), UV=np.concatenate(allUV), T=np.concatenate(allT),
                W=np.concatenate(allW), atlas=rgba, cells=cells, kinds=kinds), rep


def tail_of(g_hair, body_P, loc, lm, opt):
    """The ponytail's bundle from MakeHuman's shell: the shell's vertices standing off the skin behind the ears, laid
    along their main axis in slices; per slice the centre and the mean radius (smoothed). Returns (centres (k, 3),
    radii (k,), the shell's head part (points), its tail part (points)) with centres[0] at the tie (the end nearer
    the head's middle)."""
    used = np.unique(np.concatenate([np.asarray(g_hair["faces"][i]) for i in g_hair["keep"]]))
    P = np.asarray(g_hair["P"], np.float64)[used]
    d, _ = cKDTree(body_P).query(P)
    lp = loc(P)
    ear_z = 0.5 * (lm["ear_l"][2] + lm["ear_r"][2])
    # the bundle hangs free of the head: farther than tail_gap from the skin (the shell's volume over the crown and its
    # knot lie nearer), behind the ears and below the head's top
    tail = ((d > opt.get("tail_gap_m", 0.025)) & (lp[:, 2] < ear_z - opt.get("tail_behind_m", 0.02))
            & (lp[:, 1] < lp[:, 1].max() - opt.get("tail_below_top_m", 0.03)))
    T = P[tail]
    c0 = T.mean(0)
    _, _, vt = np.linalg.svd(T - c0, full_matrices=False)
    ax = vt[0]
    s = (T - c0) @ ax
    # the tie end: nearer the head's middle
    if np.linalg.norm(c0 + ax * s.max() - lm["mid"]) < np.linalg.norm(c0 + ax * s.min() - lm["mid"]):
        ax, s = -ax, -s
    k = opt.get("tail_slices", 28)
    edges = np.linspace(s.min(), s.max(), k + 1)
    C, Rr = [], []
    for i in range(k):
        sel = (s >= edges[i]) & (s <= edges[i + 1])
        if sel.sum() < 4:
            continue
        c = T[sel].mean(0)
        r = (T[sel] - c) - ((T[sel] - c) @ ax)[:, None] * ax
        C.append(c)
        Rr.append(np.linalg.norm(r, axis=1).mean())
    C, Rr = np.array(C), np.array(Rr)
    for _ in range(3):                                                  # a smooth bundle, not the shell's lumps
        C[1:-1] = 0.25 * C[:-2] + 0.5 * C[1:-1] + 0.25 * C[2:]
        Rr[1:-1] = 0.25 * Rr[:-2] + 0.5 * Rr[1:-1] + 0.25 * Rr[2:]
    return C, Rr, P[~tail], T


def along(C, s):
    """Points at arc fractions s (any shape) of the polyline C, and the unit tangent there."""
    seg = np.linalg.norm(np.diff(C, axis=0), axis=1)
    cum = np.r_[0, np.cumsum(seg)] / seg.sum()
    s = np.clip(s, 0, 1)
    i = np.clip(np.searchsorted(cum, s, side="right") - 1, 0, len(C) - 2)
    f = (s - cum[i]) / np.maximum(cum[i + 1] - cum[i], 1e-12)
    p = C[i] + (C[i + 1] - C[i]) * f[..., None]
    t = C[i + 1] - C[i]
    return p, t / np.maximum(np.linalg.norm(t, axis=-1, keepdims=True), 1e-12)


def resample(path, m):
    """A polyline (n, 3) resampled to m points evenly along its length."""
    seg = np.linalg.norm(np.diff(path, axis=0), axis=1)
    cum = np.r_[0, np.cumsum(seg)]
    if cum[-1] < 1e-9:
        return np.repeat(path[:1], m, 0)
    t = np.linspace(0, cum[-1], m)
    return np.stack([np.interp(t, cum, path[:, c]) for c in range(3)], 1)


def build_ponytail(item, g_hair, body, ctx, lm, opt, seed=5):
    """Hair combed back from the hairline into a ponytail, as strand cards: (P, N, UV, T, W, report).

    MakeHuman's ponytail01 (a shell with a painted picture) gives only the shape: where the bundle hangs (its axis and
    thickness slice by slice, tail_of) and how far the hair stands off the scalp over the head. Over the head the
    cards grow from the scalp (skin.hair_region with a woman's hairline) along the scalp towards the tie, lifted in
    layers within the shell's thickness, and gather onto a ring round the tie; the tail is cards hanging from the tie
    along the bundle's axis at three depths (the inner ones fill it, the outer ones give the silhouette), twisting a
    little and ending at uneven lengths; a few cards wrap round the tie (a lock round the elastic). Head cards are
    skinned like the skin at their root, the tail's like the shell's nearest vertex."""
    rng = np.random.default_rng(seed)
    import skin as sk
    Pb, Tb, Wb = body["P"], body["T"], body["W"]
    R, mid = lm["R"], lm["mid"]
    loc = lambda p: (p - mid) @ R.T
    names = ctx["names"]
    cols = [i for i, nm in enumerate(names) if nm.startswith(("head", "neck"))]
    keep = Wb[Tb][:, :, cols].sum(2).min(1) > 0.5
    sp, sn, st, sb = sample_tris(Pb, Tb[keep], opt.get("scalp_samples", 160000), rng)
    scalp = Scalp(sp, sn)
    ls = loc(sp)
    dens, inside = sk.hair_region(ls, lm, opt.get("region", {}))
    C, Rr, shell_head, shell_tail = tail_of(g_hair, Pb, loc, lm, opt)
    tie, tie_dir = along(C, np.array(0.0))
    r_tie = float(Rr[0]) * opt.get("tie_squeeze", 0.8)
    kd_shell = cKDTree(shell_head)
    rgba, cells, kinds = atlas(opt.get("atlas_size", 2048), opt)
    dense = np.asarray([c for c, k in zip(cells, kinds) if k == "dense"])
    allV, allN, allUV, allT, allW = [], [], [], [], []
    nverts = 0
    rep = {"tail_length_m": round(float(np.linalg.norm(np.diff(C, axis=0), axis=1).sum()), 3),
           "tail_radius_mm": [round(float(Rr.min() * 1000), 1), round(float(Rr.max() * 1000), 1)],
           "tie": [round(float(x), 3) for x in tie]}

    def add(V, Nv, UV, T, Wv):
        nonlocal nverts
        allV.append(V)
        allN.append(Nv)
        allUV.append(UV)
        allT.append(T + nverts)
        allW.append(Wv)
        nverts += len(V)

    Wh = np.asarray(g_hair["W"], np.float64)
    used = np.unique(np.concatenate([np.asarray(g_hair["faces"][i]) for i in g_hair["keep"]]))
    kd_hair = cKDTree(np.asarray(g_hair["P"], np.float64)[used])
    ref = np.array([1.0, 0.0, 0.0])

    def tail_frame(s):
        """Points and two unit axes across the bundle at arc fractions s."""
        c, t = along(C, s)
        e1 = np.cross(t, ref)
        e1 /= np.maximum(np.linalg.norm(e1, axis=-1, keepdims=True), 1e-12)
        return c, t, e1, np.cross(t, e1)

    # ---- over the head: from the scalp to the tie
    def flow(p, nrm):
        return tangent(tie[None, :] - p, nrm)
    m = opt.get("head_segments", 12)
    kd_body = cKDTree(Pb)
    usable = dens > 0.02
    for li, L in enumerate(opt.get("head_layers", [{"lift": 0.2, "density_cm2": 2.6, "width_mm": 7.0},
                                                    {"lift": 0.55, "density_cm2": 1.8, "width_mm": 8.0},
                                                    {"lift": 0.9, "density_cm2": 1.1, "width_mm": 9.0}])):
        cell = 0.01 / np.sqrt(L["density_cm2"])
        cand = np.flatnonzero(usable)
        cand = cand[rng.permutation(len(cand))]
        key = np.floor((sp[cand] + rng.uniform(0, cell, 3)) / cell).astype(np.int64)
        _, first = np.unique(key, axis=0, return_index=True)
        idx = cand[first]
        idx = idx[rng.random(len(idx)) < dens[idx]]
        if not len(idx):
            continue
        dist = np.linalg.norm(sp[idx] - tie, axis=1)
        length = np.maximum(dist * opt.get("path_factor", 1.35), 0.01)
        steps = opt.get("grow_steps", 40)
        flat = np.clip(inside[idx] / opt.get("edge_m", 0.012), 0.2, 1)      # flatter over the hairline's last cm
        paths, nrms = grow(sp[idx], sn[idx], flow(sp[idx], sn[idx]), length, np.zeros((len(idx), steps)),
                           scalp, flow, steps, rng)
        # end where the strand comes nearest the tie, then gather onto the tie's ring
        dT = np.linalg.norm(paths - tie, axis=2)
        out_p, out_n = np.zeros((len(idx), m, 3)), np.zeros((len(idx), m, 3))
        for k_ in range(len(idx)):
            e = int(np.argmin(dT[k_])) + 1
            pp = resample(paths[k_, :max(e, 2)], m)
            out_p[k_] = pp
            _, jn = scalp.kd.query(pp)
            out_n[k_] = scalp.N[jn]
        thick = np.clip(kd_shell.query(out_p.reshape(-1, 3))[0].reshape(len(idx), m),
                        opt.get("min_thick_m", 0.003), opt.get("max_thick_m", 0.012))
        tt_ = np.linspace(0, 1, m)[None, :]
        lift = (L["lift"] * flat)[:, None] * thick * np.clip(tt_ * 4, 0, 1) + opt.get("root_lift_m", 0.0004)
        out_p = out_p + out_n * lift[..., None]
        # gather: within gather_m of the tie each point is drawn onto the tie's ring (radius r_tie about the tie)
        v = out_p - tie
        dv = np.linalg.norm(v, axis=2, keepdims=True)
        g = np.clip((opt.get("gather_m", 0.035) - dv) / opt.get("gather_m", 0.035), 0, 1)
        g = g * g * (3 - 2 * g)
        out_p = tie + v / np.maximum(dv, 1e-9) * (dv * (1 - g) + (r_tie * (0.6 + 0.4 * L["lift"])) * g)
        # narrower cards over the hairline's last cm: the edge thins out into single strands, no hard line of roots
        edge = np.clip(inside[idx] / opt.get("edge_m", 0.012), 0, 1)
        w = (L["width_mm"] / 1000) * rng.uniform(0.75, 1.25, len(idx)) * (opt.get("edge_width", 0.4)
                                                                            + (1 - opt.get("edge_width", 0.4)) * edge)
        cc = dense[rng.integers(0, len(dense), len(idx))]
        _, jb = kd_body.query(sp[idx])
        # a share of the cards goes on through the elastic into the tail (the hair over the head is the tail's hair:
        # ending them all at the tie left a notch between the head and the tail seen from the side)
        go = rng.random(len(idx)) < L.get("into_tail", opt.get("into_tail", 0.0))
        go &= edge > 0.5
        stay = ~go
        if stay.any():
            widths = w[stay, None] * (1 - 0.35 * tt_)
            V, Nv, UV, T = ribbons(out_p[stay], out_n[stay], widths, cc[stay], rng, twist=opt.get("head_twist", 0.12))
            add(V, Nv, UV, T, np.repeat(Wb[jb[stay]], m * 2, axis=0))
        if go.any():
            k = int(go.sum())
            mx = opt.get("into_tail_segments", 6)
            s_end = rng.uniform(*opt.get("into_tail_reach", (0.12, 0.55)), k)
            ss = np.linspace(0, 1, mx + 1)[None, 1:] * s_end[:, None]          # (k, mx), s > 0
            c, t, e1, e2 = tail_frame(ss)
            # leave the ring on the side the strand reached it from, and keep that side down the tail
            u0 = out_p[go, -1] - tie
            u0 -= (u0 @ tie_dir)[:, None] * tie_dir[None, :]
            a0 = np.arctan2(np.einsum("kd,kd->k", u0, e2[:, 0]), np.einsum("kd,kd->k", u0, e1[:, 0]))
            ang = a0[:, None] + rng.normal(0, 0.04, (k, mx)).cumsum(1)
            radial = np.cos(ang)[..., None] * e1 + np.sin(ang)[..., None] * e2
            depth = opt.get("into_tail_depth", 0.8) + 0.2 * L["lift"]
            r = np.interp(ss, np.linspace(0, 1, len(Rr)), Rr) * depth
            r = np.where(ss < 0.06, np.minimum(r, r_tie * depth + (r - r_tie * depth) * ss / 0.06), r)
            pts = np.concatenate([out_p[go], c + radial * r[..., None]], 1)
            nrm = np.concatenate([out_n[go], radial], 1)
            m2 = m + mx
            tt2 = np.linspace(0, 1, m2)[None, :]
            widths = w[go, None] * (1 - 0.45 * tt2 ** 1.5)
            V, Nv, UV, T = ribbons(pts, nrm, widths, cc[go], rng, twist=opt.get("head_twist", 0.12))
            # the head part skinned like the skin at the root, the part in the tail like the tail (the shell)
            W_head = np.repeat(Wb[jb[go]], m * 2, axis=0).reshape(k, m * 2, -1)
            _, jh = kd_hair.query(V.reshape(k, m2 * 2, 3)[:, m * 2:].reshape(-1, 3))
            W_tail = Wh[used[jh]].reshape(k, mx * 2, -1)
            add(V, Nv, UV, T, np.concatenate([W_head, W_tail], 1).reshape(k * m2 * 2, -1))
        rep[f"head{li}_cards"] = int(len(idx))
        rep[f"head{li}_into_tail"] = int(go.sum())

    # ---- fine hairs along the low hairline (nape, behind the ears): short narrow cards of a few single strands
    # from inside the edge outwards (down, away from the tie), lying on the scalp under the combed cards and ending in
    # their thin uneven tips, so the combed hair fades into the skin instead of stopping on a line of card roots
    fz = opt.get("fuzz")
    if fz:
        ear_y = 0.5 * (lm["ear_l"][1] + lm["ear_r"][1])
        ear_z = 0.5 * (lm["ear_l"][2] + lm["ear_r"][2])
        band = (inside > fz.get("inner_m", 0.003)) & (inside < fz.get("outer_m", 0.016))
        band &= (ls[:, 1] < ear_y + fz.get("above_ear_m", 0.012)) & (ls[:, 2] < ear_z + fz.get("ahead_of_ear_m", 0.004))
        cand = np.flatnonzero(band)
        cell = 0.01 / np.sqrt(fz.get("density_cm2", 22.0))
        cand = cand[rng.permutation(len(cand))]
        key = np.floor((sp[cand] + rng.uniform(0, cell, 3)) / cell).astype(np.int64)
        _, first = np.unique(key, axis=0, return_index=True)
        idx = cand[first]
        if len(idx):
            mf = fz.get("segments", 5)

            def away(p, nrm):
                return tangent(p - tie[None, :], nrm)
            d0 = away(sp[idx], sn[idx])
            ang = rng.normal(0, fz.get("spread_rad", 0.35), len(idx))
            d0 = d0 * np.cos(ang)[:, None] + np.cross(sn[idx], d0) * np.sin(ang)[:, None]
            length = rng.uniform(*fz.get("length_m", (0.008, 0.02)), len(idx))
            paths, nrms = grow(sp[idx], sn[idx], d0, length, np.full((len(idx), mf), fz.get("lift_m", 0.0003)),
                               scalp, away, mf, rng)
            cc = dense[rng.integers(0, len(dense), len(idx))].copy()
            du = (cc[:, 2] - cc[:, 0]) * fz.get("u_window", 0.14)
            a = cc[:, 0] + rng.random(len(idx)) * (cc[:, 2] - cc[:, 0] - du)
            vlo = cc[:, 1] + (cc[:, 3] - cc[:, 1]) * fz.get("v_from", 0.45)
            cc = np.c_[a, vlo, a + du, cc[:, 3]]
            widths = rng.uniform(*fz.get("width_m", (0.002, 0.003)), len(idx))[:, None] * np.ones((1, mf))
            V, Nv, UV, T = ribbons(paths, nrms, widths, cc, rng, twist=0.2)
            _, jb = kd_body.query(sp[idx])
            add(V, Nv, UV, T, np.repeat(Wb[jb], mf * 2, axis=0))
        rep["fuzz_cards"] = int(len(idx))

    # ---- the tail: hanging from the tie along the bundle
    mt = opt.get("tail_segments", 16)
    for li, L in enumerate(opt.get("tail_layers", [{"depth": 0.35, "count": 60, "width_mm": 9.0},
                                                    {"depth": 0.7, "count": 90, "width_mm": 9.0},
                                                    {"depth": 1.0, "count": 130, "width_mm": 8.0}])):
        n = L["count"]
        phi = rng.uniform(0, 2 * np.pi, n)
        s0 = rng.uniform(0.0, 0.04, n)
        s1 = np.clip(rng.uniform(opt.get("tail_end_min", 0.72), 1.0, n) + (0.08 if L["depth"] < 0.5 else 0), 0, 1)
        tt_ = np.linspace(0, 1, mt)[None, :]
        s = s0[:, None] + (s1 - s0)[:, None] * tt_
        c, t = along(C, s)
        e1 = np.cross(t, ref)
        e1 /= np.maximum(np.linalg.norm(e1, axis=2, keepdims=True), 1e-12)
        e2 = np.cross(t, e1)
        twist = phi[:, None] + rng.normal(0, 0.35, (n, 1)) * tt_ + rng.normal(0, 0.05, (n, mt)).cumsum(1) * 0.3
        radial = np.cos(twist)[..., None] * e1 + np.sin(twist)[..., None] * e2
        r = np.interp(s, np.linspace(0, 1, len(Rr)), Rr)
        r = r * L["depth"] * rng.uniform(0.85, 1.05, (n, 1))
        r = np.where(s < 0.06, np.minimum(r, r_tie * L["depth"] + (r - r_tie * L["depth"]) * s / 0.06), r)
        pts = c + radial * r[..., None]
        w = (L["width_mm"] / 1000) * rng.uniform(0.8, 1.2, n)
        widths = w[:, None] * (1 - 0.55 * tt_ ** 1.5)
        cc = dense[rng.integers(0, len(dense), n)]
        V, Nv, UV, T = ribbons(pts, radial, widths, cc, rng, twist=opt.get("tail_twist", 0.1))
        _, jh = kd_hair.query(V)
        add(V, Nv, UV, T, Wh[used[jh]])
        rep[f"tail{li}_cards"] = int(n)

    # ---- a lock wrapped round the tie
    nw = opt.get("wrap_cards", 6)
    mw = 14
    for k_ in range(nw):
        a0 = rng.uniform(0, 2 * np.pi)
        tt_ = np.linspace(0, 1, mw)
        ang = a0 + tt_ * 2 * np.pi * rng.uniform(0.9, 1.3)
        s = 0.012 + 0.018 * tt_ + rng.uniform(-0.004, 0.004)
        c, t = along(C, s)
        e1 = np.cross(t, ref)
        e1 /= np.maximum(np.linalg.norm(e1, axis=1, keepdims=True), 1e-12)
        e2 = np.cross(t, e1)
        radial = np.cos(ang)[:, None] * e1 + np.sin(ang)[:, None] * e2
        r = np.interp(s, np.linspace(0, 1, len(Rr)), Rr)
        rr = np.minimum(r, r_tie) * 1.02 + 0.0015
        pts = (c + radial * rr[:, None])[None]
        V, Nv, UV, T = ribbons(pts, radial[None], np.full((1, mw), 0.009), dense[rng.integers(0, len(dense), 1)], rng,
                               twist=0.0)
        _, jh = kd_hair.query(V)
        add(V, Nv, UV, T, Wh[used[jh]])
    rep["wrap_cards"] = int(nw)
    rep["triangles"] = int(sum(len(t) for t in allT))
    return dict(P=np.concatenate(allV), N=np.concatenate(allN), UV=np.concatenate(allUV), T=np.concatenate(allT),
                W=np.concatenate(allW), atlas=rgba, cells=cells, kinds=kinds), rep


def brow_samples(g_brows, n=40000, seed=9):
    """Points on the fitted MakeHuman brow strip and the painted hair's alpha there (0..1)."""
    import textures as tx
    rng = np.random.default_rng(seed)
    tex = np.asarray(Image.open(g_brows["texture"]).convert("RGBA"))
    tv, tt = tx.triangles([g_brows["faces"][i] for i in g_brows["keep"]], [g_brows["fuv"][i] for i in g_brows["keep"]])
    Pw = np.asarray(g_brows["P"], np.float64)
    bp, bn, bt, bb = sample_tris(Pw, tv, n, rng)
    return bp, alpha_of(tex, np.asarray(g_brows["VT"])[tt], bt, bb)


def build_brows(item, g_brows, body, ctx, lm, opt, cells, kinds, seed=9):
    """Brow cards from the fitted MakeHuman brow strip: grown from the skin under its painted hairs."""
    rng = np.random.default_rng(seed)
    import textures as tx
    Pb, Tb, Wb = body["P"], body["T"], body["W"]
    R, mid = lm["R"], lm["mid"]
    loc = lambda p: (p - mid) @ R.T
    names = ctx["names"]
    cols = [i for i, nm in enumerate(names) if nm.startswith("head")]
    keep = Wb[Tb][:, :, cols].sum(2).min(1) > 0.5
    sp, sn, _, _ = sample_tris(Pb, Tb[keep], opt.get("skin_samples", 80000), rng)
    scalp = Scalp(sp, sn)
    bp, a = brow_samples(g_brows, opt.get("brow_samples", 40000))
    # roots: the skin under painted brow hair, by the paint's density
    root_p = bp[rng.random(len(bp)) < np.clip((a - 0.15) / 0.6, 0, 1) * opt.get("keep_share", 0.035)]
    root_p, root_n = scalp.project(root_p)
    q = loc(root_p)
    rep = {"cards": int(len(root_p))}
    if not len(root_p):
        return None, rep
    side = np.sign(q[:, 0])
    ax = np.abs(q[:, 0])
    x0, x1 = np.percentile(ax, 3), np.percentile(ax, 97)
    s = np.clip((ax - x0) / max(x1 - x0, 1e-6), 0, 1)                  # 0 inner .. 1 outer end
    dl = np.c_[side * (0.25 + 1.1 * s), 1.0 - 1.35 * s, 0.15 * np.ones_like(s)]
    d = tangent(dl @ R, root_n)

    def flow(p, nrm):
        qq = loc(p)
        ss = np.clip((np.abs(qq[:, 0]) - x0) / max(x1 - x0, 1e-6), 0, 1)
        return tangent(np.c_[np.sign(qq[:, 0]) * (0.25 + 1.1 * ss), 1.0 - 1.35 * ss, 0.1 * np.ones_like(ss)] @ R, nrm)
    m = 5
    length = rng.uniform(opt.get("length_mm", (5, 9))[0], opt.get("length_mm", (5, 9))[1], len(root_p)) / 1000
    length *= 1 - 0.35 * s                                             # shorter at the tail
    lift = (opt.get("lift_mm", 0.6) / 1000) * np.clip(np.linspace(0, 1, m)[None, :] * 2.5, 0, 1) + 0.0002
    lift = np.repeat(lift, len(root_p), 0)
    paths, nrms = grow(root_p, root_n, d, length, lift, scalp, flow, m, rng)
    sparse = [c for c, k in zip(cells, kinds) if k == "brow"] or [c for c, k in zip(cells, kinds) if k == "sparse"]
    cc = np.asarray(sparse)[rng.integers(0, len(sparse), len(root_p))]
    w = (opt.get("width_mm", 1.4) / 1000) * rng.uniform(0.7, 1.3, len(root_p))
    widths = w[:, None] * (1 - 0.4 * np.linspace(0, 1, m)[None, :])
    V, Nv, UV, T = ribbons(paths, nrms, widths, cc, rng, twist=0.15)
    _, jb = cKDTree(Pb).query(root_p)
    Wv = np.repeat(Wb[jb], m * 2, axis=0)
    rep["triangles"] = int(len(T))
    return dict(P=V, N=Nv, UV=UV, T=T, W=Wv), rep


def png(a):
    b = io.BytesIO()
    Image.fromarray(a).save(b, format="PNG")
    return b.getvalue()

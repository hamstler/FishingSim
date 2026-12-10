"""Tileable PBR textures of the rods' materials, painted from noise in numpy (no downloaded pictures, the same bytes on
every run): per kind a base colour (sRGB), an ORM (R occlusion, G roughness, B metallic; absolute values, the
material's factors are 1) and an OpenGL normal map (glTF), each tile a square of KINDS[kind]["tile_mm"].

    X:/Gra/FishingSim/build/venv/Scripts/python.exe -I tools/equipment_factory/cad/rod_textures.py OUT_DIR [kind ...]

Tinted kinds (everything but cork) paint a near-white base colour that the material's baseColorFactor (the series'
colour) multiplies; cork paints its own colour. Every noise is periodic on the tile (filtered white noise on a torus,
integer wave numbers, periodic distances), so the tile repeats without a seam. Heights are in mm and the normal map
is their true slope x NORMAL_GAIN, so a 0.2 mm pit is as deep on a 25 mm grip as it is in life.
Writes OUT_DIR/<kind>_base.png, _orm.png, _nrm.png and textures.json (tile sizes, means)."""
import json
import os
import sys

import numpy as np
from PIL import Image
from scipy.spatial import cKDTree

NORMAL_GAIN = 1.0

# tile_mm: the square tile's side; px: its pixels; uv: how rod_uv maps it ("axial": u round the blank axis, v along
# it; "box": planar by the triangle's main axis); tint: base colour is a near-white multiplied by the factor
KINDS = {
    "cork":     dict(tile_mm=76.2, px=2048, uv="axial", tint=False),   # six 12.7 mm rings, grade A with filler
    "cork_flor": dict(tile_mm=76.2, px=2048, uv="axial", tint=False),  # premium "flor": few, small lenticels
    "cork_agglo": dict(tile_mm=38.1, px=1024, uv="axial", tint=False),  # agglomerated (composite) cork tube
    "cork_burl": dict(tile_mm=76.2, px=2048, uv="axial", tint=False),  # burl cork rings
    "cork_rubber": dict(tile_mm=38.1, px=1024, uv="axial", tint=False),  # rubberised cork (granules in rubber)
    "eva":      dict(tile_mm=24.0, px=1024, uv="axial", tint=True),
    "shrink":   dict(tile_mm=12.0, px=1024, uv="axial", tint=True),
    "rubber":   dict(tile_mm=10.0, px=512, uv="axial", tint=True),
    "seat":     dict(tile_mm=20.0, px=1024, uv="axial", tint=True),
    "alu":      dict(tile_mm=6.0, px=512, uv="axial", tint=True, flat="polar"),
    "frame":    dict(tile_mm=6.0, px=512, uv="box", tint=True),
    "thread":   dict(tile_mm=6.0, px=1024, uv="axial", tint=True),
    "blank_f0": dict(tile_mm=40.0, px=1024, uv="axial", tint=True),    # gloss lacquer
    "blank_f1": dict(tile_mm=20.0, px=1024, uv="axial", tint=True),    # matt carbon
    "blank_f2": dict(tile_mm=10.0, px=1024, uv="axial", tint=True),    # metallic flake under lacquer
    "blank_f3": dict(tile_mm=24.0, px=1024, uv="axial", tint=True),    # unsanded carbon (tape spiral)
    "blank_f4": dict(tile_mm=60.0, px=1024, uv="axial", tint=True),    # lacquered ash
    "blank_f5": dict(tile_mm=30.0, px=1024, uv="axial", tint=True),    # glass fibre
    "blank_f6": dict(tile_mm=12.0, px=1024, uv="axial", tint=True),    # woven 3K twill
}


# ------------------------------------------------------------------------------------------------ periodic noise
def _k(n):
    k = np.fft.fftfreq(n) * n                    # integer wave numbers: cycles per tile
    return np.meshgrid(k, k)                      # kx along u (columns), ky along v (rows)


def noise(rng, n, size_px, stretch=1.0, angle=0.0, kind="gauss"):
    """Unit-variance periodic noise with features of about size_px pixels; stretch > 1 lengthens them along angle
    (radians from +u)."""
    kx, ky = _k(n)
    c, s = np.cos(angle), np.sin(angle)
    ka = (kx * c + ky * s) * stretch              # along: long features -> low frequency
    kb = -kx * s + ky * c
    kc = n / max(size_px, 0.5)
    r2 = (ka ** 2 + kb ** 2) / kc ** 2
    amp = np.exp(-r2) if kind == "gauss" else 1.0 / (1.0 + r2) ** 1.5
    amp[0, 0] = 0.0
    f = np.real(np.fft.ifft2(np.fft.fft2(rng.standard_normal((n, n))) * amp))
    return (f - f.mean()) / (f.std() + 1e-12)


def fbm(rng, n, size_px, octaves=4, gain=0.55, **kw):
    out, a, tot = np.zeros((n, n)), 1.0, 0.0
    for i in range(octaves):
        out += a * noise(rng, n, size_px / 2 ** i, **kw)
        tot += a
        a *= gain
    return out / tot


def points(rng, n, count):
    return rng.random((count, 2)) * n


def nearest(n, pts, k=2):
    """Distances (px) from every pixel to its k nearest points on the torus, and their indices."""
    yy, xx = np.mgrid[0:n, 0:n]
    q = np.stack([xx.ravel() + 0.5, yy.ravel() + 0.5], 1)
    tree = cKDTree(np.mod(pts, n), boxsize=n)
    d, i = tree.query(q, k=k, workers=-1)
    return d.reshape(n, n, k), i.reshape(n, n, k)


def splat(n, pts, radius, depth, aspect=1.0, angle=0.0, profile="cos"):
    """Sum of dimples (periodic): per point a radius (px), depth, and an ellipse aspect/angle. Returns a field."""
    out = np.zeros((n, n))
    pts = np.asarray(pts)
    radius = np.broadcast_to(radius, len(pts))
    depth = np.broadcast_to(depth, len(pts))
    aspect = np.broadcast_to(aspect, len(pts))
    angle = np.broadcast_to(angle, len(pts))
    for (x, y), r, dp, a, an in zip(pts, radius, depth, aspect, angle):
        R = int(np.ceil(r * max(a, 1.0))) + 2
        xs = np.arange(int(x) - R, int(x) + R + 1)
        ys = np.arange(int(y) - R, int(y) + R + 1)
        X, Y = np.meshgrid(xs + 0.5 - x, ys + 0.5 - y)
        c, s = np.cos(an), np.sin(an)
        u = (X * c + Y * s) / (r * a)
        v = (-X * s + Y * c) / r
        d = np.sqrt(u * u + v * v)
        if profile == "cos":
            w = np.where(d < 1, 0.5 + 0.5 * np.cos(np.pi * np.minimum(d, 1)), 0.0)
        else:                                     # flat-bottomed pit with a soft rim
            w = np.clip((1.0 - d) / 0.35, 0, 1)
        out[np.ix_(ys % n, xs % n)] += dp * w
    return out


def to_normal(h_mm, tile_mm, gain=NORMAL_GAIN):
    """OpenGL (glTF) normal map of a height field in mm: +X along u (columns), +Y up the picture (-rows)."""
    n = h_mm.shape[0]
    px = tile_mm / n
    dx = (np.roll(h_mm, -1, 1) - np.roll(h_mm, 1, 1)) / (2 * px)
    dy = (np.roll(h_mm, -1, 0) - np.roll(h_mm, 1, 0)) / (2 * px)        # d/drow
    nx, ny, nz = -dx * gain, dy * gain, np.ones_like(dx)
    ln = np.sqrt(nx * nx + ny * ny + nz * nz)
    return np.stack([nx / ln, ny / ln, nz / ln], -1)


def ao_from(h_mm, tile_mm, radius_mm, strength):
    """Cavity occlusion: how far a point lies below its blurred neighbourhood (periodic blur in Fourier space)."""
    n = h_mm.shape[0]
    kx, ky = _k(n)
    sig = radius_mm / tile_mm * n
    g = np.exp(-(kx ** 2 + ky ** 2) * (2 * np.pi * sig / n) ** 2 / 2)
    blur = np.real(np.fft.ifft2(np.fft.fft2(h_mm) * g))
    return np.clip(1.0 - strength * np.maximum(blur - h_mm, 0) / radius_mm, 0.0, 1.0)


def lin2srgb(c):
    c = np.clip(c, 0, 1)
    return np.where(c <= 0.0031308, c * 12.92, 1.055 * c ** (1 / 2.4) - 0.055)


def srgb2lin(c):
    c = np.asarray(c, float)
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


# --------------------------------------------------------------------------------------------------------- kinds
CORK_GRADES = {
    # pit / small: quantile of the big / small lenticel fields (higher: fewer), specks: count factor of the
    # 0.05-0.25 mm lenticels, fill: paste where the fill noise is above it (lower: more filled), shade: ring-to-ring
    # spread, mott: mottling, honey: sRGB colour
    "standard": dict(pit=0.962, small=0.988, specks=1.0, fill=0.55, shade=0.07, mott=0.13,
                     honey=(0.74, 0.57, 0.38)),
    "flor": dict(pit=0.993, small=0.997, specks=0.3, fill=-0.2, shade=0.035, mott=0.08,
                 honey=(0.78, 0.62, 0.43)),
}


def cork(rng, n, tile, grade="standard"):
    """Six glued 12.7 mm rings of natural cork, each punched at its own angle to the bark (its grain and lenticels
    run its own way) and of its own shade; lenticels (pits, 0.3-3 mm, dark, some filled with lighter cork paste),
    mottling, a fine cellular roughness and a glue line with a slight groove between rings. grade (CORK_GRADES):
    "standard" = a grade-A grip with filler, "flor" = the premium select with few, small lenticels."""
    g = CORK_GRADES[grade]
    rings = 6
    ring_px = n / rings
    rows = np.arange(n)[:, None] + 0.5
    ring_id = np.floor(rows / ring_px).astype(int)
    col = np.zeros((n, n, 3))
    h = np.zeros((n, n))
    rough = np.zeros((n, n))
    pit_mask = np.zeros((n, n))
    honey = srgb2lin(np.array(g["honey"]))
    for r in range(rings):
        band = (ring_id == r)[:, 0]
        ang = rng.uniform(0, np.pi)
        shade = rng.normal(1.0, g["shade"])
        hue = np.array([1.0, rng.normal(1.0, 0.03), rng.normal(1.0, 0.06)])
        grain = noise(rng, n, n / 260, stretch=3.5, angle=ang)                  # ~0.3 x 1 mm streaks
        mott = fbm(rng, n, n / 14, octaves=3)                                  # ~5 mm mottling
        mott2 = noise(rng, n, n / 60, stretch=2.0, angle=ang)                  # ~1.3 mm patches
        fine = noise(rng, n, n / 900)                                          # cells
        # lenticels: thresholded stretched blobs (periodic), sizes 0.3-3 mm
        blob = fbm(rng, n, n / 70, octaves=3, stretch=2.6, angle=ang)
        thr = np.quantile(blob[band], g["pit"])
        pits = np.clip((blob - thr) / 0.35, 0, 1)
        small = noise(rng, n, n / 420, stretch=2.0, angle=ang)
        sthr = np.quantile(small[band], g["small"])
        pits = np.maximum(pits, np.clip((small - sthr) / 0.5, 0, 1) * 0.8)
        # specks: the many small lenticels, 0.05-0.25 mm, stretched along the grain
        cnt = int(70 * g["specks"] * (tile / 10) ** 2 / rings)
        P = points(rng, n, cnt)
        P[:, 1] = (r + P[:, 1] / n) * ring_px
        sp = splat(n, P, rng.uniform(0.03, 0.12, cnt) / (tile / n), 1.0, aspect=rng.uniform(1.2, 3.0, cnt),
                   angle=ang)
        pits = np.maximum(pits, np.clip(sp, 0, 1) * 0.85)
        filled = (fbm(rng, n, n / 40, octaves=2) > g["fill"]).astype(float)   # cork paste in some
        c = honey * shade * hue
        c = c[None, None, :] * (1.0 + g["mott"] * mott[..., None] + 0.07 * mott2[..., None] + 0.06 * grain[..., None]
                                + 0.04 * fine[..., None])
        dark = srgb2lin(np.array([0.30, 0.18, 0.09]))
        paste = honey * 1.08
        pit_col = dark * (1 - filled[..., None]) + paste * filled[..., None]
        c = c * (1 - pits[..., None]) + pit_col * pits[..., None]
        hh = 0.018 * fine + 0.012 * grain + 0.02 * mott + 0.01 * mott2 - 0.22 * pits * (1 - 0.8 * filled)
        rr = 0.72 + 0.05 * grain + 0.03 * fine + 0.14 * pits * (1 - filled) - 0.08 * pits * filled
        col[band] = c[band]
        h[band] = hh[band]
        rough[band] = rr[band]
        pit_mask[band] = (pits * (1 - 0.8 * filled))[band]
    # glue lines between rings (and at the tile's edge, the sixth ring's end)
    d = np.abs(((rows + ring_px / 2) % ring_px) - ring_px / 2)               # px from the nearest joint
    wob = noise(rng, n, n / 30)[:1, :] * 2.0                                # the joint wanders (u)
    joint = np.exp(-((d + wob) / (n * 0.0016)) ** 2)                        # ~0.12 mm
    groove = np.exp(-((d + wob) / (n * 0.0035)) ** 2)
    col *= (1 - 0.45 * joint)[..., None]
    h -= 0.05 * groove
    rough += 0.05 * groove
    ao = ao_from(h, tile, 0.4, 1.6) * (1 - 0.25 * pit_mask)
    return col, h, np.clip(rough, 0.3, 0.95), np.zeros((n, n)), ao


def _granule_cells(rng, n, P, weight, warp_px, warp_size_px):
    """Granules as a multiplicatively weighted Voronoi diagram (curved borders, sizes by weight) looked up through
    a periodic domain warp (wobbling, rounded outlines). Returns the cell index per pixel and the distance (px)
    to the nearest border."""
    yy, xx = np.mgrid[0:n, 0:n] + 0.5
    wx = noise(rng, n, warp_size_px) * warp_px
    wy = noise(rng, n, warp_size_px) * warp_px
    q = np.stack([np.mod(xx + wx, n).ravel(), np.mod(yy + wy, n).ravel()], 1)
    tree = cKDTree(np.mod(P, n), boxsize=n)
    d, i = tree.query(q, k=8, workers=-1)
    dw = d / weight[i]
    o = np.argsort(dw, 1)
    r = np.arange(len(q))
    c0, c1 = o[:, 0], o[:, 1]
    cell = i[r, c0]
    edge = (dw[r, c1] - dw[r, c0]) * weight[cell] * 0.5
    return cell.reshape(n, n), edge.reshape(n, n)


def granules(rng, n, tile, style):
    """Cork bound from granules (periodic Voronoi cells, each a granule of its own shade and grain direction):
    "agglo" = agglomerated cork, ~1 mm honey granules packed tight with dark glue seams, sanded flush;
    "rubber" = rubberised cork, ~1.3 mm cork granules in a dark grey rubber binder;
    "burl" = burl cork rings: ~2.6 mm pieces of burl, chocolate to tan with dark swirling figure, the 12.7 mm
    rings' glue lines between them."""
    px = tile / n
    size = dict(agglo=1.0, rubber=0.9, burl=1.1)[style]                     # mean granule size, mm
    cnt = int(tile * tile / (size * size) * 1.15)
    P = points(rng, n, cnt)
    warp = dict(agglo=0.1, rubber=0.1, burl=0.15)[style]                   # outline wobble, x granule size
    cell, edge = _granule_cells(rng, n, P, rng.lognormal(0.0, 0.3, cnt), warp * size / px, 1.6 * size / px)
    edge = edge * px                                                          # mm to the seam
    shade = rng.normal(1.0, dict(agglo=0.09, rubber=0.12, burl=0.25)[style], cnt)
    hue = rng.normal(1.0, 0.05, cnt)
    ang = rng.uniform(0, np.pi, cnt)
    # the granule's grain: two stretched noises at right angles mixed by the cell's angle (no per-cell field)
    g0 = noise(rng, n, n / (tile / 0.35), stretch=3.0, angle=0.0)
    g1 = noise(rng, n, n / (tile / 0.35), stretch=3.0, angle=np.pi / 2)
    w = np.cos(ang[cell]) ** 2
    grain = w * g0 + (1 - w) * g1
    fine = noise(rng, n, n / (tile / 0.08))
    mott = fbm(rng, n, n / (tile / 4.0), octaves=3)
    if style == "rubber":
        binder = rng.random(cnt) < 0.42                                       # cells that are rubber, not cork
        gap = np.clip((0.06 - edge) / 0.03, 0, 1)                             # rubber round every granule
        rub = np.maximum(binder[cell].astype(float), gap)
        corkc = srgb2lin(np.array([0.66, 0.48, 0.31])) * (shade * hue)[cell][..., None] * \
            (1 + 0.07 * grain + 0.05 * fine)[..., None]
        rubc = srgb2lin(np.array([0.16, 0.155, 0.15])) * (1 + 0.06 * fine + 0.05 * mott)[..., None]
        col = corkc * (1 - rub[..., None]) + rubc * rub[..., None]
        pits = np.clip(noise(rng, n, n / (tile / 0.15)) - 2.3, 0, 1) * (1 - rub)
        h = 0.01 * fine + 0.012 * grain * (1 - rub) - 0.03 * pits - 0.008 * rub
        rough = 0.74 + 0.04 * fine - 0.08 * rub + 0.1 * pits
        ao = ao_from(h, tile, 0.15, 1.2)
        return col, h, np.clip(rough, 0.3, 0.95), np.zeros((n, n)), ao
    if style == "agglo":
        base = srgb2lin(np.array([0.72, 0.55, 0.36]))
        seam = np.exp(-(edge / 0.035) ** 2)
        col = base * (shade * hue)[cell][..., None] * (1 + 0.06 * grain + 0.05 * fine + 0.05 * mott)[..., None]
        col *= (1 - 0.4 * seam)[..., None]
        voids = np.clip((0.05 - edge) / 0.04, 0, 1) * (noise(rng, n, n / (tile / 0.5)) > 0.8)
        col = col * (1 - 0.6 * voids[..., None])
        h = 0.01 * fine + 0.008 * grain - 0.03 * seam - 0.06 * voids
        rough = 0.74 + 0.04 * fine + 0.06 * seam + 0.1 * voids
        ao = ao_from(h, tile, 0.2, 1.4)
        return col, h, np.clip(rough, 0.3, 0.95), np.zeros((n, n)), ao
    # burl: dark chocolate to tan pieces, swirling dark figure, a few dark eyes, the rings' glue lines
    lightp = rng.random(cnt) < 0.38                                           # bimodal: dark burl, light cork
    tone = np.clip(np.where(lightp, rng.normal(0.68, 0.14, cnt), rng.normal(0.14, 0.1, cnt)), 0, 1)
    dark = srgb2lin(np.array([0.24, 0.13, 0.07]))
    light = srgb2lin(np.array([0.66, 0.47, 0.29]))
    t = tone[cell][..., None]
    swirl = fbm(rng, n, n / (tile / 0.7), octaves=4)
    figure = np.sin(7.0 * swirl + 2.0 * grain)                                # burl's figure
    speck = np.clip(noise(rng, n, n / (tile / 0.12)) - 1.4, 0, 1)            # fine dark specks in every piece
    col = (dark * (1 - t) + light * t) * (1 + 0.22 * figure + 0.06 * fine + 0.12 * mott)[..., None] *         hue[cell][..., None] * (1 - 0.5 * speck)[..., None]
    eyes = np.clip(noise(rng, n, n / (tile / 0.4)) - 2.0, 0, 1)
    col *= (1 - 0.6 * eyes)[..., None]
    seam = np.exp(-(edge / 0.03) ** 2)
    col *= (1 - 0.35 * seam)[..., None]
    rings = 6
    rows = np.arange(n)[:, None] + 0.5
    ring_px = n / rings
    dj = np.abs(((rows + ring_px / 2) % ring_px) - ring_px / 2)
    joint = np.exp(-(dj / (n * 0.0016)) ** 2) * np.ones((1, n))
    col *= (1 - 0.4 * joint)[..., None]
    h = 0.012 * fine + 0.01 * figure - 0.05 * eyes - 0.02 * seam - 0.04 * joint
    rough = 0.6 + 0.05 * fine + 0.1 * eyes + 0.05 * seam
    ao = ao_from(h, tile, 0.3, 1.4)
    return col, h, np.clip(rough, 0.3, 0.95), np.zeros((n, n)), ao


def eva(rng, n, tile):
    """Closed-cell EVA foam: a moulded skin over ~0.4 mm cells, dense open pores 0.05-0.18 mm across, a few larger."""
    px = tile / n
    cnt = int(9.0 * tile * tile)
    P = points(rng, n, cnt)
    rad = rng.uniform(0.025, 0.09, cnt) / px
    pores = splat(n, P, rad, rng.uniform(0.02, 0.05, cnt), profile="pit")
    big = points(rng, n, int(0.05 * tile * tile))
    pores += splat(n, big, rng.uniform(0.1, 0.2, len(big)) / px, 0.07, profile="pit")
    d, _ = nearest(n, points(rng, n, int(6.0 * tile * tile)), 2)
    cells = (d[..., 1] - d[..., 0]) * px                                     # ridges between cells
    cells = np.clip(cells / 0.2, 0, 1)
    mott = fbm(rng, n, n / 6, octaves=3)
    h = 0.008 * cells + 0.006 * mott - pores
    pm = np.clip(pores / 0.035, 0, 1)
    col = np.full((n, n, 3), 0.92) * (1 + 0.035 * mott)[..., None] * (1 - 0.18 * pm)[..., None]
    rough = 0.78 - 0.05 * cells + 0.06 * pm + 0.02 * mott
    ao = ao_from(h, tile, 0.1, 1.2)
    return col, h, rough, np.zeros((n, n)), ao


def shrink(rng, n, tile):
    """Heat-shrink 'X' grip tube: two crossed spiral ribs, 6 per tile each way (2 mm), with a matt rubbery skin."""
    y, x = np.mgrid[0:n, 0:n] / n
    k = 6
    a = np.cos(2 * np.pi * k * (x + y))
    b = np.cos(2 * np.pi * k * (x - y))
    rib = np.maximum(a, b)
    rib = np.clip((rib - 0.2) / 0.8, 0, 1) ** 0.7
    fine = noise(rng, n, n / 300)
    h = 0.12 * rib + 0.004 * fine
    col = np.full((n, n, 3), 0.9) * (1 + 0.04 * fine)[..., None] * (0.9 + 0.1 * rib)[..., None]
    rough = 0.68 - 0.06 * rib + 0.03 * fine
    return col, h, rough, np.zeros((n, n)), ao_from(h, tile, 0.5, 1.0)


def rubber(rng, n, tile):
    st = noise(rng, n, n / 120) + 0.5 * noise(rng, n, n / 40)
    h = 0.01 * st
    col = np.full((n, n, 3), 0.9) * (1 + 0.04 * st)[..., None]
    return col, h, 0.76 + 0.03 * st, np.zeros((n, n)), ao_from(h, tile, 0.2, 1.0)


def seat(rng, n, tile):
    """Moulded graphite-filled nylon: fine mould grain under a satin finish."""
    g = noise(rng, n, n / 260) + 0.4 * noise(rng, n, n / 60)
    sp = np.clip(noise(rng, n, n / 500) - 2.2, 0, None)                     # glints of filler
    h = 0.004 * g
    col = np.full((n, n, 3), 0.94) * (1 + 0.04 * g + 0.4 * sp)[..., None]
    rough = 0.42 + 0.04 * g - 0.1 * np.clip(sp, 0, 1)
    return col, h, rough, np.zeros((n, n)), np.ones((n, n))


def alu(rng, n, tile):
    """Turned aluminium: lathe marks round the axis (rows), 0.04 mm pitch, varying in depth."""
    rows = np.arange(n)
    line = np.cos(2 * np.pi * rows / (0.04 / (tile / n)))
    depth = 0.5 + 0.5 * noise(rng, n, n / 8, stretch=12, angle=0.0)
    h = 0.0012 * line[:, None] * depth + 0.0006 * noise(rng, n, n / 80, stretch=10, angle=0.0)
    streak = noise(rng, n, n / 20, stretch=20, angle=0.0)
    col = np.full((n, n, 3), 0.95) * (1 + 0.03 * streak)[..., None]
    rough = 0.3 + 0.04 * streak
    return col, h, rough, np.ones((n, n)), np.ones((n, n))


def frame(rng, n, tile):
    """Polished stainless guide frames: faint brushing and micro scratches."""
    br = noise(rng, n, n / 30, stretch=16, angle=0.3)
    scr = np.clip(noise(rng, n, n / 400, stretch=30, angle=1.2) - 2.4, 0, None)
    h = 0.0006 * br + 0.002 * scr
    col = np.full((n, n, 3), 0.96) * (1 + 0.02 * br)[..., None]
    rough = 0.2 + 0.03 * br + 0.1 * np.clip(scr, 0, 1)
    return col, h, rough, np.ones((n, n)), np.ones((n, n))


def thread(rng, n, tile):
    """Nylon whipping thread (0.15 mm) wound round the blank, 40 turns per tile, under a thin epoxy coat: the turns
    show in the colour and only faintly in the relief."""
    turns = 40
    rows = (np.arange(n) + 0.5) / n * turns
    jitter = noise(rng, n, n / 6, stretch=8, angle=0.0) * 0.05
    t = rows[:, None] + jitter
    frac = t - np.floor(t)
    prof = np.sqrt(np.clip(1 - (2 * frac - 1) ** 2, 0, 1))                   # round turns
    per = rng.normal(0, 1, turns + 2)[np.floor(t).astype(int) % turns]      # each turn a little different
    fib = noise(rng, n, n / 200, stretch=8, angle=0.0)
    h = 0.012 * prof + 0.002 * fib
    col = np.full((n, n, 3), 0.9) * (0.82 + 0.18 * prof + 0.03 * per + 0.02 * fib)[..., None]
    rough = 0.16 + 0.03 * (1 - prof)
    return col, h, rough, np.zeros((n, n)), 0.85 + 0.15 * prof


def blank(finish):
    def paint(rng, n, tile):
        z = np.zeros((n, n))
        one = np.ones((n, n))
        y, x = np.mgrid[0:n, 0:n] / n
        if finish == 0:          # gloss: orange peel, faint sanding helix under the paint
            peel = noise(rng, n, n / 18)
            helix = np.cos(2 * np.pi * (1 * x + 10 * y))
            h = 0.0015 * peel + 0.0006 * helix
            col = np.full((n, n, 3), 0.97) * (1 + 0.01 * peel)[..., None]
            return col, h, 0.17 + 0.015 * noise(rng, n, n / 40), z, one
        if finish == 1:          # matt carbon: fine satin grain
            g = noise(rng, n, n / 300) + 0.5 * noise(rng, n, n / 50)
            h = 0.002 * g
            col = np.full((n, n, 3), 0.95) * (1 + 0.025 * g)[..., None]
            return col, h, 0.55 + 0.05 * g, z, one
        if finish == 2:          # metallic flake under clear lacquer
            m = 22000                                                         # ~0.06 mm flakes
            d, i = nearest(n, points(rng, n, m), 1)
            idx = i[..., 0]
            met = rng.uniform(0.0, 0.7, m)[idx]
            tilt = rng.normal(0, 1, (m, 2))[idx]
            h = 0.0015 * noise(rng, n, n / 20)
            col = np.full((n, n, 3), 0.96) * (0.92 + 0.12 * rng.random(m)[idx])[..., None]
            return col, h, 0.22 + 0.05 * rng.random(m)[idx], met, one, tilt * 0.03
        if finish == 3:          # unsanded: the cello tape's spiral ridges, 4 mm apart
            ph = 1 * x + 6 * y
            saw = ph - np.floor(ph)
            ridge = np.exp(-((saw - 0.08) / 0.03) ** 2) + 0.35 * np.exp(-((saw - 0.55) / 0.12) ** 2)
            g = noise(rng, n, n / 200)
            h = 0.012 * ridge + 0.002 * g
            col = np.full((n, n, 3), 0.95) * (1 + 0.04 * ridge + 0.02 * g)[..., None]
            return col, h, 0.4 + 0.06 * g - 0.05 * ridge, z, one
        if finish == 4:          # lacquered ash: grain along the blank, early/late wood
            gr = fbm(rng, n, n / 10, octaves=4, stretch=14, angle=np.pi / 2)
            rings = np.sin(2 * np.pi * (gr * 3.0 + x * 7))
            late = np.clip(rings, 0, 1) ** 2
            pores = np.clip(noise(rng, n, n / 260, stretch=10, angle=np.pi / 2) - 1.8, 0, None)
            col = np.full((n, n, 3), 1.0) * (0.92 - 0.2 * late - 0.25 * np.clip(pores, 0, 1))[..., None]
            col = col * np.array([1.0, 0.93, 0.82])
            h = 0.002 * late - 0.006 * np.clip(pores, 0, 1)
            return col, h, 0.3 + 0.03 * late, z, one
        if finish == 5:          # glass fibre: faint fibres along the blank
            f = noise(rng, n, n / 150, stretch=25, angle=np.pi / 2) + 0.5 * noise(rng, n, n / 30, stretch=8,
                                                                              angle=np.pi / 2)
            col = np.full((n, n, 3), 0.95) * (1 + 0.05 * f)[..., None]
            return col, 0.0015 * f, 0.32 + 0.03 * f, z, one
        if finish == 6:          # 3K 2x2 twill: tows 1.5 mm, 8 per tile each way, fibres along each tow
            tows = 8
            ix = np.floor(x * tows).astype(int)
            iy = np.floor(y * tows).astype(int)
            fx = x * tows - ix
            fy = y * tows - iy
            over = (ix + iy) % 4 < 2                                          # 2/2 twill: warp (along u) over, else weft
            bulge_u = np.sin(np.pi * fy)                                      # a tow along u: round across rows
            bulge_v = np.sin(np.pi * fx)
            fib_u = noise(rng, n, n / 260, stretch=12, angle=0.0)
            fib_v = noise(rng, n, n / 260, stretch=12, angle=np.pi / 2)
            h = np.where(over, 0.03 * bulge_u ** 0.6 + 0.0007 * fib_u, 0.03 * bulge_v ** 0.6 + 0.0007 * fib_v)
            light = np.where(over, 1.0 + 0.04 * fib_u, 0.72 + 0.04 * fib_v)  # the fibres' sheen differs by direction
            col = np.full((n, n, 3), 0.97) * light[..., None]
            return col, h * 0.35, 0.2 + 0.02 * np.where(over, fib_u, fib_v), z, one   # lacquer smooths relief
        raise ValueError(finish)
    return paint


PAINT = {"cork": cork, "cork_flor": lambda rng, n, tile: cork(rng, n, tile, "flor"),
         "cork_agglo": lambda rng, n, tile: granules(rng, n, tile, "agglo"),
         "cork_rubber": lambda rng, n, tile: granules(rng, n, tile, "rubber"),
         "cork_burl": lambda rng, n, tile: granules(rng, n, tile, "burl"), "eva": eva, "shrink": shrink, "rubber": rubber, "seat": seat, "alu": alu, "frame": frame,
         "thread": thread, **{"blank_f%d" % f: blank(f) for f in range(7)}}


# seed index per kind: V0.5's kinds in their sorted order (their pictures stay the same bytes), later kinds after
SEED_ORDER = sorted(k for k in KINDS if not k.startswith("cork_")) + ["cork_flor", "cork_agglo", "cork_burl",
                                                                     "cork_rubber"]


def make(kind, out, seed=7):
    spec = KINDS[kind]
    n, tile = spec["px"], spec["tile_mm"]
    rng = np.random.default_rng(seed * 1000 + SEED_ORDER.index(kind))
    res = PAINT[kind](rng, n, tile)
    col, h, rough, met, ao = res[:5]
    nrm = to_normal(h, tile)
    if len(res) > 5:                              # per-flake tilt
        t = res[5]
        nrm = nrm + np.concatenate([t, np.zeros((n, n, 1))], -1)
        nrm /= np.linalg.norm(nrm, axis=-1, keepdims=True)
    met = np.broadcast_to(met, (n, n))
    ao = np.broadcast_to(ao, (n, n))
    rough = np.broadcast_to(np.clip(rough, 0.02, 1.0), (n, n))
    os.makedirs(out, exist_ok=True)
    q = lambda a: np.clip(np.round(a * 255), 0, 255).astype(np.uint8)  # noqa: E731
    Image.fromarray(q(lin2srgb(col))).save(os.path.join(out, kind + "_base.png"), optimize=True)
    Image.fromarray(q(np.stack([ao, rough, met], -1))).save(os.path.join(out, kind + "_orm.png"), optimize=True)
    Image.fromarray(q(nrm * 0.5 + 0.5)).save(os.path.join(out, kind + "_nrm.png"), optimize=True)
    info = dict(spec, base_mean_linear=[round(float(v), 4) for v in col.reshape(-1, 3).mean(0)],
                roughness_mean=round(float(rough.mean()), 3), metallic_mean=round(float(met.mean()), 3),
                height_range_mm=[round(float(h.min()), 4), round(float(h.max()), 4)])
    print("[rod_textures] %-9s %4d px %5.1f mm  rough %.2f  base %s" % (kind, n, tile, info["roughness_mean"],
                                                                    info["base_mean_linear"]), flush=True)
    return info


def main():
    out = sys.argv[1]
    kinds = sys.argv[2:] or list(KINDS)
    path = os.path.join(out, "textures.json")
    allinfo = json.load(open(path, encoding="utf-8")) if os.path.exists(path) else {}
    for k in kinds:
        allinfo[k] = make(k, out)
    json.dump(allinfo, open(path, "w", encoding="utf-8"), indent=1)


if __name__ == "__main__":
    main()

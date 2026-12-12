"""Project Precision, the angler: pictures for the clothes, painted per texel from where the texel lies on the garment.

rasterize() maps every texel inside the UV islands to its point on the garment (any per-vertex attribute, e.g. the
T-pose position and the body part), so a pattern can follow the cloth's grain instead of the UV layout: the flannel
check runs round the torso and along each sleeve whichever way the sleeve's island lies in the picture.
"""
import numpy as np
from PIL import Image


def triangles(faces, fuv):
    tv, tt = [], []
    for f, u in zip(faces, fuv):
        for a in range(1, len(f) - 1):
            tv.append((f[0], f[a], f[a + 1]))
            tt.append((u[0], u[a], u[a + 1]))
    return np.array(tv), np.array(tt)


def rasterize(size, VT, tv, tt, attrs):
    """attrs: (n_vertices, k). Returns (size, size, k) interpolated attributes and the mask of covered texels. UV v=0
    is the picture's bottom row (OBJ)."""
    out = np.zeros((size, size, attrs.shape[1]), np.float32)
    mask = np.zeros((size, size), bool)
    uv = np.c_[VT[:, 0] * size - 0.5, (1 - VT[:, 1]) * size - 0.5]
    for (a, b, c), (ta, tb, tc) in zip(tv, tt):
        p0, p1, p2 = uv[ta], uv[tb], uv[tc]
        x0, x1 = int(np.floor(min(p0[0], p1[0], p2[0]))), int(np.ceil(max(p0[0], p1[0], p2[0])))
        y0, y1 = int(np.floor(min(p0[1], p1[1], p2[1]))), int(np.ceil(max(p0[1], p1[1], p2[1])))
        x0, y0, x1, y1 = max(x0, 0), max(y0, 0), min(x1, size - 1), min(y1, size - 1)
        if x1 < x0 or y1 < y0:
            continue
        xs, ys = np.meshgrid(np.arange(x0, x1 + 1), np.arange(y0, y1 + 1))
        d = (p1[1] - p2[1]) * (p0[0] - p2[0]) + (p2[0] - p1[0]) * (p0[1] - p2[1])
        if abs(d) < 1e-12:
            continue
        l0 = ((p1[1] - p2[1]) * (xs - p2[0]) + (p2[0] - p1[0]) * (ys - p2[1])) / d
        l1 = ((p2[1] - p0[1]) * (xs - p2[0]) + (p0[0] - p2[0]) * (ys - p2[1])) / d
        l2 = 1 - l0 - l1
        inside = (l0 >= -0.02) & (l1 >= -0.02) & (l2 >= -0.02)
        if not inside.any():
            continue
        yy, xx = ys[inside], xs[inside]
        val = (l0[inside, None] * attrs[a] + l1[inside, None] * attrs[b] + l2[inside, None] * attrs[c])
        out[yy, xx] = val
        mask[yy, xx] = True
    return out, mask


def dilate(img, mask, steps=24):
    """Push-pull the colours out of the islands so mip levels do not bleed the empty background into the seams."""
    img = img.copy()
    m = mask.copy()
    for _ in range(steps):
        acc = np.zeros_like(img)
        cnt = np.zeros(m.shape, np.float32)
        for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0)):
            sh = np.roll(np.roll(img * m[..., None], dy, 0), dx, 1)
            sm = np.roll(np.roll(m, dy, 0), dx, 1)
            acc += sh
            cnt += sm
        grow = (~m) & (cnt > 0)
        img[grow] = acc[grow] / cnt[grow, None]
        m = m | grow
    img[~m] = img[m].mean(0)
    return img


def noise(size, cells, seed):
    """Smooth value noise (bilinear over a random grid), tileable, 0..1."""
    rng = np.random.default_rng(seed)
    g = rng.random((cells, cells)).astype(np.float32)
    x = np.arange(size) * cells / size
    i0 = np.floor(x).astype(int) % cells
    i1 = (i0 + 1) % cells
    f = (x - np.floor(x)).astype(np.float32)
    f = f * f * (3 - 2 * f)
    a = g[i0][:, i0] * (1 - f)[None, :] + g[i0][:, i1] * f[None, :]
    b = g[i1][:, i0] * (1 - f)[None, :] + g[i1][:, i1] * f[None, :]
    return a * (1 - f)[:, None] + b * f[:, None]


def sett_colours(coord, period, sett, colours):
    """The colour of a tartan sett along one direction (coord in metres)."""
    total = sum(n for _, n in sett)
    names = []
    for name, n in sett:
        names += [name] * n
    idx = (np.floor((coord / period % 1.0) * total).astype(int)) % total
    table = np.array([colours[n] for n in names], np.float32)
    return table[idx]


def flannel_coords(pos, part, torso_z=0.0, arm_yz=(1.40, 0.0)):
    """The check's two thread coordinates (metres) from T-pose positions: torso warp round the body (arc about the
    spine's vertical axis), weft up; sleeves warp round the arm, weft along it."""
    x, y, z = pos[..., 0], pos[..., 1], pos[..., 2]
    R = 0.17
    s_t = R * np.arctan2(x, z - torso_z)            # round the torso
    t_t = y
    s_a = np.abs(x)                                  # along the sleeve (T-pose arms run along x)
    t_a = 0.05 * np.arctan2(y - arm_yz[0], z - arm_yz[1])   # round the sleeve
    s = np.where(part == 0, s_t, t_a)
    t = np.where(part == 0, t_t, s_a)
    return s, t


def flannel(size, pos, part, mask, opt, m_per_px, torso_z=0.0, arm_yz=(1.40, 0.0), st=None):
    """pos: (size, size, 3) T-pose positions; part: 0 torso, 1 left sleeve, 2 right sleeve. st: the thread
    coordinates given (outfit.piece_check: straight on each flat pattern piece), else flannel_coords."""
    s, t = st if st is not None else flannel_coords(pos, part, torso_z, arm_yz)
    period = opt["period_m"]
    # brushed flannel: the raised fibres blur the stripes' edges (each coordinate wanders by a fraction of a
    # millimetre, finer than a thread's run); 0 by default
    if opt.get("edge_fuzz_mm", 0.0) > 0:
        cells = max(8, int(size * m_per_px / 0.0012))
        amp = opt["edge_fuzz_mm"] / 1000
        s = s + amp * (noise(size, cells, 13) - 0.5) * 2
        t = t + amp * (noise(size, cells, 17) - 0.5) * 2
    ca = sett_colours(s, period, opt["sett"], opt["colours"])
    cb = sett_colours(t, period, opt["sett"], opt["colours"])
    # 2/2 twill: at thread scale both show; the eye sees the mix, a little darker where both are dark
    col = 0.5 * (ca + cb)
    col = col * (0.9 + 0.1 * np.minimum(ca, cb).mean(-1, keepdims=True) / np.maximum(col.mean(-1, keepdims=True), 1e-3))
    # brushed fibres: fine noise in picture space (scale-free enough at this size)
    fz = opt.get("fuzz", 0.16)
    fuzz = noise(size, max(8, int(size * m_per_px / 0.004)), 11)
    col = col * ((1 - fz / 2) + fz * fuzz[..., None])
    # washed and worn: the dyes a little greyer, the light threads less bright, uneven fading in broad patches
    sat = opt.get("saturation", 1.0)
    if sat != 1.0:
        g = col.mean(-1, keepdims=True)
        col = g + sat * (col - g)
    if opt.get("fade", 0.0) > 0:
        f = opt["fade"] * np.clip((noise(size, 7, 19) - 0.35) * 2.5, 0, 1)
        col = col + f[..., None] * (col.mean(-1, keepdims=True) * 1.25 - col)
    return col


def canvas(size, mask, opt, m_per_px, seed=3):
    colour = np.array(opt["colour"], np.float32)
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    if opt.get("twill_mm", 1.0) > 0:
        pitch = max(opt["twill_mm"] * 1e-3 / m_per_px, 2.0)
        twill = 0.5 + 0.5 * np.sin(2 * np.pi * (xx + yy) / pitch)
    else:
        twill = np.full((size, size), 0.5, np.float32)        # the weave comes from a photo (fabric.py)
    mottle = noise(size, 24, seed)
    fine = noise(size, max(16, int(size * m_per_px / 0.003)), seed + 1)
    v = 0.9 + 0.07 * twill + 0.08 * (mottle - 0.5) + 0.08 * (fine - 0.5)
    wear = opt.get("wear", 0.0) * (noise(size, 6, seed + 2) - 0.3).clip(0, 1)
    col = colour[None, None, :] * v[..., None]
    col = col + wear[..., None] * (np.array([0.75, 0.72, 0.62]) - col)
    return col


def tint(path, colour, size):
    """A picture's brightness (its detail) in another colour."""
    im = np.asarray(Image.open(path).convert("RGB").resize((size, size), Image.LANCZOS), np.float32) / 255
    lum = im @ np.array([0.299, 0.587, 0.114], np.float32)
    lum = lum / max(np.percentile(lum, 95), 1e-3)
    return np.clip(np.array(colour, np.float32)[None, None, :] * (0.35 + 0.9 * lum[..., None]), 0, 1)


def ao_map(path, size):
    im = np.asarray(Image.open(path).convert("L").resize((size, size), Image.LANCZOS), np.float32) / 255
    return im


def to_srgb8(lin):
    """Colours above are authored as sRGB-ish values directly (0..1); clip and quantise."""
    return (np.clip(lin, 0, 1) * 255 + 0.5).astype(np.uint8)

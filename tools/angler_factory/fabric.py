"""Project Precision, the angler V0.3: cloth from photographs.

The garments' own pictures (the painted check, the canvas, MakeHuman's pictures tinted) get the weave of a
photographed cloth (Poly Haven CC0 sets, fetched by fetch_polyhaven.py into X:/Gra/angler-factory-src/polyhaven:
rough_linen for the shirt, denim_fabric_05 for the trousers, book_pattern for the vest and the hat, brown_leather for
the boots) in two layers:

- relayout() (where the spec's "upright" asks: the shirt): each pattern piece (UV island) turned so its grain (the
  thread down the body, along the arm) runs down the picture, and the pieces packed again, upright. MakeHuman's shirt
  has its sleeves at 38-128 degrees in its picture: a weave laid by the UVs would run on the bias round the forearm
  (the trousers' and the vest's pieces lie upright already, the hat and the boots have no grain to keep). Pictures made in MakeHuman's layout (its
  normal map and AO, folds.py's fold maps) are resampled into the new one (normal vectors turned with their piece).
- a second UV set in tiles of the photographed cloth (each piece at its own metres per UV: a thread is the same size
  on every piece), a plain scale of the first: the same tangent frame, so a detail normal needs no turning.
- base_layer(): what the garment's picture holds (2048 px: ~0.8 mm/px on the shirt): the photo's variation coarser
  than lowpass_mm (slubs, uneven dye, the relief at that scale) over the garment's own colour, and a roughness map.
- detail_map(): the rest (finer than lowpass_mm: the threads) as one tile of detail_px (1024: ~0.27 mm/px on the
  linen), packed as Unity HDRP's detail map (R albedo, 0.5 neutral; G normal Y; B smoothness, 0.5 neutral; A normal
  X; OpenGL normal) for the second UV set. In the first person the sleeves are seen at ~0.25 mm per screen pixel.
  Being high-passed, its smaller mip levels average out to neutral by themselves, so near and far add up to the photo
  once.

Strengths are (W) working values judged on Cycles close-ups.
"""
import json
import os

import numpy as np
from PIL import Image
from scipy import ndimage

import textures as tx

SRC = "X:/Gra/angler-factory-src/polyhaven"


# ---------------------------------------------------------------- the photographed sets

def load_set(sid, root=SRC):
    info = json.load(open(os.path.join(root, sid, "info.json"), encoding="utf-8"))
    files = {f["map"]: os.path.join(root, sid, f["file"]) for f in info["files"]}
    colour = files.get("Diffuse") or files.get("col1") or files.get("Albedo")
    return {"id": sid, "tile_m": float(np.mean(info["dimensions_mm"])) / 1000, "colour": colour,
            "normal": files["nor_gl"], "rough": files["Rough"], "source": info.get("source"),
            "licence": info.get("licence")}


def tile_image(path, px, mode="RGB"):
    """A seamless photo at px x px (float 0..1), resized with its edges wrapped (no seam at the tile's border)."""
    im = Image.open(path).convert(mode)
    a = np.asarray(im, np.float32) / 255
    if a.ndim == 2:
        a = a[..., None]
    H = a.shape[0]
    pad = H // 16
    big = np.pad(a, ((pad, pad), (pad, pad), (0, 0)), mode="wrap")
    s = px / H
    out_px = int(round(big.shape[0] * s))
    chans = [np.asarray(Image.fromarray(big[..., c]).resize((out_px, out_px), Image.LANCZOS), np.float32)
             for c in range(a.shape[2])]
    r = np.stack(chans, -1)
    p = int(round(pad * s))
    return r[p:p + px, p:p + px]


def srgb_to_lin(c):
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def photo_layers(st, px, lowpass_mm):
    """The set at px per tile, split at lowpass_mm: luminance (linear) full and low, normal slopes full and low,
    smoothness full and low. Gaussian low-pass, wrapped (the tile repeats)."""
    col = srgb_to_lin(tile_image(st["colour"], px))
    lum = col @ np.array([0.2126, 0.7152, 0.0722], np.float32)
    nrm = tile_image(st["normal"], px) * 2 - 1
    nz = np.maximum(nrm[..., 2], 0.2)
    slope = np.stack([nrm[..., 0] / nz, nrm[..., 1] / nz], -1)
    smooth = 1 - tile_image(st["rough"], px, "L")[..., 0]
    sigma = lowpass_mm / 1000 / (st["tile_m"] / px) / 2.5
    lo = lambda a: ndimage.gaussian_filter(a, sigma, mode="wrap")
    return {"lum": lum, "lum_lo": lo(lum), "slope": slope,
            "slope_lo": np.stack([lo(slope[..., 0]), lo(slope[..., 1])], -1),
            "smooth": smooth, "smooth_lo": lo(smooth), "px": px, "sigma_px": round(float(sigma), 2)}


def detail_map(st, opt):
    """HDRP detail map of one tile: R albedo (0.5 neutral: below darkens, above lightens, HDRP's curve), G normal Y,
    B smoothness (0.5 neutral), A normal X. Only what is finer than lowpass_mm (the base picture holds the rest)."""
    px = opt.get("detail_px", 1024)
    L = photo_layers(st, px, opt.get("lowpass_mm", 3.0))
    # albedo: the ratio to the low-passed brightness, through the inverse of HDRP's detail curve
    # (darker: c' = c (1 - s^2)^2; lighter: towards white, inverted here at a cloth's mid value c = 0.2)
    m = 1 + opt.get("detail_albedo", 1.0) * (L["lum"] / np.maximum(L["lum_lo"], 1e-4) - 1)
    m = np.clip(m, 0.05, 3.0)
    c = 0.2
    s_dark = np.sqrt(np.clip(1 - np.sqrt(np.minimum(m, 1)), 0, 1))
    s_light = np.sqrt(np.clip((np.sqrt(c * np.maximum(m, 1)) - np.sqrt(c)) / (1 - np.sqrt(c)), 0, 1))
    R = np.where(m < 1, 0.5 - 0.5 * s_dark, 0.5 + 0.5 * s_light)
    # normal: the slopes finer than the split
    k = opt.get("detail_normal", 1.0)
    sl = (L["slope"] - L["slope_lo"]) * k
    n = np.concatenate([sl, np.ones(sl.shape[:2] + (1,), np.float32)], -1)
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    # smoothness: HDRP lerps towards 0 or 1 by |2B - 1|; inverted at the set's mean smoothness
    d = (L["smooth"] - L["smooth_lo"]) * opt.get("detail_smooth", 1.0)
    sm = float(L["smooth"].mean())
    B = np.where(d >= 0, 0.5 + 0.5 * np.clip(d / max(1 - sm, 0.05), 0, 1), 0.5 - 0.5 * np.clip(-d / max(sm, 0.05), 0, 1))
    img = np.stack([R, n[..., 1] * 0.5 + 0.5, B, n[..., 0] * 0.5 + 0.5], -1)
    rep = {"px": px, "mm_per_px": round(st["tile_m"] / px * 1000, 3), "sigma_px": L["sigma_px"],
           "albedo_R_p1_p99": [round(float(x), 3) for x in np.percentile(R, [1, 99])],
           "normal_tilt_deg_p99": round(float(np.degrees(np.arccos(np.clip(np.percentile(n[..., 2], 1), -1, 1)))), 1)}
    return (np.clip(img, 0, 1) * 255 + 0.5).astype(np.uint8), L, rep


def sample_wrap(a, uv):
    """Bilinear sample of a tile (H, W, ...) at uv (..., 2) in tiles, repeating; v up (row 0 at v = 1)."""
    H, W = a.shape[:2]
    x = (uv[..., 0] % 1.0) * W - 0.5
    y = ((1 - uv[..., 1]) % 1.0) * H - 0.5
    x0, y0 = np.floor(x).astype(np.int64), np.floor(y).astype(np.int64)
    fx, fy = x - x0, y - y0
    x0, y0 = x0 % W, y0 % H
    x1, y1 = (x0 + 1) % W, (y0 + 1) % H
    if a.ndim == 3:
        fx, fy = fx[..., None], fy[..., None]
    return (a[y0, x0] * (1 - fx) * (1 - fy) + a[y0, x1] * fx * (1 - fy) + a[y1, x0] * (1 - fx) * fy
            + a[y1, x1] * fx * fy)


# ---------------------------------------------------------------- the pieces

def fan_uv(fuv):
    return np.array([(u[0], u[a], u[a + 1]) for u in fuv for a in range(1, len(u) - 1)], np.int64)


def islands(g, nvt):
    """Connected UV islands over g's faces (outfit.paint passes the kept ones): label per UV vertex (-1 unused)."""
    par = np.arange(nvt)

    def find(a):
        while par[a] != a:
            par[a] = par[par[a]]
            a = par[a]
        return a
    for u in g["fuv"]:
        r0 = find(u[0])
        for t in u[1:]:
            r = find(t)
            if r != r0:
                par[r] = r0
    used = np.zeros(nvt, bool)
    for u in g["fuv"]:
        used[list(u)] = True
    roots = np.array([find(i) for i in range(nvt)])
    lab = np.full(nvt, -1)
    _, inv = np.unique(roots[used], return_inverse=True)
    lab[used] = inv
    return lab


def island_parts(g, lab):
    """The body part of each UV island (a sleeve, a front, the back: one pattern piece, one grain): the commonest part
    among its faces' corners. Per vertex the part follows the arm's weight, so the top of a sleeve near the shoulder
    counts as torso and a pattern laid per vertex turned on the piece itself."""
    cnt = {}
    for f, u in zip(g["faces"], g["fuv"]):
        c = cnt.setdefault(int(lab[u[0]]), np.zeros(3, int))
        np.add.at(c, g["part"][list(f)], 1)
    return {i: int(c.argmax()) for i, c in cnt.items()}


def grain_dirs(part):
    """The grain (down the cloth) in the T-pose for body parts: down on the body and the legs, out along the arm to the
    hand on a sleeve (part 1 left = +x, 2 right = -x)."""
    part = np.asarray(part)
    d = np.zeros((len(part), 3))
    d[:, 1] = -1
    d[part == 1] = [1, 0, 0]
    d[part == 2] = [-1, 0, 0]
    return d


def piece_angles(g, VT, lab):
    """Per island: the angle (radians, VT space with v up) of the grain's direction in the picture, its area (m2) and
    its metres per UV unit (from the modelled pose)."""
    X, P = g["T_pose"], g["P"]
    ip = island_parts(g, lab)
    gd_of = {i: grain_dirs([p])[0] for i, p in ip.items()}
    out = {}
    faces = [f for f in g["faces"]]
    for f, u in zip(faces, g["fuv"]):
        for a in range(1, len(f) - 1):
            v3, t3 = (f[0], f[a], f[a + 1]), (u[0], u[a], u[a + 1])
            isl = lab[t3[0]]
            E = np.c_[X[v3[1]] - X[v3[0]], X[v3[2]] - X[v3[0]]]
            D = np.c_[VT[t3[1]] - VT[t3[0]], VT[t3[2]] - VT[t3[0]]]
            if abs(np.linalg.det(D)) < 1e-14:
                continue
            J = E @ np.linalg.inv(D)                      # UV -> 3D (T-pose)
            gv = gd_of[int(isl)]
            w = np.linalg.lstsq(J, gv, rcond=None)[0]     # the UV direction that runs along the grain
            area = 0.5 * np.linalg.norm(np.cross(P[v3[1]] - P[v3[0]], P[v3[2]] - P[v3[0]]))
            auv = 0.5 * abs(np.linalg.det(D))
            o = out.setdefault(int(isl), {"w": np.zeros(2), "a3": 0.0, "a2": 0.0})
            n = np.linalg.norm(w)
            if n > 1e-12:
                o["w"] += w / n * area
            o["a3"] += area
            o["a2"] += auv
    for o in out.values():
        o["angle"] = float(np.arctan2(o["w"][1], o["w"][0]))
        o["m_per_uv"] = float(np.sqrt(o["a3"] / max(o["a2"], 1e-12)))
        o["along"] = float(np.linalg.norm(o["w"]) / max(o["a3"], 1e-12))   # 1 = the grain is one direction
    return out


def relayout(g, size, opt):
    """New UVs with every piece upright (its grain running down the picture), packed again without turning. Returns
    (VT_new, per-UV-vertex turn in radians, report); unchanged (and turn 0) when no piece is turned."""
    from skin import skyline_pack
    VT = np.asarray(g["VT"], np.float64)
    lab = islands(g, len(VT))
    info = piece_angles(g, VT, lab)
    tol = np.radians(opt.get("upright_tol_deg", 4.0))
    turn = {}
    for i, o in info.items():
        phi = (-np.pi / 2 - o["angle"] + np.pi) % (2 * np.pi) - np.pi     # down (0, -1) = -90 degrees
        if abs(phi) < tol or o["along"] < opt.get("min_along", 0.5):
            phi = 0.0                       # upright already, or no clear grain (a collar's band, a hat's top)
        turn[i] = phi
    rep = {"pieces": len(info), "turned": {str(i): round(float(np.degrees(p)), 1) for i, p in turn.items() if p}}
    phi_vt = np.zeros(len(VT))
    if not rep["turned"]:
        return VT, phi_vt, rep
    margin = opt.get("margin_px", 12) / size
    boxes, pts = [], {}
    for i in sorted(info):
        ts = np.where(lab == i)[0]
        c, s = np.cos(turn[i]), np.sin(turn[i])
        q = (VT[ts] - VT[ts].mean(0)) @ np.array([[c, s], [-s, c]])   # turned anticlockwise by phi
        lo = q.min(0)
        pts[i] = (ts, q - lo)
        boxes.append((i, tuple(q.max(0) - lo)))
        phi_vt[ts] = turn[i]
    gfac = 1.0
    # the largest common scale that fits (the pieces keep their relative sizes)
    lo_s, hi_s = 0.2, 4.0
    for _ in range(30):
        mid = 0.5 * (lo_s + hi_s)
        if skyline_pack([(w * mid, h * mid) for _, (w, h) in boxes], margin, turn=False) is None:
            hi_s = mid
        else:
            lo_s = mid
    gfac = lo_s
    placed = skyline_pack([(w * gfac, h * gfac) for _, (w, h) in boxes], margin, turn=False)
    new = VT.copy()
    for (i, _), (x, y, _) in zip(boxes, placed):
        ts, q = pts[i]
        new[ts] = q * gfac + [x + margin / 2, y + margin / 2]
    rep["scale"] = round(float(gfac), 3)
    return new, phi_vt, rep


def resample(img, VT_old, VT_new, tt, size, phi_vt=None, normal=False):
    """A picture made in the old layout, redrawn in the new one (normal vectors turned with their piece)."""
    attrs = np.c_[VT_old, np.zeros(len(VT_old)) if phi_vt is None else phi_vt].astype(np.float32)
    amap, mask = tx.rasterize(size, VT_new, tt, tt, attrs)
    a = np.asarray(img, np.float32)
    if a.ndim == 2:
        a = a[..., None]
    H, W = a.shape[:2]
    u, v = amap[..., 0], amap[..., 1]
    x = np.clip(u * W - 0.5, 0, W - 1.001)
    y = np.clip((1 - v) * H - 0.5, 0, H - 1.001)
    x0, y0 = np.floor(x).astype(np.int64), np.floor(y).astype(np.int64)
    fx, fy = (x - x0)[..., None], (y - y0)[..., None]
    s = (a[y0, x0] * (1 - fx) * (1 - fy) + a[y0, x0 + 1] * fx * (1 - fy) + a[y0 + 1, x0] * (1 - fx) * fy
         + a[y0 + 1, x0 + 1] * fx * fy)
    if normal:
        n = s[..., :3] / 127.5 - 1
        c, sn = np.cos(amap[..., 2]), np.sin(amap[..., 2])
        nx = c * n[..., 0] - sn * n[..., 1]
        ny = sn * n[..., 0] + c * n[..., 1]
        n = np.stack([nx, ny, n[..., 2]], -1)
        n /= np.maximum(np.linalg.norm(n, axis=-1, keepdims=True), 1e-6)
        s = n * 127.5 + 127.5
    s = tx.dilate(s, mask)
    out = np.clip(s + 0.5, 0, 255).astype(np.uint8)
    return out[..., 0] if out.shape[2] == 1 else out


def uv1_of(g, VT, tile_m):
    """The second UV set (OBJ convention like VT): each piece's UVs times its metres per UV over the tile's size."""
    lab = islands(g, len(VT))
    info = piece_angles(g, VT, lab)
    k = np.zeros(len(VT))
    for i, o in info.items():
        k[lab == i] = o["m_per_uv"] / tile_m
    return VT * k[:, None], {"tiles_per_uv": {str(i): round(o["m_per_uv"] / tile_m, 2) for i, o in info.items()}}


# ---------------------------------------------------------------- the garment's own picture

def base_layer(col, normal, mask, uv1_map, L, opt, rough):
    """col: linear-ish colour (size, size, 3) of the garment; normal: its normal map (uint8) or None; uv1_map: the
    second UV set per texel. Adds the photo's coarse variation; returns (colour, normal uint8, roughness 0..1)."""
    lum_lo = sample_wrap(L["lum_lo"], uv1_map)
    ratio = lum_lo / max(float(L["lum"].mean()), 1e-4)
    # the garment's colours are authored as sRGB values: a linear brightness ratio r is r^(1/2.2) there
    f = np.clip(1 + opt.get("colour", 1.0) * (ratio - 1), 0.05, None) ** (1 / 2.2)
    col = col * f[..., None]
    sl = sample_wrap(L["slope_lo"], uv1_map) * opt.get("normal", 1.0)
    n2 = np.concatenate([sl, np.ones(sl.shape[:2] + (1,), np.float32)], -1)
    n2 /= np.linalg.norm(n2, axis=-1, keepdims=True)
    if normal is not None:
        n1 = normal.astype(np.float32) / 127.5 - 1
        t = n1 + [0, 0, 1]
        u = n2 * [-1, -1, 1]
        n = t * (t * u).sum(-1, keepdims=True) / np.maximum(t[..., 2:3], 1e-4) - u
        n /= np.maximum(np.linalg.norm(n, axis=-1, keepdims=True), 1e-6)
    else:
        n = n2
    normal = np.clip(n * 127.5 + 128, 0, 255).astype(np.uint8)
    sm_lo = sample_wrap(L["smooth_lo"], uv1_map)
    r = rough - opt.get("rough", 1.0) * (sm_lo - float(L["smooth"].mean()))
    r = np.clip(r, 0.3, 1.0)
    r = tx.dilate(r[..., None].astype(np.float32), mask)[..., 0]
    return col, normal, r

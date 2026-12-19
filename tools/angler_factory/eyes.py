"""Project Precision, the angler V0.3: the eyes, built instead of MakeHuman's low-poly eye.

MakeHuman's eye is a 48-vertex ball with a painted iris on its surface: nothing for the light to pass through, so it
looks flat and (the brown picture) reddish. Here, at the place and size of that fitted ball:

- Eyes: the eyeball. The sclera is the sphere; in front of the limbus the iris is a nearly flat disc set back into the
  ball (with a slight bulge to the pupil), so it sits under an anterior chamber as a real one does. One picture for
  both eyes (the right one mirrored), an azimuthal UV map round the gaze: the iris fills the middle half of the
  picture (~85 px/mm at 2048), the visible sclera the next ring, the back of the ball the rim. Painted procedurally:
  iris fibres, collarette, crypts, contraction furrows, pupillary ruff, limbal ring; sclera with a warm and
  greyish tint and fine vessels towards the corners; the lids' shadow baked in (occlusion() from the head's mesh).
- Cornea: a clear shell (glTF KHR_materials_transmission + ior 1.376) over the ball: the cornea's dome in front of the
  iris, a thin wet film over the sclera, joined by a smooth maximum. The iris is seen refracted through it, and it
  carries the eye's sharp highlights.

Both skinned to the head bone. All sizes are (W) working values from textbook eye anatomy (eyeball radius from the
fitted MakeHuman ball; iris diameter ~11.8 mm, cornea radius ~7.8 mm, anterior chamber ~3 mm), not measured.
"""
import io
import os

import numpy as np
from PIL import Image


def sphere_fit(P):
    """Least-squares sphere through points: (centre, radius)."""
    A = np.c_[2 * P, np.ones(len(P))]
    b = (P * P).sum(1)
    x, *_ = np.linalg.lstsq(A, b, rcond=None)
    c = x[:3]
    return c, float(np.sqrt(x[3] + c @ c))


def frames(g_eyes, lm):
    """Each eye's centre, radius and frame (x, y, z = gaze) from the fitted MakeHuman eyes and the head frame."""
    E = np.asarray(g_eyes["P"], np.float64)
    R = lm["R"]
    out = {}
    for side, sel in (("l", E[:, 0] > 0), ("r", E[:, 0] < 0)):
        c, r = sphere_fit(E[sel])
        z = R[2] / np.linalg.norm(R[2])
        y = R[1] - (R[1] @ z) * z
        y /= np.linalg.norm(y)
        x = np.cross(y, z)
        far = E[sel][np.argmax(((E[sel] - c) @ z))]
        out[side] = {"c": c, "R": r, "M": np.stack([x, y, z]),
                     "mh_front_deg": float(np.degrees(np.arccos(np.clip(((far - c) / np.linalg.norm(far - c)) @ z,
                                                                                -1, 1))))}
    return out


# ---------------------------------------------------------------- geometry

def uv_rho(theta, thL, th_vis):
    """Azimuthal UV radius for an angle from the gaze: the iris to 0.25, the visible sclera to 0.45, the rest to 0.5."""
    return np.where(theta <= thL, 0.25 * theta / thL,
                    np.where(theta <= th_vis, 0.25 + 0.2 * (theta - thL) / (th_vis - thL),
                             0.45 + 0.05 * (theta - th_vis) / (np.pi - th_vis)))


def rings_to_mesh(ring_pts, ring_uv, n_phi):
    """Rings of n_phi points (the first and last may be single poles) into triangles. Returns P, UV, T."""
    idx, start = [], 0
    for pts in ring_pts:
        idx.append(np.arange(start, start + len(pts)))
        start += len(pts)
    T = []
    for a, b in zip(idx[:-1], idx[1:]):
        for j in range(n_phi):
            j2 = (j + 1) % n_phi
            if len(a) == 1:
                T.append((a[0], b[j], b[j2]))
            elif len(b) == 1:
                T.append((a[j], b[0], a[j2]))
            else:
                T.append((a[j], b[j], b[j2]))
                T.append((a[j], b[j2], a[j2]))
    return np.concatenate(ring_pts), np.concatenate(ring_uv), np.array(T, np.int64)


def eyeball(R, o):
    """The ball in its own frame (z = gaze), metres."""
    r_iris = o.get("iris_diameter_mm", 11.8) / 2000
    thL = np.arcsin(r_iris / R)
    th_vis = np.radians(o.get("visible_deg", 100))
    recess = o.get("iris_recess_mm", 0.45) / 1000
    bulge = o.get("iris_bulge_mm", 0.35) / 1000
    nphi = o.get("segments", 96)
    phi = np.linspace(0, 2 * np.pi, nphi, endpoint=False)
    cs, sn = np.cos(phi), np.sin(phi)
    zI = R * np.cos(thL) - recess
    rings, uvs = [], []

    def ring(rho, z, ru):
        if rho < 1e-9:
            return np.array([[0.0, 0.0, z]]), np.array([[0.5, 0.5]])
        return np.c_[rho * cs, rho * sn, np.full(nphi, z)], np.c_[0.5 + ru * cs, 0.5 + ru * sn]
    for th in np.linspace(0, thL, 18):                                    # the iris, pole at the pupil's middle
        rho = R * np.sin(th)
        z = zI + bulge * (1 - (rho / r_iris) ** 2) ** 1.5
        p, u = ring(rho, z, float(uv_rho(th, thL, th_vis)))
        rings.append(p)
        uvs.append(u)
    for th in np.r_[np.linspace(thL, th_vis, 36), np.linspace(th_vis, np.pi, 14)[1:]]:   # the sclera to the back
        rho, z = R * np.sin(th), R * np.cos(th)
        p, u = ring(rho, z, float(uv_rho(th, thL, th_vis)))
        rings.append(p)
        uvs.append(u)
    P, UV, T = rings_to_mesh(rings, uvs, nphi)
    # outward (front faces anticlockwise seen from outside)
    fn = np.cross(P[T[:, 1]] - P[T[:, 0]], P[T[:, 2]] - P[T[:, 0]])
    c = P[T].mean(1)
    if ((fn * (c - [0, 0, zI - R])).sum(1) < 0).mean() > 0.5:
        T = T[:, [0, 2, 1]]
    return P, UV, T, {"iris_radius_mm": round(r_iris * 1000, 2), "limbus_deg": round(float(np.degrees(thL)), 1),
                      "iris_plane_mm": round(zI * 1000, 2)}


def cornea(R, o):
    """The clear shell: the cornea's sphere in front, a film over the sclera, smoothly joined."""
    r_lim = o.get("iris_diameter_mm", 11.8) / 2000 + o.get("limbus_mm", 0.35) / 1000
    Rc = o.get("cornea_radius_mm", 7.8) / 1000
    film = o.get("film_mm", 0.1) / 1000
    k = o.get("join_mm", 0.35) / 1000
    zL = np.sqrt(R * R - r_lim * r_lim)
    cz = zL - np.sqrt(Rc * Rc - r_lim * r_lim)
    nphi = o.get("segments", 96)
    phi = np.linspace(0, 2 * np.pi, nphi, endpoint=False)
    cs, sn = np.cos(phi), np.sin(phi)
    th_max = np.radians(o.get("shell_deg", 105))
    rings, uvs = [], []
    for i, th in enumerate(np.linspace(0, th_max, 48)):
        disc = cz * cz * np.cos(th) ** 2 - cz * cz + Rc * Rc
        tc = cz * np.cos(th) + np.sqrt(disc) if disc >= 0 else 0.0
        a, b = tc, R + film
        r = 0.5 * (a + b + np.sqrt((a - b) ** 2 + k * k))
        if i == 0:
            rings.append(np.array([[0.0, 0.0, r]]))
            uvs.append(np.array([[0.5, 0.5]]))
            continue
        rings.append(np.c_[r * np.sin(th) * cs, r * np.sin(th) * sn, np.full(nphi, r * np.cos(th))])
        uvs.append(np.c_[0.5 + 0.5 * th / th_max * cs, 0.5 + 0.5 * th / th_max * sn])
    P, UV, T = rings_to_mesh(rings, uvs, nphi)
    fn = np.cross(P[T[:, 1]] - P[T[:, 0]], P[T[:, 2]] - P[T[:, 0]])
    if ((fn * P[T].mean(1)).sum(1) < 0).mean() > 0.5:
        T = T[:, [0, 2, 1]]
    return P, UV, T, {"apex_mm": round(float((cz + Rc) * 1000), 2),
                      "chamber_depth_mm": round(float((cz + Rc - (zL - o.get("iris_recess_mm", 0.45) / 1000)) * 1000), 2)}


# ---------------------------------------------------------------- pictures

def periodic_noise(nphi, nt, phi, t, seed):
    """Value noise on a (t, phi) lattice periodic in phi: nphi cells round, nt cells along t in [0, 1]."""
    rng = np.random.default_rng(seed)
    L = rng.random((nt + 2, nphi))
    x = (phi / (2 * np.pi)) % 1 * nphi
    y = np.clip(t, 0, 1) * nt
    i, j = np.floor(y).astype(int), np.floor(x).astype(int)
    fy, fx = y - i, x - j
    fy, fx = fy * fy * (3 - 2 * fy), fx * fx * (3 - 2 * fx)
    i = np.clip(i, 0, nt)
    j2 = (j + 1) % nphi
    j = j % nphi
    return (L[i, j] * (1 - fx) * (1 - fy) + L[i, j2] * fx * (1 - fy) + L[i + 1, j] * (1 - fx) * fy
            + L[i + 1, j2] * fx * fy)


def srgb_lin(c):
    return (np.asarray(c, np.float64) / 255.0) ** 2.2


def paint(R, o, size, seed=3):
    """Colour, normal and metallic-roughness pictures of the ball (one eye; the other uses it mirrored)."""
    r_iris = o.get("iris_diameter_mm", 11.8) / 2000
    thL = np.arcsin(r_iris / R)
    th_vis = np.radians(o.get("visible_deg", 100))
    yy, xx = np.mgrid[0:size, 0:size]
    u, v = (xx + 0.5) / size - 0.5, 0.5 - (yy + 0.5) / size
    ru = np.hypot(u, v)
    phi = np.arctan2(v, u)
    theta = np.where(ru <= 0.25, ru / 0.25 * thL,
                     np.where(ru <= 0.45, thL + (ru - 0.25) / 0.2 * (th_vis - thL),
                              th_vis + (ru - 0.45) / 0.05 * (np.pi - th_vis)))
    iris = ru <= 0.25
    s = R * np.sin(np.minimum(theta, thL)) / r_iris                     # 0 pupil middle .. 1 limbus
    pr = o.get("pupil_mm", 3.6) / 2000 / r_iris
    t = np.clip((s - pr) / (1 - pr), 0, 1)                              # 0 pupil margin .. 1 limbus
    pal = o.get("iris", {})
    c_in = srgb_lin(pal.get("inner", (112, 70, 30)))
    c_mid = srgb_lin(pal.get("collarette", (150, 112, 58)))
    c_out = srgb_lin(pal.get("outer", (88, 84, 52)))
    c_lim = srgb_lin(pal.get("limbal", (34, 32, 28)))
    # fibres: long along t, narrow round; wavy
    warp = 0.35 * (periodic_noise(12, 3, phi, t, seed + 1) - 0.5)
    f1 = periodic_noise(420, 7, phi + warp * 0.15, t, seed + 2)
    f2 = periodic_noise(1100, 14, phi - warp * 0.1, t, seed + 3)
    fib = 0.6 * f1 + 0.4 * f2 - 0.5
    tc = 0.34 + 0.05 * (periodic_noise(22, 1, phi, 0 * t, seed + 4) - 0.5)
    collar = np.exp(-((t - tc) / 0.035) ** 2)
    base = np.where((t < tc)[..., None], c_in + (c_mid - c_in) * np.clip(t / tc, 0, 1)[..., None] ** 2,
                    c_mid + (c_out - c_mid) * np.clip((t - tc) / 0.25, 0, 1)[..., None])
    col = base * (1 + 0.9 * fib)[..., None]
    col *= (1 + 0.25 * collar)[..., None]
    height = 0.6 * fib + 0.8 * collar
    # crypts round the collarette: dark radial pits
    rng = np.random.default_rng(seed + 5)
    crypt = np.zeros_like(t)
    for _ in range(o.get("crypts", 28)):
        p0, t0 = rng.uniform(0, 2 * np.pi), rng.uniform(0.2, 0.6)
        lt, wp = rng.uniform(0.05, 0.14), np.radians(rng.uniform(1.5, 4.0))
        dphi = np.angle(np.exp(1j * (phi - p0)))
        crypt = np.maximum(crypt, np.exp(-((t - t0) / lt) ** 2 - (dphi / wp) ** 2))
    col *= (1 - 0.6 * crypt)[..., None]
    height -= 1.2 * crypt
    # contraction furrows: broken rings out in the ciliary zone
    for tr in (0.64, 0.77, 0.88):
        w = tr + 0.02 * (periodic_noise(30, 1, phi, 0 * t, seed + int(tr * 100)) - 0.5)
        brk = np.clip((periodic_noise(14, 1, phi, 0 * t, seed + int(tr * 77)) - 0.55) * 4, 0, 1)
        ring = np.exp(-((t - w) / 0.007) ** 2) * brk
        col *= (1 - 0.22 * ring)[..., None]
        height -= 0.5 * ring
    # pupillary ruff and the pupil
    ruff = np.exp(-(t / 0.03) ** 2) * (s >= pr)
    col *= (1 - 0.75 * ruff)[..., None]
    pupil = np.clip((pr - s) / 0.01 + 0.5, 0, 1)
    col = col * (1 - pupil[..., None]) + 0.004 * pupil[..., None]
    # limbal ring
    lim = np.clip((t - 0.86) / 0.14, 0, 1) ** 1.5
    col = col * (1 - lim[..., None]) + c_lim * lim[..., None]
    # sclera
    sc = srgb_lin(o.get("sclera", (196, 184, 172)))
    rim = np.clip((theta - thL) / np.radians(4), 0, 1)                 # the limbus' blur onto the sclera
    side = np.abs(np.cos(phi)) ** 2                                     # the corners (left and right) show more vessels
    warm = np.clip((theta - np.radians(45)) / np.radians(40), 0, 1)
    scl = sc * (1 + 0.04 * (periodic_noise(40, 6, phi, theta / np.pi, seed + 9) - 0.5))[..., None]
    scl = scl * (1 - 0.35 * warm * side)[..., None] + srgb_lin((196, 150, 140)) * (0.35 * warm * side)[..., None]
    scl = scl * rim[..., None] + (c_lim * 0.6 + sc * 0.4) * (1 - rim[..., None])
    # vessels: branching random walks from the corners towards the limbus
    ves = np.zeros((size, size), np.float32)
    rng = np.random.default_rng(seed + 11)
    def to_px(th, ph):
        rho = float(uv_rho(np.array(th), thL, th_vis))
        return (0.5 + rho * np.cos(ph)) * size - 0.5, (0.5 - rho * np.sin(ph)) * size - 0.5

    def stamp(x, y, w_mm, a):
        rad = max(0.6, w_mm / 1000 / (R * (th_vis - thL)) * 0.2 * size)
        x0, x1, y0, y1 = int(x - 3 * rad), int(x + 3 * rad) + 2, int(y - 3 * rad), int(y + 3 * rad) + 2
        if x0 < 0 or y0 < 0 or x1 > size or y1 > size:
            return rad
        gy, gx = np.mgrid[y0:y1, x0:x1]
        ves[y0:y1, x0:x1] = np.maximum(ves[y0:y1, x0:x1], a * np.exp(-((gx - x) ** 2 + (gy - y) ** 2) / rad ** 2))
        return rad
    walkers = []
    for _ in range(o.get("vessels", 22)):
        ph = rng.choice([0.0, np.pi]) + rng.normal(0, 0.4)
        walkers.append([np.radians(rng.uniform(70, 98)), ph, rng.uniform(0.04, 0.07), rng.uniform(0.25, 0.5), 0])
    while walkers:
        th, ph, w, a, n = walkers.pop()
        ang = rng.normal(0, 0.6)
        px = to_px(th, ph)
        while th > thL + np.radians(3) and n < 600 and w > 0.012:
            step = 0.00012 / R
            ang = np.clip(ang + rng.normal(0, 0.22), -1.3, 1.3)
            th2 = th - step * np.cos(ang)                               # towards the limbus
            ph2 = ph + step * np.sin(ang) / max(np.sin(th), 0.2)
            q = to_px(th2, ph2)
            dist = np.hypot(q[0] - px[0], q[1] - px[1])
            rad = max(0.6, w / 1000 / (R * (th_vis - thL)) * 0.2 * size)
            for f in np.linspace(0, 1, max(2, int(np.ceil(dist / (0.4 * rad))) + 1))[1:]:
                stamp(px[0] + f * (q[0] - px[0]), px[1] + f * (q[1] - px[1]), w, a)
            th, ph, px = th2, ph2, q
            w *= 0.996
            a *= 0.998
            n += 1
            if rng.random() < 0.01 and len(walkers) < 150:
                walkers.append([th, ph, w * 0.7, a * 0.8, n])
    ves *= np.clip((theta - thL) / np.radians(6), 0, 1)
    from scipy.ndimage import gaussian_filter as gf
    halo = np.clip(gf(ves, max(2.0, size / 700)) * 0.6, 0, 0.35)      # the pink haze round the vessels
    scl = scl * (1 - halo[..., None]) + srgb_lin((205, 138, 128)) * halo[..., None]
    vcol = srgb_lin(o.get("vessel", (168, 36, 34)))
    scl = scl * (1 - ves[..., None]) + vcol * ves[..., None]
    col = np.where(iris[..., None], col, scl)
    # pictures
    a8 = np.clip(np.clip(col, 0, 1) ** (1 / 2.2) * 255 + 0.5, 0, 255).astype(np.uint8)
    from scipy.ndimage import gaussian_filter
    H = gaussian_filter(np.where(iris, height, 0.0), 0.8) * o.get("iris_relief_mm", 0.04) / 1000
    mm_px = R * thL / 0.25 / size                                       # ~ metres per pixel over the iris
    gx = (np.roll(H, -1, 1) - np.roll(H, 1, 1)) / (2 * mm_px)
    gy = -(np.roll(H, -1, 0) - np.roll(H, 1, 0)) / (2 * mm_px)
    n = np.dstack([-gx, -gy, np.ones_like(gx)])
    n /= np.linalg.norm(n, axis=2, keepdims=True)
    n8 = np.clip((n * 0.5 + 0.5) * 255 + 0.5, 0, 255).astype(np.uint8)
    mr = np.zeros((size, size, 3), np.uint8)
    mr[..., 0] = 255
    mr[..., 1] = np.where(iris, int(o.get("iris_roughness", 0.5) * 255), int(o.get("sclera_roughness", 0.35) * 255))
    return a8, n8, mr


def occlusion(P, N, tris, n_dirs=48, reach=0.015, seed=4):
    """Ambient occlusion at points P (normals N) by triangles (t, 3, 3) within reach: 1 open .. 0 shut. Cosine-weighted
    rays, Moller-Trumbore in numpy."""
    rng = np.random.default_rng(seed)
    u1, u2 = rng.random(n_dirs), rng.random(n_dirs)
    r, ph = np.sqrt(u1), 2 * np.pi * u2
    local = np.c_[r * np.cos(ph), r * np.sin(ph), np.sqrt(1 - u1)]          # z = up the normal
    a0, e1, e2 = tris[:, 0], tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0]
    cen = tris.mean(1)
    rad = np.linalg.norm(tris - cen[:, None], axis=2).max(1)
    out = np.ones(len(P))
    for i in range(len(P)):
        n = N[i]
        t1 = np.cross(n, [0.0, 1.0, 0.0] if abs(n[1]) < 0.9 else [1.0, 0.0, 0.0])
        t1 /= np.linalg.norm(t1)
        t2 = np.cross(n, t1)
        D = local[:, :1] * t1 + local[:, 1:2] * t2 + local[:, 2:] * n          # (d, 3)
        o = P[i] + n * 0.0003
        near = np.linalg.norm(cen - o, axis=1) < reach + rad
        if not near.any():
            continue
        A0, E1, E2 = a0[near], e1[near], e2[near]
        pv = np.cross(D[:, None, :], E2[None])                                  # (d, t, 3)
        det = (E1[None] * pv).sum(2)
        inv = 1 / np.where(np.abs(det) < 1e-14, 1e-14, det)
        tv = o - A0
        uu = (tv[None] * pv).sum(2) * inv
        qv = np.cross(tv, E1)                                                   # (t, 3)
        vv = (D[:, None, :] * qv[None]).sum(2) * inv
        tt = (E2[None] * qv[None]).sum(2) * inv
        hit = (np.abs(det) > 1e-14) & (uu >= 0) & (vv >= 0) & (uu + vv <= 1) & (tt > 0) & (tt < reach)
        out[i] = 1 - hit.any(1).mean()
    return out


def png(a):
    b = io.BytesIO()
    Image.fromarray(a).save(b, format="PNG")
    return b.getvalue()


def build(item, g_eyes, ctx, lm, out_tex, image_base, material_base, body=None):
    """The eyeballs and the cornea as skinned meshes for body.write_glb. Returns (meshes as (name, P, T, UV,
    material index), new images, new materials, garment data for the QA writers, report)."""
    o = item.get("eye", {})
    fr = frames(g_eyes, lm)
    R_fit = float(np.mean([fr[s]["R"] for s in fr]))
    R = R_fit * o.get("radius_scale", 1.0)
    conv = o.get("converge_m")
    if conv:
        # both eyes on one point straight ahead (a person looking at someone ~1.2 m away): parallel gazes, seen by a
        # camera at portrait distance, read as the eyes wandering apart (the user: "niech nie mają zeza")
        z_head = lm["R"][2] / np.linalg.norm(lm["R"][2])
        y_head = lm["R"][1] / np.linalg.norm(lm["R"][1])
        target = 0.5 * (fr["l"]["c"] + fr["r"]["c"]) + z_head * float(conv)
        for s_ in fr:
            z = target - fr[s_]["c"]
            z /= np.linalg.norm(z)
            y = y_head - (y_head @ z) * z
            y /= np.linalg.norm(y)
            fr[s_]["M"] = np.stack([np.cross(y, z), y, z])
    ap = o.get("aperture_pitch")
    if ap and body is not None:
        # the gaze pitched onto the lids' opening: MakeHuman's opening lies a few mm below the fitted ball's axis, so
        # an eye looking along the head's forward axis carried its iris high under the upper lid ("looks at the
        # ceiling", the user). The opening's middle row: the body's vertices hugging the ball in front, the upper lid's
        # lowest and the lower lid's highest point in the middle third across the eye
        Pbody = np.asarray(body["P"], np.float64)
        for s_ in fr:
            f_ = fr[s_]
            L = (Pbody - f_["c"]) @ f_["M"].T
            r = np.linalg.norm(L, axis=1)
            hug = (r > R_fit - 0.002) & (r < R_fit + 0.004) & (L[:, 2] > 0.3 * R_fit)
            Q = L[hug]
            if len(Q) < 20:
                continue
            x0, x1 = np.percentile(Q[:, 0], [2, 98])
            mid = np.abs(Q[:, 0] - 0.5 * (x0 + x1)) < (x1 - x0) / 6
            up_, lo_ = Q[mid & (Q[:, 1] > 0)], Q[mid & (Q[:, 1] < 0)]
            if not len(up_) or not len(lo_):
                continue
            yc = 0.5 * (up_[:, 1].min() + lo_[:, 1].max())
            ang = float(np.arctan2(yc, R_fit)) * float(ap)
            ca, sa = np.cos(ang), np.sin(ang)
            x, y, z = f_["M"]
            z2 = ca * z + sa * y
            y2 = ca * y - sa * z
            f_["M"] = np.stack([x, y2, z2])
            f_["pitch_deg"] = round(float(np.degrees(ang)), 2)
            f_["opening_mm"] = round(float((up_[:, 1].min() - lo_[:, 1].max()) * 1000), 1)
    if o.get("keep_front", False):
        # a smaller ball with its front where the fitted one had it (the centre moved forward along the gaze):
        # MakeHuman's ball is ~15.7 mm in radius against a real eye's ~12, and over so large a sphere the visible
        # sclera hardly curves away under the lids (the eye read flat, pasted on); the smaller one turns back into
        # the socket at the corners
        for s_ in fr:
            fr[s_]["c"] = fr[s_]["c"] + fr[s_]["M"][2] * (R_fit - R)
    Pb, UVb, Tb, rep_b = eyeball(R, o)
    Pc, UVc, Tc, rep_c = cornea(R, o)
    size = o.get("size", 2048)
    a8, n8, mr = paint(R, o, size)
    ao_rep = None
    if body is not None:
        # the lids' shadow on the ball (the eyes are fixed to the head: no eye bones), baked into the shared picture
        # from the left eye: per vertex, rasterised into the ball's UV map
        from folds import uv_raster
        f = fr["l"]
        Pw = Pb @ f["M"] + f["c"]
        Nw = Pw - f["c"]
        Nw /= np.linalg.norm(Nw, axis=1, keepdims=True)
        front = Pb[:, 2] > -0.3 * R                                         # the back of the ball is never seen
        tri = body["P"][body["T"]]
        cen = tri.mean(1)
        tri = tri[np.linalg.norm(cen - f["c"], axis=1) < o.get("ao_reach_m", 0.035)]
        ao = np.ones(len(Pb))
        ao[front] = occlusion(Pw[front], Nw[front], tri, o.get("ao_rays", 48), o.get("ao_dist_m", 0.012))
        small = 512
        img, msk = uv_raster(small, UVb[Tb], ao[Tb][..., None])
        from scipy.ndimage import distance_transform_edt, gaussian_filter, zoom
        _, (iy, ix) = distance_transform_edt(~msk, return_indices=True)
        A = gaussian_filter(img[..., 0][iy, ix], 1.5)
        A = zoom(A, size / small, order=1)[:size, :size]
        k = o.get("ao_strength", 0.75)
        lin = (a8.astype(np.float64) / 255) ** 2.2 * (1 - k + k * A)[..., None]
        a8 = np.clip(lin ** (1 / 2.2) * 255 + 0.5, 0, 255).astype(np.uint8)
        ao_rep = {"triangles": int(len(tri)), "ao_min": round(float(ao[front].min()), 3),
                  "ao_mean_front": round(float(ao[front & (Pb[:, 2] > 0.6 * R)].mean()), 3)}
    for nm, arr in (("Eyes_a.png", a8), ("Eyes_n.png", n8), ("Eyes_mr.png", mr)):
        Image.fromarray(arr).save(os.path.join(out_tex, nm))
    images = [(png(a8), "image/png"), (png(n8), "image/png"), (png(mr), "image/png")]
    materials = [
        {"name": "eyes", "pbrMetallicRoughness": {"baseColorTexture": {"index": image_base}, "metallicFactor": 1.0,
                                                  "roughnessFactor": 1.0,
                                                  "metallicRoughnessTexture": {"index": image_base + 2}},
         "normalTexture": {"index": image_base + 1}},
        {"name": "cornea", "pbrMetallicRoughness": {"baseColorFactor": [1, 1, 1, 1], "metallicFactor": 0.0,
                                                    "roughnessFactor": o.get("cornea_roughness", 0.03)},
         "extensions": {"KHR_materials_transmission": {"transmissionFactor": 1.0},
                        "KHR_materials_ior": {"ior": o.get("cornea_ior", 1.376)}}}]

    def place(P, side):
        f = fr[side]
        Q = P.copy()
        if side == "r":
            Q[:, 0] = -Q[:, 0]                                          # mirrored: the same picture, nasal side in
        return Q @ f["M"] + f["c"]
    out = {}
    tucked = {}
    for name, P, UV, T, mat in (("Eyes", Pb, UVb, Tb, material_base), ("Cornea", Pc, UVc, Tc, material_base + 1)):
        Ps, Ts, UVs = [], [], []
        for side in ("l", "r"):
            T_ = T if side == "l" else T[:, [0, 2, 1]]                 # the mirror turns the winding
            Ts.append(T_ + sum(len(p) for p in Ps))
            Pw_ = place(P, side)
            if body is not None and o.get("tuck_mm", 0) > 0:
                Pt_, k_ = tuck(Pw_, fr[side]["c"], body, o["tuck_mm"] / 1000)
                tucked[f"{name}_{side}"] = k_
                if name == "Eyes":
                    Pw_ = Pt_
                else:
                    # the clear cornea is not pulled in (its jagged edge by the lid broke the catchlight into white
                    # specks): the triangles wholly outside the lids' skin are dropped instead
                    out_v = np.linalg.norm(Pt_ - Pw_, axis=1) > 1e-7
                    keep_t = ~out_v[T_].all(1)
                    tucked[f"{name}_{side}_dropped_triangles"] = int((~keep_t).sum())
                    Ts[-1] = Ts[-1][keep_t]
            Ps.append(Pw_)
            UVs.append(UV)
        out[name] = (np.concatenate(Ps), np.concatenate(Ts), np.concatenate(UVs), mat)
    tear_rep = None
    if body is not None and o.get("tear_line", {}).get("enabled", False):
        # the tear meniscus: a thin wet fillet in the corner between the ball and the lower lid's margin, added to
        # the cornea's mesh (the same clear material, so the game needs no new part)
        P_c, T_c, UV_c, mat_c = out["Cornea"]
        Ps, Ts, tear_rep = [P_c], [T_c], {}
        for side in ("l", "r"):
            P_t, T_t, info = tear_line(fr[side], R, body["P"], o)
            if P_t is None:
                tear_rep[side] = info
                continue
            Ts.append(T_t + sum(len(p) for p in Ps))
            Ps.append(P_t)
            tear_rep[side] = info
        P_all = np.concatenate(Ps)
        UV_all = np.concatenate([UV_c, np.zeros((len(P_all) - len(P_c), 2))])
        out["Cornea"] = (P_all, np.concatenate(Ts), UV_all, mat_c)
    rep = dict(rep_b, **rep_c, eyeball_radius_mm=round(R * 1000, 2), picture=size, lid_occlusion=ao_rep,
               mh_front_vs_head_deg={s: round(fr[s]["mh_front_deg"], 1) for s in fr},
               gaze_pitch_deg={s: fr[s].get("pitch_deg") for s in fr},
               lid_opening_mm={s: fr[s].get("opening_mm") for s in fr},
               centres_mm={s: np.round(fr[s]["c"] * 1000, 1).tolist() for s in fr}, tear_line=tear_rep,
               tucked_vertices=tucked)
    return out, images, materials, rep


def tuck(Pw, c, body, gap, reach=0.03, chunk=400):
    """Pulls the vertices of the ball (or the cornea) that stand out through the lids back under the skin: a ray from
    the eye's centre through each vertex that meets the body before the vertex (the skin lies between) moves the
    vertex to gap short of that hit. The visible eye, seen through the lids' opening, meets no skin and stays.
    MakeHuman's lids hug a smaller ball than the fitted one, and its top showed through the upper lid as a white sliver."""
    tri = body["P"][body["T"]]
    tri = tri[np.linalg.norm(tri.mean(1) - c, axis=1) < reach]
    v0, e1, e2 = tri[:, 0], tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]
    out = Pw.copy()
    moved = 0
    for a in range(0, len(Pw), chunk):
        D = Pw[a:a + chunk] - c
        L = np.linalg.norm(D, axis=1)
        d = D / np.maximum(L, 1e-12)[:, None]
        h = np.cross(d[:, None, :], e2[None])                           # (n, m, 3)
        det = np.einsum("mk,nmk->nm", e1, h)
        ok = np.abs(det) > 1e-14
        inv = np.where(ok, 1.0 / np.where(ok, det, 1.0), 0.0)
        s_ = c - v0                                                     # (m, 3)
        u = np.einsum("mk,nmk->nm", s_, h) * inv
        q = np.cross(s_, e1)                                            # (m, 3)
        v = np.einsum("nk,mk->nm", d, q) * inv
        t = np.einsum("mk,mk->m", e2, q)[None, :] * inv
        hit = ok & (u >= 0) & (v >= 0) & (u + v <= 1) & (t > 0) & (t < L[:, None] + gap)
        t = np.where(hit, t, np.inf).min(1)
        sel = np.isfinite(t)
        if sel.any():
            newL = np.minimum(L[sel], t[sel] - gap)
            out[a:a + chunk][sel] = c + d[sel] * newL[:, None]
            moved += int(sel.sum())
    return out, moved


def tear_line(f, R, body_P, o):
    """The lower tear meniscus of one eye in world space: the lid's margin found as the body's vertices hugging the
    ball below the gaze, followed across the eye in bins; a strip of three rows from the wet film on the ball (row 0,
    above the margin) to the margin itself (row 2, pulled a little into the corner), the middle row sagging towards
    the corner (a concave fillet). Returns (P, T, info) or (None, None, why)."""
    t = o.get("tear_line", {})
    film = o.get("film_mm", 0.1) / 1000
    M, c = f["M"], f["c"]
    L = (np.asarray(body_P, np.float64) - c) @ M.T                     # eye-local: z the gaze, y up
    r = np.linalg.norm(L, axis=1)
    hug = (r > R - t.get("inside_mm", 2.0) / 1000) & (r < R + t.get("outside_mm", 2.5) / 1000) & (L[:, 2] > 0.35 * R)
    low = hug & (L[:, 1] < -0.15 * R)
    if low.sum() < 12:
        return None, None, {"lid_points": int(low.sum())}
    Q = L[low]
    nb = t.get("bins", 28)
    x0, x1 = np.percentile(Q[:, 0], [3, 97])
    edges = np.linspace(x0, x1, nb + 1)
    xs, ys, rs = [], [], []
    for i in range(nb):
        s = (Q[:, 0] >= edges[i]) & (Q[:, 0] < edges[i + 1])
        if not s.any():
            continue
        j = np.argmax(Q[s, 1])                                          # the margin: the lid's point nearest the iris
        xs.append(Q[s][j, 0])
        ys.append(Q[s][j, 1])
        rs.append(np.linalg.norm(Q[s][j]))
    if len(xs) < 6:
        return None, None, {"bins": len(xs)}
    xs, ys, rs = np.array(xs), np.array(ys), np.array(rs)
    k = np.ones(3) / 3                                                   # smooth the margin's line a little
    ys = np.r_[ys[0], np.convolve(ys, k, "valid"), ys[-1]]
    up = t.get("width_mm", 0.55) / 1000
    pull = t.get("pull_mm", 0.25) / 1000
    sag = t.get("sag", 0.3)
    taper = np.sin(np.linspace(0, np.pi, len(xs))) ** 0.5              # thin out to the corners

    def on_ball(x, y, rad):
        z = np.sqrt(np.maximum(rad ** 2 - x ** 2 - y ** 2, 1e-12))
        return np.c_[x, y, z]
    rows = []
    rows.append(on_ball(xs, ys + up * taper, R + film + 0.00003))
    margin = on_ball(xs, ys, np.maximum(rs - pull, R + film + 0.00005))
    corner = on_ball(xs, ys, R + film + 0.00003)
    mid = 0.5 * (rows[0] + margin)
    rows.append(mid + sag * (corner - mid) * taper[:, None])
    rows.append(margin)
    n = len(xs)
    P = np.concatenate(rows)
    T = []
    for a in range(2):
        for i in range(n - 1):
            p, q = a * n + i, (a + 1) * n + i
            T += [[p, q, p + 1], [p + 1, q, q + 1]]
    T = np.array(T, np.int64)
    tri = P[T]
    nrm = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    if np.mean(np.einsum("ij,ij->i", nrm, tri.mean(1))) < 0:          # face away from the ball's centre
        T = T[:, [0, 2, 1]]
    info = {"lid_points": int(low.sum()), "bins": int(n), "width_mm": round(float((x1 - x0) * 1000), 1),
            "margin_r_mm": [round(float(rs.min() * 1000), 2), round(float(rs.max() * 1000), 2)], "ball_r_mm": round(R * 1000, 2)}
    return P @ M + c, T, info

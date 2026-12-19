"""Project Precision, the angler V0.3: the skin, painted per texel from its point on the body.

The ultra-realistic route on the own pipeline (the user's choice of 2026-12-10, "Własny potok, maksimum"). MakeHuman
gives one 2048 colour picture for the whole body, nothing else (no normal or roughness map): 1.0 px/mm on the torso
and the legs, which the clothes cover, 2.5 on the face and 1.2 on the hands, which one sees. Here:

- repack(): the body's UV islands laid out again on a bigger picture (spec skin.layout): the head and the hands scaled
  up, the covered rest down; the neck and throat the clothes leave bare are first cut off the torso's island
  (exposed_faces, split_off) and packed like the head. One material as before.
- bake(): colour, normal and roughness (+ cavity) maps of that layout. MakeHuman's colour is resampled; everything
  added is computed at the texel's point on the modelled body in 3D, so nothing stretches with the UV layout and
  nothing breaks at a UV seam:
  pores (jittered cells, denser and larger on the nose and cheeks), the fine furrows of the skin's surface (cell
  edges), wrinkles placed from the face's landmarks (forehead lines, the frown, crow's feet, under the eyes, the neck,
  the lips), knuckle wrinkles from the finger joints, stubble (short dark hairs angled down, a blue-grey shadow under
  them), colour zones (redness of the nose, cheeks, ears and knuckles, the shadow under the eyes, mottling), the
  neck's painted patch evened out, the scalp under the hair cards darkened with short hairs (hair_region) and a soft
  shade under the brows.
  Every detail fades out where it would be smaller than about a texel (no aliasing on the shrunk covered parts).

All amounts are (W) working values judged on Cycles close-ups, not measured on real skin.
"""
import os

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
FINGERS = ("index", "middle", "ring", "pinky")
HAND_BONES = ("hand", "thumb") + FINGERS
OFFS = np.array([(i, j, k) for i in (-1, 0, 1) for j in (-1, 0, 1) for k in (-1, 0, 1)], np.int64)


# ---------------------------------------------------------------- layout

def body_islands(ctx):
    nb, faces, fuv = ctx["nbody"], ctx["faces"], ctx["fuv"]
    bf = [i for i, f in enumerate(faces) if max(f) < nb]
    par = np.arange(len(ctx["VT"]))

    def find(a):
        while par[a] != a:
            par[a] = par[par[a]]
            a = par[a]
        return a
    for i in bf:
        u = fuv[i]
        for k in range(1, len(u)):
            a, b = find(u[0]), find(u[k])
            if a != b:
                par[b] = a
    isl = {}
    for i in bf:
        isl.setdefault(find(fuv[i][0]), []).append(i)
    return bf, list(isl.values())


def cols_of(ctx, prefixes):
    return [k for k, n in enumerate(ctx["names"]) if n.startswith(tuple(prefixes))]


def region_of(ctx, fs):
    if ctx.get("split") and all(i in ctx["split"] for i in fs):
        return "neck"                               # skin the clothes leave bare, cut off the torso's island
    vs = np.unique(np.concatenate([np.asarray(ctx["faces"][i]) for i in fs]))
    W = ctx["W"][vs]
    share = lambda pref: float(W[:, cols_of(ctx, pref)].sum(1).mean())
    if share(("head", "neck")) > 0.5:
        return "head"
    if share(HAND_BONES) > 0.5:
        return "hand"
    if share(("foot", "ball")) > 0.5:
        return "foot"
    return "body"


def exposed_faces(ctx, P, keep, cloth, lm, opt):
    """Body faces of the torso's (body-region) islands near the neck that no garment covers (a ray along the face's
    normal meets no cloth point within reach), grown by a few rings so the cut ends under the cloth."""
    from scipy.spatial import cKDTree
    bf, isl = body_islands(ctx)
    faces = ctx["faces"]
    keep = set(keep)
    y_min = lm["mid"][1] - opt.get("below_eyes_m", 0.32)
    cand = []
    for fs in isl:
        if region_of(ctx, fs) != "body":
            continue
        for i in fs:
            if i in keep and P[faces[i]].mean(0)[1] > y_min:
                cand.append(i)
    if not cand:
        return []
    C = np.array([P[faces[i]].mean(0) for i in cand])
    N = np.array([np.cross(P[faces[i][1]] - P[faces[i][0]], P[faces[i][2]] - P[faces[i][0]]) for i in cand])
    N /= np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-12)
    Pc = np.concatenate(cloth)
    kd = cKDTree(Pc)
    reach, lat = opt.get("reach_m", 0.045), opt.get("lateral_m", 0.015)
    covered = np.zeros(len(cand), bool)
    for k, lst in enumerate(kd.query_ball_point(C, reach)):
        if lst:
            v = Pc[lst] - C[k]
            h = v @ N[k]
            side = np.linalg.norm(v - h[:, None] * N[k], axis=1)
            covered[k] = ((h > -0.003) & (side < lat)).any()
    ex = {cand[k] for k in np.flatnonzero(~covered)}
    cset = set(cand)
    by_v = {}
    for i in cand:
        for v in faces[i]:
            by_v.setdefault(v, []).append(i)
    for _ in range(opt.get("rings", 2)):
        grow_ = set()
        for i in ex:
            for v in faces[i]:
                grow_.update(by_v.get(v, []))
        ex |= grow_ & cset
    return sorted(ex)


def split_off(ctx, faces):
    """Detach the body faces from their UV islands: a UV vertex they share with a body face outside the set gets a
    copy, so the set forms islands of its own (packed at its own scale). Changes ctx's fuv and VT; returns the number
    of copied UV vertices."""
    faces = set(int(i) for i in faces)
    nb = ctx["nbody"]
    out = set()
    for i, (f, u) in enumerate(zip(ctx["faces"], ctx["fuv"])):
        if max(f) < nb and i not in faces:
            out.update(int(t) for t in u)
    VT = np.asarray(ctx["VT"], np.float64)
    extra, remap = [], {}
    fuv = list(ctx["fuv"])
    for i in sorted(faces):
        u = [int(t) for t in fuv[i]]
        for k, t in enumerate(u):
            if t in out:
                if t not in remap:
                    remap[t] = len(VT) + len(extra)
                    extra.append(VT[t])
                u[k] = remap[t]
        fuv[i] = u
    ctx["fuv"] = fuv
    if extra:
        ctx["VT"] = np.vstack([VT, np.asarray(extra)])
    ctx["split"] = faces
    return len(extra)


def skyline_pack(sizes, margin, turn=True):
    """Boxes (w, h) into the unit square, largest first, each upright or (turn) turned 90 degrees, at the lowest place
    on the skyline. Returns [(x, y, turned)] or None when they do not fit."""
    sky = [(0.0, 0.0, 1.0)]
    out = [None] * len(sizes)
    for i in sorted(range(len(sizes)), key=lambda i: -max(sizes[i])):
        best = None
        for rot in ((False, True) if turn else (False,)):
            w, h = (sizes[i][1], sizes[i][0]) if rot else sizes[i]
            w, h = w + margin, h + margin
            for s in range(len(sky)):
                x = sky[s][0]
                if x + w > 1 + 1e-9:
                    continue
                y, j, reach = 0.0, s, 0.0
                while reach < w - 1e-12 and j < len(sky):
                    y = max(y, sky[j][1])
                    reach = sky[j][0] + sky[j][2] - x
                    j += 1
                if reach < w - 1e-12 or y + h > 1 + 1e-9:
                    continue
                key = (y + h, x)
                if best is None or key < best[0]:
                    best = (key, x, y, w, h, rot)
        if best is None:
            return None
        _, x, y, w, h, rot = best
        out[i] = (x, y, rot)
        new = []
        for sx, sy, sw in sky:
            ex = sx + sw
            if ex <= x + 1e-12 or sx >= x + w - 1e-12:
                new.append((sx, sy, sw))
                continue
            if sx < x:
                new.append((sx, sy, x - sx))
            if ex > x + w:
                new.append((x + w, sy, ex - x - w))
        new.append((x, y + h, w))
        new.sort()
        sky = []
        for seg in new:
            if sky and abs(sky[-1][1] - seg[1]) < 1e-12 and abs(sky[-1][0] + sky[-1][2] - seg[0]) < 1e-9:
                sky[-1] = (sky[-1][0], sky[-1][1], sky[-1][2] + seg[2])
            else:
                sky.append(seg)
    return out


def repack(ctx, layout):
    """New UVs for the body's islands: each scaled by layout[its region] (one common factor less when they do not
    fit) and packed. Returns (VT, report)."""
    VT = np.asarray(ctx["VT"], np.float64)
    bf, isl = body_islands(ctx)
    size = layout.get("size", 4096)
    margin = layout.get("margin_px", 16) / size
    info = []
    for fs in isl:
        ts = np.unique(np.concatenate([np.asarray(ctx["fuv"][i]) for i in fs]))
        info.append(dict(ts=ts, region=region_of(ctx, fs), lo=VT[ts].min(0), hi=VT[ts].max(0), faces=fs))
    g = 1.0
    for _ in range(80):
        sizes = [tuple((d["hi"] - d["lo"]) * layout.get(d["region"], layout["head"]) * g) for d in info]
        placed = skyline_pack(sizes, margin)
        if placed is not None:
            break
        g *= 0.98
    else:
        raise RuntimeError("skin layout does not fit")
    new = VT.copy()
    for d, (x, y, rot), s in zip(info, placed, sizes):
        q = (VT[d["ts"]] - d["lo"]) * layout.get(d["region"], layout["head"]) * g
        if rot:                                     # 90 degrees anticlockwise: the box becomes h wide, w tall
            q = np.c_[s[1] - q[:, 1], q[:, 0]]
        new[d["ts"]] = q + [x + margin / 2, y + margin / 2]
    # texel density per region on the new picture (from the islands' 3D and UV areas)
    V, faces, fuv = ctx["V"], ctx["faces"], ctx["fuv"]
    dens = {}
    for d in info:
        a3 = a2 = 0.0
        for i in d["faces"]:
            f, u = faces[i], fuv[i]
            for k in range(1, len(f) - 1):
                P = V[[f[0], f[k], f[k + 1]]]
                a3 += 0.5 * np.linalg.norm(np.cross(P[1] - P[0], P[2] - P[0]))
                t = new[[u[0], u[k], u[k + 1]]]
                e1, e2 = t[1] - t[0], t[2] - t[0]
                a2 += 0.5 * abs(e1[0] * e2[1] - e1[1] * e2[0])
        r = dens.setdefault(d["region"], [0.0, 0.0])
        r[0] += a3
        r[1] += a2
    report = {"size": size, "fit_factor": round(g, 3),
              "px_per_mm": {k: round(float(np.sqrt(v[1] / v[0]) * size / 1000), 2) for k, v in dens.items()},
              "picture_share": {k: round(v[1], 3) for k, v in dens.items()}}
    return new, report


# ---------------------------------------------------------------- landmarks

def landmarks(P, ctx, garments):
    """The face's landmarks in the modelled pose, from the eyes, brows and teeth fitted to it and the head's shape;
    and the head's frame (x to the figure's left, y up, z forward)."""
    nb = ctx["nbody"]
    Pb = np.asarray(P[:nb], np.float64)
    W = ctx["W"][:nb]
    headw = W[:, cols_of(ctx, ("head",))].sum(1)
    H = Pb[headw > 0.5]
    from eyes import sphere_fit
    E = np.asarray(garments["Eyes"]["P"], np.float64)
    (eL, rl), (eR, rr) = sphere_fit(E[E[:, 0] > 0]), sphere_fit(E[E[:, 0] < 0])   # the mean lies in front (cornea)
    eye_r = 0.5 * (rl + rr)
    x = eL - eR
    x /= np.linalg.norm(x)
    y = np.array([0.0, 1.0, 0.0]) - x[1] * x
    y /= np.linalg.norm(y)
    z = np.cross(x, y)
    mid = (eL + eR) / 2
    R = np.stack([x, y, z])                     # rows: local axes
    loc = lambda p: (np.asarray(p) - mid) @ R.T
    h = loc(H)
    Tth = loc(np.asarray(garments["Teeth"]["P"], np.float64))
    my = float(np.median(Tth[:, 1]))
    near = (np.abs(h[:, 0]) < 0.006) & (np.abs(h[:, 1] - my) < 0.01)
    mouth = np.array([0.0, my, h[near, 2].max()])
    sel = (np.abs(h[:, 0]) < 0.006) & (h[:, 1] > my + 0.012) & (h[:, 1] < -0.005)
    nose = h[sel][np.argmax(h[sel, 2])]
    sel = (np.abs(h[:, 0]) < 0.008) & (h[:, 1] < my - 0.015) & (h[:, 1] > my - 0.07)
    chin = h[sel][np.argmax(h[sel, 2])]
    sel = (np.abs(h[:, 0]) < 0.012) & (h[:, 2] > chin[2] - 0.03) & (h[:, 1] < chin[1])
    chin_low = float(h[sel, 1].min()) if sel.any() else float(chin[1] - 0.015)
    sel = (h[:, 1] > -0.045) & (h[:, 1] < 0.005)
    ear_l, ear_r = h[sel][np.argmax(h[sel, 0])], h[sel][np.argmin(h[sel, 0])]
    Br = loc(np.asarray(garments["Brows"]["P"], np.float64)) if "Brows" in garments else None
    brow_y = float(np.median(Br[:, 1])) if Br is not None else 0.012
    el, er = loc(eL), loc(eR)
    return {"mid": mid, "R": R, "eye_l": el, "eye_r": er, "eye_radius": eye_r, "mouth": mouth, "nose": nose,
            "chin": chin, "chin_low": chin_low, "ear_l": ear_l, "ear_r": ear_r, "brow_y": brow_y,
            "mouth_halfwidth": 0.024}


# ---------------------------------------------------------------- noise

def _mix(h):
    h = h.astype(np.uint64) & np.uint64(0xFFFFFFFF)
    h ^= h >> np.uint64(16)
    h = (h * np.uint64(0x7FEB352D)) & np.uint64(0xFFFFFFFF)
    h ^= h >> np.uint64(15)
    h = (h * np.uint64(0x846CA68B)) & np.uint64(0xFFFFFFFF)
    h ^= h >> np.uint64(16)
    return h


def cell_rand(c, seed, k):
    """k uniform numbers in [0, 1) for each integer cell (n, 3)."""
    base = (c[:, 0] * 73856093) ^ (c[:, 1] * 19349663) ^ (c[:, 2] * 83492791)
    out = np.empty((len(c), k), np.float32)
    for j in range(k):
        h = _mix(base ^ np.int64((seed * 7919 + j * 104729 + 1) & 0x7FFFFFFF))
        out[:, j] = (h & np.uint64(0xFFFFFF)).astype(np.float32) / 16777216.0
    return out


def vnoise(P, cell, seed):
    """Smooth value noise in 3D, 0..1 (trilinear over random lattice values, smoothstep weights)."""
    g = P / cell
    i = np.floor(g).astype(np.int64)
    f = g - i
    f = f * f * (3 - 2 * f)
    out = np.zeros(len(P), np.float32)
    for o in ((0, 0, 0), (1, 0, 0), (0, 1, 0), (1, 1, 0), (0, 0, 1), (1, 0, 1), (0, 1, 1), (1, 1, 1)):
        w = np.ones(len(P), np.float32)
        for a in range(3):
            w *= f[:, a] if o[a] else 1 - f[:, a]
        out += w * cell_rand(i + np.array(o), seed, 1)[:, 0]
    return out


def fbm(P, cell, seed, octaves=3):
    out, amp, tot = np.zeros(len(P), np.float32), 1.0, 0.0
    for o in range(octaves):
        out += amp * vnoise(P, cell / 2 ** o, seed + 101 * o)
        tot += amp
        amp *= 0.5
    return out / tot


def surface_features(p, n, cell, seed, nrand):
    """The jittered feature points of the 27 cells round each point that lie within half a cell of its tangent plane
    (one per cell^2 of surface): yields (in-plane offset point->feature (n,3), accepted (n,), randoms (n, nrand))."""
    g = np.floor(p / cell).astype(np.int64)
    for o in OFFS:
        c = g + o
        r = cell_rand(c, seed, 3 + nrand)
        F = (c + r[:, :3]) * cell
        v = F - p
        dn = (v * n).sum(1)
        yield v - dn[:, None] * n, np.abs(dn) < cell / 2, r[:, 3:]


def band(size_m, mpp, lo=0.35, hi=0.9):
    """1 for details over ~0.9 texel, fading to 0 at 0.35 (no aliasing where the picture is coarse)."""
    return np.clip((size_m / mpp - lo) / (hi - lo), 0, 1)


def chunks(n, size=300000):
    for s in range(0, n, size):
        yield slice(s, min(n, s + size))


# ---------------------------------------------------------------- details

def pores(P, N, spacing, radius, depth, mpp, seed=11):
    """Height (m, negative in a pore) and pore cover 0..1. spacing/radius/depth per point."""
    base = float(np.min(spacing))
    H = np.zeros(len(P), np.float32)
    C = np.zeros(len(P), np.float32)
    for sl in chunks(len(P)):
        p, n = P[sl], N[sl]
        keep = (base / spacing[sl]) ** 2
        best = np.zeros(len(p), np.float32)
        for w, ok, r in surface_features(p, n, base, seed, 2):
            rr = radius[sl] * (0.55 + 0.9 * r[:, 0])
            v = np.exp(-(w * w).sum(1) / rr ** 2) * (ok & (r[:, 1] < keep))
            best = np.maximum(best, v)
        b = band(radius[sl], mpp[sl])
        H[sl] = -depth[sl] * best * b
        C[sl] = best * b
    return H, C


def furrows(P, N, cell, width, depth, mpp, seed=23):
    """The skin's surface net: shallow grooves along the edges of surface cells of one size (the cross-hatch on the
    back of the hand, the neck; the caller blends nets of different sizes). depth per point; height in metres."""
    H = np.zeros(len(P), np.float32)
    for sl in chunks(len(P)):
        p, n = P[sl], N[sl]
        f1 = np.full(len(p), np.inf, np.float32)
        f2 = np.full(len(p), np.inf, np.float32)
        for w, ok, _ in surface_features(p, n, cell, seed, 0):
            d = np.where(ok, np.sqrt((w * w).sum(1)), np.inf)
            f2 = np.where(d < f1, f1, np.minimum(f2, d))
            f1 = np.minimum(f1, d)
        e = np.where(np.isfinite(f2), (f2 - f1) * 0.5, 1.0)         # ~ distance to the cell's edge (none found: no
                                                                    # groove; inf - inf made NaN squares on a nail)
        H[sl] = -depth[sl] * np.exp(-(e / width) ** 2) * band(width * 2, mpp[sl])
    return H


def stubble(P, N, hair_dir, density, cell, length, width, mpp, seed=37):
    """Short hairs from follicles (one per cell^2 at density 1), lying along hair_dir (turned up to +-25 degrees):
    coverage 0..1 and a small height."""
    cov = np.zeros(len(P), np.float32)
    for sl in chunks(len(P)):
        p, n, t0 = P[sl], N[sl], hair_dir[sl]
        we = np.maximum(width, 0.8 * mpp[sl])                       # at least ~a texel wide, fainter instead
        op = np.clip(width / we, 0.25, 1)
        b0 = np.cross(n, t0)
        best = np.zeros(len(p), np.float32)
        for w, ok, r in surface_features(p, n, cell, seed, 3):
            a = (r[:, 1] - 0.5) * np.radians(50)
            t = t0 * np.cos(a)[:, None] + b0 * np.sin(a)[:, None]
            L = length * (0.6 + 0.8 * r[:, 2])
            along = -(w * t).sum(1)                                 # w points to the follicle: the hair runs away
            across = np.sqrt(np.maximum((w * w).sum(1) - along ** 2, 0))
            v = np.exp(-(across / we) ** 2) * np.clip(along / we + 1, 0, 1) * np.clip((L - along) / (0.3 * L), 0, 1)
            v *= ok & (r[:, 0] < density[sl])
            best = np.maximum(best, v)
        cov[sl] = best * op
    return cov


def line_field(coord, centres, width):
    """Sum of thin grooves at given positions along a coordinate (n,) -> (n,)."""
    out = np.zeros(len(coord), np.float32)
    for c in centres:
        out += np.exp(-((coord - c) / width) ** 2)
    return np.minimum(out, 1)


def hair_region(q, lm, opt=None):
    """A short men's cut on the head (head-local points q, m): density 0..1 and how far inside its edge each point
    lies (m). Boundaries from the landmarks: the forehead's hairline (receding a little at the temples), the temple
    line down to the sideburn's foot in front of the ear, an arc ~1 cm round each ear, the nape's line from behind
    the ear down to the middle; the edge wanders by noise."""
    o = opt or {}
    qx, qy, qz = q[:, 0], q[:, 1], q[:, 2]
    ax = np.abs(qx)
    ear_y = 0.5 * (lm["ear_l"][1] + lm["ear_r"][1])
    ear_z = 0.5 * (lm["ear_l"][2] + lm["ear_r"][2])
    ear_x = 0.5 * (lm["ear_l"][0] - lm["ear_r"][0])
    brow = lm["brow_y"]
    y_front = brow + o.get("forehead_m", 0.062) + 0.008 * np.clip(ax / 0.05, 0, 1) ** 2
    foot = ear_y - o.get("sideburn_drop_m", 0.016)
    z_edge = np.interp(qy, [foot, ear_y + 0.012, brow + 0.035, brow + 0.062],
                       [ear_z + 0.036, ear_z + 0.038, ear_z + 0.048, ear_z + 0.072])
    d_front = np.maximum(qy - y_front, z_edge - qz)                     # union: above the hairline or behind the temple
    s = np.clip((ear_x - 0.02 - ax) / (ear_x - 0.02), 0, 1)              # 0 behind the ear .. 1 middle of the nape
    y_back = ear_y - o.get("behind_ear_drop_m", 0.032) - o.get("nape_drop_m", 0.024) * s ** 0.7
    wf = np.clip((qz - (ear_z - 0.012)) / 0.018, 0, 1)                  # in front of the ear: the sideburn's foot
    d_low = qy - (y_back * (1 - wf) + foot * wf)
    # the ear (measured on the hm08 head: ~y -46..+14 mm, z ear_z -18..+22 mm) and ~8 mm of bare skin round it
    ay, az = o.get("ear_clear_m", (0.033, 0.021))
    d_ear = (np.hypot((qy - (ear_y - 0.011)) / ay, (qz - (ear_z + 0.003)) / az) - 1) * min(ay, az)
    d_ear = np.where(ax > ear_x - o.get("ear_depth_m", 0.034), d_ear, 1.0)
    d = np.minimum(np.minimum(d_front, d_low), d_ear)
    d = d + (fbm(q, 0.006, 91) - 0.5) * o.get("wobble_m", 0.006)
    dens = smooth_mask(-d, -o.get("fade_m", 0.005), 0.001)
    return dens, d


def smooth_mask(d, inner, outer):
    """1 inside `inner`, 0 beyond `outer` (distances), smoothstep between."""
    t = np.clip((outer - d) / max(outer - inner, 1e-9), 0, 1)
    return t * t * (3 - 2 * t)


def joints_in(ctx, P):
    """The skeleton's joints (ctx jpos: the swung T-pose) carried into the pose of the body points P: each joint by
    the rigid motion (Kabsch) of the vertices its bone (or, for a leaf, its parent) mostly moves."""
    J, W, names = ctx["jpos"], ctx["W"], ctx["names"]
    nb = ctx["nbody"]
    A0, B0 = np.asarray(ctx["posed"][:nb], np.float64), np.asarray(P[:nb], np.float64)
    if np.abs(A0 - B0).max() < 1e-6:
        return J
    out = {}
    for nm, j in J.items():
        bone = nm.replace("_04_leaf", "_03") if "_leaf" in nm else nm
        if bone not in names:
            out[nm] = j
            continue
        sel = W[:nb, names.index(bone)] > 0.5
        if sel.sum() < 4:
            out[nm] = j
            continue
        A, B = A0[sel], B0[sel]
        ca, cb = A.mean(0), B.mean(0)
        U, _, Vt = np.linalg.svd((A - ca).T @ (B - cb))
        d = np.sign(np.linalg.det(Vt.T @ U.T))
        Rm = Vt.T @ np.diag([1, 1, d]) @ U.T
        out[nm] = Rm @ (np.asarray(j, np.float64) - ca) + cb
    return out


# ---------------------------------------------------------------- the bake

def to_lin(c):
    return (c / 255.0) ** 2.2


def to_srgb8(c):
    return np.clip(np.clip(c, 0, 1) ** (1 / 2.2) * 255 + 0.5, 0, 255).astype(np.uint8)


def sample(tex, uv):
    """Bilinear sample of a picture (H, W, C) at UVs (n, 2), v up."""
    Hh, Ww = tex.shape[:2]
    x = np.clip(uv[:, 0] * Ww - 0.5, 0, Ww - 1.001)
    y = np.clip((1 - uv[:, 1]) * Hh - 0.5, 0, Hh - 1.001)
    x0, y0 = np.floor(x).astype(np.int64), np.floor(y).astype(np.int64)
    fx, fy = (x - x0)[:, None], (y - y0)[:, None]
    return (tex[y0, x0] * (1 - fx) * (1 - fy) + tex[y0, x0 + 1] * fx * (1 - fy)
            + tex[y0 + 1, x0] * (1 - fx) * fy + tex[y0 + 1, x0 + 1] * fx * fy)


def surface_smooth(P, values, mask, voxel, sigma):
    """Values averaged over the surface in 3D (normalized Gaussian over a voxel grid): (n, k) -> (n, k), where mask."""
    from scipy.ndimage import gaussian_filter, map_coordinates
    Q = P[mask]
    lo = Q.min(0) - 4 * sigma
    idx = np.floor((Q - lo) / voxel).astype(np.int64)
    shape = tuple(idx.max(0) + int(4 * sigma / voxel) + 2)
    flat = np.ravel_multi_index(idx.T, shape)
    cnt = np.bincount(flat, minlength=np.prod(shape)).reshape(shape).astype(np.float32)
    cnt = gaussian_filter(cnt, sigma / voxel)
    out = np.array(values, np.float32, copy=True)
    coords = ((Q - lo) / voxel - 0.5).T
    c = map_coordinates(cnt, coords, order=1)
    for k in range(values.shape[1]):
        s = np.bincount(flat, weights=values[mask, k], minlength=np.prod(shape)).reshape(shape).astype(np.float32)
        s = gaussian_filter(s, sigma / voxel)
        out[mask, k] = map_coordinates(s, coords, order=1) / np.maximum(c, 1e-9)
    return out


def bake(ctx, P, VT_old, VT_new, opt, assets, lm, out_tex):
    """Writes Body_a.png (colour), Body_n.png (OpenGL normal), Body_mr.png (glTF: G roughness, B metal; R cavity)
    for the new layout; returns (png bytes of the three, report)."""
    import textures as tx
    from folds import uv_raster
    from scipy.ndimage import distance_transform_edt, gaussian_filter
    lay, det = opt["layout"], opt.get("detail", {})
    size = lay.get("size", 4096)
    nb, faces, fuv = ctx["nbody"], ctx["faces"], ctx["fuv"]
    bf = [i for i, f in enumerate(faces) if max(f) < nb]
    tv, tt = tx.triangles([faces[i] for i in bf], [fuv[i] for i in bf])
    P = np.asarray(P, np.float64)
    # smooth normals over the welded body
    Nv = np.zeros((len(P), 3))
    fn = np.cross(P[tv[:, 1]] - P[tv[:, 0]], P[tv[:, 2]] - P[tv[:, 0]])
    for c in range(3):
        np.add.at(Nv, tv[:, c], fn)
    Nv /= np.maximum(np.linalg.norm(Nv, axis=1), 1e-12)[:, None]
    W = ctx["W"]
    wneck = W[:, cols_of(ctx, ("neck",))].sum(1)
    whead = W[:, cols_of(ctx, ("head",))].sum(1)
    whand = W[:, cols_of(ctx, HAND_BONES)].sum(1)
    wfing = W[:, cols_of(ctx, ("thumb",) + FINGERS)].sum(1)
    UVn = np.asarray(VT_new, np.float64)[tt]
    e1, e2 = P[tv[:, 1]] - P[tv[:, 0]], P[tv[:, 2]] - P[tv[:, 0]]
    t1, t2 = UVn[:, 1] - UVn[:, 0], UVn[:, 2] - UVn[:, 0]
    dt = t1[:, 0] * t2[:, 1] - t1[:, 1] * t2[:, 0]
    dt = np.where(np.abs(dt) < 1e-14, 1e-14, dt)
    su = np.linalg.norm((e1 * t2[:, 1:2] - e2 * t1[:, 1:2]) / dt[:, None], axis=1)
    sv = np.linalg.norm((e2 * t1[:, 0:1] - e1 * t2[:, 0:1]) / dt[:, None], axis=1)
    A = np.zeros((len(tv), 3, 14), np.float32)
    A[..., 0:2] = np.asarray(VT_old, np.float64)[tt]
    A[..., 2:5] = P[tv]
    A[..., 5:8] = Nv[tv]
    A[..., 8], A[..., 9], A[..., 10] = whead[tv], wneck[tv], whand[tv]
    A[..., 11], A[..., 12] = su[:, None], sv[:, None]
    A[..., 13] = wfing[tv]
    img, mask = uv_raster(size, UVn, A)
    pix = np.flatnonzero(mask)
    X = img.reshape(-1, 14)[pix].astype(np.float64)
    del img
    uvo, Pt, Nt = X[:, 0:2], X[:, 2:5], X[:, 5:8]
    Nt /= np.maximum(np.linalg.norm(Nt, axis=1), 1e-12)[:, None]
    wh, wn, wd = X[:, 8], X[:, 9], X[:, 10]
    SU, SV = np.maximum(X[:, 11], 1e-6), np.maximum(X[:, 12], 1e-6)
    wf = np.clip(X[:, 13], 0, 1)
    mpp = np.sqrt(SU * SV) / size                                     # metres per texel
    del X
    n = len(pix)
    rep = {"texels": int(n)}

    # MakeHuman's colour, resampled
    src = np.asarray(Image.open(os.path.join(assets, opt["albedo"])).convert("RGB"), np.float64)
    void = src.mean(2) < 20                                           # MakeHuman's picture has a black strip at its
    if void.any():                                                    # right edge that a fingernail samples
        _, (vy, vx) = distance_transform_edt(void, return_indices=True)
        src = src[vy, vx]
        rep["source_void_px"] = int(void.sum())
    col = to_lin(sample(src, uvo))
    lip_c = col.copy()

    # head frame
    R, mid = lm["R"], lm["mid"]
    q = (Pt - mid) @ R.T
    qx, qy, qz = q[:, 0], q[:, 1], q[:, 2]
    ax = np.abs(qx)
    face = wh > 0.3
    nz = Nt @ R[2]                                                    # normal towards the front of the face

    # the neck's painted patch: the colour's broad part replaced by its surface average (3D, 2.5 cm), on the neck
    ev = det.get("even_neck", {"sigma_m": 0.02, "local_m": 0.0012, "weight": 1.0})
    if ev:
        # MakeHuman's picture has a lighter patch with straight edges on the neck under the ear (islands painted
        # apart): there the colour keeps only its fine part (pores, < ~1 mm) over its 2 cm surface average
        ear_y = 0.5 * (lm["ear_l"][1] + lm["ear_r"][1])
        ear_z = 0.5 * (lm["ear_l"][2] + lm["ear_r"][2])
        below_jaw = smooth_mask(qy - (lm["chin_low"] + 0.012), -0.004, 0.008)
        behind = smooth_mask(qz - (ear_z + 0.03), -0.004, 0.012) * smooth_mask(qy - (ear_y - 0.025), -0.004, 0.012)
        k = np.maximum(below_jaw, behind)
        d_ear = np.minimum(np.linalg.norm(q - lm["ear_l"], axis=1), np.linalg.norm(q - lm["ear_r"], axis=1))
        k *= 1 - smooth_mask(d_ear, 0.03, 0.042)                    # not the ears
        k *= smooth_mask(-qy - 0.26, -0.03, 0.0)                     # down to the collar
        m = k > 0.001
        if m.any():
            mm = m | ((wn + wh) > 0.05)
            broad = surface_smooth(Pt, col, mm, 0.004, ev["sigma_m"])
            local = surface_smooth(Pt, col, mm, 0.0008, ev.get("local_m", 0.0012))
            k = k * ev.get("weight", 1.0)
            col = col + k[:, None] * (broad - local)
        rep["neck_evened_texels"] = int((k > 0.05).sum())

    # landmark masks
    nose = lm["nose"]
    d_nose = np.linalg.norm(q - nose, axis=1)
    cheek_c = [np.array([s * 0.036, lm["nose"][1] + 0.012, nose[2] - 0.035]) for s in (1, -1)]
    d_cheek = np.minimum(*[np.linalg.norm(q - c, axis=1) for c in cheek_c])
    front = face & (nz > -0.2)
    m_nose = smooth_mask(d_nose, 0.012, 0.026) * front
    m_cheek = smooth_mask(d_cheek, 0.012, 0.03) * front
    m_fore = smooth_mask(lm["brow_y"] + 0.012 - qy, -0.08, 0.0) * smooth_mask(ax, 0.045, 0.065) * front \
        * (qy > lm["brow_y"])
    mouth = lm["mouth"]
    m_chin = smooth_mask(np.linalg.norm(q - lm["chin"], axis=1), 0.01, 0.025) * front
    # lips: MakeHuman's red, near the mouth
    lc = lip_c
    red = np.clip((lc[:, 0] - 0.5 * (lc[:, 1] + lc[:, 2])) / np.maximum(lc[:, 0], 1e-4), 0, 1)
    # the red lips lie within ~9 mm of the mouth's line (less towards the corners); MakeHuman's upper-lip skin is
    # reddish too, and a round 12-22 mm mask took the whole moustache zone for lips
    ey_ = (qy - mouth[1]) / np.where(qy > mouth[1], 0.0085, 0.0105)
    near_mouth = smooth_mask(np.hypot(qx / (lm["mouth_halfwidth"] + 0.002), ey_), 0.85, 1.2) * front
    m_lips = np.clip((red - 0.4) / 0.1, 0, 1) * near_mouth
    m_lips = surface_smooth(Pt, m_lips[:, None], near_mouth > 0, 0.001, 0.0012)[:, 0]
    # beard: under the cheek line and above the neck, in front of the ears, not on the lips
    p = det.get("beard", {})
    ear_z = 0.5 * (lm["ear_l"][2] + lm["ear_r"][2])
    ear_x = 0.5 * (lm["ear_l"][0] - lm["ear_r"][0])
    nb_y = nose[1] - 0.009
    wob = (fbm(Pt, 0.008, 5) - 0.5) * 0.006
    top = np.interp(ax, [0, 0.024, 0.033, 0.05, ear_x - 0.012, ear_x],
                    [nb_y - 0.002, nb_y - 0.004, mouth[1] + 0.006, nb_y - 0.004, -0.012, 0.0])
    m_beard = smooth_mask(qy - top + wob, -0.004, 0.003)
    ear_y = 0.5 * (lm["ear_l"][1] + lm["ear_r"][1])
    chin = lm["chin"]
    drop = p.get("neck_drop_m", 0.035)
    low = np.interp(qz, [ear_z + 0.008, ear_z + 0.03, chin[2] - 0.045, chin[2] - 0.02, chin[2]],
                    [ear_y - 0.03, ear_y - 0.045, lm["chin_low"] - drop, lm["chin_low"] - drop - 0.006,
                     lm["chin_low"] - drop])
    wob2 = (fbm(Pt, 0.005, 6) - 0.5) * 0.01
    m_beard *= smooth_mask(low - qy + wob2, -0.014, 0.0)              # thinning out down the neck
    m_beard *= smooth_mask(ear_z + 0.004 - qz + wob, -0.006, 0.0)
    m_beard *= (wh + wn) > 0.3
    m_beard *= 1 - np.clip(m_lips * 1.5, 0, 1)
    # the lips' inner faces and the mouth's inside: in a box round the mouth, whatever is hidden from the front
    # (a 0.5 mm depth grid seen along the head's z)
    box = (np.abs(qx) < lm["mouth_halfwidth"] + 0.008) & (np.abs(qy - mouth[1]) < 0.022) & (qz < mouth[2] + 0.002)
    ib = np.flatnonzero(box)
    if len(ib):
        gx = np.floor(qx[ib] / 0.0005).astype(np.int64)
        gy = np.floor((qy[ib] - mouth[1]) / 0.0005).astype(np.int64)
        key = (gx - gx.min()) * 100000 + (gy - gy.min())
        uk, inv = np.unique(key, return_inverse=True)
        top_z = np.full(len(uk), -np.inf)
        np.maximum.at(top_z, inv, qz[ib])
        hidden = qz[ib] < top_z[inv] - 0.002
        m_beard[ib[hidden]] = 0
        rep["mouth_hidden_texels"] = int(hidden.sum())
    m_beard = np.clip(m_beard, 0, 1)

    # pores: spacing, size, depth by region (metres)
    pp = det.get("pores", {})
    sp = np.full(n, pp.get("body_mm", 1.2), np.float64)
    ra = np.full(n, pp.get("body_radius_mm", 0.12), np.float64)
    de = np.full(n, pp.get("body_depth_mm", 0.015), np.float64)
    def put(mask_, s_, r_, d_):
        sp[:] = sp + mask_ * (s_ - sp)
        ra[:] = ra + mask_ * (r_ - ra)
        de[:] = de + mask_ * (d_ - de)
    put(np.clip(wh + wn, 0, 1), pp.get("head_mm", 0.95), pp.get("head_radius_mm", 0.15), pp.get("head_depth_mm", 0.03))
    put(np.clip(wd, 0, 1), pp.get("hand_mm", 1.0), pp.get("hand_radius_mm", 0.13), pp.get("hand_depth_mm", 0.02))
    put(m_fore, pp.get("forehead_mm", 0.8), pp.get("forehead_radius_mm", 0.18), pp.get("forehead_depth_mm", 0.04))
    put(m_chin, 0.75, 0.18, 0.04)
    put(m_cheek, pp.get("cheek_mm", 0.72), pp.get("cheek_radius_mm", 0.2), pp.get("cheek_depth_mm", 0.045))
    put(m_nose, pp.get("nose_mm", 0.6), pp.get("nose_radius_mm", 0.25), pp.get("nose_depth_mm", 0.06))
    put(m_lips, 2.0, 0.05, 0.0)
    lids = np.zeros(n)
    for e in (lm["eye_l"], lm["eye_r"]):
        lids = np.maximum(lids, smooth_mask(np.hypot((qx - e[0]) / 1.25, qy - e[1] + 0.001), 0.012, 0.017) * front)
    put(lids, 2.0, 0.08, 0.008)
    # face stage: the lids' margins (the skin hugging the eyeball: within 2.5 mm of its sphere), the lower one wet with
    # the tear film; the caruncle in the inner corner (towards the nose, at the eye's height)
    m_margin_lo, m_car = np.zeros(n), np.zeros(n)
    er_ = lm["eye_radius"]
    for e in (lm["eye_l"], lm["eye_r"]):
        d3 = np.linalg.norm(q - e, axis=1) - er_
        # only the rim itself: hugging the ball within ~1 mm and facing up (the lid's outer skin faces forward and
        # down; within 2.8 mm the first build glossed it into droplets under the lashes)
        hug = smooth_mask(d3, 0.0006, 0.0014) * front * smooth_mask(-(Nt @ R[1]), -0.6, -0.25)
        m_margin_lo = np.maximum(m_margin_lo, hug * smooth_mask(qy - e[1] + 0.002, -0.004, 0.0) * (qz > e[2]))
        inner = np.abs(qx) < np.abs(e[0]) - er_ * 0.55
        m_car = np.maximum(m_car, smooth_mask(d3, 0.0015, 0.0035) * smooth_mask(np.abs(qy - e[1] + 0.001), 0.002, 0.0045)
                           * inner * smooth_mask(np.abs(qx) - (np.abs(e[0]) - er_ * 0.75), 0.0, 0.004) * front)
    rep["lid_margin_texels"], rep["caruncle_texels"] = int((m_margin_lo > 0.5).sum()), int((m_car > 0.5).sum())
    Hp, Cp = np.zeros(n, np.float32), np.zeros(n, np.float32)
    on = band(ra / 1000, mpp) > 0                                     # only where a pore is bigger than ~0.6 texel
    Hp[on], Cp[on] = pores(Pt[on], Nt[on], sp[on] / 1000, ra[on] / 1000, de[on] / 1000, mpp[on])
    rep["pore_texels"] = int(on.sum())
    # surface net: a coarse one on the hands and the body, a fine one on the head and the neck
    fr = det.get("furrows", {})
    fw = fr.get("width_mm", 0.06) / 1000
    fdep = np.full(n, fr.get("depth_mm", 0.02), np.float64)
    fdep *= 1 + np.clip(wd, 0, 1) * (fr.get("hand_gain", 1.6) - 1)
    fdep *= 1 - front * (1 - fr.get("face_gain", 0.5))
    fdep *= 1 - m_lips
    k_face = np.clip(wh + wn, 0, 1)
    Hf = np.zeros(n, np.float32)
    on = (band(2 * fw, mpp) > 0) & (k_face < 0.999)
    Hf[on] += (1 - k_face[on]) * furrows(Pt[on], Nt[on], fr.get("cell_mm", 1.4) / 1000, fw, fdep[on] / 1000, mpp[on])
    on = (band(2 * fw, mpp) > 0) & (k_face > 0.001)
    Hf[on] += k_face[on] * furrows(Pt[on], Nt[on], fr.get("face_cell_mm", 0.9) / 1000, fw, fdep[on] / 1000, mpp[on],
                                   seed=29)

    # wrinkles (metres of depth), from the landmarks
    wr = det.get("wrinkles", {})
    Hw = np.zeros(n)
    bw = lambda w: band(w, mpp)
    # forehead: horizontal lines curving up to the sides, broken
    fy = qy - lm["brow_y"] - 0.5 * ax ** 2 / 0.08
    lines = line_field(fy, [0.014, 0.023, 0.032, 0.041], wr.get("forehead_width_m", 0.0007))
    brk = np.clip((fbm(Pt, 0.012, 9) - 0.35) * 3, 0, 1)
    Hw -= wr.get("forehead_m", 0.00006) * lines * brk * m_fore * bw(0.0007)
    # frown: two short vertical lines between the brows
    gl = smooth_mask(np.abs(qy - lm["brow_y"] - 0.008), 0.0, 0.009)
    Hw -= wr.get("frown_m", 0.00005) * line_field(ax, [0.0045], 0.0006) * gl * front * bw(0.0006)
    # crow's feet: fans from the outer eye corners
    for e, s in ((lm["eye_l"], 1), (lm["eye_r"], -1)):
        cx, cy = e[0] + s * (lm["eye_radius"] * 0.95), e[1] - 0.002
        dx, dy = s * (qx - cx), qy - cy
        r = np.hypot(dx, dy)
        # each ray wavers and breaks, and runs its own length; the window is measured in 3D from the corner (measured
        # in the face's plane only, the rays ran on straight back along the side of the head over the temple)
        ang = np.arctan2(dy, np.maximum(dx, 1e-6)) + (fbm(Pt, 0.005, 57) - 0.5) * 0.35
        fan = np.zeros(n)
        reach = wr.get("crows_reach_m", 0.026)
        for k, a0 in enumerate(np.radians([-38, -18, 2, 20, 36])):
            lk = reach * (0.55 + 0.45 * ((k * 0.618 + (s > 0) * 0.31) % 1))
            fan += np.exp(-(((ang - a0) * r) / 0.00055) ** 2) * smooth_mask(r, 0.6 * lk, lk)
        fan = np.minimum(fan, 1) * np.clip((fbm(Pt, 0.004, 58) - 0.25) * 2.5, 0, 1)
        corner = np.array([cx, cy, e[2] - 0.004])
        d3 = np.linalg.norm(q - corner, axis=1)
        win = (1 - smooth_mask(r, 0.002, 0.005)) * (dx > 0) * smooth_mask(d3, 0.6 * reach, reach)
        Hw -= wr.get("crows_m", 0.00005) * fan * win * front * bw(0.0006)
        # under the eye: two arcs parallel to the lower lid
        ry = np.hypot((qx - e[0]) / 1.4, qy - e[1])                 # ellipses round the lower lid (~0.6 eye radius)
        under = (qy < e[1] - 0.004) & (np.abs(qx - e[0]) < 0.018)
        r0 = 0.6 * lm["eye_radius"]
        wv = (fbm(Pt, 0.004, 51) - 0.5) * 0.0016
        brk = np.clip((fbm(Pt, 0.006, 52) - 0.3) * 3, 0, 1)
        Hw -= wr.get("under_eye_m", 0.00003) * line_field(ry + wv, [r0 + 0.003, r0 + 0.0058, r0 + 0.0085], 0.00045) \
            * brk * under * front * bw(0.00045)
    # the neck: two soft rings at the front
    nk = smooth_mask(-qz, -0.2, 0.02) * (wn > 0.3)
    Hw -= wr.get("neck_m", 0.00008) * line_field(qy, [lm["chin_low"] - 0.035, lm["chin_low"] - 0.06], 0.0012) * nk \
        * bw(0.0012)
    # lips: fine vertical lines
    lx = qx + (fbm(Pt, 0.0025, 61) - 0.5) * 0.0012
    red_core = np.clip((m_lips - 0.5) * 2, 0, 1)
    brk = np.clip((fbm(Pt, 0.0015, 62) - 0.35) * 3, 0, 1)
    Hw -= wr.get("lips_m", 0.00002) * line_field(np.mod(lx, 0.0012), [0.0006], 0.00015) * red_core * brk         * bw(0.00015)
    # knuckles: rings round the finger at the middle and end joints on the back, one crease on the palm side
    J = joints_in(ctx, P)
    kn_col = np.zeros(n)
    hs = np.flatnonzero(wd > 0.3)
    Ph, Nh = Pt[hs], Nt[hs]
    segs = []                                                         # every finger's three segments, both hands
    for side in ("l", "r"):
        for f in FINGERS + ("thumb",):
            nm = [f"{f}_0{k}_{side}" for k in (1, 2, 3)] + [f"{f}_04_leaf_{side}"]
            if all(x in J for x in nm):
                segs.append((side, f, [np.asarray(J[x], np.float64) for x in nm]))
    def seg_dist(Q, a, b):
        ab = b - a
        t = np.clip(((Q - a) @ ab) / max(ab @ ab, 1e-12), 0, 1)
        return np.linalg.norm(Q - a - t[:, None] * ab, axis=1)
    dist = np.stack([np.minimum.reduce([seg_dist(Ph, pts[i], pts[i + 1]) for i in range(3)])
                     for _, _, pts in segs]) if segs else np.zeros((0, len(hs)))
    nearest = dist.argmin(0) if len(segs) else np.zeros(len(hs), int)
    Hh = np.zeros(len(hs))
    kh = np.zeros(len(hs))
    for si, (side, f, pts) in enumerate(segs):
        lat = np.asarray(J[f"index_01_{side}"]) - np.asarray(J[f"pinky_01_{side}"])
        fwd = np.asarray(J[f"middle_01_{side}"]) - np.asarray(J[f"hand_{side}"])
        dors = np.cross(lat, fwd) if side == "l" else np.cross(fwd, lat)
        dors /= np.linalg.norm(dors)
        mine = nearest == si
        for k in (0, 1, 2):
            jp = pts[k]
            a = pts[k + 1] - jp
            a /= np.linalg.norm(a)
            v = Ph - jp
            al = v @ a
            rad = np.linalg.norm(v - al[:, None] * a, axis=1)
            near = mine & (np.abs(al) < 0.008) & (rad < 0.013)
            if k == 0:                                                # the big knuckle also on the back of the hand
                near |= (np.abs(al) < 0.008) & (rad < 0.013) & (dist[si] < 0.016)
            if not near.any():
                continue
            back = np.clip((Nh @ dors) * 2, 0, 1)
            palm = np.clip(-(Nh @ dors) * 2, 0, 1)
            side_off = (v - al[:, None] * a) @ np.cross(a, dors)
            rr = np.random.default_rng(1000 * si + k)
            # back: a cluster of short wavy lines over the joint, bowed (ellipses round the knuckle's bump), broken,
            # fading to the finger's sides
            wav = (fbm(Ph, 0.003, 70 + si * 3 + k) - 0.5) * 0.0012
            bend = (28.0 if k else 14.0) * side_off ** 2
            if k == 0:
                offs = np.sort(rr.uniform(-0.004, 0.003, 3))
                amp, wid, spread = wr.get("knuckle_m", 0.00005) * 0.5, 0.00035, 0.007
            elif k == 1:
                offs = np.sort(rr.uniform(-0.0032, 0.0022, rr.integers(4, 7)))
                amp, wid, spread = wr.get("knuckle_m", 0.00005), 0.00026, 0.0048
            else:
                offs = np.sort(rr.uniform(-0.0022, 0.0014, rr.integers(2, 4)))
                amp, wid, spread = wr.get("knuckle_m", 0.00005) * 0.7, 0.00022, 0.004
            lines = line_field(al + bend + wav, list(offs), wid)
            brk = np.clip((fbm(Ph, 0.0025, 80 + si * 3 + k) - 0.3) * 3, 0, 1)
            fade = np.exp(-(side_off / spread) ** 2)
            crease = line_field(al + (fbm(Ph, 0.004, 90 + si) - 0.5) * 0.0008,
                                [0.0] if k == 2 else [-0.0012, 0.0012], 0.00035) * (k > 0)
            Hh -= near * (amp * lines * brk * fade * back
                          + wr.get("crease_m", 0.00008) * crease * palm) * band(0.0003, mpp[hs])
            kh = np.maximum(kh, near * back * fade * smooth_mask(np.abs(al), 0.002, 0.007) * (k > 0))
    Hw[hs] += Hh
    kn_col[hs] = kh
    rep["finger_segments"] = len(segs)

    # stubble
    st = det.get("stubble", {})
    down = -R[1] - st.get("back_lean", 0.35) * R[2]
    hd = down[None, :] - (Nt @ down)[:, None] * Nt
    hd /= np.maximum(np.linalg.norm(hd, axis=1), 1e-9)[:, None]
    dens = m_beard * np.clip(fbm(Pt, 0.01, 17) * 1.4 - 0.05, 0.35, 1) * st.get("density", 0.85)
    cov = np.zeros(n, np.float32)
    on = m_beard > 0.01
    if st.get("on", True) and on.any():
        cov[on] = stubble(Pt[on], Nt[on], hd[on], dens[on], st.get("cell_mm", 1.5) / 1000,
                          st.get("length_mm", 1.2) / 1000, st.get("width_mm", 0.09) / 1000, mpp[on])

    # scalp: under the cut the skin darkens towards the hair's roots and carries short hairs, so the gaps between
    # the hair cards never show bare skin; brows: hairs painted from MakeHuman's brow strip under the brow cards
    hz = opt.get("hair")
    sc = det.get("scalp", {})
    m_scalp = np.zeros(n)
    cov_s = np.zeros(n, np.float32)
    if hz is not None and sc.get("on", True):
        hp_ = (wh + wn) > 0.3
        m_scalp[hp_] = hair_region(q[hp_], lm, hz.get("region", {}))[0]
        on = m_scalp > 0.01
        dn = -R[1] - sc.get("back_lean", 0.6) * R[2]
        hs = dn[None, :] - (Nt[on] @ dn)[:, None] * Nt[on]
        hs /= np.maximum(np.linalg.norm(hs, axis=1), 1e-9)[:, None]
        cov_s[on] = stubble(Pt[on], Nt[on], hs, m_scalp[on] * sc.get("density", 0.9), sc.get("cell_mm", 0.55) / 1000,
                            sc.get("length_mm", 3.0) / 1000, sc.get("width_mm", 0.07) / 1000, mpp[on], seed=41)
        rep["scalp_texels"] = int(on.sum())
    bz = det.get("brows", {})
    m_brow = np.zeros(n)
    cov_b = np.zeros(n, np.float32)
    if lm.get("brow_pts") is not None and bz.get("on", True):
        from scipy.spatial import cKDTree
        bq, ba = lm["brow_pts"], lm["brow_a"]
        cand = np.flatnonzero(front & (np.abs(qy - lm["brow_y"]) < 0.03) & (ax < 0.08))
        if len(cand):
            kd = cKDTree(bq)
            dd, jj = kd.query(q[cand], k=8, distance_upper_bound=bz.get("reach_m", 0.0015))
            okb = np.isfinite(dd)
            aa = np.where(okb, ba[np.minimum(jj, len(ba) - 1)], 0).sum(1) / np.maximum(okb.sum(1), 1)
            m_brow[cand] = np.clip((aa - 0.08) / 0.45, 0, 1) * (okb.sum(1) > 0)
            m_brow[cand] = surface_smooth(Pt[cand], m_brow[cand][:, None], np.ones(len(cand), bool), 0.0008,
                                          bz.get("soften_m", 0.0016))[:, 0]
            m_brow[cand] = np.clip((m_brow[cand] - 0.12) / 0.5, 0, 1)
            strong = ba > 0.3
            bx = np.abs(bq[strong, 0]) if strong.any() else np.abs(bq[:, 0])
            x0, x1 = np.percentile(bx, 3), np.percentile(bx, 97)
            on = cand[(m_brow[cand] > 0.02) & bool(bz.get("strokes", False))]
            ss = np.clip((ax[on] - x0) / max(x1 - x0, 1e-6), 0, 1)
            dl = np.c_[np.sign(qx[on]) * (0.25 + 1.1 * ss), 1.0 - 1.35 * ss, 0.1 * np.ones_like(ss)] @ R
            dl -= (dl * Nt[on]).sum(1)[:, None] * Nt[on]
            dl /= np.maximum(np.linalg.norm(dl, axis=1), 1e-9)[:, None]
            cov_b[on] = stubble(Pt[on], Nt[on], dl, m_brow[on] * bz.get("density", 1.0), bz.get("cell_mm", 0.4) / 1000,
                                bz.get("length_mm", 6.0) / 1000, bz.get("width_mm", 0.075) / 1000, mpp[on], seed=43)
            rep["brow_texels"] = int(len(on))

    # micro relief between the pores (the skin is never flat at a fraction of a millimetre: fine bumps and a
    # coarser undulation), stronger on the exposed, weathered skin; 0 by default
    mc = det.get("micro", {})
    Hm = np.zeros(n)
    if mc.get("depth_mm", 0.0) > 0:
        fine_c, coarse_c = mc.get("fine_mm", 0.35) / 1000, mc.get("coarse_mm", 1.6) / 1000
        gain = 1 + np.clip(wh + wn + wd, 0, 1) * (mc.get("exposed_gain", 1.5) - 1)
        Hm = (mc["depth_mm"] / 1000) * gain * (
            (fbm(Pt, fine_c, 111, 2) - 0.5) * band(fine_c * 0.5, mpp)
            + mc.get("coarse_share", 0.6) * (fbm(Pt, coarse_c, 113, 3) - 0.5) * band(coarse_c * 0.5, mpp))
        Hm *= 1 - 0.7 * m_lips
        rep["micro_texels"] = int((np.abs(Hm) > 0).sum())

    # height -> normal map; cavity for the colour and roughness
    Hgt = np.nan_to_num(Hp + Hf + Hw + Hm - 0.00002 * cov - 0.00003 * (cov_s + cov_b))
    rep["height_nan_texels"] = int((~np.isfinite(Hp + Hf + Hw)).sum())
    img = np.zeros(size * size)
    img[pix] = Hgt
    full = np.zeros(size * size, bool)
    full[pix] = True
    _, (iy, ix) = distance_transform_edt(~full.reshape(size, size), return_indices=True)
    Himg = img.reshape(size, size)[iy, ix]
    Himg = gaussian_filter(Himg, det.get("blur_px", 0.6))
    su_img = np.zeros(size * size)
    sv_img = np.zeros(size * size)
    su_img[pix], sv_img[pix] = SU, SV
    su_img = su_img.reshape(size, size)[iy, ix]
    sv_img = sv_img.reshape(size, size)[iy, ix]
    dHdu = (np.roll(Himg, -1, 1) - np.roll(Himg, 1, 1)) * 0.5 * size
    dHdv = -(np.roll(Himg, -1, 0) - np.roll(Himg, 1, 0)) * 0.5 * size
    k = det.get("normal_strength", 1.0)
    sx, sy = k * dHdu / su_img, k * dHdv / sv_img
    nrm = np.dstack([-sx, -sy, np.ones_like(sx)])
    nrm /= np.linalg.norm(nrm, axis=2, keepdims=True)
    nimg = np.clip((nrm * 0.5 + 0.5) * 255 + 0.5, 0, 255).astype(np.uint8)
    del dHdu, dHdv, sx, sy, nrm
    img[:] = 0
    img[pix] = np.nan_to_num(Hf + Hw)
    Hw_img = gaussian_filter(img.reshape(size, size)[iy, ix], det.get("blur_px", 0.6))
    cav = (gaussian_filter(Hw_img, 2.0) - Hw_img).reshape(-1)[pix]
    del Hw_img
    cavity = np.clip(cav / 0.00003, 0, 1)

    # colour
    cz = det.get("colour", {})
    tint = lambda m_, c_: (1 - m_[:, None]) + m_[:, None] * np.asarray(c_)
    exposed_ = np.clip(wh + wn + wd, 0, 1)
    mott = fbm(Pt, 0.006, 31) - 0.5
    col *= (1 + cz.get("mottle", 0.10) * mott)[:, None] * np.array([1.0, 0.985, 0.98]) ** (mott[:, None] * 4)
    # fine uneven pigment (1-2 mm: melanin and blood not evenly spread), each channel a little apart; 0 by default
    if cz.get("fine_mottle", 0.0) > 0:
        fm = np.c_[fbm(Pt, 0.0018, 121), fbm(Pt, 0.0018, 123), fbm(Pt, 0.0018, 125)] - 0.5
        fm = 0.7 * fm.mean(1, keepdims=True) + 0.3 * fm
        col *= 1 + cz["fine_mottle"] * fm * (0.5 + 0.5 * exposed_)[:, None]
    ears = np.minimum(np.linalg.norm(q - lm["ear_l"], axis=1), np.linalg.norm(q - lm["ear_r"], axis=1))
    m_red = np.clip(m_nose * 0.8 + m_cheek * 0.6 + smooth_mask(ears, 0.015, 0.035) * 0.6 * face + kn_col * 0.5, 0, 1)
    col *= tint(m_red * cz.get("red", 0.6), (1.0, 0.86, 0.85))
    # the final look (all 0 by default, so older specs paint as before):
    exposed = np.clip(wh + wn + wd, 0, 1)
    # an outdoorsman's weathering: the face, neck and hands warmer and darker than the covered body; the ears' tops,
    # the nose's bridge and the cheekbones (faces turned up and forward) catch the most sun
    if cz.get("tan", 0.0) > 0:
        up_ = np.clip(Nt @ R[1] * 0.5 + 0.5, 0, 1)
        sunlit = np.clip(0.75 + 0.35 * up_ + 0.25 * m_nose + 0.2 * m_cheek, 0, 1.3)
        col *= tint(exposed * np.clip(cz["tan"] * sunlit, 0, 1), cz.get("tan_colour", (0.9, 0.8, 0.7)))
    # broad blotchy redness over the face (uneven blood under the skin)
    if cz.get("blotch", 0.0) > 0:
        bl = np.clip((fbm(Pt, 0.022, 71) - 0.42) * 3.5, 0, 1) * np.clip(fbm(Pt, 0.007, 73) * 1.4, 0, 1)
        col *= tint(bl * np.clip(wh + wn, 0, 1) * cz["blotch"], (1.0, 0.85, 0.84))
    # broken capillaries on the nose's wings and the cheeks: short wavy red threads
    if cz.get("capillaries", 0.0) > 0:
        th = np.abs(fbm(Pt, 0.004, 77) - 0.5)
        cap = np.clip(1 - th / 0.035, 0, 1) ** 2 * np.clip((fbm(Pt, 0.01, 79) - 0.5) * 4, 0, 1)
        col *= tint(cap * np.clip(m_nose + 0.7 * m_cheek, 0, 1) * cz["capillaries"], (1.0, 0.7, 0.72))
    # lips: deeper rose-brown than MakeHuman's pale red, darker at the line where they meet
    if cz.get("lips", 0.0) > 0:
        meet = smooth_mask(np.abs(qy - lm["mouth"][1]), 0.0, 0.0025) * m_lips
        col *= tint(m_lips * cz["lips"], cz.get("lips_colour", (0.86, 0.6, 0.58)))
        col *= tint(meet * 0.6, (0.55, 0.4, 0.4))
    # freckles, sun spots and a few moles on the exposed skin: spots in random 3D cells, seen where the surface passes
    lz_ = det.get("lids", {})
    if lz_.get("caruncle", 0.0) > 0:
        car_c = to_lin(np.asarray(lz_.get("caruncle_srgb", (205, 128, 124)), np.float64)[None])[0]
        ca_ = (m_car * lz_["caruncle"])[:, None]
        col = col * (1 - ca_) + car_c[None] * ca_
    if cz.get("spots", 0.0) > 0:
        for cell, rmin, rmax, keep, dark, seed in ((0.006, 0.00025, 0.0007, 0.55, (0.86, 0.76, 0.68), 81),
                                                   (0.02, 0.0006, 0.0013, 0.12, (0.6, 0.45, 0.38), 83)):
            g = np.floor(Pt / cell).astype(np.int64)
            rr = cell_rand(g, seed, 5)
            r_ = rmin + (rmax - rmin) * rr[:, 3]
            cen = (g + 0.2 + 0.6 * rr[:, :3]) * cell
            dd = np.linalg.norm(Pt - cen, axis=1)
            spot = np.clip((r_ - dd) / (0.4 * r_), 0, 1) * (rr[:, 4] < keep) * exposed
            col *= tint(spot * cz["spots"], dark)
    # veins on the backs of the hands: soft blue-green lines under the skin
    if cz.get("veins", 0.0) > 0:
        th = np.abs(fbm(Pt * np.array([1.0, 0.35, 1.0]), 0.03, 91) - 0.5)
        vn = np.clip(1 - th / 0.05, 0, 1) ** 1.5
        col *= tint(vn * np.clip(wd * 1.5 - 0.5, 0, 1) * cz["veins"], (0.88, 0.9, 0.98))
    # realism stage 1: the hands' sculpted veins and nails (hands.py, the same fields as the geometry) in colour
    hz_ = opt.get("hands")
    hx = None
    if hz_:
        import hands as hd_
        from body import bind_joints
        hx = hd_.features(Pt, Nt, bind_joints(ctx), hz_)
        hc = hz_.get("colour", {})
        col *= tint(hx["vein"] * hc.get("vein", 0.55), hc.get("vein_colour", (0.80, 0.85, 0.96)))
        col *= tint(hx["knuckle"] * hc.get("knuckle", 0.25), (0.96, 0.86, 0.84))
        bed = to_lin(np.asarray(hc.get("nail_bed_srgb", (214, 160, 150)), np.float64)[None])[0]
        lun_c = to_lin(np.asarray(hc.get("lunula_srgb", (232, 205, 196)), np.float64)[None])[0]
        tip_c = to_lin(np.asarray(hc.get("free_edge_srgb", (236, 228, 214)), np.float64)[None])[0]
        nl_ = hx["nail"][:, None] * hc.get("nail", 0.7)
        col = col * (1 - nl_) + bed[None] * nl_
        lu_ = (hx["lunula"] * hc.get("lunula", 0.35))[:, None]
        col = col * (1 - lu_) + lun_c[None] * lu_
        fe_ = (hx["free_edge"] * hc.get("free_edge", 0.5))[:, None]
        col = col * (1 - fe_) + tip_c[None] * fe_
        col *= tint(hx["cuticle"] * hc.get("cuticle", 0.5), (0.84, 0.68, 0.66))
        rep["hands"] = {"vein_texels": int((hx["vein"] > 0.5).sum()), "nail_texels": int((hx["nail"] > 0.5).sum())}
    for e in (lm["eye_l"], lm["eye_r"]):
        de_ = np.hypot((qx - e[0]) / 1.4, (qy - e[1] + lm["eye_radius"] * 0.9))
        col *= tint(smooth_mask(de_, 0.004, 0.012) * front * cz.get("under_eye", 0.5), (0.9, 0.85, 0.88))
    col *= tint(m_beard * cz.get("beard_shadow", 0.7), (0.78, 0.79, 0.85))
    col *= (1 - cz.get("pore_dark", 0.04) * Cp)[:, None] * (1 - cz.get("cavity_dark", 0.15) * cavity)[:, None]
    # calibration (stage 0 of the realism pass): the bare skin's median (face, neck, hands; lips and stubble left
    # out) brought to a measured fair-skin albedo in sRGB, per channel in linear light (spec colour.grade)
    gz = cz.get("grade")
    if gz:
        sel = (exposed > 0.5) & (m_lips < 0.2) & (m_beard < 0.3)
        if sel.sum() > 1000:
            med = np.median(col[sel], 0)
            gain = to_lin(np.asarray(gz["median_srgb"], np.float64)[None] * 255)[0] / np.maximum(med, 1e-6)
            col = col * gain[None]
            rep["grade"] = {"median_srgb_before": np.round(to_srgb8(med[None])[0] / 255, 3).tolist(),
                            "gain_linear": np.round(gain, 3).tolist()}
    hair = np.asarray(st.get("colour", (0.035, 0.026, 0.02)))
    col = col * (1 - cov[:, None]) + hair * cov[:, None]
    lin = lambda c_: (np.asarray(c_, np.float64) / 255) ** 2.2
    hcol = np.asarray((hz or {}).get("colour", (98, 76, 58)), np.float64)
    root = lin(hcol * sc.get("root_shade", 0.5))
    col = col * (1 - (m_scalp * sc.get("tint", 0.7))[:, None]) + root * (m_scalp * sc.get("tint", 0.7))[:, None]
    col = col * (1 - cov_s[:, None]) + lin(hcol * 0.85) * cov_s[:, None]
    bcol = lin(hcol * bz.get("shade", 0.6))
    col = col * (1 - (m_brow * bz.get("tint", 0.3))[:, None]) + bcol * (m_brow * bz.get("tint", 0.3))[:, None]
    col = col * (1 - cov_b[:, None]) + bcol * cov_b[:, None]

    # roughness
    rz = det.get("roughness", {})
    rough = np.full(n, rz.get("body", 0.55))
    rough += np.clip(wh + wn, 0, 1) * (rz.get("face", 0.5) - rough)
    rough += np.clip(wd, 0, 1) * (rz.get("hand", 0.5) - rough)
    tz = np.clip(m_fore * 0.8 + m_nose, 0, 1)
    rough += tz * (rz.get("t_zone", 0.4) - rough)
    if "cheek" in rz:
        rough += m_cheek * (1 - tz) * (rz["cheek"] - rough)
    rough += m_lips * (rz.get("lips", 0.33) - rough)
    rough += (0.5 * m_beard + 0.5 * cov) * (rz.get("stubble", 0.65) - rough)
    rough += np.clip(m_scalp + m_brow, 0, 1) * (rz.get("hair", 0.6) - rough)
    rough += rz.get("pore", 0.08) * Cp + rz.get("cavity", 0.08) * cavity
    # the highlight broken up: oilier and drier patches (2-6 mm) and the micro relief's crests a little glossier
    if rz.get("noise", 0.0) > 0:
        rough += rz["noise"] * 2 * (fbm(Pt, 0.004, 131) - 0.5)
    if rz.get("micro", 0.0) > 0 and mc.get("depth_mm", 0.0) > 0:
        rough -= rz["micro"] * np.clip(Hm / (mc["depth_mm"] / 1000 * 0.5), -1, 1)
    if hx is not None:
        rough += hx["nail"] * (rz.get("nail", 0.3) - rough)
    lz_ = det.get("lids", {})
    if "margin_roughness" in lz_:
        rough += np.clip(m_margin_lo + m_car, 0, 1) * (lz_["margin_roughness"] - rough)
    rough = np.clip(rough, 0.05, 1)

    def picture(vals):
        """Texel values into the picture, pushed out past the islands (nearest texel) for the mip levels."""
        out = np.zeros((size * size, vals.shape[1]), np.float32)
        out[pix] = vals
        return out.reshape(size, size, -1)[iy, ix]

    a8 = to_srgb8(picture(col))
    # thickness for the game's subsurface scattering (spec detail.thickness, 0 thick .. 1 thin, light passes): ears,
    # the nose's wings, the fingers and the lids glow through, the forehead and cheeks over bone barely; written
    # into the alpha of the metal-roughness picture (glTF readers ignore it)
    tk = det.get("thickness")
    mr = np.zeros((n, 4 if tk else 3))
    mr[:, 0] = 1 - 0.6 * cavity
    mr[:, 1] = rough
    if tk:
        th = np.full(n, tk.get("body", 0.2))
        for m_, v_ in ((np.clip(wh + wn, 0, 1), tk.get("head", 0.25)), (np.clip(wd, 0, 1), tk.get("hand", 0.4)),
                       (wf, tk.get("finger", 0.85)), (m_fore, tk.get("forehead", 0.1)), (m_cheek, tk.get("cheek", 0.25)),
                       (m_nose, tk.get("nose", 0.6)), (m_lips, tk.get("lips", 0.5)), (lids, tk.get("lids", 0.6)),
                       (smooth_mask(ears, 0.015, 0.035) * face, tk.get("ear", 1.0))):
            th += np.clip(m_, 0, 1) * (v_ - th)
        if hx is not None:
            th += hx["nail"] * (tk.get("nail", 0.3) - th)
        mr[:, 3] = np.clip(th, 0, 1)
        rep["thickness_mean_face_hand"] = [round(float(th[face].mean()), 3), round(float(th[wd > 0.5].mean()), 3)]
    mr8 = np.clip(picture(mr) * 255 + 0.5, 0, 255).astype(np.uint8)
    import io
    outs = []
    for nm, arr in (("Body_a.png", a8), ("Body_n.png", nimg), ("Body_mr.png", mr8)):
        Image.fromarray(arr).save(os.path.join(out_tex, nm))
        b = io.BytesIO()
        Image.fromarray(arr).save(b, format="PNG")
        outs.append(b.getvalue())
    # a picture of the masks, for checking
    dbg = np.zeros((n, 3))
    dbg[:, 0], dbg[:, 1], dbg[:, 2] = m_beard, np.clip(m_nose + m_cheek + m_fore + m_chin, 0, 1), m_lips
    Image.fromarray(np.clip(picture(dbg) * 255, 0, 255).astype(np.uint8)).resize((1024, 1024)).save(
        os.path.join(out_tex, "Body_masks.png"))
    rep.update({"pore_cover_mean_face": round(float(Cp[face].mean()), 3),
                "stubble_cover_mean_beard": round(float(cov[m_beard > 0.5].mean()), 3) if (m_beard > 0.5).any() else 0,
                "height_mm_p1_p99": [round(float(np.percentile(Hgt, 1) * 1000), 3),
                                     round(float(np.percentile(Hgt, 99) * 1000), 3)],
                "landmarks_local_mm": {k: np.round(np.asarray(v) * 1000, 1).tolist() for k, v in lm.items()
                                       if k not in ("R", "mid")}})
    return outs, rep

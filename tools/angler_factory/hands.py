"""Project Precision, realism stage 1: the hands' anatomy in the body's geometry (V0.3 skin, skin.py paints the same
features into the colour).

MakeHuman's hands are smooth mittens of ~3k triangles each (edges ~4 mm): no knuckles, tendons or veins, the nails
only painted. Here, in the bind pose (the modelled pose):

1. the hands' faces (hand and finger bones' weight) are subdivided linearly `levels` times (a face next to the region
   takes the new middle of the edge it shares into its own outline, so no T-junction opens) and the new surface is
   smoothed with Taubin's lambda/mu steps (no shrinking: the grip on the handle keeps its measure);
2. the surface is moved along its normal by a sculpted height field built from the hand's own joints:
   - the knuckles (the metacarpal heads at the fingers' first joints, the middle and end finger joints, the thumb's),
     bumps on the back of the hand and the fingers;
   - the extensor tendons from the wrist to each knuckle, ridges fading towards the wrist;
   - the dorsal veins: an arch across the back of the hand, a branch from each gap between the knuckles, two trunks to
     the wrist (thumb and little-finger side), wobbling;
   - the wrist's bones (the ulna's head on the little-finger side);
   - the nails: a plate a little proud of the finger with its fold at the root and the sides.
   Nothing on the palm (the grip's contact) and nothing within `wrist_fade` of the wrist (the cuff covers it).

`features(...)` gives the same fields at any points (skin.py bakes the veins' and the nails' colour from it).
All sizes in metres; the defaults are a working man's hands, the spec's "hands" block overrides them.
"""
import numpy as np
from scipy.spatial import cKDTree

FINGERS = ("index", "middle", "ring", "pinky")
DEFAULTS = {
    "levels": 2,
    "taubin": {"iterations": 16, "lambda": 0.5, "mu": -0.53},
    "wrist_fade_m": 0.022,           # nothing raised within this of the wrist joint (the cuff), full 15 mm further on
    "knuckle": {"mcp_mm": [1.9, 2.3, 2.0, 1.5], "mcp_radius_mm": 7.5, "pip_mm": 1.1, "pip_radius_mm": 5.0,
                "dip_mm": 0.6, "dip_radius_mm": 3.8, "thumb_mm": 1.4, "thumb_radius_mm": 6.0},
    "tendon": {"mm": 0.9, "width_mm": 2.2, "start": 0.25},
    "vein": {"mm": 1.3, "width_mm": 2.6, "wobble_mm": 2.5, "seed": 7},
    "ulna": {"mm": 1.6, "radius_mm": 6.0},
    "nail": {"mm": 0.35, "fold_mm": 0.25, "length": 0.62, "width": 0.78},
}


def merged(opt):
    out = {}
    for k, v in DEFAULTS.items():
        o = (opt or {}).get(k)
        out[k] = dict(v, **o) if isinstance(v, dict) and isinstance(o, dict) else (v if o is None else o)
    return out


# ---------------------------------------------------------------- the hand's frame from its joints

def hand_frame(jpos, side):
    """The hand's joints and its back's direction (unit, away from the palm) for side "r" or "l"."""
    j = lambda n: np.asarray(jpos[f"{n}_{side}"], np.float64)
    wrist = j("hand")
    mcp = {f: j(f"{f}_01") for f in FINGERS}
    pip = {f: j(f"{f}_02") for f in FINGERS}
    dip = {f: j(f"{f}_03") for f in FINGERS}
    th = [j("thumb_01"), j("thumb_02"), j("thumb_03")]
    across = mcp["index"] - mcp["pinky"]
    along = mcp["middle"] - wrist
    n = np.cross(across, along)
    n /= np.linalg.norm(n)
    # the thumb's base lies to the palm's side of the metacarpals' plane
    if np.dot(th[0] - wrist, n) > 0:
        n = -n
    # the fingertips: each end joint continued by the length of its last bone x 0.85
    tip = {f: dip[f] + (dip[f] - pip[f]) * 0.85 for f in FINGERS}
    tip["thumb"] = th[2] + (th[2] - th[1]) * 0.9
    return dict(wrist=wrist, mcp=mcp, pip=pip, dip=dip, thumb=th, tip=tip, back=n,
                along=along / np.linalg.norm(along), across=across / np.linalg.norm(across))


def _smooth(x, a, b):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def _seg_dist(P, a, b):
    """Distance of points to segment ab and the position along it (0..1)."""
    ab = b - a
    t = np.clip(((P - a) @ ab) / max(ab @ ab, 1e-12), 0, 1)
    return np.linalg.norm(P - (a + t[:, None] * ab), axis=1), t


def _poly_dist(P, pts):
    d = np.full(len(P), np.inf)
    s = np.zeros(len(P))
    L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(pts, axis=0), axis=1))]
    for k in range(len(pts) - 1):
        dk, tk = _seg_dist(P, pts[k], pts[k + 1])
        better = dk < d
        d[better] = dk[better]
        s[better] = (L[k] + tk[better] * (L[k + 1] - L[k])) / max(L[-1], 1e-9)
    return d, s


def _wobble(pts, amp, rng, normal):
    """A polyline resampled every 3 mm and bent sideways (in the hand's plane) by smooth noise."""
    seg = np.r_[0, np.cumsum(np.linalg.norm(np.diff(pts, axis=0), axis=1))]
    n = max(int(seg[-1] / 0.003), 2)
    s = np.linspace(0, seg[-1], n)
    q = np.stack([np.interp(s, seg, pts[:, c]) for c in range(3)], 1)
    d = np.gradient(q, axis=0)
    side = np.cross(d, normal)
    side /= np.maximum(np.linalg.norm(side, axis=1, keepdims=True), 1e-12)
    k = np.arange(n)
    ph = rng.uniform(0, 2 * np.pi, 3)
    w = (np.sin(k * 0.21 + ph[0]) * 0.6 + np.sin(k * 0.47 + ph[1]) * 0.3 + np.sin(k * 0.93 + ph[2]) * 0.1)
    w *= np.sin(np.pi * k / (n - 1))                                   # the ends stay where they were put
    return q + side * (w * amp)[:, None]


def vein_paths(fr, opt, side):
    """The dorsal veins as 3D polylines in the bind pose (the surface is found later)."""
    rng = np.random.default_rng(opt["seed"] + (0 if side == "r" else 101))
    w, mcp, back = fr["wrist"], fr["mcp"], fr["back"]
    lift = back * 0.012                                                # over the bones: the surface lies above
    k_names = list(FINGERS)
    # the arch: ~45 % of the way from the wrist to the knuckles, from the thumb's side to the little finger's
    arch = [w + (mcp[f] - w) * (0.5 + 0.06 * rng.standard_normal()) + lift for f in k_names]
    thumb_side = w + (fr["thumb"][0] - w) * 0.75 + lift
    pinky_side = w + (mcp["pinky"] - w) * 0.35 - fr["across"] * 0.012 + lift
    arch = np.array([thumb_side] + arch + [pinky_side])
    paths = [_wobble(arch, opt["wobble_mm"] / 1000, rng, back)]
    # a branch from each gap between the knuckles down to the arch
    for a, b in zip(k_names[:-1], k_names[1:]):
        gap = 0.5 * (mcp[a] + mcp[b]) - fr["along"] * 0.004 + lift
        to = w + (0.5 * (mcp[a] + mcp[b]) - w) * 0.52 + lift
        paths.append(_wobble(np.array([gap, 0.5 * (gap + to), to]), opt["wobble_mm"] / 1000 * 0.7, rng, back))
    # the two trunks to the wrist: the cephalic (thumb side), the basilic (little-finger side)
    paths.append(_wobble(np.array([thumb_side, w + (thumb_side - w) * 0.4 + lift * 0.5,
                                   w + fr["across"] * 0.012 - fr["along"] * 0.01 + lift * 0.5]),
                         opt["wobble_mm"] / 1000, rng, back))
    paths.append(_wobble(np.array([pinky_side, w + (pinky_side - w) * 0.4 + lift * 0.5,
                                   w - fr["across"] * 0.014 - fr["along"] * 0.01 + lift * 0.5]),
                         opt["wobble_mm"] / 1000, rng, back))
    return paths


# ---------------------------------------------------------------- the height field

def features(P, N, jpos, opt=None, sides=("r", "l")):
    """Height (m, along N) and masks at points P (n, 3) with normals N in the bind pose. Returns dict:
    height, vein (0..1 under a vein), nail (0..1 on the plate), lunula, free_edge (the nail's white tip), cuticle (the fold at the nail's root),
    knuckle (0..1 over a knuckle), back (the back of the hand and fingers, 0..1)."""
    o = merged(opt)
    P = np.asarray(P, np.float64)
    N = np.asarray(N, np.float64)
    n = len(P)
    out = {k: np.zeros(n) for k in ("height", "vein", "nail", "lunula", "free_edge", "cuticle", "knuckle", "back")}
    for side in sides:
        try:
            fr = hand_frame(jpos, side)
        except KeyError:
            continue
        w = fr["wrist"]
        # points of this hand: within reach of its joints
        span = np.linalg.norm(fr["mcp"]["middle"] - w)
        near = np.linalg.norm(P - (w + fr["along"] * span * 0.9), axis=1) < span * 2.0
        if not near.any():
            continue
        idx = np.flatnonzero(near)
        p, nn = P[idx], N[idx]
        facing = nn @ fr["back"]
        dors = _smooth(facing, 0.15, 0.55)                              # the back of the hand and fingers
        out["back"][idx] = np.maximum(out["back"][idx], dors)
        # away from the wrist (the cuff) along the hand's axis
        ax = (p - w) @ fr["along"]
        cuff = _smooth(ax, o["wrist_fade_m"], o["wrist_fade_m"] + 0.015)
        h = np.zeros(len(idx))
        kn = o["knuckle"]
        kmask = np.zeros(len(idx))
        for i, f in enumerate(FINGERS):
            for c, amp, rad in ((fr["mcp"][f], kn["mcp_mm"][i], kn["mcp_radius_mm"]),
                                (fr["pip"][f], kn["pip_mm"], kn["pip_radius_mm"]),
                                (fr["dip"][f], kn["dip_mm"], kn["dip_radius_mm"])):
                # the bump sits over the joint on the back: the joint's centre pushed out to the skin
                d = np.linalg.norm(p - c, axis=1)
                lat = np.linalg.norm((p - c) - np.outer((p - c) @ fr["back"], fr["back"]), axis=1)
                g = np.exp(-0.5 * (lat / (rad / 1000 * 0.55)) ** 2) * (d < rad / 1000 * 2.5)
                h += amp / 1000 * g * dors
                kmask = np.maximum(kmask, g * dors)
        for c in fr["thumb"][1:]:
            lat = np.linalg.norm((p - c) - np.outer((p - c) @ fr["back"], fr["back"]), axis=1)
            d = np.linalg.norm(p - c, axis=1)
            # the thumb's back is turned: its own facing (away from the palm's middle)
            g = np.exp(-0.5 * (lat / (kn["thumb_radius_mm"] / 1000 * 0.55)) ** 2) * (d < kn["thumb_radius_mm"] / 1000 * 2.5)
            tf = _smooth(nn @ (c - (w + fr["along"] * span * 0.5)) / max(np.linalg.norm(c - (w + fr["along"] * span * 0.5)), 1e-9), 0.2, 0.6)
            h += kn["thumb_mm"] / 1000 * g * np.maximum(tf, dors)
            kmask = np.maximum(kmask, g * np.maximum(tf, dors))
        out["knuckle"][idx] = np.maximum(out["knuckle"][idx], kmask)
        # the extensor tendons: wrist (converging) to each knuckle, strongest just behind the knuckle
        td = o["tendon"]
        for f in FINGERS:
            a = w + 0.35 * (fr["mcp"][f] - fr["mcp"]["middle"]) * 0.4
            b = fr["mcp"][f] - fr["along"] * 0.006
            d, t = _seg_dist(p, a, b)
            # distance across only (the line lies inside the hand): lateral distance in the hand's plane
            v = p - (a + t[:, None] * (b - a))
            lat = np.linalg.norm(v - np.outer(v @ fr["back"], fr["back"]), axis=1)
            prof = np.exp(-0.5 * (lat / (td["width_mm"] / 1000 * 0.5)) ** 2)
            along_w = _smooth(t, td["start"], td["start"] + 0.35) * (1 - _smooth(t, 0.9, 1.0))
            h += td["mm"] / 1000 * prof * along_w * dors
        # the veins
        vd = o["vein"]
        # the paths lie over the bones, the skin nearer or farther: the distance is measured in the hand's plane
        vm2 = np.zeros(len(idx))
        for path in vein_paths(fr, vd, side):
            q = path - np.outer((path - w) @ fr["back"], fr["back"])   # the path flattened onto the wrist's plane
            pp = p - np.outer((p - w) @ fr["back"], fr["back"])
            d, s = _poly_dist(pp, q)
            prof = np.exp(-0.5 * (d / (vd["width_mm"] / 1000 * 0.5)) ** 2) * _smooth(s, 0.0, 0.08) * (1 - _smooth(s, 0.92, 1.0))
            vm2 = np.maximum(vm2, prof)
        vm = vm2 * dors * cuff
        h += vd["mm"] / 1000 * vm
        out["vein"][idx] = np.maximum(out["vein"][idx], vm)
        # the ulna's head on the little finger's side of the wrist, on the back
        ul = o["ulna"]
        c = w - fr["across"] * span * 0.38 - fr["along"] * 0.006 + fr["back"] * 0.01
        lat = np.linalg.norm(p - c, axis=1)
        h += ul["mm"] / 1000 * np.exp(-0.5 * (lat / (ul["radius_mm"] / 1000)) ** 2) * _smooth(facing, -0.2, 0.3)
        # the nails. Each point belongs to the bone segment it lies nearest (every finger's metacarpal and three
        # phalanges, the thumb's three, the end ones run on well past the tip): only the points of a distal segment can
        # carry its nail (one hand-wide reach painted nails on the next finger's middle bone and on the palm side). The
        # tip is where that finger's own points end, the nail's side is where the surface faces away from the pad
        # (normals, not positions: the modelled fingers are curled).
        nl = o["nail"]
        segs, ends = [], {}
        for f in FINGERS:
            far = fr["dip"][f] + (fr["dip"][f] - fr["pip"][f]) * 1.6
            segs += [(w, fr["mcp"][f], None), (fr["mcp"][f], fr["pip"][f], None), (fr["pip"][f], fr["dip"][f], None),
                     (fr["dip"][f], far, f)]
        th3 = fr["thumb"]
        segs += [(w, th3[0], None), (th3[0], th3[1], None), (th3[1], th3[2], None),
                 (th3[2], th3[2] + (th3[2] - th3[1]) * 1.6, "thumb")]
        dist = np.empty((len(segs), len(idx)))
        for k, (s0, s1, _) in enumerate(segs):
            d = s1 - s0
            tt = np.clip((p - s0) @ d / max(d @ d, 1e-12), 0, 1)
            dist[k] = np.linalg.norm(p - s0 - tt[:, None] * d[None], axis=1)
        owner = dist.argmin(0)
        nmask, lun, cut, free = np.zeros(len(idx)), np.zeros(len(idx)), np.zeros(len(idx)), np.zeros(len(idx))
        for k, (base, far, f) in enumerate(segs):
            if f is None:
                continue
            mine = owner == k
            if mine.sum() < 8:
                continue
            ax_ = (far - base) / np.linalg.norm(far - base)
            along_ = (p - base) @ ax_
            ln = max(np.percentile(along_[mine], 99.5), 0.006)          # the finger's own end
            t = along_ / ln                                               # 0 at the joint, 1 at the tip
            r = p - base - np.outer(along_, ax_)
            # the nail's side: the hand's back square to this bone (the thumb's nail faces across the hand's back)
            bk = fr["back"] if f != "thumb" else fr["back"] * 0.45 - fr["across"] * 0.9
            bk = bk - ax_ * (bk @ ax_)
            bk /= np.linalg.norm(bk)
            up = r @ bk
            sideways = np.linalg.norm(r - np.outer(up, bk), axis=1)
            sel = mine & (t > 0.3) & (t < 0.85)
            rad = np.percentile(np.linalg.norm(r, axis=1)[sel], 60) if sel.sum() > 4 else 0.007
            fac = _smooth(nn @ bk, 0.2, 0.5) * mine                       # faces up, on this finger's end bone
            t0 = 1 - nl["length"]
            u = (t - t0) / (0.97 - t0)                                    # 0 at the fold, 1 at the free edge
            sw = sideways / (rad * nl["width"])
            plate = _smooth(u, 0.0, 0.06) * (1 - _smooth(u, 1.0, 1.08)) * (1 - _smooth(sw, 0.82, 1.0)) * fac * (up > 0)
            nmask = np.maximum(nmask, plate)
            free = np.maximum(free, plate * _smooth(u, 0.92, 1.0))
            lun = np.maximum(lun, plate * (1 - _smooth(np.hypot(u / 0.22, sw * 0.9), 0.85, 1.0)))
            fold = np.exp(-0.5 * ((u + 0.03) / 0.04) ** 2) * (1 - _smooth(sw, 0.9, 1.15)) * fac * (up > 0)
            cut = np.maximum(cut, fold)
        h += nl["mm"] / 1000 * nmask - nl["fold_mm"] / 1000 * cut * (1 - nmask)
        out["nail"][idx] = np.maximum(out["nail"][idx], nmask)
        out["lunula"][idx] = np.maximum(out["lunula"][idx], lun)
        out["cuticle"][idx] = np.maximum(out["cuticle"][idx], cut)
        out["free_edge"][idx] = np.maximum(out["free_edge"][idx], free)
        out["height"][idx] += h * cuff
    return out


# ---------------------------------------------------------------- the subdivided hands

def hand_weight(W, names):
    cols = [k for k, nm in enumerate(names) if nm.startswith(("hand_", "thumb_") + tuple(f + "_" for f in FINGERS))]
    return W[:, cols].sum(1)


def subdivide(P, faces, fuv, VT, W, sel):
    """One linear subdivision of the faces in sel (indices); faces next to them take the shared edges' new middles into
    their outlines. Returns P, faces, fuv, VT, W (new vertices: the edge's or face's mean)."""
    P0, T0 = np.asarray(P, np.float64), np.asarray(VT, np.float64)
    W0 = np.asarray(W, np.float64)[:len(P0)]
    nP, nT = len(P0), len(T0)
    mid_p, mid_t = {}, {}
    newP, newT, newW = [], [], []

    def mid(store, a, b, base, new, _):
        k = (min(a, b), max(a, b))
        if k not in store:
            store[k] = base + len(new)
            new.append((a, b))
        return store[k]
    sel = set(int(i) for i in sel)
    out_f, out_t = [], []
    centres = []
    for i, (f, t) in enumerate(zip(faces, fuv)):
        if i not in sel:
            continue
        n = len(f)
        mp = [mid(mid_p, f[k], f[(k + 1) % n], nP, newP, None) for k in range(n)]
        mt = [mid(mid_t, t[k], t[(k + 1) % n], nT, newT, None) for k in range(n)]
        c, ct = nP + len(newP), nT + len(newT)
        newP.append(tuple(f))
        newT.append(tuple(t))
        for k in range(n):
            out_f.append([f[k], mp[k], c, mp[k - 1]])
            out_t.append([t[k], mt[k], ct, mt[k - 1]])
    # the other faces, with the shared edges' middles in their outlines
    for i, (f, t) in enumerate(zip(faces, fuv)):
        if i in sel:
            continue
        nf, nt = [], []
        n = len(f)
        for k in range(n):
            nf.append(f[k])
            nt.append(t[k])
            key = (min(f[k], f[(k + 1) % n]), max(f[k], f[(k + 1) % n]))
            if key in mid_p:
                nf.append(mid_p[key])
                kt = (min(t[k], t[(k + 1) % n]), max(t[k], t[(k + 1) % n]))
                if kt in mid_t:
                    nt.append(mid_t[kt])
                else:                                                  # a UV seam: the middle of this side's UVs
                    mid_t[kt] = nT + len(newT)
                    newT.append(kt)
                    nt.append(mid_t[kt])
        out_f.append(nf)
        out_t.append(nt)
    Pn = np.array([P0[list(s)].mean(0) for s in newP]) if newP else np.zeros((0, 3))
    Tn = np.array([T0[list(s)].mean(0) for s in newT]) if newT else np.zeros((0, 2))
    Wn = np.array([W0[list(s)].mean(0) for s in newP]) if newP else np.zeros((0, W0.shape[1]))
    return np.vstack([P0, Pn]), out_f, out_t, np.vstack([T0, Tn]), np.vstack([W0, Wn])


def vertex_normals(P, faces):
    N = np.zeros_like(P)
    for f in faces:
        for a in range(1, len(f) - 1):
            i, j, k = f[0], f[a], f[a + 1]
            fn = np.cross(P[j] - P[i], P[k] - P[i])
            N[i] += fn
            N[j] += fn
            N[k] += fn
    return N / np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-12)


def taubin(P, faces, movable, iterations, lam, mu):
    """Taubin's smoothing over the welded surface, only the movable vertices move."""
    nb = [set() for _ in range(len(P))]
    for f in faces:
        for k in range(len(f)):
            a, b = f[k], f[(k + 1) % len(f)]
            nb[a].add(b)
            nb[b].add(a)
    idx = np.flatnonzero(movable)
    lists = [np.fromiter(nb[i], np.int64) for i in idx]
    P = P.copy()
    for _ in range(iterations):
        for f_ in (lam, mu):
            avg = np.array([P[l].mean(0) if len(l) else P[i] for i, l in zip(idx, lists)])
            P[idx] += f_ * (avg - P[idx])
    return P


def sculpt(P, faces, fuv, VT, W, names, jpos, keep, opt=None):
    """The body's hands subdivided and sculpted (module docstring). P, faces, fuv, VT, W like outfit's body (faces
    index P and W, fuv index VT); keep: the body's kept faces. Returns P, faces, fuv, VT, W, keep and a report."""
    o = merged(opt)
    P = np.asarray(P, np.float64)
    hw = hand_weight(np.asarray(W, np.float64), names)
    keep = list(keep)
    faces = [list(f) for f in faces]
    fuv = [list(t) for t in fuv]
    rep = {"vertices_before": int(len(P))}
    region_v = hw > 0.35
    for lev in range(o["levels"]):
        sel = [i for i in keep if region_v[faces[i]].all()]
        if not sel:
            break
        nP = len(P)
        P, nf, nt, VT, W = subdivide(P, [faces[i] for i in keep], [fuv[i] for i in keep], VT, W,
                                     [k for k, i in enumerate(keep) if i in set(sel)])
        faces, fuv = nf, nt
        keep = list(range(len(faces)))
        hw = hand_weight(W, names)
        region_v = hw > 0.35
        rep[f"level{lev + 1}_faces"] = len(sel)
    # smooth the hands' vertices (not their region's rim: it stays on the old surface)
    rim = np.zeros(len(P), bool)
    for f in faces:
        inside = region_v[f]
        if inside.any() and not inside.all():
            rim[f] = True
    tb = o["taubin"]
    P = taubin(P, faces, region_v & ~rim, tb["iterations"], tb["lambda"], tb["mu"])
    N = vertex_normals(P, faces)
    fx = features(P, N, jpos, o)
    fade = _smooth(hw, 0.35, 0.6)
    P = P + N * (fx["height"] * fade)[:, None]
    rep.update(vertices_after=int(len(P)), faces_after=len(faces),
               height_mm_max=round(float((fx["height"] * fade).max() * 1000), 2),
               vein_vertices=int((fx["vein"] > 0.5).sum()), nail_vertices=int((fx["nail"] > 0.5).sum()))
    return P, faces, fuv, VT, W, keep, rep

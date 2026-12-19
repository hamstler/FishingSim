"""Hook baits (runs inside Blender): earthworms, maggots, corn, boilies on a hair, bread flake, a live fish.

Every builder takes the bait's spec block and the HookData of the hook it sits on, and returns
    {"objects": [...], "points": {name: mm}, "notes": [...]}
Bodies are numpy grids (bait_common.Surface) with UVs (u round, v = mm / 100 along), a colour attribute "Col" (linear)
that carries the bait's own colouring (also exported to the game) and a second UV set "Motion":
    Motion.x = arc length from where the bait is held on the hook (mm / 100), Motion.y = freedom 0..1
(0 = held by the wire, 1 = free to swing). The game's vertex shader bends only free parts (BAIT_GENERATOR_SPEC.md).

Dimensions of the animals and grains are estimates (S) from typical specimens, never measured products.
"""
import math
import random

import bmesh
import bpy
import numpy as np
from mathutils import Vector, noise

from . import bait_common as bc
from .geo import MM, TAU

# ---------------------------------------------------------------- worms


def worm_radius_profile(sn, w):
    """Envelope of an earthworm (0 = head, 1 = tail) as a fraction of the maximum radius."""
    head = w.get("head_len", 0.07)
    tail = w.get("tail_len", 0.16)
    if sn < head:
        # prostomium: a blunt rounded cone
        q = sn / head
        e = 0.42 + 0.58 * bc.smoothstep(0.0, 1.0, q) ** 0.7
    elif sn < 0.38:
        e = 0.97 + 0.03 * bc.smoothstep(head, 0.3, sn)
    elif sn < 1.0 - tail:
        e = 1.0 - 0.12 * bc.smoothstep(0.38, 1.0 - tail, sn)
    else:
        q = (sn - (1.0 - tail)) / tail
        e = 0.88 - 0.36 * q ** 1.4
    return e


def worm_segments(L, w):
    """Positions (mm from the head) of the intersegmental furrows: anterior segments shorter (they are contracted
    rings in a living worm), posterior a little longer."""
    n = w["segments"]
    xs = np.linspace(0, 1, n + 1)
    warp = xs + w.get("segment_warp", 0.18) * xs * (1 - xs)       # > 0: short at the head
    warp = (warp - warp[0]) / (warp[-1] - warp[0])
    return warp * L


def worm_body(path, w, seed, held_s=0.0, free_from=None):
    """Earthworm along the polyline path (mm, head first). Returns a Surface with colours and motion UVs."""
    L = bc.length(path)
    P, _ = bc.resample(path, w.get("ring_step", 0.18))
    S = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))])
    R = w["diameter_mm"] / 2
    furrows = worm_segments(L, w)
    c0, c1 = w["clitellum_segments"]
    cl_a, cl_b = furrows[c0], furrows[min(c1, len(furrows) - 1)]
    groove_w = w.get("furrow_width", 0.16)        # of a segment
    groove_d = w.get("furrow_depth", 0.055)
    flat_tail = w.get("tail_flatten", 0.35)
    rnd = random.Random(seed)
    jitter = [1 + rnd.uniform(-0.02, 0.02) for _ in range(len(furrows))]

    def seg_phase(s):
        k = int(np.searchsorted(furrows, s)) - 1
        k = min(max(k, 0), len(furrows) - 2)
        a, b = furrows[k], furrows[k + 1]
        return k, (s - a) / max(1e-6, b - a)

    def groove(s):
        k, ph = seg_phase(s)
        d = min(ph, 1 - ph)
        g = math.exp(-(d / groove_w) ** 2)
        return g, k

    def clit(s):
        return bc.smoothstep(cl_a - 1.2, cl_a + 0.8, s) * (1 - bc.smoothstep(cl_b - 0.8, cl_b + 1.2, s))

    def radius(i, s, th):
        sn = s / L
        e = worm_radius_profile(sn, w)
        g, k = groove(s)
        c = clit(s)
        r = R * e * jitter[k] * (1 + w.get("clitellum_swell", 0.12) * c)
        r *= 1 - groove_d * g * (1 - 0.85 * c)
        # ventral side flatter (the worm crawls on it), the tail flattened dorsoventrally into a paddle
        ft = bc.smoothstep(0.78, 1.0, sn) * flat_tail
        rn = r * (1 - 0.3 * ft)                 # dorsoventral (N = dorsal)
        rb = r * (1 + 0.22 * ft)                # lateral
        if math.cos(th) < 0:
            rn *= 0.9                           # ventral half
        return rn, rb

    # the head and the tail close in round caps: shorten the ends so the poles sit on the axis
    surf = bc.tube_surface(P, radius, w.get("around", 28), up=w.get("dorsal_up", (0, 0, 1)))
    T = surf.T
    surf.pole_a = P[0] - T[0] * R * 0.38
    surf.pole_b = P[-1] + T[-1] * R * 0.2
    # colours
    dors = np.array(bc.srgb(w["colour_dorsal"]))
    vent = np.array(bc.srgb(w["colour_ventral"]))
    post = np.array(bc.srgb(w.get("colour_posterior", w["colour_dorsal"])))
    clc = np.array(bc.srgb(w["colour_clitellum"]))
    fur = np.array(bc.srgb(w.get("colour_furrow", w["colour_dorsal"])))
    n, k = surf.n, surf.k
    col = np.ones((n, k, 4))
    uv2 = np.zeros((n, k + 1, 2))
    for i in range(n):
        s = S[i]
        sn = s / L
        g, _ = groove(s)
        c = clit(s)
        top = dors * (1 - bc.smoothstep(0.35, 0.95, sn)) + post * bc.smoothstep(0.35, 0.95, sn)
        for j in range(k):
            th = surf.theta[j]
            dorsal = 0.5 + 0.5 * math.cos(th)          # 1 on the back
            m = bc.smoothstep(0.15, 0.85, dorsal)
            base = vent * (1 - m) + top * m
            # dorsal vessel: a darker line along the back's midline
            base = base * (1 - 0.22 * math.exp(-((1 - dorsal) / 0.04) ** 2))
            base = base * (1 - c) + clc * c
            base = base * (1 - 0.55 * g * (1 - c)) + fur * 0.55 * g * (1 - c)
            # the pale head tip and tail tip (thinner skin)
            tipf = max(1 - sn / 0.025, 0, (sn - 0.985) / 0.015)
            base = base * (1 - 0.3 * tipf) + vent * 0.3 * tipf
            col[i, j, :3] = base
        free = 1.0 if free_from is None else bc.smoothstep(free_from, free_from + 6.0, s)
        uv2[i, :, 0] = abs(s - held_s) / 100.0
        uv2[i, :, 1] = free
    surf.col = col
    surf.col_a = (*vent * 0.9, 1)
    surf.col_b = (*vent, 1)
    surf.uv2 = uv2
    surf.uv2_a = (abs(0 - held_s) / 100, uv2[0, 0, 1])
    surf.uv2_b = (abs(S[-1] - held_s) / 100, uv2[-1, 0, 1])
    surf.length = L
    return surf


def hang(start, direction, length_mm, shape, seed, step=0.25):
    """A free body hanging from `start` leaving along `direction`: a smooth curve whose direction eases towards
    gravity (-Z) with seeded lateral curls. shape: {"sag": how fast it turns down (1/mm), "curl": lateral curvature
    amplitude (1/mm), "curl_len": mm per curl, "plane": a unit vector the curls favour}."""
    rnd = random.Random(seed)
    p = np.asarray(start, float)
    d = np.asarray(direction, float)
    d /= np.linalg.norm(d)
    out = [p.copy()]
    g = np.array([0.0, 0.0, -1.0])
    plane = np.asarray(shape.get("plane", (0, 1, 0)), float)
    ph1, ph2, ph3 = rnd.uniform(0, TAU), rnd.uniform(0, TAU), rnd.uniform(0, TAU)
    cl = shape.get("curl_len", 22.0)
    s = 0.0
    while s < length_mm:
        # turn towards gravity
        k_sag = shape.get("sag", 0.06) * (1.0 - max(0.0, d @ g))
        side = g - d * (d @ g)
        if np.linalg.norm(side) > 1e-6:
            side /= np.linalg.norm(side)
        curl_dir = plane - d * (d @ plane)
        if np.linalg.norm(curl_dir) > 1e-6:
            curl_dir /= np.linalg.norm(curl_dir)
        # curls of irregular length and strength (a live worm never hangs as a regular spring)
        amp = 0.55 + 0.45 * math.sin(TAU * s / (2.7 * cl) + ph3)
        k_curl = shape.get("curl", 0.05) * amp * (math.sin(TAU * s / cl + ph1 + 0.8 * math.sin(TAU * s / (1.9 * cl)))
                                                  + 0.45 * math.sin(TAU * s / (0.43 * cl) + ph2))
        # the tail end curls more (it lifts and coils)
        k_curl += shape.get("tail_coil", 0.0) * bc.smoothstep(0.8 * length_mm, length_mm, s)
        d = d + (side * k_sag + curl_dir * k_curl) * step
        d /= np.linalg.norm(d)
        p = p + d * step
        out.append(p.copy())
        s += step
    return np.array(out)


def _worm_path(spec, hook):
    """The worm's centreline for its rig (mm, head first), where it is held (arc length), where it hangs free from,
    the hold point and notes."""
    w = spec["worm"]
    rig = spec.get("rig", "threaded")
    seed = spec.get("seed", 1)
    L = w["length_mm"]
    R = w["diameter_mm"] / 2
    notes = []
    if rig == "threaded":
        # from just under the eye down the shank, round the bend and up the point until the exit
        s_head = hook.s_shank_top + spec.get("head_below_eye_mm", 1.2)
        s_exit = hook.s_of_fraction(spec.get("exit_on_point", 0.35), "bend_end", "tip")
        on = []
        s = s_head
        while s < s_exit:
            on.append(hook.at(s)[0])
            s += 0.2
        p_exit, t_exit = hook.at(s_exit)
        used = bc.length(on)
        # leave the wire sideways out of the gape (+X) and droop: the point comes out through the worm's top
        ox = spec.get("exit_dir", [1.0, 0.0, -0.7])
        out_dir = t_exit * spec.get("exit_follow", 0.25) + np.asarray(ox, float)
        free = hang(p_exit, out_dir, L - used, spec.get("hang", {}), seed)
        path = np.vstack([on, free[1:]])
        # smooth the kink where the body leaves the wire (the worm's own stiffness)
        path = smooth_join(path, len(on), 8)
        hs, ff = 0.0, used
        notes.append("threaded: %.1f mm on the wire (shank and bend), %.1f mm hanging" % (used, L - used))
        held = p_exit
    elif rig == "head_twice":
        # two stitches through the head end: the worm crosses the wire twice within its first 12 mm
        s1 = hook.s_of_fraction(0.55, "bend_start", "bend_end")
        s2 = hook.s_of_fraction(0.25, "bend_end", "tip")
        p1, t1 = hook.at(s1)
        p2, t2 = hook.at(s2)
        y = np.array([0.0, 1.0, 0.0])
        ctrl = [p1 - y * 3.0 + np.array([0, 0, 0.8]), p1, p1 + y * 2.5 + np.array([0.5, 0, 1.2]),
                p2 + y * 2.6 - np.array([0.4, 0, 0.3]), p2, p2 - y * 3.0 - np.array([-1.0, 0, 1.5])]
        head = bc.catmull(ctrl, 10)
        used = bc.length(head)
        d_end = head[-1] - head[-2]
        free = hang(head[-1], d_end, L - used, spec.get("hang", {}), seed)
        path = np.vstack([head, free[1:]])
        hs, ff = 0.0, used
        held = p2
        notes.append("hooked twice through the first %.0f mm" % used)
    elif rig == "head_once":
        # one stitch through the head end (bloodworm, small worms): the worm crosses the wire, the rest hangs
        s1 = hook.s_of_fraction(spec.get("at", 0.5), spec.get("from", "bend_start"), spec.get("to", "bend_end"))
        p1, t1 = hook.at(s1)
        yaw = math.radians(spec.get("yaw_deg", 0.0))
        y = np.array([math.sin(yaw), math.cos(yaw), 0.0])
        y -= t1 * (y @ t1)
        y /= np.linalg.norm(y)
        hm = spec.get("head_mm", 1.2)
        ctrl = [p1 - y * hm, p1, p1 + y * hm * 1.2 + np.array([0, 0, -0.3 * hm])]
        head = bc.catmull(ctrl, 10)
        used = bc.length(head)
        free = hang(head[-1], head[-1] - head[-2], L - used, spec.get("hang", {}), seed)
        path = np.vstack([head, free[1:]])
        hs, ff = hm, used
        held = p1
        notes.append("hooked once through the head end (%.1f mm from the tip)" % hm)
    else:  # once, through the middle (or at "body_at" of its length)
        s1 = hook.s_of_fraction(spec.get("at", 0.5), spec.get("from", "bend_start"), spec.get("to", "bend_end"))
        p1, t1 = hook.at(s1)
        yaw = math.radians(spec.get("yaw_deg", 0.0))
        y = np.array([math.sin(yaw), math.cos(yaw), 0.0])
        y -= t1 * (y @ t1)
        y /= np.linalg.norm(y)
        half = L * spec.get("body_at", 0.5)
        a = hang(p1, -y + np.array([0, 0, -0.15]), half, spec.get("hang", {}), seed)
        b = hang(p1, y + np.array([0, 0, -0.15]), L - half, spec.get("hang", {}), seed + 7)
        path = np.vstack([a[::-1], b[1:]])
        hs, ff = half, None
        held = p1
        notes.append("hooked once at %.0f %% of its length" % (100 * spec.get("body_at", 0.5)))
    return {"path": path, "held_s": hs, "free_from": ff, "held": held, "notes": notes}


def _relax_bunch(entries, w, passes=80, press=0.12):
    """Worms of a bunch hang from nearby stitches and, built one by one, passed through each other. Their centrelines
    are relaxed like ropes: points of two worms closer than their summed radii (less `press` of a radius, so they
    still press a little and the contact flattening below has something to do) are pushed apart, each worm keeps its
    point spacing (its length) and a little smoothness; the stitch (2.5 radii round the hold) stays where the wire
    holds it. Returns the deepest centreline overlap before and after (mm)."""
    R = w["diameter_mm"] / 2
    P = [np.array(e["path"], float) for e in entries]
    radii, fixed, rest = [], [], []
    for e, p in zip(entries, P):
        S = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))])
        L = S[-1]
        radii.append(np.array([R * worm_radius_profile(si / L, w) for si in S]))
        fixed.append(np.abs(S - e["held_s"]) < 2.5 * R)
        rest.append(np.linalg.norm(np.diff(p, axis=0), axis=1))

    def worst():
        m = 0.0
        for a in range(len(P)):
            for b in range(a + 1, len(P)):
                d = np.linalg.norm(P[a][:, None] - P[b][None], axis=2)
                m = max(m, float(np.max(radii[a][:, None] + radii[b][None] - d)))
        return max(0.0, m)
    before = worst()
    for _ in range(passes):
        for a in range(len(P)):
            for b in range(a + 1, len(P)):
                dv = P[a][:, None] - P[b][None]
                d = np.linalg.norm(dv, axis=2)
                want = (radii[a][:, None] + radii[b][None]) * (1 - press)
                over = np.maximum(want - d, 0.0)
                if not over.any():
                    continue
                n = dv / np.maximum(d, 1e-6)[..., None]
                push = n * (over * 0.5)[..., None]
                pa = push.sum(axis=1)
                pb = -push.sum(axis=0)
                P[a][~fixed[a]] += pa[~fixed[a]] * 0.5
                P[b][~fixed[b]] += pb[~fixed[b]] * 0.5
        for k, p in enumerate(P):
            # keep the spacing (the worm does not stretch), then a light smoothing of the free part
            for _ in range(3):
                for i in range(len(p) - 1):
                    seg = p[i + 1] - p[i]
                    ln = max(np.linalg.norm(seg), 1e-9)
                    corr = seg * (1 - rest[k][i] / ln) * 0.5
                    if not fixed[k][i]:
                        p[i] += corr
                    if not fixed[k][i + 1]:
                        p[i + 1] -= corr
            sm = p.copy()
            sm[1:-1] = p[1:-1] * 0.8 + (p[:-2] + p[2:]) * 0.1
            free = ~fixed[k]
            free[0] = free[-1] = False
            p[free] = sm[free]
    for e, p in zip(entries, P):
        e["path"] = p
    return before, worst()


def worm_on_hook(spec, hook, coll, mats):
    """rig "threaded": the worm pushed up the shank from the bend, head under the eye, the point out through its side
    and the rest hanging; "head_twice": hooked twice through the head end, the body free; "once": hooked once through
    its middle (both halves hanging). A "bunch" of worms is relaxed apart and pressed into soft contact."""
    if spec.get("bunch"):
        subs, entries = [], []
        for k, entry in enumerate(spec["bunch"]):
            sub = dict(spec)
            sub.pop("bunch")
            sub["worm"] = {**spec["worm"], **entry.get("worm", {})}
            sub.update({kk: v for kk, v in entry.items() if kk != "worm"})
            sub["name_suffix"] = str(k)
            subs.append(sub)
            entries.append(_worm_path(sub, hook))
        w = spec["worm"]
        before, after_relax = _relax_bunch(entries, w, passes=spec.get("relax_passes", 80))
        surfs = [worm_body(e["path"], sub["worm"], sub.get("seed", 1), held_s=e["held_s"], free_from=e["free_from"])
                 for e, sub in zip(entries, subs)]
        cls = []
        for sf in surfs:
            cl = sf.V.mean(axis=1)
            cls.append(np.hstack([cl, np.linalg.norm(sf.V - cl[:, None, :], axis=2).mean(axis=1)[:, None]]))
        squashed = _squash(surfs, cls) if spec.get("squash", True) else 0
        left = _overlap_vertices(surfs, cls)
        objs, notes = [], []
        for k, (sf, e, sub) in enumerate(zip(surfs, entries, subs)):
            objs.append(bc.to_object(spec["id"] + "_Worm" + sub["name_suffix"], sf.to_bmesh(), coll, (mats["worm"],)))
            notes += ["worm %d: %s" % (k, n) for n in e["notes"]]
        notes.append("bunch contact: centrelines %.2f mm into each other before, %.2f mm after relaxing (pressed "
                     "%.0f %% of a radius on purpose); %d vertices flattened onto contact planes, %.3f mm left after"
                     % (before, after_relax, 100 * 0.12, squashed, left))
        return {"objects": objs, "points": {"BaitHeld": entries[0]["held"]}, "notes": notes,
                "qa_overlap_mm": left}
    e = _worm_path(spec, hook)
    w = spec["worm"]
    surf = worm_body(e["path"], w, spec.get("seed", 1), held_s=e["held_s"], free_from=e["free_from"])
    held, notes = e["held"], e["notes"]
    bm = surf.to_bmesh()
    ob = bc.to_object(spec["id"] + "_Worm" + spec.get("name_suffix", ""), bm, coll, (mats["worm"],))
    objs = [ob]
    if spec.get("bloodworm"):
        from . import bait_more                       # (bait_more does not import this module)
        for name, part, mat in bait_more.bloodworm_parts(spec, surf, held, mats):
            objs.append(bait_more.emit(spec, name, part, coll, mat))
        notes.append("bloodworm: head capsule, prolegs with claws, anal and ventral tubules, procerci with setae")
    return {"objects": objs, "points": {"BaitHeld": held}, "notes": notes, "length_mm": surf.length}


def smooth_join(P, i0, n):
    """Laplacian smoothing of the points around index i0 (keeps the ends of the window)."""
    P = P.copy()
    a, b = max(1, i0 - n), min(len(P) - 2, i0 + n)
    for _ in range(12):
        Q = P.copy()
        Q[a:b + 1] = 0.25 * P[a - 1:b] + 0.5 * P[a:b + 1] + 0.25 * P[a + 1:b + 2]
        P = Q
    return P


# ---------------------------------------------------------------- maggots

def maggot_body(m, seed):
    """A blowfly larva (Calliphora) in its own frame: head at the origin, the body along +A (local +Z), curled
    ventrally (to -Y local). Pointed head, widest in the hind third, truncated rear with a flat end face."""
    rnd = random.Random(seed)
    L = m["length_mm"] * (1 + rnd.uniform(-0.06, 0.06))
    R = m["diameter_mm"] / 2 * (1 + rnd.uniform(-0.05, 0.05))
    curl = m.get("curl", 0.012) * (1 + rnd.uniform(-0.4, 0.4))       # 1/mm, towards the belly
    nseg = m.get("segments", 12)
    step = 0.12
    n = int(L / step) + 1
    s = np.linspace(0, L, n)
    # curled centreline in the local YZ plane
    ang = curl * s
    P = np.zeros((n, 3))
    for i in range(1, n):
        a = 0.5 * (ang[i] + ang[i - 1])
        P[i] = P[i - 1] + np.array([0.0, -math.sin(a), math.cos(a)]) * (s[i] - s[i - 1])
    end_r = m.get("end_round", 0.32)       # the rim's rounding, of R

    def env(sn):
        if sn < 0.62:
            q = min(1.0, sn / 0.42)
            e = 0.28 + 0.72 * (1 - (1 - q) ** 2.2)
            e *= 0.94 + 0.06 * bc.smoothstep(0.42, 0.62, sn)
            if sn < 0.03:                         # the head's tip rounds off (mouth segment)
                e *= 0.55 + 0.45 * math.sqrt(max(0.0, 1 - ((0.03 - sn) / 0.03) ** 2))
        else:
            e = 1.0 - 0.06 * bc.smoothstep(0.6, 0.97, sn)
        return e

    def radius(i, si, th):
        sn = si / L
        e = env(sn)
        # truncated rear: the last end_r R round off into the flat end face
        rim = L - end_r * R
        if si > rim:
            q = (si - rim) / (end_r * R)
            e *= (1 - end_r) + end_r * math.sqrt(max(0.0, 1 - q * q))
        # 11 intersegmental creases
        ph = (sn * nseg) % 1.0
        dd = min(ph, 1 - ph)
        g = math.exp(-(dd / 0.07) ** 2) * bc.smoothstep(0.08, 0.2, sn)
        r = R * e * (1 - 0.035 * g)
        rn = r * 0.93      # a little flatter dorsoventrally
        return rn, r
    surf = bc.tube_surface(P, radius, m.get("around", 32), up=(0, 1, 0))
    surf.pole_a = P[0] - surf.T[0] * R * 0.1
    # the flat end face: a fan towards the axis is the pole, set back in a shallow dish
    surf.pole_b = P[-1] - surf.T[-1] * 0.06
    body = np.array(bc.srgb(m["colour"]))
    gut = np.array(bc.srgb(m.get("colour_gut", (0.42, 0.33, 0.25))))
    tipc = np.array(bc.srgb((0.1, 0.08, 0.07)))
    col = np.ones((surf.n, surf.k, 4))
    for i in range(surf.n):
        sn = s[i] / L
        for j in range(surf.k):
            th = surf.theta[j]
            dorsal = 0.5 + 0.5 * math.cos(th)
            c = body.copy()
            # food in the gut shows through on the back of the hind half
            gf = bc.smoothstep(0.45, 0.62, sn) * (1 - bc.smoothstep(0.85, 0.95, sn)) * bc.smoothstep(0.55, 0.95, dorsal)
            c = c * (1 - 0.35 * gf) + gut * 0.35 * gf
            # mouth hooks (the black cephaloskeleton) under the skin at the tip
            hf = 1 - bc.smoothstep(0.0, 0.06, sn)
            c = c * (1 - 0.75 * hf) + tipc * 0.75 * hf
            col[i, j, :3] = c
    surf.col = col
    surf.col_a = (*tipc, 1)
    surf.col_b = (*body * 0.92, 1)
    surf.length, surf.R = L, R
    return surf, P


def _place_maggot(m, hook, pl, seed, k, rnd_roll):
    """One maggot body placed on the wire. Returns (surf, centreline with radius (n, 4), spiracle placements)."""
    surf, P = maggot_body(m, seed * 31 + k)
    R = surf.R
    s_hook = hook.s_of_fraction(pl["at"], pl.get("from", "bend_start"), pl.get("to", "bend_end"))
    p, t = hook.at(s_hook)
    # local frame: A = body axis away from the wire (tail -> head), the wire runs across the end segment
    down = np.array([0.0, 0.0, -1.0])
    a0 = down - t * (down @ t)
    a0 /= np.linalg.norm(a0)
    a1 = np.cross(t, a0)
    psi = math.radians(pl["swing_deg"])
    A = a0 * math.cos(psi) + a1 * math.sin(psi)
    A /= np.linalg.norm(A)
    roll = math.radians(pl.get("roll_deg", 0.0) + rnd_roll)
    X = t * math.cos(roll) + np.cross(A, t) * math.sin(roll)
    X -= A * (X @ A)
    X /= np.linalg.norm(X)
    # local +Z runs head -> tail, so local +Z goes to -A (the head hangs away from the wire); right-handed
    Z2 = -A
    Y2 = np.cross(Z2, X)
    M = np.stack([X, Y2, Z2], axis=1)
    # the wire goes through the rim of the end segment (the skin flap), edge_offset R off the axis: the body lies
    # beside the wire, on the side the roll turns it to
    tail_local = P[-1] - surf.T[-1] * m.get("end_skin_mm", 0.75) + np.array(
        [0.0, R * pl.get("edge_offset", m.get("edge_offset", 0.25)), 0.0])
    surf.V = (surf.V - tail_local) @ M.T + p
    surf.pole_a = (surf.pole_a - tail_local) @ M.T + p
    surf.pole_b = (surf.pole_b - tail_local) @ M.T + p
    cl = surf.V.mean(axis=1)
    rr = np.linalg.norm(surf.V - cl[:, None, :], axis=2).mean(axis=1)
    return surf, np.hstack([cl, rr[:, None]]), (p, t)


def _overlap(bodies):
    """Deepest penetration (mm) between tubes given as centreline points with radii (n, 4)."""
    worst = 0.0
    for i in range(len(bodies)):
        for j in range(i + 1, len(bodies)):
            a, b = bodies[i][::3], bodies[j][::3]
            d = np.linalg.norm(a[:, None, :3] - b[None, :, :3], axis=2)
            worst = max(worst, float(np.max(a[:, None, 3] + b[None, :, 3] - d)))
    return max(0.0, worst)


def _squash(surfs, cls, passes=3):
    """Soft contact: where two bodies overlap, both are flattened onto a shared plane between their centrelines (a
    pressed maggot, not one passing through another). Per vertex: its own ring's centre, the other body's nearest
    centreline point, the plane split by the two radii; a few passes (v0.1 used one plane per ring and left 0.67 mm).
    Works on the numpy grids before the meshes exist."""
    moved = 0
    for _ in range(passes):
        for i in range(len(surfs)):
            for j in range(len(surfs)):
                if i == j:
                    continue
                Vi = surfs[i].V
                ci, cj = cls[i], cls[j]
                for r in range(Vi.shape[0]):
                    a = ci[r, :3]
                    v = Vi[r]                                              # (k, 3)
                    dv = np.linalg.norm(v[:, None, :] - cj[None, :, :3], axis=2)
                    q = np.argmin(dv, axis=1)
                    b = cj[q, :3]
                    ab = b - a
                    dab = np.maximum(np.linalg.norm(ab, axis=1), 1e-6)
                    close = dab < ci[r, 3] + cj[q, 3]
                    if not close.any():
                        continue
                    nrm = ab / dab[:, None]
                    m = a + nrm * (dab * ci[r, 3] / (ci[r, 3] + cj[q, 3]))[:, None]
                    h = np.einsum('ij,ij->i', v - m, nrm)
                    over = close & (h > 0)
                    if over.any():
                        v[over] -= nrm[over] * h[over][:, None]
                        moved += int(over.sum())
    return moved


def _overlap_vertices(surfs, cls):
    """Deepest vertex of any body behind another body's real (squashed) surface, mm: for each vertex the other
    body's nearest vertex and that vertex's outward direction from its ring's centre (v0.1 measured against 0.92 of the
    other's round radius, which counted a correct flat contact as overlap)."""
    worst = 0.0
    for i in range(len(surfs)):
        V = surfs[i].V.reshape(-1, 3)[::2]
        for j in range(len(surfs)):
            if i == j:
                continue
            Vj = surfs[j].V
            Nj = Vj - cls[j][:, None, :3]
            Vj = Vj.reshape(-1, 3)
            Nj = Nj.reshape(-1, 3)
            Nj /= np.maximum(np.linalg.norm(Nj, axis=1), 1e-9)[:, None]
            for c0 in range(0, len(V), 600):
                v = V[c0:c0 + 600]
                d = np.linalg.norm(v[:, None, :] - Vj[None, :, :], axis=2)
                q = np.argmin(d, axis=1)
                near = d[np.arange(len(v)), q] < 1.0
                if not near.any():
                    continue
                depth = -np.einsum('ij,ij->i', v - Vj[q], Nj[q])
                worst = max(worst, float(np.max(np.where(near, depth, 0.0))))
    return max(0.0, worst)


def maggots_on_hook(spec, hook, coll, mats):
    """Maggots hooked through the skin of the blunt end, hanging off the bend in a splayed bunch. With
    "auto_place", rolls and swings are searched (seeded, deterministic) for a bunch whose bodies do not pass through
    each other; the spec's values are the starting point."""
    m = spec["maggot"]
    seed = spec.get("seed", 1)
    places = [dict(pl) for pl in spec["places"]]
    for pl in places:
        if "bend" in pl:
            pl["at"] = pl.pop("bend")
    rnd = random.Random(seed)
    base_roll = [rnd.uniform(-20, 20) for _ in places]

    def trial(pls):
        out = [_place_maggot(m, hook, pl, seed, k, base_roll[k]) for k, pl in enumerate(pls)]
        return out, _overlap([o[1] for o in out])
    best_pl = places
    built, best = trial(places)
    tries = 0
    if spec.get("auto_place", False) and best > spec.get("contact_mm", 0.0):
        sr = random.Random(seed * 7919)
        for tries in range(1, spec.get("auto_tries", 80) + 1):
            cand = []
            for pl in places:
                c = dict(pl)
                c["roll_deg"] = pl.get("roll_deg", 0.0) + sr.uniform(-180, 180)
                lim = spec.get("swing_limit_deg", 60.0)
                c["swing_deg"] = max(-lim, min(lim, pl["swing_deg"] + sr.uniform(-25, 25)))
                cand.append(c)
            out, ov = trial(cand)
            if ov < best:
                best, built, best_pl = ov, out, cand
            if best <= spec.get("contact_mm", 0.0):
                break
    squashed = 0
    if spec.get("squash", True) and best > 0.0:
        squashed = _squash([b[0] for b in built], [b[1] for b in built])
    after = _overlap_vertices([b[0] for b in built], [b[1] for b in built])
    objs = []
    for k, (surf, cl, (p, t)) in enumerate(built):
        R = surf.R
        n = surf.n
        uv2 = np.zeros((n, surf.k + 1, 2))
        for i in range(n):
            dist = surf.S[-1] - surf.S[i]
            uv2[i, :, 0] = dist / 100
            uv2[i, :, 1] = bc.smoothstep(0.5, 4.0, dist)
        surf.uv2 = uv2
        surf.uv2_a = (surf.S[-1] / 100, 1.0)
        surf.uv2_b = (0.0, 0.0)
        bm = surf.to_bmesh()
        objs.append(bc.to_object("%s_Maggot%d" % (spec["id"], k), bm, coll, (mats["maggot"], mats["spiracle"])))
        # posterior spiracles: two small brown plates on the end face (above its centre)
        endc = surf.pole_b
        tdir = surf.V[-1].mean(axis=0) - surf.V[-8].mean(axis=0)
        tdir /= np.linalg.norm(tdir)
        side = np.cross(tdir, t)
        side /= np.linalg.norm(side)
        tt = np.cross(side, tdir)
        for sgn in (-1, 1):
            c = endc + tt * sgn * R * 0.28 + side * R * 0.22 + tdir * 0.05
            sp = disc(c, tdir, R * 0.17, R * 0.12, 0.05, side)
            objs.append(bc.to_object("%s_Spiracle%d%s" % (spec["id"], k, "LR"[sgn > 0]), sp, coll, (mats["spiracle"],)))
    notes = ["%d maggots hooked through the rim of the end segment" % len(places),
             "QA overlap between maggots: %.2f mm deepest before contact (placement search %d tries); %d vertices "
             "squashed onto contact planes, %.3f mm left after" % (best, tries, squashed, after),
             "placement: " + ", ".join("%s %.2f swing %.0f roll %.0f" % (pl.get("from", "bend_start"), pl["at"],
                                                                         pl["swing_deg"], pl.get("roll_deg", 0))
                                       for pl in best_pl)]
    return {"objects": objs, "points": {"BaitHeld": hook.at(hook.s_of_fraction(0.5, "bend_start", "bend_end"))[0]},
            "notes": notes, "qa_overlap_mm": best}


def disc(c, normal, a, b, h, xdir, n=16):
    """A small raised oval plate (mm)."""
    bm = bmesh.new()
    nrm = np.asarray(normal, float)
    x = np.asarray(xdir, float)
    x -= nrm * (x @ nrm)
    x /= np.linalg.norm(x)
    y = np.cross(nrm, x)
    top, bot = [], []
    for i in range(n):
        th = TAU * i / n
        q = c + x * a * math.cos(th) + y * b * math.sin(th)
        top.append(bm.verts.new(Vector(q + nrm * h) * MM))
        bot.append(bm.verts.new(Vector(q - nrm * h) * MM))
    bm.faces.new(top)
    bm.faces.new(list(reversed(bot)))
    for i in range(n):
        bm.faces.new((top[i], bot[i], bot[(i + 1) % n], top[(i + 1) % n]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm


# ---------------------------------------------------------------- grains: corn kernel

def kernel_surface(g, seed):
    """A sweet corn kernel in its own frame: crown at +Z, the pedicel (tip cap) at -Z, broad faces facing ±Y
    (thickness along Y), width along X. A wedge: rounded-rectangle sections (superellipse) narrowing from the broad
    crown to the pedicel, a flat crown whose edge rounds off with radius crown_r (an inward offset, not a dome), a fully
    rounded pedicel, the germ an oval dimple on the +Y face, the crown faintly dented."""
    rnd = random.Random(seed)
    H = g["height_mm"] * (1 + rnd.uniform(-0.05, 0.05))
    W = g["width_mm"] * (1 + rnd.uniform(-0.06, 0.06))
    Tk = g["thickness_mm"] * (1 + rnd.uniform(-0.06, 0.06))
    nu = g.get("around", 48)
    rc = g.get("crown_r_mm", 1.5)
    e = g.get("section_exp", 3.0)
    yel = np.array(bc.srgb(g["colour"]))
    cap = np.array(bc.srgb(g.get("colour_cap", (0.93, 0.88, 0.62))))
    germ = np.array(bc.srgb(g.get("colour_germ", (0.98, 0.86, 0.45))))
    off = Vector((seed * 3.1, seed * 1.7, seed * 0.3))

    def half(hz):
        """Half width and half thickness of the straight wedge at relative height hz (0 tip .. 1 crown)."""
        wf = g.get("tip_width", 0.3) + (1 - g.get("tip_width", 0.3)) * hz ** g.get("taper_exp", 0.7)
        tf = g.get("tip_thick", 0.6) + (1 - g.get("tip_thick", 0.6)) * hz ** 0.5
        bulge = 1 + g.get("bulge", 0.07) * math.sin(math.pi * min(1.0, hz * 1.1))      # plump, convex sides
        return W / 2 * wf * bulge, Tk / 2 * tf * bulge
    # rows: the pedicel cap (a quarter circle onto the axis), the wedge, the crown's rounded edge onto a flat top
    rows = []
    a0, b0 = half(0.0)
    rb = min(a0, b0)
    for k in range(10):                        # bottom cap: from the tip pole up to the wedge
        ang = math.pi / 2 * (k + 1) / 10
        rows.append(("bot", math.sin(ang), -math.cos(ang)))
    for k in range(1, 22):
        rows.append(("mid", k / 22, 0.0))
    for k in range(14):                        # crown edge: offset inward along a quarter circle
        ang = math.pi / 2 * k / 13
        rows.append(("top", math.cos(ang), math.sin(ang)))
    flat_rings = 5
    for k in range(1, flat_rings):
        rows.append(("flat", 1 - k / flat_rings, 1.0))
    zb0 = -H / 2 + rb
    zt0 = H / 2 - rc
    nv = len(rows)
    V = np.zeros((nv, nu, 3))
    uv = np.zeros((nv, nu + 1, 2))
    col = np.ones((nv, nu, 4))
    for i, (kind, p, q) in enumerate(rows):
        if kind == "bot":
            z = zb0 + q * rb
            a, b = a0 * p, b0 * p
            hz = 0.0
        elif kind == "mid":
            z = zb0 + (zt0 - zb0) * p
            hz = (z + H / 2) / H
            a, b = half(hz)
        else:
            at, bt = half(1.0)
            if kind == "top":
                z = zt0 + q * rc
                a, b = at - rc * (1 - p), bt - rc * (1 - p)
            else:
                z = H / 2
                a, b = (at - rc) * p, (bt - rc) * p
            hz = 1.0
        for j in range(nu):
            th = TAU * j / nu
            c, s_ = math.cos(th), math.sin(th)
            x = max(a, 1e-3) * math.copysign(abs(c) ** (2 / e), c)
            y = max(b, 1e-3) * math.copysign(abs(s_) ** (2 / e), s_)
            zz = z
            if kind == "flat":
                zz += g.get("crown_dome_mm", 0.45) * (1 - p * p) - g.get("crown_dent_mm", 0.12) * math.exp(-(p / 0.3) ** 2)
            # germ dimple on +Y, low on the face
            gx, gz = x / (W * 0.24), (z + 0.08 * H) / (H * 0.28)
            gd = max(0.0, 1 - gx * gx - gz * gz)
            if s_ > 0:
                y -= 0.25 * gd * s_
            nz = noise.noise(Vector((x * 0.3, y * 0.3, z * 0.3)) + off)
            k_ = 1 + 0.02 * nz
            V[i, j] = (x * k_, y * k_, zz)
            uv[i, j] = (j / nu, (z + H / 2) / 100)
            cc = yel.copy()
            capf = 1 - bc.smoothstep(0.06, 0.2, (z + H / 2) / H)
            cc = cc * (1 - capf) + cap * capf
            if s_ > 0:
                gf = bc.smoothstep(0.0, 0.35, gd)
                cc = cc * (1 - 0.55 * gf) + germ * 0.55 * gf
            col[i, j, :3] = cc
        uv[i, nu] = (1.0, (z + H / 2) / 100)
    surf = bc.Surface(V, uv, nv, nu, pole_a=np.array([0, 0, -H / 2]), pole_b=np.array([0, 0, H / 2 - 0.06]),
                      uv_a=(0.5, 0), uv_b=(0.5, H / 100))
    surf.col = col
    surf.col_a = (*cap, 1)
    surf.col_b = (*yel, 1)
    surf.uv2 = np.zeros((nv, nu + 1, 2))
    surf.size = (W, Tk, H)
    return surf


def place_rigid(surf, origin, X, Y, Z):
    M = np.stack([X, Y, Z], axis=1)
    surf.V = surf.V @ M.T + origin
    if surf.pole_a is not None:
        surf.pole_a = surf.pole_a @ M.T + origin
    if surf.pole_b is not None:
        surf.pole_b = surf.pole_b @ M.T + origin


def corn_on_hook(spec, hook, coll, mats):
    """Kernels threaded on the bend and point: the wire passes through each kernel's thickness (its broad faces)."""
    g = spec["kernel"]
    objs = []
    for k, pl in enumerate(spec["places"]):
        surf = kernel_surface(g, spec.get("seed", 1) * 13 + k)
        s = hook.s_of_fraction(pl["at"], pl.get("from", "bend_start"), pl.get("to", "tip"))
        p, t = hook.at(s)
        # the kernel's thickness axis (local Y) along the wire; its crown turned by swing about the wire, from
        # "up" or from "out" (away from the gape's centre: the kernels on the bend fan outwards)
        up = np.array([0.0, 0.0, 1.0])
        if pl.get("crown", "out") == "out":
            up = p - hook.pts["GapeCentre"]
            up /= np.linalg.norm(up)
        z0 = up - t * (up @ t)
        if np.linalg.norm(z0) < 1e-6:
            z0 = np.array([1.0, 0.0, 0.0]) - t * t[0]
        z0 /= np.linalg.norm(z0)
        sw = math.radians(pl.get("swing_deg", 0.0))
        Z = z0 * math.cos(sw) + np.cross(t, z0) * math.sin(sw)
        Xa = np.cross(t, Z)
        # pierced through the narrow pedicel end (the way anglers hook it: the hard tip holds): the kernel's centre
        # sits pierce_from_centre_mm crown-wards of the wire
        o = p + Z * pl.get("pierce_from_centre_mm", 0.0)
        place_rigid(surf, o, Xa, t, Z)
        uv2 = np.zeros((surf.n, surf.k + 1, 2))
        surf.uv2 = uv2
        bm = surf.to_bmesh()
        objs.append(bc.to_object("%s_Kernel%d" % (spec["id"], k), bm, coll, (mats["corn"],)))
    return {"objects": objs, "points": {"BaitHeld": hook.at(hook.s_of_fraction(spec["places"][0]["at"]))[0]},
            "notes": ["%d kernels threaded through their thickness" % len(spec["places"])]}


# ---------------------------------------------------------------- boilie on a hair rig

def sphere_surface(R, nu, nv, disp=None, centre=(0, 0, 0)):
    V = np.zeros((nv, nu, 3))
    uv = np.zeros((nv, nu + 1, 2))
    for i in range(nv):
        v = (i + 1) / (nv + 1)
        phi = math.pi * (1 - v)
        for j in range(nu):
            th = TAU * j / nu
            d = np.array([math.sin(phi) * math.cos(th), math.sin(phi) * math.sin(th), math.cos(phi)])
            r = R + (disp(d) if disp else 0.0)
            V[i, j] = np.asarray(centre) + d * r
            uv[i, j] = (j / nu, v)
        uv[i, nu] = (1.0, v)
    pa = np.asarray(centre) + np.array([0, 0, -1.0]) * (R + (disp(np.array([0, 0, -1.0])) if disp else 0))
    pb = np.asarray(centre) + np.array([0, 0, 1.0]) * (R + (disp(np.array([0, 0, 1.0])) if disp else 0))
    s = bc.Surface(V, uv, nv, nu, pa, pb, (0.5, 0.0), (0.5, 1.0))
    s.uv2 = np.zeros((nv, nu + 1, 2))
    return s


def braid_tube(path, d, around=8):
    surf = bc.tube_surface(path, lambda i, s, th: d / 2, around)
    surf.uv2 = np.zeros((surf.n, surf.k + 1, 2))
    return surf


def boilie_on_hair(spec, hook, coll, mats):
    """A boilie on a hair from a knotless knot: braid whipped down the shank from the eye, the hair leaving the
    whipping on the point's side, passing the bend and threaded through the drilled bait, a bone-shaped stop across
    the hair's loop under it; the hooklink up through the eye."""
    b = spec["boilie"]
    hr = spec["hair"]
    d = hook.d
    bd = hr["braid_mm"]
    objs = []
    eye = hook.pts.get("EyeCentre", hook.pts["LineAttach"])
    top = hook.pts["ShankTop"]
    # whipping: turns from just under the eye down the shank (the shank is the line x = x(z))
    turns = hr.get("turns", 7)
    pitch = bd * 1.08
    rr = d / 2 + bd / 2
    z0 = top[2] - 0.6 * d
    coil = []
    n = turns * 36
    for i in range(n + 1):
        a = TAU * i / 36
        z = z0 - pitch * i / 36
        sx = shank_x(hook, z)
        coil.append(np.array([sx + rr * math.cos(a), rr * math.sin(a), z]))
    coil = np.array(coil)
    z_exit = coil[-1][2]
    # the hooklink from the top turn up through the eye (from the point's side to the back) and on up
    hl = [coil[0], coil[0] + np.array([0.4, 0, 0.6]), eye + np.array([0.0, 0.0, 0.0]),
          eye + np.array([-0.5, 0, 2.5]), eye + np.array([-0.3, 0, 12.0]), eye + np.array([0.6, 0, hr.get("hooklink_mm", 40.0)])]
    hook_link = bc.catmull(hl, 10)
    # the hair: off the whipping's bottom turn on the point's side, down past the bend's side, into the bait
    R = b["diameter_mm"] / 2
    gap = hr.get("gap_mm", 3.5)
    bottom = hook.pts["BendBottom"]
    centre = np.array([bottom[0] * 0.55, 0.0, -gap - R])
    side = d / 2 + bd / 2 + 0.08
    hair_ctrl = [coil[-1], np.array([shank_x(hook, z_exit) + d / 2 + bd / 2, 0.15, z_exit - 1.0]),
                 np.array([bottom[0] * 0.3, side * 0.7, d * 0.6]), np.array([bottom[0] * 0.45, side, -0.6]),
                 centre + np.array([0, 0, R + 0.2]), centre, centre - np.array([0, 0, R + 0.25])]
    hair = bc.catmull(hair_ctrl, 14)
    # the hair's loop round the stop's middle under the bait
    st = centre - np.array([0, 0, R + 0.9])
    loop = [hair[-1]]
    for i in range(1, 25):
        a = math.pi * i / 24
        loop.append(st + np.array([0.0, 0.55 * math.cos(a + math.pi / 2) * 1.2, -0.5 * math.sin(a) - 0.1]))
    hair = np.vstack([hair, np.array(loop)])
    for name, path in (("Whipping", coil), ("Hooklink", hook_link), ("Hair", hair)):
        P, _ = bc.resample(path, 0.08)
        surf = braid_tube(P, bd)
        objs.append(bc.to_object("%s_%s" % (spec["id"], name), surf.to_bmesh(), coll, (mats["braid"],)))
    # the bait: a rolled ball, slightly uneven, drilled through along the hair
    off = Vector((spec.get("seed", 1) * 2.3, 0.7, 1.1))

    def disp(dv):
        v = Vector(dv)
        lump = b.get("lump", 1.0) * (0.014 * R * noise.noise(v * 1.6 + off) + 0.007 * R * noise.noise(v * 4.5 + off))
        grain = b.get("grain", 1.0) * 0.018 * noise.noise(v * R * 2.2 + off)
        flat = -0.012 * R * dv[2] ** 2                  # rolled boilies are a hair flatter at the poles
        return lump + grain + flat
    surf = sphere_surface(R, b.get("around", 96), b.get("rings", 72), disp, centre)
    bm = surf.to_bmesh()
    ob = bc.to_object(spec["id"] + "_Boilie", bm, coll, (mats["boilie"],))
    # the drilled hole (1.1 mm), a boolean on the bait only
    drill = bpy.data.meshes.new("drill")
    bmd = bmesh.new()
    bmesh.ops.create_cone(bmd, cap_ends=True, segments=24, radius1=hr.get("drill_mm", 1.1) / 2 * MM,
                          radius2=hr.get("drill_mm", 1.1) / 2 * MM, depth=(2 * R + 4) * MM)
    bmd.to_mesh(drill)
    bmd.free()
    dob = bpy.data.objects.new("Drill", drill)
    coll.objects.link(dob)
    dob.location = Vector(centre) * MM
    mod = ob.modifiers.new("Drill", 'BOOLEAN')
    mod.object = dob
    mod.solver = 'EXACT'
    from .geo import apply_modifiers
    bpy.context.view_layer.update()
    apply_modifiers(ob)
    bpy.data.objects.remove(dob)
    for p in ob.data.polygons:
        p.use_smooth = True
    objs.append(ob)
    # the boilie stop: a bone-shaped clear plastic stop across the loop
    stop = bone_stop(st, hr.get("stop_len_mm", 6.0))
    objs.append(bc.to_object(spec["id"] + "_Stop", stop, coll, (mats["stop"],)))
    return {"objects": objs, "points": {"BaitHeld": centre, "HairExit": coil[-1], "BoilieCentre": centre},
            "notes": ["knotless knot, %d turns of %.2f mm braid; hair gap %.1f mm; boilie %.0f mm drilled %.1f mm" % (
                turns, bd, gap, 2 * R, hr.get("drill_mm", 1.1))]}


def shank_x(hook, z):
    """x of the shank's centreline at height z (between the bend and the eye)."""
    e, s = hook.info["parts"]["eye"], hook.info["parts"]["shank"]
    seg = hook.P[e:e + s]
    zs = seg[:, 2]
    order = np.argsort(zs)
    return float(np.interp(z, zs[order], seg[order, 0]))


def bone_stop(c, length_mm):
    """A dumbbell boilie stop along X (across the hair's loop, which lies in the YZ plane): two lobes on a thin waist
    (lathe). v0.1 laid it along Y: end-on to the side views (an amber drop) and not through its loop."""
    prof = []
    L = length_mm
    n = 40
    for i in range(n + 1):
        y = -L / 2 + L * i / n
        q = abs(y) / (L / 2)
        r = 0.34 + 0.4 * bc.smoothstep(0.4, 0.8, q)
        if q > 0.85:
            r *= math.sqrt(max(0.0, 1 - ((q - 0.85) / 0.15) ** 2)) * 0.9 + 0.1
        prof.append((r, y))
    P = np.array([[y, 0, 0] for _, y in prof], float) + c
    rs = [r for r, _ in prof]
    surf = bc.tube_surface(P, lambda i, s, th: rs[i], 16, up=(0, 0, 1))
    surf.uv2 = np.zeros((surf.n, surf.k + 1, 2))
    return surf.to_bmesh()


# ---------------------------------------------------------------- bread flake

def bread_flake(spec, hook, coll, mats):
    """A flake of crumb pinched round the upper shank: dense and smooth where the fingers squeezed it onto the
    wire, loose and torn towards the edges, open pores (voronoi cavities 0.2-1 mm), the bend and point left bare."""
    b = spec["bread"]
    seed = spec.get("seed", 1)
    zt = hook.pts["ShankTop"][2]
    zb = hook.zb if hasattr(hook, "zb") else hook.P[hook.info["parts"]["eye"] + hook.info["parts"]["shank"] - 1][2]
    zc = zb + (zt - zb) * b.get("centre_on_shank", 0.45)
    cx = shank_x(hook, zc)
    ax, ay, az = b["size_mm"][0] / 2, b["size_mm"][1] / 2, b["size_mm"][2] / 2
    centre = np.array([cx - b.get("back_offset_mm", 1.2), 0.0, zc])
    off = Vector((seed * 5.3, seed * 2.9, 0.4))
    nu, nv = b.get("around", 160), b.get("rings", 120)

    def shape(dv):
        x, y, z = dv
        # base ellipsoid
        r = 1.0 / math.sqrt((x / ax) ** 2 + (y / ay) ** 2 + (z / az) ** 2)
        p = np.array(dv) * r
        # torn lumps: larger towards the rim (away from the pinch)
        rim = bc.smoothstep(1.5, 4.5, math.hypot(p[0] + b.get("back_offset_mm", 1.2), (p[2]) * 0.7))
        v = Vector(p)
        lump = (b.get("lump", 0.22) + b.get("rim_lump", 0.5) * rim) * noise.fractal(v * 0.2 + off, 0.45, 2.0, 2)
        lump += 0.14 * rim * noise.noise(v * 1.3 + off)            # torn fluffy edge
        r2 = np.linalg.norm(p) + lump
        p = np.array(dv) * r2
        # squeezed between the fingers across the shank (Y), most at the wire
        pinch = math.exp(-((p[0] + b.get("back_offset_mm", 1.2)) / 2.2) ** 2) * math.exp(-(p[2] / 3.0) ** 2)
        p[1] *= 1 - b.get("pinch", 0.45) * pinch
        # crumb: an open foam. Cell walls stand on the voronoi edges (F2 - F1 small), cell interiors sink; two cell
        # sizes (large gas holes and the fine crumb), each cell its own depth; squeezed crumb is closed and smooth
        cav = 0.0
        for sc, depth in ((b.get("pore_scale", 1.1), b.get("pore_depth", 0.42)), (2.6 * b.get("pore_scale", 1.1), 0.16)):
            wv = Vector(p) * sc + off
            dist, pts = noise.voronoi(wv, distance_metric='DISTANCE', exponent=2.5)
            edge = (dist[1] - dist[0]) / sc            # mm from the wall
            cell = noise.cell(Vector(pts[0]))
            dcell = depth * (0.35 + 0.65 * cell)
            cav += dcell * bc.smoothstep(0.03, 0.22 / sc * 1.1, edge)
        cav *= 1 - 0.85 * pinch
        n = np.array(dv)
        return p - n * cav, cav, pinch, p
    V = np.zeros((nv, nu, 3))
    Vs = np.zeros((nv, nu, 3))            # the same flake without its pores: the game's mesh (the pores go to its maps)
    uv = np.zeros((nv, nu + 1, 2))
    col = np.ones((nv, nu, 4))
    crumb = np.array(bc.srgb(b["colour"]))
    shade = np.array(bc.srgb(b.get("colour_pore", (0.62, 0.56, 0.44))))
    for i in range(nv):
        v = (i + 1) / (nv + 1)
        phi = math.pi * (1 - v)
        for j in range(nu):
            th = TAU * j / nu
            dv = (math.sin(phi) * math.cos(th), math.sin(phi) * math.sin(th), math.cos(phi))
            p, cav, pinch, smooth = shape(dv)
            V[i, j] = centre + p
            Vs[i, j] = centre + smooth
            uv[i, j] = (j / nu, v)
            f = min(1.0, cav / 0.35)
            c = crumb * (1 - 0.5 * f) + shade * 0.5 * f
            c = c * (1 - 0.06 * pinch)
            col[i, j, :3] = c
        uv[i, nu] = (1.0, v)
    pa = centre + shape((0, 0, -1))[0]
    pb = centre + shape((0, 0, 1))[0]
    surf = bc.Surface(V, uv, nv, nu, pa, pb, (0.5, 0), (0.5, 1))
    surf.col = col
    surf.col_a = (*crumb, 1)
    surf.col_b = (*crumb, 1)
    # motion: bread barely moves (a soft flutter at its loose edges)
    uv2 = np.zeros((nv, nu + 1, 2))
    for i in range(nv):
        for j in range(nu):
            q = V[i, j] - centre
            uv2[i, j] = (np.linalg.norm(q) / 100, 0.25 * bc.smoothstep(3.0, 6.0, abs(q[0]) + abs(q[2]) * 0.6))
        uv2[i, nu] = uv2[i, 0]
    surf.uv2 = uv2
    surf.uv2_a = surf.uv2_b = (0, 0)
    bm = surf.to_bmesh()
    ob = bc.to_object(spec["id"] + "_Bread", bm, coll, (mats["bread"],))
    low = {}
    if spec.get("_export"):
        surf.V = Vs
        surf.pole_a, surf.pole_b = centre + shape((0, 0, -1))[3], centre + shape((0, 0, 1))[3]
        low[ob.name] = bc.to_object(spec["id"] + "_BreadSmooth", surf.to_bmesh(), coll, (mats["bread"],))
    return {"objects": [ob], "points": {"BaitHeld": centre}, "low": low,
            "notes": ["crumb flake %.0f x %.0f x %.0f mm pinched on the shank" % tuple(b["size_mm"])]}


# ---------------------------------------------------------------- live fish

def livebait(spec, hook, coll, mats, fish_glb):
    """The game's own fish model (assets/fish/meshy/<species>.glb, the user's Meshy model) at bait size, hooked
    through the upper lip (or under the dorsal fin) by the livebait hook. The hook's frame is kept: the fish is
    moved onto it."""
    f = spec["fish"]
    ob = bc.import_glb(fish_glb, spec["id"] + "_Fish")
    me = ob.data
    co = np.array([v.co[:] for v in me.vertices]) / MM          # mm
    lo, hi = co.min(axis=0), co.max(axis=0)
    L = hi[1] - lo[1]
    k = f["length_mm"] / L
    co = (co - (lo + hi) / 2) * k                               # centred, real size, head at -Y, back +Z
    lo, hi = co.min(axis=0), co.max(axis=0)
    # the snout: the foremost vertices; the upper lip a few mm behind the snout tip, on the midline
    snout = co[np.argmin(co[:, 1])]
    if f.get("hooked", "lip") == "lip":
        near = co[(co[:, 1] < snout[1] + f.get("lip_back_mm", 2.5)) & (np.abs(co[:, 0]) < 1.0)]
        top = near[:, 2].max()
        z_lip = snout[2] + (top - snout[2]) * 0.55
        target = np.array([0.0, snout[1] + f.get("lip_back_mm", 2.5) * 0.7, z_lip])
        # the hook's point goes up through the lip: the point's middle sits there
        s = hook.s_of_fraction(f.get("on_point", 0.45), "bend_end", "tip")
    else:
        # under the dorsal fin's front: across the back muscle, above the spine
        yd = lo[1] + (hi[1] - lo[1]) * f.get("dorsal_at", 0.45)
        sel = co[np.abs(co[:, 1] - yd) < 1.0]
        top = sel[:, 2].max()
        target = np.array([0.0, yd, top - f.get("depth_under_back_mm", 3.0)])
        s = hook.s_of_fraction(f.get("on_point", 0.5), f.get("on_from", "bend_end"), f.get("on_to", "tip"))
    p, t = hook.at(s)
    # fish frame -> hook frame: the fish's midline plane (x = 0) is the hook's plane turned by yaw, so the wire
    # crosses the lip from below (lip) or the back from side to side (dorsal)
    yaw = math.radians(f.get("yaw_deg", 90.0))
    c, s_ = math.cos(yaw), math.sin(yaw)
    Rz = np.array([[c, -s_, 0], [s_, c, 0], [0, 0, 1]])
    pitch = math.radians(f.get("pitch_deg", 0.0))
    cp, sp = math.cos(pitch), math.sin(pitch)
    Rx = np.array([[1, 0, 0], [0, cp, -sp], [0, sp, cp]])
    roll = math.radians(f.get("roll_deg", 0.0))
    cr, sr = math.cos(roll), math.sin(roll)
    Ry = np.array([[cr, 0, sr], [0, 1, 0], [-sr, 0, cr]])
    Rm = Rz @ Rx @ Ry
    co2 = (co - target) @ Rm.T + p
    for v, q in zip(me.vertices, co2):
        v.co = Vector(q) * MM
    me.update()
    for poly in me.polygons:
        poly.use_smooth = True
    return {"objects": [ob], "points": {"BaitHeld": p},
            "notes": ["%s %.0f mm hooked through the %s" % (f["species"], f["length_mm"],
                                                           "upper lip" if f.get("hooked", "lip") == "lip" else
                                                           "back under the dorsal fin")]}


def hook_only(spec, hook, coll, mats):
    return {"objects": [], "points": {}, "notes": ["the hook alone"]}


BUILDERS = {"none": hook_only, "worm": worm_on_hook, "maggots": maggots_on_hook, "corn": corn_on_hook, "boilie_hair": boilie_on_hair,
            "bread": bread_flake}

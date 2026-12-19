"""Project Precision, the angler V0.5: hand shapes on the rod and the reel, solved against the real meshes.

Each grip is solved once, in the frame of the thing it holds (the rod for the right hand on the seat, the knob's own
frame for the left hand on the crank: the knob turns freely, so the hand keeps its attitude round the whole turn), and
gives: the hand bone's 4x4 in that frame, the finger and thumb local rotations, and the contacts measured in mm.

  right_seat     the right hand round the reel seat, the reel's stem between the middle and ring fingers (two fingers
                 ahead of it, two behind), the thumb on top of the handle; the palm on the seat, the fingers closed
                 until they touch (curl_to_contact), the middle and ring fingers spread off the stem
  right_hook     right_seat with the index finger out to the line roller (picking the line up before the cast)
  right_hold     right_seat with the index pad pressing the line to the seat (the cast's hold, released at the
                 release instant: the finger opens to right_release)
  left_knob      the left hand pinching the crank knob between the thumb (on top) and the index/middle fingers,
                 the palm towards the reel, the wrist straight
  left_butt      the left hand round the rear grip near the butt cap (the two-handed cast)
  left_bail      thumb and index on the bail wire near its apex (opening/closing the bail by hand)
  left_drag      thumb, index and middle fingertips on the front drag knob's rim
"""
import os
import numpy as np
from scipy.optimize import least_squares
from scipy.spatial.transform import Rotation

import anim_core as ac

CONTACT = 0.0008            # m: a finger stops closing when its skin is this close to a surface (W)


class HandSolver:
    """Skins one hand for a hand-bone world matrix G and the current finger locals (the rest of the skeleton does
    not matter for the hand's own vertices: the wrist's blend vertices follow a straight forearm)."""

    def __init__(self, rig, side):
        self.rig = rig
        self.side = side
        self.hand = ac.Hand(rig, side)
        self.ih = rig.index[f"hand_{side}"]
        self.il = rig.index[f"lowerarm_{side}"]
        # descendants of the hand
        kids = []
        for i in rig.order:
            j = i
            while j >= 0 and j != self.ih:
                j = rig.parent[j]
            if j == self.ih and i != self.ih:
                kids.append(i)
        self.kids = kids

    def worlds(self, local, G):
        rig = self.rig
        W = [m.copy() for m in rig.rest_world]
        W[self.ih] = G
        W[self.il] = G @ np.linalg.inv(local[self.ih])
        for i in self.kids:
            W[i] = W[rig.parent[i]] @ local[i]
        return W

    def skin(self, local, G, ids):
        return self.rig.skin(self.worlds(local, G), self.hand.body, ids)

    def joint(self, local, G, name):
        return self.worlds(local, G)[self.rig.index[name]][:3, 3]

    def set_flex(self, local, finger, angs, splay=0.0):
        """Flexion (deg) of a finger's three segments about their local X; splay (deg) about the first's local Z
        (> 0 towards the little finger, on both hands)."""
        rig = self.rig
        for k, a in enumerate(angs):
            b = rig.index[f"{finger}_0{k + 1}_{self.side}"]
            R = rig.rest[b][:3, :3] @ ac.rot([1.0, 0.0, 0.0], np.radians(a))
            if k == 0 and splay:
                R = rig.rest[b][:3, :3] @ ac.rot([0.0, 0.0, 1.0], np.radians(splay)) @ ac.rot([1.0, 0.0, 0.0], np.radians(a))
            local[b][:3, :3] = R

    def curl(self, local, G, obst, fingers, start=None, limits=None, contact=CONTACT, reach=0.06,
             ratio=(1.0, 1.15, 0.8)):
        """Close the fingers like a grasp: all three joints together (in `ratio`) until a segment's own skin comes within
        `contact` of the obstacles or a joint reaches its limit; that segment and the ones before it stop, the ones
        beyond it go on closing. Angles are flexions (deg) on top of the current local rotations."""
        rig = self.rig
        side = self.side
        out = {}
        for f in fingers:
            lim = (limits or ac.LIMITS_DEG)[f]
            bones = [rig.index[f"{f}_0{k}_{side}"] for k in (1, 2, 3)]
            base = [local[b][:3, :3].copy() for b in bones]
            ang = [0.0, 0.0, 0.0] if not start or f not in start else list(start[f])
            own = []
            for k in range(3):
                ids = self.hand.seg_verts[f"{f}_0{k + 1}_{side}"]
                if k < 2:
                    nxt = set(self.hand.seg_verts[f"{f}_0{k + 2}_{side}"])
                    ids = np.array([i for i in ids if i not in nxt])
                own.append(ids)

            def apply(a):
                for k, b in enumerate(bones):
                    local[b][:3, :3] = base[k] @ ac.rot([1.0, 0.0, 0.0], np.radians(a[k]))

            def gaps(a, active):
                apply(a)
                W = self.worlds(local, G)
                ids = np.concatenate([own[k] for k in active])
                P, _ = self.rig.skin(W, self.hand.body, ids)
                d, _ = obst.signed(P, reach)
                res = []
                o = 0
                for k in active:
                    n = len(own[k])
                    res.append(float(d[o:o + n].min()) if n else np.inf)
                    o += n
                return res
            active = [0, 1, 2]
            while active:
                tmax = min((lim[k] - ang[k]) / ratio[k] for k in active)
                if tmax <= 1e-6:
                    active = active[1:]
                    continue

                def at(t):
                    a = list(ang)
                    for k in active:
                        a[k] = ang[k] + t * ratio[k]
                    return a
                g0 = gaps(at(0.0), active)
                if min(g0) < contact:
                    k = active[int(np.argmin(g0))]
                    active = [j for j in active if j > k]
                    continue
                g1 = gaps(at(tmax), active)
                if min(g1) >= contact:
                    ang = at(tmax)
                    # the joint at its limit stops; the rest go on
                    hit = [k for k in active if abs(ang[k] - lim[k]) < 1e-6]
                    active = [j for j in active if j not in hit]
                    continue
                lo, hi = 0.0, tmax
                for _ in range(13):
                    mid = 0.5 * (lo + hi)
                    if min(gaps(at(mid), active)) >= contact:
                        lo = mid
                    else:
                        hi = mid
                g = gaps(at(hi), active)
                ang = at(lo)
                k = active[int(np.argmin(g))]
                active = [j for j in active if j > k]
            apply(ang)
            out[f] = [round(float(a), 2) for a in ang]
        return out

    def pad(self, local, G, finger):
        P, N = self.skin(local, G, self.hand.seg_verts[f"{finger}_03_{self.side}"])
        return P.mean(0)

    def pad_point(self, local, G, finger, towards):
        """The distal segment's skin point nearest `towards` (a world point): the part of the pad that touches."""
        P, _ = self.skin(local, G, self.hand.seg_verts[f"{finger}_03_{self.side}"])
        return P[np.argmin(np.linalg.norm(P - towards, axis=1))]

    def finger_to(self, local, G, finger, target, obst=None, weights=(1.0, 1.0, 1.0), lim=None):
        """Flex a finger's three joints (and splay its first) so the distal pad's nearest point reaches `target`."""
        lim = lim or ac.LIMITS_DEG[finger]
        allow = None
        if obst is not None:
            # skin already pressed into a surface by the hand's placement may stay as deep as it is, no deeper
            Pa, _ = self.skin(local, G, self.hand.seg_verts[f"{finger}_01_{self.side}"])
            d0, _ = obst.signed(Pa, 0.03)
            allow = np.minimum(d0, 0.0005)

        def res(x):
            self.set_flex(local, finger, x[:3], x[3])
            P, _ = self.skin(local, G, self.hand.seg_verts[f"{finger}_03_{self.side}"])
            c = P[np.argmin(np.linalg.norm(P - target, axis=1))]
            r = list((c - target) * 300.0) + [0.004 * x[0], 0.004 * x[1], 0.004 * x[2], 0.02 * x[3]]
            if obst is not None:
                Pa, _ = self.skin(local, G, self.hand.seg_verts[f"{finger}_01_{self.side}"])
                d, _ = obst.signed(Pa, 0.03)
                r.append(float(np.sqrt((np.clip(allow - d, 0, None) ** 2).sum())) * 2000.0)
            return r
        x0 = np.array([20.0, 30.0, 20.0, 0.0])
        sol = least_squares(res, x0, bounds=([-10, -10, -10, -20], [lim[0], lim[1], lim[2], 20]), diff_step=1e-3,
                            max_nfev=300)
        self.set_flex(local, finger, sol.x[:3], sol.x[3])
        P, _ = self.skin(local, G, self.hand.seg_verts[f"{finger}_03_{self.side}"])
        c = P[np.argmin(np.linalg.norm(P - target, axis=1))]
        return dict(flex=[round(float(v), 2) for v in sol.x], err_mm=round(float(np.linalg.norm(c - target) * 1000), 2))

    def thumb_to(self, local, G, target, obst=None, contact=CONTACT):
        """Thumb: 01 turns freely (rotation vector), 02 and 03 flex; the distal pad's nearest point to `target`."""
        rig = self.rig
        side = self.side
        b = [rig.index[f"thumb_0{k}_{side}"] for k in (1, 2, 3)]
        base = [rig.rest[i][:3, :3].copy() for i in b]
        ids3 = self.hand.seg_verts[f"thumb_03_{side}"]
        ids1 = self.hand.seg_verts[f"thumb_01_{side}"]          # 01 and everything beyond it: the whole thumb

        def apply(x):
            local[b[0]][:3, :3] = base[0] @ Rotation.from_rotvec(x[:3]).as_matrix()
            local[b[1]][:3, :3] = base[1] @ ac.rot([1.0, 0.0, 0.0], x[3])
            local[b[2]][:3, :3] = base[2] @ ac.rot([1.0, 0.0, 0.0], x[4])

        def res(x):
            apply(x)
            P, _ = self.skin(local, G, ids3)
            c = P[np.argmin(np.linalg.norm(P - target, axis=1))]
            r = list((c - target) * 300.0) + list(x[:3] * 0.3) + [0.2 * x[3], 0.2 * x[4]]
            if obst is not None:
                Pa, _ = self.skin(local, G, ids1)
                d, _ = obst.signed(Pa, 0.03)
                r.append(float(np.sqrt((np.clip(-0.0003 - d, 0, None) ** 2).sum())) * 6000.0)
            return r
        sol = least_squares(res, np.zeros(5), bounds=([-1.0, -1.0, -1.0, -0.4, -0.3], [1.0, 1.0, 1.0, 1.0, 1.4]),
                            diff_step=1e-3, max_nfev=300)
        apply(sol.x)
        P, _ = self.skin(local, G, ids3)
        c = P[np.argmin(np.linalg.norm(P - target, axis=1))]
        return dict(x=[round(float(v), 4) for v in sol.x], err_mm=round(float(np.linalg.norm(c - target) * 1000), 2))

    def contacts(self, local, G, obst, reach=0.03):
        """Per finger segment: the smallest signed distance (mm, < 0 inside) to the obstacles; the palm's."""
        side = self.side
        out = {}
        for f in ac.FINGERS:
            for k in (1, 2, 3):
                b = f"{f}_0{k}_{side}"
                ids = self.hand.seg_verts[b]
                # only this segment's own vertices (seg_verts holds the ones beyond it too)
                own = ids
                if k < 3:
                    nxt = set(self.hand.seg_verts[f"{f}_0{k + 1}_{side}"])
                    own = np.array([i for i in ids if i not in nxt])
                P, _ = self.skin(local, G, own)
                d, who = obst.signed(P, reach)
                j = int(np.argmin(d))
                out[b] = (round(float(d[j] * 1000), 2), str(who[j]))
        P, _ = self.skin(local, G, self.hand.palm_ids)
        d, who = obst.signed(P, reach)
        out["palm"] = (round(float(d.min() * 1000), 2), str(who[int(np.argmin(d))]))
        P, _ = self.skin(local, G, self.hand.verts)
        d, who = obst.signed(P, reach)
        out["deepest"] = (round(float(d.min() * 1000), 2), str(who[int(np.argmin(d))]))
        return out


THUMB_LO = [-1.2, -1.2, -1.2, -0.4, -0.3]
THUMB_HI = [1.2, 1.2, 1.2, 1.1, 1.4]


def pinch(hs, local, obst, t_target, i_target, palm_dir, finger_dir, i_segs=("03",), x_index=(35.0, 45.0, 20.0),
          w_dir=(0.6, 0.3), log=print, label="pinch", sub=2, iters=120):
    """A precision grip: the hand's frame (6), the index flexion (3) and the thumb (5) solved together so the thumb's
    distal pad touches `t_target` and the index's segments `i_segs` touch `i_target` (both points on the surfaces,
    obstacle frame), the palm normal near `palm_dir` and the fingers near `finger_dir` (soft), no skin more than
    0.3 mm inside the obstacles. Returns G (and leaves the fingers posed in `local`)."""
    rig = hs.rig
    side = hs.side
    tb = [rig.index[f"thumb_0{k}_{side}"] for k in (1, 2, 3)]
    tbase = [rig.rest[i][:3, :3].copy() for i in tb]
    ids_t = hs.hand.seg_verts[f"thumb_03_{side}"]
    ids_i = np.concatenate([hs.hand.seg_verts[f"index_{s}_{side}"] for s in i_segs])
    ids_all = np.unique(np.concatenate([hs.hand.verts[::sub], ids_t, ids_i,
                                        hs.hand.seg_verts[f"thumb_02_{side}"], hs.hand.seg_verts[f"index_02_{side}"]]))
    pn = hs.hand.palm_normal_local
    palm_dir = ac.unit(np.asarray(palm_dir, float))
    finger_dir = ac.unit(np.asarray(finger_dir, float))
    # initial frame from the two directions
    y0 = ac.unit(finger_dir - palm_dir * (finger_dir @ palm_dir))
    xw = palm_dir * np.sign(pn[0])
    R0 = np.column_stack([xw, y0, np.cross(xw, y0)])

    def apply(p):
        R = Rotation.from_rotvec(p[:3]).as_matrix() @ R0
        G = ac.M4(R, p[3:6])
        hs.set_flex(local, "index", p[6:9])
        local[tb[0]][:3, :3] = tbase[0] @ Rotation.from_rotvec(p[9:12]).as_matrix()
        local[tb[1]][:3, :3] = tbase[1] @ ac.rot([1.0, 0.0, 0.0], p[12])
        local[tb[2]][:3, :3] = tbase[2] @ ac.rot([1.0, 0.0, 0.0], p[13])
        return G

    def near(P, q):
        return P[np.argmin(np.linalg.norm(P - q, axis=1))]

    # start: the targets' midpoint where the index pad and the thumb tip meet in the hand
    p = np.zeros(14)
    p[6:9] = x_index
    p[9:14] = [0.3, 0.0, 0.5, 0.4, 0.3]
    G = apply(p)
    W = hs.worlds(local, np.eye(4))
    Pt, _ = hs.rig.skin(W, hs.hand.body, ids_t)
    Pi, _ = hs.rig.skin(W, hs.hand.body, ids_i)
    m_local = 0.5 * (Pt.mean(0) + Pi.mean(0))
    p[3:6] = 0.5 * (t_target + i_target) - R0 @ m_local

    pen = [0.0]

    def res(p):
        G = apply(p)
        W = hs.worlds(local, G)
        Pt, _ = hs.rig.skin(W, hs.hand.body, ids_t)
        Pi, _ = hs.rig.skin(W, hs.hand.body, ids_i)
        r = list((near(Pt, t_target) - t_target) * 400.0) + list((near(Pi, i_target) - i_target) * 400.0)
        R = G[:3, :3]
        r += list((R @ pn - palm_dir) * w_dir[0]) + list((R[:, 1] - finger_dir) * w_dir[1])
        r += list(np.asarray(p[6:9]) * 0.002) + list(np.asarray(p[9:12]) * 0.05) + [0.05 * p[12], 0.05 * p[13]]
        if pen[0] > 0:
            P, _ = hs.rig.skin(W, hs.hand.body, ids_all)
            d, _ = obst.signed(P, 0.03)
            r.append(float(np.sqrt((np.clip(-0.0003 - d, 0, None) ** 2).sum())) * pen[0])
        else:
            r.append(0.0)
        return r
    lim = ac.LIMITS_DEG["index"]
    lo = [-np.pi] * 3 + [-1.0] * 3 + [-10, -10, -10] + THUMB_LO
    hi = [np.pi] * 3 + [1.0] * 3 + [lim[0], lim[1], lim[2]] + THUMB_HI
    best = None
    # stage 1: reach the targets (several thumb starts), stage 2: the same with the skin kept out of the obstacles
    for th0 in ([0.3, 0.0, 0.5, 0.4, 0.3], [0.0, 0.6, 0.6, 0.3, 0.3], [-0.4, 0.3, 0.8, 0.5, 0.4], [0.5, -0.5, 0.3, 0.6, 0.5]):
        q = p.copy()
        q[9:14] = th0
        q = np.clip(q, np.array(lo) + 1e-6, np.array(hi) - 1e-6)
        pen[0] = 0.0
        s1 = least_squares(res, q, bounds=(lo, hi), diff_step=1e-3, max_nfev=iters)
        if best is None or s1.cost < best.cost:
            best = s1
    sol = best
    for w in (3000.0, 12000.0, 40000.0):
        pen[0] = w
        sol = least_squares(res, sol.x, bounds=(lo, hi), diff_step=1e-3, max_nfev=iters, ftol=1e-10, xtol=1e-10)
    G = apply(sol.x)
    W = hs.worlds(local, G)
    Pt, _ = hs.rig.skin(W, hs.hand.body, ids_t)
    Pi, _ = hs.rig.skin(W, hs.hand.body, ids_i)
    et = np.linalg.norm(near(Pt, t_target) - t_target) * 1000
    ei = np.linalg.norm(near(Pi, i_target) - i_target) * 1000
    ang = np.degrees(np.arccos(np.clip((G[:3, :3] @ pn) @ palm_dir, -1, 1)))
    log(f"[grip] {label}: thumb {et:.2f} mm, index {ei:.2f} mm off the targets, palm {ang:.0f} deg off, "
        f"index flex {np.round(sol.x[6:9], 1).tolist()}, nfev {sol.nfev}")
    return G, dict(thumb_mm=round(float(et), 2), index_mm=round(float(ei), 2), palm_off_deg=round(float(ang), 1),
                   x=[round(float(v), 4) for v in sol.x])


def surface_point(obst, start, direction, names=None, far=0.06):
    """The first surface point along a ray from `start` (outside) in `direction` (bisection on the signed distance)."""
    start = np.asarray(start, float)
    direction = ac.unit(np.asarray(direction, float))
    ts = np.linspace(0.0, far, 241)
    P = start + np.outer(ts, direction)
    d, _ = obst.signed(P, 0.05, names)
    inside = np.where(d < 0)[0]
    if not len(inside):
        raise ValueError("the ray misses the surface")
    lo, hi = ts[max(inside[0] - 1, 0)], ts[inside[0]]
    for _ in range(30):
        mid = 0.5 * (lo + hi)
        if obst.signed((start + direction * mid)[None], 0.05, names)[0][0] < 0:
            hi = mid
        else:
            lo = mid
    return start + direction * lo


def pose_from_x(x):
    """6 numbers (rotation vector, translation) -> 4x4."""
    return ac.M4(Rotation.from_rotvec(x[:3]).as_matrix(), x[3:6])


# ------------------------------------------------------------------ right hand on the reel seat
def rod_obstacles(rod, reel, reel_in_rod, theta=0.0, bail=0.0):
    """The handle (all its parts) and the reel's parts as obstacles, in the rod frame."""
    ob = ac.Obstacles()
    for name, (V, F, seg) in rod.parts.items():
        if seg < 0:
            ob.add(name, ac.Surface(V, F, name), np.eye(4))
    ob.add("Handle_env", rod.envelope, np.eye(4))
    fr = reel.part_frames(theta, bail)
    for key, (V, F, grp) in reel.parts.items():
        k = key.split("_")[0]
        M = reel_in_rod @ (fr[k] if k in fr else fr[grp])
        ob.add("reel_" + key, ac.Surface(V, F, key), M)
    return ob


def wrap(hs, ob, local, axis_y, roll_deg, cross_deg, r_handle, palm_gap=0.001, stem_y=None, lateral=0.0, log=print,
         label="wrap", max_in=0.0009, wrap_sign=1.0, to_mcp=0.0):
    """A power grip round a handle along the frame's +Y (the rod frame): the palm on the side `roll_deg` round from the
    hand's own side (the right hand on the handle's right, the left on its left, > 0 up), the fingers down and round
    under it, the knuckle line `cross_deg` off the handle (the wrist up and back). With stem_y the hand slides along
    the handle until the middle-ring gap is over the stem (the reel's leg); else the palm centre sits at axis_y.
    wrap_sign -1 wraps the fingers the other way round the handle: for the right hand with the palm on top, over the
    handle's left side and under it, the forearm coming from the outside (the elbow out by the side)."""
    side = hs.side
    sgn = 1.0 if side == "r" else -1.0
    roll = np.radians(roll_deg)
    into = -np.array([sgn * np.cos(roll), 0.0, np.sin(roll)])
    e_down = sgn * wrap_sign * np.cross(into, [0.0, 1.0, 0.0])
    cross = np.radians(cross_deg)
    want = ac.unit(np.cos(cross) * np.array([0.0, 1.0, 0.0]) - np.sin(cross) * e_down)
    pn_l = hs.hand.palm_normal_local
    xcol = into * np.sign(pn_l[0])
    R = np.column_stack([xcol, np.cross(want, xcol), want])
    palm_l = hs.hand.palm_local
    if to_mcp:
        # the handle against the knuckles' line instead of the palm's middle (right_seat.palm_to_mcp: the share of the
        # way from the palm's centre to the middle and ring fingers' MCP joints, in the hand's frame): a power grip holds
        # the handle across the base of the fingers, which then wrap it; on the palm's middle the fingers began 3-4 cm
        # past the handle and only hooked it (v06 round 43: MCP 0-27 deg, the four fingers fanned over 100 mm)
        rw = hs.rig.rest_world
        Hi = np.linalg.inv(rw[hs.ih])
        mcp = 0.5 * ((Hi @ rw[hs.rig.index[f"middle_01_{side}"]])[:3, 3] + (Hi @ rw[hs.rig.index[f"ring_01_{side}"]])[:3, 3])
        palm_l = palm_l + float(to_mcp) * (mcp - palm_l)

    def place(along, depth):
        c = np.array([0.0, axis_y + along, 0.0]) - into * depth + e_down * lateral
        return ac.M4(R, c - R @ palm_l)

    def gap(G):
        P, _ = hs.skin(local, G, hs.hand.palm_ids)
        d, _ = ob.signed(P, 0.05)
        d = d[np.isfinite(d)]
        return float(np.percentile(d, 5)) if len(d) else 1.0

    def clear(G):
        # the 5th percentile of the palm `palm_gap` off and no palm skin deeper than max_in
        P, _ = hs.skin(local, G, hs.hand.palm_ids)
        d, _ = ob.signed(P, 0.05)
        d = d[np.isfinite(d)]
        return not len(d) or (np.percentile(d, 5) > palm_gap and d.min() > -max_in)
    along, depth = 0.0, r_handle + 0.02
    for it in range(4 if stem_y is not None else 1):
        if stem_y is not None:
            G = place(along, depth)
            jm = hs.joint(local, G, f"middle_02_{side}")
            jr = hs.joint(local, G, f"ring_02_{side}")
            along += stem_y - (jm[1] + jr[1]) / 2
        lo, hi = 0.0, 0.07
        for _ in range(18):
            mid = 0.5 * (lo + hi)
            if clear(place(along, mid)):
                hi = mid
            else:
                lo = mid
        depth = hi
    G = place(along, depth)
    log(f"[grip] {label}: palm {gap(G) * 1000:.2f} mm off, along {along * 1000:.1f} mm, depth {depth * 1000:.1f} mm")
    return G


def relax(hs, local, G, obst, allow=0.0008, log=None, label="", floor=0.4, fingers=ac.FINGERS):
    """Opens any finger that sinks more than `allow` into the obstacles: its three joints are eased back towards
    the rest pose (one shared share s >= floor, the largest that keeps the finger within `allow`; where none does,
    the least deep one if it gains 0.5 mm, else the finger stays). Returns {finger: s}."""
    rig = hs.rig
    out = {}
    for f in fingers:
        ids = hs.hand.seg_verts[f"{f}_01_{hs.side}"]
        bs = [rig.index[f"{f}_0{k}_{hs.side}"] for k in (1, 2, 3)]
        cur = [local[b][:3, :3].copy() for b in bs]

        def depth(sh):
            for b, R in zip(bs, cur):
                local[b][:3, :3] = ac.slerp_m(rig.rest[b][:3, :3], R, sh)
            P, _ = hs.skin(local, G, ids)
            d, _ = obst.signed(P, 0.03)
            return float(-d.min())
        d1 = depth(1.0)
        if d1 <= allow:
            continue
        lo, hi = floor, 1.0
        dl = depth(floor)
        if dl > allow:
            # even opened this far it touches (the palm or the finger's base): the least deep share, if it helps
            ss = np.linspace(floor, 1.0, 7)
            ds = [depth(x) for x in ss]
            lo = float(ss[int(np.argmin(ds))]) if min(ds) < d1 - 0.0005 else 1.0
        else:
            for _ in range(14):
                m = 0.5 * (lo + hi)
                if depth(m) <= allow:
                    lo = m
                else:
                    hi = m
        depth(lo)
        out[f] = round(lo, 3)
    if log and out:
        log(f"[grip] {label}: relaxed {out}")
    return out


def ease_pad(hs, local, G, obst, finger, names, band=(-0.0012, 0.0012), want=-0.0004, allow=0.0012, log=None,
             label="", share_max=1.0):
    """Sets a finger's closure (its three joints slerped from the rest pose by a share s in 0.5..share_max of the
    current curl: above 1 it closes further than the curl) so the distal pad touches the `names` surfaces within
    `band` (m, closest to `want`) while no part of the finger sinks more than `allow` into any obstacle. Keeps the
    current curl when no share does better."""
    rig = hs.rig
    bs = [rig.index[f"{finger}_0{k}_{hs.side}"] for k in (1, 2, 3)]
    cur = [local[b][:3, :3].copy() for b in bs]
    pad = hs.hand.seg_verts[f"{finger}_03_{hs.side}"]
    whole = hs.hand.seg_verts[f"{finger}_01_{hs.side}"]           # 01 and everything beyond it

    def at(sh):
        for b, R in zip(bs, cur):
            local[b][:3, :3] = ac.slerp_m(rig.rest[b][:3, :3], R, sh)
        P, _ = hs.skin(local, G, pad)
        dk = float(obst.signed(P, 0.03, names)[0].min())
        P, _ = hs.skin(local, G, whole)
        da = float(obst.signed(P, 0.03)[0].min())
        ok = band[0] <= dk <= band[1] and da >= -allow
        return (0.0 if ok else 1.0) + abs(dk - want) + max(0.0, -allow - da) * 3.0, dk, da
    best = None
    for sh in np.r_[np.linspace(0.5, share_max, int(round((share_max - 0.5) / 0.02)) + 1), 1.0]:
        sc, dk, da = at(sh)
        if best is None or sc < best[0] - 1e-9:
            best = (sc, sh, dk, da)
    at(best[1])
    if log:
        log(f"[grip] {label} {finger}: share {best[1]:.2f}, pad {best[2] * 1000:.2f} mm, deepest {best[3] * 1000:.2f} mm")
    return best


def swept(items_at, angles):
    """One Obstacles holding the obstacles of items_at(angle) for every angle (the reel's moving parts seen from a
    hand that keeps its place while they turn)."""
    o = ac.Obstacles()
    for k, a in enumerate(angles):
        for name, s_, P_ in items_at(a).items:
            o.add(name if k == 0 else f"{name}@{k}", s_, P_)
    return o


# the most each long finger's MCP, PIP and DIP may flex in a grip (deg; spec grips.curl_max_deg): the anatomy rules'
# A, 85 % of the joints' range in a held pose (a grip's curl stops where a segment touches or at ac.LIMITS_DEG, the
# full range: the little finger that never reaches the handle curled to 95/105/80)
CURL_MAX = None


def clamp_curl(hs, local):
    """Each finger's joints opened to CURL_MAX (grips.curl_max_deg: per finger the three joints' largest bend, deg,
    None = free; the thumb's by size, either way): the bend measured as the motion QA does (the bone's direction in
    its rest's Y-Z plane, atan2: an arcsin read a 105 deg PIP as 75 and left it), opened about the joint's own X."""
    if not CURL_MAX:
        return {}
    rig, done = hs.rig, {}
    for f, lim in CURL_MAX.items():
        for k, mx in zip((1, 2, 3), lim):
            if mx is None:
                continue
            b = rig.index[f"{f}_0{k}_{hs.side}"]
            y = rig.rest[b][:3, :3].T @ local[b][:3, :3] @ np.array([0.0, 1.0, 0.0])
            a = float(np.degrees(np.arctan2(y[2], y[1])))
            if f == "thumb" and a < -mx:
                local[b][:3, :3] = local[b][:3, :3] @ ac.rot([1.0, 0.0, 0.0], np.radians(-mx - a))
                done[f"{f}_0{k}"] = round(a, 1)
            elif a > mx:
                local[b][:3, :3] = local[b][:3, :3] @ ac.rot([1.0, 0.0, 0.0], np.radians(mx - a))
                done[f"{f}_0{k}"] = round(a, 1)
    return done


def joint_flex(hs, local, f, k):
    """A finger joint's flexion as clamp_curl and the motion QA measure it (deg)."""
    b = hs.rig.index[f"{f}_0{k}_{hs.side}"]
    y = hs.rig.rest[b][:3, :3].T @ local[b][:3, :3] @ np.array([0.0, 1.0, 0.0])
    return float(np.degrees(np.arctan2(y[2], y[1])))


def settle(hs, local, G, obst, cfg):
    """right_seat.settle: the closed fingers moved towards a power grip where they still fit round the gear. The
    grasp closes all three joints together and stops them all when the tip touches the handle, so a finger whose tip
    met it early kept a straight knuckle and a deep hook (v06 round 43's diagnosis: the middle finger 0/85/59 deg,
    while 30/66/66 lay 0.6-2 mm clear of the handle). Coordinate ascent on 1.5 x MCP + PIP + DIP (the knuckle first)
    over single-joint steps and steps moving bend from the outer joints to the inner ones, each kept only while every
    segment of the finger stays at least min_gap_mm off the gear and each joint within CURL_MAX.
    cfg: {fingers: [...], step_deg, min_gap_mm, iters}. Returns {finger: (before, after)} (deg)."""
    step = float(cfg.get("step_deg", 4.0))
    gap = float(cfg.get("min_gap_mm", 0.3)) * 0.001
    out = {}
    for f in cfg.get("fingers", ["middle"]):
        bones = [hs.rig.index[f"{f}_0{k}_{hs.side}"] for k in (1, 2, 3)]
        ids = hs.hand.seg_verts[f"{f}_01_{hs.side}"]
        lim = (CURL_MAX or {}).get(f) or ac.LIMITS_DEG[f]

        def clear():
            P, _ = hs.skin(local, G, ids)
            d, _ = obst.signed(P, 0.03)
            return float(np.nanmin(d))

        # a finger already touching (the grasp closes to contact, up to CONTACT in) keeps at most its own depth: the
        # knuckle may still close while the touching tip goes no deeper (round 45: settle skipped every finger in contact)
        floor_ = min(gap, clear())

        def ok():
            return clear() >= floor_ - 1e-5

        def angs():
            return [joint_flex(hs, local, f, k) for k in (1, 2, 3)]

        def score(a):
            # past CURL_MAX counts nothing (pack opens it back to the limit)
            return 1.5 * min(a[0], lim[0]) + min(a[1], lim[1]) + min(a[2], lim[2])
        before = [round(a, 1) for a in angs()]
        if floor_ < -0.0009:
            continue
        moves = [(1, 0, 0), (0, 1, 0), (0, 0, 1), (1, -1, 0), (1, 0, -1), (0, 1, -1), (1, -1, -1)]
        for _ in range(int(cfg.get("iters", 40))):
            a0 = angs()
            best = None
            for mv in moves:
                keep = [local[b][:3, :3].copy() for b in bones]
                for b, m in zip(bones, mv):
                    if m:
                        local[b][:3, :3] = local[b][:3, :3] @ ac.rot([1.0, 0.0, 0.0], np.radians(m * step))
                a1 = angs()
                # a joint already past its limit (the grasp closes to the full range; pack clamps it) may only open
                good = all(a1[k] <= max(lim[k], a0[k]) + 1e-6 for k in range(3)) and score(a1) > score(a0) + 1e-6 \
                    and ok()
                if good and (best is None or score(a1) > best[0]):
                    best = (score(a1), [local[b][:3, :3].copy() for b in bones])
                for b, m in zip(bones, keep):
                    local[b][:3, :3] = m
            if best is None:
                break
            for b, m in zip(bones, best[1]):
                local[b][:3, :3] = m
        out[f] = (before, [round(a, 1) for a in angs()])
    return out


def pack(hs, local, G, extra=None):
    """The grip's result: G, the finger bones' local rotations, contacts."""
    clamp_curl(hs, local)
    bones = [f"{f}_0{k}_{hs.side}" for f in ac.FINGERS for k in (1, 2, 3)]
    out = dict(G=G, local={b: local[hs.rig.index[b]][:3, :3].copy() for b in bones}, bones=bones)
    out.update(extra or {})
    return out


def transformed(ob, M):
    """The obstacles seen from a frame M (anchor_from_obstacle-world): every placement premultiplied by inv(M)."""
    o = ac.Obstacles()
    Mi = np.linalg.inv(M)
    for name, s, P in ob.items:
        o.add(name, s, Mi @ P)
    return o


def solve_all(rig, rod, reel, spec, log=print):
    """Every grip (see the module's doc). Each G is the hand bone's frame in its anchor's frame."""
    global CURL_MAX
    CURL_MAX = spec.get("curl_max_deg")
    out = {}
    reel_in_rod = reel.place_on(rod.points["ReelMount"])
    stem_y = float(reel_in_rod[1, 3] + reel.foot[1])
    # from_rod: the handle's diameters and the rear grip's place come from the rod's json (grip, mounts_m), not the
    # spec's numbers for the bench rod (the catalogue's handles differ by style)
    from_rod = bool(spec.get("from_rod"))
    r_seat = rod.grip_radius if (from_rod and rod.grip_radius) else 0.0115
    r_rear = rod.rear_radius if (from_rod and rod.rear_radius) else 0.0128
    butt_y = float(rod.points["RearGripPoint"][1]) if (from_rod and "RearGripPoint" in rod.points)         else float(spec["left_butt"]["y"])
    if from_rod and "GripPoint" in rod.points:
        log(f"[grip] rod {os.path.basename(rod.path)}: seat r {r_seat * 1000:.2f} mm, rear r {r_rear * 1000:.2f} mm "
            f"at y {butt_y:.3f}; GripPoint y {rod.points['GripPoint'][1]:.3f}, the reel's stem y {stem_y:.3f}")
    theta_pick = spec.get("pick_theta_turns", 0.0) * 2 * np.pi
    ob = rod_obstacles(rod, reel, reel_in_rod, theta_pick)
    ob0 = rod_obstacles(rod, reel, reel_in_rod, 0.0)       # the crank at 0: the knob and drag grips' anchor angle

    # the reel's moving parts (rotor, bail, spool, crank) at 8 rotor angles round a turn: the right hand's fingers
    # by the reel stay clear of them while the crank turns
    mov = ("reel_Rotor", "reel_Bail", "reel_Spool", "reel_Spool_rubber", "reel_DragKnob", "reel_Crank", "reel_Knob")

    def moving_at(th):
        o = ac.Obstacles()
        for name, s_, P_ in rod_obstacles(rod, reel, reel_in_rod, th).items:
            if name in mov:
                o.add(name, s_, P_)
        return o
    ob_r = ac.Obstacles()
    for it in ob.items:
        ob_r.add(*it)
    for k, it in enumerate(swept(moving_at, [2 * np.pi * j / (16 * reel.ratio) for j in range(1, 16)]).items):
        ob_r.add(*it)

    # right hand round the seat
    hs = HandSolver(rig, "r")
    local = rig.pose()
    s = spec["right_seat"]
    for f, a in s["pre_flex"].items():
        hs.set_flex(local, f, a)
    # stem_offset (m, + towards the tip): where the middle-ring gap sits against the stem (the fingers' second
    # joints over it by default)
    G = wrap(hs, ob, local, stem_y, s["palm_roll_deg"], s["cross_deg"], r_seat,
             stem_y=stem_y + s.get("stem_offset", 0.0), log=log,
             label="right seat", lateral=s.get("lateral", 0.0), wrap_sign=s.get("wrap_sign", 1.0),
             to_mcp=s.get("palm_to_mcp", 0.0))
    for f in ("index", "middle", "ring", "pinky"):
        hs.set_flex(local, f, [0, 0, 0], splay=s["splay"].get(f, 0.0))
    curls = hs.curl(local, G, ob_r, ("index", "middle", "ring", "pinky"))
    # a finger stopped early by the reel's moving parts (their sweep round a turn) while its three joints closed
    # together: on a reel with a short stem (hokuto c2500s: the bail's sweep 50 mm under the rod's axis) the closing
    # tip's arc crosses the sweep before the finger wraps the handle (v06 trial: middle and ring stopped at ~20 deg,
    # straight down by the rotor). Close it again hook first (the outer joints ahead of the knuckle, the way a hand
    # closes round a handle above an obstacle) and keep that when it wraps further.
    hook = s.get("hook_first", {"ratio": [0.35, 1.25, 1.0], "below_deg": 35.0})
    for f in ("index", "middle", "ring", "pinky"):
        if curls[f][0] >= hook["below_deg"]:
            continue
        bones_f = [rig.index[f"{f}_0{k}_r"] for k in (1, 2, 3)]
        keep = [local[b].copy() for b in bones_f]
        hs.set_flex(local, f, [0, 0, 0], splay=s["splay"].get(f, 0.0))
        alt = hs.curl(local, G, ob_r, (f,), ratio=tuple(hook["ratio"]))[f]
        if sum(alt) > sum(curls[f]) + 5.0:
            log(f"[grip] right seat: {f} closed hook first {curls[f]} -> {alt}")
            curls[f] = alt
        else:
            for b, m in zip(bones_f, keep):
                local[b] = m
    # a finger whose straight start already lies by the reel's moving parts closes from a part-closed start clear of
    # them (right_seat.curl_from: finger -> flexions, deg). With the palm higher up the handle (v06 round 25: the
    # finger loop round the handle, not round the stem under it) the ring finger hangs straight down and forwards at
    # the bail's sweep and stopped at 4/15/12 deg either way of closing; the grip's pose is static in every clip, so
    # only the closed pose has to be clear, not the way it closed.
    for f, a0 in s.get("curl_from", {}).items():
        if curls[f][0] >= hook["below_deg"]:
            continue
        bones_f = [rig.index[f"{f}_0{k}_r"] for k in (1, 2, 3)]
        keep = [local[b].copy() for b in bones_f]
        hs.set_flex(local, f, a0, splay=s["splay"].get(f, 0.0))
        P, _ = hs.skin(local, G, hs.hand.seg_verts[f"{f}_01_r"])
        d0, who0 = ob_r.signed(P, 0.06)
        hs.set_flex(local, f, [0, 0, 0], splay=s["splay"].get(f, 0.0))
        if np.nanmin(d0) < CONTACT:
            log(f"[grip] right seat: {f} from {a0} starts {np.nanmin(d0) * 1000:.2f} mm in the "
                f"{who0[int(np.nanargmin(d0))]}, kept {curls[f]}")
            for b, m in zip(bones_f, keep):
                local[b] = m
            continue
        alt = hs.curl(local, G, ob_r, (f,), start={f: list(a0)})[f]
        if sum(alt) > sum(curls[f]) + 5.0:
            log(f"[grip] right seat: {f} closed from {a0} {curls[f]} -> {alt}")
            curls[f] = alt
        else:
            for b, m in zip(bones_f, keep):
                local[b] = m
    top = np.array([0.0, stem_y + s["thumb_ahead"], s.get("thumb_height", 0.0125)])
    th = hs.thumb_to(local, G, top, ob)
    relax(hs, local, G, ob_r, log=log, label='ob (rotor round a turn)')
    # the palm's skin by the knuckles sinks into the handle as the fingers close round it (v06, the palm on top of
    # rod_raiden_270's 18 mm seat: -1.83 mm against QA's 1.5 in every clip): lift the hand off along the handle's
    # radius at the palm and let the fingers close the gap again
    # lift_deepest: the deepest hand skin counts as well as the palm's (the palm higher round the handle, v06 round
    # 25: the index's knuckle 2.8 mm in the handle while the palm sat 0.5 mm in); the lift goes along the handle's
    # radius at that point
    pin = s.get("palm_in_mm", 0.6)
    for _ in range(6 if s.get("lift_deepest") else 4):
        c = hs.contacts(local, G, ob_r)
        worst = c["palm"][0]
        p = (G @ np.r_[hs.hand.palm_local, 1.0])[:3]
        if s.get("lift_deepest") and c["deepest"][0] < worst:
            worst = c["deepest"][0]
            P, _ = hs.skin(local, G, hs.hand.verts)
            d_, _ = ob_r.signed(P, 0.03)
            p = P[int(np.argmin(d_))]
        if worst >= -pin:
            break
        rad = ac.unit(np.array([p[0], 0.0, p[2]]))
        lift = (-worst - pin + 0.2) * 0.001
        G = G.copy()
        G[:3, 3] += rad * lift
        # each finger closes only by what its joints have left (curl adds on top of the current rotations)
        lims = {f: tuple(max(0.0, lim_ - a_) for lim_, a_ in zip(ac.LIMITS_DEG[f], curls[f]))
                for f in ("index", "middle", "ring", "pinky")}
        more = hs.curl(local, G, ob_r, tuple(f for f in lims if max(lims[f]) > 1.0), limits=lims)
        for f in more:
            curls[f] = [round(a + b, 2) for a, b in zip(curls[f], more[f])]
        log(f"[grip] right seat: palm {c['palm'][0]} mm in the {c['palm'][1]} (deepest {c['deepest'][0]}), the hand "
            f"lifted {lift * 1000:.2f} mm, "
            f"the fingers closed {more}")
    if s.get("lift_deepest"):
        # a lift pushes the fingers round the handle's far side into it: open those again
        relax(hs, local, G, ob_r, log=log, label='ob after the lift')
    if s.get("settle"):
        for f, r_ in settle(hs, local, G, ob_r, s["settle"]).items():
            log(f"[grip] right seat: {f} settled {r_[0]} -> {r_[1]}")
            curls[f] = r_[1]
    c = hs.contacts(local, G, ob_r)
    log(f"[grip] right seat: curls {curls}, thumb {th['err_mm']} mm, contacts {c}")
    out["right_seat"] = pack(hs, local, G, dict(contacts=c, curls=curls, anchor="rod", stem_y=stem_y))
    seat_local = [m.copy() for m in local]

    # the index out to the line roller (the rotor turned to theta_pick)
    lp = reel_in_rod @ np.r_[reel.line_exit(theta_pick), 1.0]
    # the finger meets the line on the roller's outer side (right_seat.hook_out, m, rod frame x), hook_along (m) up the
    # line from the roller towards the first guide: at the roller itself (4 mm out) the fingertip wrapped the roller and
    # the bail's wire 5-6 mm deep (the forearm/wire QA on v06r16 and r18)
    lp = lp[:3]
    g0 = np.asarray(rod.points.get("LineGuidePoint0", lp + np.array([0.0, 0.8, 0.0])), float)
    g0 = g0[:3, 3] if g0.shape == (4, 4) else g0
    lp = lp + s.get("hook_along", 0.0) * ac.unit(g0 - lp) + np.array([s.get("hook_out", 0.004), 0.0, s.get("hook_up", 0.0)])
    hk = hs.finger_to(local, G, "index", lp, ob)
    relax(hs, local, G, ob, log=log, label='ob')
    c = hs.contacts(local, G, ob)
    log(f"[grip] right hook: index to the roller {hk}, contacts {c['index_03_r']}")
    out["right_hook"] = pack(hs, local, G, dict(contacts=c, index=hk, anchor="rod", line_point=lp.tolist(),
                                                theta=theta_pick))
    # on the way back to the seat the index first rises off the roller towards the rod (right_seat.hook_via, m, rod
    # frame, from the line point): straight from the roller to the seat its tip swept across the spool's face through
    # the bail's wire (cast_prep, v06r19: the wire 5-6 mm in the index's last joint at t 0.87)
    if s.get("hook_via"):
        vp = lp + np.asarray(s["hook_via"], float)
        hv = hs.finger_to(local, G, "index", vp, ob)
        relax(hs, local, G, ob, log=log, label='ob')
        c = hs.contacts(local, G, ob)
        log(f"[grip] right hook via: index to {np.round(vp * 1000, 1).tolist()} mm {hv}, contacts {c['index_03_r']}")
        out["right_hook_via"] = pack(hs, local, G, dict(contacts=c, index=hv, anchor="rod", via_point=vp.tolist()))
    # the index holding the line on the seat: closed to the seat again
    local = [m.copy() for m in seat_local]
    out["right_hold"] = pack(hs, local, G, dict(anchor="rod"))
    # released: the index straight, off the line
    hs.set_flex(local, "index", s["release_flex"])
    relax(hs, local, G, ob, log=log, label='ob')
    c = hs.contacts(local, G, ob)
    out["right_release"] = pack(hs, local, G, dict(contacts=c, anchor="rod"))

    # left hand on the butt (the rear grip)
    hl = HandSolver(rig, "l")
    local = rig.pose()
    b = spec["left_butt"]
    for f, a in b["pre_flex"].items():
        hl.set_flex(local, f, a)
    Gb = wrap(hl, ob, local, butt_y, b["palm_roll_deg"], b["cross_deg"], r_rear, log=log, label="left butt")
    for f in ("index", "middle", "ring", "pinky"):
        hl.set_flex(local, f, [0, 0, 0])
    curls = hl.curl(local, Gb, ob, ("index", "middle", "ring", "pinky"))
    th = hl.thumb_to(local, Gb, np.array([0.004, butt_y + 0.03, r_rear + 0.0007]), ob)
    relax(hl, local, Gb, ob, log=log, label='ob')
    c = hl.contacts(local, Gb, ob)
    log(f"[grip] left butt: curls {curls}, thumb {th['err_mm']} mm")
    out["left_butt"] = pack(hl, local, Gb, dict(contacts=c, curls=curls, anchor="rod"))

    # left hand round the blank ahead of the reel (grips.left_fore, the pump's lift: the coordinator, 2026-12-13):
    # the left butt's wrap at ReelMount y + ahead_m, on the rod's own radius there (its meshes measured)
    lf = spec.get("left_fore")
    if lf:
        fy = float(rod.points["ReelMount"][1] + lf["ahead_m"])
        rf = lf.get("radius_m") or rod.radius_at(fy)
        hf = HandSolver(rig, "l")
        local = rig.pose()
        for f, a_ in lf["pre_flex"].items():
            hf.set_flex(local, f, a_)
        Gf = wrap(hf, ob, local, fy, lf["palm_roll_deg"], lf["cross_deg"], rf, log=log, label="left fore")
        for f in ("index", "middle", "ring", "pinky"):
            hf.set_flex(local, f, [0, 0, 0])
        curls = hf.curl(local, Gf, ob, ("index", "middle", "ring", "pinky"))
        th = hf.thumb_to(local, Gf, np.array([0.004, fy + 0.03, rf + 0.0007]), ob)
        relax(hf, local, Gf, ob, log=log, label='ob')
        c = hf.contacts(local, Gf, ob)
        log(f"[grip] left fore at y {fy:.3f} r {rf * 1000:.1f} mm: curls {curls}, thumb {th['err_mm']} mm")
        out["left_fore"] = pack(hf, local, Gf, dict(contacts=c, curls=curls, anchor="rod"))

    # left hand on the crank knob: solved in the knob's frame at theta 0 (the reel and rod seen from it). The knob is
    # a paddle (flat faces +-Y, 10 mm thick, 22 mm along the arm, 30 mm long): the thumb on its back face, the index
    # crooked round its front face, the palm towards the reel, the fingers forwards and down
    k = spec["left_knob"]
    kf = reel_in_rod @ reel.knob_frame(0.0)
    obk = transformed(ob0, kf)
    # the hand keeps its attitude while the knob goes round: the crank arm, the reel and the rod seen from the
    # knob at 8 crank angles
    obk_all = swept(lambda a: transformed(rod_obstacles(rod, reel, reel_in_rod, a), reel_in_rod @ reel.knob_frame(a)),
                    [2 * np.pi * j / 8 for j in range(8)])
    sf = float(k.get("thumb_face", -1.0))                # the thumb on the knob's -Y (back) or +Y (front) face
    best = None
    # the pinch solver is touchy about its targets: every pair of k.at_search is tried and the one with both pads on
    # the knob and the least skin in the reel (any crank angle) kept
    for (tx, tz), (ix, iz) in k.get("at_search", [[k["thumb_at"], k["index_at"]]]):
        local = rig.pose()
        for f, a in k["pre_flex"].items():
            hl.set_flex(local, f, a)
        t_t = surface_point(obk, [tx, sf * 0.03, tz], [0.0, -sf, 0.0], ["reel_Knob"]) + np.array([0.0, sf * CONTACT, 0.0])
        i_t = surface_point(obk, [ix, -sf * 0.03, iz], [0.0, sf, 0.0], ["reel_Knob"]) -             np.array([0.0, sf * (CONTACT + k.get("index_gap", 0.0)), 0.0])
        Gk, pk = pinch(hl, local, obk, t_t, i_t, k["palm_dir"], k["finger_dir"],
                       i_segs=("02", "03"), x_index=k.get("index_start", [40, 60, 30]), log=log, label="left knob",
                       w_dir=tuple(k.get("w_dir", (0.6, 0.3))))
        curls = hl.curl(local, Gk, obk_all, ("middle", "ring", "pinky"))
        relax(hl, local, Gk, obk_all, log=None, fingers=('middle', 'ring', 'pinky'))
        # the pinch solver lands the pads 2-3 mm from its targets: each pad's closure set so it touches the knob
        # within +-1.2 mm and the finger stays out of the crank at every angle
        # a pad may close past the pinch's curl (share_max): the thumb stopped 1 mm short of the knob at share 1 and
        # the QA saw it 1-2 mm off over the crank's turn (limit 1.5)
        pads = [ease_pad(hl, local, Gk, obk_all, f_, ["reel_Knob"], allow=0.0009, share_max=k.get("pad_share_max", 1.0))
                for f_ in ("index", "thumb")]
        c = hl.contacts(local, Gk, obk_all)
        score = sum(max(0.0, abs(p_[2]) * 1000 - k.get("pad_ok_mm", 1.2)) for p_ in pads) * 3.0 +             max(0.0, -c["deepest"][0] - k.get("deepest_allow_mm", 0.9)) * 4.0 + sum(abs(p_[2]) * 1000 for p_ in pads) * 0.2
        # where the pads touch along the knob (its frame's x; the free end at -x): pads squeezing the knob's end cap
        # instead of its faces read as a pinch beside the knob (Codex on game round 39); pad_x_min [m, weight per mm]
        on_x, on_y = [], []
        for f_ in ("thumb", "index"):
            P_, _ = hl.skin(local, Gk, hl.hand.seg_verts[f"{f_}_03_l"])
            dd_, _ = obk.signed(P_, 0.03, ["reel_Knob"])
            on_x.append(float(P_[int(np.argmin(dd_))][0]))
            on_y.append(float(P_[int(np.argmin(dd_))][1]))
        if k.get("pad_x_min"):
            score += sum(max(0.0, k["pad_x_min"][0] - x_) * 1000 for x_ in on_x) * k["pad_x_min"][1]
        # each pad on its own face (the thumb on thumb_face's side, the index on the other, at least pad_face[0] off
        # the knob's middle plane): the pinch otherwise ended with both pads on one side or on the knob's edge
        if k.get("pad_face"):
            score += (max(0.0, k["pad_face"][0] - sf * on_y[0]) + max(0.0, k["pad_face"][0] + sf * on_y[1])) * 1000 *                 k["pad_face"][1]
        log(f"[grip] left knob at thumb ({tx}, {tz}) index ({ix}, {iz}): pads "
            f"{[round(p_[2] * 1000, 2) for p_ in pads]} mm, on the knob at x {[round(x_ * 1000, 1) for x_ in on_x]} "
            f"y {[round(y_ * 1000, 1) for y_ in on_y]} mm, "
            f"deepest {c['deepest']}, score {score:.2f}")
        if best is None or score < best[0]:
            best = (score, [m.copy() for m in local], Gk, pk, curls, c, t_t, i_t)
    _, local, Gk, pk, curls, c, t_t, i_t = best
    # the middle, ring and little fingers tucked into the palm (a loose fist under the pinch), each kept only where
    # it stays out of the reel at every crank angle: left straight, a finger sweeps the reel's body as the crank
    # turns and pokes into it on the way to and from the knob
    for f_, ang in k.get("tuck", {"middle": [85, 100, 75], "ring": [90, 105, 78], "pinky": [95, 105, 80]}).items():
        bs_ = [rig.index[f"{f_}_0{j}_l"] for j in (1, 2, 3)]
        keep = [local[b_].copy() for b_ in bs_]
        P_, _ = hl.skin(local, Gk, hl.hand.seg_verts[f"{f_}_01_l"])
        d0 = float(obk_all.signed(P_, 0.03)[0].min())
        hl.set_flex(local, f_, ang)
        P_, _ = hl.skin(local, Gk, hl.hand.seg_verts[f"{f_}_01_l"])
        d1 = float(obk_all.signed(P_, 0.03)[0].min())
        if d1 < -0.0009 and d1 < d0:
            for b_, m_ in zip(bs_, keep):
                local[b_] = m_
        else:
            curls[f_] = list(ang)
        log(f"[grip] left knob {f_} tucked: {d1 >= -0.0009 or d1 >= d0} ({d0 * 1000:.1f} -> {d1 * 1000:.1f} mm)")
    c = hl.contacts(local, Gk, obk_all)
    log(f"[grip] left knob: curls {curls}, contacts {c}")
    out["left_knob"] = pack(hl, local, Gk, dict(contacts=c, curls=curls, anchor="knob", pinch=pk,
                                                thumb_target=t_t.tolist(), index_target=i_t.tolist()))

    # left thumb and index pads on the front drag knob's rim, the hand in front of the knob (its own frame: the
    # spool group's, theta 0; +Y = forwards along the spool's axis), the palm towards the knob's face; the pinch's
    # diameter at pinch_deg round the axis (the thumb on the -dirn side)
    dsp = spec["left_drag"]
    fr = reel.part_frames(0.0)
    df = reel_in_rod @ fr["DragKnob"]
    obd = transformed(ob0, df)
    local = rig.pose()
    for f, a in dsp["pre_flex"].items():
        hl.set_flex(local, f, a)
    phi = np.radians(dsp["pinch_deg"])
    cen = reel.drag_centre.copy()
    yr = reel.drag_front - dsp["rim_back"]
    dirn = np.array([np.cos(phi), 0.0, np.sin(phi)])
    t_t = surface_point(obd, [cen[0] - 0.04 * dirn[0], yr, cen[2] - 0.04 * dirn[2]], dirn, ["reel_DragKnob"]) - dirn * CONTACT
    i_t = surface_point(obd, [cen[0] + 0.04 * dirn[0], yr, cen[2] + 0.04 * dirn[2]], -dirn, ["reel_DragKnob"]) + dirn * CONTACT
    Gd, pd = pinch(hl, local, obd, t_t, i_t, dsp["palm_dir"], dsp["finger_dir"],
                   x_index=dsp.get("index_start", [30, 40, 20]), log=log, label="left drag",
                   w_dir=tuple(dsp.get("w_dir", (0.6, 0.3))))
    # the middle, ring and little fingers curled in front of the knob (the hand turns with the knob, past the rotor
    # and the bail, which stay), checked against the reel seen from the hand at every turn angle
    for f in ("middle", "ring", "pinky"):
        hl.set_flex(local, f, dsp["tuck"])
    curls = {f: dsp["tuck"] for f in ("middle", "ring", "pinky")}
    obd_all = ac.Obstacles()
    for a in np.radians(np.arange(-dsp["turn_check_deg"], dsp["turn_check_deg"] + 1e-6, 9.0)):
        dfa = reel_in_rod @ reel.part_frames(0.0, 0.0, a)["DragKnob"]
        for name, s_, P_ in transformed(ob0, dfa).items:
            if name != "reel_DragKnob" or abs(a) < 1e-9:
                obd_all.add(name, s_, P_)
    relax(hl, local, Gd, obd_all, log=log, label='obd (all turn angles)', fingers=('middle', 'ring', 'pinky'))
    relax(hl, local, Gd, obd, allow=dsp.get("pad_in", 0.0009), log=log, label='obd pads', floor=0.7,
          fingers=('index', 'thumb'))
    # the thumb pad pressed in deeper than that (the pinch solver's compromise): put on its target again with the
    # whole thumb kept out of the reel
    c = hl.contacts(local, Gd, obd)
    if min(c[f"thumb_0{k}_l"][0] for k in (1, 2, 3)) < -dsp.get("pad_in", 0.0009) * 1000:
        th = hl.thumb_to(local, Gd, t_t - dirn * 0.0004, obd)
        log(f"[grip] left drag: thumb re-placed {th}")
    c = hl.contacts(local, Gd, obd)
    log(f"[grip] left drag: curls {curls}, contacts {c}")
    out["left_drag"] = pack(hl, local, Gd, dict(contacts=c, curls=curls, anchor="drag", pinch=pd,
                                                thumb_target=t_t.tolist(), index_target=i_t.tolist()))

    # left index pad on the bail wire's apex, pushing it over (the bail's frame, closed, at theta_pick); the thumb
    # and the other fingers relaxed
    bs = spec["left_bail"]
    fr = reel.part_frames(theta_pick, 0.0)
    bf = reel_in_rod @ fr["Bail"]
    obb = transformed(ob, bf)
    # every part of the bail group: the family reels split it by finish (hokuto c2500s: "Bail" is only the arms by the
    # roller, the wire is "Bail_polished_d1d1d6"), and the arms alone put the apex beside the roller on the right, so
    # the left hand reached round under the reel (v06 round 1: wrist flex 150 deg in cast_prep and bail_close_hand)
    V = np.concatenate([V_ for k_, (V_, F_, g_) in reel.parts.items() if k_.split("_")[0] == "Bail"])
    rr = np.linalg.norm(V[:, 1:] - 0.0, axis=1)
    # the wire's part the left hand meets first: on the outer half of the wire (not the arms), the leftmost and
    # frontmost in the reel's frame (x towards the crank, y forwards)
    Vr = V @ fr["Bail"][:3, :3].T + fr["Bail"][:3, 3]
    wire = rr > bs.get("wire_share", 0.7) * rr.max()
    score = -Vr[:, 0] + bs.get("front_weight", 0.3) * Vr[:, 1]
    apex = V[wire][np.argmax(score[wire])]
    out_dir = ac.unit(np.array([0.0, apex[1], apex[2]]))
    xcol = -out_dir
    fdir = np.asarray(bs["finger_dir"], float)
    y = ac.unit(fdir - np.dot(fdir, xcol) * xcol)
    R0 = np.column_stack([xcol, y, np.cross(xcol, y)])
    best = None
    # the hand's roll about the palm normal and its distance off the wire: the placement whose index pad reaches the
    # wire with the least skin inside the rod, the reel and the envelope (the palm used to sink into the handle)
    for roll in bs.get("roll_search_deg", [bs["roll_deg"]]):
        for pg in bs.get("palm_gap_search", [bs["palm_gap"]]):
            local = rig.pose()
            for f, a in bs["pre_flex"].items():
                hl.set_flex(local, f, a)
            R = ac.rot(xcol, np.radians(roll)) @ R0
            idx_tip_l = hl.hand.palm_local + np.array([0.0, bs["pinch_distal"], bs["pinch_thumbward"]])
            Gl = ac.M4(R, apex + out_dir * pg - R @ idx_tip_l)
            ik = hl.finger_to(local, Gl, "index", apex + out_dir * 0.0012, obb)
            for f in ("middle", "ring", "pinky"):
                hl.set_flex(local, f, bs["rest_flex"])
            relax(hl, local, Gl, obb)
            c = hl.contacts(local, Gl, obb)
            score = max(0.0, -c["deepest"][0] - 0.8) * 4.0 + max(0.0, ik["err_mm"] - 1.0) + abs(c["index_03_l"][0]) * 0.3
            if best is None or score < best[0]:
                best = (score, roll, pg, [m.copy() for m in local], Gl, ik, c)
    _, roll, pg, local, Gl, ik, c = best
    log(f"[grip] left bail: roll {roll} deg, palm {pg * 1000:.0f} mm off, index {ik}, contacts index_03 "
        f"{c['index_03_l']}, deepest {c['deepest']}")
    out["left_bail"] = pack(hl, local, Gl, dict(contacts=c, anchor="bail", apex=apex.tolist(), theta=theta_pick,
                                                roll=roll, palm_gap=pg))

    # left free: relaxed, as in the game's Idle_Loop
    local = rig.pose()
    for f, a in spec["left_free"]["flex"].items():
        hl.set_flex(local, f, a)
    out["left_free"] = pack(hl, local, np.eye(4), dict(anchor="world"))
    return out


def solve_right_seat(rig, rod, reel, spec, log=print):
    """The right hand round the reel seat; returns dict(G = rod_from_hand 4x4, local finger rotations, contacts)."""
    hs = HandSolver(rig, "r")
    reel_in_rod = reel.place_on(rod.points["ReelMount"])
    ob = rod_obstacles(rod, reel, reel_in_rod)
    local = rig.pose()
    stem_y = float(reel_in_rod[1, 3] + reel.foot[1])
    # a rough wrap to place the hand with: fingers closed part way
    pre = spec.get("pre_flex", {"index": [55, 60, 30], "middle": [60, 65, 30], "ring": [60, 65, 30], "pinky": [60, 65, 30]})
    for f, a in pre.items():
        hs.set_flex(local, f, a)
    pn_l = hs.hand.palm_normal_local
    palm_l = hs.hand.palm_local
    roll = np.radians(spec.get("palm_roll_deg", 35.0))       # where the palm lies round the handle: 0 = the right side
    # the palm's normal (pointing out of the palm, into the handle) in the rod frame: from +X (right) towards -X,
    # rolled up by `roll`
    into = -np.array([np.cos(roll), 0.0, np.sin(roll)])
    cross = np.radians(spec.get("cross_deg", 55.0))          # handle vs the hand's knuckle line (W)
    r_seat = 0.0115
    # down the palm, across the handle (the fingers' way round it): e; the knuckle line (pinky -> index) leans from the
    # handle's axis by `cross` so that the fingers point down and forwards, the wrist up and back (the forearm along
    # the butt)
    e = np.cross(into, [0.0, 1.0, 0.0])
    want = ac.unit(np.cos(cross) * np.array([0.0, 1.0, 0.0]) - np.sin(cross) * e)

    # the hand's attitude is set by construction: palm normal = into, knuckle line = want (both (W) choices)
    R = np.column_stack([-into, np.cross(want, -into), want]) if pn_l[0] < 0 else         np.column_stack([into, np.cross(want, into), want])
    axis_y = stem_y + spec.get("palm_ahead", 0.0)

    def place(along, lateral, depth):
        """The palm centre at the handle's axis point (0, axis_y + along) moved back out along -into by depth and
        sideways (round the handle, along e) by lateral."""
        c = np.array([0.0, axis_y + along, 0.0]) - into * depth + e * lateral
        return ac.M4(R, c - R @ palm_l)

    def palm_gap(G):
        P, _ = hs.skin(local, G, hs.hand.palm_ids)
        d, _ = ob.signed(P, 0.05)
        d = d[np.isfinite(d)]
        return float(np.percentile(d, 5)) if len(d) else 1.0
    lateral = spec.get("palm_lateral", 0.0)
    along = 0.0
    depth = 0.03
    for it in range(4):
        # along the rod: the middle-ring gap over the stem
        G = place(along, lateral, depth)
        jm = hs.joint(local, G, "middle_02_r")
        jr = hs.joint(local, G, "ring_02_r")
        along += stem_y - (jm[1] + jr[1]) / 2
        # depth: the palm 1 mm off the surface (bisection)
        lo, hi = 0.0, 0.06
        for _ in range(18):
            mid = 0.5 * (lo + hi)
            if palm_gap(place(along, lateral, mid)) > 0.001:
                hi = mid
            else:
                lo = mid
        depth = hi
    G = place(along, lateral, depth)
    log(f"[grip] right seat: palm {palm_gap(G) * 1000:.2f} mm off, along {along * 1000:.1f} mm, depth {depth * 1000:.1f} mm")
    # open the fingers and close them to contact, spreading middle and ring off the stem
    for f in ("index", "middle", "ring", "pinky"):
        hs.set_flex(local, f, [0, 0, 0], splay={"middle": -6.0, "ring": 6.0}.get(f, 0.0) * spec.get("splay", 1.0))
    curls = hs.curl(local, G, ob, ("index", "middle", "ring", "pinky"))
    # thumb on top of the handle, along it
    top = np.array([0.0, stem_y + spec.get("thumb_ahead", 0.035), r_seat + 0.002])
    th = hs.thumb_to(local, G, top, ob)
    relax(hs, local, G, ob, log=log, label='ob')
    c = hs.contacts(local, G, ob)
    return dict(G=G, local=local, curls=curls, thumb=th, contacts=c, stem_y=stem_y, obstacles=ob, solver=hs)

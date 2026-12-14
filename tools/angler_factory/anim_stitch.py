"""Seamless clip chains (spec chain_stitch): each clip's solve ends a little away from where the next one starts
(the pose solver, the base idle's time and the per-clip pre_move differ), 8-11 cm / 10-22 deg on the rod at the cast
chain's seams in v06r59a (hold -> prep -> cast -> bail close). The game cross-fades these in 0.12-0.15 s, which reads
as a snap. Here the head or the tail of a clip is carried onto its neighbour's boundary frame: the difference at the
seam (every joint's local rotation, the pelvis's and the rod's placement, the gear's channels) is applied in full at
the seam and faded out over `window_s` with a quintic (no speed or acceleration step where it ends).

spec:
  "chain_stitch": {"window_s": 0.45,
                   "seams": [["hold_idle", 0, "cast_prep", "head"],          # cast_prep's start onto hold_idle frame 0
                             ["cast_prep", -1, "cast_overhead_p70", "head"],  # the cast starts where the prep ends
                             ["bail_close_crank", 0, "cast_overhead_p70", "tail"], # the cast ends where bail close starts
                             ["reel_loop", "theta", "bail_close_crank", "tail"]]}  # onto the reel frame at the same crank phase
A seam [src, frame, dst, side]: dst's head (its first frame) or tail (its last frame) is carried onto src's frame
(an index, or "theta": src's frame whose crank phase matches dst's boundary frame). Seams apply in order, each on the
frames as the earlier seams left them (so a canonical frame can be shared: every cast's tail onto bail_close_crank's
first frame, bail_close_hand's head onto the same)."""
import numpy as np
from scipy.spatial.transform import Rotation

SCALARS = ("theta", "bail", "drag", "slip", "load", "bend", "left_w", "right_w")


def _fade(n, fps, window_s):
    """Weight per frame from the seam (1) to the window's end (0): quintic smoothstep's complement."""
    k = np.arange(n) / fps
    u = np.clip(k / max(window_s, 1e-6), 0.0, 1.0)
    return 1.0 - (10 * u ** 3 - 15 * u ** 4 + 6 * u ** 5)


def _rot_delta(Rsrc, Rdst):
    """Rotation taking Rdst onto Rsrc (left-multiplied, in the parent's frame), as a rotation vector."""
    return Rotation.from_matrix(Rsrc @ Rdst.T).as_rotvec()


def _blend_M(A, B, w):
    """4x4 rigid transforms blended: w = 1 gives A, 0 gives B."""
    dv = Rotation.from_matrix(A[:3, :3] @ B[:3, :3].T).as_rotvec()
    M = np.eye(4)
    M[:3, :3] = Rotation.from_rotvec(w * dv).as_matrix() @ B[:3, :3]
    M[:3, 3] = w * A[:3, 3] + (1.0 - w) * B[:3, 3]
    return M


def _arms_on_rod(rig, loc_new, loc_old, M_new, M_old, target, idx, w, twist_share=0.5, b=None, th_new=None, th_old=None):
    """The arms re-solved in the stitch window: each hand kept where it was on the rod (in the rod's frame: its own
    clip's grip blended with the seam frame's by the same weight), the elbow towards the blended pose's elbow. A plain
    blend of the joints' rotations moved the hands off the handle by up to 10 mm while the rod blended separately
    (v07a QA: ring_03_l 10.5 mm into Handle_env in the casts' first 0.4 s)."""
    import anim_core as ac
    Wt = rig.world([np.asarray(m, np.float64) for m in target["local"]])
    rel_t = {s: np.linalg.inv(target["Mrod"]) @ Wt[rig.index[f"hand_{s}"]] for s in "lr"}
    # the left hand on the crank's knob is carried in the knob's frame (it turns with the crank: in the rod's frame
    # the blend cut the knob's circle, 2-5 mm into it at the seams where the crank turns)
    knob = None
    if b is not None and th_new is not None and "theta" in target:
        def knob(M, th):
            return M @ b.reel_in_rod @ b.reel.knob_frame(float(th))
        Kt = knob(target["Mrod"], target["theta"])
        hl = rig.index["hand_l"]
        knob_t = np.linalg.norm(Wt[hl][:3, 3] - Kt[:3, 3]) < 0.09
        rel_kt = np.linalg.inv(Kt) @ Wt[hl]
        # one frame for the whole window (switching per frame at a distance jumped the hand: p35's tail, v07b)
        if knob_t:
            for f in idx:
                Wo_ = rig.world([np.asarray(m, np.float64) for m in loc_old[f]])
                if np.linalg.norm(Wo_[hl][:3, 3] - knob(M_old[f], th_old[f])[:3, 3]) >= 0.09:
                    knob_t = False
                    break
    for k, f in enumerate(idx):
        if w[k] <= 1e-6:
            continue
        Wo = rig.world([np.asarray(m, np.float64) for m in loc_old[f]])
        local = [np.asarray(m, np.float64).copy() for m in loc_new[f]]
        W = rig.world(local)
        for s in "lr":
            hi = rig.index[f"hand_{s}"]
            rel_o = np.linalg.inv(M_old[f]) @ Wo[hi]
            H = M_new[f] @ _blend_M(rel_t[s], rel_o, float(w[k]))
            if s == "l" and knob is not None and knob_t:
                Ko = knob(M_old[f], th_old[f])
                H = knob(M_new[f], th_new[f]) @ _blend_M(rel_kt, np.linalg.inv(Ko) @ Wo[hi], float(w[k]))
            pole = W[rig.index[f"lowerarm_{s}"]][:3, 3]
            # the forearm's twist taken the same turn as the blended pose's (a free solve flipped it by half a turn
            # in cast_overhead_p35's tail window: hand_l 110000 deg/s2 at 2.2 s, v07b)
            probe = [m.copy() for m in local]
            Wp = rig.world(probe)
            ref = ac.two_bone(rig, probe, Wp, f"upperarm_{s}", f"lowerarm_{s}", f"hand_{s}", W[hi][:3, 3], pole,
                              R_end=W[hi][:3, :3], twist_share=twist_share, reach=1.0)["twist"]
            Wp = rig.world(probe)
            pre = [local[rig.index[bn]].copy() for bn in (f"upperarm_{s}", f"lowerarm_{s}", f"hand_{s}")]
            ac.two_bone(rig, local, W, f"upperarm_{s}", f"lowerarm_{s}", f"hand_{s}", H[:3, 3], pole,
                        R_end=H[:3, :3], twist_share=twist_share, reach=1.0, twist_ref=ref)
            # the solve faded in from the baked arm over the window's outer part (ik_fade of the weight): the IK's
            # own forearm convention is not the bake's, and taken whole at the window's edge it jumped the arm
            # 117 deg in one frame (p35's tail, v07b); the hand's drift off the rod there is the weight's share only
            a = float(np.clip(w[k] / 0.3, 0.0, 1.0))
            a = a * a * (3.0 - 2.0 * a)
            if a < 1.0:
                for bn, P_ in zip((f"upperarm_{s}", f"lowerarm_{s}", f"hand_{s}"), pre):
                    i_ = rig.index[bn]
                    dv = Rotation.from_matrix(local[i_][:3, :3] @ P_[:3, :3].T).as_rotvec()
                    local[i_][:3, :3] = Rotation.from_rotvec(a * dv).as_matrix() @ P_[:3, :3]

            W = rig.world(local)
        loc_new[f] = np.stack(local)


def carry(fr, target, side, fps, window_s, joints, rig=None, builder=None):
    """fr (one clip's baked frames) with its head or tail carried onto `target` (a frame dict: local, Mrod, scalars)."""
    F = len(fr["t"])
    n = min(F, int(round(window_s * fps)) + 1)
    w = _fade(n, fps, window_s)
    idx = np.arange(n) if side == "head" else np.arange(F - 1, F - 1 - n, -1)
    b = idx[0]
    loc = fr["local"].astype(np.float64).copy()
    for j in list(joints) + ["pelvis_t"]:
        if j == "pelvis_t":
            continue
        dv = _rot_delta(target["local"][j][:3, :3], loc[b, j, :3, :3])
        if np.linalg.norm(dv) < 1e-9:
            continue
        R = Rotation.from_rotvec(np.outer(w, dv)).as_matrix()
        loc[idx, j, :3, :3] = R @ loc[idx, j, :3, :3]
    # every joint's translation (the pelvis moves; the others are fixed bones but keep them exact)
    dt = target["local"][:, :3, 3] - loc[b, :, :3, 3]
    loc[idx, :, :3, 3] += w[:, None, None] * dt[None]
    out = dict(fr)
    M = fr["Mrod"].astype(np.float64).copy()
    dv = _rot_delta(target["Mrod"][:3, :3], M[b, :3, :3])
    R = Rotation.from_rotvec(np.outer(w, dv)).as_matrix()
    M[idx, :3, :3] = R @ M[idx, :3, :3]
    M[idx, :3, 3] += w[:, None] * (target["Mrod"][:3, 3] - M[b, :3, 3])[None]
    out["local"] = loc
    out["Mrod"] = M
    for k in SCALARS:
        if k in fr and k in target:
            a = np.asarray(fr[k], np.float64).copy()
            d = np.asarray(target[k], np.float64) - a[b]
            if k == "theta":
                # the crank: only its phase matters at a seam (whole turns are the clip's own count)
                d = (d + np.pi) % (2 * np.pi) - np.pi
            a[idx] += np.multiply.outer(w, d) if np.ndim(d) else w * d
            out[k] = a
    if rig is not None:
        th_n = out.get("theta")
        _arms_on_rod(rig, loc, fr["local"], M, fr["Mrod"].astype(np.float64), target, idx, w, b=builder,
                     th_new=th_n, th_old=fr.get("theta"))
    out["local"] = loc.astype(fr["local"].dtype)
    return out


def frame_of(fr, i):
    d = dict(local=np.asarray(fr["local"][i], np.float64), Mrod=np.asarray(fr["Mrod"][i], np.float64))
    for k in SCALARS:
        if k in fr:
            d[k] = np.asarray(fr[k][i], np.float64)
    return d


def seam_gap(fr_a, ia, fr_b, ib):
    """Rod placement difference (cm, deg) between two frames."""
    A, B = fr_a["Mrod"][ia], fr_b["Mrod"][ib]
    cm = float(np.linalg.norm(A[:3, 3] - B[:3, 3]) * 100)
    deg = float(np.degrees(Rotation.from_matrix(A[:3, :3] @ B[:3, :3].T).magnitude()))
    return cm, deg


def stitch(baked, spec, fps, joints, log=print, rig=None, b=None):
    """baked: {clip: (frames, meta)}; modified in place by spec chain_stitch's seams (clips not baked are skipped)."""
    cs = spec.get("chain_stitch")
    if not cs:
        return
    win = float(cs.get("window_s", 0.45))
    for src, at, dst, side in cs["seams"]:
        if src not in baked or dst not in baked:
            continue
        fs, fd = baked[src][0], baked[dst][0]
        ib = 0 if side == "head" else len(fd["t"]) - 1
        if at == "theta":
            ph = (np.asarray(fs["theta"]) - float(fd["theta"][ib])) % (2 * np.pi)
            ph = np.minimum(ph, 2 * np.pi - ph)
            ia = int(np.argmin(ph))
        else:
            ia = int(at) % len(fs["t"])
        before = seam_gap(fs, ia, fd, ib)
        w = float(baked[dst][1].get("stitch_window_s", win))
        baked[dst] = (carry(fd, frame_of(fs, ia), side, fps, w, joints, rig if cs.get("arms_on_rod", True) else None, builder=b),
                      baked[dst][1])
        after = seam_gap(fs, ia, baked[dst][0], ib)
        baked[dst][1].setdefault("stitched", []).append(dict(onto=src, frame=ia, side=side, window_s=w,
                                                             rod_gap_before=[round(v, 2) for v in before]))
        log(f"[stitch] {dst} {side} onto {src}[{ia}]: rod {before[0]:.1f} cm {before[1]:.1f} deg -> "
            f"{after[0]:.2f} cm {after[1]:.2f} deg over {w:.2f} s")

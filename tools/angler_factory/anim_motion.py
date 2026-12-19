"""Project Precision, the angler V0.6: the anatomy of motion as QA (numpy, kinematics only, no skinning).

The coordinator's rules (docs/FishingEquipmentFactory/ANATOMIA_REGULY_RUCHU.md) with the limits of the spec's
qa.motion block, written before any clip was measured against them:

  A  joint ranges: elbow, forearm twist, wrist, shoulder (elevation, extension, horizontal adduction, rotation),
     fingers (MCP, PIP, DIP), thumb, knee; within static_share of the range outside the fast clips
  B  hinges (elbow, PIP, DIP, knee): the child's swing stays in the hinge plane, no twist (the elbow's twist is the
     forearm's pronation: no twist bones in the skeleton, see rom.forearm_twist_status)
  C  the elbow: under the shoulder-wrist line and not pointing in, never past the sternum; the swivel's change a
     frame; no flip; elbow speed against the wrist's; flexion and humeral rotation rates
  D  jerk of wrists, elbows, knees (third difference) against the clip's median; stop-go of the wrists
  E  the cast's order: humeral internal rotation -> elbow extension -> wrist ulnar deviation; the pelvis first
  F  the clavicle's share of the arm's elevation
  G  free fingers at rest (the thumb on the gear is measured by anim_qa.py, which skins the hand)

measure(...) takes the clip's local poses per frame (the game's smoke log can be fed the same way) and returns the
worst values with their frame and time, and the checks [(text, ok)].
"""
import numpy as np

import anim_core as ac

Y = np.array([0.0, 1.0, 0.0])
FINGERS = ("index", "middle", "ring", "pinky")


def arm_hang(sh_l, sh_r, elbow, side, hint, half_depth):
    """The held rod's arm (rule I, v06 round 41, the coordinator: an arm by the side hangs 15-35 deg from the
    vertical, the elbow at the torso's side): the upper arm's angle from the vertical (deg; world Y up), and the
    elbow's horizontal distance from the torso's side (m): outward of the shoulder joint across the body, and
    forward or back of it beyond half the chest's depth (half_depth). sh_l/sh_r the shoulder joints (upperarm_l/r),
    elbow the side's lowerarm joint, hint a horizontal direction ahead of the body (the hands from the pelvis).
    Returns (angle, distance, outward, forward)."""
    sh = sh_r if side == "r" else sh_l
    v = np.asarray(elbow, np.float64) - sh
    ang = float(np.degrees(np.arccos(np.clip(-v[1] / max(np.linalg.norm(v), 1e-9), -1.0, 1.0))))
    right = np.asarray(sh_r, np.float64) - sh_l
    right[1] = 0.0
    right /= max(np.linalg.norm(right), 1e-9)
    fwd = np.cross(right, [0.0, 1.0, 0.0])
    if fwd @ np.asarray(hint, np.float64) < 0:
        fwd = -fwd
    out = float(v @ (right if side == "r" else -right))
    ahead = float(v @ fwd)
    dist = float(np.hypot(max(0.0, out), max(0.0, abs(ahead) - half_depth)))
    return ang, dist, out, ahead


def _hinge(Rrel):
    """A joint's rotation against its rest: (flexion about local X, deg; the swing off the hinge plane, deg;
    the twist about the bone, deg)."""
    y = Rrel @ Y
    flex = np.degrees(np.arctan2(y[2], y[1]))
    off = np.degrees(np.arcsin(min(1.0, abs(float(y[0])))))
    tw = float(np.degrees(ac.twist_about(Rrel, Y)))
    tw = (tw + 180.0) % 360.0 - 180.0          # twist_about spans +-360 (the quaternion's sign): round 30 read -91 as 269
    return float(flex), float(off), float(tw)


def _swing2(Rrel):
    """(flexion: the child's direction's angle in the local Y-Z plane; abduction: its angle out of that plane, both
    deg against the rest) for the thumb's CMC and the fingers' MCP (an atan2 of x over y read 170 deg on a finger
    curled past 90)."""
    y = Rrel @ Y
    return float(np.degrees(np.arctan2(y[2], y[1]))), float(np.degrees(np.arcsin(np.clip(-y[0], -1.0, 1.0))))


def _signed(a, b, axis):
    return float(np.degrees(np.arctan2(np.dot(np.cross(a, b), axis), np.dot(a, b))))


def _least_rot(a, b):
    """The least rotation taking unit a to unit b (None at 180 deg)."""
    c = float(np.dot(a, b))
    if c < -0.999:
        return None
    ax = np.cross(a, b)
    s = np.linalg.norm(ax)
    if s < 1e-9:
        return np.eye(3)
    return ac.rot(ax, np.arctan2(s, c))


class Track:
    """The worst value of one measure over a clip: value, frame, extra text."""

    def __init__(self, sign=1.0):
        self.v, self.f, self.note, self.sign = None, -1, "", sign

    def put(self, v, f, note=""):
        if self.v is None or self.sign * v > self.sign * self.v:
            self.v, self.f, self.note = float(v), int(f), note


def measure(rig, locals_, fps, name, lim, loop=False, events=(), left_w=None, cast_window=None):
    """The clip's motion measures and checks. locals_: (n, J, 4, 4) local poses; events: times (s) of the clip's
    events (and, for a cast, its back stroke's end and forward start); left_w (n, 5) knob/butt/bail/drag/free;
    cast_window (forward stroke's start, release) in s for rule E."""
    n = len(locals_)
    dt = 1.0 / fps
    fast = name in lim["fast_clips"]
    rom = lim["rom"]
    share = 1.0 if fast else lim["static_share"]
    ix = rig.index
    Wr = rig.rest_world
    W = np.array([rig.world([np.asarray(m, np.float64) for m in loc]) for loc in locals_])
    P = W[:, :, :3, 3]
    ev_f = sorted({int(round(t * fps)) for t in events})

    def near_event(f, k):
        return any(abs(f - e) <= k for e in ev_f)

    def rel(f, j):
        return rig.rest[j][:3, :3].T @ np.asarray(locals_[f][j], np.float64)[:3, :3]

    # the hinges' flexion side at rest (the rest pose is the T-pose with the palms down, the elbows' creases forward)
    pal = {s: Wr[ix[f"hand_{s}"]][:3, :3] @ np.array([-1.0 if s == "r" else 1.0, 0.0, 0.0]) for s in "lr"}

    def side_sign(j, want):
        return 1.0 if float(np.dot(Wr[j][:3, 2], want)) >= 0.0 else -1.0
    sg = {}
    for s in "lr":
        sg[f"lowerarm_{s}"] = side_sign(ix[f"lowerarm_{s}"], np.array([0.0, 0.0, 1.0]))
        sg[f"calf_{s}"] = side_sign(ix[f"calf_{s}"], np.array([0.0, 0.0, -1.0]))
        for fn in FINGERS:
            for k in (1, 2, 3):
                b = f"{fn}_0{k}_{s}"
                sg[b] = side_sign(ix[b], pal[s])
    thorax0 = Wr[ix["spine_03"]][:3, :3]

    T = {}

    def tk(key, sign=1.0):
        if key not in T:
            T[key] = Track(sign)
        return T[key]

    # ---- per-frame angles
    ang = {s: dict(flex=np.zeros(n), rot=np.full(n, np.nan), dev=np.zeros(n), wfl=np.zeros(n)) for s in "lr"}
    knee = {s: np.zeros(n) for s in "lr"}
    pv_all = {s: np.zeros((n, 3)) for s in "lr"}
    h_all = {s: np.zeros(n) for s in "lr"}
    out_all = {s: np.zeros(n) for s in "lr"}
    up_t = np.zeros((n, 3))
    Rup = {s: np.zeros((n, 3, 3)) for s in "lr"}
    for f in range(n):
        Rt = W[f, ix["spine_03"], :3, :3] @ thorax0.T
        lef, up, fwd = Rt[:, 0], Rt[:, 1], Rt[:, 2]
        up_t[f] = up
        loc = [np.asarray(m, np.float64) for m in locals_[f]]
        for s in "lr":
            out_d = -lef if s == "r" else lef
            S, E, H = P[f, ix[f"upperarm_{s}"]], P[f, ix[f"lowerarm_{s}"]], P[f, ix[f"hand_{s}"]]
            Rup[s][f] = Rt.T @ W[f, ix[f"upperarm_{s}"], :3, :3]
            # A, B: the elbow
            fl, off, tw = _hinge(rel(f, ix[f"lowerarm_{s}"]))
            fl *= sg[f"lowerarm_{s}"]
            ang[s]["flex"][f] = fl
            tk(f"elbow_flex_{s}").put(fl, f)
            tk(f"elbow_hyper_{s}", -1.0).put(fl, f)
            tk(f"elbow_off_{s}").put(off, f)
            tk(f"forearm_twist_{s}").put(abs(tw), f, f"{tw:+.0f}")
            # A: the wrist
            wf, wd = ac.wrist_angles(rig, loc, s)
            ang[s]["dev"][f], ang[s]["wfl"][f] = wd, wf
            # A: the shoulder (the humerus in the thorax's frame)
            u = ac.unit(E - S)
            x, yv, z = float(np.dot(u, out_d)), float(np.dot(u, up)), float(np.dot(u, fwd))
            elev = float(np.degrees(np.arccos(np.clip(-yv, -1.0, 1.0))))
            tk(f"sh_elev_{s}").put(elev, f)
            if yv <= 0.0:
                tk(f"sh_ext_{s}").put(float(np.degrees(np.arctan2(max(0.0, -z), -yv))), f)
            if elev >= rom["shoulder_hadd_from_elev"]:
                tk(f"sh_hadd_{s}").put(float(np.degrees(np.arctan2(z, x))), f, f"elev {elev:.0f}")
            fo = ac.unit(H - E)
            if fl >= rom["rot_min_flex"]:
                Rl = _least_rot(-up, u)
                if Rl is not None:
                    nref = Rl @ fwd
                    fp = fo - np.dot(fo, u) * u
                    if np.linalg.norm(fp) > 1e-6:
                        r_ = _signed(ac.unit(nref - np.dot(nref, u) * u), ac.unit(fp), u) * (1.0 if s == "r" else -1.0)
                        ang[s]["rot"][f] = r_
                        tk(f"sh_extrot_{s}").put(r_, f)
                        tk(f"sh_introt_{s}", -1.0).put(r_, f)
            # C: the elbow off the shoulder-wrist line
            w_ = ac.unit(H - S)
            foot = S + np.dot(E - S, w_) * w_
            offv = E - foot
            h = float(np.linalg.norm(offv))
            pv = offv / max(h, 1e-9)
            pv_all[s][f], h_all[s][f] = pv, h
            out_all[s][f] = float(np.dot(pv, out_d))
            if h >= lim["elbow"]["line_min_m"]:
                if H[1] < S[1]:
                    tk(f"el_above_{s}").put(float(pv[1]), f)
                tk(f"el_inward_{s}").put(-out_all[s][f], f)
            tk(f"el_sternum_{s}", -1.0).put(float(np.dot(E - P[f, ix["spine_03"]], out_d)) * 100.0, f)
            # A, B, G: fingers
            free = left_w is not None and s == "l" and float(left_w[f][4]) >= 0.99
            for fn in FINGERS:
                j1, j2, j3 = (ix[f"{fn}_0{k}_{s}"] for k in (1, 2, 3))
                R1 = rel(f, j1)
                m_f, m_a = _swing2(R1)
                m_f *= sg[f"{fn}_01_{s}"]
                tk(f"mcp_{s}").put(m_f, f, fn)
                tk(f"mcp_hyper_{s}", -1.0).put(m_f, f, fn)
                tk(f"mcp_abd_{s}").put(abs(m_a), f, fn)
                p_f, p_off, p_tw = _hinge(rel(f, j2))
                d_f, d_off, d_tw = _hinge(rel(f, j3))
                p_f *= sg[f"{fn}_02_{s}"]
                d_f *= sg[f"{fn}_03_{s}"]
                tk(f"pip_{s}").put(p_f, f, fn)
                tk(f"pip_hyper_{s}", -1.0).put(p_f, f, fn)
                tk(f"dip_{s}").put(d_f, f, fn)
                tk(f"dip_hyper_{s}", -1.0).put(d_f, f, fn)
                tk(f"finger_off_{s}").put(max(p_off, d_off, abs(p_tw), abs(d_tw)), f, fn)
                if free:
                    ff = lim["free_fingers"]
                    bad = []
                    if not ff["mcp"][0] <= m_f <= ff["mcp"][1]:
                        bad.append(f"MCP {m_f:.0f}")
                    if not ff["pip"][0] <= p_f <= ff["pip"][1]:
                        bad.append(f"PIP {p_f:.0f}")
                    if not ff["dip"][0] <= d_f <= ff["dip"][1]:
                        bad.append(f"DIP {d_f:.0f}")
                    if abs(m_a) > ff["abd"]:
                        bad.append(f"spread {m_a:.0f}")
                    if abs(d_f - 2.0 / 3.0 * p_f) > ff["dip_pip"]:
                        bad.append(f"DIP {d_f:.0f} vs 2/3 PIP {p_f:.0f}")
                    tk(f"free_{s}").put(float(len(bad)), f, f"{fn}: {', '.join(bad)}" if bad else "")
            # A: the thumb (by size)
            t1, t2, t3 = (ix[f"thumb_0{k}_{s}"] for k in (1, 2, 3))
            c_f, c_a = _swing2(rel(f, t1))
            tk(f"thumb_cmc_{s}").put(max(abs(c_f) / rom["thumb_cmc"][0], abs(c_a) / rom["thumb_cmc"][1]), f,
                                     f"flex {c_f:.0f} abd {c_a:.0f}")
            tk(f"thumb_mcp_{s}").put(abs(_hinge(rel(f, t2))[0]), f)
            tk(f"thumb_ip_{s}").put(abs(_hinge(rel(f, t3))[0]), f)
            # A, B: the knee
            k_f, k_off, k_tw = _hinge(rel(f, ix[f"calf_{s}"]))
            k_f *= sg[f"calf_{s}"]
            knee[s][f] = k_f
            tk(f"knee_max_{s}").put(k_f, f)
            tk(f"knee_min_{s}", -1.0).put(k_f, f)
            tk(f"knee_off_{s}").put(max(k_off, abs(k_tw)), f)
            # F: the clavicle
            if elev >= lim["clavicle"]["judge_from_deg"]:
                c = ac.unit(S - P[f, ix[f"clavicle_{s}"]])
                c0 = ac.unit(Wr[ix[f"upperarm_{s}"]][:3, 3] - Wr[ix[f"clavicle_{s}"]][:3, 3])
                rise = float(np.degrees(np.arcsin(np.clip(np.dot(c, up), -1, 1)) - np.arcsin(np.clip(c0[1], -1, 1))))
                ratio = rise / (elev - lim["clavicle"]["from_deg"])
                tk(f"clav_lo_{s}", -1.0).put(ratio, f, f"rise {rise:.1f} at elevation {elev:.0f}")
                tk(f"clav_hi_{s}").put(ratio, f, f"rise {rise:.1f} at elevation {elev:.0f}")

    # ---- C: continuity and speeds (central differences; loops wrap)
    def diff1(x):
        if loop:
            return (np.roll(x, -1, 0) - np.roll(x, 1, 0)) / (2.0 * dt)
        g = np.gradient(x, dt, axis=0)
        return g

    el = lim["elbow"]
    rng = range(n) if loop else range(1, n)
    for s in "lr":
        Hs = P[:, ix[f"hand_{s}"]]
        Es = P[:, ix[f"lowerarm_{s}"]]
        Ss = P[:, ix[f"upperarm_{s}"]]
        vH = np.linalg.norm(diff1(Hs), axis=1)
        vE = np.linalg.norm(diff1(Es), axis=1)
        for f in range(n):
            tk(f"el_speed_{s}").put(float(vE[f] - (el["speed_ratio"] * vH[f] + el["speed_add_ms"])), f,
                                    f"elbow {vE[f]:.2f} m/s, wrist {vH[f]:.2f} m/s")
        for f in rng:
            g = f - 1
            if h_all[s][f] < el["line_min_m"] or h_all[s][g] < el["line_min_m"]:
                continue
            u = ac.unit(Hs[f] - Ss[f])
            q = pv_all[s][g] - np.dot(pv_all[s][g], u) * u
            if np.linalg.norm(q) < 1e-6:
                continue
            d = abs(_signed(ac.unit(q), pv_all[s][f], u))
            spd = np.linalg.norm(Hs[f] - Hs[g]) / dt
            lim_d = el["swivel_slow_deg"] if spd < el["fast_hand_ms"] else el["swivel_fast_deg"]
            tk(f"swivel_{s}").put(d / lim_d, f, f"{d:.1f} deg a frame, wrist {spd:.2f} m/s (limit {lim_d})")
        o = out_all[s]
        k = el["flip_frames"]
        for f in range(n):
            for g in range(f + 1, min(n, f + k + 1)):
                if h_all[s][f] >= el["line_min_m"] and h_all[s][g] >= el["line_min_m"] and \
                        ((o[f] >= el["flip_out"] and o[g] <= -el["flip_out"]) or (o[f] <= -el["flip_out"] and o[g] >= el["flip_out"])):
                    tk(f"flip_{s}").put(1.0, g, f"side {o[f]:+.2f} -> {o[g]:+.2f} from frame {f}")
        fr_ = np.abs(diff1(ang[s]["flex"]))
        for f in range(n):
            tk(f"flex_rate_{s}").put(float(fr_[f]), f)
        if fast:
            rr = ang[s]["rot"]
            ok_ = ~np.isnan(rr)
            for f in range(1, n):
                if ok_[f] and ok_[f - 1]:
                    tk(f"rot_rate_{s}").put(abs(rr[f] - rr[f - 1]) / dt, f)

    # ---- D: jerk and stop-go
    jk = lim["jerk"]
    pts = {f"{b}_{s}": ix[f"{b}_{s}"] for s in "lr" for b in ("hand", "lowerarm", "calf")}
    for key, j in pts.items():
        x = P[:, j]
        if loop:
            j3 = np.linalg.norm(np.roll(x, -2, 0) - 3 * np.roll(x, -1, 0) + 3 * x - np.roll(x, 1, 0), axis=1)
            fr3 = np.arange(n)
        else:
            if n < 4:
                continue
            j3 = np.linalg.norm(x[3:] - 3 * x[2:-1] + 3 * x[1:-2] - x[:-3], axis=1)
            fr3 = np.arange(1, n - 2)
        med = float(np.median(j3))
        for v, f in zip(j3, fr3):
            if v > jk["ratio"] * med and v * 1000.0 > jk["floor_mm"] and not near_event(int(f), jk["event_frames"]):
                tk(f"jerk_{key}").put(float(v / max(med, 1e-12)), int(f),
                                      f"{v * 1000:.2f} mm third difference = {v / dt ** 3:.0f} m/s^3, median {med * 1000:.3f} mm")
    w = max(1, int(round(jk["stop_go_window_s"] * fps)))
    for s in "lr":
        v = np.linalg.norm(diff1(P[:, ix[f"hand_{s}"]]), axis=1)
        vs = (np.roll(v, 1) + v + np.roll(v, -1)) / 3.0 if loop else np.convolve(np.pad(v, 1, mode="edge"), np.ones(3) / 3.0, "valid")
        for i in range(n):
            a, b = (i - 1) % n, (i + 1) % n
            if not loop and (i == 0 or i == n - 1):
                continue
            if vs[i] > vs[a] or vs[i] > vs[b] or near_event(i, jk["event_frames"]):
                continue
            L = [vs[(i - k) % n] for k in range(1, w + 1) if loop or i - k >= 0]
            R = [vs[(i + k) % n] for k in range(1, w + 1) if loop or i + k < n]
            if not L or not R:
                continue
            pk = min(max(L), max(R))
            if pk >= jk["stop_go_peak_ms"] and vs[i] <= jk["stop_go_dip"] * pk:
                tk(f"stopgo_{s}").put(float(pk - vs[i]), i, f"wrist {vs[i]:.2f} m/s between peaks {max(L):.2f} and {max(R):.2f}")

    # ---- E: the cast's order (the right arm)
    order = None
    if cast_window is not None:
        t0, t_rel = cast_window
        a0, a1 = int(round(t0 * fps)), min(n - 1, int(round((t_rel + lim["cast_order"]["after_release_s"]) * fps)))
        if a1 > a0 + 2:
            ext_rate = -diff1(ang["r"]["flex"])
            uln_rate = -diff1(ang["r"]["dev"])
            rr = ang["r"]["rot"].copy()
            rr = np.where(np.isnan(rr), np.nan, rr)
            int_rate = np.full(n, -np.inf)
            for f in range(1, n - 1):
                if not np.isnan(rr[f - 1]) and not np.isnan(rr[f + 1]):
                    int_rate[f] = -(rr[f + 1] - rr[f - 1]) / (2 * dt)
            seg = slice(a0, a1 + 1)
            te = a0 + int(np.argmax(ext_rate[seg]))
            tw_ = a0 + int(np.argmax(uln_rate[seg]))
            ts = a0 + int(np.argmax(int_rate[seg])) if np.isfinite(int_rate[seg]).any() else -1
            Rr = Rup["r"]
            om = np.zeros(n)
            for f in range(1, n):
                om[f] = np.degrees(np.arccos(np.clip((np.trace(Rr[f - 1].T @ Rr[f]) - 1) / 2, -1, 1))) / dt
            vp = np.linalg.norm(diff1(P[:, ix["pelvis"]]), axis=1)

            def onset(x):
                xs = x[seg]
                pk = float(np.max(xs))
                if pk <= 0:
                    return -1
                return a0 + int(np.argmax(xs >= lim["cast_order"]["onset"] * pk))
            order = dict(shoulder=ts, elbow=te, wrist=tw_, pelvis_onset=onset(vp), shoulder_onset=onset(om))

    # ---- checks
    chk = []
    worst = {}

    def at(t_):
        return f"frame {t_.f}, {t_.f * dt:.2f} s" + (f", {t_.note}" if t_.note else "")

    def need(ok, text, key=None):
        chk.append((text, bool(ok)))
        if key and key in T and T[key].f >= 0:
            worst[key] = dict(frame=T[key].f, t=round(T[key].f * dt, 3), value=round(T[key].v, 3), note=T[key].note, ok=bool(ok))

    def g(key):
        return T[key].v if key in T and T[key].v is not None else None

    sh = share
    for s in "lr":
        v = g(f"elbow_flex_{s}")
        need(v <= sh * rom["elbow_flex"][1], f"A {s} elbow flexion {v:.0f} <= {sh * rom['elbow_flex'][1]:.0f} ({at(T[f'elbow_flex_{s}'])})", f"elbow_flex_{s}")
        v = g(f"elbow_hyper_{s}")
        need(v >= rom["elbow_flex"][0], f"A {s} elbow no hyperextension: {v:.1f} >= {rom['elbow_flex'][0]} ({at(T[f'elbow_hyper_{s}'])})", f"elbow_hyper_{s}")
        v = g(f"elbow_off_{s}")
        need(v <= rom["elbow_off_hinge"], f"B {s} elbow in its hinge plane, off {v:.1f} <= {rom['elbow_off_hinge']} deg ({at(T[f'elbow_off_{s}'])})", f"elbow_off_{s}")
        v = g(f"forearm_twist_{s}")
        need(v <= sh * min(rom["forearm_twist"]), f"A {s} forearm twist {v:.0f} <= {sh * min(rom['forearm_twist']):.0f} ({at(T[f'forearm_twist_{s}'])})", f"forearm_twist_{s}")
        fl_, ex_, ra_, ul_ = rom["wrist"]
        if fast and name.startswith("cast_"):
            ul_ = rom["wrist_cast_ulnar"]
        wf, wd = ang[s]["wfl"], ang[s]["dev"]
        for key_, arr, cap, txt in ((f"wr_flex_{s}", wf, sh * fl_, "flexion"), (f"wr_ext_{s}", -wf, sh * ex_, "extension"),
                                    (f"wr_rad_{s}", wd, sh * ra_, "radial"), (f"wr_uln_{s}", -wd, sh * ul_, "ulnar")):
            f_ = int(np.argmax(arr))
            tk(key_).put(float(arr[f_]), f_)
            need(arr[f_] <= cap, f"A {s} wrist {txt} {arr[f_]:.1f} <= {cap:.1f} ({at(T[key_])})", key_)
        v = g(f"sh_elev_{s}")
        need(v <= sh * rom["shoulder_elev"], f"A {s} shoulder elevation {v:.0f} <= {sh * rom['shoulder_elev']:.0f} ({at(T[f'sh_elev_{s}'])})", f"sh_elev_{s}")
        if g(f"sh_ext_{s}") is not None:
            v = g(f"sh_ext_{s}")
            need(v <= sh * rom["shoulder_ext"], f"A {s} shoulder extension {v:.0f} <= {sh * rom['shoulder_ext']:.0f} ({at(T[f'sh_ext_{s}'])})", f"sh_ext_{s}")
        if g(f"sh_hadd_{s}") is not None:
            v = g(f"sh_hadd_{s}")
            need(v <= sh * rom["shoulder_hadd"], f"A {s} shoulder horizontal adduction {v:.0f} <= {sh * rom['shoulder_hadd']:.0f} ({at(T[f'sh_hadd_{s}'])})", f"sh_hadd_{s}")
        if g(f"sh_extrot_{s}") is not None:
            v = g(f"sh_extrot_{s}")
            need(v <= sh * rom["shoulder_rot"][0], f"A {s} shoulder external rotation {v:.0f} <= {sh * rom['shoulder_rot'][0]:.0f} ({at(T[f'sh_extrot_{s}'])})", f"sh_extrot_{s}")
            v = g(f"sh_introt_{s}")
            need(-v <= sh * rom["shoulder_rot"][1], f"A {s} shoulder internal rotation {-v:.0f} <= {sh * rom['shoulder_rot'][1]:.0f} ({at(T[f'sh_introt_{s}'])})", f"sh_introt_{s}")
        for key_, cap, txt in ((f"mcp_{s}", sh * rom["mcp"][1], "MCP flexion"), (f"pip_{s}", sh * rom["pip"][1], "PIP flexion"),
                               (f"dip_{s}", sh * rom["dip"][1], "DIP flexion"), (f"mcp_abd_{s}", sh * rom["mcp_abd"], "MCP abduction"),
                               (f"thumb_mcp_{s}", sh * rom["thumb_mcp"], "thumb MCP"), (f"thumb_ip_{s}", sh * rom["thumb_ip"], "thumb IP")):
            v = g(key_)
            need(v <= cap, f"A {s} {txt} {v:.0f} <= {cap:.0f} ({at(T[key_])})", key_)
        v = g(f"thumb_cmc_{s}")
        need(v <= sh, f"A {s} thumb CMC {v:.2f} of its range <= {sh} ({at(T[f'thumb_cmc_{s}'])})", f"thumb_cmc_{s}")
        for key_, low, txt in ((f"mcp_hyper_{s}", rom["mcp"][0], "MCP"), (f"pip_hyper_{s}", rom["pip"][0], "PIP"),
                               (f"dip_hyper_{s}", rom["dip"][0], "DIP")):
            v = g(key_)
            need(v >= low, f"A {s} {txt} no hyperextension past {-low}: {v:.1f} ({at(T[key_])})", key_)
        v = g(f"finger_off_{s}")
        need(v <= rom["finger_off_hinge"], f"B {s} PIP/DIP in their hinge planes, off/twist {v:.1f} <= {rom['finger_off_hinge']} ({at(T[f'finger_off_{s}'])})", f"finger_off_{s}")
        deep = name in rom["knee_deep_clips"]
        lo, hi = (-rom["knee_hyper"], rom["knee_deep"]) if deep else tuple(rom["knee_stand"])
        v1, v0 = g(f"knee_max_{s}"), g(f"knee_min_{s}")
        need(v1 <= hi, f"A {s} knee flexion {v1:.0f} <= {hi} ({at(T[f'knee_max_{s}'])})", f"knee_max_{s}")
        need(v0 >= lo, f"A {s} knee flexion {v0:.0f} >= {lo} ({at(T[f'knee_min_{s}'])})", f"knee_min_{s}")
        v = g(f"knee_off_{s}")
        need(v <= rom["knee_off_hinge"], f"B {s} knee in its hinge plane, off/twist {v:.1f} <= {rom['knee_off_hinge']} ({at(T[f'knee_off_{s}'])})", f"knee_off_{s}")
        # C
        if g(f"el_above_{s}") is not None:
            v = g(f"el_above_{s}")
            need(v <= el["above_line"], f"C1 {s} elbow under the shoulder-wrist line: up part {v:.2f} <= {el['above_line']} ({at(T[f'el_above_{s}'])})", f"el_above_{s}")
        if g(f"el_inward_{s}") is not None:
            v = g(f"el_inward_{s}")
            need(v <= el["inward"], f"C1 {s} elbow not pointing in: inward part {v:.2f} <= {el['inward']} ({at(T[f'el_inward_{s}'])})", f"el_inward_{s}")
        v = g(f"el_sternum_{s}")
        need(v >= 0.0, f"C1 {s} elbow on its own side of the sternum: {v:.1f} cm ({at(T[f'el_sternum_{s}'])})", f"el_sternum_{s}")
        if g(f"swivel_{s}") is not None:
            v = g(f"swivel_{s}")
            need(v <= 1.0, f"C2 {s} swivel change a frame: {v:.2f} of its limit ({at(T[f'swivel_{s}'])})", f"swivel_{s}")
        need(g(f"flip_{s}") is None, f"C2 {s} no flip of the elbow's side" + (f" ({at(T[f'flip_{s}'])})" if g(f"flip_{s}") is not None else ""), f"flip_{s}")
        v = g(f"el_speed_{s}")
        need(v <= 0.0, f"C3 {s} elbow speed <= {el['speed_ratio']} x wrist + {el['speed_add_ms']}: excess {v:+.2f} m/s ({at(T[f'el_speed_{s}'])})", f"el_speed_{s}")
        cap = el["flex_rate_fast"] if fast else el["flex_rate"]
        v = g(f"flex_rate_{s}")
        need(v <= cap, f"C4 {s} elbow flexion rate {v:.0f} <= {cap} deg/s ({at(T[f'flex_rate_{s}'])})", f"flex_rate_{s}")
        if fast and g(f"rot_rate_{s}") is not None:
            v = g(f"rot_rate_{s}")
            need(v <= el["shoulder_rot_rate_fast"], f"C4 {s} humeral rotation rate {v:.0f} <= {el['shoulder_rot_rate_fast']} deg/s ({at(T[f'rot_rate_{s}'])})", f"rot_rate_{s}")
        # F
        if g(f"clav_lo_{s}") is not None:
            v0, v1 = g(f"clav_lo_{s}"), g(f"clav_hi_{s}")
            c_ = lim["clavicle"]["share"]
            need(v0 >= c_[0], f"F {s} clavicle share of the elevation {v0:.2f} >= {c_[0]} ({at(T[f'clav_lo_{s}'])})", f"clav_lo_{s}")
            need(v1 <= c_[1], f"F {s} clavicle share of the elevation {v1:.2f} <= {c_[1]} ({at(T[f'clav_hi_{s}'])})", f"clav_hi_{s}")
        # G
        if g(f"free_{s}") is not None:
            v = g(f"free_{s}")
            need(v == 0, f"G {s} free fingers at rest" + (f" ({at(T[f'free_{s}'])})" if v else ""), f"free_{s}")
        # D: stop-go
        if g(f"stopgo_{s}") is not None:
            need(False, f"D {s} wrist step-stop-step ({at(T[f'stopgo_{s}'])})", f"stopgo_{s}")
    for key in pts:
        if g(f"jerk_{key}") is not None:
            need(False, f"D jerk of {key} {g(f'jerk_{key}'):.1f}x the clip's median ({at(T[f'jerk_{key}'])})", f"jerk_{key}")
    if order:
        need(order["wrist"] >= order["elbow"], f"E cast: wrist's peak (frame {order['wrist']}) not before the elbow's (frame {order['elbow']})")
        if order["shoulder"] >= 0:
            need(order["shoulder"] <= order["elbow"], f"E cast: humeral rotation's peak (frame {order['shoulder']}) not after the elbow's (frame {order['elbow']})")
        need(order["pelvis_onset"] <= order["shoulder_onset"], f"E cast: the pelvis starts (frame {order['pelvis_onset']}) before the shoulder (frame {order['shoulder_onset']})")
    # the worst elbow moment for the motion strips: the largest share of a C/D elbow limit
    cand = []
    for s in "lr":
        if g(f"swivel_{s}") is not None:
            cand.append((g(f"swivel_{s}"), T[f"swivel_{s}"].f, s, "swivel"))
        v = g(f"el_speed_{s}")
        cand.append(((v + el["speed_ratio"]) / el["speed_ratio"], T[f"el_speed_{s}"].f, s, "elbow speed"))
        cap = el["flex_rate_fast"] if fast else el["flex_rate"]
        cand.append((g(f"flex_rate_{s}") / cap, T[f"flex_rate_{s}"].f, s, "flexion rate"))
        if g(f"jerk_lowerarm_{s}") is not None:
            cand.append((g(f"jerk_lowerarm_{s}") / jk["ratio"], T[f"jerk_lowerarm_{s}"].f, s, "elbow jerk"))
        if g(f"flip_{s}") is not None:
            cand.append((99.0, T[f"flip_{s}"].f, s, "flip"))
    wv, wf, ws, wk = max(cand)
    res = dict(worst=worst, order=order, worst_elbow=dict(frame=int(wf), t=round(wf * dt, 3), side=ws, what=wk, share=round(float(wv), 3)))
    return res, chk

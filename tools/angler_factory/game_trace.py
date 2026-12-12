"""Project Precision, the game's elbow trace measured against the clips' own anatomy limits (spec qa.motion).

The angler smoke (unity/Assets/Scripts/Game/Smoke.Angler.cs) writes elbow_trace_fp.csv (the first person: the clips
carried onto the game's rod by the runtime grips, GripRight / PinchKnob) and elbow_trace_npc.csv (an angler by the water:
his clips and their crossfades): every frame's joints in world space (AnglerMotion.Trace). This reads them and applies the
rules that joint positions decide (docs/FishingEquipmentFactory/ANATOMIA_REGULY_RUCHU.md):

  A  elbow flexion within its range (85 % in a held pose, the whole range in a cast or the strike)
  C1 the elbow under the shoulder-wrist line and never pointing in
  C2 the swivel's change per frame (4 deg slow / 12 deg fast hand at 30 fps, scaled by the frame's time), no flips
  C3 the elbow no faster than 1.2 x the wrist + 0.1 m/s
  C4 the elbow's flexion rate (1200 deg/s in a cast, 250 elsewhere)
  D  jerk of the hand and the forearm (third differences) against the median of the same pose, outside pose changes
  I  the heights of a held rod: the elbows under the shoulders, the right hand by the hip (holding, reeling, fighting)
  G  the game against the factory (the extended control, 2026-12-12; limits in the spec's qa.game):
     G1 the pose = the clip: hands and elbows against the pelvis, in the body's frame, against the factory clip at the
        same clip time (--build: the factory build the game's clips came from), in frames one clip plays alone
     G2 transitions without jumps: a joint's speed at a pose change against the speeds round it
     G3 every game pose plays its own clip (after it has lasted settle_s)
     G4 every game pose shows up in the traces (all of them taken together)
     G5 first person: the hands in the view while holding, reeling and fighting, the camera clear of the arms
     G6 the rod's pitch in the game within the posture rule P1 of the clip's group (hold, fight)

Frames are split into runs where the frame time jumps (a screenshot's capture) or the body is moved (the smoke's
placements); speeds use each frame's own time. Hyperextension, the hinge plane and the forearm's twist need the bones'
turns, not their places: the clips' QA covers them (the runtime grips move the arm's joints only through Reach, a two-bone
IK whose elbow stays in its plane).

    python -I tools/angler_factory/game_trace.py SPEC TRACE.csv [TRACE2.csv ...] [--out report.json]
"""
import argparse
import csv
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from anim_build import resolve  # noqa: E402
import anim_motion as am  # noqa: E402

FAST_POSES = ("Cast", "Strike")
JOINTS = ("pelvis", "spine_03", "neck_01", "clavicle_l", "upperarm_l", "lowerarm_l", "hand_l", "clavicle_r",
          "upperarm_r", "lowerarm_r", "hand_r")


# the gear's assembly per frame (AnglerMotion.GearError, game round 56): the reel's foot from the rod's ReelMount and the reel's
# turn against the rod, the crank from its HandlePivot and off its axis, the knob off its circle, the bail from its BailPivot and
# off its axis
GEAR_COLS = ("mount_mm", "mount_deg", "crank_mm", "crank_deg", "knob_mm", "bail_mm", "bail_deg")
GEAR_TEXT = {"mount_mm": "M0 the reel's foot on the rod's ReelMount", "mount_deg": "M0 the reel turned as the rod",
             "crank_mm": "M0 the crank on its HandlePivot", "crank_deg": "M0 the crank turning only about its axis",
             "knob_mm": "M0 the knob on its circle round the crank's axis", "bail_mm": "M0 the bail on its BailPivot",
             "bail_deg": "M0 the bail turning only about its axis"}


def unit(v):
    n = np.linalg.norm(v, axis=-1, keepdims=True)
    return v / np.maximum(n, 1e-12)


def load(path):
    rows = list(csv.DictReader(open(path, encoding="utf-8")))
    t = np.array([float(r["t"]) for r in rows])
    frame = np.array([int(r["frame"]) for r in rows])
    pose = [r["pose"] for r in rows]
    clips = [r["clips"] for r in rows]
    # Unity's left-handed world to the factory's right-handed one (x mirrored)
    P = {j: np.array([[-float(r[f"{j}_x"]), float(r[f"{j}_y"]), float(r[f"{j}_z"])] for r in rows]) for j in JOINTS}
    # (2026-12-12 traces) the rod's frame, the camera and the hands on the screen
    for j in ("rod", "rodup", "cam"):
        if rows and f"{j}_x" in rows[0]:
            P[j] = np.array([[-float(r[f"{j}_x"]), float(r[f"{j}_y"]), float(r[f"{j}_z"])] for r in rows])
    for j in ("hr_vx", "hr_vy", "hl_vx", "hl_vy", "tip_mm") + GEAR_COLS:
        if rows and j in rows[0]:
            P[j] = np.array([float(r[j]) for r in rows])
    return t, frame, pose, clips, P


POSE_CLIPS = {"Hold": ("hold_idle",), "Reel": ("reel_loop",), "CastPrep": ("cast_prep",), "Cast": ("cast_overhead_", "cast_side_"),
              "BailCloseCrank": ("bail_close_crank", "bail_close_hand"), "Strike": ("strike",), "FightHold": ("fight_hold",),
              "FightPump": ("fight_pump",), "Land": ("land_hand",), "DragTighten": ("drag_tighten",), "DragLoosen": ("drag_loosen",)}
GROUP = {"Hold": "hold", "Reel": "hold", "BailCloseCrank": "hold", "DragTighten": "hold", "DragLoosen": "hold",
         "FightHold": "fight", "FightPump": "fight"}


def clip_parts(s):
    """'a:1.000@0.52|b:0.2@1.1' -> [(name, weight, time or None)]."""
    out = []
    for part in s.split("|"):
        if ":" not in part:
            continue
        nm, rest = part.split(":", 1)
        w, _, tm = rest.partition("@")
        out.append((nm, float(w), float(tm) if tm else None))
    return out


def body_frame(P, i):
    """The body's axes at frame i from the joints: up along the spine, his left across the clavicles, forward."""
    up = P["neck_01"][i] - P["pelvis"][i]
    up = up / np.linalg.norm(up)
    lat = P["clavicle_l"][i] - P["clavicle_r"][i]
    lat = lat - (lat @ up) * up
    lat = lat / np.linalg.norm(lat)
    return np.array([lat, up, np.cross(lat, up)])


def game_checks(paths, lim, build):
    """G1-G6 over every trace; returns {key: worst} like measure()."""
    gl = lim.get("game")
    if not gl:
        return {}
    worst = {}

    def put(key, v, note, where):
        if key not in worst or v > worst[key]["value"]:
            worst[key] = dict(value=round(float(v), 3), note=note, **where)
    fac = None
    if build:
        import anim_build as ab_
        spec = json.load(open(ab_.resolve(gl["spec"]), encoding="utf-8")) if gl.get("spec") else None
        z = np.load(os.path.join(build, "frames.npz"))
        meta = json.load(open(os.path.join(build, "clips.json"), encoding="utf-8"))["clips"]
        fac = dict(z=z, meta=meta, spec=spec, cache={})
    seen = set()
    for path in paths:
        t, frame, pose, clips, P = load(path)
        n = len(t)
        tag = os.path.basename(path)
        fp = "_fp" in tag
        who = "fp" if fp else "world" if "_world" in tag else "npc"
        view_only = fp and any("_world" in os.path.basename(q) for q in paths)
        seen.update(pose)

        def at(i):
            return dict(trace=tag, frame=int(frame[i]), t=round(float(t[i]), 3), pose=pose[i], clips=clips[i])
        since = np.zeros(n)
        for i in range(1, n):
            since[i] = 0.0 if pose[i] != pose[i - 1] else since[i - 1] + max(t[i] - t[i - 1], 0.0)
        # G3: the pose's own clip
        for i in range(n):
            parts = clip_parts(clips[i])
            if since[i] < gl["settle_s"] or not parts or pose[i] not in POSE_CLIPS:
                continue
            top = max(parts, key=lambda x: x[1])
            ok = top[0].startswith(POSE_CLIPS[pose[i]])
            put(f"G3 every pose plays its own clip ({who})", 0.0 if ok else 1.0, f"{pose[i]} plays {top[0]}", at(i))
        # G2: transitions
        J = ("hand_l", "hand_r", "lowerarm_l", "lowerarm_r")
        dt = np.diff(t)
        sp = np.zeros(n)
        for i in range(1, n):
            if dt[i - 1] > 0:
                sp[i] = max(np.linalg.norm(P[j][i] - P[j][i - 1]) for j in J) / dt[i - 1]
        jump = np.r_[0.0, np.linalg.norm(np.diff(P["pelvis"], axis=0), axis=1)] > 0.25
        for i in range(1, n):
            if pose[i] == pose[i - 1] or jump[i] or dt[i - 1] <= 0 or dt[i - 1] > 0.5:
                continue
            w0, w1 = max(1, i - gl["around_frames"]), min(n, i + gl["around_frames"] + 1)
            ref = [sp[k] for k in range(w0, w1) if abs(k - i) > 1 and not jump[k]]
            if not ref:
                continue
            cap = gl["transition_ratio"] * max(ref) + gl["transition_add_ms"]
            put(f"G2 no jump at a pose change ({who})", sp[i] - cap,
                f"{pose[i - 1]} -> {pose[i]}: {sp[i]:.2f} m/s against {max(ref):.2f} round it", at(i))
        # G5: first person framing
        if fp and "hr_vx" in P:
            for i in range(n):
                if pose[i] not in GROUP or since[i] < gl["settle_s"]:
                    continue
                for hv in ("hr", "hl"):
                    x, y = P[f"{hv}_vx"][i], P[f"{hv}_vy"][i]
                    out_ = 1.0 if np.isnan(x) else max(0.0, -x, x - 1.0, -y, y - 1.0)
                    put(f"G5 first person: the {'right' if hv == 'hr' else 'left'} hand in the view while holding/reeling/fighting",
                        out_, f"screen {x:.2f}, {y:.2f}", at(i))
                d = min(np.linalg.norm(P[j][i] - P["cam"][i]) for j in ("hand_l", "hand_r", "lowerarm_l", "lowerarm_r"))
                put("G5 first person: the camera clear of the arms", gl["camera_clear_m"] - d, f"{d * 100:.0f} cm to the nearest arm joint", at(i))
        # G6: the rod's pitch
        if "rodup" in P and not view_only:
            for i in range(n):
                g = GROUP.get(pose[i])
                if g is None or since[i] < gl["settle_s"] or g not in lim["posture_pitch"]:
                    continue
                u = P["rodup"][i]
                if np.isnan(u).any():
                    continue
                pitch = np.degrees(np.arcsin(np.clip(u[1] / max(np.linalg.norm(u), 1e-9), -1, 1)))
                lo, hi = lim["posture_pitch"][g]
                put(f"G6 rod pitch in the game within [{lo}, {hi}] deg of the {g} clips ({who})",
                    max(lo - pitch, pitch - hi), f"pitch {pitch:.0f} deg", at(i))
        # G1: the pose against the factory clip at the same time
        if fac is not None and not view_only:
            import anim_build as ab_
            if "rig" not in fac["cache"]:
                fac["cache"]["rig"] = ab_.Builder(fac["spec"], build, False).rig if fac["spec"] else None
            rig = fac["cache"]["rig"]
            for i in range(n):
                parts = clip_parts(clips[i])
                if rig is None or len(parts) != 1 or parts[0][1] < 0.999 or parts[0][2] is None:
                    continue
                nm, _, tm = parts[0]
                if f"{nm}|local" not in fac["z"].files:
                    continue
                m_ = fac["meta"][nm]
                L = m_["length"]
                tt = tm % L if m_.get("loop") else min(tm, L)
                k = min(int(round(tt * m_.get("fps", 30))), len(fac["z"][f"{nm}|t"]) - 1)
                key = (nm, k)
                if key not in fac["cache"]:
                    W = rig.world([np.asarray(x, np.float64) for x in fac["z"][f"{nm}|local"][k]])
                    Q = {j: W[rig.index[j]][:3, 3] for j in JOINTS}
                    fac["cache"][key] = Q
                Q = fac["cache"][key]
                Bg, Bf = body_frame(P, i), body_frame({j: [Q[j]] for j in JOINTS}, 0)
                dev = 0.0
                for j in ("hand_l", "hand_r", "lowerarm_l", "lowerarm_r"):
                    a_ = Bg @ (P[j][i] - P["pelvis"][i])
                    b_ = Bf @ (Q[j] - Q["pelvis"])
                    d = float(np.linalg.norm(a_ - b_))
                    if d > dev:
                        dev, wj = d, j
                put(f"G1 the pose = the clip: hands and elbows against the pelvis within {gl['pose_m'] * 100:.0f} cm ({who})",
                    dev - gl["pose_m"], f"{wj} {dev * 100:.1f} cm off {nm} at {tt:.2f} s", at(i))
        # M0: the gear's assembly in every frame of every clip and transition (the coordinator, 2026-12-12: the user saw a
        # reel off its rod); a trace without the columns is a failure, never a pass
        ml = lim.get("gear")
        if ml:
            for c in GEAR_COLS:
                cap = ml["mm"] if c.endswith("_mm") else ml["deg"]
                unit_ = "mm" if c.endswith("_mm") else "deg"
                key = f"{GEAR_TEXT[c]} within {cap:g} {unit_} ({who})"
                if c not in P:
                    put(key, 1e3, "not measured: the trace has no gear columns", at(0))
                    continue
                v = P[c]
                if np.isnan(v).all():
                    put(key, 1e3, "not measured: no factory gear on this body", at(0))
                    continue
                i = int(np.nanargmax(v))
                put(key, float(v[i]) - cap, f"{v[i]:.2f} {unit_}", at(i))
        # T0: the line's tip (the physics') = the tip this body shows, in every frame (the coordinator, 2026-12-12: a
        # rod turned by the pose solver must not leave the line and the float hanging off another tip); the player's
        # bodies only (an angler by the water has no line physics); a trace without the column fails
        if who in ("fp", "world"):
            cap = float(gl.get("tip_mm", 10.0))
            key = f"T0 the line's tip on the shown rod tip within {cap:g} mm ({who})"
            if "tip_mm" not in P:
                put(key, 1e3, "not measured: the trace has no tip columns", at(0))
            elif np.isnan(P["tip_mm"]).all():
                put(key, 1e3, "not measured: no tip on this body", at(0))
            else:
                v = P["tip_mm"]
                i = int(np.nanargmax(v))
                put(key, float(v[i]) - cap, f"{v[i]:.1f} mm", at(i))
    missing = [p for p in POSE_CLIPS if p not in seen]
    put("G4 every game pose shows up in the traces", float(len(missing)), "missing: " + (", ".join(missing) or "none"),
        dict(trace="all", frame=-1, t=0.0, pose="", clips=""))
    return worst


def measure(path, lim):
    t, frame, pose, clips, P = load(path)
    n = len(t)
    dt = np.diff(t)
    med_dt = float(np.median(dt[dt > 0])) if (dt > 0).any() else 1.0 / 30
    # runs: no frame-time jump (a capture), no teleport (pelvis > 0.25 m in a frame), the same frame count stepping by 1
    brk = np.zeros(n, bool)
    brk[0] = True
    jump = np.linalg.norm(np.diff(P["pelvis"], axis=0), axis=1)
    brk[1:] = (dt > 2.5 * med_dt) | (dt <= 0) | (jump > 0.25) | (np.diff(frame) != 1)
    run = np.cumsum(brk) - 1
    el, jk, rom = lim["elbow"], lim["jerk"], lim["rom"]
    share = lim["static_share"]
    # the thorax's frame from the joints: up along the spine to the neck, his left across the clavicles
    up = unit(P["neck_01"] - P["spine_03"])
    lat = unit(P["clavicle_l"] - P["clavicle_r"])
    lat = unit(lat - np.sum(lat * up, 1, keepdims=True) * up)
    fwd = np.cross(lat, up)
    worst = {}

    def put(key, v, i, note=""):
        if key not in worst or v > worst[key]["value"]:
            worst[key] = dict(value=round(float(v), 3), frame=int(frame[i]), t=round(float(t[i]), 3), pose=pose[i],
                              clips=clips[i], note=note)

    fast = np.array([p in FAST_POSES for p in pose])
    j3all = {}
    for s in "lr":
        S, E, H = P[f"upperarm_{s}"], P[f"lowerarm_{s}"], P[f"hand_{s}"]
        out_d = -lat if s == "r" else lat
        a = unit(S - E)
        b = unit(H - E)
        flex = 180.0 - np.degrees(np.arccos(np.clip(np.sum(a * b, 1), -1, 1)))
        w_ = unit(H - S)
        foot = S + np.sum((E - S) * w_, 1, keepdims=True) * w_
        off = E - foot
        h = np.linalg.norm(off, axis=1)
        pv = off / np.maximum(h, 1e-9)[:, None]
        upv = np.sum(pv * up, 1)
        outv = np.sum(pv * out_d, 1)
        for i in range(n):
            sh = 1.0 if fast[i] else share
            put(f"A {s} elbow flexion over {sh:.2f} x {rom['elbow_flex'][1]}", flex[i] - sh * rom["elbow_flex"][1], i,
                f"flex {flex[i]:.0f}")
            if h[i] >= el["line_min_m"]:
                if H[i, 1] < S[i, 1]:
                    put(f"C1 {s} elbow above the shoulder-wrist line (up part over {el['above_line']})",
                        upv[i] - el["above_line"], i, f"up part {upv[i]:.2f}")
                put(f"C1 {s} elbow pointing in (inward part over {el['inward']})", -outv[i] - el["inward"], i,
                    f"inward part {-outv[i]:.2f}")
        for i in range(1, n):
            if brk[i]:
                continue
            d_ = max(t[i] - t[i - 1], 1e-4)
            k30 = d_ * 30.0                                  # the frame's length in 30 fps frames
            vH = np.linalg.norm(H[i] - H[i - 1]) / d_
            vE = np.linalg.norm(E[i] - E[i - 1]) / d_
            put(f"C3 {s} elbow speed over 1.2 x wrist + 0.1", vE - (el["speed_ratio"] * vH + el["speed_add_ms"]), i,
                f"elbow {vE:.2f} m/s, wrist {vH:.2f} m/s")
            rate = abs(flex[i] - flex[i - 1]) / d_
            lr = el["flex_rate_fast"] if fast[i] else el["flex_rate"]
            put(f"C4 {s} elbow flexion rate over its limit", rate - lr, i, f"{rate:.0f} deg/s (limit {lr})")
            if h[i] >= el["line_min_m"] and h[i - 1] >= el["line_min_m"]:
                u = w_[i]
                q = pv[i - 1] - np.dot(pv[i - 1], u) * u
                if np.linalg.norm(q) > 1e-6:
                    cosd = np.clip(np.dot(unit(q), pv[i]), -1, 1)
                    d = float(np.degrees(np.arccos(cosd)))
                    lim_d = (el["swivel_slow_deg"] if vH < el["fast_hand_ms"] else el["swivel_fast_deg"]) * k30
                    put(f"C2 {s} swivel change a frame (share of its limit)", d / max(lim_d, 1e-6) - 1.0, i,
                        f"{d:.1f} deg in {d_ * 1000:.0f} ms, wrist {vH:.2f} m/s (limit {lim_d:.1f})")
            # flips: the elbow from one side to the other within flip_frames (30 fps)
            if h[i] >= el["line_min_m"]:
                for g in range(max(0, i - el["flip_frames"]), i):
                    if run[g] == run[i] and h[g] >= el["line_min_m"] and t[i] - t[g] <= el["flip_frames"] / 30.0 + 1e-6 and \
                            ((outv[g] >= el["flip_out"] and outv[i] <= -el["flip_out"]) or
                             (outv[g] <= -el["flip_out"] and outv[i] >= el["flip_out"])):
                        put(f"C2 {s} elbow flip", 1.0, i, f"side {outv[g]:+.2f} -> {outv[i]:+.2f}")
        # D: jerk (third differences over 4 frames of one run with near-even frame times), m/s^3
        for name_, X in ((f"hand_{s}", H), (f"lowerarm_{s}", E)):
            vals = []
            for i in range(3, n):
                if run[i - 3] != run[i]:
                    continue
                d4 = t[i - 2:i + 1] - t[i - 3:i]
                if d4.max() > 1.5 * d4.min():
                    continue
                dd = float(np.mean(d4))
                j3 = np.linalg.norm(X[i] - 3 * X[i - 1] + 3 * X[i - 2] - X[i - 3]) / dd ** 3
                vals.append((j3, i - 1))
            j3all[name_] = vals
    # I: the heights of a held rod (qa.motion.height): the elbows at least elbow_below_shoulder_m under the shoulders and
    # the right hand no higher than hand_r_above_pelvis_m over the pelvis in the frames a holding, reeling or fighting
    # clip carries alone (the user on game round 54: elbows lifted towards the shoulders, the reel at the chest)
    hl = lim.get("height")
    if hl:
        for i in range(n):
            top = clips[i].split("|")[0].split(":")
            if len(clips[i].split("|")) > 1 or top[0] not in hl["clips"] or pose[i] in FAST_POSES:
                continue
            for s in "lr":
                if "upperarm_vertical_max_deg" in hl:
                    # the angle rule (v06 round 41): the upper arm from the vertical and the elbow at the torso's side
                    hint = 0.5 * (P["hand_l"][i] + P["hand_r"][i]) - P["pelvis"][i]
                    hint[1] = 0.0
                    a_, dd_, o_, fw_ = am.arm_hang(P["upperarm_l"][i], P["upperarm_r"][i], P[f"lowerarm_{s}"][i], s, hint,
                                                   hl["chest_half_depth_m"])
                    put(f"I {s} upper arm within {hl['upperarm_vertical_max_deg']:.0f} deg of the vertical",
                        a_ - hl["upperarm_vertical_max_deg"], i, f"{a_:.0f} deg; elbow {o_ * 100:.1f} cm out, {fw_ * 100:.1f} cm ahead")
                    put(f"I {s} elbow within {hl['elbow_side_max_m'] * 100:.0f} cm of the torso's side", dd_ - hl["elbow_side_max_m"],
                        i, f"{dd_ * 100:.1f} cm ({o_ * 100:.1f} out, {fw_ * 100:.1f} ahead)")
                    continue
                below = P[f"upperarm_{s}"][i, 1] - P[f"lowerarm_{s}"][i, 1]
                put(f"I {s} elbow at least {hl['elbow_below_shoulder_m']} m under the shoulder", hl["elbow_below_shoulder_m"] - below,
                    i, f"{below * 100:.1f} cm under it")
            hr = P["hand_r"][i, 1] - P["pelvis"][i, 1]
            lim_h = hl["hand_r_above_pelvis_m"].get(top[0], hl["hand_r_above_pelvis_m"]["default"])
            put("I right hand no higher over the pelvis than its clip's limit", hr - lim_h, i,
                f"{hr * 100:.1f} cm over the pelvis (limit {lim_h * 100:.0f})")
    pose_change = set()
    for i in range(1, n):
        if pose[i] != pose[i - 1]:
            pose_change.update(range(i - 3, i + 4))
    floor = jk["floor_mm"] / 1000.0 * 30.0 ** 3
    for name_, vals in j3all.items():
        if not vals:
            continue
        # against the median of the same pose (a cast's jerk beside a still hold's would always stand out)
        meds = {p_: float(np.median([v for v, i in vals if pose[i] == p_])) for p_ in {pose[i] for _, i in vals}}
        for v, i in vals:
            if i in pose_change:
                continue
            med = meds[pose[i]]
            if v > floor:
                put(f"D jerk of {name_} over {jk['ratio']} x its pose's median", v / max(med, 1e-9) - jk["ratio"], i,
                    f"{v:.0f} m/s^3, median {med:.0f}")
    checks = [(k, w["value"] <= 0.0, w) for k, w in sorted(worst.items())]
    return dict(path=path, frames=n, runs=int(run[-1] + 1) if n else 0, frame_ms=round(med_dt * 1000, 1),
                poses=sorted(set(pose)), checks=[dict(what=k, ok=ok, **w) for k, ok, w in checks])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("spec")
    ap.add_argument("traces", nargs="+")
    ap.add_argument("--out", default="")
    ap.add_argument("--build", default="", help="the factory build the game's clips came from (G1)")
    a = ap.parse_args()
    full = json.load(open(resolve(a.spec), encoding="utf-8"))
    lim = full["qa"]["motion"]
    res, fails = [], 0
    # with the player's world body traced (elbow_trace_world.csv: the clips 1:1, what every camera but the player's
    # own sees), the first-person body draws only in the player's view: the posture rules (I, G1, G6) judge the world
    # body, the first person's framing G5
    world = any("_world" in os.path.basename(p) for p in a.traces)
    for p in a.traces:
        view_only = world and "_fp" in os.path.basename(p)
        r = measure(p, dict(lim, height=None) if view_only else lim)
        if view_only:
            r["note"] = "the first-person body (drawn only in the player's view): rule I left to the world body"
        res.append(r)
        print(f"== {os.path.basename(p)}: {r['frames']} frames in {r['runs']} runs, {r['frame_ms']} ms a frame, poses {r['poses']}")
        for c in r["checks"]:
            fails += not c["ok"]
            print(f"   {'ok  ' if c['ok'] else 'FAIL'} {c['what']}: worst {c['value']:+.3f} at frame {c['frame']} "
                  f"({c['t']:.2f} s, {c['pose']}, {c['clips']}) {c['note']}")
    if full["qa"].get("game"):
        glim = dict(full["qa"])
        glim["game"] = dict(full["qa"]["game"], spec=a.spec)
        glim["posture_pitch"] = full["qa"].get("posture", {}).get("P", {}).get("rod_pitch_deg", {})
        glim["gear"] = lim.get("gear")
        g = game_checks(a.traces, glim, a.build)
        print("== the game against the factory (G)")
        for k, w in sorted(g.items()):
            ok = w["value"] <= 0.0
            fails += not ok
            print(f"   {'ok  ' if ok else 'FAIL'} {k}: worst {w['value']:+.3f} ({w['trace']}, frame {w['frame']}, {w['t']:.2f} s, {w['pose']}, {w['clips']}) {w['note']}")
        res.append(dict(path="game", checks=[dict(what=k, ok=w["value"] <= 0.0, **w) for k, w in sorted(g.items())]))
    if a.out:
        json.dump(res, open(a.out, "w", encoding="utf-8"), indent=1)
    print(f"[game_trace] {fails} FAIL")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()

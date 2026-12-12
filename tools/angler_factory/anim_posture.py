"""Project Precision, the angler V0.6: the extended control (2026-12-12): posture against the user's reference, the
hands on the gear from the joints, the reel's mechanics and the clips' timing (numpy kinematics, no skinning).

    python -I anim_posture.py SPEC BUILD [--clips a,b] [--out DIR]

Reads BUILD/frames.npz and clips.json and writes DIR/anim_posture.json + .md (DIR = BUILD); exit 1 on a FAIL. Limits
in the spec's qa.posture, written from the reference (wedkarz_obrot_co_15_stopni, wzor_sheet_postawa / zarzut50 /
zarzut100, the user's rules of 2026-12-11, docs/FishingEquipmentFactory/ANATOMIA_REGULY_RUCHU.md) before any clip was
measured against them. The rows of the coverage matrix (KONTROLA_POKRYCIE.md) name each check by its code:

  P  posture: rod pitch and yaw, the butt under the forearm, shoulders not shrugged, torso lean (forwards, sideways),
     the head's gaze (pitch, towards the rod), feet apart and staggered, hips between the feet, the reel ahead of the
     pelvis, the free hand loose by the thigh
  K  the hands on the gear (joints): the right thumb on top of the handle, the reel's leg between the middle and the
     ring finger, the thumb against the index finger round the crank knob, the line clear of the body, the rod
     above the ground
  M  the reel: the crank forwards only (every clip), the bail open/closed with the events, the drag knob the right
     way, the index finger on the line from the pick-up to the release, the rotor following the crank
  T  timing: release at the rod's fastest swing, bail_closed where the bail closes, hook_set at the strike's fastest
     lift, grab where the left hand stops; loops' seams; one-shot clips starting and ending at rest
"""
import argparse
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import anim_build as ab  # noqa: E402

Z = np.array([0.0, 0.0, 1.0])
UP = np.array([0.0, 1.0, 0.0])


def unit(v):
    n = np.linalg.norm(v, axis=-1, keepdims=True)
    return v / np.maximum(n, 1e-12)


def seg_dist(p, a, b):
    """Distance of points p (n, 3) from the segment a-b."""
    ab_ = b - a
    t = np.clip(((p - a) @ ab_) / max(float(ab_ @ ab_), 1e-12), 0.0, 1.0)
    return np.linalg.norm(p - (a + t[:, None] * ab_), axis=1)


def deg(x):
    return float(np.degrees(x))


class Clip:
    """One clip's world joints, rod frames and channels."""

    def __init__(self, b, z, name, meta):
        self.name, self.meta = name, meta
        self.local = z[f"{name}|local"]
        self.n = len(self.local)
        self.t = z[f"{name}|t"]
        self.Mrod = z[f"{name}|Mrod"].astype(np.float64)
        self.bend = z[f"{name}|bend"]
        self.theta, self.bail, self.drag = z[f"{name}|theta"], z[f"{name}|bail"], z[f"{name}|drag"]
        self.left_w, self.right_w = z[f"{name}|left_w"], z[f"{name}|right_w"]
        self.fps = meta.get("fps", 30)
        rig = b.rig
        self.W = np.array([rig.world([np.asarray(m, np.float64) for m in loc]) for loc in self.local])
        self.ix = rig.index
        self.rest = rig.world(rig.pose())

    def p(self, j):
        return self.W[:, self.ix[j], :3, 3]

    def fwd_of(self, j, axis=Z):
        """The bone's turn from the rest applied to the figure's forward (+Z at rest), per frame."""
        R0 = self.rest[self.ix[j]][:3, :3]
        return np.einsum("nij,j->ni", self.W[:, self.ix[j], :3, :3], R0.T @ axis)

    def at(self, f):
        return f"frame {int(f)}, {float(self.t[int(f)]):.2f} s"


def torso_dist(c, root, P):
    """Per frame: the rod's butt from the belly/hip, a capsule pelvis-spine_02 of radius P.torso_radius_m."""
    r = float(P.get("torso_radius_m", 0.12))
    a, b_ = c.p("pelvis"), c.p("spine_02")
    return np.array([seg_dist(root[f:f + 1], a[f], b_[f])[0] for f in range(len(root))]) - r


def butt_limit(P, name):
    """P3's limit for clip `name` (m): butt_forearm_max_m is one number, or {clip: m, ..., "default": m} (the user,
    2026-12-12: "Dolnik obok, 13 cm": 13 cm in the hold, the reel and the drag, 10 cm in the fight, the butt pressed to
    the forearm)."""
    v = P["butt_forearm_max_m"]
    return float(v.get(name, v["default"])) if isinstance(v, dict) else float(v)


def measure(b, c, lim):
    """The clip's checks: [(code, text, ok)] and the measures."""
    name, n = c.name, c.n
    out, ms = [], {}
    kind = c.meta.get("kind")
    groups = lim["groups"]
    grp = next((g for g, names in groups.items() if name in names), "other")

    def need(code, ok, text):
        out.append((code, text, bool(ok)))

    def worst(vals, hi=True):
        f = int(np.argmax(vals) if hi else np.argmin(vals))
        return float(vals[f]), f

    pel = c.p("pelvis")
    body_f = unit(c.fwd_of("pelvis") * np.array([1.0, 0.0, 1.0]))
    body_l = np.cross(UP, body_f)               # the figure's left (+X at rest)
    rod_o = c.Mrod[:, :3, 3]
    rod_y = unit(c.Mrod[:, :3, 1])
    static = grp in ("hold", "fight")

    # ---- P: posture
    P = lim["P"]
    pitch = np.degrees(np.arcsin(np.clip(rod_y[:, 1], -1, 1)))
    yaw = np.degrees(np.arctan2(np.einsum("ni,ni->n", rod_y, body_l), np.einsum("ni,ni->n", rod_y, body_f)))
    ms["rod_pitch_deg"] = [round(float(pitch.min()), 1), round(float(pitch.max()), 1)]
    ms["rod_yaw_deg"] = [round(float(yaw.min()), 1), round(float(yaw.max()), 1)]
    if grp in P["rod_pitch_deg"]:
        lo, hi = P["rod_pitch_deg"][grp]
        v0, f0 = worst(pitch, False)
        v1, f1 = worst(pitch, True)
        need("P1", v0 >= lo and v1 <= hi, f"P1 rod pitch {v0:.0f}..{v1:.0f} deg in [{lo}, {hi}] ({c.at(f0 if v0 < lo else f1)})")
    if static:
        v, f = worst(np.abs(yaw))
        need("P2", v <= P["rod_yaw_max_deg"], f"P2 rod yaw off the body's forward {v:.0f} <= {P['rod_yaw_max_deg']} deg ({c.at(f)})")
        root = np.einsum("nij,j->ni", c.Mrod[:, :3, :3], b.rod.points["RodRoot"]) + rod_o
        d = np.array([seg_dist(root[f:f + 1], c.p("lowerarm_r")[f], c.p("hand_r")[f])[0] for f in range(n)])
        v, f = worst(d)
        ms["butt_from_forearm_cm"] = round(v * 100, 1)
        bl = butt_limit(P, name)
        bt = (P.get("butt_torso_max_m") or {}).get(name)
        if bt is None:
            need("P3", v <= bl, f"P3 the butt under the right forearm: {v * 100:.1f} <= {bl * 100:.0f} cm ({c.at(f)})")
        else:
            # the second anchor (the coordinator standing in for the user, 2026-12-12/13, to be confirmed in the
            # morning): in the fight the butt rests on the forearm OR on the belly/hip; a frame passes on either
            dt_ = torso_dist(c, root, P)
            ex = np.minimum(d - bl, dt_ - bt)
            f = int(np.argmax(ex))
            ms["butt_from_torso_cm"] = round(float(dt_[f]) * 100, 1)
            need("P3", ex[f] <= 0.0, f"P3 the butt at the right forearm or the belly/hip: {d[f] * 100:.1f} <= {bl * 100:.0f} cm "
                 f"or {dt_[f] * 100:.1f} <= {bt * 100:.0f} cm ({c.at(f)})")
        for s in "lr":
            rise = (c.p(f"upperarm_{s}")[:, 1] - c.p("neck_01")[:, 1]) - (c.rest[c.ix[f"upperarm_{s}"]][1, 3] - c.rest[c.ix["neck_01"]][1, 3])
            cap = P["shrug_max_m"][grp]
            v, f = worst(rise)
            ms[f"shrug_{s}_cm"] = round(v * 100, 1)
            need("P4", v <= cap, f"P4 {s} shoulder not shrugged: {v * 100:.1f} <= {cap * 100:.0f} cm over the rest against the neck ({c.at(f)})")
    th_ax = unit(c.p("neck_01") - pel)
    lean_f = np.degrees(np.arcsin(np.clip(np.einsum("ni,ni->n", th_ax, body_f), -1, 1)))
    lean_s = np.degrees(np.arcsin(np.clip(np.einsum("ni,ni->n", th_ax, body_l), -1, 1)))
    rest_lean = deg(np.arcsin(unit(c.rest[c.ix["neck_01"]][:3, 3] - c.rest[c.ix["pelvis"]][:3, 3]) @ Z))
    lean_f = lean_f - rest_lean
    ms["lean_fwd_deg"] = [round(float(lean_f.min()), 1), round(float(lean_f.max()), 1)]
    if grp in P["lean_fwd_deg"]:
        lo, hi = P["lean_fwd_deg"][grp]
        v0, f0 = worst(lean_f, False)
        v1, f1 = worst(lean_f, True)
        need("P5", v0 >= lo and v1 <= hi, f"P5 torso lean forwards {v0:.0f}..{v1:.0f} deg in [{lo}, {hi}] ({c.at(f0 if v0 < lo else f1)})")
        v, f = worst(np.abs(lean_s))
        need("P5", v <= P["lean_side_max_deg"], f"P5 torso lean sideways {v:.0f} <= {P['lean_side_max_deg']} deg ({c.at(f)})")
    if static:
        hf = c.fwd_of("Head")
        hp = np.degrees(np.arcsin(np.clip(hf[:, 1], -1, 1)))
        lo, hi = P["head_pitch_deg"][grp] if kind != "drag" else P["head_pitch_deg"]["drag"]
        v0, f0 = worst(hp, False)
        v1, f1 = worst(hp, True)
        need("P6", v0 >= lo and v1 <= hi, f"P6 head pitch {v0:.0f}..{v1:.0f} deg in [{lo}, {hi}] ({c.at(f0 if v0 < lo else f1)})")
        hh = unit(hf * np.array([1.0, 0.0, 1.0]))
        rh = unit(rod_y * np.array([1.0, 0.0, 1.0]))
        a = np.degrees(np.arccos(np.clip(np.einsum("ni,ni->n", hh, rh), -1, 1)))
        v, f = worst(a)
        ms["gaze_off_rod_deg"] = round(v, 1)
        need("P6", v <= P["gaze_rod_max_deg"], f"P6 the gaze along the rod (sideways) {v:.0f} <= {P['gaze_rod_max_deg']} deg ({c.at(f)})")
    fl, fr = c.p("foot_l"), c.p("foot_r")
    dv = (fl - fr) * np.array([1.0, 0.0, 1.0])
    width = np.linalg.norm(dv, axis=1)
    stagger = np.abs(np.einsum("ni,ni->n", dv, body_f))
    ms["feet_m"] = round(float(width.mean()), 3)
    ms["stagger_m"] = round(float(stagger.mean()), 3)
    lo, hi = P["feet_apart_m"]
    need("P7", width.min() >= lo and width.max() <= hi, f"P7 feet apart {width.min():.2f}..{width.max():.2f} m in [{lo}, {hi}]")
    if static:
        lo, hi = P["stagger_m"]
        need("P7", stagger.min() >= lo and stagger.max() <= hi, f"P7 feet staggered {stagger.min():.2f}..{stagger.max():.2f} m fore and aft in [{lo}, {hi}]")
    u = np.einsum("ni,ni->n", (pel - fr) * np.array([1.0, 0.0, 1.0]), dv) / np.maximum(np.einsum("ni,ni->n", dv, dv), 1e-9)
    lo, hi = P["hips_between"]
    v0, f0 = worst(u, False)
    v1, f1 = worst(u, True)
    ms["hips_share"] = [round(v0, 2), round(v1, 2)]
    need("P8", v0 >= lo and v1 <= hi, f"P8 hips between the feet: share {v0:.2f}..{v1:.2f} in [{lo}, {hi}] ({c.at(f0 if v0 < lo else f1)})")
    if grp in P["reel_ahead_m"]:
        reel = np.einsum("nij,j->ni", c.Mrod[:, :3, :3], b.reel_in_rod[:3, 3]) + rod_o
        ah = np.einsum("ni,ni->n", reel - pel, body_f)
        lo, hi = P["reel_ahead_m"][grp]
        v0, f0 = worst(ah, False)
        v1, f1 = worst(ah, True)
        ms["reel_ahead_cm"] = [round(v0 * 100, 1), round(v1 * 100, 1)]
        need("P9", v0 >= lo and v1 <= hi, f"P9 reel ahead of the pelvis {v0 * 100:.0f}..{v1 * 100:.0f} cm in [{lo * 100:.0f}, {hi * 100:.0f}] ({c.at(f0 if v0 < lo else f1)})")
    free = c.left_w[:, 4] >= 0.99
    if free.any() and kind != "land":
        hl = c.p("hand_l")
        sp = np.r_[0.0, np.linalg.norm(np.diff(hl, axis=0), axis=1) * c.fps]
        still = free & (sp < P["free_still_ms"])
        if still.any():
            h = hl[:, 1] - pel[:, 1]
            side = np.linalg.norm((hl - c.p("thigh_l")) * np.array([1.0, 0.0, 1.0]), axis=1)
            lo, hi = P["free_hand_over_pelvis_m"]
            bad = still & ((h < lo) | (h > hi) | (side > P["free_hand_thigh_m"]))
            f = int(np.argmax(bad)) if bad.any() else int(np.argmax(still))
            need("P10", not bad.any(), f"P10 free left hand loose by the thigh: {h[f] * 100:.0f} cm over the pelvis in [{lo * 100:.0f}, {hi * 100:.0f}], "
                 f"{side[f] * 100:.0f} <= {P['free_hand_thigh_m'] * 100:.0f} cm from the thigh ({c.at(f)})")

    # ---- K: the hands on the gear (joints, the rod frame)
    K = lim["K"]
    inv = np.linalg.inv(c.Mrod)

    def in_rod(pts):
        return np.einsum("nij,nj->ni", inv[:, :3, :3], pts) + inv[:, :3, 3]
    seat = c.right_w[:, 0] >= 0.99 if c.right_w.shape[1] else np.zeros(n, bool)
    if seat.any():
        # the thumb's pad (its distal phalanx's middle: what lies on the handle; the tip curls on past it)
        th = in_rod(0.5 * (c.p("thumb_03_r") + c.p("thumb_04_leaf_r")))
        ang = np.degrees(np.arctan2(np.abs(th[:, 0]), th[:, 2]))
        v, f = worst(np.where(seat, ang, -1.0))
        ms["thumb_from_top_deg"] = round(v, 1)
        need("K1", v <= K["thumb_top_max_deg"], f"K1 right thumb's pad on top of the handle: {v:.0f} <= {K['thumb_top_max_deg']} deg round the axis from the top ({c.at(f)})")
        legy = lim["_leg_y"]
        mid = 0.5 * (in_rod(c.p("middle_01_r")) + in_rod(c.p("middle_02_r")))
        ring = 0.5 * (in_rod(c.p("ring_01_r")) + in_rod(c.p("ring_02_r")))
        tol = K["leg_tol_m"]
        bad_m = seat & (mid[:, 1] < legy[1] - tol)
        bad_r = seat & (ring[:, 1] > legy[0] + tol)
        f = int(np.argmax(bad_m | bad_r)) if (bad_m | bad_r).any() else int(np.argmax(seat))
        ms["leg_gap_mm"] = [round(float(mid[f, 1] * 1000), 1), round(float(ring[f, 1] * 1000), 1), [round(v * 1000, 1) for v in legy]]
        need("K2", not (bad_m | bad_r).any(),
             f"K2 the reel's leg between the middle and the ring finger: middle {mid[f, 1] * 1000:.0f} mm >= leg front {legy[1] * 1000:.0f}, "
             f"ring {ring[f, 1] * 1000:.0f} mm <= leg back {legy[0] * 1000:.0f} (along the rod, tolerance {tol * 1000:.0f}; {c.at(f)})")
    knob = c.left_w[:, 0] >= 0.99
    if knob.any():
        kc = np.array([(c.Mrod[f] @ b.reel_in_rod @ b.reel.knob_frame(float(c.theta[f])))[:3, 3] for f in range(n)])
        # the pads (the distal phalanges' middles) round the knob's axis, in its cross-section: the tips curl on past
        # the pads (reel_loop: the pads 101 deg apart, the tips 56)
        kx = np.array([(c.Mrod[f] @ b.reel_in_rod)[:3, 0] for f in range(n)])

        def across(p_):
            v_ = p_ - kc
            return unit(v_ - np.einsum("ni,ni->n", v_, kx)[:, None] * kx)
        a = across(0.5 * (c.p("thumb_03_l") + c.p("thumb_04_leaf_l")))
        i_ = across(0.5 * (c.p("index_03_l") + c.p("index_04_leaf_l")))
        opp = np.degrees(np.arccos(np.clip(np.einsum("ni,ni->n", a, i_), -1, 1)))
        v, f = worst(np.where(knob, opp, 999.0), False)
        ms["knob_opposition_deg"] = round(v, 1)
        need("K3", v >= K["knob_opposition_min_deg"], f"K3 the thumb's pad against the index finger's round the knob: {v:.0f} >= {K['knob_opposition_min_deg']} deg ({c.at(f)})")
    # the line from the tip: to the water ahead (or hanging under the tip before the cast) clear of the body
    if kind not in ("cast",):
        caps = [(a_, b_, r_) for a_, b_, r_ in K["body_capsules"]]
        worst_in, wf = -1.0, 0
        for f in range(0, n, 2):
            tip = (c.Mrod[f] @ np.r_[b.rod.point("RodTip", c.bend[f]), 1.0])[:3]
            if kind == "cast_prep":
                end = tip + np.array([0.0, -K["hang_m"], 0.0])
            else:
                end = pel[f] + body_f[f] * K["water_ahead_m"]
                end[1] = 0.0
            pts = tip + np.linspace(0.0, 1.0, 40)[:, None] * (end - tip)
            pts = pts[np.linalg.norm(pts - tip, axis=1) <= K["line_check_m"]]
            for a_, b_, r_ in caps:
                d = r_ - seg_dist(pts, c.W[f, c.ix[a_], :3, 3], c.W[f, c.ix[b_], :3, 3])
                if d.max() > worst_in:
                    worst_in, wf = float(d.max()), f
        ms["line_into_body_cm"] = round(worst_in * 100, 1)
        need("K4", worst_in <= 0.0, f"K4 the line clear of the body and the legs: {worst_in * 100:.1f} cm into the nearest limb's capsule ({c.at(wf)})")
    low, lf = 9.0, 0
    for f in range(n):
        g = b.rod.guide_points(c.bend[f])
        pts = np.vstack([g, [b.rod.points["RodRoot"]]])
        yv = (pts @ c.Mrod[f][:3, :3].T + c.Mrod[f][:3, 3])[:, 1]
        if yv.min() < low:
            low, lf = float(yv.min()), f
    ms["rod_lowest_cm"] = round(low * 100, 1)
    need("K5", low >= K["rod_ground_min_m"], f"K5 the rod above the ground: lowest point {low * 100:.0f} >= {K['rod_ground_min_m'] * 100:.0f} cm ({c.at(lf)})")

    # ---- M: the reel
    M = lim["M"]
    d_th = np.diff(c.theta)
    need("M1", (d_th >= -1e-9).all(), f"M1 the crank turns forwards only (largest step back {max(0.0, -float(d_th.min())):.4f} turns)")
    ev = c.meta.get("events") or {}

    def fr_at(t_):
        return int(round(t_ * c.fps))
    if (grp in ("hold", "fight") or kind == "strike") and kind != "bail_close":
        v = float(c.bail.max())
        need("M2", v <= 0.01, f"M2 the bail closed throughout: {v:.2f}")
    if kind == "cast_prep":
        f = fr_at(ev["bail_open"])
        # the event names the state reached (the builder keys bail = 1 at bail_open, 0 at bail_closed): the frame the
        # bail is fully open (closed) lies within event_frames of it
        cross = int(np.argmax(c.bail >= 0.99)) if (c.bail >= 0.99).any() else -1
        need("M2", cross >= 0 and abs(cross - f) <= M["event_frames"] and c.bail[-1] >= 0.99,
             f"M2 the bail fully open at bail_open (frame {f}): open from frame {cross}, {c.bail[-1]:.2f} at the end")
    if kind == "cast":
        f = fr_at(ev["release"])
        v = float(c.bail[:f + 1].min())
        need("M2", v >= 0.99, f"M2 the bail open until the release: lowest {v:.2f}")
    if kind == "bail_close":
        f = fr_at(ev["bail_closed"])
        cross = int(np.argmax(c.bail <= 0.01)) if (c.bail <= 0.01).any() else -1
        need("M2", c.bail[0] >= 0.99 and cross >= 0 and abs(cross - f) <= M["event_frames"] and c.bail[-1] <= 0.01,
             f"M2 the bail open at the start ({c.bail[0]:.2f}), closed at bail_closed (frame {f}, closed from frame {cross}), closed at the end ({c.bail[-1]:.2f})")
    dd = np.diff(c.drag)
    if name == "drag_tighten":
        need("M3", (dd >= -1e-6).all() and np.degrees(c.drag[-1] - c.drag[0]) > 1.0, f"M3 the drag knob tightened (clockwise from the front) only: {np.degrees(c.drag[0]):.0f} -> {np.degrees(c.drag[-1]):.0f} deg")
    elif name == "drag_loosen":
        need("M3", (dd <= 1e-6).all() and np.degrees(c.drag[-1] - c.drag[0]) < -1.0, f"M3 the drag knob loosened only: {np.degrees(c.drag[0]):.0f} -> {np.degrees(c.drag[-1]):.0f} deg")
    else:
        need("M3", np.degrees(np.abs(c.drag - c.drag[0]).max()) <= 0.1, f"M3 the drag knob still: {np.degrees(np.abs(c.drag - c.drag[0]).max()):.2f} deg")
    if kind in ("cast_prep", "cast"):
        # the pick-up: the index fingertip at the line roller at line_picked; then the line held on the index finger
        # (the grip's "hold" shape) until the release, let go (the "release" shape) within event_frames after it
        E = M["event_frames"]
        if kind == "cast_prep":
            f0 = fr_at(ev["line_picked"])
            idx = c.p("index_04_leaf_r")
            dist = []
            for f in range(max(0, f0 - E), min(n, f0 + E + 1)):
                lx = (c.Mrod[f] @ b.reel_in_rod @ np.r_[b.reel.line_exit(float(c.theta[f]), float(c.bail[f])), 1.0])[:3]
                dist.append(np.linalg.norm(idx[f] - lx))
            v = float(min(dist))
            ms["pickup_mm"] = round(v * 1000, 1)
            need("M4", v <= M["index_line_m"], f"M4 the index fingertip at the line roller at line_picked: {v * 1000:.0f} <= {M['index_line_m'] * 1000:.0f} mm")
            span = range(min(n, f0 + 2 * E + 6), n)
        else:
            span = range(0, max(0, fr_at(ev["release"]) - E))
        if len(span):
            v = float(c.right_w[list(span), 2].min())
            need("M4", v >= 0.99, f"M4 the line held on the index finger (the grip's hold shape) {'to the end' if kind == 'cast_prep' else 'until the release'}: lowest {v:.2f}")
        if kind == "cast":
            f1 = fr_at(ev["release"])
            v = float(c.right_w[min(n - 1, f1 + E), 3])
            need("M4", v >= 0.5, f"M4 the line let go at the release: the release shape {v:.2f} >= 0.5 at {E} frames after it")
    rot = [b.reel.part_frames(float(t_), 0.0)["Rotor"][:3, :3] for t_ in (0.0, 0.5 * np.pi)]
    turn = deg(np.arccos(np.clip((np.trace(rot[0].T @ rot[1]) - 1) / 2, -1, 1)))
    want = (0.25 * b.reel.ratio % 1.0) * 360.0
    want = min(want, 360.0 - want)
    need("M5", abs(turn - want) <= 1.0, f"M5 the rotor follows the crank x {b.reel.ratio}: a quarter turn of the crank turns it {turn:.1f} deg (want {want:.1f})")

    # ---- T: timing
    T = lim["T"]
    rp = np.degrees(np.arcsin(np.clip(rod_y[:, 1], -1, 1)))
    step_ = np.degrees(np.arccos(np.clip(np.einsum("ni,ni->n", rod_y[1:], rod_y[:-1]), -1, 1))) * c.fps
    rate = np.r_[step_[0], 0.5 * (step_[1:] + step_[:-1]), step_[-1]]   # the rod's angular speed (3D), deg/s
    if kind == "cast":
        f = fr_at(ev["release"])
        lo_, hi_ = int(round((c.meta.get("length", 0) * 0.3) * c.fps)), n
        fmax = lo_ + int(np.argmax(rate[lo_:hi_]))
        dt_ = (f - fmax) / c.fps
        need("T1", T["release_after_peak_s"][0] <= dt_ <= T["release_after_peak_s"][1],
             f"T1 release {dt_:+.2f} s after the rod's fastest swing (frame {fmax}) in {T['release_after_peak_s']}")
    if kind == "strike":
        f = fr_at(ev["hook_set"])
        fmax = int(np.argmax(np.gradient(rp) * c.fps))
        dt_ = (f - fmax) / c.fps
        need("T1", abs(dt_) <= T["event_s"], f"T1 hook_set {dt_:+.2f} s from the fastest lift (frame {fmax}), within {T['event_s']} s")
    if kind == "land":
        f = fr_at(ev["grab"])
        hl = c.p("hand_l")
        sp = np.r_[np.linalg.norm(np.diff(hl, axis=0), axis=1), 0.0] * c.fps
        w0, w1 = max(0, f - 6), min(n, f + 7)
        fmin = w0 + int(np.argmin(sp[w0:w1]))
        need("T1", sp[f] <= T["grab_speed_ms"], f"T1 grab: the left hand {sp[f]:.2f} <= {T['grab_speed_ms']} m/s at the event (slowest at frame {fmin})")
    if c.meta.get("loop"):
        js = [c.ix[j] for j in T["joints"]]
        P_ = c.W[:, js][:, :, :3, 3]
        step = np.linalg.norm(np.diff(P_, axis=0), axis=2)
        seam = np.linalg.norm(P_[0] - P_[-1], axis=1)
        med = np.median(step, axis=0) + 1e-6
        v = float((seam / np.maximum(step.max(axis=0), 1e-6)).max())
        need("T2", v <= T["seam_ratio"], f"T2 loop seam: the last frame to the first {seam.max() * 1000:.1f} mm, {v:.2f} x the largest step within the clip <= {T['seam_ratio']}")
        ms["seam_mm"] = round(float(seam.max()) * 1000, 2)
        ms["median_step_mm"] = round(float(med.max()) * 1000, 2)
    else:
        js = [c.ix[j] for j in T["joints"]]
        P_ = c.W[:, js][:, :, :3, 3]
        spj = np.linalg.norm(np.diff(P_, axis=0), axis=2) * c.fps
        sp = spj.max(axis=1)
        # the speed across the clip's boundary: its first and last frame step (rest_frames steps; a minimum-jerk reach
        # of 0.45 s that starts at rest is at 0.05 m/s after one frame but 0.22 after three, so three frames failed a
        # correct start)
        k = T["rest_frames"]
        v0, v1 = float(sp[:k].max()), float(sp[-k:].max())
        j0 = T["joints"][int(np.argmax(spj[:k].max(axis=0)))]
        j1 = T["joints"][int(np.argmax(spj[-k:].max(axis=0)))]
        need("T3", v0 <= T["rest_ms"] and v1 <= T["rest_ms"], f"T3 starts and ends at rest: the fastest joint {v0:.2f} ({j0}) / {v1:.2f} ({j1}) <= {T['rest_ms']} m/s over the first and last {k} frame steps")
    return out, ms


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("spec")
    ap.add_argument("build")
    ap.add_argument("--clips", default="")
    ap.add_argument("--out", default="")
    a = ap.parse_args()
    spec = json.load(open(ab.resolve(a.spec), encoding="utf-8"))
    lim = spec["qa"]["posture"]
    out = a.out or a.build
    os.makedirs(out, exist_ok=True)
    b = ab.Builder(spec, a.build, False)
    z = np.load(os.path.join(a.build, "frames.npz"))
    meta = json.load(open(os.path.join(a.build, "clips.json"), encoding="utf-8"))["clips"]
    # the reel's leg along the rod (Body just under the seat, the rod frame)
    rr = b.reel_in_rod
    ys = []
    for k, (V, F, g) in b.reel.parts.items():
        if k.split("_")[0] != "Body":
            continue
        Pb = V @ rr[:3, :3].T + rr[:3, 3]
        s = Pb[(Pb[:, 2] <= lim["K"]["leg_z_m"][0]) & (Pb[:, 2] > lim["K"]["leg_z_m"][1]) & (np.abs(Pb[:, 0]) < 0.03)]
        if len(s):
            ys += [s[:, 1].min(), s[:, 1].max()]
    lim["_leg_y"] = [float(min(ys)), float(max(ys))]
    names = a.clips.split(",") if a.clips else [k for k in meta]
    res, fails = {}, []
    for name in names:
        if f"{name}|local" not in z.files:
            continue
        c = Clip(b, z, name, meta[name])
        chk, ms = measure(b, c, lim)
        res[name] = dict(measures=ms, checks=[dict(code=k, what=w, ok=o) for k, w, o in chk])
        for k, w, o in chk:
            if not o:
                fails.append(f"{name}: {w}")
        print(f"[posture] {name}: {sum(not o for _, _, o in chk)} FAIL of {len(chk)}", flush=True)
    json.dump(dict(fails=fails, clips=res, leg_y_m=lim["_leg_y"]), open(os.path.join(out, "anim_posture.json"), "w", encoding="utf-8"), indent=1)
    with open(os.path.join(out, "anim_posture.md"), "w", encoding="utf-8") as fh:
        fh.write(f"# Posture, gear, reel, timing: {len(fails)} FAIL\n\n")
        for name, r in res.items():
            fh.write(f"## {name}\n\n")
            for ch in r["checks"]:
                fh.write(f"- {'ok  ' if ch['ok'] else '**FAIL**'} {ch['what']}\n")
            fh.write(f"\n{json.dumps(r['measures'], ensure_ascii=False)}\n\n")
    print(f"[posture] {len(fails)} failures -> {os.path.join(out, 'anim_posture.md')}")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()

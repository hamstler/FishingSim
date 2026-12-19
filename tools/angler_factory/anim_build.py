"""Project Precision, the angler V0.5: fishing animation clips from a spec (numpy + scipy, deterministic).

    python -I tools/angler_factory/anim_build.py specs/angler_anim_v05.json OUT_DIR [--clips a,b] [--regrip]

1. Grips (anim_grip): the right hand on the reel seat, its index variants, the left hand on the knob, the butt, the
   bail and the drag knob; solved once against the rod and reel meshes, cached in OUT_DIR/grips.npz (--regrip
   solves them again).
2. Clips: each is made by a function below from the spec's numbers (keys of the rod's path, the torso, which thing
   the left hand holds, the reel's crank/bail/drag) and evaluated at the spec's fps:
     base       the game's Idle_Loop (anims_male.glb, Quaternius CC0): its first frame (static by default; the spec's
                "breathing": true plays the loop's breathing and the spine's sway), the feet
                planted at the stance by two-bone leg IK
     torso      yaw/lean/side bend spread over pelvis and the three spine bones
     rod        world placement from the grip point, yaw, pitch and roll; its bend (illustration) from the load;
                pushed out of the torso and legs along their surface (spec rod_clearance)
     right arm  two-bone IK to the seat grip (the hand fixed on the rod); the elbow's swivel round the
                shoulder-wrist line picked per frame for the least wrist bend, the elbow off the chest and the
                forearm outside the torso, near the spec's pole and the last frame (spec swivel)
     left arm   to the frame of what it holds (the knob turns freely: the hand keeps its attitude round the turn;
                round the butt the hand's roll is free, picked like the swivel: spec butt_roll), blended between
                anchors with a lift away from the reel in between; in a blend the hand is pushed off the rod and
                reel where its skin sinks in (spec clearance); the same elbow swivel as the right arm
     fingers    blends of the solved hand shapes
     head       looks at the rod tip or the target
3. Writes OUT_DIR/angler_anim_v05.glb (the skeleton + Rod/Reel driver nodes + every clip), OUT_DIR/clips.json (per
   clip: length, loop, the reel's curves, events such as the line's release) and OUT_DIR/frames.npz (local poses,
   rod placement, reel state per frame: what anim_qa.py and the renders read).
"""
import argparse
import copy
import hashlib
import json
import os
import struct
import sys
import time

import numpy as np
from scipy.spatial import cKDTree
from scipy.interpolate import PchipInterpolator, CubicSpline, CubicHermiteSpline
from scipy.spatial.transform import Rotation

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import anim_core as ac  # noqa: E402
import anim_grip as ag  # noqa: E402
import rig_qa as rq  # noqa: E402

DEG = np.pi / 180.0


def resolve(path):
    return path if os.path.isabs(path) or ":" in path else os.path.join(ac.ROOT, path)


# ------------------------------------------------------------------ the cast's physics (the game's own numbers)
def game_cast(power, weight_g=10.0, cast_mult=1.0, height=1.6):
    """Launch speed (m/s) of the end tackle for a cast power 0..1, as Fishing.cs computes it: distance =
    lerp(5, reach, power), reach = (14 + 30 clamp(w/25)) x CastMult, the speed that carries that far at 32 deg with the
    end tackle's quadratic air drag."""
    reach = (14.0 + 30.0 * min(max(weight_g / 25.0, 0.0), 1.0)) * cast_mult
    distance = 5.0 + (reach - 5.0) * max(power, 0.08)
    area = 1.1e-4 + 6e-6 * weight_g
    drag = 0.5 * 1.2 * 0.85 * area / (max(weight_g, 1.0) / 1000.0)
    a = 32.0 * DEG

    def carry(v0):
        vx, vy, x, y = v0 * np.cos(a), v0 * np.sin(a), 0.0, height
        dt = 0.01
        for _ in range(2000):
            if y <= 0:
                break
            v = np.hypot(vx, vy)
            vx -= drag * v * vx * dt
            vy -= (9.81 + drag * v * vy) * dt
            x += vx * dt
            y += vy * dt
        return x
    lo, hi = 1.0, 90.0
    for _ in range(24):
        mid = 0.5 * (lo + hi)
        if carry(mid) < distance:
            lo = mid
        else:
            hi = mid
    return dict(distance_m=round(distance, 2), launch_mps=round(0.5 * (lo + hi), 2), drag=drag)


# ------------------------------------------------------------------ keys and channels
class Track:
    """Named numeric channels keyed at times; values between keys by monotone cubic (no overshoot), then averaged
    over a Hann window SMOOTH_S wide (spec track_smooth_s; the anatomy rules' D, minimum jerk: the monotone cubic's
    acceleration jumps at every key, which read as a one-frame jerk; the window turns each jump into a ramp). A loop
    clip's track (period = its length) wraps round its seam; any other is continued past its ends by odd reflection,
    so its first and last values stay exactly what was keyed."""
    SMOOTH_S = 0.0
    TAPS = 9
    REST_ENDS = False               # spec track_rest_ends
    REST_TAPER = False              # spec track_rest_taper
    WRAP_PCHIP = False              # spec track_loop_wrap_pchip
    MONOTONE = ("theta", "slip")    # channels that only run one way (the crank's turns, the spool's slip)

    def __init__(self):
        self.keys = {}          # channel -> list of (t, value)
        self.period = None

    @staticmethod
    def quintic_ends(f, ts, vs, d_):
        """f with its first and last segments replaced by quintic Hermite pieces: at the clip's end key no speed and no
        acceleration, at the inner key the cubic's slope and no acceleration."""
        def q(x):
            x = np.asarray(x, float)
            y = np.asarray(f(x), float)
            sh = (-1,) + (1,) * (vs.ndim - 1)
            m0 = x < ts[1]
            if np.any(m0):
                h = ts[1] - ts[0]
                u = np.clip((x[m0] - ts[0]) / h, 0.0, 1.0).reshape(sh)
                H0 = 1 - 10 * u ** 3 + 15 * u ** 4 - 6 * u ** 5
                H4 = -4 * u ** 3 + 7 * u ** 4 - 3 * u ** 5
                H5 = 10 * u ** 3 - 15 * u ** 4 + 6 * u ** 5
                y[m0] = H0 * vs[0] + H4 * h * d_[1] + H5 * vs[1]
            m1 = x > ts[-2]
            if np.any(m1):
                h = ts[-1] - ts[-2]
                u = np.clip((x[m1] - ts[-2]) / h, 0.0, 1.0).reshape(sh)
                H0 = 1 - 10 * u ** 3 + 15 * u ** 4 - 6 * u ** 5
                H1 = u - 6 * u ** 3 + 8 * u ** 4 - 3 * u ** 5
                H5 = 10 * u ** 3 - 15 * u ** 4 + 6 * u ** 5
                y[m1] = H0 * vs[-2] + H1 * h * d_[-2] + H5 * vs[-1]
            return y
        return q

    def key(self, t, **vals):
        for k, v in vals.items():
            self.keys.setdefault(k, []).append((float(t), np.asarray(v, np.float64)))
        return self

    def __call__(self, ch, t, default=None):
        ks = self.keys.get(ch)
        if not ks:
            return default
        ks = sorted(ks, key=lambda x: x[0])
        ts = np.array([k[0] for k in ks])
        vs = np.stack([k[1] for k in ks])
        if len(ks) > 1:
            # repeated times: a step (the first value keyed at that time)
            _, uniq = np.unique(ts, return_index=True)
            ts, vs = ts[uniq], vs[uniq]
        if len(ts) == 1:
            return vs[0]
        w = Track.SMOOTH_S
        if w <= 0.0:
            if t <= ts[0]:
                return vs[0]
            if t >= ts[-1]:
                return vs[-1]
            return PchipInterpolator(ts, vs, axis=0)(t)
        f = PchipInterpolator(ts, vs, axis=0)
        if not self.period and Track.REST_ENDS and len(ts) > 2:
            # a clip that is not a loop starts and ends at rest (it leaves a hold and comes to one): the monotone
            # cubic's slopes kept, but none at the first and last keys (its one-sided end slope set the hand off at
            # full speed in the first frame: bail_close_hand's left hand 22 mm a frame from frame 0, jerk 11x the
            # median at frame 1, v06 round 34)
            d_ = f.derivative()(ts)
            d_[0] = 0.0
            d_[-1] = 0.0
            f = CubicHermiteSpline(ts, vs, d_, axis=0)
            if Track.REST_TAPER:
                # (spec track_rest_taper) the first and last segments quintic: no acceleration at the clip's ends
                # either (the cubic's speed grows linearly from rest: a cast's rod 8.6 mm in its first frame, 0.26 m/s,
                # against a minimum-jerk start's 0.08; the extended control's T3, v06 round 40)
                f = Track.quintic_ends(f, ts, vs, d_)
        # (only a channel with no held stretch, two equal neighbouring keys, and that may run both ways: a C2 spline
        # overshoots a hold, and the crank turned back in fight_pump, v06 round 34)
        held = len(ts) > 1 and bool(np.any(np.all(np.isclose(np.diff(vs, axis=0).reshape(len(ts) - 1, -1), 0.0), axis=1)))
        if (self.period and ts[0] <= 1e-6 and ts[-1] >= self.period - 1e-6 and len(ts) > 2 and not held
                and ch not in Track.MONOTONE):
            # a loop's keys continued a period either way before the cubic is fitted: its slopes at the seam come
            # from the keys on both sides of it (fitted on [0, P] alone, the one-sided end slopes broke the hold's
            # rod sway at the seam: 3.4 -> 1.9 mm a frame within two frames, the hands' jerk 6-20x the median)
            # A periodic cubic spline (continuous acceleration through every key and the seam; its gain per period,
            # e.g. the crank's turns, taken out as a ramp first): the monotone cubic's acceleration still jumped at the
            # keys, and an idle loop's short last segment held a third difference of 0.77 mm a frame against 0.07 in
            # its first (v06 round 33: hold_idle, reel_loop, fight_pump 5-12x their median at frames 138-149)
            P_, g_ = self.period, vs[-1] - vs[0]
            ramp = (ts / P_).reshape((-1,) + (1,) * (vs.ndim - 1)) * g_
            cs_ = CubicSpline(ts, vs - ramp, axis=0, bc_type="periodic")

            def f(x, cs_=cs_, g_=g_, P_=P_):
                x = np.asarray(x, float)
                return cs_(x) + (x / P_).reshape(x.shape + (1,) * (np.ndim(g_))) * g_
        elif (self.period and Track.WRAP_PCHIP and ts[0] <= 1e-6 and ts[-1] >= self.period - 1e-6
              and len(ts) > 2):
            # a loop's channel with a hold or one that runs one way: the monotone cubic fitted on its keys continued a
            # period either way (each period shifted by its gain), so the seam's slopes come from both sides and the
            # holds stay flat (fitted on [0, P] alone, the one-sided end slopes jerked the hands at the seam:
            # fight_pump 13-23x the median at frames 148-149, v06 round 39) (spec track_loop_wrap_pchip)
            P_, g_ = self.period, vs[-1] - vs[0]
            t3 = np.concatenate([ts[:-1] - P_, ts[:-1], ts + P_])
            v3 = np.concatenate([vs[:-1] - g_, vs[:-1], vs + g_])
            f = PchipInterpolator(t3, v3, axis=0)
        off = np.linspace(-0.5 * w, 0.5 * w, Track.TAPS + 2)[1:-1]
        k = np.cos(np.pi * off / w) ** 2
        k /= k.sum()
        tt = t + off
        if self.period:
            # a channel that runs on through the loop (the crank's turns, the spool's slip) carries its gain per period
            # past the seam; keys that do not span the period are held outside them, as before
            P = self.period
            n = np.floor(tt / P)
            v = f(np.clip(tt - n * P, ts[0], ts[-1]))
            if ts[0] <= 1e-6 and ts[-1] >= P - 1e-6:
                v = v + n.reshape((-1,) + (1,) * (v.ndim - 1)) * (vs[-1] - vs[0])
            return np.tensordot(k, v, axes=1)
        lo, hi = ts[0], ts[-1]
        if Track.REST_ENDS and Track.REST_TAPER and len(ts) > 2:
            # (spec track_rest_taper) the window narrows to nothing at the clip's ends: the odd reflection kept the end
            # values but made the slope even about the end, so the average of the cubic's slopes over the half window
            # set the hands off at speed in the first frame although the cubic itself starts at rest (the extended
            # control's T3, v06 round 40: the casts' right hand 0.3-0.7 m/s at frame 0)
            h = min(0.5 * w, max(t - lo, 0.0), max(hi - t, 0.0))
            tt = t + off * (h / (0.5 * w))
        v = f(np.clip(tt, lo, hi))
        below, above = tt < lo, tt > hi
        if below.any():
            v[below] = 2.0 * vs[0] - f(np.clip(2.0 * lo - tt[below], lo, hi))
        if above.any():
            v[above] = 2.0 * vs[-1] - f(np.clip(2.0 * hi - tt[above], lo, hi))
        return np.tensordot(k, v, axes=1)


# ------------------------------------------------------------------ the builder
class Builder:
    def __init__(self, spec, out, regrip=False, log=print):
        self.spec = spec
        self.out = out
        self.log = log
        self.rig = ac.Rig(resolve(spec["skeleton"]))
        Track.SMOOTH_S = float(spec.get("track_smooth_s", 0.0))
        Track.REST_ENDS = bool(spec.get("track_rest_ends", False))
        Track.REST_TAPER = bool(spec.get("track_rest_taper", False))
        Track.WRAP_PCHIP = bool(spec.get("track_loop_wrap_pchip", False))
        rw_ = self.rig.rest_world
        k_ = [rw_[self.rig.index[f"{b}_l"]][:3, 3] for b in ("thigh", "calf", "foot")]
        # the knee's bend in the rest pose (the QA measures its hinge from there): 6.4 deg on the v03 skeleton
        self.knee_rest_bend = 180.0 - float(np.degrees(np.arccos(np.clip(np.dot(ac.unit(k_[0] - k_[1]),
                                                                                  ac.unit(k_[2] - k_[1])), -1, 1))))
        self.rod = ac.Rod(resolve(spec["rod"]["glb"]), resolve(spec["rod"].get("json", "")))
        self.reel = ac.Reel(resolve(spec["reel"]["glb"]), spec["reel"].get("level", "L1"))
        self.reel_in_rod = self.reel.place_on(self.rod.points["ReelMount"])
        # the gear's own content in the cache keys: the rod and reel factories rebuild a model under the same path
        # (rod_raiden_270 V0.6.1: a slimmer handle, the butt moved), and grips or poses from the old one must not stay
        h = hashlib.sha1()
        for f in (spec["rod"]["glb"], spec["rod"].get("json", ""), spec["reel"]["glb"]):
            if f and os.path.exists(resolve(f)):
                h.update(open(resolve(f), "rb").read())
        self.gear_sig = h.hexdigest()[:12]
        self.fps = spec.get("fps", 30)
        self.anims = rq.Animations("M")
        self.idle_len = float(max(self.anims.g.read(s["input"]).max()
                                  for s in self.anims.by_name["Idle_Loop"]["samplers"]))
        rig = self.rig
        m = rig.model
        pi = m.joints[m.names.index("pelvis")]
        par = m.world(m.rest_local)[m.parent[pi]]
        up = np.linalg.inv(par[:3, :3]) @ np.array([0.0, 1.0, 0.0])
        self.up_local = up / np.linalg.norm(up)
        self.pelvis_scale = float(rig.info.get("pelvis_scale", 1.0))
        self.grips = self.load_grips(regrip)
        self.hand_l_pn = ac.Hand(self.rig, "l").palm_normal_local
        self._phi = {}
        self._pole = {}
        self._torso = None
        self._lat = None
        self._thor = None               # the thorax's up and forward (the anatomy QA's frame for the humerus's rotation)
        self._static_share = 1.0        # the QA's share of the ranges for this clip (qa.motion.static_share or 1)
        self._swivel_over = {}          # the clip's own swivel settings (its spec entry's "swivel"), over the global ones
        self._body_cache = {}
        self._body_delta = {}
        self._step_scale = 1.0          # the pose solver lets the elbow swing as far as the frames between its keys do
        self.terms = {}
        self.load_solved()
        self._roll = 0.0
        self.hand_l = ac.Hand(self.rig, "l")
        # the figure without its arms (torso, legs, head; every third vertex) and the rod's handle and reel points
        arm_b = [i for i, nm in enumerate(self.rig.jnames)
                 if nm.split("_")[0] in ("upperarm", "lowerarm", "hand", "thumb", "index", "middle", "ring", "pinky")]
        fig = []
        for m in self.rig.meshes:
            if m["name"] in ("Body", "Shirt", "Trousers", "Vest"):
                Wn = m["W"] / np.maximum(m["W"].sum(1, keepdims=True), 1e-9)
                armw = sum(Wn[:, c] * np.isin(m["J"][:, c], arm_b) for c in range(Wn.shape[1]))
                keep = np.where(armw < 0.1)[0][::3]
                fig.append({k: m[k][keep] for k in ("P", "N", "J", "W")})
        self.fig = {k: np.concatenate([f[k] for f in fig]) for k in ("P", "N", "J", "W")}
        pts = [V[::5] for n, (V, F, seg) in self.rod.parts.items() if seg < 1]
        for k, (V, F, g) in self.reel.parts.items():
            if k.split("_")[0] == "Body":
                pts.append(V[::5] @ self.reel_in_rod[:3, :3].T + self.reel_in_rod[:3, 3])
        self.rod_pts = np.concatenate(pts)
        # the rod's handle and its first two sections (straight, rod frame) for the forearms' clearance
        lp = []
        for n, (V, F, seg) in self.rod.parts.items():
            if seg < 2:
                lp.append(V[::3] + (self.rod.seg_origin[seg] if seg >= 0 else 0.0))
        self.rod_line = np.concatenate(lp)
        self._rodtree = None
        self.surf_rod = {n: ac.Surface(V, F, n) for n, (V, F, seg) in self.rod.parts.items() if seg < 0}
        self.surf_reel = {k: ac.Surface(V, F, k) for k, (V, F, g) in self.reel.parts.items()}
        # the left forearm's and hand's outer surfaces (skin and sleeve) and the bail's wire (its own frame, every third
        # point): the wire is thinner than the sleeve's vertex spacing, so the hand's clearance also tests the wire's
        # points inside them (game round 41: the open bail through the left wrist on the way to the butt)
        hb_ = [i for i, nm in enumerate(self.rig.jnames) if nm.endswith("_l") and nm.split("_")[0] in
               ("lowerarm", "hand", "thumb", "index", "middle", "ring", "pinky")]
        arm = []
        for m in self.rig.meshes:
            if m["name"] in ("Body", "Shirt", "Vest"):
                Wn = m["W"] / np.maximum(m["W"].sum(1, keepdims=True), 1e-9)
                aw_ = sum(Wn[:, c] * np.isin(m["J"][:, c], hb_) for c in range(Wn.shape[1]))
                keep = np.where(aw_ >= 0.5)[0]
                if len(keep):
                    arm.append({k: m[k][keep] for k in ("P", "N", "J", "W")})
        self.arm_l = {k: np.concatenate([f[k] for f in arm]) for k in ("P", "N", "J", "W")}
        self.REEL_PARTS = ["reel_" + k for k in self.reel.parts]     # every part by its exact name
        self.bail_wire = np.concatenate([V[::3] for k, (V, F, g) in self.reel.parts.items() if k.split("_")[0] == "Bail"])
        st = spec["stance"]
        base = self.idle(0.0)
        W = rig.world(base)
        self.feet = {}
        for side in "lr":
            fw = W[rig.index[f"foot_{side}"]]
            off = np.array(st[f"foot_{side}"], np.float64)
            yaw = st.get(f"foot_{side}_yaw_deg", 0.0) * DEG
            p = fw[:3, 3] + np.array([off[0], 0.0, off[1]])
            R = ac.rot([0.0, 1.0, 0.0], yaw) @ fw[:3, :3]
            self.feet[side] = (p, R)

    # ---------------- grips
    def load_grips(self, regrip):
        gs = self.spec["grips"]
        key = hashlib.sha1(json.dumps(self.no_status([gs, self.spec["skeleton"], self.spec["rod"], self.spec["reel"],
                                                      self.gear_sig]), sort_keys=True).encode()).hexdigest()[:12]
        path = os.path.join(self.out, "grips.npz")
        if os.path.exists(path) and not regrip:
            d = np.load(path, allow_pickle=True)
            if str(d["key"]) == key:
                grips = json.loads(str(d["meta"]))
                for name, g in grips.items():
                    g["G"] = d[f"G_{name}"]
                    g["local"] = {b: d[f"R_{name}_{b}"] for b in g["bones"]}
                self.log(f"[build] grips from {path}")
                return grips
        t0 = time.time()
        grips = ag.solve_all(self.rig, self.rod, self.reel, gs, self.log)
        arr = {"key": np.array(key), "meta": np.array(json.dumps(
            {n: {k: v for k, v in g.items() if k not in ("G", "local")} for n, g in grips.items()}))}
        for name, g in grips.items():
            arr[f"G_{name}"] = g["G"]
            for b, R in g["local"].items():
                arr[f"R_{name}_{b}"] = R
        os.makedirs(self.out, exist_ok=True)
        np.savez(path, **arr)
        self.log(f"[build] grips solved in {time.time() - t0:.0f} s")
        return grips

    # ---------------- the base body
    def idle(self, t):
        """Idle_Loop's local pose at time t (s), the pelvis's vertical scaled like the game's PelvisFit; with
        track_smooth_s averaged over the same Hann window as the keyed channels (the loop's own seam and its keys'
        steps in acceleration read as jerks of the calves and the hands), on a grid of 2000 times a cycle."""
        # static by default (the user on 0.22.1, 2026-12-13: "the trembling of the hands is not needed at all, the
        # animations should be clean, most of them static"): the base body stands on Idle_Loop's first frame, no
        # breathing or sway of the spine; the spec's "breathing": true brings the loop back
        if not self.spec.get("breathing", False):
            t = 0.0
        w = Track.SMOOTH_S
        if w <= 0.0:
            return self.idle_raw(t)
        q = int(round(((t / self.idle_len) % 1.0) * 2000)) % 2000
        cache = self.__dict__.setdefault("_idle_cache", {})
        hit = cache.get(q)
        if hit is None:
            tc = q / 2000.0 * self.idle_len
            off = np.linspace(-0.5 * w, 0.5 * w, Track.TAPS + 2)[1:-1]
            k = np.cos(np.pi * off / w) ** 2
            k /= k.sum()
            locs = np.stack([np.stack(self.idle_raw(tc + o)) for o in off])        # (taps, J, 4, 4)
            M = np.tensordot(k, locs, axes=1)
            U, _, Vt = np.linalg.svd(M[:, :3, :3])
            R = U @ Vt
            bad = np.linalg.det(R) < 0
            if bad.any():
                U[bad, :, -1] *= -1.0
                R = U @ Vt
            M[:, :3, :3] = R
            M[:, 3, :] = [0.0, 0.0, 0.0, 1.0]
            hit = M
            cache[q] = hit
        return [m.copy() for m in hit]

    def upright_offsets(self, local):
        """(meshy v08) The spec's "upright": {bone: deg} turned back (about the angler's right, the lean's axis, < 0
        back) on the base body before the torso's keys and the arms: Idle_Loop's chest stands 28 deg forward of the
        vertical and the neck another 21, the head 16 cm in front of the pelvis (the user: "bardziej wyprostowany").
        "head_keep" (0-1) gives the head its old world attitude back by that share, the gaze where it was."""
        up = self.spec.get("upright") or {}
        if not up:
            return
        rig = self.rig
        W = rig.world(local)
        hb = next((b for b in ("Head", "head") if b in rig.index), None)
        Rh = W[rig.index[hb]][:3, :3].copy() if hb else None
        for b, deg in up.items():
            if b == "head_keep" or b not in rig.index:
                continue
            Rw = ac.rot([1.0, 0.0, 0.0], float(deg) * DEG) @ W[rig.index[b]][:3, :3]
            rig.set_world_rot(local, W, b, Rw)
            W = rig.world(local)
        k = float(up.get("head_keep", 0.0))
        if hb and k > 0.0:
            from scipy.spatial.transform import Rotation as _R, Slerp as _S
            Rn = W[rig.index[hb]][:3, :3]
            Rk = _S([0, 1], _R.from_matrix([Rn, Rh]))([k]).as_matrix()[0]
            rig.set_world_rot(local, W, hb, Rk)

    def idle_raw(self, t):
        frac = (t / self.idle_len) % 1.0
        loc = self.anims.sample(self.rig.model, "Idle_Loop", frac, 1.0)
        pi = self.rig.pelvis
        tr = loc[pi][:3, 3]
        loc[pi][:3, 3] = tr + (self.pelvis_scale - 1.0) * np.dot(tr, self.up_local) * self.up_local
        return loc

    # ---------------- frames of things the hands hold
    def rod_world(self, at, yaw, pitch, roll):
        """World 4x4 of the rod frame: its seat centre (ReelMount's y) at `at`, the blank pointing at yaw (deg, 0 =
        the angler's front +Z, > 0 towards his left +X) and pitch (deg above the horizon), rolled by roll (deg) about
        the blank (> 0 turns the reel towards the angler's right)."""
        f = np.array([np.sin(yaw * DEG) * np.cos(pitch * DEG), np.sin(pitch * DEG), np.cos(yaw * DEG) * np.cos(pitch * DEG)])
        # rod +X = the angler's right, level, from the yaw alone (so the rod can pass the vertical in the back swing
        # without flipping); rod +Z (away from the reel) = up, then the roll about the blank
        x = np.array([-np.cos(yaw * DEG), 0.0, np.sin(yaw * DEG)])
        z = np.cross(x, f)
        R = np.column_stack([x, f, z])
        R = ac.rot(f, roll * DEG) @ R
        seat = np.array([0.0, self.rod.points["ReelMount"][1], 0.0])
        return ac.M4(R, at - R @ seat)

    def anchor(self, name, Mrod, theta, bail, drag, catch=0.0):
        """World frame (4x4) of what the left hand holds, and the grip's hand frame relative to it."""
        g = self.grips[name]
        if name == "left_knob":
            kf = self.reel.knob_frame(theta)
            return Mrod @ self.reel_in_rod @ kf @ g["G"]
        if name == "left_bail":
            # the index pad rides the wire's apex all the way, but the hand turns with the bail (155 deg) only by
            # left_bail.turn_share from the open bail: the pad rolls on the wire and the forearm need not twist round
            fr = self.reel.part_frames(theta, bail, drag)
            sh = float(self.spec.get("bail_hand", {}).get("turn_share", 1.0))
            frh = self.reel.part_frames(theta, 1.0 - sh * (1.0 - bail), drag)
            apex = np.append(np.asarray(g["apex"], float), 1.0)
            H = frh["Bail"] @ g["G"]
            H[:3, 3] += (fr["Bail"] @ apex)[:3] - (frh["Bail"] @ apex)[:3]
            return Mrod @ self.reel_in_rod @ H
        if name == "left_drag":
            # the knob is round: the hand catches it turned back by half the clip's turn (drag_catch), so the
            # wrist turns from -half to +half round its own comfortable attitude
            fr = self.reel.part_frames(theta, bail, drag - catch * DEG)
            return Mrod @ self.reel_in_rod @ fr["DragKnob"] @ g["G"]
        return Mrod @ g["G"]           # rod-fixed grips (the seat, the butt)

    # ---------------- one frame
    def body(self, tr, t, base_t):
        """The body before the arms: Idle_Loop's pose at base_t, the pelvis shifted and the torso turned, the feet
        planted; the figure without its arms skinned (a KD-tree for the rod's and the forearms' clearance). Cached by
        its inputs (the pose solver asks for the same body many times)."""
        rig = self.rig
        sp = self.spec
        shift = np.asarray(tr("pelvis", t, np.zeros(3)), float)
        yaw, lean, side = (float(v) for v in tr("torso", t, np.zeros(3)))
        # (meshy cast v07) the hips' own turn about the vertical (deg, the torso's sign): the pelvis leads by `hips`,
        # the spine takes it back by its shares so the shoulders still end at the keyed torso yaw (the X-factor of a
        # cast: the hips open first and pull the trunk round; v06 turned the pelvis only by torso_share[0] of the yaw)
        hips = float(tr("hips", t, 0.0) or 0.0)
        kmax = tr("knee_max", t, None)
        kmax = None if kmax is None else float(kmax)
        # the bake's second pass (bake_smooth.pelvis_s): the knee limiter's pelvis move given per frame (the first
        # pass's moves smoothed), the limiter then adds only what that still misses
        fd = None
        fpz = getattr(self, "_force_pelvis", None)
        if fpz is not None and getattr(self, "_frame", None) is not None:
            fd = np.asarray(fpz[self._frame], float)
        pk_ = getattr(self, "_posture", None)
        key = (None if pk_ is None else json.dumps(pk_, sort_keys=True), getattr(self, "_posture_soft", 0.0),
               round(float(base_t), 5), tuple(np.round(shift, 6)), round(yaw, 4), round(lean, 4), round(side, 4),
               round(hips, 4), None if kmax is None else round(kmax, 3), None if fd is None else tuple(np.round(fd, 6)))
        hit = self._body_cache.get(key)
        if hit is not None:
            local, legs, torso = hit
            self._last_delta = self._body_delta.get(key, np.zeros(3))
            return [m.copy() for m in local], legs, torso
        local = self.idle(base_t)
        self.upright_offsets(local)
        pi = rig.pelvis
        W0 = rig.world(local)
        Wp = W0[pi].copy()
        Wp[:3, 3] = Wp[:3, 3] + shift
        share = sp["torso_share"]
        Rt = ac.rot([0.0, 1.0, 0.0], (share[0] * yaw + hips) * DEG) @ ac.rot([1.0, 0.0, 0.0], share[0] * lean * DEG)
        spine_sum = max(float(sum(share[1:4])), 1e-6)
        Wp[:3, :3] = Rt @ Wp[:3, :3]
        local[pi] = np.linalg.inv(W0[rig.parent[pi]]) @ Wp
        W = rig.world(local)
        for k, b in enumerate(("spine_01", "spine_02", "spine_03")):
            s = share[k + 1]
            i = rig.index[b]
            Rw = ac.rot([0.0, 1.0, 0.0], (s * yaw - hips * s / spine_sum) * DEG) @ ac.rot([1.0, 0.0, 0.0], s * lean * DEG) @ \
                ac.rot([0.0, 0.0, 1.0], -s * side * DEG) @ W[i][:3, :3]
            rig.set_world_rot(local, W, b, Rw)
            W = rig.world(local)
        W = self.upright(local, W)
        # the knees' bend at most kmax (deg, the knee's hinge from its rest bend, as the anatomy rules' QA measures it;
        # stance.knee_max_deg, a clip's own knee_max_deg) and no leg past stance.leg_reach_max of its length: the
        # pelvis moves the least way that meets both (alternate projections: straight up for a knee too bent,
        # towards the foot for a leg too straight; round 29: 33-39 deg in the fight's low pump, the cast's
        # preparation and the hand on the bail; round 30's lift alone straightened the other leg to 0.998)
        if kmax is not None and fd is not None:
            # the second pass: the first pass's limiter moves smoothed, taken as they are. Running the limiter again
            # from them added its own corrections where the smoothing left a knee a little past its soft edge, and
            # the least-norm fallback switched on and off at its 0.2 mm threshold: the calves jerked 0.6-4.9 mm
            # (third difference) at single frames, 25-310x the clip's median (v06 round 32: cast_prep, bail_close_hand,
            # drag_*, strike, land_hand, the overhead casts)
            self._last_delta = fd.copy()
            if np.linalg.norm(fd) > 1e-5:
                Wp = W[pi].copy()
                Wp[:3, 3] += fd
                local[pi] = np.linalg.inv(W[rig.parent[pi]]) @ Wp
                W = rig.world(local)
        elif kmax is not None:
            rmax = float(tr("leg_reach_max", t, sp.get("stance", {}).get("leg_reach_max", 0.975)))
            lim_ = {}
            for s_ in "lr":
                L1, L2 = rig.len[f"thigh_{s_}"], rig.len[f"calf_{s_}"]
                th = np.radians(kmax + self.knee_rest_bend)
                lim_[s_] = (np.sqrt(L1 * L1 + L2 * L2 + 2.0 * L1 * L2 * np.cos(th)), rmax * (L1 + L2),
                            W[rig.index[f"thigh_{s_}"]][:3, 3] - self.feet[s_][0])
            # soft edges (stance.knee_soft_m, m of the leg's length: a softplus): the hard limit kinked the pelvis's
            # path where a knee crossed it and the calves jerked 15-140x their clip's median (round 30)
            wsoft = float(sp.get("stance", {}).get("knee_soft_m", 0.0))

            def soft(x):
                return wsoft * np.logaddexp(0.0, x / wsoft) if wsoft > 0.0 else max(0.0, x)
            delta = np.zeros(3) if fd is None else fd.copy()
            # (from a given move the projections may start far from both limits' fixed point: more rounds)
            for _ in range((3 if fd is None else 10) if wsoft > 0.0 else 24):
                moved = False
                for s_, (dmin, dmax, v0) in lim_.items():
                    v = v0 + delta
                    n_ = np.linalg.norm(v)
                    # one signed correction, continuous through zero (two separate branches toggled frame to frame
                    # where both limits lie a few mm apart: the hold's legs, 7 mm)
                    c_ = soft(dmin - n_) - soft(n_ - dmax)
                    if c_ > 1e-5 and (n_ + c_) ** 2 > v[0] ** 2 + v[2] ** 2:
                        delta[1] += -v[1] + np.sqrt((n_ + c_) ** 2 - v[0] ** 2 - v[2] ** 2)
                        moved = True
                    elif c_ < -1e-5:
                        delta += v * (c_ / n_)
                        moved = True
                if not moved:
                    break
            # where the straight lift cannot meet both legs (one knee too bent while the other leg is at its reach:
            # round 31's hand on the bail, 29 deg), the least further move of the hips that meets both legs' limits
            # (each linearised along its hip-ankle line; three rounds), its part across the ground capped at
            # stance.knee_shift_max_m: the hips may ease back as a body leaning over does, but a free projection
            # took them 3-5 cm back and the left hand then reached 1.04 of the arm (v06 round 32)
            hcap = float(sp.get("stance", {}).get("knee_shift_max_m", 0.0))

            def need(dl):
                rows, rhs = [], []
                for dmin, dmax, v0 in lim_.values():
                    v = v0 + dl
                    n_ = np.linalg.norm(v)
                    c_ = soft(dmin - n_) - soft(n_ - dmax)
                    if abs(c_) > 2e-4:
                        rows.append(v / n_)
                        rhs.append(c_)
                return rows, rhs
            if hcap > 0.0 and need(delta)[0]:
                base_ = delta.copy()
                for _ in range(3):
                    rows, rhs = need(delta)
                    if not rows:
                        break
                    A_ = np.asarray(rows)
                    step = np.linalg.lstsq(A_, np.asarray(rhs), rcond=None)[0]  # least norm (1-2 rows, 3 unknowns)
                    delta = delta + step
                h_ = delta - base_
                h_[1] = 0.0
                nh = np.linalg.norm(h_)
                if nh > hcap:
                    delta = delta - h_ * (1.0 - hcap / nh)
            if os.environ.get("ANIM_KNEE_DEBUG"):
                print(f"[knee] base_t {base_t:.3f} delta mm {np.round(delta * 1000, 2)} " + " ".join(
                    f"{s_}: {np.linalg.norm(v0) * 1000:.1f} [{dmin * 1000:.1f}, {dmax * 1000:.1f}]"
                    for s_, (dmin, dmax, v0) in lim_.items()))
            self._last_delta = delta.copy()
            if np.linalg.norm(delta) > 1e-5:
                Wp = W[pi].copy()
                Wp[:3, 3] += delta
                local[pi] = np.linalg.inv(W[rig.parent[pi]]) @ Wp
                W = rig.world(local)
        # legs: feet planted
        legs = {}
        for s_ in "lr":
            p, R = self.feet[s_]
            fwd = np.array([0.0, 0.0, 1.0])
            knee_pole = W[rig.index[f"calf_{s_}"]][:3, 3] + 0.5 * ac.unit(fwd + np.array([0.15 if s_ == "l" else -0.15, 0, 0]))
            legs[s_] = ac.two_bone(rig, local, W, f"thigh_{s_}", f"calf_{s_}", f"foot_{s_}", p, knee_pole, R, 0.0)
            W = rig.world(local)
        P, N = rig.skin(W, self.fig)
        torso = (cKDTree(P), P, N)
        if len(self._body_cache) > 4000:
            self._body_cache.clear()
        self._body_cache[key] = ([m.copy() for m in local], legs, torso)
        self._body_delta[key] = np.array(getattr(self, "_last_delta", np.zeros(3)) if kmax is not None else np.zeros(3))
        return local, legs, torso

    def evaluate(self, tr, t, base_t=None, dry=False):
        """One frame. dry: only the body, the rod and the arms (no fingers, clearance or head): for the pose solver,
        which reads self.terms (the rod's push out of the figure, the forearms' depth in the torso)."""
        rig = self.rig
        sp = self.spec
        rl_ = getattr(self, "_rule_lim", None)
        self._rule_now = rl_ if (rl_ and (rl_["until"] is None or t <= rl_["until"] + 1e-6)) else None
        theta = float(tr("theta", t, 0.0)) * 2.0 * np.pi
        bail = float(tr("bail", t, 0.0))
        drag = float(tr("drag", t, 0.0)) * DEG
        slip = float(tr("slip", t, 0.0)) * 2.0 * np.pi
        local, legs, torso = self.body(tr, t, t if base_t is None else base_t)
        W = rig.world(local)
        # the rod
        at = tr("rod_at", t)
        ypr = tr("rod_ypr", t)
        Mrod = self.rod_world(at, *ypr)
        # the rod and reel kept out of the torso and legs (the arms follow the rod)
        rc = sp.get("rod_clearance")
        tree, P, N = torso
        self._torso = torso
        push = np.zeros(3)
        # bake_smooth.rod_push_s: the first pass's pushes smoothed (largest in the window first) carried in before
        # this frame's own search adds what is still missing (v06 round 53: the fresh push each frame stepped the rod
        # 4-13 mm in a frame where the butt met the belly in fight_pump, both hands with it, jerk 100-200x the median)
        frp_, fri_ = getattr(self, "_force_rod", None), getattr(self, "_frame", None)
        if rc and frp_ is not None and fri_ is not None:
            Mrod = Mrod.copy()
            Mrod[:3, 3] = Mrod[:3, 3] + frp_[fri_]
            push = push + frp_[fri_]
        if rc:
            for _ in range(rc["iters"]):
                Q = self.rod_pts @ Mrod[:3, :3].T + Mrod[:3, 3]
                dq, jq = tree.query(Q)
                depth = -np.einsum("ij,ij->i", Q - P[jq], N[jq])
                depth[dq > 0.03] = -1.0
                k = int(np.argmax(depth))
                if depth[k] <= rc["allow_m"]:
                    break
                Mrod = Mrod.copy()
                step = (depth[k] + rc["margin_m"]) * N[jq[k]]
                Mrod[:3, 3] = Mrod[:3, 3] + step
                push = push + step
        rr_ = getattr(self, "_rec_rod", None)
        if rr_ is not None and fri_ is not None:
            rr_.append(push.copy())
        Q_ = self.rod_line @ Mrod[:3, :3].T + Mrod[:3, 3]
        self._rodtree = cKDTree(Q_)
        # clavicles: shrug towards high hands
        right_shape = tr("right", t, np.array([1.0, 0.0, 0.0, 0.0]))   # weights: seat, hook, hold, release
        Rh = Mrod @ self.grips["right_seat"]["G"]
        left_w = tr("left", t, np.array([1.0, 0.0, 0.0, 0.0, 0.0, 0.0]))     # knob, butt, bail, drag, free, fore
        left_names = ["left_knob", "left_butt", "left_bail", "left_drag", "left_free", "left_fore"]
        frames = []
        for n_, w_ in zip(left_names, left_w):
            if w_ > 1e-4 and n_ == "left_butt" and sp.get("butt_roll"):
                rr = self.butt_roll(Mrod, W, tr("poles", t)[3:6])
                frames.append((Mrod @ ac.M4(ac.rot([0.0, 1.0, 0.0], rr)) @ self.grips["left_butt"]["G"], w_))
            elif w_ > 1e-4 and n_ != "left_free":
                frames.append((self.anchor(n_, Mrod, theta, bail, drag, float(tr("drag_catch", t, 0.0))), w_))
            elif w_ > 1e-4:
                free = np.array(tr("left_free", t), float)   # [x, y, z, fingers xyz, palm normal xyz] in the world
                frm = sp.get("free_reach_max")
                if frm:
                    # a free hand's world target never beyond frm of the arm's length from the shoulder (round 31: the
                    # casts' knee limit lifted the body, the hand by the thigh lay 1.07 arm lengths away)
                    sh_ = W[rig.index["upperarm_l"]][:3, 3]
                    Lr = frm * (rig.len["upperarm_l"] + rig.len["lowerarm_l"])
                    dv = free[:3] - sh_
                    if np.linalg.norm(dv) > Lr:
                        free[:3] = sh_ + dv * (Lr / np.linalg.norm(dv))
                fy = ac.unit(free[3:6])
                px = free[6:9] - np.dot(free[6:9], fy) * fy
                px = ac.unit(px) * np.sign(self.hand_l_pn[0])
                frames.append((ac.M4(np.column_stack([px, fy, np.cross(px, fy)]), free[:3]), w_))
        Lh = self.blend_frames(frames, Mrod, tr("left_lift", t, 0.0), tr("left_away", t, None))
        for s_, Hw in (("r", Rh), ("l", Lh)):
            sh = W[rig.index[f"upperarm_{s_}"]][:3, 3]
            v = Hw[:3, 3] - sh
            elev = np.degrees(np.arctan2(v[1], np.hypot(v[0], v[2])))
            fwd = v[2]
            c = rig.index[f"clavicle_{s_}"]
            up = sp["clavicle"]["lift"] * max(0.0, elev - sp["clavicle"]["from_deg"]) * DEG
            pro = sp["clavicle"]["forward"] * max(0.0, fwd - 0.25)
            R = local[c][:3, :3] @ ac.rot([1.0, 0.0, 0.0], up) @ ac.rot([0.0, 0.0, 1.0], pro if s_ == "r" else -pro)
            local[c][:3, :3] = R
        W = rig.world(local)
        # arms: the elbow swung round the shoulder-wrist line to where the wrist bends least (and the elbow stays
        # off the chest), near the spec's pole direction and the previous frame's choice
        poles = tr("poles", t)      # right elbow (x, y, z offset from the shoulder), left elbow likewise
        arms = {}
        chest = W[rig.index["spine_03"]][:3, 3]
        self._lat = ac.unit(W[rig.index["clavicle_r"]][:3, 3] - W[rig.index["clavicle_l"]][:3, 3])
        Rt_ = W[rig.index["spine_03"]][:3, :3] @ rig.rest_world[rig.index["spine_03"]][:3, :3].T
        self._thor = (Rt_[:, 1].copy(), Rt_[:, 2].copy())
        # in a transit from the first frame the weights mix (0.991-0.995 there already moves the hand a few mm towards
        # the next grip: land_hand's index went 2 mm into the knob on its way to the fish, unchecked as "held")
        moving = float(np.max(left_w)) < 0.999
        # the swivel the pose solver left at its keys (between them interpolated): the frame-by-frame search
        # follows it, so the baked frames meet the very poses the solver judged
        self._guide = {s_: tr(f"swivel_{s_}", t, None) for s_ in "rl"}
        sw_cost = {}
        for s_, Hw, po in (("r", Rh, poles[:3]), ("l", Lh, poles[3:6])):
            sh = W[rig.index[f"upperarm_{s_}"]][:3, 3]
            pole = self.best_pole(s_, sh, Hw, sh + po, chest)
            sw_cost[s_] = float(self.last_cost)
            self._pole[s_] = pole
            arms[s_] = ac.two_bone(rig, local, W, f"upperarm_{s_}", f"lowerarm_{s_}", f"hand_{s_}", Hw[:3, 3],
                                   pole, Hw[:3, :3], sp["forearm_twist"], twist_ref=self._phi.get(f"tw_{s_}"))
            # the forearm's twist carried from frame to frame with the swivel (and cached with it by the solver)
            self._phi[f"tw_{s_}"] = arms[s_]["twist"]
            W = rig.world(local)
        # the shoulder girdle's rhythm (the anatomy rules' F): the clavicle rises with the humerus's elevation above
        # from_deg (in the thorax's frame, from the arm hanging), rhythm deg per deg, never below the base's own
        # shoulder; the arms then reach their hands again from the moved shoulders with the same elbow poles
        rh = sp["clavicle"].get("rhythm")
        if rh:
            ix = rig.index
            Rt = W[ix["spine_03"]][:3, :3] @ rig.rest_world[ix["spine_03"]][:3, :3].T
            up_t = Rt[:, 1]
            moved = False
            S_before = {s_: W[ix[f"upperarm_{s_}"]][:3, 3].copy() for s_ in "rl"}
            for s_ in "rl":
                S_, E_ = W[ix[f"upperarm_{s_}"]][:3, 3], W[ix[f"lowerarm_{s_}"]][:3, 3]
                elev = float(np.degrees(np.arccos(np.clip(-np.dot(ac.unit(E_ - S_), up_t), -1.0, 1.0))))
                want = rh * max(0.0, elev - sp["clavicle"]["rhythm_from_deg"])
                c = ix[f"clavicle_{s_}"]
                o = local[ix[f"upperarm_{s_}"]][:3, 3]
                Rw = W[c][:3, :3]
                c0 = ac.unit(rig.rest_world[ix[f"upperarm_{s_}"]][:3, 3] - rig.rest_world[c][:3, 3])
                r0 = float(np.degrees(np.arcsin(np.clip(c0[1], -1.0, 1.0))))

                def rise(th):
                    v = ac.unit(Rw @ ac.rot([1.0, 0.0, 0.0], th) @ o)
                    return float(np.degrees(np.arcsin(np.clip(np.dot(v, up_t), -1.0, 1.0)))) - r0
                cur = rise(0.0)
                if want - cur > 0.05:
                    th = 0.0
                    for _ in range(5):
                        g = (rise(th + 1e-3) - rise(th)) / 1e-3
                        if abs(g) < 1e-6:
                            break
                        th += (want - rise(th)) / g
                    local[c][:3, :3] = local[c][:3, :3] @ ac.rot([1.0, 0.0, 0.0], th)
                    moved = True
            if moved:
                W = rig.world(local)
                for s_, Hw in (("r", Rh), ("l", Lh)):
                    # the pole point moves with the shoulder (left in place, the elbow's plane turned with the
                    # shoulder's rise: up to ~4 deg of swivel a frame the swivel search never saw)
                    self._pole[s_] = self._pole[s_] + (W[ix[f"upperarm_{s_}"]][:3, 3] - S_before[s_])
                    arms[s_] = ac.two_bone(rig, local, W, f"upperarm_{s_}", f"lowerarm_{s_}", f"hand_{s_}", Hw[:3, 3],
                                           self._pole[s_], Hw[:3, :3], sp["forearm_twist"],
                                           twist_ref=self._phi.get(f"tw_{s_}"))
                    self._phi[f"tw_{s_}"] = arms[s_]["twist"]
                    W = rig.world(local)
        # the left hand in motion between grips: its wrist kept within the comfortable range (the hand turns on
        # the way, the slerp of two grips' attitudes can ask for a bend no wrist makes)
        wc = sp.get("wrist_carry")
        if wc and moving:
            share = float(np.clip((1.0 - float(np.max(left_w))) / wc["fade"], 0.0, 1.0))
            share = share * share * (3 - 2 * share)
            for _ in range(2):
                Rl = ac.wrist_clamped(rig, local, "l", wc["deg"], share)
                Rw = W[rig.index["lowerarm_l"]][:3, :3] @ Rl
                Lh = ac.M4(Rw, Lh[:3, 3])
                arms["l"] = ac.two_bone(rig, local, W, "upperarm_l", "lowerarm_l", "hand_l", Lh[:3, 3],
                                        self._pole["l"], Lh[:3, :3], sp["forearm_twist"],
                                        twist_ref=self._phi.get("tw_l"))
                self._phi["tw_l"] = arms["l"]["twist"]
                W = rig.world(local)
        if dry:
            self.terms = dict(push=float(np.linalg.norm(push)), fore={s_: self.forearm_depth(W, s_) for s_ in "lr"},
                              swivel=sw_cost)
            return dict(local=local, W=W, Mrod=Mrod, arms={k: dict(reach=v["reach"]) for k, v in arms.items()})
        # fingers
        rnames = ["right_seat", "right_hook", "right_hold", "right_release"]
        rsh = [(self.grips[n_], w_) for n_, w_ in zip(rnames, right_shape) if w_ > 1e-4]
        if "right_hook_via" in self.grips and right_shape[1] > 1e-4 and right_shape[0] + right_shape[2] > 1e-4:
            # from the seat out to the roller and back by way of the index risen off the roller (grip right_hook_via)
            # (hook_via_gain: 4 = the via only at the middle of the way; 8 = held over its middle 70 %)
            wv = min(1.0, self.spec["grips"]["right_seat"].get("hook_via_gain", 4.0) * float(right_shape[1]) *
                     float(right_shape[0] + right_shape[2]))
            rsh = [(g_, w_ * (1.0 - wv)) for g_, w_ in rsh if w_ * (1.0 - wv) > 1e-6] + [(self.grips["right_hook_via"], wv)]
        self.blend_fingers(local, rsh)
        self.blend_fingers(local, [(self.grips[n_], w_) for n_, w_ in zip(left_names, left_w) if w_ > 1e-4])
        grab = float(tr("left_grab", t, 0.0))
        if grab > 1e-4:
            for f_ in ("index", "middle", "ring", "pinky"):
                for k_, a_ in enumerate(sp["grab_flex"]):
                    b_ = rig.index[f"{f_}_0{k_ + 1}_l"]
                    local[b_][:3, :3] = local[b_][:3, :3] @ ac.rot([1.0, 0.0, 0.0], grab * a_ * DEG)
        # clearance: the left hand pushed off the rod and reel where a blend or a held grip sinks it in
        cl = sp.get("clearance")
        # the last frame's push carried on (clearance.carry of it a frame, in the rod's frame, before this frame's own
        # search adds what is still missing): the hand leaves the gear and comes back to its grip smoothly (round 30:
        # a fresh search each frame chose a new way out and the hand zigzagged 14/40 mm a frame, up to 83 mm in one)
        carry = None
        # a held grip is a contact by design: the carry fades out as the hand settles into it (clearance.carry_fade
        # of the largest grip weight's way from 1; round 31: carried on into the knob, the index stood 13 mm off it
        # and the overhead casts' left arm reached 1.07 of its length on the way back to the knob)
        gate = 1.0
        if cl and cl.get("carry_fade"):
            gate = float(np.clip((1.0 - float(np.max(left_w))) / cl["carry_fade"], 0.0, 1.0))
            gate = gate * gate * (3.0 - 2.0 * gate)
        fpush = getattr(self, "_force_push", None)
        fr_ = getattr(self, "_frame", None)
        if fpush is not None and fr_ is not None:
            carry = Mrod[:3, :3] @ (fpush[fr_] * gate)
        elif cl and cl.get("carry") and getattr(self, "_clr_prev", None) is not None:
            carry = Mrod[:3, :3] @ (self._clr_prev * float(cl["carry"]) * gate)
        if carry is not None and np.linalg.norm(carry) < 2e-4:
            carry = None
        pushed = np.zeros(3)
        if carry is not None:
            W = rig.world(local)
            Lh = Lh.copy()
            Lh[:3, 3] = Lh[:3, 3] + carry
            pushed = pushed + carry
            arms["l"] = ac.two_bone(rig, local, W, "upperarm_l", "lowerarm_l", "hand_l", Lh[:3, 3], self._pole["l"],
                                    W[rig.index["hand_l"]][:3, :3], sp["forearm_twist"], twist_ref=self._phi.get("tw_l"))
            self._phi["tw_l"] = arms["l"]["twist"]
        # also while the hand rides the bail (it turns with the wire, past the drag knob and the spool's lip)
        if cl and (moving or left_w[2] > 1e-4 or carry is not None):
            # the hand moved off the gear as a whole along the transit's way out (left_away, the rod's frame), by
            # the least distance that clears every vertex of it (the skin taken as rigid for the search: the IK
            # keeps the hand's turn); the surface's normal at the deepest point only where that way does not clear
            # within 8 cm (a gradient deep inside a part can point either way)
            ob = self.world_obstacles(Mrod, theta, bail, drag, slip)
            aw = tr("left_away", t, None)
            away = Mrod[:3, :3] @ ac.unit(np.array([-0.7, 0.0, 0.7]) if aw is None else np.asarray(aw, float))
            Mb_ = Mrod @ self.reel_in_rod @ self.reel.part_frames(theta, bail, drag, slip)["Bail"]
            QB = self.bail_wire @ Mb_[:3, :3].T + Mb_[:3, 3]
            for it_ in range(cl["iters"]):
                W = rig.world(local)
                P, _ = rig.skin(W, self.hand_l.body, self.hand_l.verts)
                d, who_ = ob.signed(P, 0.04)
                k = int(np.argmin(d))
                # the bail's wire inside the forearm or hand (8 nearest vertices of their outer surfaces, as anim_qa)
                AP, AN = rig.skin(W, self.arm_l)
                Q0 = QB[np.linalg.norm(QB - W[rig.index["hand_l"]][:3, 3], axis=1) < 0.3]
                tree_ = cKDTree(AP) if len(Q0) else None

                def wire_in(sh):
                    if tree_ is None:
                        return 0.0
                    Q = Q0 - sh
                    dq, jq = tree_.query(Q, k=8)
                    dep = -np.einsum("ikj,ikj->ik", Q[:, None, :] - AP[jq], AN[jq])
                    md = np.median(dep, axis=1)
                    ins = (md > 0) & ((dep > 0).sum(1) >= 6) & (dq[:, 0] < 0.02)
                    return float(md[ins].max()) if ins.any() else 0.0
                w0 = wire_in(np.zeros(3))
                # and the forearm's outer surfaces (sleeve, cuff) off the reel's parts (cast_prep, v06r18: the knob 2.4 mm
                # in the left cuff on the way from the bail to the butt)
                da = ob.signed(AP, 0.04, names=self.REEL_PARTS)[0].min()
                if os.environ.get("ANIM_CLR_DEBUG"):
                    print(f"[clr] t {t:.3f} it {it_} deepest {-d[k] * 1000:.1f} mm {who_[k]}, the bail's wire "
                          f"{w0 * 1000:.1f} mm in the arm, the arm {-da * 1000:.1f} mm in the reel")
                if d[k] >= -cl["allow_m"] and w0 <= cl["allow_m"] and da >= -cl["allow_m"]:
                    break

                def clears_many(S_):
                    """clears for each shift of S_ (M, 3) at once: the gear off the hand, the bail's wire off the arm,
                    the arm off the reel (one query each for all the shifts: the search asked them one by one, 140 of
                    a clip's 160 s bake)"""
                    M_ = len(S_)
                    thr = -cl["allow_m"] + 1e-5
                    ok = ob.signed((P[None] + S_[:, None]).reshape(-1, 3), 0.04)[0].reshape(M_, -1).min(1) >= thr
                    ii = np.nonzero(ok)[0]
                    if len(ii) and tree_ is not None:
                        Q = (Q0[None] - S_[ii][:, None]).reshape(-1, 3)
                        dq, jq = tree_.query(Q, k=8)
                        dep = -np.einsum("ikj,ikj->ik", Q[:, None, :] - AP[jq], AN[jq])
                        md = np.median(dep, axis=1)
                        ins = (md > 0) & ((dep > 0).sum(1) >= 6) & (dq[:, 0] < 0.02)
                        wv = np.where(ins, md, 0.0).reshape(len(ii), -1).max(1)
                        ok[ii[wv > cl["allow_m"] - 1e-5]] = False
                        ii = np.nonzero(ok)[0]
                    if len(ii):
                        da_ = ob.signed((AP[None] + S_[ii][:, None]).reshape(-1, 3), 0.04,
                                        names=self.REEL_PARTS)[0].reshape(len(ii), -1).min(1)
                        ok[ii[da_ < thr]] = False
                    return ok

                dirs = [away]
                g = np.zeros(3)
                for a_ in range(3):
                    e_ = np.zeros(3)
                    e_[a_] = 0.002
                    g[a_] = (ob.signed((P[k] + e_)[None], 0.04)[0][0] - ob.signed((P[k] - e_)[None], 0.04)[0][0]) / 0.004
                if np.linalg.norm(g) > 1e-6 and np.all(np.isfinite(g)):
                    dirs.append(ac.unit(g))
                # and the rod's own axes and their diagonals (between two grips the way out may lie along the rod)
                for v_ in ([1, 0, 0], [-1, 0, 0], [0, 1, 0], [0, -1, 0], [0, 0, 1], [0, 0, -1],
                           [-1, 1, 0], [-1, 0, 1], [-1, 0, -1], [0, 1, 1], [0, 1, -1], [-1, -1, 0]):
                    dirs.append(Mrod[:3, :3] @ ac.unit(np.asarray(v_, float)))
                shift = None
                best_ = None
                D_ = np.asarray(dirs, float)
                st_ = np.arange(0.002, 0.1201, 0.004)
                okc = clears_many((D_[:, None, :] * st_[None, :, None]).reshape(-1, 3)).reshape(len(D_), len(st_))
                his = {}
                for j_ in range(len(D_)):
                    if okc[j_].any():
                        his[j_] = float(st_[int(np.argmax(okc[j_]))])
                # each way's first clearing step refined to 1/64 of it (as the bisection's six halvings did)
                fine = np.arange(1, 65) / 64.0
                if his:
                    js = sorted(his)
                    S_ = np.concatenate([D_[j_][None] * (max(0.0, his[j_] - 0.004) + (his[j_] - max(0.0, his[j_] - 0.004))
                                                         * fine)[:, None] for j_ in js])
                    okf = clears_many(S_).reshape(len(js), len(fine))
                    for k_, j_ in enumerate(js):
                        lo_ = max(0.0, his[j_] - 0.004)
                        if okf[k_].any():
                            his[j_] = lo_ + (his[j_] - lo_) * float(fine[int(np.argmax(okf[k_]))])
                for j_, dir_ in enumerate(dirs):
                    if j_ not in his:
                        continue
                    hi_ = his[j_]
                    # the transit's own way out first: another way only where it is clearly shorter
                    sc_ = hi_ * (1.0 if j_ == 0 else 1.25)
                    if best_ is None or sc_ < best_:
                        best_ = sc_
                        shift = (hi_ + cl["margin_m"]) * dir_
                if shift is None:
                    break
                Lh = Lh.copy()
                Lh[:3, 3] = Lh[:3, 3] + shift
                pushed = pushed + shift
                Rkeep = W[rig.index["hand_l"]][:3, :3]
                arms["l"] = ac.two_bone(rig, local, W, "upperarm_l", "lowerarm_l", "hand_l", Lh[:3, 3],
                                        self._pole["l"], Rkeep, sp["forearm_twist"], twist_ref=self._phi.get("tw_l"))
                self._phi["tw_l"] = arms["l"]["twist"]
        if cl:
            self._clr_prev = Mrod[:3, :3].T @ pushed
            rp = getattr(self, "_rec_push", None)
            if rp is not None:
                rp.append(self._clr_prev.copy())
        self.note_final(rig.world(local))
        # head
        W = rig.world(local)
        look = tr("look", t)
        self.look_at(local, W, look)
        W = rig.world(local)
        load = float(tr("load", t, 0.0))
        bend = ac.bend_profile(load, self.spec["rod"].get("action_exponent", 0.85))
        return dict(local=local, W=W, Mrod=Mrod, theta=theta, bail=bail, drag=drag, slip=slip, bend=bend, load=load,
                    arms={k: dict(reach=v["reach"], clamped=v["clamped"]) for k, v in arms.items()},
                    legs={k: dict(reach=v["reach"], clamped=v["clamped"]) for k, v in legs.items()},
                    right_shape=right_shape, left_w=left_w)

    def forearm_depth(self, W, side):
        """The forearm (elbow to wrist, radius 55 -> 40 mm: the sleeve) and the hand's back inside the torso's
        surface, or the rod's handle inside the forearm (m, >= 0)."""
        tree, Pt, Nt = self._torso
        rig = self.rig
        E = W[rig.index[f"lowerarm_{side}"]][:3, 3]
        T = W[rig.index[f"hand_{side}"]][:3, 3]
        Hm = W[rig.index[f"middle_01_{side}"]][:3, 3]
        r0, r1 = self.spec["swivel"]["forearm_radius"]
        ts = np.linspace(0.0, 1.0, 6)
        X = np.concatenate([E + np.outer(ts, T - E), T + np.outer([0.5, 1.0], Hm - T)])
        rad = np.r_[r0 + ts * (r1 - r0), 0.03, 0.025]
        dq, jq = tree.query(X)
        dep = -np.einsum("ij,ij->i", X - Pt[jq], Nt[jq]) + rad
        dep[dq > 0.12] = 0.0
        out = float(max(0.0, dep.max()))
        wl = self.spec["swivel"]
        if self._rodtree is not None and wl.get("rod_radius"):
            ts2 = np.linspace(0.0, wl.get("rod_along", 0.8), 6)
            X2 = E[None, :] + ts2[:, None] * (T - E)[None, :]
            rad2 = wl["rod_radius"][0] + ts2 * (wl["rod_radius"][1] - wl["rod_radius"][0])
            dq2, _ = self._rodtree.query(X2)
            out = max(out, float(np.clip(rad2 - dq2, 0.0, None).max()))
        return out

    def carried_prev(self, side, prev, u, e1, e2, T, h):
        """In the bake (swivel.rule_step): the last frame's elbow direction carried onto this frame's shoulder-wrist
        axis, as an angle in this frame's (e1, e2), i.e. the anatomy QA's swivel, and how far it may turn this frame:
        rule_step x the QA's limit (qa.motion.elbow: swivel_slow_deg / swivel_fast_deg by the wrist's speed, and the
        elbow's speed <= speed_ratio x the wrist's + speed_add_ms over h, its distance from the line). The solver's
        own phi follows the pole's hint, which turns with the pose: round 30's elbows turned 4.3-21.7 deg a frame
        against the QA's 4 while the bake kept phi within 3-6."""
        rs = self.spec["swivel"].get("rule_step")
        if not rs or not getattr(self, "_baking", False) or self._step_scale != 1.0:
            return prev, None
        pvp, tp = self._elbow_prev.get(side, (None, None))
        if pvp is None:
            return prev, None
        pc = pvp - np.dot(pvp, u) * u
        if np.linalg.norm(pc) < 1e-6:
            return prev, None
        ph = float(np.arctan2(np.dot(pc, e2), np.dot(pc, e1)))
        if prev is not None:
            ph = prev + ((ph - prev + np.pi) % (2.0 * np.pi) - np.pi)
        el = self.spec["qa"]["motion"]["elbow"]
        v = float(np.linalg.norm(T - tp)) * self.fps
        ms = el["swivel_fast_deg"] if v >= el["fast_hand_ms"] else el["swivel_slow_deg"]
        if h > 0.03:
            ms = min(ms, np.degrees((el["speed_ratio"] * v + el["speed_add_ms"]) / (h * self.fps)))
        return ph, max(0.5, rs * ms)

    def note_elbow(self, side, phi, e1, e2, T):
        """(kept for the GPU port's call; the bake now records the final elbow at the frame's end: note_final)"""
        return None

    def note_final(self, W):
        """In the bake: each elbow's final direction off its shoulder-wrist line as the anatomy QA measures it (the
        shoulder may have risen with the clavicle and the left hand moved off the gear after best_pole chose the
        swivel), for the next frame's carried swivel (carried_prev) and the smoothing pass (bake_smooth)."""
        if not getattr(self, "_baking", False):
            return
        ix = self.rig.index
        for s_ in "rl":
            S_, E_, H_ = (W[ix[f"{b_}_{s_}"]][:3, 3] for b_ in ("upperarm", "lowerarm", "hand"))
            w_ = ac.unit(H_ - S_)
            off = E_ - S_ - np.dot(E_ - S_, w_) * w_
            h_ = float(np.linalg.norm(off))
            if h_ > 1e-6:
                self._elbow_prev[s_] = (off / h_, H_.copy())
            rec = getattr(self, "_rec", None)
            if rec is not None:
                rec[s_].append(off.copy())

    def forced_phi(self, side, u, e1, e2, prev):
        """The bake's second pass (bake_smooth.swivel_s): the elbow's direction given per frame (the first pass's
        final directions smoothed over time), as a swivel angle in this frame's (e1, e2); None = search."""
        fz = getattr(self, "_force", None)
        fr = getattr(self, "_frame", None)
        if not fz or fr is None or fz.get(side) is None:
            return None
        pv = fz[side][fr]
        if pv is None or not np.all(np.isfinite(pv)):
            return None
        pc = pv - np.dot(pv, u) * u
        if np.linalg.norm(pc) < 1e-6:
            return None
        ph = float(np.arctan2(np.dot(pc, e2), np.dot(pc, e1)))
        if prev is not None:
            ph = prev + ((ph - prev + np.pi) % (2.0 * np.pi) - np.pi)
        return ph

    def record_grid(self, side, cost, u, e1, e2, prev, wl, T, h):
        """The bake's first pass (bake_smooth.swivel_s): this frame's swivel cost (best_pole's, without the steady
        term) round the shoulder-wrist axis u on a 2-degree grid, in a reference carried from frame to frame as the
        anatomy QA carries the elbow's direction (the last frame's reference projected onto this frame's plane), so a
        grid step between frames is the QA's swivel change."""
        ref = self._ref.get(side)
        if ref is not None:
            ref = ref - np.dot(ref, u) * u
        ref = ac.unit(ref) if ref is not None and np.linalg.norm(ref) > 1e-6 else e1.copy()
        self._ref[side] = ref
        ref2 = np.cross(u, ref)
        al = np.radians(np.arange(0.0, 360.0, 2.0))
        dirs = np.cos(al)[:, None] * ref + np.sin(al)[:, None] * ref2
        phis = np.arctan2(dirs @ e2, dirs @ e1)
        cs = np.array([cost(p_) for p_ in phis])
        if prev is not None:
            cs -= wl["steady"] * (1.0 - np.cos(phis - prev))
        self._rec_grid[side].append(dict(c=cs, ref=ref, u=u.copy(), T=np.array(T, float), h=float(h)))

    def best_pole(self, side, S, H, hint, chest, commit=True, grid_only=False):
        """A pole point for the elbow: the swivel angle round the shoulder->wrist axis with the least cost =
        wrist flexion/extension and radial/ulnar deviation against their comfortable ranges, the elbow's distance
        into a 0.2 m cylinder round the chest, the distance from the spec's pole, the jump from the last frame."""
        rig = self.rig
        L1, L2 = rig.len[f"upperarm_{side}"], rig.len[f"lowerarm_{side}"]
        T = H[:3, 3]
        d = T - S
        D = np.linalg.norm(d)
        u = d / max(D, 1e-9)
        Dc = min(max(D, abs(L1 - L2) + 1e-4), 0.999 * (L1 + L2))
        a = (L1 * L1 - L2 * L2 + Dc * Dc) / (2.0 * Dc)
        h = np.sqrt(max(L1 * L1 - a * a, 0.0))
        Tc = S + Dc * u
        e1 = hint - S - np.dot(hint - S, u) * u
        e1 = ac.unit(e1) if np.linalg.norm(e1) > 1e-6 else ac.unit(np.cross(u, [1.0, 0.0, 0.0]))
        e2 = np.cross(u, e1)
        Rh_rest = rig.rest[rig.index[f"hand_{side}"]][:3, :3]
        share = self.spec["forearm_twist"]
        pn = -1.0 if side == "r" else 1.0
        wl = self.swivel_settings()
        prev = self._phi.get(side)
        tw_ref = self._phi.get(f"tw_{side}")
        prev, ms_rule = self.carried_prev(side, prev, u, e1, e2, T, h)

        def cost(phi):
            pv = np.cos(phi) * e1 + np.sin(phi) * e2
            E = S + a * u + h * pv
            f = ac.unit(Tc - E)
            y_u = ac.unit(E - S)
            z_u = f - np.dot(f, y_u) * y_u
            z_u = ac.unit(z_u) if np.linalg.norm(z_u) > 1e-6 else ac.unit(pv - np.dot(pv, y_u) * y_u)
            x_u = np.cross(y_u, z_u)
            Rl = np.column_stack([x_u, f, np.cross(x_u, f)])
            tw = ac.twist_about(Rl.T @ H[:3, :3], np.array([0.0, 1.0, 0.0]))
            if tw_ref is not None:
                tw = tw + 2.0 * np.pi * np.round((tw_ref - tw) / (2.0 * np.pi))
            Rl2 = Rl @ ac.rot([0.0, 1.0, 0.0], share * tw)
            y = Rh_rest.T @ (Rl2.T @ H[:3, :3]) @ np.array([0.0, 1.0, 0.0])
            flex = np.degrees(np.arctan2(pn * y[0], y[1]))
            dev = np.degrees(np.arctan2(y[2], y[1]))
            r1 = flex / (wl["flex"] if flex > 0 else wl["ext"])
            r2 = dev / (wl["radial"] if dev > 0 else wl["ulnar"])
            c = r1 * r1 + r2 * r2
            # past `excess_from` of the range the cost climbs steeply (a branch of the swivel that bends the wrist
            # past its range is left even against the frame-to-frame steadiness)
            ex = wl.get("excess_from", 9.0)
            c += wl.get("excess_weight", 0.0) * (max(0.0, abs(r1) - ex) ** 2 + max(0.0, abs(r2) - ex) ** 2)
            r = np.hypot(E[0] - chest[0], E[2] - chest[2])
            c += max(0.0, (wl["chest_r"] - r) / 0.03) ** 2
            # the elbow out from the body (swivel.elbow_out_<side>: [metres outside the shoulder joint, tolerance m]):
            # added for the user's 2026-12-10 request for the right arm away from the body, which they withdrew on
            # 2026-12-11 (elbows by natural anatomy): v06 round 29 sets no such term; kept for a clip that needs it
            # (the angler faces +Z, his left is +X)
            eo = wl.get(f"elbow_out_{side}")
            if eo and self._lat is not None:
                # measured across the chest (the clavicles' line), so a turned torso or an overhead cast keeps its sense
                out = float(np.dot(E - S, self._lat)) * (1.0 if side == "r" else -1.0)
                c += max(0.0, (eo[0] - out) / eo[1]) ** 2
            # the elbow under the shoulder (swivel.elbow_low_<side>: [metres under the shoulder joint, tolerance m],
            # a clip's own setting): with the hand low and the elbow held out, the least wrist bend lifted the elbow
            # to the shoulder's height and the forearm hung steeply down to the handle (Codex on bail_close_crank)
            el = wl.get(f"elbow_low_{side}")
            if el:
                c += max(0.0, (el[0] - float(S[1] - E[1])) / el[1]) ** 2
            # the anatomy rules' C1 (swivel.elbow_line_<side>: [the largest share, tolerance]): the elbow's way off
            # the shoulder-wrist line (pv) never pointing in across the chest (its part along the clavicles' line
            # towards the other side), and with the wrist under the shoulder never up; measured as anim_motion's QA
            # (a third number = the term's least weight on a nearly straight arm, rising to 1 at h = 3 cm: round 31's
            # overhead casts straightened the arm at the release, where a gate at 3 cm left the swivel free; it
            # drifted inwards and the arm bent again in the settle with the elbow across the chest, trapped there)
            eln = wl.get(f"elbow_line_{side}")
            if eln and self._lat is not None and (h >= 0.03 or len(eln) > 2):
                wt = min(1.0, max(eln[2], h / 0.03)) if len(eln) > 2 else 1.0
                inward = -float(np.dot(pv, self._lat)) * (1.0 if side == "r" else -1.0)
                c += wt * max(0.0, (inward - eln[0]) / eln[1]) ** 2
                if T[1] < S[1]:
                    c += wt * max(0.0, (float(pv[1]) - eln[0]) / eln[1]) ** 2
            # the anatomy rules' A for the shoulder (swivel.shoulder_rot: [internal, external rotation's largest, deg;
            # tolerance, deg; the elbow's least bend where it is judged, deg]): the humerus's rotation as the QA
            # measures it, the forearm's direction about the humerus against the forward direction carried by the
            # least rotation from the arm hanging down (round 30: 14 frames of 77-142 deg internal, 147-152 external)
            shr = wl.get("shoulder_rot")
            if shr and self._thor is not None:
                up_, fw_ = self._thor
                uh = ac.unit(E - S)
                fo = ac.unit(T - E)
                c_ = float(np.dot(-up_, uh))
                if np.degrees(np.arccos(np.clip(np.dot(uh, fo), -1.0, 1.0))) >= shr[3] and c_ > -0.999:
                    ax_ = np.cross(-up_, uh)
                    axf = np.cross(ax_, fw_)
                    nref = fw_ + axf + np.cross(ax_, axf) / (1.0 + c_)
                    nrp = nref - np.dot(nref, uh) * uh
                    fp = fo - np.dot(fo, uh) * uh
                    rr = np.degrees(np.arctan2(np.dot(np.cross(nrp, fp), uh), np.dot(nrp, fp))) * (1.0 if side == "r" else -1.0)
                    c += max(0.0, (-rr - shr[0]) / shr[2]) ** 2 + max(0.0, (rr - shr[1]) / shr[2]) ** 2
            ar = wl.get("arm_rule")
            if ar and self._lat is not None:
                # rule I (anim_motion.arm_hang): the upper arm from the vertical, the elbow off the torso's side
                v_ = E - S
                ang_ = np.degrees(np.arccos(np.clip(-v_[1] / max(np.linalg.norm(v_), 1e-9), -1.0, 1.0)))
                lh = np.array([self._lat[0], 0.0, self._lat[2]])
                lh = lh / max(np.linalg.norm(lh), 1e-9)
                out_ = float(v_ @ lh) * (1.0 if side == "r" else -1.0)
                ah = abs(float(v_ @ np.array([lh[2], 0.0, -lh[0]])))
                dd = np.hypot(max(0.0, out_), max(0.0, ah - ar[2]))
                c += ar[5] * ((max(0.0, ang_ - ar[0]) / ar[3]) ** 2 + (max(0.0, dd - ar[1]) / ar[4]) ** 2)
            if self._torso is not None and wl.get("forearm_radius"):
                tree, Pt, Nt = self._torso
                ts = np.array([0.0, 0.33, 0.66, 0.9])
                X = E[None, :] + ts[:, None] * (T - E)[None, :]
                rad = wl["forearm_radius"][0] + ts * (wl["forearm_radius"][1] - wl["forearm_radius"][0])
                dq, jq = tree.query(X)
                dep = -np.einsum("ij,ij->i", X - Pt[jq], Nt[jq]) + rad
                dep[dq > 0.12] = 0.0
                c += float(((np.clip(dep, 0.0, None) / 0.01) ** 2).sum())
            if self._rodtree is not None and wl.get("rod_radius"):
                # the rod's handle and first sections outside the forearm (elbow to most of the way to the wrist)
                ts2 = np.linspace(0.0, wl.get("rod_along", 0.8), 6)
                X2 = E[None, :] + ts2[:, None] * (T - E)[None, :]
                rad2 = wl["rod_radius"][0] + ts2 * (wl["rod_radius"][1] - wl["rod_radius"][0])
                dq2, _ = self._rodtree.query(X2)
                c += float(((np.clip(rad2 - dq2, 0.0, None) / 0.01) ** 2).sum())
            if prev is not None:
                c += wl["steady"] * (1.0 - np.cos(phi - prev))
            return c
        if getattr(self, "_rec_grid", None) is not None and commit:
            self.record_grid(side, cost, u, e1, e2, prev, wl, T, h)
        if grid_only:
            return None
        fph = self.forced_phi(side, u, e1, e2, prev)
        if fph is not None:
            self.last_cost = cost(fph)
            if commit:
                self._phi[side] = fph
            return S + a * u + 0.3 * (np.cos(fph) * e1 + np.sin(fph) * e2)
        ms = wl.get("max_step_deg")
        if ms:
            ms = min(180.0, ms * self._step_scale)
        guide = getattr(self, "_guide", {}).get(side)
        if guide is not None and ms and self._step_scale == 1.0:
            # follow the solver's swivel: the window's middle moves towards it at most swivel_guide.max_step_deg a
            # frame (default the swivel's own) and the search looks half a step either way of it
            ms = float(getattr(self, "_guide_step", None) or ms)
            if ms_rule is not None:
                ms = min(ms, ms_rule)
            g = float(guide)
            if prev is None:
                mid = g
            else:
                dg = (g - prev + np.pi) % (2.0 * np.pi) - np.pi
                mid = prev + float(np.clip(dg, -np.radians(ms), np.radians(ms)))
            phis = mid + np.radians(np.linspace(-0.5 * ms, 0.5 * ms, 9))
            st = np.radians(ms / 16.0)
            prev_w = (mid, 0.5 * ms)
        elif prev is not None and ms:
            if ms_rule is not None:
                ms = min(ms, ms_rule)
            prev_w = (prev, ms)
            # the elbow swings at most max_step_deg round the shoulder-wrist line a frame (no flip to another
            # branch: the wrist's excess cost draws it over in steps)
            phis = prev + np.radians(np.linspace(-ms, ms, 9))
            st = np.radians(ms / 8.0)
        else:
            prev_w = None
            phis = np.radians(np.arange(-180, 180, 7.5))
            st = np.radians(7.5)
        cs = np.array([cost(p) for p in phis])
        k = int(np.argmin(cs))
        lo, hi = phis[k] - st, phis[k] + st
        if prev_w is not None:
            lo, hi = max(lo, prev_w[0] - np.radians(prev_w[1])), min(hi, prev_w[0] + np.radians(prev_w[1]))
        for _ in range(16):
            m1, m2 = lo + (hi - lo) / 3, hi - (hi - lo) / 3
            if cost(m1) < cost(m2):
                hi = m2
            else:
                lo = m1
        phi = 0.5 * (lo + hi)
        self.last_cost = cost(phi)
        if commit:
            self._phi[side] = phi
            self.note_elbow(side, phi, e1, e2, T)
        return S + a * u + 0.3 * (np.cos(phi) * e1 + np.sin(phi) * e2)

    def butt_roll(self, Mrod, W, hint):
        """The left hand's roll round the butt (the rod's +Y) with the least wrist bend: the butt is round, so the
        hand may hold it from any side; near the last frame's roll."""
        rig = self.rig
        sh = W[rig.index["upperarm_l"]][:3, 3]
        chest = W[rig.index["spine_03"]][:3, 3]
        self._lat = ac.unit(W[rig.index["clavicle_r"]][:3, 3] - W[rig.index["clavicle_l"]][:3, 3])
        Rt_ = W[rig.index["spine_03"]][:3, :3] @ rig.rest_world[rig.index["spine_03"]][:3, :3].T
        self._thor = (Rt_[:, 1].copy(), Rt_[:, 2].copy())
        G = self.grips["left_butt"]["G"]
        rl = self.spec["butt_roll"]
        prev = self._roll

        def cost(r):
            H = Mrod @ ac.M4(ac.rot([0.0, 1.0, 0.0], r)) @ G
            self.best_pole("l", sh, H, sh + hint, chest, commit=False)
            return self.last_cost + rl["steady"] * (1.0 - np.cos(r - prev)) + rl["home"] * (1.0 - np.cos(r))
        rs = np.radians(np.arange(-rl["range_deg"], rl["range_deg"] + 1e-6, 10.0))
        cs = [cost(r) for r in rs]
        r = rs[int(np.argmin(cs))]
        lo, hi = r - np.radians(10), r + np.radians(10)
        for _ in range(10):
            m1, m2 = lo + (hi - lo) / 3, hi - (hi - lo) / 3
            if cost(m1) < cost(m2):
                hi = m2
            else:
                lo = m1
        self._roll = 0.5 * (lo + hi)
        return self._roll

    def world_obstacles(self, Mrod, theta, bail, drag, slip):
        ob = ac.Obstacles()
        for n, s in self.surf_rod.items():
            ob.add(n, s, Mrod)
        ob.add("Handle_env", self.rod.envelope, Mrod)
        pf = self.reel.part_frames(theta, bail, drag, slip)
        for k, s in self.surf_reel.items():
            kk = k.split("_")[0]
            ob.add("reel_" + k, s, Mrod @ self.reel_in_rod @ (pf[kk] if kk in pf else pf[self.reel.parts[k][2]]))
        return ob

    def blend_frames(self, frames, Mrod, lift, away=None):
        """Weighted blend of hand frames (position lerp, rotation by weighted slerp), lifted off the reel by `lift`
        (m) towards `away` (the rod's frame; default its left and up) while the weights are mixed."""
        if len(frames) == 1:
            return frames[0][0]
        ws = np.array([w for _, w in frames])
        ws = ws / ws.sum()
        p = sum(w * M[:3, 3] for (M, _), w in zip(frames, ws))
        R = frames[0][0][:3, :3]
        acc = ws[0]
        for (M, _), w in zip(frames[1:], ws[1:]):
            acc += w
            R = ac.slerp_m(R, M[:3, :3], w / acc)
        mix = 1.0 - ws.max()
        away = Mrod[:3, :3] @ ac.unit(np.array([-0.7, 0.0, 0.7]) if away is None else np.asarray(away, float))
        p = p + 2.0 * mix * lift * away
        return ac.M4(R, p)

    def blend_fingers(self, local, shapes):
        if not shapes:
            return
        rig = self.rig
        ws = np.array([w for _, w in shapes])
        ws = ws / ws.sum()
        bones = shapes[0][0]["local"].keys()
        for b in bones:
            R = shapes[0][0]["local"][b]
            acc = ws[0]
            for (g, _), w in zip(shapes[1:], ws[1:]):
                acc += w
                R = ac.slerp_m(R, g["local"][b], w / acc)
            local[rig.index[b]][:3, :3] = R

    def upright(self, local, W):
        """spec.posture (the user: "why is he so hunched?"): the back's segments in the side view (atan2(dz, dy) of
        the joints, + = forward, the angler faces +Z) brought within posture.targets after the torso's keys: the
        lower back (pelvis -> spine_03) within back_deg by turning spine_01, the upper back (spine_03 -> neck_01) at
        most upper_max_deg forward by turning spine_03. The torso's keys turned the idle's already forward chest
        (+7 deg at rest) to +26 deg in the hold with the lower back leaning back (-8): hips forward, chest sunk,
        shoulders and head down. The arms are solved after this, so the reach goes to the shoulders and elbows."""
        tg = getattr(self, "_posture", None)
        if tg is None:
            po = self.spec.get("posture")
            if not po:
                return W
            tg = po.get("targets", {})
        rig = self.rig
        ix = rig.index
        soft = getattr(self, "_posture_soft", 0.0)

        def lean(a, b):
            d = W[ix[b]][:3, 3] - W[ix[a]][:3, 3]
            return float(np.degrees(np.arctan2(d[2], d[1])))
        lo, hi = tg.get("back_deg", [-90.0, 90.0])
        for bone, seg, lo_, hi_ in (("spine_01", ("pelvis", "spine_03"), lo, hi),
                                    ("spine_03", ("spine_03", "neck_01"), -90.0, tg.get("upper_max_deg", 90.0))):
            for it_ in range(6):
                g = lean(*seg)
                if it_ == 0:
                    # posture.soft_deg: a soft limit (smooth min/max of the angle and the limit) instead of a clamp,
                    # so an angle near its limit eases into it (round 2: the clamp's corners showed as jerks)
                    want = soft_clamp(g, lo_, hi_, soft)
                c = want - g
                if abs(c) < 0.02:
                    break
                i = ix[bone]
                rig.set_world_rot(local, W, bone, ac.rot([1.0, 0.0, 0.0], c * DEG) @ W[i][:3, :3])
                W = rig.world(local)
        return W

    def look_at(self, local, W, target):
        rig = self.rig
        h = rig.index["Head"]
        n = rig.index["neck_01"]
        eye = W[h][:3, 3] + W[h][:3, :3] @ np.array([0.0, 0.09, 0.08])
        want = ac.unit(target - eye)
        cur = ac.unit(W[h][:3, :3] @ np.array([0.0, 0.0, 1.0]))
        # yaw and pitch between them, limited
        cy, wy = np.arctan2(cur[0], cur[2]), np.arctan2(want[0], want[2])
        cp, wp = np.arcsin(np.clip(cur[1], -1, 1)), np.arcsin(np.clip(want[1], -1, 1))
        dy = np.clip((wy - cy + np.pi) % (2 * np.pi) - np.pi, -75 * DEG, 75 * DEG)
        dp = np.clip(wp - cp, -50 * DEG, 40 * DEG)
        side = ac.unit(np.cross([0.0, 1.0, 0.0], cur))
        for b, s in ((n, 0.45), (h, 0.55)):
            Rw = ac.rot([0.0, 1.0, 0.0], s * dy) @ ac.rot(side, -s * dp) @ W[b][:3, :3]
            rig.set_world_rot(local, W, rig.nodes[b]["name"], Rw)
            W = rig.world(local)
        # spec.posture.targets.neck_max_deg: the neck (neck_01 -> Head in the side view) at most that far forward;
        # the head keeps its world rotation (the gaze), so the look down becomes a nod of the head on the neck
        tg_ = getattr(self, "_posture", None)
        if tg_ is None:
            tg_ = (self.spec.get("posture") or {}).get("targets", {})
        nm = tg_.get("neck_max_deg")
        if nm is not None:
            Rh = W[h][:3, :3].copy()
            soft = getattr(self, "_posture_soft", 0.0)
            for it_ in range(6):
                d = W[h][:3, 3] - W[n][:3, 3]
                g_ = float(np.degrees(np.arctan2(d[2], d[1])))
                if it_ == 0:
                    want = soft_clamp(g_, -90.0, nm, soft)
                c = want - g_
                if abs(c) < 0.02:
                    break
                rig.set_world_rot(local, W, "neck_01", ac.rot([1.0, 0.0, 0.0], c * DEG) @ W[n][:3, :3])
                W = rig.world(local)
            rig.set_world_rot(local, W, "Head", Rh)
            W = rig.world(local)

    # ---------------- the pose solver
    def solve_track(self, tr, name, meta):
        """Moves the rod's keys so the body can hold them: at every time the rod is keyed, the seat point is moved
        (dx, dy, dz) and the rod rolled about its blank (droll) to the least cost of
            both wrists against the QA's limits x pose_solver.margin (each excess squared, x weight) and their
            bend (lightly), the arms' reach over reach_soft, the forearms and the backs of the hands inside the
            torso, the rod pushed out of the figure, and the move itself (scale_m, scale_roll_deg)
        (Nelder-Mead from the clip's own key; each key's answer cached in OUT/pose_solve.json by its inputs). The
        rod's direction (yaw, pitch) and the timing stay the clip's own: they carry the motion and the physics."""
        ps = self.spec.get("pose_solver")
        if not ps:
            return tr
        # a clip may override solver settings (pose_solver in its spec entry, e.g. a longer search): part of its keys
        ps_own = self.spec["clips"].get(name, {}).get("pose_solver") or {}
        ps = {**ps, **ps_own, **{k: {**(ps.get(k) or {}), **ps_own[k]} for k in ("rules", "aim")
                                 if isinstance(ps_own.get(k), dict) and isinstance(ps.get(k), dict)}}
        from scipy.optimize import minimize
        ts = sorted({k[0] for k in tr.keys.get("rod_at", [])} | {k[0] for k in tr.keys.get("rod_ypr", [])})
        # keys in between where the clip's keys are far apart (the wrists between two good keys can still bend past
        # their range): at most max_gap_s apart
        more = []
        gap = self.spec["clips"].get(name, {}).get("max_gap_s", ps["max_gap_s"])
        for a_, b_ in zip(ts[:-1], ts[1:]):
            n_ = int(np.ceil((b_ - a_) / gap - 1e-9))
            more += [a_ + (b_ - a_) * j / n_ for j in range(1, n_)]
        ts = sorted(set(ts) | set(round(v, 6) for v in more))
        self.load_solved(name)
        lim = np.array(self.spec["qa"]["wrist_deg"], float) * ps["margin"]
        # pose_solver.neutral_wrist (a clip's own: the user on 0.22.2, "the whole arm casts, so the wrist does not break
        # with the fixed grip"): {"sides": "r", "weight": w} adds w x ((flexion / its QA limit)^2 + (deviation / its QA
        # limit)^2) of those wrists at every key, so the seat moves (the shoulder, the elbow and the trunk carry the rod)
        # until the wrist sits in the middle of its range, not at its edge
        nw = ps.get("neutral_wrist") or None
        qa_lim = np.array(self.spec["qa"]["wrist_deg"], float)
        L_, loop_, cyc_ = meta["length"], meta.get("loop", False), meta.get("base_cycles", 0)
        rules_all = self.rule_limits(name) if ps.get("rules") else None
        # pose_solver.aim (the coordinator, 2026-12-12): in the static clips it names, the rod's direction joins the
        # search (yaw, pitch within max_deg of the clip's own), held inside the posture's P1 (pitch) and P2 (yaw off the
        # body's forward) x margin, with P3 (the butt under the right forearm) as a cost: the handle follows the forearm
        aim = ps.get("aim") or None
        aim_on = bool(aim) and name in aim.get("clips", [])
        dim = 6 if aim_on else 4
        aim_lim = self.aim_limits(name, aim) if aim_on else None

        def base_of(t_):
            # the base body's time as bake() gives it
            return (t_ / L_) * cyc_ * self.idle_len if (loop_ and cyc_) else t_
        rig = self.rig
        chans = sorted(tr.keys)
        out_at, out_ypr = [], []
        prev, t_prev = None, None
        phi_prev = {}
        swiv = {"r": [], "l": []}
        uses_bail = any(float(np.atleast_1d(v_)[2]) > 0.0 for _, v_ in tr.keys.get("left", []))

        def note_swivel(tk_, ph):
            for s_, v_ in ph.items():
                if s_ not in swiv:
                    continue
                if swiv[s_]:
                    last = swiv[s_][-1][1]
                    v_ = last + (v_ - last + np.pi) % (2.0 * np.pi) - np.pi
                swiv[s_].append((tk_, np.asarray(float(v_))))
        for tk in ts:
            base_at = np.asarray(tr("rod_at", tk), float)
            base_ypr = np.asarray(tr("rod_ypr", tk), float)
            inp = {c: np.round(np.atleast_1d(tr(c, tk)).astype(float), 5).tolist() for c in chans}
            # steady from key to key: the last key's answer is the start and a pull (its scale grows with the time
            # between the keys), so a slow sway does not wander round the cost's flat floor
            cont = None
            if prev is not None:
                dt = tk - t_prev
                cont = (prev, ps["steady_m"][0] + ps["steady_m"][1] * dt, ps["steady_deg"][0] + ps["steady_deg"][1] * dt)
            kin = [inp, self._solver_key, None if prev is None else
                   [np.round(prev, 4).tolist(), round(tk - t_prev, 4),
                    {k_: round(float(v_), 3) for k_, v_ in sorted(phi_prev.items())}]]
            if uses_bail:
                kin.append(self.no_status(self.spec.get("bail_hand")))      # the bail grip's own settings (clips that use it)
            if ps_own:
                kin.append(self.no_status(ps_own))
            if self._swivel_over:
                kin.append(self.no_status(self._swivel_over))
            # the rules hold up to a clip's hold_until_s (the strike: only before the blow)
            rules_on = rules_all if (rules_all and (rules_all["until"] is None or tk <= rules_all["until"] + 1e-6)) else None
            if rules_on:
                kin.append(["rules", self.no_status(ps["rules"]), round(self.fps, 3)])
            if aim_on:
                kin.append(["aim", self.no_status(aim), aim_lim])
            key = hashlib.sha1(json.dumps(kin, sort_keys=True).encode()).hexdigest()[:16]
            hit = self._solved.get(key)
            if hit is not None:
                x = np.array(hit["x"])
            else:
                tt = Track()
                tt.period = tr.period
                tt.keys = {c: list(v) for c, v in tr.keys.items()}

                def cost(x, terms=False):
                    tt.keys["rod_at"] = [(tk, base_at + x[:3])]
                    tt.keys["rod_ypr"] = [(tk, base_ypr + self.aim_delta(x))]
                    # the elbow's swivel from the last key's, as far as the frames between can swing it
                    self._phi = dict(phi_prev)
                    self._step_scale = max(1.0, (tk - t_prev) * self.fps) if t_prev is not None else 1.0
                    self._roll = 0.0
                    e = self.evaluate(tt, tk, base_of(tk), dry=True)
                    c = 0.0
                    info = {}
                    for s_ in "rl":
                        fl, dv = ac.wrist_angles(rig, e["local"], s_)
                        r1 = fl / lim[0] if fl > 0 else -fl / lim[1]
                        r2 = dv / lim[2] if dv > 0 else -dv / lim[3]
                        c += ps["wrist_weight"] * (max(0.0, r1 - 1.0) ** 2 + max(0.0, r2 - 1.0) ** 2) + \
                            ps["bend_weight"] * (r1 * r1 + r2 * r2)
                        if nw and s_ in nw.get("sides", "r"):
                            n1 = fl / qa_lim[0] if fl > 0 else -fl / qa_lim[1]
                            n2 = dv / qa_lim[2] if dv > 0 else -dv / qa_lim[3]
                            c += float(nw["weight"]) * (n1 * n1 + n2 * n2)
                        reach = e["arms"][s_]["reach"]
                        c += ps["reach_weight"] * (max(0.0, reach - ps["reach_soft"]) / 0.02) ** 2
                        c += (self.terms["fore"][s_] / ps["fore_m"]) ** 2
                        info[s_] = (round(fl, 1), round(dv, 1), round(reach, 3), round(self.terms["fore"][s_] * 1000, 1))
                    c += (self.terms["push"] / ps["push_m"]) ** 2
                    # the QA's pose rules as costs (pose_solver.rules): the solver meets them itself instead of rounds
                    # of A/B variants looking for a seat point that does
                    if rules_on:
                        rc_, ri_ = self.rule_cost(e, name, rules_on)
                        c += ps["rules"]["weight"] * rc_
                        if terms:
                            info["rules"] = ri_
                    # the elbows' own cost at the swivel they took (pose_solver.swivel_weight): a rod move that eases
                    # one wrist must not buy it with the other arm's elbow (round 30's reel: rolling the rod 4-5 deg
                    # for the left wrist on the crank lifted the right elbow from 134 to 16-45 mm under the shoulder)
                    if ps.get("swivel_weight"):
                        c += ps["swivel_weight"] * sum(self.terms["swivel"].values())
                        if terms:
                            info["swivel"] = {k_: round(v_, 2) for k_, v_ in self.terms["swivel"].items()}
                    if aim_on:
                        ac_, ai_ = self.aim_cost(e, x, aim, aim_lim)
                        c += ac_
                        if terms:
                            info["aim"] = ai_
                    c += float(((x[:3] / ps["scale_m"]) ** 2).sum()) + (x[3] / ps["scale_roll_deg"]) ** 2
                    if cont is not None:
                        c += float((((x[:3] - cont[0][:3]) / cont[1]) ** 2).sum()) + ((x[3] - cont[0][3]) / cont[2]) ** 2
                        if aim_on:
                            c += float((((x[4:6] - cont[0][4:6]) / cont[2]) ** 2).sum())
                    if terms:
                        info["push_mm"] = round(self.terms["push"] * 1000, 1)
                        return c, info
                    return c
                x0 = np.zeros(dim) if prev is None else prev.copy()
                simplex = np.vstack([np.zeros(dim), np.diag([0.03, 0.03, 0.03, 8.0, 5.0, 5.0][:dim])])
                fev = int(aim.get("maxfev", 2 * ps["maxfev"])) if aim_on else ps["maxfev"]
                best = None
                for start in ps.get("starts", [[0, 0, 0, 0]]):
                    st_ = np.zeros(dim)
                    st_[:min(dim, len(start))] = np.asarray(start, float)[:dim]
                    sm = simplex + x0 + st_
                    r = minimize(cost, sm[0], method="Nelder-Mead",
                                 options=dict(initial_simplex=sm, xatol=0.002, fatol=0.005, maxfev=fev))
                    if best is None or r.fun < best.fun:
                        best = r
                # the warm start (the last key's answer) can sit in a worse elbow branch than no move at all (v06
                # round 9, cast_side_p70 at 0.2 s: 398 without a move, 544 from the warm start, the left forearm
                # 93 mm in the chest): then solve again from no move
                if prev is not None and cost(np.zeros(dim)) < best.fun:
                    sm = simplex.copy()
                    r = minimize(cost, sm[0], method="Nelder-Mead",
                                 options=dict(initial_simplex=sm, xatol=0.002, fatol=0.005, maxfev=fev))
                    if r.fun < best.fun:
                        best = r
                x = np.round(best.x, 5)             # as cached
                c0, i0 = cost(np.zeros(dim), True)
                c1, i1 = cost(x, True)
                self._solved[key] = dict(x=[round(float(v), 5) for v in x], clip=name, t=round(tk, 4),
                                         cost=[round(c0, 3), round(c1, 3)], before=i0, after=i1)
                self.log(f"[solve] {name} t {tk:.2f}: move {np.round(x[:3] * 1000).tolist()} mm roll {x[3]:.1f}"
                         + (f" yaw {x[4]:+.1f} pitch {x[5]:+.1f}" if aim_on else "") + ", "
                         f"cost {c0:.2f} -> {c1:.2f}  {i0} -> {i1}")
            # the swivel the answer leaves (the next key starts from it; cached with the answer, so a rebuild meets
            # the very keys the solver wrote)
            if hit is not None and "phi" in hit:
                phi_prev = {k_: float(v_) for k_, v_ in hit["phi"].items()}
                note_swivel(tk, phi_prev)
                prev, t_prev = x.copy(), tk
                out_at.append((tk, base_at + x[:3]))
                out_ypr.append((tk, base_ypr + self.aim_delta(x)))
                continue
            tt = Track()
            tt.period = tr.period
            tt.keys = {c: list(v) for c, v in tr.keys.items()}
            tt.keys["rod_at"] = [(tk, base_at + x[:3])]
            tt.keys["rod_ypr"] = [(tk, base_ypr + self.aim_delta(x))]
            self._phi = dict(phi_prev)
            self._step_scale = max(1.0, (tk - t_prev) * self.fps) if t_prev is not None else 1.0
            self._roll = 0.0
            self.evaluate(tt, tk, base_of(tk), dry=True)
            phi_prev = {k_: float(v_) for k_, v_ in self._phi.items()}
            self._solved[key]["phi"] = phi_prev
            note_swivel(tk, phi_prev)
            self._step_scale = 1.0
            prev, t_prev = x.copy(), tk
            out_at.append((tk, base_at + x[:3]))
            out_ypr.append((tk, base_ypr + self.aim_delta(x)))
        if loop_ and len(out_at) > 1 and abs(out_at[-1][0] - L_) < 1e-6 and abs(out_at[0][0]) < 1e-6:
            # a loop's last key is its first (solved apart, they differed by a few mm and degrees: a jump at the seam)
            if aim_on:
                # with the rod's direction solved too the first key (solved cold, no key before it) can sit in another
                # branch than the chain (reel_loop, round 41: roll -16 deg at 0 s, +2..9 from 0.4 s on); spreading the
                # ends' difference over the loop (round 41) turned the keys the solver had judged by up to 18 deg and
                # 4 cm (the left arm 49 deg at 4.2 s against 32 at the key): the loop starts from its last key instead
                # (the same pose: a loop's inputs at 0 s are its inputs at its end), which the chain reached steadily
                out_at[0] = (out_at[0][0], out_at[-1][1])
                out_ypr[0] = (out_ypr[0][0], out_ypr[-1][1])
                for s_ in "rl":
                    if len(swiv[s_]) > 1:
                        a0, a1 = float(swiv[s_][0][1]), float(swiv[s_][-1][1])
                        swiv[s_][0] = (swiv[s_][0][0], np.asarray(a1 - 2.0 * np.pi * np.round((a1 - a0) / (2.0 * np.pi))))
            else:
                out_at[-1] = (out_at[-1][0], out_at[0][1])
                out_ypr[-1] = (out_ypr[-1][0], out_ypr[0][1])
                for s_ in "rl":
                    if len(swiv[s_]) > 1:
                        a0, a1 = float(swiv[s_][0][1]), float(swiv[s_][-1][1])
                        swiv[s_][-1] = (swiv[s_][-1][0], np.asarray(a0 + 2.0 * np.pi * np.round((a1 - a0) / (2.0 * np.pi))))
        tr.keys["rod_at"] = out_at
        tr.keys["rod_ypr"] = out_ypr
        for s_ in "rl":
            if swiv[s_]:
                tr.keys[f"swivel_{s_}"] = swiv[s_]
        self._phi = {}
        self._roll = 0.0
        self.save_solved(name)
        return tr

    @staticmethod
    def aim_delta(x):
        """The solver's change of rod_ypr (yaw, pitch, roll) from its answer x: (dx, dy, dz, roll[, yaw, pitch])."""
        return np.array([x[4], x[5], x[3]]) if len(x) > 4 else np.array([0.0, 0.0, x[3]])

    def aim_limits(self, name, aim):
        """pose_solver.aim's limits for clip `name`: the posture's P1 pitch range of its group and P2's yaw cap, both
        narrowed by aim.margin (the QA's own thresholds unchanged), and P3's butt distance x margin."""
        P = ((self.spec.get("qa") or {}).get("posture") or {})
        grp = next((g for g, ns in (P.get("groups") or {}).items() if name in ns), "other")
        pp = P.get("P") or {}
        m = float(aim.get("margin", 0.85))
        out = {"group": grp}
        if grp in pp.get("rod_pitch_deg", {}):
            lo, hi = pp["rod_pitch_deg"][grp]
            out["pitch"] = [lo + (1.0 - m) * (hi - lo) * 0.5, hi - (1.0 - m) * (hi - lo) * 0.5]
        if "rod_yaw_max_deg" in pp:
            out["yaw"] = pp["rod_yaw_max_deg"] * m
        if "butt_forearm_max_m" in pp:
            import anim_posture as ap_
            out["butt_m"] = ap_.butt_limit(pp, name) * m
            bt_ = (pp.get("butt_torso_max_m") or {}).get(name)
            if bt_ is not None:
                out["butt_torso_m"] = bt_ * m
                out["torso_r"] = float(pp.get("torso_radius_m", 0.12))
        return out

    def aim_cost(self, e, x, aim, lim):
        """pose_solver.aim's cost on one dry frame: the direction's change past max_deg (steep), its size (scale_deg),
        P1/P2 past their narrowed limits (deg_tol) and P3 past its distance (m_tol, x p3_weight). Returns (cost, info)."""
        rig, W = self.rig, e["W"]
        ix = rig.index
        dt_, mt_ = float(aim.get("deg_tol", 1.0)), float(aim.get("m_tol", 0.01))
        ang = float(np.hypot(x[4], x[5]))
        c = 100.0 * (max(0.0, ang - float(aim["max_deg"])) / dt_) ** 2 + (ang / float(aim.get("scale_deg", 20.0))) ** 2
        rod_y = e["Mrod"][:3, 1] / max(np.linalg.norm(e["Mrod"][:3, 1]), 1e-9)
        pitch = float(np.degrees(np.arcsin(np.clip(rod_y[1], -1, 1))))
        if getattr(self, "_rule_rest", None) is None:
            self._rule_rest = rig.world(rig.pose())
        fz = W[ix["pelvis"]][:3, :3] @ (self._rule_rest[ix["pelvis"]][:3, :3].T @ np.array([0.0, 0.0, 1.0]))
        fz[1] = 0.0
        fz /= max(np.linalg.norm(fz), 1e-9)
        fl = np.cross([0.0, 1.0, 0.0], fz)
        yaw = float(np.degrees(np.arctan2(rod_y @ fl, rod_y @ fz)))
        w = float(aim.get("posture_weight", 10.0))
        if "pitch" in lim:
            c += w * ((max(0.0, lim["pitch"][0] - pitch) / dt_) ** 2 + (max(0.0, pitch - lim["pitch"][1]) / dt_) ** 2)
        if "yaw" in lim:
            c += w * (max(0.0, abs(yaw) - lim["yaw"]) / dt_) ** 2
        info = {"d_deg": round(ang, 1), "pitch": round(pitch, 1), "yaw": round(yaw, 1)}
        if aim.get("gaze_weight"):
            # the rod along the gaze (anim_posture's P6 measure, sideways only): Codex on game 59 asked for the rod 5-10
            # deg nearer the view's axis after round 41 turned it to the pelvis's forward (the gaze 20 deg off it)
            hf = W[ix["Head"]][:3, :3] @ (self._rule_rest[ix["Head"]][:3, :3].T @ np.array([0.0, 0.0, 1.0]))
            hh = np.array([hf[0], 0.0, hf[2]])
            rh = np.array([rod_y[0], 0.0, rod_y[2]])
            g = float(np.degrees(np.arccos(np.clip(hh @ rh / max(np.linalg.norm(hh) * np.linalg.norm(rh), 1e-9), -1, 1))))
            c += float(aim["gaze_weight"]) * (max(0.0, g - float(aim.get("gaze_max_deg", 10.0))) / dt_) ** 2
            info["gaze"] = round(g, 1)
        if "butt_m" in lim:
            root = e["Mrod"][:3, :3] @ np.asarray(self.rod.points["RodRoot"], float) + e["Mrod"][:3, 3]
            a_, b_ = W[ix["lowerarm_r"]][:3, 3], W[ix["hand_r"]][:3, 3]
            ab = b_ - a_
            t_ = float(np.clip(np.dot(root - a_, ab) / max(np.dot(ab, ab), 1e-12), 0.0, 1.0))
            d = float(np.linalg.norm(root - (a_ + t_ * ab)))
            ex_ = d - lim["butt_m"]
            if "butt_torso_m" in lim:
                a2, b2 = W[ix["pelvis"]][:3, 3], W[ix["spine_02"]][:3, 3]
                ab2 = b2 - a2
                t2 = float(np.clip(np.dot(root - a2, ab2) / max(np.dot(ab2, ab2), 1e-12), 0.0, 1.0))
                et_ = float(np.linalg.norm(root - (a2 + t2 * ab2))) - lim["torso_r"] - lim["butt_torso_m"]
                ex_ = et_ if aim.get("butt_anchor") == "torso" else min(ex_, et_)
            c += float(aim.get("p3_weight", 5.0)) * (max(0.0, ex_) / mt_) ** 2
            info["butt_cm"] = round(d * 100, 1)
        return c, info

    def rule_limits(self, name):
        """The QA's limits that a seat point can meet, for clip `name` (None where none applies): rule I of
        anim_qa (the upper arm from the vertical, the elbow from the torso's side, the reel over the pelvis) in the
        clips of qa.motion.height, and anim_posture's P3 (the butt under the right forearm) and P4 (the shoulders
        not shrugged) in its hold and fight groups. The very thresholds the QA uses, times pose_solver.rules.margin
        (<= 1: aims inside them, so the bake's smoothing between keys keeps the frames within; the QA's own
        thresholds are never changed)."""
        qa = self.spec.get("qa", {})
        rs = self.spec["pose_solver"]["rules"]
        m = float(rs.get("margin", 1.0))
        out = dict(until=None, margin=m)
        hl = (qa.get("motion") or {}).get("height")
        if hl and name in hl.get("clips", []):
            out["until"] = (hl.get("hold_until_s") or {}).get(name)
            if "upperarm_vertical_max_deg" in hl:
                out["arm_deg"] = hl["upperarm_vertical_max_deg"] * m
                out["side_m"] = hl["elbow_side_max_m"] * m
                # a clip's own aim for the elbows at the side, tighter than the QA's (pose_solver.rules of the clip:
                # elbow_side_aim_m; v06 round 51, Codex x3 on games 64-66 asking the left elbow 3-5 cm towards the
                # ribs in the drags and the pump, where the poles alone moved it the other way, out 2-3 cm); the
                # QA's threshold is unchanged
                ov_ = ((self.spec["clips"].get(name, {}).get("pose_solver") or {}).get("rules") or {}).get("elbow_side_aim_m")
                if ov_ is not None:
                    out["side_m"] = min(out["side_m"], float(ov_))
                out["half_depth"] = hl["chest_half_depth_m"]
            rl = hl.get("reel_above_pelvis_m")
            if rl:
                out["reel_m"] = rl.get(name, rl["default"]) * m
        P = (qa.get("posture") or {})
        grp = next((g for g, ns in (P.get("groups") or {}).items() if name in ns), "other")
        if grp in ("hold", "fight") and P.get("P"):
            import anim_posture as ap_
            out["butt_m"] = ap_.butt_limit(P["P"], name) * m
            bt_ = (P["P"].get("butt_torso_max_m") or {}).get(name)
            if bt_ is not None:
                out["butt_torso_m"] = bt_ * m
                out["torso_r"] = float(P["P"].get("torso_radius_m", 0.12))
            out["shrug_m"] = P["P"]["shrug_max_m"][grp] * m
        if P.get("P") and grp in P["P"].get("reel_ahead_m", {}):
            lo_, hi_ = P["P"]["reel_ahead_m"][grp]
            out["ahead_m"] = [lo_ + (1.0 - m) * (hi_ - lo_), hi_ - (1.0 - m) * (hi_ - lo_)]
        return out if len(out) > 2 else None

    def rule_cost(self, e, name, lim):
        """The rules of rule_limits as a cost on one dry frame e: each excess over its limit squared over its
        tolerance (pose_solver.rules: deg_tol, m_tol). Returns (cost, {rule: measured value})."""
        import anim_motion as am
        # a clip may override single rule settings (clips.<name>.pose_solver.rules, e.g. butt_weight in the fight)
        rs = {**self.spec["pose_solver"]["rules"],
              **((self.spec["clips"].get(name, {}).get("pose_solver") or {}).get("rules") or {})}
        dt_, mt_ = float(rs.get("deg_tol", 2.0)), float(rs.get("m_tol", 0.01))
        rig, W = self.rig, e["W"]
        ix = rig.index
        P = {k: W[ix[k]][:3, 3] for k in ("upperarm_l", "upperarm_r", "lowerarm_l", "lowerarm_r", "hand_l", "hand_r",
                                           "pelvis", "neck_01", "spine_02")}
        c, info = 0.0, {}
        if "arm_deg" in lim:
            hint = 0.5 * (P["hand_l"] + P["hand_r"]) - P["pelvis"]
            hint[1] = 0.0
            for s in "lr":
                a, dd, _, _ = am.arm_hang(P["upperarm_l"], P["upperarm_r"], P[f"lowerarm_{s}"], s, hint, lim["half_depth"])
                c += (max(0.0, a - lim["arm_deg"]) / dt_) ** 2 + (max(0.0, dd - lim["side_m"]) / mt_) ** 2
                info[f"arm_{s}"] = (round(a, 1), round(dd * 100, 1))
        if "reel_m" in lim:
            ry = float((e["Mrod"] @ self.reel_in_rod)[1, 3] - P["pelvis"][1])
            c += (max(0.0, ry - lim["reel_m"]) / mt_) ** 2
            info["reel_cm"] = round(ry * 100, 1)
        if "butt_m" in lim:
            root = e["Mrod"][:3, :3] @ np.asarray(self.rod.points["RodRoot"], float) + e["Mrod"][:3, 3]
            a_, b_ = P["lowerarm_r"], P["hand_r"]
            ab = b_ - a_
            t_ = float(np.clip(np.dot(root - a_, ab) / max(np.dot(ab, ab), 1e-12), 0.0, 1.0))
            d = float(np.linalg.norm(root - (a_ + t_ * ab)))
            # rules.butt_weight scales P3 against the other rules and the wrist (the coordinator, 2026-12-12: rule A
            # of the wrist is hard, P3 gives way; with P3 at full weight a cm of it cost more than 5 deg of wrist)
            ex_ = d - lim["butt_m"]
            if "butt_torso_m" in lim:
                # the fight's second anchor: the butt on the belly/hip (a capsule pelvis-spine_02) counts as well
                a2, b2 = P["pelvis"], P["spine_02"]
                ab2 = b2 - a2
                t2 = float(np.clip(np.dot(root - a2, ab2) / max(np.dot(ab2, ab2), 1e-12), 0.0, 1.0))
                dt2 = float(np.linalg.norm(root - (a2 + t2 * ab2))) - lim["torso_r"]
                # rules.butt_anchor "torso": the solver aims the butt at the belly/hip only (v06 round 52: with
                # either anchor the keys of fight_pump switched from the hip to the forearm between 3.46 and 3.65 s,
                # the seat 18 mm and the roll 6 deg in one key, both hands 29 mm in a frame); the QA keeps either
                ex_ = (dt2 - lim["butt_torso_m"]) if rs.get("butt_anchor") == "torso" else min(ex_, dt2 - lim["butt_torso_m"])
                info["butt_torso_cm"] = round(dt2 * 100, 1)
            c += float(rs.get("butt_weight", 1.0)) * (max(0.0, ex_) / mt_) ** 2
            info["butt_cm"] = round(d * 100, 1)
        if "ahead_m" in lim:
            # anim_posture's P9: the reel's mount ahead of the pelvis along the pelvis's horizontal forward
            if getattr(self, "_rule_rest", None) is None:
                self._rule_rest = rig.world(rig.pose())
            fz = W[ix["pelvis"]][:3, :3] @ (self._rule_rest[ix["pelvis"]][:3, :3].T @ np.array([0.0, 0.0, 1.0]))
            fz[1] = 0.0
            fz /= max(np.linalg.norm(fz), 1e-9)
            reel = e["Mrod"][:3, :3] @ self.reel_in_rod[:3, 3] + e["Mrod"][:3, 3]
            ah = float((reel - P["pelvis"]) @ fz)
            c += (max(0.0, lim["ahead_m"][0] - ah) / mt_) ** 2 + (max(0.0, ah - lim["ahead_m"][1]) / mt_) ** 2
            info["ahead_cm"] = round(ah * 100, 1)
        if "shrug_m" in lim:
            if getattr(self, "_rule_rest", None) is None:
                self._rule_rest = rig.world(rig.pose())      # as anim_posture measures the rise
            R = self._rule_rest
            for s in "lr":
                rise = (P[f"upperarm_{s}"][1] - P["neck_01"][1]) - (R[ix[f"upperarm_{s}"]][1, 3] - R[ix["neck_01"]][1, 3])
                c += (max(0.0, rise - lim["shrug_m"]) / mt_) ** 2
                info[f"shrug_{s}_cm"] = round(float(rise) * 100, 1)
        return c, info

    # grip settings that only bend fingers after the hand's frame is chosen (the solver never sees fingers: it reads
    # the hand frames, the arms and the body), left out of the solver's cache key so a finger change keeps the solves
    # (the right thumb's target: after wrap() has chosen the hand's frame; the palm's lift after it reads the palm only)
    FINGER_ONLY = (("left_knob", "tuck"), ("right_seat", "thumb_height"), ("right_seat", "thumb_ahead"),
                   ("right_seat", "hook_out"), ("right_seat", "hook_along"),
                   ("right_seat", "hook_up"), ("right_seat", "hook_via"),
                   ("right_seat", "hook_via_gain"), ("left_free", "flex"))

    @staticmethod
    def no_status(v):
        """v without its *_status / status notes (text for people: a reworded note must not throw the solves away)."""
        if isinstance(v, dict):
            return {k: Builder.no_status(x) for k, x in v.items() if not (k == "status" or k.endswith("_status"))}
        if isinstance(v, list):
            return [Builder.no_status(x) for x in v]
        return v

    def grips_for_solver(self):
        gs = copy.deepcopy(self.spec["grips"])
        gs.pop("curl_max_deg", None)
        gs.pop("curl_max_status", None)
        for g, k in self.FINGER_ONLY:
            if isinstance(gs.get(g), dict):
                gs[g].pop(k, None)
        return gs

    def load_solved(self, clip=None):
        ps = self.spec.get("pose_solver")
        self._solver_key = hashlib.sha1(json.dumps(self.no_status(
            [ps, self.spec.get("swivel"), self.spec.get("butt_roll"), self.spec.get("rod_clearance"),
             self.spec.get("wrist_carry"), {k: v for k, v in self.spec["qa"].items() if k != "motion"},
             self.grips_for_solver(), self.spec["skeleton"],
             self.spec.get("torso_share"), self.spec.get("clavicle"), self.spec.get("stance"), SOLVER_VERSION,
             self.gear_sig] + ([self.spec["track_smooth_s"]] if self.spec.get("track_smooth_s") else [])),
            sort_keys=True).encode()).hexdigest()[:12]
        self._solved = {}
        if clip:
            path = os.path.join(self.out, "pose_solve", clip + ".json")
            self._solved = json.load(open(path)) if os.path.exists(path) else {}

    def save_solved(self, clip):
        d = os.path.join(self.out, "pose_solve")
        os.makedirs(d, exist_ok=True)
        json.dump(self._solved, open(os.path.join(d, clip + ".json"), "w"), indent=0)

    # ---------------- clips
    def swivel_settings(self):
        """The swivel's settings for the clip being built: spec.swivel, the clip's own over them, and, in a clip the QA
        judges within static_share of the ranges (outside qa.motion.fast_clips), the humerus's rotation and the wrist's
        radial deviation held to that share (v06 round 32: the cost let the humerus 62 deg internal where the QA failed
        it from 59.5, reel_loop 64, bail_close_hand 65/72, cast_prep 64/79; wrists 17.2-21.9 radial against 17). The
        CPU's and the card's searches (anim_gpu) both read it."""
        wl = self.spec["swivel"]
        if self._swivel_over:
            wl = {**wl, **self._swivel_over}
        if self._static_share < 1.0:
            wl = dict(wl)
            if wl.get("shoulder_rot"):
                sr_ = list(wl["shoulder_rot"])
                sr_[0], sr_[1] = sr_[0] * self._static_share, sr_[1] * self._static_share
                wl["shoulder_rot"] = sr_
            wl["radial"] = wl["radial"] * self._static_share
        # rule I's arm angle and elbow at the side as the swivel's own cost (pose_solver.rules, where and while the
        # QA judges it: evaluate() sets _rule_now): [deg, m, half the chest's depth, deg tol, m tol, weight]
        rn = getattr(self, "_rule_now", None)
        if rn and "arm_deg" in rn:
            rs = self.spec["pose_solver"]["rules"]
            wl = dict(wl)
            wl["arm_rule"] = [rn["arm_deg"], rn["side_m"], rn["half_depth"], float(rs.get("deg_tol", 2.0)),
                              float(rs.get("m_tol", 0.01)), float(rs.get("swivel_weight", rs.get("weight", 1.0)))]
        return wl

    def clip(self, name):
        c = self.spec["clips"][name]
        # spec.posture: the targets, a clip's own (posture.clips[name]) over the common ones
        po_ = self.spec.get("posture") or {}
        self._posture = {**po_.get("targets", {}), **(po_.get("clips", {}).get(name) or {})} if po_ else None
        self._posture_soft = float(po_.get("soft_deg", 0.0))
        # a clip may override swivel settings (e.g. no elbow pushed out in the casts, where the elbow goes up)
        self._swivel_over = c.get("swivel") or {}
        self._rule_lim = self.rule_limits(name) if (self.spec.get("pose_solver") or {}).get("rules") else None
        qm_ = self.spec.get("qa", {}).get("motion", {})
        self._static_share = 1.0 if (not qm_ or name in qm_.get("fast_clips", [])) else float(qm_.get("static_share", 1.0))
        fn = getattr(self, "clip_" + c.get("kind", name))
        tr, meta = fn(c)
        if meta.get("loop"):
            tr.period = meta["length"]
        km = c.get("knee_max_deg", self.spec.get("stance", {}).get("knee_max_deg"))
        if km is not None and "knee_max" not in tr.keys:
            tr.key(0.0, knee_max=float(km))
        # a clip's own leg reach limit (leg_reach_max), as its knee_max_deg (v06 round 38: a lower knee limit and
        # leg reach helped cast_prep and bail_close_hand, 26 -> 19 FAIL, and cost cast_side and strike 3)
        if c.get("leg_reach_max") is not None and "leg_reach_max" not in tr.keys:
            tr.key(0.0, leg_reach_max=float(c["leg_reach_max"]))
        if c.get("pre_move"):
            self.pre_move(tr, c["pre_move"])
        if c.get("away") and "left_away" not in tr.keys:
            # the direction (rod frame) the left hand bows out to between two grips
            tr.key(0.0, left_away=c["away"])
        if c.get("solve", True):
            tr = self.solve_track(tr, name, meta)
        meta.setdefault("loop", bool(c.get("loop", False)))
        meta.setdefault("kind", c.get("kind", name))
        meta["status"] = c.get("status", "")
        return tr, meta

    @staticmethod
    def pre_move(tr, table):
        """The seat's way an earlier round's solver kept asking for, folded into the clip's own path: rows [t, dx, dy,
        dz, droll] (m, deg; between rows pchip, outside them the nearest row). Where the moves are large and change
        fast (a cast's turn from the back stroke to the release), the solver's steadiness from key to key held it
        ~1 cm a key behind and the wrist bent past its range; on this path it only fine-tunes."""
        P = np.asarray(table, float)
        f = PchipInterpolator(P[:, 0], P[:, 1:], axis=0) if len(P) > 1 else None

        def off(t):
            return P[0, 1:] if f is None else f(min(max(t, P[0, 0]), P[-1, 0]))
        ts = sorted({k[0] for k in tr.keys.get("rod_at", [])} | {k[0] for k in tr.keys.get("rod_ypr", [])} |
                    {float(t) for t in P[:, 0]})
        at = [(t, np.asarray(tr("rod_at", t), float) + off(t)[:3]) for t in ts]
        ypr = [(t, np.asarray(tr("rod_ypr", t), float) + np.array([0.0, 0.0, off(t)[3]])) for t in ts]
        tr.keys["rod_at"], tr.keys["rod_ypr"] = at, ypr

    def pose(self, tr, t, name, **over):
        """Key every body channel at t from a named pose of the spec (overrides by keyword)."""
        P = dict(self.spec["poses"][name])
        P.update(over)
        tr.key(t, rod_at=P["rod_at"], rod_ypr=P["rod_ypr"], torso=P.get("torso", [0, 0, 0]),
               poles=P["poles"], look=P["look"], pelvis=P.get("pelvis", self.spec["pelvis_drop"]))
        if "hips" in P or "hips" in tr.keys:
            tr.key(t, hips=float(P.get("hips", 0.0)))
        return tr

    def hold_keys(self, tr, t, theta=0.0, left="knob", right="seat", load=0.0, bail=0.0, drag=0.0, lift=0.0):
        tr.key(t, theta=theta, bail=bail, drag=drag, load=load, left_lift=lift,
               left=LEFT[left], right=RIGHT[right])
        return tr

    def clip_hold(self, c):
        """Holding the rod ready, the left hand on the knob, the crank still (loops with the base's breathing)."""
        L = c["length"]
        tr = Track()
        for t in (0.0, L):
            self.pose(tr, t, c.get("pose", "hold"))
            self.hold_keys(tr, t)
        sway = c.get("sway_deg", 0.0)
        if sway:
            n = 8
            for i in range(n + 1):
                t = L * i / n
                p = np.array(self.spec["poses"][c.get("pose", "hold")]["rod_ypr"], float)
                p[1] += sway * np.sin(2 * np.pi * i / n)
                tr.keys["rod_ypr"] = [k for k in tr.keys["rod_ypr"] if abs(k[0] - t) > 1e-9]
                tr.key(t, rod_ypr=p)
        return tr, dict(length=L, loop=True, base_cycles=round(L / self.idle_len))

    def clip_reel(self, c):
        """Reeling: the crank forwards at a steady rate (turns per second), the hand going round with the knob."""
        L = c["length"]
        turns = c["turns"]
        tr = Track()
        n = int(round(turns * 8))
        for i in range(n + 1):
            t = L * i / n
            tr.key(t, theta=turns * i / n)
        for t in (0.0, L):
            self.pose(tr, t, c.get("pose", "hold"))
            tr.key(t, bail=0.0, drag=0.0, load=c.get("load", 0.05), left_lift=0.0, left=LEFT["knob"],
                   right=RIGHT["seat"])
        line = turns * self.reel.ratio * np.pi * self.spec["reel"]["wound_diameter_m"]
        return tr, dict(length=L, loop=True, base_cycles=round(L / self.idle_len), crank_turns=turns,
                        turns_per_second=turns / L, line_m=round(line, 3),
                        line_per_turn_m=round(line / turns, 4))

    def clip_cast_prep(self, c):
        """From the hold: the crank turned on to the pick angle (the roller under the index), the index picks the line
        up and holds it on the seat, the left hand opens the bail over (index on the wire) and goes to the butt."""
        g = self.spec["grips"]
        pick = g["pick_theta_turns"]
        T = c["times"]
        tr = Track()
        self.pose(tr, 0.0, "hold")
        self.hold_keys(tr, 0.0)
        # crank on to the pick angle
        self.hold_keys(tr, T["pick"], theta=pick)
        self.pose(tr, T["pick"], "hold")
        # the index out to the roller, then back to the seat with the line
        tr.key(T["hook"], right=RIGHT["hook"])
        tr.key(T["hook_hold"], right=RIGHT["hook"])
        tr.key(T["hold"], right=RIGHT["hold"])
        # the left hand: knob -> bail (lift away between) -> open -> butt
        tr.key(T["hold"], left=LEFT["knob"], left_lift=0.0, bail=0.0)
        tr.key(T["bail_on"], left=LEFT["bail"], left_lift=0.0, bail=0.0)
        tr.key(0.5 * (T["hold"] + T["bail_on"]), left_lift=c["lift"])
        tr.key(T["bail_open"], left=LEFT["bail"], bail=1.0)
        tr.key(T["butt"], left=LEFT["butt"], left_lift=0.0)
        tr.key(0.5 * (T["bail_open"] + T["butt"]), left_lift=c.get("lift_butt", c["lift"]))
        if c.get("away_butt"):
            # from the open bail to the butt the hand goes out of the bail's way its own way (away_butt, the rod's
            # frame): out along `away` it passed over the open wire's end with the fingers under it, the wire round
            # the wrist like a bracelet (game round 42, 02 left)
            tr.key(0.0, left_away=c["away"])
            tr.key(T["bail_on"], left_away=c["away"])
            tr.key(T["bail_open"], left_away=c["away_butt"])
        self.pose(tr, T["hold"], "hold")
        self.pose(tr, T["bail_on"], c.get("reach_pose", "reach_front"))
        self.pose(tr, T["bail_open"], c.get("reach_pose", "reach_front"))
        # the body is in the cast-ready stance by the time the hand closes on the butt (a butt grip taken while
        # the body still leans to the reel bends the wrist past its range)
        self.pose(tr, T["butt"], "cast_ready")
        self.pose(tr, T["end"], "cast_ready")
        tr.key(T["end"], left=LEFT["butt"], right=RIGHT["hold"], bail=1.0, theta=pick, load=0.0, drag=0.0,
               left_lift=0.0)
        return tr, dict(length=T["end"], events=dict(line_picked=T["hook_hold"], bail_open=T["bail_open"]))

    def rod_dir(self, ypr):
        y, p = ypr[0] * DEG, ypr[1] * DEG
        return np.array([np.sin(y) * np.cos(p), np.sin(p), np.cos(y) * np.cos(p)])

    def cast_plan(self, c):
        """The cast's numbers: the game's launch speed for this power (Fishing.cs), the tip's speed at the release
        (launch / tip_gain), the angular speed it needs (/ pivot_to_tip), the swing from the back position to the
        release, and the forward stroke's time with constant angular acceleration from rest: 2 x swing / omega."""
        cs = self.spec["cast"]
        power = c["power"]
        side = c.get("side", False)
        gc = game_cast(power, self.spec["lure_g"])
        v_tip = gc["launch_mps"] / cs["tip_gain"]
        omega = v_tip / cs["pivot_to_tip_m"]
        if side:
            sc = cs["side"]
            back = np.array(sc["back_ypr"], float)
            rel = np.array(sc["release_ypr"], float)
            fol = np.array(sc["follow_ypr"], float)
        else:
            bp = cs["back_pitch"][0] + (cs["back_pitch"][1] - cs["back_pitch"][0]) * power
            y0 = self.spec["poses"]["cast_ready"]["rod_ypr"][0]
            back = np.array([y0, bp, 0.0])
            rel = np.array([y0, cs["release_pitch"], 0.0])
            fol = np.array([y0, cs["follow_pitch"], 0.0])
        swing = float(np.arccos(np.clip(self.rod_dir(back) @ self.rod_dir(rel), -1, 1)))
        # the rod's share of the swing f = u^rod_power over the stroke (2: constant angular acceleration): its
        # angular speed at the release, rod_power x swing / stroke, is omega
        sq = dict(cs.get("sequence", {}))
        sq.update(cs["side"].get("sequence", {}) if side else {})
        stroke = float(sq.get("rod_power", 2.0)) * swing / omega
        return dict(gc=gc, v_tip=v_tip, omega=omega, back=back, rel=rel, fol=fol, swing=swing, stroke=stroke)

    def clip_cast(self, c):
        """The cast from cast_ready: the rod back (the line held by the index), a pause, the forward stroke with
        constant angular acceleration (its time from the game's launch speed for this power), the line released at
        the release angle, the follow-through to the fishing position. The side cast swings low from the right."""
        cs = self.spec["cast"]
        side = c.get("side", False)
        sc = cs["side"] if side else cs
        pl = self.cast_plan(c)
        stroke = pl["stroke"]
        t_back = cs["back_seconds"]
        t_pause = t_back + cs["pause"]
        t_rel = t_pause + stroke
        t_follow = t_rel + cs["follow_seconds"]
        t_end = t_follow + cs["settle_seconds"]
        tr = Track()
        self.pose(tr, 0.0, "cast_ready")
        sb = np.array(sc["seat_back"], float)
        sr = np.array(sc["seat_release"], float)
        tb = np.array(sc["torso_back"], float)
        trl = np.array(sc["torso_release"], float)
        tfl = np.array(sc["torso_follow"], float)
        # the weight: the pelvis back over the rear foot in the backswing, forwards over the front foot through the
        # follow-through (pelvis_back/_release/_follow; absent = the stance's pelvis throughout)
        pd = np.asarray(self.spec["poses"]["cast_ready"].get("pelvis", self.spec["pelvis_drop"]), float)
        pb = np.asarray(sc.get("pelvis_back", pd), float)
        prl = np.asarray(sc.get("pelvis_release", pd), float)
        pfl = np.asarray(sc.get("pelvis_follow", pd), float)
        # (meshy cast v07) the body works with the power: the weight shift, the trunk's and the hips' turn scaled
        # about the cast-ready stance by body_gain (at power 0 .. 1); v06 moved the body the same for p35 and p100
        bg = cs.get("body_gain")
        gain = 1.0 if not bg else float(bg[0] + (bg[1] - bg[0]) * c["power"])
        tr0 = np.asarray(self.spec["poses"]["cast_ready"].get("torso", [0, 0, 0]), float)
        h0 = float(self.spec["poses"]["cast_ready"].get("hips", 0.0))

        def g_(v, base):
            return base + (np.asarray(v, float) - base) * gain
        pb, prl, pfl = g_(pb, pd), g_(prl, pd), g_(pfl, pd)
        hb = float(g_(sc.get("hips_back", h0), h0))
        hr = float(g_(sc.get("hips_release", h0), h0))
        hf = float(g_(sc.get("hips_follow", h0), h0))
        # forward stroke, keyed at 8 steps (the anatomy rules' E: proximal to distal). Each part's share of its way
        # from the back position to the release is prof(u) = (1 - mix) u^2 + mix (3u^2 - 2u^3): mix 0 = constant
        # acceleration, its speed highest at the release; mix > 0 peaks earlier (at u = (2 + 4 mix) / 12 mix) and
        # still moves at 1 - mix of the u^2 speed at the release. cast.sequence (a side cast's own over it):
        # rod_power (the rod's swing u^rod_power: the stroke's time from its speed at the release), seat_mix (the
        # hand: the arm's extension), torso_mix, pelvis_mix and pelvis_lead (the weight shift's share done by the
        # pause's end). All 0 = everything together (round 29: the hand and the trunk at full speed at the release,
        # so the shoulder outran the hand, the elbow bent 62 -> 94 deg through the stroke and straightened only
        # after the release, behind the wrist's flick; the pelvis started 3-4 frames after the shoulder)
        sq = dict(cs.get("sequence", {}))
        sq.update(sc.get("sequence", {}) if side else {})
        p_rod = float(sq.get("rod_power", 2.0))
        lead = float(sq.get("pelvis_lead", 0.0))

        def prof(u, mix):
            return (1.0 - mix) * u * u + mix * (3.0 * u * u - 2.0 * u ** 3)
        if bg:
            tb, trl, tfl = g_(tb, tr0), g_(trl, tr0), g_(tfl, tr0)
        h_lead = float(sq.get("hips_lead", lead))
        self.pose(tr, t_back, "cast_ready", rod_at=sb, rod_ypr=pl["back"], torso=tb, pelvis=pb, hips=hb)
        self.pose(tr, t_pause, "cast_ready", rod_at=sb, rod_ypr=pl["back"], torso=tb, pelvis=pb + (prl - pb) * lead,
                  hips=hb + (hr - hb) * h_lead)
        for i in range(1, 9):
            u = i / 8.0
            f = u ** p_rod
            fs = prof(u, float(sq.get("seat_mix", 0.0)))
            ft = prof(u, float(sq.get("torso_mix", 0.0)))
            fp = lead + (1.0 - lead) * prof(u, float(sq.get("pelvis_mix", 0.0)))
            tt = t_pause + stroke * u
            # the seat's path bows out (stroke_arc, m, at the stroke's middle): the butt swings in front of the
            # belly, not through it
            arc = np.asarray(sc.get("stroke_arc", [0.0, 0.0, 0.0]), float) * np.sin(np.pi * fs)
            self.pose(tr, tt, "cast_ready", rod_at=sb + (sr - sb) * fs + arc,
                      rod_ypr=pl["back"] + (pl["rel"] - pl["back"]) * f,
                      torso=tb + (trl - tb) * ft, pelvis=pb + (prl - pb) * fp,
                      hips=hb + (hr - hb) * (h_lead + (1.0 - h_lead) * prof(u, float(sq.get("hips_mix", 1.0)))))
            tr.key(tt, load=-cs["load_release"] * c["power"] * u)
        self.pose(tr, t_follow, "cast_ready", rod_at=sc["seat_follow"], rod_ypr=pl["fol"], torso=tfl,
                  pelvis=pfl, hips=hf)
        self.pose(tr, t_end, "wait")
        tr.key(0.0, load=0.0)
        tr.key(t_pause, load=0.0)
        for dt, a in cs["spring"]:
            tr.key(t_rel + dt, load=a * c["power"])
        tr.key(t_end, load=0.0)
        tr.key(0.0, theta=self.spec["grips"]["pick_theta_turns"], bail=1.0, drag=0.0, left=LEFT["butt"],
               right=RIGHT["hold"], left_lift=0.0)
        tr.key(t_rel, right=RIGHT["hold"])
        tr.key(t_rel + cs["index_open"], right=RIGHT["release"])
        # the left hand is on the knob knob_early seconds before the clip ends (v06 round 12: at 97 % of the clip it
        # was still a hand's width short of the knob, read as a hand that never arrives)
        # (the side cast's own knob_early, cast.side.knob_early, over the overhead casts' one)
        t_knob = t_end - float(sc.get("knob_early", cs.get("knob_early", 0.0)))
        if sc.get("left_follow"):
            # the left hand lets the butt go after the release and drops by the hip (a free hand, world target),
            # then takes the knob in the settle
            # (cast.left_free_share < 1: the hand is by the hip that share of the way from the release to the
            # follow-through's end; Codex on game 59's 05: at the right hand's furthest reach the left still held the butt)
            t_free = t_rel + float(cs.get("left_free_share", 1.0)) * (t_follow - t_rel)
            tr.key(t_rel, left=LEFT["butt"], left_lift=0.0)
            tr.key(t_free, left=LEFT["free"], left_free=sc["left_follow"], left_lift=0.0)
            # (cast.left_follow_hold false: no second key at the follow-through's end, the hand passes the hip on its
            # way to the knob without stopping; round 39's stop there made a step-stop-step jerk)
            if t_free < t_follow - 1e-6 and cs.get("left_follow_hold", True):
                tr.key(t_follow, left=LEFT["free"], left_free=sc["left_follow"], left_lift=0.0)
            tr.key(t_rel, left_free=sc["left_follow"])
            tr.key(0.5 * (t_rel + t_free), left_lift=cs["lift"])
        else:
            tr.key(t_follow, left=LEFT["butt"], left_lift=0.0)
        if t_knob < t_end:
            tr.key(t_knob, left=LEFT["knob"], left_lift=0.0)
        # the index, straight off the line at the release, folds part way back round the seat through the settle
        # (index_back: the seat's share at the clip's end; a finger left pointing along the blank after the cast read
        # as stiff in the v06 review); bail_close_* start from the same blend
        ib = float(cs.get("index_back", 0.0))
        if ib > 0.0:
            tr.key(t_rel + cs["index_open"] + cs.get("index_back_after", 0.25), right=RIGHT["release"])
        tr.key(t_end, right=self.right_after_cast(), left=LEFT["knob"], bail=1.0, left_lift=0.0)
        tr.key(0.5 * (t_follow + t_knob), left_lift=cs["lift"])
        gc = pl["gc"]
        meta = dict(length=t_end, events=dict(release=round(t_rel, 4)),
                    physics=dict(power=c["power"], lure_g=self.spec["lure_g"], distance_m=gc["distance_m"],
                                 launch_mps=gc["launch_mps"], tip_speed_mps=round(pl["v_tip"], 2),
                                 swing_deg=round(np.degrees(pl["swing"]), 1), stroke_s=round(stroke, 3),
                                 release_angular_speed_rad_s=round(pl["omega"], 2),
                                 back_ypr=pl["back"].tolist(), release_ypr=pl["rel"].tolist()))
        return tr, meta

    def clip_bail_close(self, c):
        """After the cast (the wait pose, bail open, the left hand on the butt): the bail closed by hand (the index
        flips the wire over) or by the crank (the first part of a forward turn trips it), the hand ends on the knob."""
        T = c["times"]
        pick = self.spec["grips"]["pick_theta_turns"]
        tr = Track()
        self.pose(tr, 0.0, "wait")
        self.pose(tr, T["end"], "hold")
        tr.key(0.0, left=LEFT["knob"], right=self.right_after_cast(), bail=1.0, theta=pick, load=0.0, drag=0.0,
               left_lift=0.0)
        tr.key(T["right"], right=RIGHT["seat"])
        if c["by"] == "hand":
            self.pose(tr, T["reach"], c.get("reach_pose", "reach_front"))
            self.pose(tr, T["flip"], c.get("reach_pose", "reach_front"))
            tr.key(T["reach"], left=LEFT["bail"], bail=1.0, left_lift=0.0)
            tr.key(0.5 * T["reach"], left_lift=c["lift"])
            tr.key(T["flip"], left=LEFT["bail"], bail=0.0)
            tr.key(T["knob"], left=LEFT["knob"], left_lift=0.0, theta=pick)
            tr.key(0.5 * (T["flip"] + T["knob"]), left_lift=c["lift"])
            # back in the holding stance as the hand takes the knob
            self.pose(tr, T["knob"], "hold")
            tr.key(T["end"], theta=pick + c.get("turns_after", 0.0))
            ev = dict(bail_closed=T["flip"])
        else:
            tr.key(T["knob"], left=LEFT["knob"], left_lift=0.0, theta=pick)
            trip = c["trip_turns"]
            tr.key(T["knob"] + (T["end"] - T["knob"]) * trip / c["turns"], bail=0.0, theta=pick + trip)
            tr.key(T["knob"], bail=1.0)
            tr.key(T["end"], theta=pick + c["turns"])
            ev = dict(bail_closed=T["knob"] + (T["end"] - T["knob"]) * trip / c["turns"])
        tr.key(T["end"], left=LEFT["knob"], right=RIGHT["seat"], bail=0.0, left_lift=0.0)
        return tr, dict(length=T["end"], events=ev)

    def clip_drag(self, c):
        """The front drag: the left hand from the knob to the drag knob, turned by `turn_deg` (> 0 tightening,
        clockwise seen from the front), back to the knob."""
        T = c["times"]
        tr = Track()
        self.pose(tr, 0.0, "hold")
        self.pose(tr, T["end"], "hold")
        tr.key(0.0, left=LEFT["knob"], right=RIGHT["seat"], theta=0.0, bail=0.0, drag=0.0, load=0.0, left_lift=0.0)
        self.pose(tr, T["on"], c.get("reach_pose", "reach_front"))
        self.pose(tr, T["turned"], c.get("reach_pose", "reach_front"))
        if c.get("away"):
            tr.key(0.0, left_away=c["away"])
        # the drag knob is round: the hand catches it at an angle such that the turn runs across the middle of the
        # wrist's radial-ulnar range (catch_offset_deg moves it there)
        tr.key(0.0, drag_catch=c["turn_deg"] / 2.0 + c.get("catch_offset_deg", 0.0))
        tr.key(T["on"], left=LEFT["drag"], drag=0.0, left_lift=0.0)
        tr.key(0.5 * T["on"], left_lift=c["lift"])
        tr.key(T["turned"], left=LEFT["drag"], drag=c["turn_deg"])
        tr.key(T["end"], left=LEFT["knob"], drag=c["turn_deg"], left_lift=0.0)
        tr.key(0.5 * (T["turned"] + T["end"]), left_lift=c["lift"])
        steps = c["turn_deg"] / 360.0 / self.spec["reel"]["drag_turns_full"]
        return tr, dict(length=T["end"], events=dict(drag_turned=T["turned"]), drag_turn_deg=c["turn_deg"],
                        drag_setting_change=round(steps, 3))

    def clip_strike(self, c):
        """The strike from the wait pose: a fast lift of the rod (the load jumping as the hook goes in) and a half
        turn of the crank as the rod comes up."""
        T = c["times"]
        tr = Track()
        self.pose(tr, 0.0, "wait")
        self.pose(tr, T["cock"], "wait", rod_ypr=np.array(self.spec["poses"]["wait"]["rod_ypr"]) + [0, -4, 0])
        if c.get("top_pose"):
            # the strike's peak its own pose: the rod well above the fight's, the grip drawn in to the ribs, the
            # torso back and the weight on the rear foot
            self.pose(tr, T["top"], c["top_pose"])
        else:
            self.pose(tr, T["top"], "fight", torso=c["torso_top"])
        self.pose(tr, T["end"], "fight")
        tr.key(0.0, left=LEFT["knob"], right=RIGHT["seat"], theta=0.0, bail=0.0, drag=0.0, load=0.0, left_lift=0.0)
        tr.key(T["cock"], load=0.0, theta=0.0)
        tr.key(T["top"], load=c["load_peak"])
        tr.key(T["end"], load=c["load_end"], theta=c["turns"])
        # hook_set_s: the event at the fastest lift (the extended control's T1: the top 0.13 s after it, v06 round 40)
        return tr, dict(length=T["end"], events=dict(hook_set=c.get("hook_set_s", T["top"])))

    def clip_fight_hold(self, c):
        """The fight with the rod high: the fish takes line off the slipping spool (the crank still), the rod nods
        with the pull (loops)."""
        L = c["length"]
        tr = Track()
        n = 10
        for i in range(n + 1):
            t = L * i / n
            ph = 2 * np.pi * i / n
            ypr = np.array(self.spec["poses"]["fight"]["rod_ypr"], float) + [c["yaw_swing"] * np.sin(ph),
                                                                                c["nod_deg"] * np.sin(2 * ph), 0]
            self.pose(tr, t, "fight", rod_ypr=ypr)
            tr.key(t, load=c["load"] + c["load_swing"] * np.sin(2 * ph), slip=c["slip_turns"] * i / n)
        tr.key(0.0, left=LEFT["knob"], right=RIGHT["seat"], theta=0.0, bail=0.0, drag=0.0, left_lift=0.0)
        line = c["slip_turns"] * np.pi * self.spec["reel"]["wound_diameter_m"]
        return tr, dict(length=L, loop=True, base_cycles=round(L / self.idle_len), spool_slip_turns=c["slip_turns"],
                        line_given_m=round(line, 3))

    def clip_pump(self, c):
        """Pumping: the rod lifted slowly against the fish (no cranking), then lowered while the crank takes the
        line back (turns), loops."""
        T = c["times"]
        tr = Track()
        lo = self.spec["poses"]["pump_low"]
        hi = self.spec["poses"]["pump_high"]
        self.pose(tr, 0.0, "pump_low")
        self.pose(tr, T["top"], "pump_high")
        self.pose(tr, T["end"], "pump_low")
        tr.key(0.0, left=LEFT["knob"], right=RIGHT["seat"], theta=0.0, bail=0.0, drag=0.0, left_lift=0.0,
               load=c["load_low"])
        tr.key(T["top"], load=c["load_high"], theta=0.0)
        tr.key(T["end"], load=c["load_low"], theta=c["turns"])
        lf = c.get("left_fore")
        if lf:
            # the real pump (the coordinator, 2026-12-13): the rod lifted with no cranking, the left hand off the knob
            # round the blank ahead of the reel (grips.left_fore); lowering, it goes back to the knob and cranks the
            # slack in. The crank stands still from the loop's start until the hand is home again (theta 0 to `home`)
            # lf["grip"]: "fore" (the blank ahead of the reel) or "butt" (the rear grip: the hand low by the hip)
            g_ = LEFT[lf.get("grip", "fore")]
            tr.key(lf["off"], left=LEFT["knob"], left_lift=0.0)
            tr.key(lf["on"], left=g_, left_lift=0.0)
            tr.key(0.5 * (lf["off"] + lf["on"]), left_lift=lf.get("lift", 0.0))
            tr.key(lf["back"], left=g_, left_lift=0.0)
            tr.key(lf["home"], left=LEFT["knob"], left_lift=0.0, theta=0.0)
            tr.key(0.5 * (lf["back"] + lf["home"]), left_lift=lf.get("lift", 0.0))
        line = c["turns"] * self.reel.ratio * np.pi * self.spec["reel"]["wound_diameter_m"]
        return tr, dict(length=T["end"], loop=True, base_cycles=round(T["end"] / self.idle_len), crank_turns=c["turns"],
                        line_m=round(line, 3), lift_deg=hi["rod_ypr"][1] - lo["rod_ypr"][1])

    def right_after_cast(self):
        """The right fingers' blend at a cast's end (and a bail close's start): the released index, folded back by
        the cast's index_back share of the seat grip."""
        ib = float(self.spec["cast"].get("index_back", 0.0))
        return RIGHT["release"] if ib <= 0.0 else [ib, 0.0, 0.0, 1.0 - ib]

    def clip_land(self, c):
        """Landing by hand: the rod up and back to bring the fish in, the left hand off the knob to the fish's
        place under the tip, the fingers closing on it."""
        T = c["times"]
        tr = Track()
        self.pose(tr, 0.0, "fight")
        self.pose(tr, T["up"], "land")
        self.pose(tr, T["end"], "land")
        tr.key(0.0, left=LEFT["knob"], right=RIGHT["seat"], theta=0.0, bail=0.0, drag=0.0, load=c["load"],
               left_lift=0.0)
        tr.key(T["up"], left=LEFT["knob"], load=c["load"])
        fr = c["free"]
        tr.key(T["up"], left_free=fr["reach"])
        tr.key(T["reach"], left=LEFT["free"], left_free=fr["reach"], left_lift=0.0)
        tr.key(0.5 * (T["up"] + T["reach"]), left_lift=c["lift"])
        # the fingers shaped for the fish on the way (a flat open hand at the grab read as a wave, not a catch: v06
        # review): a share of grab_flex by the reach and the grab, closed by the end
        pre = c.get("pre_grab", [0.0, 0.0])
        tr.key(T["up"], left_grab=0.0)
        tr.key(T["reach"], left_grab=pre[0])
        tr.key(T["grab"], left_free=fr["grab"], left_grab=pre[1])
        tr.key(T["end"], left=LEFT["free"], left_free=fr["grab"], load=c["load_end"], left_grab=1.0)
        return tr, dict(length=T["end"], events=dict(grab=T["grab"]))


SOLVER_VERSION = 16          # bump when the code the pose solver measures with changes (grips, swivel, clearance)
LEFT = {"knob": [1, 0, 0, 0, 0, 0], "butt": [0, 1, 0, 0, 0, 0], "bail": [0, 0, 1, 0, 0, 0], "drag": [0, 0, 0, 1, 0, 0],
        "free": [0, 0, 0, 0, 1, 0], "fore": [0, 0, 0, 0, 0, 1]}   # fore: round the blank ahead of the reel (grips.left_fore)
RIGHT = {"seat": [1, 0, 0, 0], "hook": [0, 1, 0, 0], "hold": [0, 0, 1, 0], "release": [0, 0, 0, 1]}


# ------------------------------------------------------------------ output
def plan_swivel(b, G, loop, bs, log=print):
    """The elbow's swivel over a clip planned as a whole (the bake's second pass): the least sum of the frames'
    swivel costs (record_grid) with each frame's turn within the anatomy QA's limits (qa.motion.elbow: swivel_slow_deg /
    swivel_fast_deg by the wrist's speed, the elbow's speed <= speed_ratio x the wrist's + speed_add_ms over its distance
    from the line; bake_smooth.rate of them; free where the arm is nearly straight both frames, the direction unseen)
    and a small price on each turn (bake_smooth.turn_weight per deg^2), found by dynamic programming on a 1-degree
    grid, then smoothed over swivel_s (Hann: an average of steps within the limit stays within it). A loop is planned
    over three rounds and the middle one taken. Returns the elbow's direction per frame."""
    el = b.spec["qa"]["motion"]["elbow"]
    n = len(G)
    reps = 3 if loop else 1
    al = np.arange(0.0, 360.0, 2.0)
    a1 = np.arange(0.0, 360.0, 1.0)
    # a loop's reference after one round, against its start (the carried reference turns round the axis's path)
    hol = 0.0
    if loop:
        u0, r0 = G[0]["u"], G[0]["ref"]
        rc = G[-1]["ref"] - np.dot(G[-1]["ref"], u0) * u0
        rc = ac.unit(rc)
        hol = float(np.degrees(np.arctan2(np.dot(np.cross(r0, rc), u0), np.dot(r0, rc))))
    C, L = [], []
    for k in range(reps):
        for f in range(n):
            g = G[f]
            # copy k's reference is the recorded one turned by k x hol: the angle a there is a + k hol in the record
            C.append(np.interp((a1 + k * hol) % 360.0, np.r_[al, 360.0], np.r_[g["c"], g["c"][0]]))
            gp = G[f - 1] if f > 0 else (G[-1] if loop else None)
            if gp is None:
                L.append(360.0)
                continue
            v = float(np.linalg.norm(g["T"] - gp["T"])) * b.fps
            ms = el["swivel_fast_deg"] if v >= el["fast_hand_ms"] else el["swivel_slow_deg"]
            hm = max(g["h"], gp["h"])
            if hm > 0.03:
                ms = min(ms, np.degrees((el["speed_ratio"] * v + el["speed_add_ms"]) / (hm * b.fps)))
            if g["h"] < el["line_min_m"] and gp["h"] < el["line_min_m"]:
                ms = max(ms, bs.get("straight_deg", 30.0))
            L.append(max(1.0, bs.get("rate", 0.85) * ms))
    N = len(C)
    w = bs.get("turn_weight", 0.05)
    V = np.asarray(C[0], float).copy()
    back = np.zeros((N, 360), np.int16)
    for f in range(1, N):
        lf = int(min(60, np.floor(L[f])))
        best = np.full(360, np.inf)
        arg = np.zeros(360, np.int16)
        for dlt in range(-lf, lf + 1):
            cand = np.roll(V, dlt) + w * dlt * dlt
            m = cand < best
            best[m] = cand[m]
            arg[m] = dlt
        back[f] = arg
        V = best + C[f]
    path = np.zeros(N)
    j = int(np.argmin(V))
    for f in range(N - 1, -1, -1):
        path[f] = j
        if f > 0:
            j = int((j - back[f][j]) % 360)
    path = np.degrees(np.unwrap(np.radians(path)))
    k_ = int(round(bs["swivel_s"] * b.fps))
    if k_ >= 1:
        wv = np.hanning(2 * k_ + 3)[1:-1]
        wv = wv / wv.sum()
        pad = np.r_[np.full(k_, path[0]), path, np.full(k_, path[-1])]
        path = np.convolve(pad, wv, mode="valid")
    if loop:
        path = path[n:2 * n] - hol
    out = []
    for f in range(n):
        g = G[f]
        a_ = np.radians(path[f])
        out.append(np.cos(a_) * g["ref"] + np.sin(a_) * np.cross(g["u"], g["ref"]))
    steps = np.abs(np.diff(path))
    log(f"[plan] swivel planned: cost {float(V.min()):.0f}, largest turn {steps.max() if len(steps) else 0:.1f} deg a frame")
    return out


def soft_clamp(g, lo, hi, s):
    """g within [lo, hi]; with s > 0 a smooth min/max (log-sum-exp, s degrees of softness) instead of a clamp."""
    if s <= 0.0:
        return min(max(g, lo), hi)
    g = -s * np.logaddexp(-g / s, -hi / s) if hi < 90.0 else g
    return float(s * np.logaddexp(g / s, lo / s)) if lo > -90.0 else float(g)


def bake(b, name, log=print):
    """Evaluate a clip at the spec's fps: per frame the local matrices, the rod's world 4x4, the reel's state."""
    tr, meta = b.clip(name)
    L = meta["length"]
    n = int(round(L * b.fps))
    ts = np.linspace(0.0, L, n + 1)
    loop = meta.get("loop", False)
    if loop:
        ts = ts[:-1]                        # the last frame is the first
    cyc = meta.get("base_cycles", 0)

    def fresh():
        b._phi = {}
        b._roll = 0.0
        b._clr_prev = None
        b._baking = True
        b._elbow_prev = {}
        b._frame = None
    fresh()
    b._force = b._force_push = b._force_pelvis = b._rec = b._rec_push = b._force_rod = b._rec_rod = None
    # how fast the elbow follows the solved swivel in this clip's frames (swivel_guide.clips, else the swivel's own)
    sg = b.spec.get("swivel_guide", {})
    b._guide_step = sg.get("clips", {}).get(name)
    out = dict(t=[], local=[], Mrod=[], theta=[], bail=[], drag=[], slip=[], load=[], bend=[], arm_r=[], arm_l=[],
               leg_l=[], leg_r=[], left_w=[], right_w=[])

    def base_of(t):
        return (t / L) * cyc * b.idle_len if (loop and cyc) else t

    def preroll():
        if loop:
            # a loop is evaluated round once first: the frame-by-frame state (the elbows' swivel following the
            # solver's, the forearms' twist) then enters frame 0 as it leaves the last frame (fresh at frame 0, the
            # elbows met the seam from another place: a jerk of 5 mm a frame, round 29's hold)
            for i_, t in enumerate(ts):
                b._frame = i_
                b.evaluate(tr, t, base_of(t))
    # bake_smooth (the anatomy rules' C2-C4 and D): a first pass frame by frame as before, its elbows' final
    # directions off the shoulder-wrist line (weighted by their distance from it) and the left hand's pushes off the
    # gear smoothed over swivel_s / push_s (Hann; round a loop's seam), then the frames baked again with those
    # (round 31: the search's own step limits left the elbows turning 4.2-16 deg a frame, kinks of 5-17 mm in
    # their paths where a limit took hold or let go, and the push's fresh search zigzagged the left hand)
    bs = dict(b.spec.get("bake_smooth", {}))
    bs.update(b.spec["clips"].get(name, {}).get("bake_smooth", {}))
    if bs.get("swivel_s") or bs.get("push_s") or bs.get("pelvis_s") or bs.get("rod_push_s"):
        b._rec = {"r": [], "l": []}
        b._rec_push = []
        b._rec_rod = []
        preroll()
        b._rec = {"r": [], "l": []}
        b._rec_push = []
        b._rec_rod = []
        b._ref = {}
        b._rec_grid = {"r": [], "l": []} if bs.get("swivel_s") else None
        pel = []
        for i_, t in enumerate(ts):
            b._frame = i_
            b._last_delta = np.zeros(3)
            b.evaluate(tr, t, base_of(t))
            pel.append(np.array(b._last_delta, float))
        n_ = len(ts)
        grids, b._rec_grid = b._rec_grid, None

        def smooth(X, sec, closing=False):
            k = int(round(sec * b.fps))
            if k < 1:
                return X
            w = np.hanning(2 * k + 3)[1:-1]
            w = w / w.sum()
            idx = np.arange(n_)[:, None] + np.arange(-k, k + 1)[None, :]
            idx = idx % n_ if loop else np.clip(idx, 0, n_ - 1)
            if closing:
                # the largest push in the window first (a smoothed push never falls short of one the gear needs)
                mag = np.linalg.norm(X, axis=1)
                X = X[idx[np.arange(n_), np.argmax(mag[idx], axis=1)]]
            return np.einsum("k,nkd->nd", w, X[idx])
        if bs.get("swivel_s"):
            b._force = {s_: plan_swivel(b, grids[s_], loop, bs, log) for s_ in "rl"}
        if bs.get("push_s"):
            b._force_push = smooth(np.asarray(b._rec_push, float), bs["push_s"], closing=True)
        if bs.get("pelvis_s"):
            # plain (no largest-first: the knees' lift and the legs' pull to the feet point different ways, and a
            # neighbour's larger move bent the knee more, 28 deg); where a limit sets in, the move is convex in time
            # and the average lies above it, and the limiter adds what a peak's average misses
            b._force_pelvis = smooth(np.asarray(pel, float), bs["pelvis_s"])
        if bs.get("rod_push_s") and len(b._rec_rod) == n_:
            b._force_rod = smooth(np.asarray(b._rec_rod, float), bs["rod_push_s"], closing=True)
        b._rec_rod = None
        if bs.get("push_s") and bs.get("push_final", False):
            # a third pass: the second's whole pushes (the smoothed first ones plus what its own search still added)
            # smoothed again as the carry, the search adding only what is still missing (the second pass's search
            # added its own steps where the smoothed push fell short: the left hand jumped 42 mm in a frame in
            # cast_side and cast_prep, jerk 21-61x the median, v06 round 34; taken with no search on top, round 35,
            # the smoothed push fell short of the gear: the left hand 2-15 mm in the handle, reel and knobs in 9 clips)
            b._rec = b._rec_push = None
            fresh()
            b._rec_push = []
            preroll()
            b._rec_push = []
            for i_, t in enumerate(ts):
                b._frame = i_
                b.evaluate(tr, t, base_of(t))
            b._force_push = smooth(np.asarray(b._rec_push, float), bs["push_s"], closing=True)
            b._push_final = True
        b._rec = b._rec_push = None
        fresh()
    preroll()
    for i_, t in enumerate(ts):
        b._frame = i_
        e = b.evaluate(tr, t, base_of(t))
        out["t"].append(t)
        out["local"].append(np.stack(e["local"]).astype(np.float32))
        out["Mrod"].append(e["Mrod"])
        for k in ("theta", "bail", "drag", "slip", "load"):
            out[k].append(e[k])
        out["bend"].append(e["bend"])
        out["arm_r"].append(e["arms"]["r"]["reach"])
        out["arm_l"].append(e["arms"]["l"]["reach"])
        out["leg_l"].append(e["legs"]["l"]["reach"])
        out["leg_r"].append(e["legs"]["r"]["reach"])
        out["left_w"].append(np.asarray(e["left_w"], float))
        out["right_w"].append(np.asarray(e["right_shape"], float))
    b._force = b._force_push = b._force_pelvis = b._force_rod = b._rec_rod = None
    b._push_final = False
    b._frame = None
    out = {k: np.asarray(v) for k, v in out.items()}
    meta["frames"] = len(ts)
    meta["fps"] = b.fps
    log(f"[build] {name}: {len(ts)} frames, {L:.2f} s, reach r {out['arm_r'].max():.3f} l {out['arm_l'].max():.3f}")
    return out, meta, tr


def reel_locals(b, theta, bail, drag, slip):
    fr = b.reel.part_frames(theta, bail, drag, slip)
    return {k: fr[k] for k in ("Body", "Spool", "DragKnob", "Rotor", "Bail", "Crank", "Knob")}


def write_glb(b, baked, path, log=print):
    """The V0.2 skeleton GLB (meshes and skin unchanged) with driver nodes Rod (world), Rod_Seg0..9 (the bend),
    Reel (on the rod) and Reel_<part> (Body, Spool, DragKnob, Rotor, Bail, Crank, Knob: their frames in the reel's),
    and one animation per clip: rotations of every skeleton joint, the pelvis's translation, the drivers' TRS."""
    import pygltflib as gl
    g = gl.GLTF2().load(resolve(b.spec["skeleton"]))
    blob = bytearray(g.binary_blob() or b"")
    rig = b.rig

    def add(arr, type_, comp=gl.FLOAT, minmax=False):
        arr = np.ascontiguousarray(arr, np.float32)
        while len(blob) % 4:
            blob.append(0)
        off = len(blob)
        blob.extend(arr.tobytes())
        g.bufferViews.append(gl.BufferView(buffer=0, byteOffset=off, byteLength=arr.nbytes))
        acc = gl.Accessor(bufferView=len(g.bufferViews) - 1, componentType=comp, count=len(arr), type=type_)
        if minmax:
            acc.min = [float(arr.min())]
            acc.max = [float(arr.max())]
        g.accessors.append(acc)
        return len(g.accessors) - 1

    def node(name, M=None, children=None):
        n = gl.Node(name=name)
        if M is not None:
            n.translation = [float(v) for v in M[:3, 3]]
            q = Rotation.from_matrix(M[:3, :3]).as_quat()
            n.rotation = [float(v) for v in q]
        n.children = children or []
        g.nodes.append(n)
        return len(g.nodes) - 1
    # driver nodes
    seg_nodes = []
    prev = np.zeros(3)
    for k in range(10):
        seg_nodes.append(node(f"Rod_Seg{k}", ac.M4(t=b.rod.seg_origin[k] - prev)))
        prev = b.rod.seg_origin[k]
    for k in range(9):
        g.nodes[seg_nodes[k]].children = [seg_nodes[k + 1]]
    rl = reel_locals(b, 0.0, 0.0, 0.0, 0.0)
    reel_parts = {k: node("Reel_" + k, M) for k, M in rl.items()}
    reel_node = node("Reel", b.reel_in_rod, list(reel_parts.values()))
    rod_node = node("Rod", np.eye(4), [seg_nodes[0], reel_node])
    g.scenes[g.scene or 0].nodes.append(rod_node)
    g.animations = []
    pel = rig.pelvis
    for name, (fr, meta) in baked.items():
        t = np.asarray(fr["t"], np.float32)
        if meta.get("loop"):
            t = np.r_[t, meta["length"]].astype(np.float32)

        def close(a):
            return np.concatenate([a, a[:1]]) if meta.get("loop") else a
        ti = add(t, "SCALAR", minmax=True)
        ch, sa = [], []

        def chan(nid, path, vals, type_):
            sa.append(gl.AnimationSampler(input=ti, output=add(vals, type_), interpolation="LINEAR"))
            ch.append(gl.AnimationChannel(sampler=len(sa) - 1, target=gl.AnimationChannelTarget(node=nid, path=path)))
        loc = fr["local"]
        for j in rig.joints:
            q = Rotation.from_matrix(loc[:, j, :3, :3].astype(np.float64)).as_quat()
            # keep the quaternions on one hemisphere frame to frame
            for i in range(1, len(q)):
                if np.dot(q[i], q[i - 1]) < 0:
                    q[i] = -q[i]
            chan(j, "rotation", close(q), "VEC4")
        chan(pel, "translation", close(loc[:, pel, :3, 3]), "VEC3")
        M = fr["Mrod"]
        q = Rotation.from_matrix(M[:, :3, :3]).as_quat()
        for i in range(1, len(q)):
            if np.dot(q[i], q[i - 1]) < 0:
                q[i] = -q[i]
        chan(rod_node, "translation", close(M[:, :3, 3]), "VEC3")
        chan(rod_node, "rotation", close(q), "VEC4")
        bend = fr["bend"]
        for k in range(10):
            q = Rotation.from_rotvec(np.outer(-bend[:, k], [1.0, 0.0, 0.0])).as_quat()
            chan(seg_nodes[k], "rotation", close(q), "VEC4")
        parts = [reel_locals(b, *v) for v in zip(fr["theta"], fr["bail"], fr["drag"], fr["slip"])]
        for k, nid in reel_parts.items():
            Ms = np.array([p[k] for p in parts])
            q = Rotation.from_matrix(Ms[:, :3, :3]).as_quat()
            for i in range(1, len(q)):
                if np.dot(q[i], q[i - 1]) < 0:
                    q[i] = -q[i]
            chan(nid, "rotation", close(q), "VEC4")
            chan(nid, "translation", close(Ms[:, :3, 3]), "VEC3")
        g.animations.append(gl.Animation(name=name, channels=ch, samplers=sa))
    g.buffers[0].byteLength = len(blob)
    g.set_binary_blob(bytes(blob))
    g.save_binary(path)
    log(f"[build] {path}: {len(g.animations)} clips, {os.path.getsize(path) / 1e6:.1f} MB")


def bake_parallel(a, names, parts, solve=False):
    """Each clip baked (or, solve=True, solved: --solve-only) by its own process (this script with --clips NAME), at
    most a.jobs at once; the solver's cache and the grips are read, never solved again here (a clip that misses its
    cache solves in its worker). With --device cuda the card takes workers while its memory lasts and the CPU the
    rest (ANIM_CPU_WORKERS, 16: the user's 2026-12-11 "all the PC on the animations": the card was the bottleneck
    at 23 % of 32 threads); a CPU worker takes the clips from the end of the list, and only while more than
    ANIM_CPU_MIN_TODO (2) wait and the CPU is under ANIM_CPU_BUSY (80 %) busy."""
    import subprocess
    import psutil
    os.makedirs(parts, exist_ok=True)
    env = dict(os.environ, OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1")
    running, todo, failed = [], list(names), []
    if getattr(a, "resume", False) and not solve:
        # clips whose part a stopped run left complete are kept
        todo = [n for n in todo if not (os.path.exists(os.path.join(parts, n + ".npz")) and
                                        os.path.exists(os.path.join(parts, n + ".json")))]
        print(f"[build] resume: {len(names) - len(todo)} clips already baked, {len(todo)} to bake")
    started = {}
    wgb = float(os.environ.get("ANIM_WORKER_GB", "3"))
    ggb = float(os.environ.get("ANIM_GPU_MEM_GB", "2.5"))
    cpu_max = int(os.environ.get("ANIM_CPU_WORKERS", "16"))
    cpu_min_todo = int(os.environ.get("ANIM_CPU_MIN_TODO", "2"))
    cpu_busy = float(os.environ.get("ANIM_CPU_BUSY", "80"))
    # the casts grow on the card after their start (the start's check sees a young worker's 2.5 GB): at most
    # ANIM_GPU_HEAVY (2) of them on the card at once, and a worker is put back in the queue when the card's free memory
    # falls under ANIM_GPU_SPILL_GB (0.6) with more than one on it (v06 round 40: four casts filled 9.75 of 10 GB, the
    # driver spilled into the host's RAM and each took 6900 s where one takes 200-830 s; two sat at 0 s of CPU)
    heavy_max = int(os.environ.get("ANIM_GPU_HEAVY", "2"))
    spill_gb = float(os.environ.get("ANIM_GPU_SPILL_GB", "0.6"))
    last_spill_check = 0.0
    psutil.cpu_percent(None)
    t0 = time.time()
    gpu_done = []
    moved = set()
    while todo or running:
        while todo and len(running) < a.jobs + (cpu_max if a.device == "cuda" else 0):
            # start one only while the RAM it will take (ANIM_WORKER_GB, 3: a worker's working set 2.3-2.9 GB) for
            # it and for each worker still growing (started in the last 90 s), plus a reserve (ANIM_RAM_RESERVE_GB,
            # 4), stays available; always at least one (v06 round 32: six started within 12 s while each still read
            # ~1 GB, the PC then had 0.3 GB left)
            live = {r[0]: r[3] for r in running}
            young = [n_ for n_ in live if time.time() - started[n_] < 90]
            fr = ac.free_ram_gb()
            if running and fr is not None and fr - wgb * len(young) < wgb + float(os.environ.get("ANIM_RAM_RESERVE_GB", "4")):
                break
            dev = a.device
            if running and a.device == "cuda":
                # the card: each worker may hold ANIM_GPU_MEM_GB; past the card's memory the driver spills into the
                # host's RAM and every worker crawls (v06 round 32: six workers beside a Blender render, 9.4 of 10 GB,
                # pass 1 of a clip not done in 40 min that takes 3 alone)
                gf = ac.free_gpu_gb()
                ngpu = sum(1 for d_ in live.values() if d_ == "cuda")
                yg = sum(1 for n_ in young if live[n_] == "cuda")
                nheavy = sum(1 for n_, d_ in live.items() if d_ == "cuda" and n_.startswith("cast"))
                if ngpu >= a.jobs or (gf is not None and gf - ggb * yg < ggb + 1.0) or \
                        (todo[0].startswith("cast") and nheavy >= heavy_max):
                    ncpu = sum(1 for d_ in live.values() if d_ == "cpu")
                    if ncpu >= cpu_max or len(todo) <= cpu_min_todo or psutil.cpu_percent(None) > cpu_busy:
                        break
                    dev = "cpu"
            # a clip moved back from the cpu is not given to the cpu again
            if dev == "cpu" and todo[-1] in moved:
                break
            n = todo.pop(-1 if dev == "cpu" and a.device == "cuda" else 0)
            started[n] = time.time()
            if not solve:
                for ext in (".npz", ".json"):
                    if os.path.exists(os.path.join(parts, n + ext)):
                        os.remove(os.path.join(parts, n + ext))
            log = open(os.path.join(parts, n + ".log"), "w", encoding="utf-8")
            pr = subprocess.Popen([sys.executable, "-I", "-u", os.path.abspath(__file__), a.spec, a.out, "--clips", n,
                                   "--solve-only" if solve else "--part", "--device", dev],
                                  stdout=log, stderr=subprocess.STDOUT, env=env)
            running.append((n, pr, log, dev))
            print(f"[build] {'solving' if solve else 'baking'} {n} on {dev} ({time.time() - t0:.0f} s)", flush=True)
            time.sleep(2.0)  # let it grow before the next free-RAM reading
        # nothing left to start and the card has room: a CPU worker goes back to the card (a bake on the CPU took
        # 2400 s where the card takes 80-100 s, v06 round 33: drag_*; restarted there while it has run less than
        # ten times the card's median clip)
        if not todo and a.device == "cuda" and gpu_done:
            live = {r[0]: r[3] for r in running}
            ngpu = sum(1 for d_ in live.values() if d_ == "cuda")
            cpus = sorted((time.time() - started[r[0]], r) for r in running if r[3] == "cpu")
            gf = ac.free_gpu_gb()
            if cpus and ngpu < a.jobs and (gf is None or gf >= ggb + 1.0) and \
                    cpus[0][0] < 10.0 * float(np.median(gpu_done)):
                el, item = cpus[0]
                item[1].kill()
                item[1].wait()
                item[2].close()
                running.remove(item)
                todo.insert(0, item[0])
                moved.add(item[0])
                print(f"[build] {item[0]}: moved from the cpu ({el:.0f} s in) to the card", flush=True)
                continue
        if a.device == "cuda" and time.time() - last_spill_check > 10.0:
            last_spill_check = time.time()
            on_card = sorted((started[r[0]], r) for r in running if r[3] == "cuda" and r[1].poll() is None)
            gf = ac.free_gpu_gb() if len(on_card) > 1 else None
            if gf is not None and gf < spill_gb:
                item = on_card[-1][1]
                item[1].kill()
                item[1].wait()
                item[2].close()
                running.remove(item)
                todo.insert(0, item[0])
                print(f"[build] {item[0]}: back to the queue, the card's memory full ({gf:.2f} GB free, "
                      f"{time.time() - started[item[0]]:.0f} s in)", flush=True)
                continue
        for item in list(running):
            n, pr, log, dev = item
            if pr.poll() is not None:
                running.remove(item)
                log.close()
                if pr.returncode:
                    failed.append(n)
                elif dev == "cuda":
                    gpu_done.append(time.time() - started[n])
                print(f"[build] {n} on {dev} rc={pr.returncode} in {time.time() - started[n]:.0f} s", flush=True)
                for line in open(os.path.join(parts, n + ".log"), encoding="utf-8"):
                    if line.startswith(f"[build] {n}:") or line.startswith("[mem]"):
                        print(line.rstrip())
        if running:
            time.sleep(0.5)
    if failed:
        raise SystemExit(f"[build] {'solving' if solve else 'baking'} failed: {', '.join(failed)} (see {parts}/<clip>.log)")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("spec")
    ap.add_argument("out")
    ap.add_argument("--clips", default="")
    ap.add_argument("--regrip", action="store_true")
    ap.add_argument("--no-glb", action="store_true")
    ap.add_argument("--solve-only", action="store_true", help="solve the clips' poses into OUT/pose_solve and stop")
    ap.add_argument("--jobs", type=int, default=1,
                    help="bake the clips in parallel, one process each (OUT/bake_parts), then join them here")
    ap.add_argument("--part", action="store_true", help=argparse.SUPPRESS)
    ap.add_argument("--resume", action="store_true", help="with --jobs: keep the clips OUT/bake_parts already holds")  # a --jobs worker: OUT/bake_parts/<clip>.*
    ap.add_argument("--device", choices=("cpu", "cuda"), default="cpu",
                    help="cuda: the elbow swivel and butt roll searches batched on the GPU (anim_gpu.py; falls back to "
                         "cpu with a warning when CUDA is missing)")
    ap.add_argument("--preview", type=float, default=0.0, metavar="FPS",
                    help="a quick A/B: the clips baked at FPS (e.g. 10) instead of the spec's fps, the spec written to "
                         "OUT/preview_spec.json (its workers read it). The poses (and the pose rules: angles, heights, "
                         "grips) read as at full rate; the rates (jerk, swivel speed) do not: judge those only on the "
                         "full-rate build of the chosen variant")
    a = ap.parse_args()
    ac.memory_guard(what=f"anim_build {a.clips or 'all'}{' part' if a.part else ''}")
    spec = json.load(open(resolve(a.spec)))
    os.makedirs(a.out, exist_ok=True)
    if a.preview > 0 and not a.part:
        spec["fps"] = a.preview
        spec["preview"] = dict(fps=a.preview, of=os.path.abspath(resolve(a.spec)))
        a.spec = os.path.join(os.path.abspath(a.out), "preview_spec.json")
        json.dump(spec, open(a.spec, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    B = Builder
    if a.device != "cpu":
        import anim_gpu
        B = anim_gpu.builder_class(Builder, a.device)
    b = B(spec, a.out, a.regrip)
    names = [n for n in (a.clips.split(",") if a.clips else spec["clips"].keys())]
    if a.solve_only:
        if a.jobs > 1 and len(names) > 1:
            # each clip solved by its own process (the grips were made above, by this one)
            bake_parallel(a, names, os.path.join(a.out, "solve_parts"), solve=True)
            return
        for n in names:
            b.clip(n)
        return
    parts = os.path.join(a.out, "bake_parts")
    if a.part:
        # a worker of --jobs: its clips' frames and meta for the parent to join
        os.makedirs(parts, exist_ok=True)
        for n in names:
            fr, meta, tr = bake(b, n)
            np.savez(os.path.join(parts, n + ".npz"), **fr)
            json.dump(meta, open(os.path.join(parts, n + ".json"), "w"), indent=1, default=float)
        return
    baked, metas, arr = {}, {}, {}
    if a.jobs > 1 and len(names) > 1:
        bake_parallel(a, names, parts)
    for n in names:
        if a.jobs > 1 and len(names) > 1:
            with np.load(os.path.join(parts, n + ".npz")) as z:
                fr = {k: z[k] for k in z.files}
            meta = json.load(open(os.path.join(parts, n + ".json")))
        else:
            fr, meta, tr = bake(b, n)
        baked[n] = (fr, meta)
    # the chains' seams carried onto each other (spec chain_stitch, anim_stitch.py)
    import anim_stitch
    anim_stitch.stitch(baked, spec, b.fps, b.rig.joints, rig=b.rig, b=b)
    for n in names:
        fr, meta = baked[n]
        metas[n] = meta
        for k, v in fr.items():
            arr[f"{n}|{k}"] = v
    np.savez_compressed(os.path.join(a.out, "frames.npz"), **arr)
    info = dict(id=spec["id"], fps=b.fps, skeleton=spec["skeleton"], rod=spec["rod"], reel=spec["reel"],
                gear_ratio=b.reel.ratio, conventions=spec["conventions"], clips=metas,
                # the spec's conventions give theta in turns and drag in degrees (the spec's own numbers); frames.npz
                # stores the baked per-frame curves in radians
                frames_npz_units=dict(t="s", theta="rad (crank angle; turns = theta / 2 pi)", bail="0 closed .. 1 open",
                                      drag="rad (knob angle; deg = drag x 180 / pi)",
                                      slip="rad (spool turned back on its drag)", load="rod bend illustration, 1 = 75 deg",
                                      bend="rad per rod joint (10)", Mrod="4x4 rod placement, metres, glTF frame"))
    json.dump(info, open(os.path.join(a.out, "clips.json"), "w"), indent=1, default=float)
    if not a.no_glb:
        write_glb(b, baked, os.path.join(a.out, spec["id"] + ".glb"))


if __name__ == "__main__":
    main()

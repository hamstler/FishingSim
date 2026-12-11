"""Project Precision, the angler V0.5: fishing animation clips from a spec (numpy + scipy, deterministic).

    python -I tools/angler_factory/anim_build.py specs/angler_anim_v05.json OUT_DIR [--clips a,b] [--regrip]

1. Grips (anim_grip): the right hand on the reel seat, its index variants, the left hand on the knob, the butt, the
   bail and the drag knob; solved once against the rod and reel meshes, cached in OUT_DIR/grips.npz (--regrip
   solves them again).
2. Clips: each is made by a function below from the spec's numbers (keys of the rod's path, the torso, which thing
   the left hand holds, the reel's crank/bail/drag) and evaluated at the spec's fps:
     base       the game's Idle_Loop (anims_male.glb, Quaternius CC0) for breathing and the spine's sway, the feet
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
from scipy.interpolate import PchipInterpolator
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
    """Named numeric channels keyed at times; values between keys by monotone cubic (no overshoot)."""

    def __init__(self):
        self.keys = {}          # channel -> list of (t, value)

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
        if len(ks) == 1 or t <= ts[0]:
            return vs[0]
        if t >= ts[-1]:
            return vs[-1]
        # repeated times: a step
        _, uniq = np.unique(ts, return_index=True)
        ts, vs = ts[uniq], vs[uniq]
        if len(ts) == 1:
            return vs[0]
        return PchipInterpolator(ts, vs, axis=0)(t)


# ------------------------------------------------------------------ the builder
class Builder:
    def __init__(self, spec, out, regrip=False, log=print):
        self.spec = spec
        self.out = out
        self.log = log
        self.rig = ac.Rig(resolve(spec["skeleton"]))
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
        self._swivel_over = {}          # the clip's own swivel settings (its spec entry's "swivel"), over the global ones
        self._body_cache = {}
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
        """Idle_Loop's local pose at time t (s), the pelvis's vertical scaled like the game's PelvisFit."""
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
        key = (round(float(base_t), 5), tuple(np.round(shift, 6)), round(yaw, 4), round(lean, 4), round(side, 4))
        hit = self._body_cache.get(key)
        if hit is not None:
            local, legs, torso = hit
            return [m.copy() for m in local], legs, torso
        local = self.idle(base_t)
        pi = rig.pelvis
        W0 = rig.world(local)
        Wp = W0[pi].copy()
        Wp[:3, 3] = Wp[:3, 3] + shift
        share = sp["torso_share"]
        Rt = ac.rot([0.0, 1.0, 0.0], share[0] * yaw * DEG) @ ac.rot([1.0, 0.0, 0.0], share[0] * lean * DEG)
        Wp[:3, :3] = Rt @ Wp[:3, :3]
        local[pi] = np.linalg.inv(W0[rig.parent[pi]]) @ Wp
        W = rig.world(local)
        for k, b in enumerate(("spine_01", "spine_02", "spine_03")):
            s = share[k + 1]
            i = rig.index[b]
            Rw = ac.rot([0.0, 1.0, 0.0], s * yaw * DEG) @ ac.rot([1.0, 0.0, 0.0], s * lean * DEG) @ \
                ac.rot([0.0, 0.0, 1.0], -s * side * DEG) @ W[i][:3, :3]
            rig.set_world_rot(local, W, b, Rw)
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
        return local, legs, torso

    def evaluate(self, tr, t, base_t=None, dry=False):
        """One frame. dry: only the body, the rod and the arms (no fingers, clearance or head): for the pose solver,
        which reads self.terms (the rod's push out of the figure, the forearms' depth in the torso)."""
        rig = self.rig
        sp = self.spec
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
        Q_ = self.rod_line @ Mrod[:3, :3].T + Mrod[:3, 3]
        self._rodtree = cKDTree(Q_)
        # clavicles: shrug towards high hands
        right_shape = tr("right", t, np.array([1.0, 0.0, 0.0, 0.0]))   # weights: seat, hook, hold, release
        Rh = Mrod @ self.grips["right_seat"]["G"]
        left_w = tr("left", t, np.array([1.0, 0.0, 0.0, 0.0, 0.0]))     # knob, butt, bail, drag, free
        left_names = ["left_knob", "left_butt", "left_bail", "left_drag", "left_free"]
        frames = []
        for n_, w_ in zip(left_names, left_w):
            if w_ > 1e-4 and n_ == "left_butt" and sp.get("butt_roll"):
                rr = self.butt_roll(Mrod, W, tr("poles", t)[3:6])
                frames.append((Mrod @ ac.M4(ac.rot([0.0, 1.0, 0.0], rr)) @ self.grips["left_butt"]["G"], w_))
            elif w_ > 1e-4 and n_ != "left_free":
                frames.append((self.anchor(n_, Mrod, theta, bail, drag, float(tr("drag_catch", t, 0.0))), w_))
            elif w_ > 1e-4:
                free = tr("left_free", t)          # [x, y, z, fingers xyz, palm normal xyz] in the world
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
        # in a transit from the first frame the weights mix (0.991-0.995 there already moves the hand a few mm towards
        # the next grip: land_hand's index went 2 mm into the knob on its way to the fish, unchecked as "held")
        moving = float(np.max(left_w)) < 0.999
        # the swivel the pose solver left at its keys (between them interpolated): the frame-by-frame search
        # follows it, so the baked frames meet the very poses the solver judged
        self._guide = {s_: tr(f"swivel_{s_}", t, None) for s_ in "rl"}
        for s_, Hw, po in (("r", Rh, poles[:3]), ("l", Lh, poles[3:6])):
            sh = W[rig.index[f"upperarm_{s_}"]][:3, 3]
            pole = self.best_pole(s_, sh, Hw, sh + po, chest)
            self._pole[s_] = pole
            arms[s_] = ac.two_bone(rig, local, W, f"upperarm_{s_}", f"lowerarm_{s_}", f"hand_{s_}", Hw[:3, 3],
                                   pole, Hw[:3, :3], sp["forearm_twist"], twist_ref=self._phi.get(f"tw_{s_}"))
            # the forearm's twist carried from frame to frame with the swivel (and cached with it by the solver)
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
            self.terms = dict(push=float(np.linalg.norm(push)), fore={s_: self.forearm_depth(W, s_) for s_ in "lr"})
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
        # also while the hand rides the bail (it turns with the wire, past the drag knob and the spool's lip)
        if cl and (moving or left_w[2] > 1e-4):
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

                def clears(dir_, s_):
                    return ob.signed(P + s_ * dir_, 0.04)[0].min() >= -cl["allow_m"] + 1e-5 and                         wire_in(s_ * dir_) <= cl["allow_m"] - 1e-5 and                         ob.signed(AP + s_ * dir_, 0.04, names=self.REEL_PARTS)[0].min() >= -cl["allow_m"] + 1e-5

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
                for j_, dir_ in enumerate(dirs):
                    hi_ = None
                    for s_ in np.arange(0.002, 0.1201, 0.004):
                        if clears(dir_, s_):
                            hi_ = s_
                            break
                    if hi_ is None:
                        continue
                    lo_ = max(0.0, hi_ - 0.004)
                    for _r in range(6):
                        m_ = 0.5 * (lo_ + hi_)
                        if clears(dir_, m_):
                            hi_ = m_
                        else:
                            lo_ = m_
                    # the transit's own way out first: another way only where it is clearly shorter
                    sc_ = hi_ * (1.0 if j_ == 0 else 1.25)
                    if best_ is None or sc_ < best_:
                        best_ = sc_
                        shift = (hi_ + cl["margin_m"]) * dir_
                if shift is None:
                    break
                Lh = Lh.copy()
                Lh[:3, 3] = Lh[:3, 3] + shift
                Rkeep = W[rig.index["hand_l"]][:3, :3]
                arms["l"] = ac.two_bone(rig, local, W, "upperarm_l", "lowerarm_l", "hand_l", Lh[:3, 3],
                                        self._pole["l"], Rkeep, sp["forearm_twist"], twist_ref=self._phi.get("tw_l"))
                self._phi["tw_l"] = arms["l"]["twist"]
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

    def best_pole(self, side, S, H, hint, chest, commit=True):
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
        wl = self.spec["swivel"]
        prev = self._phi.get(side)
        tw_ref = self._phi.get(f"tw_{side}")
        if self._swivel_over:
            wl = {**wl, **self._swivel_over}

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
            # the user wants the right arm away from the body, the elbow out and the forearm coming in to the handle,
            # where the least wrist bend alone kept it under the shoulder (the angler faces +Z, his left is +X)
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
        ms = wl.get("max_step_deg")
        if ms:
            ms = min(180.0, ms * self._step_scale)
        guide = getattr(self, "_guide", {}).get(side)
        if guide is not None and ms and self._step_scale == 1.0:
            # follow the solver's swivel: the window's middle moves towards it at most swivel_guide.max_step_deg a
            # frame (default the swivel's own) and the search looks half a step either way of it
            ms = float(getattr(self, "_guide_step", None) or ms)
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
        return S + a * u + 0.3 * (np.cos(phi) * e1 + np.sin(phi) * e2)

    def butt_roll(self, Mrod, W, hint):
        """The left hand's roll round the butt (the rod's +Y) with the least wrist bend: the butt is round, so the
        hand may hold it from any side; near the last frame's roll."""
        rig = self.rig
        sh = W[rig.index["upperarm_l"]][:3, 3]
        chest = W[rig.index["spine_03"]][:3, 3]
        self._lat = ac.unit(W[rig.index["clavicle_r"]][:3, 3] - W[rig.index["clavicle_l"]][:3, 3])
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
        ps = {**ps, **ps_own}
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
        L_, loop_, cyc_ = meta["length"], meta.get("loop", False), meta.get("base_cycles", 0)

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
            key = hashlib.sha1(json.dumps(kin, sort_keys=True).encode()).hexdigest()[:16]
            hit = self._solved.get(key)
            if hit is not None:
                x = np.array(hit["x"])
            else:
                tt = Track()
                tt.keys = {c: list(v) for c, v in tr.keys.items()}

                def cost(x, terms=False):
                    tt.keys["rod_at"] = [(tk, base_at + x[:3])]
                    tt.keys["rod_ypr"] = [(tk, base_ypr + np.array([0.0, 0.0, x[3]]))]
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
                        reach = e["arms"][s_]["reach"]
                        c += ps["reach_weight"] * (max(0.0, reach - ps["reach_soft"]) / 0.02) ** 2
                        c += (self.terms["fore"][s_] / ps["fore_m"]) ** 2
                        info[s_] = (round(fl, 1), round(dv, 1), round(reach, 3), round(self.terms["fore"][s_] * 1000, 1))
                    c += (self.terms["push"] / ps["push_m"]) ** 2
                    c += float(((x[:3] / ps["scale_m"]) ** 2).sum()) + (x[3] / ps["scale_roll_deg"]) ** 2
                    if cont is not None:
                        c += float((((x[:3] - cont[0][:3]) / cont[1]) ** 2).sum()) + ((x[3] - cont[0][3]) / cont[2]) ** 2
                    if terms:
                        info["push_mm"] = round(self.terms["push"] * 1000, 1)
                        return c, info
                    return c
                x0 = np.zeros(4) if prev is None else prev.copy()
                simplex = np.vstack([np.zeros(4), np.diag([0.03, 0.03, 0.03, 8.0])])
                best = None
                for start in ps.get("starts", [[0, 0, 0, 0]]):
                    sm = simplex + x0 + np.asarray(start, float)
                    r = minimize(cost, sm[0], method="Nelder-Mead",
                                 options=dict(initial_simplex=sm, xatol=0.002, fatol=0.005, maxfev=ps["maxfev"]))
                    if best is None or r.fun < best.fun:
                        best = r
                # the warm start (the last key's answer) can sit in a worse elbow branch than no move at all (v06
                # round 9, cast_side_p70 at 0.2 s: 398 without a move, 544 from the warm start, the left forearm
                # 93 mm in the chest): then solve again from no move
                if prev is not None and cost(np.zeros(4)) < best.fun:
                    sm = simplex.copy()
                    r = minimize(cost, sm[0], method="Nelder-Mead",
                                 options=dict(initial_simplex=sm, xatol=0.002, fatol=0.005, maxfev=ps["maxfev"]))
                    if r.fun < best.fun:
                        best = r
                x = np.round(best.x, 5)             # as cached
                c0, i0 = cost(np.zeros(4), True)
                c1, i1 = cost(x, True)
                self._solved[key] = dict(x=[round(float(v), 5) for v in x], clip=name, t=round(tk, 4),
                                         cost=[round(c0, 3), round(c1, 3)], before=i0, after=i1)
                self.log(f"[solve] {name} t {tk:.2f}: move {np.round(x[:3] * 1000).tolist()} mm roll {x[3]:.1f}, "
                         f"cost {c0:.2f} -> {c1:.2f}  {i0} -> {i1}")
            # the swivel the answer leaves (the next key starts from it; cached with the answer, so a rebuild meets
            # the very keys the solver wrote)
            if hit is not None and "phi" in hit:
                phi_prev = {k_: float(v_) for k_, v_ in hit["phi"].items()}
                note_swivel(tk, phi_prev)
                prev, t_prev = x.copy(), tk
                out_at.append((tk, base_at + x[:3]))
                out_ypr.append((tk, base_ypr + np.array([0.0, 0.0, x[3]])))
                continue
            tt = Track()
            tt.keys = {c: list(v) for c, v in tr.keys.items()}
            tt.keys["rod_at"] = [(tk, base_at + x[:3])]
            tt.keys["rod_ypr"] = [(tk, base_ypr + np.array([0.0, 0.0, x[3]]))]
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
            out_ypr.append((tk, base_ypr + np.array([0.0, 0.0, x[3]])))
        tr.keys["rod_at"] = out_at
        tr.keys["rod_ypr"] = out_ypr
        for s_ in "rl":
            if swiv[s_]:
                tr.keys[f"swivel_{s_}"] = swiv[s_]
        self._phi = {}
        self._roll = 0.0
        self.save_solved(name)
        return tr

    # grip settings that only bend fingers after the hand's frame is chosen (the solver never sees fingers: it reads
    # the hand frames, the arms and the body), left out of the solver's cache key so a finger change keeps the solves
    # (the right thumb's target: after wrap() has chosen the hand's frame; the palm's lift after it reads the palm only)
    FINGER_ONLY = (("left_knob", "tuck"), ("right_seat", "thumb_height"), ("right_seat", "thumb_ahead"),
                   ("right_seat", "hook_out"), ("right_seat", "hook_along"),
                   ("right_seat", "hook_up"), ("right_seat", "hook_via"),
                   ("right_seat", "hook_via_gain"))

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
        for g, k in self.FINGER_ONLY:
            if isinstance(gs.get(g), dict):
                gs[g].pop(k, None)
        return gs

    def load_solved(self, clip=None):
        ps = self.spec.get("pose_solver")
        self._solver_key = hashlib.sha1(json.dumps(self.no_status(
            [ps, self.spec.get("swivel"), self.spec.get("butt_roll"), self.spec.get("rod_clearance"),
             self.spec.get("wrist_carry"), self.spec["qa"], self.grips_for_solver(), self.spec["skeleton"],
             self.spec.get("torso_share"), self.spec.get("clavicle"), self.spec.get("stance"), SOLVER_VERSION,
             self.gear_sig]), sort_keys=True).encode()).hexdigest()[:12]
        self._solved = {}
        if clip:
            path = os.path.join(self.out, "pose_solve", clip + ".json")
            self._solved = json.load(open(path)) if os.path.exists(path) else {}

    def save_solved(self, clip):
        d = os.path.join(self.out, "pose_solve")
        os.makedirs(d, exist_ok=True)
        json.dump(self._solved, open(os.path.join(d, clip + ".json"), "w"), indent=0)

    # ---------------- clips
    def clip(self, name):
        c = self.spec["clips"][name]
        # a clip may override swivel settings (e.g. no elbow pushed out in the casts, where the elbow goes up)
        self._swivel_over = c.get("swivel") or {}
        fn = getattr(self, "clip_" + c.get("kind", name))
        tr, meta = fn(c)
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
        stroke = 2.0 * swing / omega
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
        # the weight: the pelvis back over the rear foot in the backswing, forwards over the front foot through the
        # follow-through (pelvis_back/_release/_follow; absent = the stance's pelvis throughout)
        pd = np.asarray(self.spec["pelvis_drop"], float)
        pb = np.asarray(sc.get("pelvis_back", pd), float)
        prl = np.asarray(sc.get("pelvis_release", pd), float)
        self.pose(tr, t_back, "cast_ready", rod_at=sb, rod_ypr=pl["back"], torso=tb, pelvis=pb)
        self.pose(tr, t_pause, "cast_ready", rod_at=sb, rod_ypr=pl["back"], torso=tb, pelvis=pb)
        # forward stroke: the swing's fraction f = u^2 (constant angular acceleration), keyed at 8 steps
        for i in range(1, 9):
            u = i / 8.0
            f = u * u
            tt = t_pause + stroke * u
            # the seat's path bows out (stroke_arc, m, at the stroke's middle): the butt swings in front of the
            # belly, not through it
            arc = np.asarray(sc.get("stroke_arc", [0.0, 0.0, 0.0]), float) * np.sin(np.pi * f)
            self.pose(tr, tt, "cast_ready", rod_at=sb + (sr - sb) * f + arc,
                      rod_ypr=pl["back"] + (pl["rel"] - pl["back"]) * f,
                      torso=tb + (trl - tb) * f, pelvis=pb + (prl - pb) * f)
            tr.key(tt, load=-cs["load_release"] * c["power"] * u)
        self.pose(tr, t_follow, "cast_ready", rod_at=sc["seat_follow"], rod_ypr=pl["fol"], torso=sc["torso_follow"],
                  pelvis=np.asarray(sc.get("pelvis_follow", pd), float))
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
        t_knob = t_end - float(cs.get("knob_early", 0.0))
        if sc.get("left_follow"):
            # the left hand lets the butt go after the release and drops by the hip (a free hand, world target),
            # then takes the knob in the settle
            tr.key(t_rel, left=LEFT["butt"], left_lift=0.0)
            tr.key(t_follow, left=LEFT["free"], left_free=sc["left_follow"], left_lift=0.0)
            tr.key(t_rel, left_free=sc["left_follow"])
            tr.key(0.5 * (t_rel + t_follow), left_lift=cs["lift"])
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
        return tr, dict(length=T["end"], events=dict(hook_set=T["top"]))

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


SOLVER_VERSION = 10          # bump when the code the pose solver measures with changes (grips, swivel, clearance)
LEFT = {"knob": [1, 0, 0, 0, 0], "butt": [0, 1, 0, 0, 0], "bail": [0, 0, 1, 0, 0], "drag": [0, 0, 0, 1, 0],
        "free": [0, 0, 0, 0, 1]}
RIGHT = {"seat": [1, 0, 0, 0], "hook": [0, 1, 0, 0], "hold": [0, 0, 1, 0], "release": [0, 0, 0, 1]}


# ------------------------------------------------------------------ output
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
    b._phi = {}
    b._roll = 0.0
    # how fast the elbow follows the solved swivel in this clip's frames (swivel_guide.clips, else the swivel's own)
    sg = b.spec.get("swivel_guide", {})
    b._guide_step = sg.get("clips", {}).get(name)
    out = dict(t=[], local=[], Mrod=[], theta=[], bail=[], drag=[], slip=[], load=[], bend=[], arm_r=[], arm_l=[],
               leg_l=[], leg_r=[], left_w=[], right_w=[])
    for t in ts:
        base_t = (t / L) * cyc * b.idle_len if (loop and cyc) else t
        e = b.evaluate(tr, t, base_t)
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


def bake_parallel(a, names, parts):
    """Each clip baked by its own process (this script with --part --clips NAME), at most a.jobs at once; the solver's
    cache and the grips are read, never solved again here (a clip that misses its cache solves in its worker)."""
    import subprocess
    os.makedirs(parts, exist_ok=True)
    env = dict(os.environ, OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1")
    running, todo, failed = [], list(names), []
    while todo or running:
        while todo and len(running) < a.jobs:
            n = todo.pop(0)
            for ext in (".npz", ".json"):
                if os.path.exists(os.path.join(parts, n + ext)):
                    os.remove(os.path.join(parts, n + ext))
            log = open(os.path.join(parts, n + ".log"), "w", encoding="utf-8")
            pr = subprocess.Popen([sys.executable, "-I", "-u", os.path.abspath(__file__), a.spec, a.out, "--clips", n,
                                   "--part", "--device", a.device], stdout=log, stderr=subprocess.STDOUT, env=env)
            running.append((n, pr, log))
        for item in list(running):
            n, pr, log = item
            if pr.poll() is not None:
                running.remove(item)
                log.close()
                if pr.returncode:
                    failed.append(n)
                for line in open(os.path.join(parts, n + ".log"), encoding="utf-8"):
                    if line.startswith(f"[build] {n}:"):
                        print(line.rstrip())
        if running:
            time.sleep(0.5)
    if failed:
        raise SystemExit(f"[build] baking failed: {', '.join(failed)} (see {parts}/<clip>.log)")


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
    ap.add_argument("--part", action="store_true", help=argparse.SUPPRESS)  # a --jobs worker: OUT/bake_parts/<clip>.*
    ap.add_argument("--device", choices=("cpu", "cuda"), default="cpu",
                    help="cuda: the elbow swivel and butt roll searches batched on the GPU (anim_gpu.py; falls back to "
                         "cpu with a warning when CUDA is missing)")
    a = ap.parse_args()
    spec = json.load(open(resolve(a.spec)))
    os.makedirs(a.out, exist_ok=True)
    B = Builder
    if a.device != "cpu":
        import anim_gpu
        B = anim_gpu.builder_class(Builder, a.device)
    b = B(spec, a.out, a.regrip)
    names = [n for n in (a.clips.split(",") if a.clips else spec["clips"].keys())]
    if a.solve_only:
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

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
        self.surf_rod = {n: ac.Surface(V, F, n) for n, (V, F, seg) in self.rod.parts.items() if seg < 0}
        self.surf_reel = {k: ac.Surface(V, F, k) for k, (V, F, g) in self.reel.parts.items()}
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
        key = hashlib.sha1(json.dumps([gs, self.spec["skeleton"], self.spec["rod"], self.spec["reel"]],
                                      sort_keys=True).encode()).hexdigest()[:12]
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

    def anchor(self, name, Mrod, theta, bail, drag):
        """World frame (4x4) of what the left hand holds, and the grip's hand frame relative to it."""
        g = self.grips[name]
        if name == "left_knob":
            kf = self.reel.knob_frame(theta)
            return Mrod @ self.reel_in_rod @ kf @ g["G"]
        if name == "left_bail":
            fr = self.reel.part_frames(theta, bail, drag)
            return Mrod @ self.reel_in_rod @ fr["Bail"] @ g["G"]
        if name == "left_drag":
            fr = self.reel.part_frames(theta, bail, drag)
            return Mrod @ self.reel_in_rod @ fr["DragKnob"] @ g["G"]
        return Mrod @ g["G"]           # rod-fixed grips (the seat, the butt)

    # ---------------- one frame
    def evaluate(self, tr, t, base_t=None):
        rig = self.rig
        sp = self.spec
        local = self.idle(t if base_t is None else base_t)
        theta = float(tr("theta", t, 0.0)) * 2.0 * np.pi
        bail = float(tr("bail", t, 0.0))
        drag = float(tr("drag", t, 0.0)) * DEG
        slip = float(tr("slip", t, 0.0)) * 2.0 * np.pi
        # pelvis: shift and drop, plus a share of the torso's yaw
        pi = rig.pelvis
        W0 = rig.world(local)
        shift = tr("pelvis", t, np.zeros(3))
        Wp = W0[pi].copy()
        Wp[:3, 3] = Wp[:3, 3] + shift
        yaw, lean, side = tr("torso", t, np.zeros(3))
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
        # the rod
        at = tr("rod_at", t)
        ypr = tr("rod_ypr", t)
        Mrod = self.rod_world(at, *ypr)
        # the rod and reel kept out of the torso and legs (the arms follow the rod)
        rc = sp.get("rod_clearance")
        P, N = rig.skin(W, self.fig)
        tree = cKDTree(P)
        self._torso = (tree, P, N)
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
                Mrod[:3, 3] = Mrod[:3, 3] + (depth[k] + rc["margin_m"]) * N[jq[k]]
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
                frames.append((self.anchor(n_, Mrod, theta, bail, drag), w_))
            elif w_ > 1e-4:
                free = tr("left_free", t)          # [x, y, z, fingers xyz, palm normal xyz] in the world
                fy = ac.unit(free[3:6])
                px = free[6:9] - np.dot(free[6:9], fy) * fy
                px = ac.unit(px) * np.sign(self.hand_l_pn[0])
                frames.append((ac.M4(np.column_stack([px, fy, np.cross(px, fy)]), free[:3]), w_))
        Lh = self.blend_frames(frames, Mrod, tr("left_lift", t, 0.0))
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
        for s_, Hw, po in (("r", Rh, poles[:3]), ("l", Lh, poles[3:6])):
            sh = W[rig.index[f"upperarm_{s_}"]][:3, 3]
            pole = self.best_pole(s_, sh, Hw, sh + po, chest)
            self._pole[s_] = pole
            arms[s_] = ac.two_bone(rig, local, W, f"upperarm_{s_}", f"lowerarm_{s_}", f"hand_{s_}", Hw[:3, 3],
                                   pole, Hw[:3, :3], sp["forearm_twist"])
            W = rig.world(local)
        # fingers
        rnames = ["right_seat", "right_hook", "right_hold", "right_release"]
        self.blend_fingers(local, [(self.grips[n_], w_) for n_, w_ in zip(rnames, right_shape) if w_ > 1e-4])
        self.blend_fingers(local, [(self.grips[n_], w_) for n_, w_ in zip(left_names, left_w) if w_ > 1e-4])
        grab = float(tr("left_grab", t, 0.0))
        if grab > 1e-4:
            for f_ in ("index", "middle", "ring", "pinky"):
                for k_, a_ in enumerate(sp["grab_flex"]):
                    b_ = rig.index[f"{f_}_0{k_ + 1}_l"]
                    local[b_][:3, :3] = local[b_][:3, :3] @ ac.rot([1.0, 0.0, 0.0], grab * a_ * DEG)
        # clearance: the left hand pushed off the rod and reel where a blend or a held grip sinks it in
        cl = sp.get("clearance")
        if cl and float(np.max(left_w)) < 0.99:
            ob = self.world_obstacles(Mrod, theta, bail, drag, slip)
            sh = W[rig.index["upperarm_l"]][:3, 3]
            for _ in range(cl["iters"]):
                W = rig.world(local)
                P, _ = rig.skin(W, self.hand_l.body, self.hand_l.verts)
                d, _ = ob.signed(P, 0.04)
                k = int(np.argmin(d))
                if d[k] >= -cl["allow_m"]:
                    break
                g = np.zeros(3)
                for a_ in range(3):
                    e_ = np.zeros(3)
                    e_[a_] = 0.002
                    g[a_] = (ob.signed((P[k] + e_)[None], 0.04)[0][0] - ob.signed((P[k] - e_)[None], 0.04)[0][0]) / 0.004
                n_ = ac.unit(g) if np.linalg.norm(g) > 1e-6 else Mrod[:3, :3] @ np.array([-0.7, 0.0, 0.7]) / np.sqrt(0.98)
                Lh = Lh.copy()
                Lh[:3, 3] = Lh[:3, 3] + (-d[k] + cl["margin_m"]) * n_
                arms["l"] = ac.two_bone(rig, local, W, "upperarm_l", "lowerarm_l", "hand_l", Lh[:3, 3],
                                        self._pole["l"], Lh[:3, :3], sp["forearm_twist"])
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
            Rl2 = Rl @ ac.rot([0.0, 1.0, 0.0], share * tw)
            y = Rh_rest.T @ (Rl2.T @ H[:3, :3]) @ np.array([0.0, 1.0, 0.0])
            flex = np.degrees(np.arctan2(pn * y[0], y[1]))
            dev = np.degrees(np.arctan2(y[2], y[1]))
            c = (flex / (wl["flex"] if flex > 0 else wl["ext"])) ** 2 + (dev / (wl["radial"] if dev > 0 else wl["ulnar"])) ** 2
            r = np.hypot(E[0] - chest[0], E[2] - chest[2])
            c += max(0.0, (wl["chest_r"] - r) / 0.03) ** 2
            if self._torso is not None and wl.get("forearm_radius"):
                tree, Pt, Nt = self._torso
                ts = np.array([0.0, 0.33, 0.66, 0.9])
                X = E[None, :] + ts[:, None] * (T - E)[None, :]
                rad = wl["forearm_radius"][0] + ts * (wl["forearm_radius"][1] - wl["forearm_radius"][0])
                dq, jq = tree.query(X)
                dep = -np.einsum("ij,ij->i", X - Pt[jq], Nt[jq]) + rad
                dep[dq > 0.12] = 0.0
                c += float(((np.clip(dep, 0.0, None) / 0.01) ** 2).sum())
            if prev is not None:
                c += wl["steady"] * (1.0 - np.cos(phi - prev))
            return c
        phis = np.radians(np.arange(-180, 180, 7.5))
        cs = np.array([cost(p) for p in phis])
        k = int(np.argmin(cs))
        lo, hi = phis[k] - np.radians(7.5), phis[k] + np.radians(7.5)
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
        pf = self.reel.part_frames(theta, bail, drag, slip)
        for k, s in self.surf_reel.items():
            kk = k.split("_")[0]
            ob.add("reel_" + k, s, Mrod @ self.reel_in_rod @ (pf[kk] if kk in pf else pf[self.reel.parts[k][2]]))
        return ob

    def blend_frames(self, frames, Mrod, lift):
        """Weighted blend of hand frames (position lerp, rotation by weighted slerp), lifted off the reel by `lift`
        (m) towards the rod's left and up while the weights are mixed."""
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
        away = Mrod[:3, :3] @ np.array([-0.7, 0.0, 0.7])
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

    # ---------------- clips
    def clip(self, name):
        c = self.spec["clips"][name]
        fn = getattr(self, "clip_" + c.get("kind", name))
        tr, meta = fn(c)
        meta.setdefault("loop", bool(c.get("loop", False)))
        meta.setdefault("kind", c.get("kind", name))
        meta["status"] = c.get("status", "")
        return tr, meta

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
        tr.key(0.5 * (T["bail_open"] + T["butt"]), left_lift=c["lift"])
        self.pose(tr, T["hold"], "hold")
        self.pose(tr, T["bail_on"], "reach_front")
        self.pose(tr, T["bail_open"], "reach_front")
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
        self.pose(tr, t_back, "cast_ready", rod_at=sb, rod_ypr=pl["back"], torso=tb)
        self.pose(tr, t_pause, "cast_ready", rod_at=sb, rod_ypr=pl["back"], torso=tb)
        # forward stroke: the swing's fraction f = u^2 (constant angular acceleration), keyed at 8 steps
        for i in range(1, 9):
            u = i / 8.0
            f = u * u
            tt = t_pause + stroke * u
            self.pose(tr, tt, "cast_ready", rod_at=sb + (sr - sb) * f, rod_ypr=pl["back"] + (pl["rel"] - pl["back"]) * f,
                      torso=tb + (trl - tb) * f)
            tr.key(tt, load=-cs["load_release"] * c["power"] * u)
        self.pose(tr, t_follow, "cast_ready", rod_at=sc["seat_follow"], rod_ypr=pl["fol"], torso=sc["torso_follow"])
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
        tr.key(t_follow, left=LEFT["butt"], left_lift=0.0)
        tr.key(t_end, right=RIGHT["release"], left=LEFT["knob"], bail=1.0, left_lift=0.0)
        tr.key(0.5 * (t_follow + t_end), left_lift=cs["lift"])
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
        tr.key(0.0, left=LEFT["knob"], right=RIGHT["release"], bail=1.0, theta=pick, load=0.0, drag=0.0, left_lift=0.0)
        tr.key(T["right"], right=RIGHT["seat"])
        if c["by"] == "hand":
            self.pose(tr, T["reach"], "reach_front")
            self.pose(tr, T["flip"], "reach_front")
            tr.key(T["reach"], left=LEFT["bail"], bail=1.0, left_lift=0.0)
            tr.key(0.5 * T["reach"], left_lift=c["lift"])
            tr.key(T["flip"], left=LEFT["bail"], bail=0.0)
            tr.key(T["knob"], left=LEFT["knob"], left_lift=0.0, theta=pick)
            tr.key(0.5 * (T["flip"] + T["knob"]), left_lift=c["lift"])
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
        self.pose(tr, T["on"], "reach_front")
        self.pose(tr, T["turned"], "reach_front")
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
        tr.key(T["grab"], left_free=fr["grab"], left_grab=0.0)
        tr.key(T["end"], left=LEFT["free"], left_free=fr["grab"], load=c["load_end"], left_grab=1.0)
        return tr, dict(length=T["end"], events=dict(grab=T["grab"]))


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


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("spec")
    ap.add_argument("out")
    ap.add_argument("--clips", default="")
    ap.add_argument("--regrip", action="store_true")
    ap.add_argument("--no-glb", action="store_true")
    a = ap.parse_args()
    spec = json.load(open(resolve(a.spec)))
    os.makedirs(a.out, exist_ok=True)
    b = Builder(spec, a.out, a.regrip)
    names = [n for n in (a.clips.split(",") if a.clips else spec["clips"].keys())]
    baked, metas, arr = {}, {}, {}
    for n in names:
        fr, meta, tr = bake(b, n)
        baked[n] = (fr, meta)
        metas[n] = meta
        for k, v in fr.items():
            arr[f"{n}|{k}"] = v
    np.savez_compressed(os.path.join(a.out, "frames.npz"), **arr)
    info = dict(id=spec["id"], fps=b.fps, skeleton=spec["skeleton"], rod=spec["rod"], reel=spec["reel"],
                gear_ratio=b.reel.ratio, conventions=spec["conventions"], clips=metas)
    json.dump(info, open(os.path.join(a.out, "clips.json"), "w"), indent=1, default=float)
    if not a.no_glb:
        write_glb(b, baked, os.path.join(a.out, spec["id"] + ".glb"))


if __name__ == "__main__":
    main()

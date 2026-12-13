"""Fast grip sweep (seconds per setting, no build): the right hand's frame on the handle from anim_grip.wrap for a grid
of palm roll x knuckle-line cross x wrap sign x lateral, and what a NEUTRAL wrist makes of it: the forearm's direction
in the rod frame (its angle off the rod's axis, down-tilt), the butt's distance from that forearm (anim_posture P3,
<= 8 cm) and the middle/ring gap over the reel's leg (K2, before the fingers close).
    python -I grip_sweep.py SPEC OUT.json"""
import json, os, sys, itertools
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import anim_core as ac, anim_grip as ag
from anim_build import resolve

spec = json.load(open(sys.argv[1], encoding="utf-8"))
rig = ac.Rig(resolve(spec["skeleton"]))
rod = ac.Rod(resolve(spec["rod"]["glb"]), resolve(spec["rod"].get("json", "")))
reel = ac.Reel(resolve(spec["reel"]["glb"]), spec["reel"].get("level", "L1"))
s = spec["grips"]["right_seat"]
reel_in_rod = reel.place_on(rod.points["ReelMount"])
stem_y = float(reel_in_rod[1, 3] + reel.foot[1])
r_seat = rod.grip_radius if (spec["grips"].get("from_rod") and rod.grip_radius) else 0.0115
ob = ag.rod_obstacles(rod, reel, reel_in_rod, 0.0)
Wr = rig.rest_world
ix = rig.index
Rl, Rh = Wr[ix["lowerarm_r"]][:3, :3], Wr[ix["hand_r"]][:3, :3]
f_h = Rh.T @ (Rl @ np.array([0.0, 1.0, 0.0]))           # the forearm (elbow -> wrist) in the hand's frame, wrist neutral
L2 = rig.len["lowerarm_r"]
root = np.asarray(rod.points["RodRoot"], float)
# the leg's extent along the rod (as anim_posture)
ys = [p[1] for p in (reel_in_rod[:3, :3] @ np.asarray(reel.foot_pts if hasattr(reel, "foot_pts") else [reel.foot]).T).T + reel_in_rod[:3, 3]] if False else None
res = []
hs = ag.HandSolver(rig, "r")
for roll, cross, ws, lat in itertools.product([0, 20, 40, 60, 80], [20, 30, 40, 50, 60, 70], [1.0, -1.0], [0.0, 0.01]):
    local = rig.pose()
    for f, a in s["pre_flex"].items():
        hs.set_flex(local, f, a)
    G = ag.wrap(hs, ob, local, stem_y, roll, cross, r_seat, stem_y=stem_y + s.get("stem_offset", 0.0),
                log=lambda *a: None, lateral=lat, wrap_sign=ws)
    # the wrist may bend within 0.85 of the QA's limits (wrist_deg flex, ext, radial, ulnar): the forearm's
    # direction searched over flexion (about the hand's X) and deviation (about its Z), both signs of deviation
    # reported (dev_sign), the one with the least P3 kept
    best = None
    lim = np.array(spec["qa"]["wrist_deg"], float) * 0.85
    for dsg in (1.0, -1.0):
        for a in np.radians(np.arange(-lim[1], lim[0] + 1, 5.0)):
            for b in np.radians(np.arange(-lim[3], lim[2] + 1, 5.0)) * dsg:
                fh = ac.rot([1.0, 0.0, 0.0], a) @ ac.rot([0.0, 0.0, 1.0], b) @ f_h
                fr_ = G[:3, :3] @ fh
                el_ = G[:3, 3] - L2 * fr_
                ab_ = G[:3, 3] - el_
                t_ = float(np.clip(np.dot(root - el_, ab_) / np.dot(ab_, ab_), 0.0, 1.0))
                d_ = float(np.linalg.norm(root - (el_ + t_ * ab_)))
                bend = (np.degrees(a) / (lim[0] if a > 0 else lim[1])) ** 2 + (np.degrees(abs(b)) / 30.0) ** 2
                if best is None or d_ + 0.01 * bend < best[0] + 0.01 * best[4]:
                    best = (d_, float(np.degrees(a)), float(np.degrees(b)), dsg, bend, fr_)
    fr = G[:3, :3] @ f_h                                # forearm direction in the rod frame
    wrist = G[:3, 3]
    elbow = wrist - L2 * fr
    ab = wrist - elbow
    t = float(np.clip(np.dot(root - elbow, ab) / np.dot(ab, ab), 0.0, 1.0))
    p3 = float(np.linalg.norm(root - (elbow + t * ab)))
    off = float(np.degrees(np.arccos(np.clip(fr[1], -1, 1))))      # off the rod's axis (towards the tip = +Y)
    jm = hs.joint(local, G, "middle_02_r"); jr = hs.joint(local, G, "ring_02_r")
    res.append(dict(roll=roll, cross=cross, wrap=ws, lateral=lat, p3_bent_cm=round(best[0] * 100, 1),
                    bend_flex_dev=[round(best[1]), round(best[2])], bent_forearm_rod=[round(float(v), 3) for v in best[5]],
                    p3_cm=round(p3 * 100, 1), forearm_off_deg=round(off, 1),
                    forearm_rod=[round(float(v), 3) for v in fr], elbow_rod=[round(float(v), 3) for v in elbow],
                    gap_mm=[round(float(jm[1] - stem_y) * 1000, 1), round(float(jr[1] - stem_y) * 1000, 1)]))
    print({k: res[-1][k] for k in ('roll','cross','wrap','lateral','p3_cm','p3_bent_cm','bend_flex_dev','forearm_off_deg','gap_mm')}, flush=True)
json.dump(res, open(sys.argv[2], "w"), indent=1)

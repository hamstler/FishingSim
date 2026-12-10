"""Project Precision, the angler V0.5: scene files for the control renders of the animation clips (numpy only).

    python -I tools/angler_factory/anim_preview.py specs/angler_anim_v05.json BUILD_DIR OUT_DIR
           [--clips a,b] [--step 2] [--sheet 8] [--closeup]

Reads BUILD_DIR/frames.npz and clips.json (anim_build.py) and writes OUT_DIR/<clip>.npz for anim_render.py:
the skinned angler (every mesh, textured), the rod (bent per frame: one rigid object per segment part) and the reel
(one rigid object per part, posed by crank, bail, drag and slip), the line from the roller through the guides to the
tip and on towards the water. Views: front and side (whole figure); --closeup adds the hands (left and below).
--step picks every n-th frame for the previews; --sheet n adds n evenly spaced frames (marked in frames_sheet).
--review: the review's views instead (side and three-quarter with the feet and the whole rod in frame, the reel
close from the front, from the side and from the angler's eyes); --span clip:a:b puts a clip's sheet frames
between a and b seconds (e.g. one crank turn of reel_loop in eight phases).
"""
import argparse
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import anim_core as ac  # noqa: E402
import anim_scene as sc  # noqa: E402
from anim_build import resolve  # noqa: E402

MESHES = ("Body", "Eyes", "Brows", "Lashes", "Hair", "Shirt", "Trousers", "Vest", "Boots", "Hat")


def scene_for(rig, rod, reel, reel_in_rod, fr, frames, tex_dir, res, closeup, line_to, review=False):
    S = sc.Scene(tex_dir=tex_dir, resolution=res)
    meshes = [m for m in rig.meshes if m["name"] in MESHES]
    for f in frames:
        local = list(fr["local"][f].astype(np.float64))
        W = rig.world(local)
        objs = {}
        for m in meshes:
            P, _ = rig.skin(W, m)
            objs[m["name"]] = (P, m["I"], "tex:" + m["name"], m["UV"])
        Mrod = fr["Mrod"][f]
        bend = fr["bend"][f]
        segs = rod.seg_frames(bend)
        rigid = {}
        for name, (V, F, seg) in rod.parts.items():
            fin = name.split("_", 1)[1] if "_" in name else name
            M = Mrod @ (segs[seg] if seg >= 0 else np.eye(4))
            rigid["rod_" + name] = (V, F, sc.ROD_FINISH.get(fin, "seat"), M)
        th, ba, dr, sl = (float(fr[k][f]) for k in ("theta", "bail", "drag", "slip"))
        pf = reel.part_frames(th, ba, dr, sl)
        for key, (V, F, grp) in reel.parts.items():
            k = key.split("_")[0]
            M = Mrod @ reel_in_rod @ (pf[k] if k in pf else pf[grp])
            fins = getattr(reel, "finish", None)
            mat = sc.family_finish(fins[key]) if fins else sc.REEL_FINISH.get(key, "gunmetal")
            rigid["reel_" + key] = (V, F, mat, M)
        # the line: roller -> guides -> tip -> towards the water (bail open: from the spool's lip, loosely)
        ex = (Mrod @ reel_in_rod @ np.r_[reel.line_exit(th, ba), 1.0])[:3]
        gp = rod.guide_points(bend)
        gw = gp @ Mrod[:3, :3].T + Mrod[:3, 3]
        tip = gw[-1]
        d = np.asarray(line_to, float) - tip
        end = tip + ac.unit(d) * min(3.0, np.linalg.norm(d))
        pts = np.vstack([ex[None], gw, end[None]])
        S.add_frame(str(f), objs, {"line": (pts, 0.0006)}, rigid)
    # views: aimed at the figure's middle / at the hands (the seat's mean position)
    seat = np.array([fr["Mrod"][f][:3, 3] + fr["Mrod"][f][:3, :3] @ rod.points["ReelMount"] for f in frames]).mean(0)
    mid = np.array([0.0, 1.05, 0.15])
    if review:
        # whole figure with its feet and the whole rod (to the tip, in every frame) in frame: the camera aimed at
        # the box round the feet, the head and the tip over the clip, as far back as a 30 mm lens needs
        pts, eyes = [], []
        for f in frames:
            Wf = rig.world(list(fr["local"][f].astype(np.float64)))
            for b in ("foot_l", "foot_r", "ball_l", "ball_r", "Head"):
                if b in rig.index:
                    pts.append(Wf[rig.index[b]][:3, 3])
            gp = rod.guide_points(fr["bend"][f])
            pts.append(fr["Mrod"][f][:3, :3] @ gp[-1] + fr["Mrod"][f][:3, 3])
            Hh = Wf[rig.index["Head"]]
            eyes.append(Hh[:3, 3] + Hh[:3, :3] @ np.array([0.0, 0.09, 0.08]))
        pts = np.array(pts)
        lo_, hi_ = pts.min(0), pts.max(0)
        lo_[1] = min(lo_[1], 0.0)
        c_ = 0.5 * (lo_ + hi_)
        r_ = 0.5 * np.linalg.norm(hi_ - lo_) + 0.15
        dist = r_ / np.tan(0.5 * 2.0 * np.arctan(18.0 / 30.0)) * 1.05
        # the angler's view: at the eyes' mean place, looking at the reel; the head itself is cut away by the
        # camera's near clip (the head moves round the fixed camera over the clip)
        eye_ = np.mean(eyes, 0)
        S.views += [{"name": "side", "eye": list(c_ + dist * ac.unit(np.array([1.0, 0.08, 0.0]))), "target": list(c_),
                     "lens": 30},
                    {"name": "three_q", "eye": list(c_ + dist * ac.unit(np.array([0.7, 0.15, 0.75]))),
                     "target": list(c_), "lens": 30},
                    {"name": "reel_front", "eye": list(seat + np.array([0.06, 0.08, 0.48])), "target": list(seat),
                     "lens": 45},
                    # from the angler's right and a little below: from his left the left forearm stands between the
                    # camera and the reel whenever the hand works the knob, the bail or the drag
                    {"name": "reel_side", "eye": list(seat + np.array([-0.42, -0.14, 0.12])), "target": list(seat),
                     "lens": 45},
                    {"name": "player", "eye": list(eye_), "target": list(seat), "lens": 35,
                     "clip_start": 0.2}]
        return S
    S.views += [{"name": "front", "eye": list(mid + np.array([0.9, 0.35, 3.6])), "target": list(mid), "lens": 40},
                {"name": "side", "eye": list(mid + np.array([3.7, 0.3, 0.3])), "target": list(mid), "lens": 40}]
    if closeup:
        S.views += [{"name": "hands_left", "eye": list(seat + np.array([0.55, 0.12, 0.25])), "target": list(seat),
                     "lens": 50},
                    {"name": "hands_below", "eye": list(seat + np.array([0.25, -0.45, 0.35])), "target": list(seat),
                     "lens": 50}]
    return S


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("spec")
    ap.add_argument("build")
    ap.add_argument("out")
    ap.add_argument("--clips", default="")
    ap.add_argument("--step", type=int, default=2)
    ap.add_argument("--sheet", type=int, default=8)
    ap.add_argument("--closeup", action="store_true")
    ap.add_argument("--res", default="540x540")
    ap.add_argument("--review", action="store_true")
    ap.add_argument("--span", action="append", default=[], help="clip:a:b (seconds) for the sheet frames")
    a = ap.parse_args()
    spec = json.load(open(resolve(a.spec)))
    info = json.load(open(os.path.join(a.build, "clips.json")))
    d = np.load(os.path.join(a.build, "frames.npz"))
    rig = ac.Rig(resolve(spec["skeleton"]))
    rod = ac.Rod(resolve(spec["rod"]["glb"]), resolve(spec["rod"].get("json", "")))
    reel = ac.Reel(resolve(spec["reel"]["glb"]), spec["reel"].get("level", "L1"))
    reel_in_rod = reel.place_on(rod.points["ReelMount"])
    tex_dir = os.path.join(os.path.dirname(resolve(spec["skeleton"])), "textures")
    os.makedirs(a.out, exist_ok=True)
    names = a.clips.split(",") if a.clips else list(info["clips"])
    plan = {}
    for name in names:
        fr = {k.split("|", 1)[1]: d[k] for k in d.files if k.startswith(name + "|")}
        n = len(fr["t"])
        pv = list(range(0, n, a.step))
        span = [x.split(":") for x in a.span if x.split(":")[0] == name]
        if span:
            i0, i1 = (int(np.argmin(np.abs(fr["t"] - float(v)))) for v in span[0][1:3])
            sh = sorted(set(int(round(x)) for x in np.linspace(i0, i1, a.sheet)))
        else:
            sh = sorted(set(int(round(x)) for x in np.linspace(0, n - 1, a.sheet)))
        frames = sorted(set(pv) | set(sh))
        S = scene_for(rig, rod, reel, reel_in_rod, fr, frames, tex_dir, a.res, a.closeup,
                      spec["poses"]["hold"]["look"], a.review)
        path = os.path.join(a.out, name + ".npz")
        S.save(path)
        plan[name] = dict(frames=frames, review=a.review, sheet=[frames.index(i) for i in sh], preview=[frames.index(i) for i in pv],
                          times=[float(fr["t"][i]) for i in frames], fps=info["fps"] / a.step)
        print(f"[preview] {name}: {len(frames)} frames -> {path} ({os.path.getsize(path) / 1e6:.0f} MB)")
    json.dump(plan, open(os.path.join(a.out, "plan.json"), "w"), indent=1)


if __name__ == "__main__":
    main()

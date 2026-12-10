"""Project Precision, the angler V0.5: scene files for the control renders of the animation clips (numpy only).

    python -I tools/angler_factory/anim_preview.py specs/angler_anim_v05.json BUILD_DIR OUT_DIR
           [--clips a,b] [--step 2] [--sheet 8] [--closeup]

Reads BUILD_DIR/frames.npz and clips.json (anim_build.py) and writes OUT_DIR/<clip>.npz for anim_render.py:
the skinned angler (every mesh, textured), the rod (bent per frame: one rigid object per segment part) and the reel
(one rigid object per part, posed by crank, bail, drag and slip), the line from the roller through the guides to the
tip and on towards the water. Views: front and side (whole figure); --closeup adds the hands (left and below).
--step picks every n-th frame for the previews; --sheet n adds n evenly spaced frames (marked in frames_sheet).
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


def scene_for(rig, rod, reel, reel_in_rod, fr, frames, tex_dir, res, closeup, line_to):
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
            rigid["reel_" + key] = (V, F, sc.REEL_FINISH.get(key, "gunmetal"), M)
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
        sh = sorted(set(int(round(x)) for x in np.linspace(0, n - 1, a.sheet)))
        frames = sorted(set(pv) | set(sh))
        S = scene_for(rig, rod, reel, reel_in_rod, fr, frames, tex_dir, a.res, a.closeup,
                      spec["poses"]["hold"]["look"])
        path = os.path.join(a.out, name + ".npz")
        S.save(path)
        plan[name] = dict(frames=frames, sheet=[frames.index(i) for i in sh], preview=[frames.index(i) for i in pv],
                          times=[float(fr["t"][i]) for i in frames], fps=info["fps"] / a.step)
        print(f"[preview] {name}: {len(frames)} frames -> {path} ({os.path.getsize(path) / 1e6:.0f} MB)")
    json.dump(plan, open(os.path.join(a.out, "plan.json"), "w"), indent=1)


if __name__ == "__main__":
    main()

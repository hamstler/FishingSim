"""Mechanical QA of a catalogue reel on the exact B-rep (build_family.py output): interference at rest and in motion.

    python -I cad/family_qa.py PARTS_DIR OUT.json [--spec SPEC]

1. Rest: every pair of parts: common volume (> 0.05 mm^3 = collision, else 'contact' when closer than 0.02 mm).
2. Motion: each moving group is swept the way the reel works and compared with every part outside it:
   crank (HandlePivot) a full turn about X; spool of a baitcaster / centrepin a full turn about X (with the handles);
   a spinning reel's spool over the oscillation stroke along +Y; rotor + bail a full turn about Y; level-wind guide
   across its travel; rear free-spool knob about Y; free-spool lever and thumb bar through their throw.
Reports the worst overlap and the smallest clearance per moving group. (The V0.4 benchmark has its own, finer
cad/interference.py; this one is generic for every family.)"""
import argparse
import glob
import json
import math
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from build123d import Axis, Location, Vector  # noqa: E402

from cad.game_reel import read_brep  # noqa: E402
from cad.reel_common import common_volume, min_distance  # noqa: E402
from cad.family_game import MERGE  # noqa: E402

TOL_V = 0.05
Vector.tt = property(lambda v: (v.X, v.Y, v.Z))


def moved(shape, rot=None, shift=None):
    s = shape
    if rot is not None:
        p, ax, deg = rot
        s = s.rotate(Axis(Vector(*p), Vector(*ax)), deg)
    if shift is not None:
        s = s.moved(Location(tuple(shift)))
    return s


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("parts")
    ap.add_argument("out")
    ap.add_argument("--spec")
    a = ap.parse_args()
    meta = json.load(open(os.path.join(a.parts, "parts.json"), encoding="utf-8"))
    spec = json.load(open(a.spec, encoding="utf-8")) if a.spec else {}
    pts = meta["_points"]
    shapes = {os.path.basename(f)[:-5]: read_brep(f) for f in glob.glob(os.path.join(a.parts, "*.brep"))}
    names = sorted(shapes)
    piv = {n: MERGE.get(meta[n]["pivot"], meta[n]["pivot"]) for n in names}
    t0 = time.time()
    rest = []
    for i, x in enumerate(names):
        for y in names[i + 1:]:
            bx, by = shapes[x].bounding_box(), shapes[y].bounding_box()
            if any(bx.max.tt[k] < by.min.tt[k] - 0.5 or by.max.tt[k] < bx.min.tt[k] - 0.5
                   for k in range(3)):
                continue
            v = common_volume(shapes[x], shapes[y])
            d = min_distance(shapes[x], shapes[y]) if v <= TOL_V else 0.0
            if v > TOL_V or d < 0.02:
                rest.append({"a": x, "b": y, "overlap_mm3": round(v, 3), "clearance_mm": round(d, 3),
                             "kind": "collision" if v > TOL_V else "contact"})
    gen = spec.get("generator", "")
    spinning = gen == "reel_spin_family"
    motions = []
    if "HandlePivot" in pts:
        motions.append(("HandlePivot", "crank turn", [dict(rot=(pts["HandlePivot"], (1, 0, 0), a))
                                                       for a in range(30, 360, 30)]))
    if spinning:
        st = meta["_meta"]["real"].get("stroke_mm") or spec.get("derive", {}).get("stroke_mm")
        stroke = (st if st else 15.0 * meta["_meta"]["scale"])
        motions.append(("SpoolPivot", "oscillation %.1f mm" % stroke,
                        [dict(shift=(0, stroke * k / 4, 0)) for k in range(1, 5)]))
        motions.append((("RotorPivot", "BailPivot"), "rotor turn",
                        [dict(rot=((0, 0, 0), (0, 1, 0), a)) for a in range(30, 360, 30)]))
    elif "SpoolPivot" in pts:
        motions.append(("SpoolPivot", "spool turn", [dict(rot=(pts["SpoolPivot"], (1, 0, 0), a))
                                                     for a in range(20, 360, 20)]))
    if "LineGuidePivot" in pts:
        tr = pts.get("LevelWindTravel", 10.0) / 2
        motions.append(("LineGuidePivot", "level wind travel", [dict(shift=(s, 0, 0)) for s in
                                                                 (-tr, -tr / 2, tr / 2, tr)]))
    if "RearKnobPivot" in pts:
        motions.append(("RearKnobPivot", "rear knob turn", [dict(rot=(pts["RearKnobPivot"], (0, 1, 0), a))
                                                            for a in (60, 120, 180, 240, 300)]))
    if "LeverPivot" in pts:
        motions.append(("LeverPivot", "free-spool lever throw", [dict(rot=(pts["LeverPivot"], (1, 0, 0), a))
                                                                 for a in (-20, -10, 10, 20)]))
    if "ThumbBarPivot" in pts:
        motions.append(("ThumbBarPivot", "thumb bar press", [dict(rot=(pts["ThumbBarPivot"], (1, 0, 0), a))
                                                             for a in (-4, -8)]))
    if "StarPivot" in pts:
        motions.append(("StarPivot", "star turn", [dict(rot=(pts["StarPivot"], (1, 0, 0), a))
                                                   for a in (18, 36, 54)]))
    mres = []
    checks = 0
    for group, label, poses in motions:
        gset = set(group) if isinstance(group, tuple) else {group}
        mov = [n for n in names if piv[n] in gset]
        fixed = [n for n in names if n not in mov]
        worst, clear, hits = 0.0, 1e9, []
        for pose in poses:
            for m in mov:
                sm = moved(shapes[m], pose.get("rot"), pose.get("shift"))
                bm = sm.bounding_box()
                for f in fixed:
                    bf = shapes[f].bounding_box()
                    if any(bm.max.tt[k] < bf.min.tt[k] - 3 or bf.max.tt[k] < bm.min.tt[k] - 3
                           for k in range(3)):
                        continue
                    checks += 1
                    v = common_volume(sm, shapes[f])
                    if v > TOL_V:
                        worst = max(worst, v)
                        hits.append({"moving": m, "fixed": f, "pose": {k: list(map(float, v_)) if k == "shift" else
                                     [list(map(float, v_[0])), list(map(float, v_[1])), v_[2]]
                                     for k, v_ in pose.items()}, "overlap_mm3": round(v, 3)})
                    else:
                        clear = min(clear, min_distance(sm, shapes[f]))
        mres.append({"group": list(gset), "motion": label, "parts": mov, "poses": len(poses),
                     "collisions": len(hits), "worst_overlap_mm3": round(worst, 3),
                     "min_clearance_mm": round(clear, 3) if clear < 1e9 else None, "hits": hits[:12]})
        print("[qa] %-24s %-26s collisions %d, worst %.2f mm3, min clearance %s" % (
            "+".join(sorted(gset)), label, len(hits), worst, round(clear, 3) if clear < 1e9 else "-"), flush=True)
    res = {"parts": names, "rest": rest, "motion": mres, "checks": checks, "seconds": round(time.time() - t0, 1),
           "rest_collisions": sum(1 for r in rest if r["kind"] == "collision"),
           "motion_collisions": sum(m["collisions"] for m in mres)}
    json.dump(res, open(a.out, "w", encoding="utf-8"), indent=1)
    for r in rest:
        print("[qa] rest %-14s %-14s %s %.3f mm3 / %.3f mm" % (r["a"], r["b"], r["kind"], r["overlap_mm3"],
                                                               r["clearance_mm"]))
    print("[qa] %d rest collisions, %d motion collisions, %d checks, %.0f s" % (
        res["rest_collisions"], res["motion_collisions"], checks, res["seconds"]))


if __name__ == "__main__":
    main()

"""The angler's posture in the clips: sagittal lean of the lower back, the upper back and the neck.

    python -I tools/angler_factory/posture.py SPEC BUILD_DIR [--clips a,b] [--json OUT.json]

Each segment's angle is measured in the side view between two joints' world positions, atan2(dz, dy) in degrees,
+ = forward (the angler faces +Z): pelvis -> spine_03 (the lower back), spine_03 -> neck_01 (the upper back and
the shoulders), neck_01 -> Head (the neck). Prints per clip the median and the extremes of each segment and the
rest pose's angles; check() judges a pose by spec.posture.targets.
"""
import argparse
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import anim_core as ac  # noqa: E402

SEGMENTS = (("back", "pelvis", "spine_03"), ("upper", "spine_03", "neck_01"), ("neck", "neck_01", "Head"))
DEFAULT_TARGETS = {"back_deg": [-3, 5], "upper_max_deg": 10, "neck_max_deg": 12}


def angles(rig, W):
    """{segment: degrees forward} for one pose's world matrices."""
    out = {}
    for name, a, b in SEGMENTS:
        d = W[rig.index[b]][:3, 3] - W[rig.index[a]][:3, 3]
        out[name] = float(np.degrees(np.arctan2(d[2], d[1])))
    return out


def check(ang, tg):
    """Violations of the targets (degrees past each limit; empty = within, 0.05 deg tolerance)."""
    bad = {}
    lo, hi = tg.get("back_deg", [-90, 90])
    if ang["back"] < lo - 0.05 or ang["back"] > hi + 0.05:
        bad["back"] = round(ang["back"] - (lo if ang["back"] < lo else hi), 2)
    for k in ("upper", "neck"):
        m = tg.get(f"{k}_max_deg")
        if m is not None and ang[k] > m + 0.05:
            bad[k] = round(ang[k] - m, 2)
    return bad


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("spec")
    ap.add_argument("build")
    ap.add_argument("--clips", default="")
    ap.add_argument("--json", default="")
    a = ap.parse_args()
    root = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
    spec = json.load(open(a.spec if os.path.isabs(a.spec) else os.path.join(root, a.spec), encoding="utf-8"))
    rig = ac.Rig(spec["skeleton"])
    tg = spec.get("posture", {}).get("targets", DEFAULT_TARGETS)
    d = np.load(os.path.join(a.build, "frames.npz"))
    clips = list(json.load(open(os.path.join(a.build, "clips.json")))["clips"])
    if a.clips:
        clips = [c for c in clips if c in a.clips.split(",")]
    res = {"rest": angles(rig, rig.world(rig.rest)), "targets": tg, "clips": {}}
    print("rest: " + "  ".join(f"{k} {v:+.1f}" for k, v in res["rest"].items()))
    print(f"{'clip':20s} {'back med/min/max':>19s} {'upper med/max':>14s} {'neck med/max':>13s}  frames off")
    for c in clips:
        loc = d[f"{c}|local"]
        tg_c = {**tg, **(spec.get("posture", {}).get("clips", {}).get(c) or {})}
        A = {k: [] for k, _, _ in SEGMENTS}
        off = 0
        for f in range(len(loc)):
            g = angles(rig, rig.world([np.asarray(m, float) for m in loc[f]]))
            for k in A:
                A[k].append(g[k])
            off += bool(check(g, tg_c))
        A = {k: np.array(v) for k, v in A.items()}
        r = {"back": [float(np.median(A["back"])), float(A["back"].min()), float(A["back"].max())],
             "upper": [float(np.median(A["upper"])), float(A["upper"].max())],
             "neck": [float(np.median(A["neck"])), float(A["neck"].max())],
             "frames": int(len(loc)), "off_target": int(off)}
        res["clips"][c] = r
        print(f"{c:20s} {r['back'][0]:+6.1f}/{r['back'][1]:+5.1f}/{r['back'][2]:+5.1f}  "
              f"{r['upper'][0]:+6.1f}/{r['upper'][1]:+5.1f}  {r['neck'][0]:+6.1f}/{r['neck'][1]:+5.1f}  {off}/{len(loc)}")
    if a.json:
        json.dump(res, open(a.json, "w"), indent=1)


if __name__ == "__main__":
    main()

"""Grip points of the second build session's reels (spincast, underspin, ice reels): cad/reel_grip.py (unchanged, the
shared names and format) extended by this session's families:

    python -I cad/closed_grip.py PARTS_DIR GAME.glb
    python -I cad/closed_grip.py --all FAMILY_DIR [--only ID...]      (report in FAMILY_DIR/renders/grip/)

Importing this module extends reel_grip in place, so cad/closed_game.py (family_game.py, which calls reel_grip.apply
after every GLB) writes the same points. What it adds to reel_grip.compute:
    ice_straight (R091, a drum turned by a handle on its flange): measured like a centrepin (KnobPivot/KnobGrip on
                 the handle, HandlePivot on the spool's axis, RimGripPoint on the front flange's rim, foot side),
                 grip category "ice";
    ThumbButtonPivot  spincast: the middle of the thumb button's back face (-Y: the thumb pushes it forwards along
                 ButtonAxis), on the button's own axis; node under Button;
    TriggerGripPoint  underspin and ice free-fall trigger (W): the pad at the lever's tip, where the finger pulls it;
                 node under Trigger;
    grip.variant  underspin | inline (ice, geared crank) | spinning (ice mini spinning) | straight (ice drum).
QA as reel_grip (gate 0.5 mm): ThumbButtonPivot on the button's face (and that face looks back: 0.3 mm behind is
outside, in front inside) and within the gate of the button's own turning axis; TriggerGripPoint on the trigger's
surface."""
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from cad import reel_grip as RG  # noqa: E402

EXTRA = ("ThumbButtonPivot", "TriggerGripPoint")
VARIANT = {"underspin": "underspin", "ice_inline": "inline", "ice_spinning": "spinning", "ice_straight": "straight"}
_base_compute = getattr(RG, "_closed_base_compute", RG.compute)
RG._closed_base_compute = _base_compute


def compute(parts_dir, game):
    spec_cat = (game.get("category") or "").lower()
    if spec_cat == "ice_straight":
        out, parent, grip, qa, dims = _base_compute(parts_dir, dict(game, category="centerpin"))
        grip["category"] = "ice"
    else:
        out, parent, grip, qa, dims = _base_compute(parts_dir, game)
    if spec_cat in VARIANT:
        grip["variant"] = VARIANT[spec_cat]
    pts = json.load(open(os.path.join(parts_dir, "parts.json"), encoding="utf-8"))["_points"]
    part_group = {p: g for g, gg in game["groups"].items() for p in gg["parts"]}
    if "Button" in part_group and "ButtonPivot" in pts:
        b = RG.read_brep(os.path.join(parts_dir, "Button.brep"))
        a = np.array(pts["ButtonAxis"], float)
        a /= np.linalg.norm(a)
        lines = RG.circle_lines(b, a)
        q = lines[0][0] if lines else np.array(pts["ButtonPivot"], float)
        q = q - (q @ a) * a                        # the axis line: q + t a
        V = RG.verts(b)
        near = V[np.linalg.norm((V - q) - np.outer((V - q) @ a, a), axis=1) < 1.0]
        _, p = RG.surface_point(b, q + float((near @ a).min()) * a)
        out["ThumbButtonPivot"] = p
        parent["ThumbButtonPivot"] = part_group["Button"]
        qa.append(dict(point="ThumbButtonPivot", part="Button", test="surface",
                       dev_mm=round(RG.surface_point(b, p)[0], 4)))
        d, n = RG.off_axis(p, lines, a)
        qa.append(dict(point="ThumbButtonPivot", part="Button", test="axis", dev_mm=round(d, 4), axis_refs=n))
        ok = RG.facing(b, p, -a)
        qa.append(dict(point="ThumbButtonPivot", part="Button", test="back_face", dev_mm=0.0 if ok else RG.GATE + 1,
                       note="0.3 mm behind (-ButtonAxis) is outside the button, 0.3 mm in front inside"))
    if "Trigger" in part_group and "TriggerPivot" in pts:
        tr = RG.read_brep(os.path.join(parts_dir, "Trigger.brep"))
        T = np.array(pts["TriggerPivot"], float)
        a = np.array(pts["TriggerAxis"], float)
        a /= np.linalg.norm(a)
        V = RG.verts(tr)
        r = np.linalg.norm((V - T) - np.outer((V - T) @ a, a), axis=1)
        _, p = RG.surface_point(tr, V[r > r.max() - 4.0].mean(axis=0))
        out["TriggerGripPoint"] = p
        parent["TriggerGripPoint"] = part_group["Trigger"]
        qa.append(dict(point="TriggerGripPoint", part="Trigger", test="surface",
                       dev_mm=round(RG.surface_point(tr, p)[0], 4)))
    for g in qa:
        g["ok"] = bool(g["dev_mm"] <= RG.GATE and g.get("axis_refs", 1) >= 1)
    return out, parent, grip, qa, dims


RG.compute = compute
RG.GRIP_NODES = tuple(RG.GRIP_NODES) + tuple(n for n in EXTRA if n not in RG.GRIP_NODES)

if __name__ == "__main__":
    RG.main()

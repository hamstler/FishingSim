"""Game asset of a catalogue reel: one GLB with the moving groups and three levels of detail, plus its json.

    python -I cad/family_game.py PARTS_DIR OUT.glb [--spec SPEC] [--lod "0.05,0.3;0.2,0.6;0.5,1.0"]

The same method and file layout as cad/game_reel.py (the V0.5 benchmark's exporter, reused here, not changed): every
part is tessellated again from its exact .brep at each level (chord mm, angle rad), parts of one moving group and one
finish are joined, the group node stands at its pivot. The groups come from the parts' pivots (parts.json), so every
family works: spinning (Body, Spool, Rotor, Bail, Crank, + RearKnob and Lever on a free-spool reel), baitcasters
(Body, Spool, LineGuide, ThumbBar, Star, Crank), centrepin (Body, Spool). The finishes come from the spec's palette
(each distinct finish is one material: its kind, colour and roughness go to the json for the game's material set).
If level 0 is over the spec's hero budget, the level's chord tolerance is raised until it fits (reported)."""
import argparse
import glob
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from cad.game_reel import Glb, mesh_at, read_brep  # noqa: E402

MERGE = {"KnobPivot": "HandlePivot", "DragPivot": "SpoolPivot", "BrakeDialPivot": "ReelRoot",
         "CastControlPivot": "ReelRoot", "CheckButtonPivot": "ReelRoot", "RollerPivot": "BailPivot"}
GROUP_NAME = {"ReelRoot": "Body", "SpoolPivot": "Spool", "RotorPivot": "Rotor", "BailPivot": "Bail",
              "HandlePivot": "Crank", "LeverPivot": "Lever", "RearKnobPivot": "RearKnob",
              "LineGuidePivot": "LineGuide", "ThumbBarPivot": "ThumbBar", "StarPivot": "Star"}
FAR_MIN = 4.5


def finish_key(f):
    if not f:
        return "default"
    c = "".join("%02x" % int(max(0, min(1, v)) * 255) for v in f["colour"])
    return "%s_%s" % (f["kind"], c)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("parts")
    ap.add_argument("out")
    ap.add_argument("--spec")
    ap.add_argument("--lod", default="0.05,0.3;0.2,0.6;0.5,1.0")
    a = ap.parse_args()
    levels = [list(float(v) for v in s.split(",")) for s in a.lod.split(";")]
    meta = json.load(open(os.path.join(a.parts, "parts.json"), encoding="utf-8"))
    spec = json.load(open(a.spec, encoding="utf-8")) if a.spec else {}
    budgets = spec.get("budgets", {})
    pts = meta["_points"]
    shapes = {os.path.basename(f)[:-5]: read_brep(f) for f in glob.glob(os.path.join(a.parts, "*.brep"))}
    groups = {}
    for name, m in meta.items():
        if name.startswith("_") or name not in shapes:
            continue
        piv = MERGE.get(m["pivot"], m["pivot"])
        groups.setdefault(piv, []).append(name)
    finishes = {}
    for name, m in meta.items():
        if not name.startswith("_"):
            finishes[name] = finish_key(m.get("finish"))

    def level_tris(lvl, tol, ang):
        total = 0
        out = {}
        for piv, parts in groups.items():
            p0 = np.array(pts[piv], float)
            by = {}
            for part in parts:
                s = shapes[part]
                bb = s.bounding_box()
                if lvl == len(levels) - 1 and max(bb.size.X, bb.size.Y, bb.size.Z) < FAR_MIN:
                    continue
                V, T, N = mesh_at(s, tol, ang)
                by.setdefault(finishes[part], []).append((V - p0, T, N))
                total += len(T)
            out[piv] = by
        return total, out

    budget_key = ["hero", "lod1", "lod2"]
    g = Glb()
    kids_by_group = {p: [] for p in groups}
    report, used = {}, []
    for lvl, (tol, ang) in enumerate(levels):
        cap = budgets.get(budget_key[lvl]) if lvl < len(budget_key) else None
        total, out = level_tris(lvl, tol, ang)
        tries = 0
        while isinstance(cap, int) and total > cap and tries < 6:
            tol *= 1.6
            ang = min(1.2, ang * 1.25)
            total, out = level_tris(lvl, tol, ang)
            tries += 1
        used.append({"chord_mm": round(tol, 4), "angle_rad": round(ang, 3), "triangles": total,
                     "budget": cap, "within_budget": (total <= cap) if isinstance(cap, int) else None,
                     "coarsened": tries})
        for piv, by in out.items():
            for fin, items in by.items():
                Vs, Ts, Ns, base = [], [], [], 0
                for V, T, N in items:
                    Vs.append(V)
                    Ts.append(T + base)
                    Ns.append(N)
                    base += len(V)
                V, T, N = np.concatenate(Vs), np.concatenate(Ts), np.concatenate(Ns)
                nm = "%s_%s_L%d" % (GROUP_NAME.get(piv, piv), fin, lvl)
                kids_by_group[piv].append(g.mesh(nm, V, T, N))
                report.setdefault("L%d" % lvl, {})[nm] = int(len(T))
    roots = [g.group(GROUP_NAME.get(piv, piv), kids, pts[piv]) for piv, kids in kids_by_group.items()]
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    g.write(a.out, roots)
    m = 0.001
    mats = {}
    for name, mm in meta.items():
        if not name.startswith("_") and mm.get("finish"):
            mats[finishes[name]] = mm["finish"]
    info = {
        "generator": "cad/family_game.py", "id": meta["_meta"]["id"], "category": spec.get("category"),
        "frame": "generator (m): spinning: +Y spool axis forwards; baitcaster/centrepin: spool axis X, line out +Y; "
                 "+Z towards the foot; crank / handles on -X",
        "groups": {GROUP_NAME.get(p, p): {"pivot": [v * m for v in pts[p]], "parts": parts} for p, parts in groups.items()},
        "points": {k: ([v * m for v in vv] if isinstance(vv, list) and len(vv) == 3 and "Axis" not in k else vv)
                   for k, vv in pts.items()},
        "winding": meta.get("_winding"), "materials": mats, "levels": used,
        "real": spec.get("real"), "overall_mm": meta["_meta"]["overall_mm"],
        "triangles": {k: sum(v.values()) for k, v in report.items()},
    }
    json.dump(info, open(os.path.splitext(a.out)[0] + ".json", "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    for u in used:
        print("[family_game] level %s" % u)
    # the angler's grip points (KnobPivot, ThumbRest, RimGripPoint, ...) into the json and as empty GLB nodes;
    # a failure leaves the GLB without them and the batch report fails the model on it
    try:
        from cad.reel_grip import apply as grip_apply
        gr = grip_apply(a.parts, a.out)["grip"]
        print("[family_game] grip %s" % json.dumps(gr))
    except Exception as e:  # noqa: BLE001
        print("[family_game] grip points FAILED: %r" % (e,))
    print("[family_game] %s %.1f MB" % (a.out, os.path.getsize(a.out) / 1e6))


if __name__ == "__main__":
    main()

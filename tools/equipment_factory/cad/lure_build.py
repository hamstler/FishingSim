"""Builds a spinning lure from its spec: one GLB (pivot tree, meshes in mm -> m, named materials, points as empty
nodes) and a manifest JSON (nodes, triangles, joints, bones, points, mass check, notes).

    X:/Gra/FishingSim/build/venv/Scripts/python.exe -I tools/equipment_factory/cad/lure_build.py SPEC [SPEC...] --out DIR

The GLB is the master's geometry with material factors only; efactory/lure_blender.py turns it into the shaded
master (Cycles materials, armature for soft tails), renders it and exports the game GLB."""
import json
import os
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from cad.lure_families import BUILDERS  # noqa: E402
from cad.lure_mesh import write_glb  # noqa: E402

GENERATOR_VERSION = "0.7.0"

# factor colours of the material keys (the Blender materials of the same name carry the real look)
BASE_MATS = {
    "body_paint": dict(color=(0.6, 0.6, 0.55, 1), roughness=0.15),
    "lead_body": dict(color=(0.6, 0.6, 0.55, 1), roughness=0.15),
    "lead_plate": dict(color=(0.6, 0.6, 0.55, 1), roughness=0.15),
    "skirt": dict(color=(0.8, 0.8, 0.8, 1), roughness=0.4),
    "soft_hollow": dict(color=(0.5, 0.6, 0.3, 1), roughness=0.4),
    "lip_clear": dict(color=(0.92, 0.95, 0.97, 0.3), roughness=0.05),
    "eye_iris": dict(color=(0.85, 0.7, 0.2, 1), metallic=1.0, roughness=0.2),
    "eye_pupil": dict(color=(0.01, 0.01, 0.01, 1), roughness=0.3),
    "eye_dome": dict(color=(1, 1, 1, 0.1), roughness=0.02),
    "hook_black_nickel": dict(color=(0.16, 0.16, 0.17, 1), metallic=1.0, roughness=0.28),
    "hook_bronze": dict(color=(0.42, 0.3, 0.16, 1), metallic=1.0, roughness=0.32),
    "hook_red": dict(color=(0.6, 0.05, 0.04, 1), metallic=0.6, roughness=0.3),
    "steel_ring": dict(color=(0.75, 0.76, 0.78, 1), metallic=1.0, roughness=0.18),
    "steel_wire": dict(color=(0.78, 0.79, 0.81, 1), metallic=1.0, roughness=0.14),
    "brass_polished": dict(color=(0.9, 0.7, 0.36, 1), metallic=1.0, roughness=0.12),
    "brass_swivel": dict(color=(0.75, 0.6, 0.3, 1), metallic=1.0, roughness=0.25),
    "nickel_polished": dict(color=(0.85, 0.86, 0.88, 1), metallic=1.0, roughness=0.06),
    "spoon_paint": dict(color=(0.5, 0.6, 0.2, 1), roughness=0.2),
    "spoon_metal": dict(color=(0.88, 0.89, 0.9, 1), metallic=1.0, roughness=0.08),
    "blade_face": dict(color=(0.88, 0.89, 0.9, 1), metallic=1.0, roughness=0.06),
    "blade_back": dict(color=(0.88, 0.89, 0.9, 1), metallic=1.0, roughness=0.1),
    "soft_plastic": dict(color=(0.9, 0.9, 0.86, 1), roughness=0.45),
    "soft_tail": dict(color=(0.6, 0.55, 0.4, 1), roughness=0.45),
    "lead_paint": dict(color=(0.7, 0.08, 0.06, 1), roughness=0.2),
    "lead_eye": dict(color=(0.95, 0.85, 0.15, 1), roughness=0.25),
    "bead_red": dict(color=(0.7, 0.04, 0.03, 1), roughness=0.15),
    "leader_coated": dict(color=(0.07, 0.065, 0.06, 1), metallic=0.3, roughness=0.25),
    "crimp_black": dict(color=(0.08, 0.08, 0.085, 1), metallic=1.0, roughness=0.35),
}


def build(spec_path, out):
    spec = json.load(open(spec_path, encoding="utf-8"))
    t0 = time.time()
    asm = BUILDERS[spec["family"]](spec)
    used = sorted({m.mat for nd in asm.nodes for m in nd["meshes"]})
    mats = {k: BASE_MATS.get(k, dict(color=(0.5, 0.5, 0.5, 1))) for k in used}
    root_R = np.eye(3)
    nodes = []
    for nd in asm.nodes:
        nodes.append(dict(name=nd["name"], parent=nd["parent"], t=nd["t"], R=nd["R"], meshes=nd["meshes"],
                          extras=nd["extras"]))
    pts = {}
    for k, i in asm.points.items():
        R, t = asm.world(i)
        pts[k] = [round(float(v), 4) for v in t]
    mass, rows = asm.mass(hollow_mats=tuple(spec.get("hollow_mats", ())))
    extras = {"lure_id": spec["id"], "generator_version": GENERATOR_VERSION, "family": spec["family"],
              "shape": spec.get("shape"), "finish": spec.get("finish", {}), "bones": asm.bones,
              "points_mm": pts, "joints": asm.joints}
    os.makedirs(out, exist_ok=True)
    glb = os.path.join(out, spec["id"] + ".glb")
    write_glb(glb, nodes, mats, extras)
    lo = np.min([m.V.min(0) for nd in asm.nodes for m in nd["meshes"]], axis=0)
    node_rows = []
    for i, nd in enumerate(asm.nodes):
        R, t = asm.world(i)
        node_rows.append({"name": nd["name"], "parent": asm.nodes[nd["parent"]]["name"] if nd["parent"] is not None
                          else None, "pivot_mm": [round(float(v), 4) for v in t],
                          "triangles": sum(m.tris for m in nd["meshes"]),
                          "materials": sorted({m.mat for m in nd["meshes"]}), **nd["extras"]})
    # overall bounds in the root frame
    allp = []
    for i, nd in enumerate(asm.nodes):
        R, t = asm.world(i)
        for m in nd["meshes"]:
            allp.append(m.V @ R.T + t)
    allp = np.vstack(allp)
    man = {"id": spec["id"], "family": spec["family"], "shape": spec.get("shape"), "display": spec.get("display"),
           "game_item": spec.get("game_item"), "generator_version": GENERATOR_VERSION,
           "triangles": asm.triangles(), "bbox_mm": [allp.min(0).round(3).tolist(), allp.max(0).round(3).tolist()],
           "size_mm": (allp.max(0) - allp.min(0)).round(2).tolist(),
           "mass_check": {"estimate_g": round(mass, 2), "by_material_g": {k: round(v, 3) for k, v in rows.items()},
                          "game_weight_g": spec.get("weight_g"),
                          "left_out": list(spec.get("hollow_mats", ())),
                          "note": spec.get("mass_note", "")},
           "points_mm": pts, "joints": asm.joints, "bones": asm.bones, "nodes": node_rows, "notes": asm.notes,
           "build_s": round(time.time() - t0, 2)}
    json.dump(man, open(os.path.join(out, spec["id"] + ".json"), "w", encoding="utf-8"), indent=1,
              ensure_ascii=False)
    print("[lure] %-28s %7d tris  %s mm  mass %.2f g (game %s g)  %.1f s" % (
        spec["id"], asm.triangles(), man["size_mm"], mass, spec.get("weight_g"), time.time() - t0))
    for n in asm.notes:
        print("[lure]   " + n)
    return man


def main():
    a = sys.argv[1:]
    out = a[a.index("--out") + 1] if "--out" in a else "X:/Gra/equipment-factory-builds/lures"
    specs = [x for i, x in enumerate(a) if not x.startswith("--") and (i == 0 or a[i - 1] != "--out")]
    for s in specs:
        build(s, out)


if __name__ == "__main__":
    main()

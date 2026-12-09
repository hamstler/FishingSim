"""Builds a rod's B-rep parts and writes:

    OUT/parts/<Part>.glb   master tessellation, one mesh per part, the RodRig frame in metres (clay renders)
    OUT/parts/parts.json   per part: material class, section, validity, volume, bbox, triangles
    OUT/<id>.glb           the game model: Rod > Handle (meshes by material), Seg0..Seg9 (each at its joint, meshes in
                           the section's own frame), mount points as empties (RodRoot, ReelMount, GripPoint,
                           RodBendReference, LineGuidePoint<i> and RodTip under their sections)
    OUT/<id>_lod1..3.glb   the same tree, coarser tessellation and small parts left out (spec "lods")
    OUT/<id>.json          mounts (rig metres, and section-local for the guides), sections, guides, line path check,
                           triangle counts, build log

    X:/Gra/FishingSim/build/venv/Scripts/python.exe -I tools/equipment_factory/cad/rod_build.py SPEC OUT [--no-game]
"""
import fnmatch
import json
import math
import os
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from cad.glb import tessellate as _tess  # noqa: E402
from cad.rod_glb import write_assembly, write_part  # noqa: E402
from cad.rod_spin import SpinningRod  # noqa: E402

# Placeholder factors until the material stage (named so the game and the bake can find them).
MATERIALS = {
    "blank": {"baseColorFactor": [0.025, 0.026, 0.03, 1], "metallicFactor": 0.0, "roughnessFactor": 0.22},
    "cork": {"baseColorFactor": [0.55, 0.4, 0.24, 1], "metallicFactor": 0.0, "roughnessFactor": 0.8},
    "eva": {"baseColorFactor": [0.04, 0.04, 0.045, 1], "metallicFactor": 0.0, "roughnessFactor": 0.75},
    "rubber": {"baseColorFactor": [0.03, 0.03, 0.03, 1], "metallicFactor": 0.0, "roughnessFactor": 0.7},
    "seat": {"baseColorFactor": [0.04, 0.042, 0.045, 1], "metallicFactor": 0.0, "roughnessFactor": 0.42},
    "metal_alu": {"baseColorFactor": [0.28, 0.29, 0.3, 1], "metallicFactor": 1.0, "roughnessFactor": 0.32},
    "metal_frame": {"baseColorFactor": [0.32, 0.33, 0.35, 1], "metallicFactor": 1.0, "roughnessFactor": 0.22},
    "ceramic": {"baseColorFactor": [0.06, 0.06, 0.065, 1], "metallicFactor": 0.0, "roughnessFactor": 0.12},
    "thread": {"baseColorFactor": [0.03, 0.03, 0.032, 1], "metallicFactor": 0.0, "roughnessFactor": 0.18},
    "thread_trim": {"baseColorFactor": [0.55, 0.45, 0.22, 1], "metallicFactor": 0.0, "roughnessFactor": 0.18},
    "epoxy": {"baseColorFactor": [0.03, 0.03, 0.032, 1], "metallicFactor": 0.0, "roughnessFactor": 0.1},
}


def tessellate(solid, tol, ang):
    """OCC keeps a shape's first triangulation and ignores coarser requests: drop it, then mesh."""
    from OCP.BRepTools import BRepTools
    BRepTools.Clean_s(solid.wrapped)
    return _tess(solid, tol, ang)


def line_path(exit_yz, rings):
    """The taut line through the guides' openings in the rod's YZ plane (unloaded, straight rod): the shortest path
    from the reel's line exit through each ring's aperture [centre - r, centre + r] to the tip-top. Returns per ring
    the line's z, whether it touches the ring's edge and the deflection there (degrees)."""
    ys = [exit_yz[0]] + [r["y"] for r in rings]
    lo = [exit_yz[1]] + [r["z"] - r["r"] for r in rings]
    hi = [exit_yz[1]] + [r["z"] + r["r"] for r in rings]
    lo[-1] = hi[-1] = rings[-1]["z"]                       # the tip-top: the line leaves through its centre
    z = [(a + b) / 2 for a, b in zip(lo, hi)]
    for _ in range(4000):
        for i in range(1, len(z) - 1):
            t = (ys[i] - ys[i - 1]) / (ys[i + 1] - ys[i - 1])
            z[i] = min(hi[i], max(lo[i], z[i - 1] + (z[i + 1] - z[i - 1]) * t))
    out = []
    for i in range(1, len(z)):
        a = math.atan2(z[i] - z[i - 1], ys[i] - ys[i - 1])
        b = math.atan2(z[i + 1] - z[i], ys[i + 1] - ys[i]) if i + 1 < len(z) else a
        touch = i < len(z) - 1 and (abs(z[i] - lo[i]) < 1e-4 or abs(z[i] - hi[i]) < 1e-4)
        out.append({"guide": rings[i - 1]["name"], "line_z": round(z[i], 2), "touches": bool(touch),
                    "deflection_deg": round(math.degrees(abs(b - a)), 2)})
    return out


def write_game(path, spec, rod, game_mesh):
    """Rod > Handle (meshes by material), Seg0..Seg9 at their joints (meshes in the section's frame, the guide
    points), the mount empties."""
    def merged(lst):
        offs = np.cumsum([0] + [len(P) for P, _ in lst[:-1]])
        return np.vstack([P for P, _ in lst]), np.vstack([T + o for (_, T), o in zip(lst, offs)])
    kids = []
    items = sorted(game_mesh.items(), key=lambda x: (x[0][0], x[0][1]))
    handle_children = [{"name": "Handle_%s" % m, "mesh": merged(lst) + (m,)} for (seg, m), lst in items if seg < 0]
    pts = rod.points
    empt = lambda n, p, base=0.0: {"name": n, "translation": [p[0] / 1000, (p[1] - base) / 1000, p[2] / 1000]}  # noqa
    kids.append({"name": "Handle", "children": handle_children})
    for i in range(rod.joints):
        base = rod.blank0 + i * rod.section
        ch = [{"name": "Seg%d_%s" % (i, m), "mesh": merged(lst) + (m,)} for (seg, m), lst in items if seg == i]
        for k, p in pts.items():
            if (k.startswith("LineGuidePoint") or k == "RodTip") and rod.segment_of(p[1]) == i:
                ch.append(empt(k, p, base))
        kids.append({"name": "Seg%d" % i, "translation": [0, base / 1000, 0], "children": ch})
    for k in ("RodRoot", "ReelMount", "GripPoint", "RodBendReference"):
        kids.append(empt(k, pts[k]))
    tree = {"name": spec["id"], "children": kids,
            "extras": {"generator": spec["generator"], "generator_version": spec["generator_version"],
                       "section_length_m": rod.section / 1000}}
    return write_assembly(path, tree, MATERIALS)


def main():
    spec_path, out = sys.argv[1], sys.argv[2]
    game = "--no-game" not in sys.argv
    spec = json.load(open(spec_path, encoding="utf-8"))
    pdir = os.path.join(out, "parts")
    os.makedirs(pdir, exist_ok=True)
    t0 = time.time()
    rod = SpinningRod(spec)
    parts = rod.build()
    print("[rod] built %d parts in %.1f s" % (len(parts), time.time() - t0), flush=True)
    mt, ma = spec["tessellation"]["master"]
    tess = spec["tessellation"]
    manifest = {}
    levels = [{"suffix": "", "game": tess["game"], "game_small": tess["game_small"],
               "overrides": tess.get("overrides", {})}] + spec.get("lods", [])
    meshes = [{} for _ in levels]     # per level: (section, material) -> [(P_m local, T)]
    for name, p in parts.items():
        V, T = tessellate(p.solid, mt, ma)
        n = write_part(os.path.join(pdir, name + ".glb"), name, V, T)
        bb = p.solid.bounding_box()
        seg = rod.segment_of(p.y)
        manifest[name] = {"material": p.material, "section": seg, "y": round(p.y, 2), "valid": bool(p.solid.is_valid),
                          "volume_mm3": round(p.solid.volume, 2), "triangles_master": n,
                          "bbox_mm": [[round(v, 2) for v in bb.min], [round(v, 2) for v in bb.max]]}
        manifest[name].update({k: v for k, v in p.meta.items()})
        if game:
            for li, lv in enumerate(levels):
                if any(fnmatch.fnmatch(name, pat) for pat in lv.get("drop", [])):
                    continue
                gt, ga = lv["game_small"] if p.material in tess["small_materials"] else lv["game"]
                gt, ga = lv.get("overrides", {}).get(name, (gt, ga))
                solid = rod.proxies.get(name, p.solid) if lv.get("proxies") else p.solid
                Vg, Tg = tessellate(solid, gt, ga)
                base = 0.0 if seg < 0 else rod.blank0 + seg * rod.section
                P = (Vg - np.array([0.0, base, 0.0])) * 0.001
                manifest[name]["triangles_game" + lv["suffix"]] = int(len(Tg))
                meshes[li].setdefault((seg, p.material), []).append((P, Tg))
        print("[rod] %-22s %-11s sec %2d valid=%s tri %7d" % (name, p.material, seg, p.solid.is_valid, n), flush=True)
    manifest["_points_rig_mm"] = rod.points
    manifest["_log"] = rod.log
    json.dump(manifest, open(os.path.join(pdir, "parts.json"), "w"), indent=1)

    # line path: the factory reel V0.2's spool lip on this seat (approximate until the reel is fitted)
    ex = spec["line_path_check"]["reel_line_exit_rig_mm"]
    rings = [{"name": "Guide%d" % g["index"], "y": g["y"], "z": g["centre_z"], "r": g["insert_id"] / 2}
             for g in rod.guides if g["index"] != "tip"]
    tip = [g for g in rod.guides if g["index"] == "tip"][0]
    rings.append({"name": "TipTop", "y": tip["y"], "z": tip["centre_z"], "r": tip["insert_id"] / 2})
    path = line_path((ex[1], ex[2]), rings)

    game_mesh = meshes[0]
    sec_tris = {}
    for (seg, m), lst in game_mesh.items():
        sec_tris[seg] = sec_tris.get(seg, 0) + sum(len(T) for _, T in lst)
    info = {"id": spec["id"], "generator": spec["generator"], "generator_version": spec["generator_version"],
            "frame": spec["frame"], "length_mm": rod.L, "section_length_mm": round(rod.section, 3),
            "section_length_m_for_game": round(rod.section / 1000, 6),
            "note": "Sections are real length (the game's Meshy rods are 0.3 m sections stretched by FitLength; a "
                    "factory rod needs k = 1).",
            "mounts_m": {k: [round(v / 1000, 6) for v in p] for k, p in rod.points.items() if k != "Joints"},
            "joints_m": [[round(v / 1000, 6) for v in p] for p in rod.points["Joints"]],
            "guides": rod.guides, "guide_ratio": round(rod.guide_ratio, 4), "line_path": path,
            "triangles_master": sum(v["triangles_master"] for k, v in manifest.items() if not k.startswith("_")),
            "triangles_game_by_section": {("Handle" if k < 0 else "Seg%d" % k): v for k, v in sorted(sec_tris.items())},
            "invalid_parts": [k for k, v in manifest.items() if not k.startswith("_") and not v["valid"]],
            "log": rod.log}
    st = spec["seat"]
    slot_len = (st["fixed_hood"]["y0"] + st["fixed_hood"]["depth"]) - (st["sliding_hood"]["y1"] - st["sliding_hood"]["depth"])
    info["reel_foot_fit"] = {"foot_length": st["foot"]["length"], "slot_to_slot": round(slot_len, 2),
                             "spare": round(slot_len - st["foot"]["length"], 2)}
    if game:
        info["triangles_game_lods"] = {}
        for lv, gm in zip(levels, meshes):
            n = write_game(os.path.join(out, spec["id"] + lv["suffix"] + ".glb"), spec, rod, gm)
            if lv["suffix"]:
                info["triangles_game_lods"][lv["suffix"].strip("_")] = n
            else:
                info["triangles_game"] = n
            print("[rod] game GLB%s %d triangles" % (lv["suffix"], n))
    json.dump(info, open(os.path.join(out, spec["id"] + ".json"), "w"), indent=1)
    print("[rod] guides ratio %.4f; line path:" % rod.guide_ratio)
    for r in path:
        print("   ", r)
    print("[rod] invalid:", info["invalid_parts"], "foot fit:", info["reel_foot_fit"])
    print("[rod] done in %.1f s" % (time.time() - t0))


if __name__ == "__main__":
    main()

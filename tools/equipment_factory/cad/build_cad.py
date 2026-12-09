"""Builds the reel's B-rep parts and writes one GLB per part (assembly frame, mm -> m) plus parts.json.

    X:/Gra/FishingSim/build/venv/Scripts/python.exe -I tools/equipment_factory/cad/build_cad.py SPEC OUT [parts...]
"""
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from cad.reel_front import FrontDragReel  # noqa: E402
from cad.glb import tessellate, write_glb  # noqa: E402


def main():
    spec_path, out = sys.argv[1], sys.argv[2]
    want = set(sys.argv[3:])
    spec = json.load(open(spec_path, encoding="utf-8"))
    os.makedirs(out, exist_ok=True)
    reel = FrontDragReel(spec)
    manifest = {}
    for name, fn in reel.components():
        if want and name not in want:
            continue
        t0 = time.time()
        solids = fn()
        for pname, (solid, pivot) in solids.items():
            path = os.path.join(out, pname + ".glb")
            V, T = tessellate(solid, 0.012, 0.12)
            ntri = write_glb(path, pname, V, T)
            bb = solid.bounding_box()
            manifest[pname] = {"pivot": pivot, "component": name, "valid": bool(solid.is_valid), "triangles": ntri,
                               "volume_mm3": round(solid.volume, 1),
                               "bbox_mm": [[round(v, 2) for v in bb.min], [round(v, 2) for v in bb.max]]}
            print("[cad] %-14s %-12s valid=%s vol=%.0f bbox=%s..%s (%.1f s)" % (
                pname, pivot, solid.is_valid, solid.volume, manifest[pname]["bbox_mm"][0],
                manifest[pname]["bbox_mm"][1], time.time() - t0), flush=True)
    old = {}
    mp = os.path.join(out, "parts.json")
    if os.path.exists(mp) and want:
        old = json.load(open(mp))
    old.update(manifest)
    old["_points"] = reel.points
    if hasattr(reel, "winding"):
        from cad.winding import capacity_m
        d = spec["line"]["diameter"]
        reel.winding["LineCapacity_m"] = round(capacity_m(reel.winding, d), 1)
        reel.winding["LineCapacityLineDiameter_mm"] = d
        old["_winding"] = reel.winding
        old["_line_diameter"] = d
    json.dump(old, open(mp, "w"), indent=1)


if __name__ == "__main__":
    main()

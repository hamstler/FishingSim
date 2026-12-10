"""Builds a catalogue reel of the families of the second build session (spincast, underspin, ice reels) into exact
B-rep parts: the same output as cad/build_family.py (one .brep + .glb per part, parts.json with pivots, finishes,
_points, _report, _winding, _meta), which it reuses without changing it.

    X:/Gra/FishingSim/build/venv/Scripts/python.exe -I tools/equipment_factory/cad/closed_build.py SPEC OUT

Generators: build_family.GEN (spinning, baitcasters, centrepin) plus
    reel_spincast  SpincastReel  spincast (over the rod, thumb button) and underspin (under the rod, trigger)
    reel_ice       InlineIceReel inline ice reel (spool across the rod, geared crank, free-fall trigger)
    reel_ice       JiggerReel    straight ice reel (a direct-drive spool on a bracket)
(the ice spinning reels, ICE_SPIN, are specs of reel_spin_family.)
A scaled generator (the spinning family) is scaled about the reel's origin with the part's own placement scaled too
(build123d's Shape.scale keeps a moved part's Location unscaled)."""
import importlib
import json
import os
import sys
import time

from build123d import Location

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from cad import build_family as BF  # noqa: E402
from cad.glb import tessellate, write_glb  # noqa: E402

GEN = dict(BF.GEN)
GEN.update({"reel_spincast": ("cad.reel_spincast", "SpincastReel"),
            "reel_ice_inline": ("cad.reel_ice", "InlineIceReel"),
            "reel_ice_jigger": ("cad.reel_ice", "JiggerReel")})


def scale_about_origin(solid, s):
    t = solid.location.position
    return solid.scale(s).moved(Location((t.X * (s - 1), t.Y * (s - 1), t.Z * (s - 1))))


def main():
    spec_path, out = sys.argv[1], sys.argv[2]
    spec = json.load(open(spec_path, encoding="utf-8"))
    os.makedirs(out, exist_ok=True)
    mod, cls = GEN[spec["generator"]]
    reel = getattr(importlib.import_module(mod), cls)(spec)
    s = getattr(reel, "scale", 1.0)
    finishes = spec.get("finish", {})
    manifest = {}
    from OCP.BRepTools import BRepTools
    t_all = time.time()
    for name, fn in reel.components():
        t0 = time.time()
        for pname, (solid, pivot) in fn().items():
            if abs(s - 1.0) > 1e-9:
                solid = scale_about_origin(solid, s)
            BRepTools.Write_s(solid.wrapped, os.path.join(out, pname + ".brep"))
            V, T, N = tessellate(solid, 0.012 * max(1.0, s), 0.12)
            ntri = write_glb(os.path.join(out, pname + ".glb"), pname, V, T, N)
            bb = solid.bounding_box()
            manifest[pname] = {"pivot": pivot, "component": name, "valid": bool(solid.is_valid), "triangles": ntri,
                               "volume_mm3": round(solid.volume, 1), "finish": finishes.get(pname),
                               "bbox_mm": [[round(v, 2) for v in bb.min], [round(v, 2) for v in bb.max]]}
            print("[closed] %-15s %-14s valid=%s vol=%.0f bbox=%s..%s (%.1f s)" % (
                pname, pivot, solid.is_valid, solid.volume, manifest[pname]["bbox_mm"][0],
                manifest[pname]["bbox_mm"][1], time.time() - t0), flush=True)
    manifest["_points"] = {k: BF.scaled(v, s) for k, v in reel.points.items()}
    manifest["_report"] = reel.report
    if hasattr(reel, "winding"):
        w = {k: (round(v * s, 3) if isinstance(v, (int, float)) and k not in ("WindingTaper",) else v)
             for k, v in reel.winding.items()}
        w["WindingTaper"] = round(reel.winding.get("WindingTaper", 0.0) * s, 3)
        from cad.winding import capacity_m
        w["LineCapacity_m"] = {str(d): round(capacity_m(w, d), 1) for d in spec.get("line_check_mm", [])}
        manifest["_winding"] = w
    parts = [m for k, m in manifest.items() if not k.startswith("_")]
    lo = [min(m["bbox_mm"][0][i] for m in parts) for i in range(3)]
    hi = [max(m["bbox_mm"][1][i] for m in parts) for i in range(3)]
    manifest["_meta"] = {"id": spec["id"], "catalogue": spec.get("catalogue"), "generator": spec["generator"],
                         "generator_version": spec.get("generator_version"), "scale": round(s, 5),
                         "real": spec.get("real"), "overall_mm": [round(h - l, 1) for l, h in zip(lo, hi)],
                         "build_s": round(time.time() - t_all, 1)}
    json.dump(manifest, open(os.path.join(out, "parts.json"), "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    print("[closed] overall %s mm, scale %.4f, %.0f s" % (manifest["_meta"]["overall_mm"], s, time.time() - t_all))
    if "_winding" in manifest:
        print("[closed] winding", json.dumps(manifest["_winding"], ensure_ascii=False))


if __name__ == "__main__":
    main()

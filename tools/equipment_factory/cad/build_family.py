"""Builds one catalogue reel (any family) into exact B-rep parts: one .brep + .glb per part and parts.json.

    X:/Gra/FishingSim/build/venv/Scripts/python.exe -I tools/equipment_factory/cad/build_family.py SPEC OUT

The spec's "generator" picks the family module (all new files beside the shared V0.4 generator, which is not changed):
    reel_spin_family   spinning, free-spool (baitrunner), big pit: V0.4.1 construction + family parts, scaled
    reel_bc_lowprofile low-profile baitcaster
    reel_bc_round      round baitcaster (multiplier)
    reel_centerpin     centrepin
Output format = build_cad.py's (parts.json: per part pivot, component, valid, triangles, volume, bbox; _points;
_winding) plus "finish" per part (the spec's palette: what the renderer and the game exporter dress it with) and
_meta (catalogue id, real sizes, scale, dimension status)."""
import importlib
import json
import os
import sys
import time

from build123d import Location

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from cad.glb import tessellate, write_glb  # noqa: E402

GEN = {"reel_spin_family": ("cad.reel_spin_family", "SpinFamilyReel"),
       "reel_bc_lowprofile": ("cad.reel_bc_lowprofile", "LowProfileReel"),
       "reel_bc_round": ("cad.reel_bc_round", "RoundReel"),
       "reel_centerpin": ("cad.reel_centerpin", "CenterpinReel")}


def scaled(v, s):
    if isinstance(v, (list, tuple)) and len(v) == 3 and all(isinstance(t, (int, float)) for t in v):
        return [round(t * s, 4) for t in v]
    return v


def scale_about_origin(solid, s):
    """Uniform scale about the reel's origin. build123d's Shape.scale scales the shape's geometry but keeps its
    Location: a part whose last step was .moved() (the roller, the line clip, the knob) kept its unscaled place."""
    t = solid.location.position
    return solid.scale(s).moved(Location((t.X * (s - 1), t.Y * (s - 1), t.Z * (s - 1))))


def write_brep_checked(solid, path, tries=3):
    """BRepTools.Write_s, read back: the pilot batch got two part files (R006 Body, R061 SidePlate) with one NUL byte
    inserted mid-number (the same part rebuilt wrote clean), which OCC cannot read ("Not a TShape table") and which
    stopped the game export and the QA; rewrite until the file is clean and reads."""
    from OCP.BRep import BRep_Builder
    from OCP.BRepTools import BRepTools
    from OCP.TopoDS import TopoDS_Shape
    for k in range(tries):
        BRepTools.Write_s(solid.wrapped, path)
        with open(path, "rb") as f:
            clean = b"\0" not in f.read()
        back = TopoDS_Shape()
        if clean and BRepTools.Read_s(back, path, BRep_Builder()) and not back.IsNull():
            return
        print("[family] %s: written file unreadable (try %d), writing again" % (os.path.basename(path), k + 1),
              flush=True)
    raise RuntimeError("could not write a readable %s" % path)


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
            write_brep_checked(solid, os.path.join(out, pname + ".brep"))
            V, T, N = tessellate(solid, 0.012 * max(1.0, s), 0.12)
            ntri = write_glb(os.path.join(out, pname + ".glb"), pname, V, T, N)
            bb = solid.bounding_box()
            manifest[pname] = {"pivot": pivot, "component": name, "valid": bool(solid.is_valid), "triangles": ntri,
                               "volume_mm3": round(solid.volume, 1), "finish": finishes.get(pname),
                               "bbox_mm": [[round(v, 2) for v in bb.min], [round(v, 2) for v in bb.max]]}
            print("[family] %-15s %-14s valid=%s vol=%.0f bbox=%s..%s (%.1f s)" % (
                pname, pivot, solid.is_valid, solid.volume, manifest[pname]["bbox_mm"][0],
                manifest[pname]["bbox_mm"][1], time.time() - t0), flush=True)
    manifest["_points"] = {k: scaled(v, s) for k, v in reel.points.items()}
    manifest["_report"] = reel.report
    if hasattr(reel, "winding"):
        w = {k: (round(v * s, 3) if isinstance(v, (int, float)) and k not in ("WindingTaper",) else v)
             for k, v in reel.winding.items()}
        w["WindingTaper"] = round(reel.winding.get("WindingTaper", 0.0) * s, 3)
        from cad.winding import capacity_m
        caps = {}
        for d in spec.get("line_check_mm", []):
            caps[str(d)] = round(capacity_m(w, d), 1)
        w["LineCapacity_m"] = caps
        manifest["_winding"] = w
    lo = [min(m["bbox_mm"][0][i] for k, m in manifest.items() if not k.startswith("_")) for i in range(3)]
    hi = [max(m["bbox_mm"][1][i] for k, m in manifest.items() if not k.startswith("_")) for i in range(3)]
    manifest["_meta"] = {"id": spec["id"], "catalogue": spec.get("catalogue"), "generator": spec["generator"],
                         "generator_version": spec.get("generator_version"), "scale": round(s, 5),
                         "real": spec.get("real"), "overall_mm": [round(h - l, 1) for l, h in zip(lo, hi)],
                         "build_s": round(time.time() - t_all, 1)}
    json.dump(manifest, open(os.path.join(out, "parts.json"), "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    print("[family] overall %s mm, scale %.4f, %.0f s" % (manifest["_meta"]["overall_mm"], s, time.time() - t_all))
    if "_winding" in manifest:
        print("[family] winding", json.dumps(manifest["_winding"], ensure_ascii=False))


if __name__ == "__main__":
    main()

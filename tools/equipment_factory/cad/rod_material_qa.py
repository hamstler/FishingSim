"""Automatic QA of the rods' textured GLBs (the material stage): for every GLB under BUILDS/<id>/
  - every textured material's pictures exist (URIs relative to the GLB) and every mesh using it has TEXCOORD_0 and
    TANGENT with as many entries as positions, all finite, tangents of unit length with w = +-1;
  - texel stretch: per triangle the UV edge length x the kind's tile over the world edge length; a wrap seam that
    went wrong smears a tile across one triangle (ratio far from 1). Fails above STRETCH_FAIL on more than
    STRETCH_SHARE of a mesh's area;
  - normals and tangents at right angles (|N.T| < 0.05).
Bores facing the axis (inside a grip) and slivers (altitude < 0.02 mm) are left out of the stretch measure.
Writes OUT.json and prints a summary; exit 1 on a failure.

    X:/Gra/FishingSim/build/venv/Scripts/python.exe -I tools/equipment_factory/cad/rod_material_qa.py BUILDS OUT.json
"""
import glob
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from cad.rod_textures import KINDS  # noqa: E402
from cad.rod_uv import _acc, read_glb  # noqa: E402

STRETCH_FAIL = 4.0
STRETCH_SHARE = 0.01


def check(path):
    g, blob = read_glb(path)
    errs, stats = [], {}
    base = os.path.dirname(path)
    for im in g.get("images", []):
        if not os.path.exists(os.path.join(base, im["uri"])):
            errs.append("missing picture " + im["uri"])
    mats = g.get("materials", [])
    for mesh in g["meshes"]:
        pr = mesh["primitives"][0]
        m = mats[pr["material"]] if "material" in pr else {}
        kind = (m.get("extras") or {}).get("texture_kind")
        if not kind:
            continue
        at = pr["attributes"]
        if "TEXCOORD_0" not in at or "TANGENT" not in at:
            errs.append("%s: no UV/tangent" % mesh["name"])
            continue
        P = _acc(g, blob, at["POSITION"]).astype(np.float64)
        N = _acc(g, blob, at["NORMAL"]).astype(np.float64)
        UV = _acc(g, blob, at["TEXCOORD_0"]).astype(np.float64)
        TA = _acc(g, blob, at["TANGENT"]).astype(np.float64)
        T = _acc(g, blob, pr["indices"]).astype(np.int64).reshape(-1, 3)
        if not (len(P) == len(UV) == len(TA)):
            errs.append("%s: attribute counts differ" % mesh["name"])
            continue
        if not (np.isfinite(UV).all() and np.isfinite(TA).all()):
            errs.append("%s: non-finite UV/tangent" % mesh["name"])
        ln = np.linalg.norm(TA[:, :3], axis=1)
        if np.abs(ln - 1).max() > 1e-3 or not np.all(np.isin(TA[:, 3], (-1.0, 1.0))):
            errs.append("%s: tangents not unit / w not +-1" % mesh["name"])
        dot = np.abs(np.einsum("ij,ij->i", N / np.linalg.norm(N, axis=1)[:, None], TA[:, :3]))
        if dot.max() > 0.05:
            errs.append("%s: tangent not across the normal (%.3f)" % (mesh["name"], dot.max()))
        tile = KINDS[kind]["tile_mm"] / 1000.0
        area = 0.5 * np.linalg.norm(np.cross(P[T[:, 1]] - P[T[:, 0]], P[T[:, 2]] - P[T[:, 0]]), axis=1)
        worst = np.zeros(len(T))
        for a, b in ((0, 1), (1, 2), (2, 0)):
            w = np.linalg.norm(P[T[:, b]] - P[T[:, a]], axis=1)
            u = np.linalg.norm(UV[T[:, b]] - UV[T[:, a]], axis=1) * tile
            ok = w > 1e-5
            r = np.where(ok, u / np.maximum(w, 1e-12), 1.0)
            worst = np.maximum(worst, np.maximum(r, 1.0 / np.maximum(r, 1e-6)) * ok)
        # hidden or meaningless triangles: bores facing the axis (inside a grip, against the blank) and slivers
        # (OCC's steps at a whipping's end: an altitude under 0.02 mm)
        c = P[T].mean(1)
        fn = np.cross(P[T[:, 1]] - P[T[:, 0]], P[T[:, 2]] - P[T[:, 0]])
        rad = c * np.array([1.0, 0.0, 1.0])
        inward = np.einsum("ij,ij->i", fn, rad) < -0.3 * np.linalg.norm(fn, axis=1) * np.linalg.norm(rad, axis=1)
        longest = np.max([np.linalg.norm(P[T[:, b]] - P[T[:, a]], axis=1) for a, b in ((0, 1), (1, 2), (2, 0))], 0)
        sliver = 2 * area / np.maximum(longest, 1e-12) < 2e-5
        seen = ~inward & ~sliver
        worst = worst * seen
        area = area * seen
        bad = area[worst > STRETCH_FAIL].sum() / max(area.sum(), 1e-30)
        stats[mesh["name"]] = {"kind": kind, "stretch_p99": round(float(np.percentile(worst[seen], 99)), 2)
                               if seen.any() else 1.0,
                               "bad_area": round(float(bad), 5)}
        if bad > STRETCH_SHARE:
            errs.append("%s: %.1f %% of the area stretched > %.0fx" % (mesh["name"], bad * 100, STRETCH_FAIL))
    return errs, stats


def main():
    builds, out = sys.argv[1], sys.argv[2]
    res, fails, n = {}, 0, 0
    for f in sorted(glob.glob(os.path.join(builds, "*", "*.glb"))):
        rid = os.path.basename(os.path.dirname(f))
        if not os.path.basename(f).startswith(rid):
            continue
        errs, stats = check(f)
        n += 1
        worst = max([s["stretch_p99"] for s in stats.values()] or [0])
        res[os.path.basename(f)] = {"errors": errs, "textured_meshes": len(stats), "stretch_p99_max": worst,
                                    "meshes": stats}
        if errs:
            fails += 1
            print("[material-qa] FAIL", os.path.basename(f), errs[:4], flush=True)
    json.dump(res, open(out, "w", encoding="utf-8"), indent=1)
    p99 = [v["stretch_p99_max"] for v in res.values()]
    print("[material-qa] %d GLBs, %d failed; texel stretch p99 per GLB: median %.2f, max %.2f"
          % (n, fails, float(np.median(p99)) if p99 else 0, max(p99) if p99 else 0))
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()

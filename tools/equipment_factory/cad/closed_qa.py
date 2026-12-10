"""QA with thresholds for the reels of the second build session (closed_build.py output: spincast, underspin, ice
reels, and the ice spinning reels on the spinning family generator). Pass / fail per model, so a batch that passes
goes on without waiting for a review.

    python -I cad/closed_qa.py PARTS_DIR OUT.json --spec SPEC [--game GAME.json]

Method (the same as the first session's family_qa.py, which is not changed): overlaps are the exact common volume of
the B-rep solids (OCC boolean, > 0.05 mm^3 = a collision, smaller = a contact); clearances are measured on a 0.05 mm
tessellation (vertices, centroids and edge midpoints: an upper bound); in motion the boolean runs only where the
sampled surfaces come within 0.6 mm (crossing surfaces always have samples that close). Motions come from the generator
(parts.json _report.motions: every pose moves some groups, rotations about a pivot or shifts); for the spinning family
they are derived as family_qa does (spool stroke, rotor + bail turn at both stroke ends, bail opening, crank turn).

Gates (all must hold):
  G1 every solid valid
  G2 no collision at rest between parts of different moving groups (parts of one group are one mesh in the game)
  G3 no collision in any motion pose
  G4 the smallest clearance in motion >= 0.10 mm
  G5 line capacity from the modelled winding within 10 % of the catalogue (the mean of its rows' line volumes)
  G6 (with --game) every level of detail within the spec's triangle budget
  G7 every moving group named by the animation exists (crank, spool / rotor, release where the family has one)"""
import argparse
import glob
import json
import math
import os
import sys
import time

import numpy as np
from scipy.spatial import cKDTree
from scipy.spatial.transform import Rotation

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from build123d import Axis, Location, Vector  # noqa: E402

from cad.closed_game import MERGE  # noqa: E402
from cad.game_reel import mesh_at, read_brep  # noqa: E402
from cad.reel_common import common_volume  # noqa: E402
from cad.winding import PACKING  # noqa: E402

TOL_V = 0.05
H_EDGE = 0.8       # mm: triangles split until no edge is longer, so every surface point is within 0.46 mm of a sample
NEAR = 1.1         # mm: samples closer than this get the exact boolean and the exact B-rep distance (farther:
                   # the true gap is at least 1.1 - 2 x 0.46 = 0.18 mm, above the 0.10 gate)
MIN_CLEAR = 0.10
CAP_TOL = 0.10
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def bbox(shape):
    b = shape.bounding_box()
    return np.array([b.min.X, b.min.Y, b.min.Z]), np.array([b.max.X, b.max.Y, b.max.Z])


def apart(b1, b2, margin):
    return bool(np.any(b1[1] < b2[0] - margin) or np.any(b2[1] < b1[0] - margin))


def apply_shape(shape, tf):
    if tf is None:
        return shape
    if tf[0] == 'rot':
        _, p, ax, deg = tf
        return shape.rotate(Axis(Vector(*p), Vector(*ax)), deg)
    return shape.moved(Location(tuple(tf[1])))


def apply_pts(P, tf):
    if tf is None:
        return P
    if tf[0] == 'rot':
        _, p, ax, deg = tf
        a = np.array(ax, float)
        r = Rotation.from_rotvec(a / np.linalg.norm(a) * np.radians(deg))
        return r.apply(P - np.array(p, float)) + np.array(p, float)
    return P + np.array(tf[1], float)


def tf_box(b, tf):
    lo, hi = b
    if tf is None:
        return b
    C = np.array([[x, y, z] for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])])
    Q = apply_pts(C, tf)
    return Q.min(0), Q.max(0)





def exact_gap(a, b):
    """The B-rep distance between two solids that do not overlap, or None. BRepExtrema also tests whether a point of
    one lies inside the other and then answers 0 (InnerSolution); with no common volume that is a misclassification
    (seen on 2026-12-10: R050 80's drag dial turned 120 deg, 0.4 mm from the body by a 0.01 mm mesh), so the dense
    samples' distance stands instead."""
    from OCP.BRepExtrema import BRepExtrema_DistShapeShape
    x = BRepExtrema_DistShapeShape(a.wrapped, b.wrapped)
    x.Perform()
    if not x.IsDone() or x.InnerSolution():
        return None
    return x.Value()

def invert(tf):
    if tf is None:
        return None
    if tf[0] == 'rot':
        return ('rot', tf[1], tf[2], -tf[3])
    return ('shift', tuple(-c for c in tf[1]))

def dense_samples(V, T, h=H_EDGE):
    """Vertices and centroids of the tessellation with every triangle bisected across its longest edge until no edge
    is longer than h: large flat faces get samples as dense as curved ones (the tessellation alone left them sparse,
    so a crossing in a pose could stay farther than NEAR from every sample and the clearance came out too large)."""
    tri, out = V[T], []
    while len(tri):
        e = np.stack([np.linalg.norm(tri[:, 1] - tri[:, 0], axis=1), np.linalg.norm(tri[:, 2] - tri[:, 1], axis=1),
                      np.linalg.norm(tri[:, 0] - tri[:, 2], axis=1)], 1)
        long = e.max(1) > h
        out.append(tri[~long])
        tri, e = tri[long], e[long]
        if not len(tri):
            break
        idx = (np.arange(3)[None, :] + e.argmax(1)[:, None]) % 3
        tri = np.take_along_axis(tri, idx[:, :, None], 1)
        m = (tri[:, 0] + tri[:, 1]) / 2
        tri = np.concatenate([np.stack([tri[:, 0], m, tri[:, 2]], 1), np.stack([m, tri[:, 1], tri[:, 2]], 1)])
    tri = np.concatenate(out)
    P = np.concatenate([tri.reshape(-1, 3), tri.mean(1)])
    return np.unique(np.round(P, 4), axis=0)

def spinning_motions(meta, spec, pts):
    stroke = meta["_meta"]["real"].get("stroke_mm") or spec.get("derive", {}).get("stroke_mm")
    base = json.load(open(os.path.join(HERE, spec["base_spec"]), encoding="utf-8"))
    if not stroke:
        stroke = base["gear"]["oscillation_stroke"] * meta["_meta"]["scale"]
    ends = [0.0, float(stroke)]
    m = [("crank turn", [{"HandlePivot": ('rot', pts["HandlePivot"], (1, 0, 0), d)} for d in range(30, 360, 30)]),
         ("oscillation 0..%.1f mm" % stroke, [{"SpoolPivot": ('shift', (0, stroke * k / 4, 0))} for k in range(1, 5)]),
         ("rotor turn x stroke", [{"RotorPivot": ('rot', (0, 0, 0), (0, 1, 0), d),
                                   "BailPivot": ('rot', (0, 0, 0), (0, 1, 0), d),
                                   **({"SpoolPivot": ('shift', (0, e, 0))} if e else {})}
                                  for e in ends for d in range(20, 360, 20)])]
    if "BailPivot" in pts:
        ob = pts.get("BailOpenDeg") or base.get("bail", {}).get("open_angle_deg", 130.0)   # the generator's stop
        sg = pts.get("BailOpenSign", 1.0)
        ax = pts.get("BailAxis", (1, 0, 0))
        m.append(("bail open 0..%d deg x stroke" % ob,
                  [{"BailPivot": ('rot', pts["BailPivot"], ax, sg * d), **({"SpoolPivot": ('shift', (0, e, 0))} if e else {})}
                   for e in ends for d in range(10, int(ob) + 1, 20)]))
    return m


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("parts")
    ap.add_argument("out")
    ap.add_argument("--spec", required=True)
    ap.add_argument("--game")
    ap.add_argument("--part", help="K/N: only every N-th pose of every motion from the K-th (rest only in part 1); "
                                   "writes OUT.partK and stops before the gates, so one job stays under the heavy "
                                   "queue's 50 minutes")
    ap.add_argument("--join", type=int, help="N: join OUT.part1..N into OUT and judge the gates")
    a = ap.parse_args()
    meta = json.load(open(os.path.join(a.parts, "parts.json"), encoding="utf-8"))
    spec = json.load(open(a.spec, encoding="utf-8"))
    pts = meta["_points"]
    t0 = time.time()
    if a.join:
        names = sorted(n for n in meta if not n.startswith("_") and os.path.exists(os.path.join(a.parts, n + ".brep")))
        group = {n: MERGE.get(meta[n]["pivot"], meta[n]["pivot"]) for n in names}
        rest, mres, checks, secs = join_parts(a.out, a.join)
        judge(a, meta, spec, names, group, rest, mres, checks, secs)
        return
    shapes = {os.path.basename(f)[:-5]: read_brep(f) for f in glob.glob(os.path.join(a.parts, "*.brep"))}
    names = sorted(n for n in shapes if n in meta)
    group = {n: MERGE.get(meta[n]["pivot"], meta[n]["pivot"]) for n in names}
    verts, trees, boxes = {}, {}, {}
    for n in names:
        V, T, N = mesh_at(shapes[n], 0.05, 0.3)
        verts[n] = dense_samples(V, T)
        trees[n] = cKDTree(verts[n])
        boxes[n] = bbox(shapes[n])
    print("[cqa] %d parts meshed in %.0f s" % (len(names), time.time() - t0), flush=True)

    k, n_parts = (int(v) for v in a.part.split("/")) if a.part else (1, 1)
    rest = []
    for i, x in enumerate(names if k == 1 else []):
        for y in names[i + 1:]:
            if apart(boxes[x], boxes[y], 0.5):
                continue
            v = common_volume(shapes[x], shapes[y])
            d = float(np.min(trees[y].query(verts[x], k=1)[0]))
            if v > 0 or d < 0.05:
                rest.append({"a": x, "b": y, "overlap_mm3": round(v, 3), "clearance_mm": round(d, 3),
                             "kind": "collision" if v > TOL_V else "contact", "same_group": group[x] == group[y]})

    if spec["generator"] == "reel_spin_family":
        motions = spinning_motions(meta, spec, pts)
    else:
        motions = [(m["label"], [{g: tuple(t) for g, t in pose.items()} for pose in m["poses"]])
                   for m in meta["_report"].get("motions", [])]
    mres, checks = [], 0
    motions = [(label, poses[k - 1::n_parts]) for label, poses in motions]
    for label, poses in motions:
        worst, clear, hits, near = 0.0, 1e9, [], None
        moving = sorted({g for pose in poses for g in pose})
        for pose in poses:
            for i, x in enumerate(names):
                for y in names[i + 1:]:
                    tx, ty = pose.get(group[x]), pose.get(group[y])
                    if tx == ty:
                        continue
                    bx, by = tf_box(boxes[x], tx), tf_box(boxes[y], ty)
                    if apart(bx, by, 3.0):
                        continue
                    Px = apply_pts(apply_pts(verts[x], tx), invert(ty))     # x's samples in y's own frame
                    d = float(np.min(trees[y].query(Px, k=1)[0]))
                    if d < NEAR:
                        # surfaces this close may cross: the exact common volume decides
                        checks += 1
                        sx, sy = apply_shape(shapes[x], tx), apply_shape(shapes[y], ty)
                        v = common_volume(sx, sy)
                        if v <= TOL_V:
                            de = exact_gap(sx, sy)         # the exact gap where OCC gives one
                            if de is not None:
                                d = de
                        if v > TOL_V:
                            worst = max(worst, v)
                            hits.append({"a": x, "b": y, "pose": {g: list(t[1:]) if t[0] == 'rot' else list(t[1])
                                                                 for g, t in pose.items()},
                                         "overlap_mm3": round(v, 3)})
                            continue
                    if d < clear:
                        clear, near = d, (x, y)
        mres.append({"motion": label, "groups": moving, "poses": len(poses), "collisions": len(hits),
                     "worst_overlap_mm3": round(worst, 3),
                     "min_clearance_mm": round(clear, 3) if clear < 1e9 else None, "nearest": near, "hits": hits[:10]})
        print("[cqa] %-30s poses %3d collisions %d worst %.2f mm3 min clearance %s %s" % (
            label, len(poses), len(hits), worst, round(clear, 3) if clear < 1e9 else "-", near or ""), flush=True)

    if a.part:
        json.dump({"rest": rest, "motion": mres, "checks": checks, "seconds": round(time.time() - t0, 1)},
                  open("%s.part%d" % (a.out, k), "w", encoding="utf-8"), indent=1)
        print("[cqa] part %s written (%d checks, %.0f s)" % (a.part, checks, time.time() - t0))
        return
    judge(a, meta, spec, names, group, rest, mres, checks, time.time() - t0)


def join_parts(out, n):
    rest, by, checks, secs = [], {}, 0, 0.0
    for k in range(1, n + 1):
        p = json.load(open("%s.part%d" % (out, k), encoding="utf-8"))
        rest += p["rest"]
        checks += p["checks"]
        secs += p["seconds"]
        for m in p["motion"]:
            j = by.setdefault(m["motion"], {"motion": m["motion"], "groups": m["groups"], "poses": 0, "collisions": 0,
                                            "worst_overlap_mm3": 0.0, "min_clearance_mm": None, "nearest": None,
                                            "hits": []})
            j["poses"] += m["poses"]
            j["collisions"] += m["collisions"]
            j["worst_overlap_mm3"] = max(j["worst_overlap_mm3"], m["worst_overlap_mm3"])
            j["hits"] = (j["hits"] + m["hits"])[:10]
            if m["min_clearance_mm"] is not None and (j["min_clearance_mm"] is None
                                                      or m["min_clearance_mm"] < j["min_clearance_mm"]):
                j["min_clearance_mm"], j["nearest"] = m["min_clearance_mm"], m["nearest"]
    for j in by.values():
        print("[cqa] %-30s poses %3d collisions %d worst %.2f mm3 min clearance %s %s" % (
            j["motion"], j["poses"], j["collisions"], j["worst_overlap_mm3"], j["min_clearance_mm"], j["nearest"] or ""))
    return rest, list(by.values()), checks, secs


def judge(a, meta, spec, names, group, rest, mres, checks, secs):
    # gates
    gates = {}
    bad = [n for n in names if not meta[n].get("valid", True)]
    gates["G1_valid"] = {"pass": not bad, "invalid": bad}
    cr = [r for r in rest if r["kind"] == "collision" and not r["same_group"]]
    gates["G2_rest"] = {"pass": not cr, "collisions": cr,
                        "same_group_overlaps": [r for r in rest if r["kind"] == "collision" and r["same_group"]]}
    mc = sum(m["collisions"] for m in mres)
    gates["G3_motion"] = {"pass": mc == 0 and bool(mres), "collisions": mc, "motions": len(mres)}
    mins = [m["min_clearance_mm"] for m in mres if m["min_clearance_mm"] is not None]
    gates["G4_clearance"] = {"pass": bool(mins) and min(mins) >= MIN_CLEAR, "min_mm": min(mins) if mins else None,
                             "threshold_mm": MIN_CLEAR}
    w = meta.get("_winding")
    rows = spec["real"].get("capacity_rows_mm_m")
    if rows is None and spec["generator"] == "reel_spin_family":
        import re
        rows = []
        for lb, m_ in re.findall(r"(\d+) lb-(\d+) m", spec["real"].get("line", "")):
            rows.append([spec["line_check_mm"][0], float(m_)])
    if w and rows:
        r = w["CoreRadius"] - w.get("WindingTaper", 0.0) / 2
        Vmodel = math.pi * (w["MaxWindingRadius"] ** 2 - r * r) * w["WindingWidth"]
        Vcat = sum(m * 1000.0 * math.pi * d * d / 4 / PACKING for d, m in rows) / len(rows)
        ratio = Vmodel / Vcat
        per_row = {"%s mm" % d: round(Vmodel * PACKING / (math.pi * d * d / 4) / 1000.0, 1) for d, _ in rows}
        gates["G5_capacity"] = {"pass": abs(ratio - 1) <= CAP_TOL, "model_vs_catalogue": round(ratio, 3),
                                "model_m": per_row, "catalogue_m": {"%s mm" % d: m for d, m in rows}}
    else:
        gates["G5_capacity"] = {"pass": True, "note": "no published capacity (not checked)"}
    if a.game:
        info = json.load(open(a.game, encoding="utf-8"))
        over = [l for l in info["levels"] if l.get("within_budget") is False]
        gates["G6_budget"] = {"pass": not over, "levels": [(l["triangles"], l["budget"]) for l in info["levels"]]}
    need = {"reel_spincast": ["HandlePivot", "RotorPivot", "SpoolPivot"],
            "reel_ice_inline": ["HandlePivot", "SpoolPivot", "StarPivot"],
            "reel_ice_jigger": ["SpoolPivot"],
            "reel_spin_family": ["HandlePivot", "RotorPivot", "SpoolPivot", "BailPivot"]}[spec["generator"]]
    if spec["generator"] == "reel_spincast":
        need.append("TriggerPivot" if spec["geometry"].get("mount") == "under" else "ButtonPivot")
    if spec.get("geometry", {}).get("trigger"):
        need.append("TriggerPivot")
    have = set(group.values())
    gates["G7_groups"] = {"pass": all(n in have for n in need), "need": need, "have": sorted(have)}
    ok = all(g["pass"] for g in gates.values())
    res = {"id": spec["id"], "pass": ok, "gates": gates, "rest": rest, "motion": mres, "checks": checks,
           "seconds": round(secs, 1)}
    json.dump(res, open(a.out, "w", encoding="utf-8"), indent=1)
    for k, g in gates.items():
        print("[cqa] %-14s %s %s" % (k, "PASS" if g["pass"] else "FAIL",
                                     {kk: vv for kk, vv in g.items() if kk not in ("pass", "collisions", "same_group_overlaps")}
                                     if k not in ("G2_rest",) else len(g["collisions"])))
    print("[cqa] %s %s (%d checks, %.0f s)" % (spec["id"], "PASS" if ok else "FAIL", checks, res["seconds"]))


if __name__ == "__main__":
    main()

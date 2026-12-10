"""Mechanical QA of a catalogue reel (build_family.py output): interference at rest and in motion.

    python -I cad/family_qa.py PARTS_DIR OUT.json [--spec SPEC] [--batch]

Overlaps are exact: the common volume of the B-rep solids (OCC boolean), > 0.05 mm^3 = a collision, a smaller
non-zero one = a touching contact (as cad/interference.py of the V0.4 benchmark). The boolean runs only where the
parts' sampled surfaces say they may meet: each part is tessellated (0.05 mm chord) and its triangles split until no
edge is longer than 0.8 mm, so every point of the surface lies within 0.46 mm of a sample (vertices and centroids,
each with the surface's exact normal). Two surfaces that cross therefore come within ~0.92 mm of each other's
samples; a pair is sent to the boolean when its samples come within 0.15 mm, or when a sample of one part within
1 mm of the other lies less than 0.1 mm in front of the other's surface (signed along the nearest sample's normal),
or when one part's box lies inside the other's and its nearest sample is behind the other's surface (one part
inside another). All other pairs are apart by the samples and need no boolean (the slow part: a boolean took
seconds to minutes per pair against the body). Clearances are the nearest sample distance (an upper bound, within
~0.5 mm of the true distance), and the nearest pair of each motion is measured again exactly (BRepExtrema).

1. Rest: every pair of parts whose boxes come within 0.5 mm (with --batch only parts of different moving groups:
   catalogue batches after stage 1, whose same-group joins are the stage-1 models' by design).
2. Motion: the reel's moving groups (parts by pivot) are moved the way the reel works; every pair of parts that
   moved differently is checked (so a spool shifted along its stroke is checked against a turned rotor too):
   - crank (HandlePivot): a full turn about the drive axis X;
   - spinning: spool over its stroke (+Y: the generator's rest is the spool fully back, the roller 1.5 mm behind
     the front lip), rotor + bail a full turn at both stroke ends, the bail opening (BailAxis through BailPivot,
     BailOpenSign, to the generator's BailOpenDeg or the base spec's open angle) at both stroke ends, the free-spool rear knob and lever;
   - baitcaster / centrepin: spool (with the centrepin's handles) a full turn about X, the level-wind guide across
     its travel, the thumb bar pressed, the star drag turned.
"""
import argparse
import glob
import json
import os
import sys
import time

import numpy as np
from scipy.spatial import cKDTree
from scipy.spatial.transform import Rotation

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from build123d import Axis, Location, Vector  # noqa: E402

from cad.family_game import MERGE  # noqa: E402
from cad.game_reel import mesh_at, read_brep  # noqa: E402
from cad.reel_common import common_volume, min_distance  # noqa: E402

TOL_V = 0.05
H_EDGE = 0.8          # samples: triangles split until no edge is longer, so any surface point is within 0.46 mm
NEAR = 1.0            # crossing surfaces come within 2 x 0.46 mm of each other's samples
TOUCH = 0.15          # samples this close: always the boolean
FRONT = 0.1           # a near sample less than this in front of the other surface: the boolean
FINE_CHORD = 0.02     # dense clearance: tessellation chord, then edges split to FINE_H in the meeting region
FINE_H = 0.25
FINE_SLACK = 0.13     # the farthest a surface point lies from its nearest dense sample
FINE_NEAR = 1.0       # pairs whose samples come this close get the dense clearance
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


def samples(V, T, N, h=H_EDGE):
    """Points and unit normals on the tessellation: triangles bisected across their longest edge until no edge is
    longer than h; the vertices (normals from the surface) and centroids of the result."""
    tri, nrm = V[T], N[T]
    out_t, out_n = [], []
    while len(tri):
        e = np.stack([np.linalg.norm(tri[:, 1] - tri[:, 0], axis=1), np.linalg.norm(tri[:, 2] - tri[:, 1], axis=1),
                      np.linalg.norm(tri[:, 0] - tri[:, 2], axis=1)], 1)
        long = e.max(1) > h
        out_t.append(tri[~long])
        out_n.append(nrm[~long])
        tri, nrm, e = tri[long], nrm[long], e[long]
        if not len(tri):
            break
        idx = (np.arange(3)[None, :] + e.argmax(1)[:, None]) % 3          # longest edge first: (0, 1)
        tri = np.take_along_axis(tri, idx[:, :, None], 1)
        nrm = np.take_along_axis(nrm, idx[:, :, None], 1)
        m = (tri[:, 0] + tri[:, 1]) / 2
        mn = nrm[:, 0] + nrm[:, 1]
        mn /= np.maximum(np.linalg.norm(mn, axis=1), 1e-12)[:, None]
        tri = np.concatenate([np.stack([tri[:, 0], m, tri[:, 2]], 1), np.stack([m, tri[:, 1], tri[:, 2]], 1)])
        nrm = np.concatenate([np.stack([nrm[:, 0], mn, nrm[:, 2]], 1), np.stack([mn, nrm[:, 1], nrm[:, 2]], 1)])
    tri, nrm = np.concatenate(out_t), np.concatenate(out_n)
    cn = nrm.sum(1)
    cn /= np.maximum(np.linalg.norm(cn, axis=1), 1e-12)[:, None]
    P = np.concatenate([tri.reshape(-1, 3), tri.mean(1)])
    Q = np.concatenate([nrm.reshape(-1, 3), cn])
    _, keep = np.unique(np.round(P, 4), axis=0, return_index=True)
    return P[keep], Q[keep]


def apply_dirs(N, tf):
    if tf is None or tf[0] != 'rot':
        return N
    _, p, ax, deg = tf
    a = np.array(ax, float)
    return Rotation.from_rotvec(a / np.linalg.norm(a) * np.radians(deg)).apply(N)


def inverse(tf):
    if tf is None:
        return None
    if tf[0] == 'rot':
        return ('rot', tf[1], tf[2], -tf[3])
    return ('shift', tuple(-np.array(tf[1], float)))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("parts")
    ap.add_argument("out")
    ap.add_argument("--spec")
    ap.add_argument("--batch", action="store_true",
                    help="skip the rest booleans of parts in one moving group (screws in their plate, the knob on its "
                         "axle: joined by design, checked on stage 1's models); they took half of each run")
    a = ap.parse_args()
    meta = json.load(open(os.path.join(a.parts, "parts.json"), encoding="utf-8"))
    spec = json.load(open(a.spec, encoding="utf-8")) if a.spec else {}
    pts = meta["_points"]
    t0 = time.time()
    shapes = {os.path.basename(f)[:-5]: read_brep(f) for f in glob.glob(os.path.join(a.parts, "*.brep"))}
    names = sorted(shapes)
    group = {n: MERGE.get(meta[n]["pivot"], meta[n]["pivot"]) for n in names}
    verts, norms, trees, boxes = {}, {}, {}, {}
    for n in names:
        V, T, N = mesh_at(shapes[n], 0.05, 0.3)
        verts[n], norms[n] = samples(V, T, N)
        trees[n] = cKDTree(verts[n])
        boxes[n] = (verts[n].min(0), verts[n].max(0))
    print("[qa] %d parts read and sampled in %.0f s (%d samples)" % (len(names), time.time() - t0,
                                                                     sum(len(v) for v in verts.values())), flush=True)
    stats = {"pairs": 0, "booleans": 0}
    fine_mesh = {}

    def fine_clear(x, tx, y, ty):
        """Clearance of two parts that come within FINE_NEAR on the samples, from dense samples where they meet:
        both tessellated at FINE_CHORD; the triangles that may hold a point within FINE_NEAR of the other part
        (their centroid within FINE_NEAR + 0.5 + their radius of its coarse samples, which lie within 0.46 mm of
        every point of it) split to FINE_H edges; from each sample of one part, the distance to the tangent plane at
        the other's nearest sample, never taken below the plain point distance less FINE_SLACK (so off an edge it
        errs at most FINE_SLACK low). The sampled clearance is an upper bound up to ~0.5 mm too high and the boolean
        sees no gap: a 0.005 mm rub of the rotor's arm root on the housing passed both. (The meeting region was
        first picked by the triangles' vertices inside the parts' common box: a flat face's large triangles have
        none there, so the level wind's guide against the frame came out empty at some poses.)"""
        pts_ = {}
        for n, tf in ((x, tx), (y, ty)):
            if n not in fine_mesh:
                V, T, N = mesh_at(shapes[n], FINE_CHORD, 0.2)
                tri = V[T]
                c = tri.mean(1)
                fine_mesh[n] = (V, T, N, c, np.linalg.norm(tri - c[:, None], axis=2).max(1))
            V, T, N, c, r = fine_mesh[n]
            pts_[n] = (apply_pts(V, tf), T, apply_dirs(N, tf), apply_pts(c, tf), r)
        S_ = []
        for n, m, tm in ((x, y, ty), (y, x, tx)):
            V, T, N, c, r = pts_[n]
            cm = apply_pts(c, inverse(tm))                     # centroids in the other part's rest frame
            reach = r + FINE_NEAR + 0.5
            lo, hi = boxes[m]
            sel = np.all((cm + reach[:, None] >= lo) & (cm - reach[:, None] <= hi), axis=1)
            if sel.any():
                idx = np.flatnonzero(sel)
                d, _ = trees[m].query(cm[idx])
                sel[idx[d > reach[idx]]] = False
            if not sel.any():
                return None
            S_.append(samples(V, T[sel], N, FINE_H))
        best = 1e9
        for (Pa, _), (Pb, Nb) in ((S_[0], S_[1]), (S_[1], S_[0])):
            d, i = cKDTree(Pb).query(Pa)
            plane = np.abs(np.einsum('ij,ij->i', Pa - Pb[i], Nb[i]))
            best = min(best, float(np.maximum(plane, d - FINE_SLACK).min()))
        return best

    def near_test(x, P, y):
        """x's sample points P (in y's rest frame) against y: (nearest distance or None when beyond 3 mm, may they
        meet: run the boolean)."""
        lo, hi = boxes[y]
        sel = np.all((P >= lo - 3.0) & (P <= hi + 3.0), axis=1)
        if not sel.any():
            return None, False
        stats["pairs"] += 1
        Ps = P[sel]
        d, i = trees[y].query(Ps, k=1)
        j = int(d.argmin())
        dmin = float(d[j])
        if dmin < TOUCH:
            return dmin, True
        near = d < NEAR
        if near.any():
            sd = np.einsum('ij,ij->i', Ps[near] - verts[y][i[near]], norms[y][i[near]])
            return dmin, bool(sd.min() < FRONT)
        if sel.all() and np.all(P.min(0) >= lo) and np.all(P.max(0) <= hi):
            return dmin, bool(np.dot(Ps[j] - verts[y][i[j]], norms[y][i[j]]) < 0)
        return dmin, False

    # ---------------------------------------------------------------- 1. rest
    rest = []
    rest_fine = [1e9, None, None]
    for i, x in enumerate(names):
        for y in names[i + 1:]:
            if apart(boxes[x], boxes[y], 0.5) or (a.batch and group[x] == group[y]):
                continue
            d, meet = near_test(x, verts[x], y)
            if d is None:
                continue
            v = 0.0
            if meet:
                stats["booleans"] += 1
                v = common_volume(shapes[x], shapes[y])
            fine = None
            if v <= TOL_V and d < FINE_NEAR and group[x] != group[y]:
                fine = fine_clear(x, None, y, None)
            if v > 0 or d < 0.02 or (fine is not None and fine < 0.1):
                rest.append({"a": x, "b": y, "overlap_mm3": round(v, 3), "clearance_mm": round(d, 3),
                             "fine_clearance_mm": None if fine is None else round(fine, 3),
                             "kind": "collision" if v > TOL_V else "contact",
                             "same_group": group[x] == group[y]})
            if fine is not None and fine < rest_fine[0]:
                rest_fine[:] = [fine, x, y]
    print("[qa] rest: %d pairs listed (%.0f s); dense clearance between groups %s" % (
        len(rest), time.time() - t0, "-" if rest_fine[1] is None else "%.3f mm %s-%s" % tuple(rest_fine)), flush=True)

    # ---------------------------------------------------------------- 2. motion
    gen = spec.get("generator", "")
    spinning = gen == "reel_spin_family"
    motions = []          # (label, [ {group: transform} ])
    if "HandlePivot" in pts:
        motions.append(("crank turn", [{"HandlePivot": ('rot', pts["HandlePivot"], (1, 0, 0), d)}
                                       for d in range(30, 360, 30)]))
    if spinning:
        stroke = meta["_meta"]["real"].get("stroke_mm") or spec.get("derive", {}).get("stroke_mm")
        if not stroke:
            base = json.load(open(os.path.join(HERE, spec["base_spec"]), encoding="utf-8"))
            stroke = base["gear"]["oscillation_stroke"] * meta["_meta"]["scale"]
        ends = [0.0, float(stroke)]
        motions.append(("oscillation 0..%.1f mm" % stroke,
                        [{"SpoolPivot": ('shift', (0, stroke * k / 4, 0))} for k in range(1, 5)]))
        motions.append(("rotor turn x stroke",
                        [{"RotorPivot": ('rot', (0, 0, 0), (0, 1, 0), d), "BailPivot": ('rot', (0, 0, 0), (0, 1, 0), d),
                          **({"SpoolPivot": ('shift', (0, e, 0))} if e else {})}
                         for e in ends for d in range(20, 360, 20)]))
        if "BailPivot" in pts:
            base = json.load(open(os.path.join(HERE, spec["base_spec"]), encoding="utf-8"))
            ob = pts.get("BailOpenDeg") or base.get("bail", {}).get("open_angle_deg", 130.0)   # the family's stop
            sg = pts.get("BailOpenSign", 1.0)
            motions.append(("bail open 0..%d deg x stroke" % ob,
                            [{"BailPivot": ('rot', pts["BailPivot"], (1, 0, 0), sg * d),
                              **({"SpoolPivot": ('shift', (0, e, 0))} if e else {})}
                             for e in ends for d in range(10, int(ob) + 1, 20)]))
        if "RearKnobPivot" in pts:
            motions.append(("rear knob turn", [{"RearKnobPivot": ('rot', pts["RearKnobPivot"], (0, 1, 0), d)}
                                               for d in (60, 120, 180, 240, 300)]))
        if "LeverPivot" in pts:
            motions.append(("free-spool lever throw", [{"LeverPivot": ('rot', pts["LeverPivot"], (1, 0, 0), d)}
                                                       for d in (-20, -10, 10, 20)]))
    elif "SpoolPivot" in pts:
        motions.append(("spool turn", [{"SpoolPivot": ('rot', pts["SpoolPivot"], (1, 0, 0), d)}
                                       for d in range(20, 360, 20)]))
    if "LineGuidePivot" in pts:
        tr = pts.get("LevelWindTravel", 10.0) / 2
        motions.append(("level wind travel", [{"LineGuidePivot": ('shift', (s, 0, 0))}
                                              for s in (-tr, -tr / 2, tr / 2, tr)]))
    if "ThumbBarPivot" in pts:
        motions.append(("thumb bar press", [{"ThumbBarPivot": ('rot', pts["ThumbBarPivot"], (1, 0, 0), d)}
                                            for d in (-4, -8)]))
    if "StarPivot" in pts:
        motions.append(("star turn", [{"StarPivot": ('rot', pts["StarPivot"], (1, 0, 0), d)} for d in (18, 36, 54)]))

    mres, checks = [], 0
    for label, poses in motions:
        worst, clear, hits, near = 0.0, 1e9, [], None
        cand = {}                                   # pair -> (sampled d, x, tf x, y, tf y): its closest pose
        tm0, nb, tb = time.time(), 0, 0.0
        moved_groups = set()
        for pose in poses:
            moved_groups |= set(pose)
            tf = {n: pose.get(group[n]) for n in names}
            mp = {n: apply_pts(verts[n], tf[n]) for n in names if tf[n] is not None}
            mb = {n: (mp[n].min(0), mp[n].max(0)) for n in mp}
            mv = {}
            for i, x0 in enumerate(names):
                for y0 in names[i + 1:]:
                    if tf[x0] == tf[y0]:
                        continue                 # moved together (or both at rest)
                    # x is a moved part (fresh names: swapping the loop's own variable dropped the rest of x0's
                    # pairs after the first swap, so stage 1's motion QA never compared e.g. the rotor with the body)
                    x, y = (y0, x0) if tf[x0] is None else (x0, y0)
                    bx = mb[x]
                    by = mb[y] if y in mb else boxes[y]
                    if apart(bx, by, 3.0):
                        continue
                    # x's points into y's rest frame (undo y's own move when it moved too)
                    P = mp[x] if tf[y] is None else apply_pts(mp[x], inverse(tf[y]))
                    d, meet = near_test(x, P, y)
                    if d is None:
                        continue
                    if d < clear:
                        clear, near = d, (x, tf[x], y, tf[y])
                    if d < FINE_NEAR and d < cand.get((x, y), (1e9,))[0]:
                        cand[(x, y)] = (d, x, tf[x], y, tf[y])
                    if not meet:
                        continue
                    checks += 1
                    nb += 1
                    t1 = time.time()
                    for n in (x, y):
                        if n not in mv:
                            mv[n] = apply_shape(shapes[n], tf[n])
                    v = common_volume(mv[x], mv[y])
                    tb += time.time() - t1
                    if v > TOL_V:
                        worst = max(worst, v)
                        hits.append({"a": x, "b": y, "pose": {g: [t[0]] + [list(map(float, q)) if isinstance(q, (list, tuple))
                                                                      else float(q) for q in t[1:]]
                                                              for g, t in pose.items()},
                                     "overlap_mm3": round(v, 3)})
        exact = None
        te = time.time()
        if near is not None and not hits:          # the nearest pair found on the mesh: its exact B-rep distance
            x, tx, y, ty = near
            exact = round(min_distance(apply_shape(shapes[x], tx), apply_shape(shapes[y], ty)), 3)
        te = time.time() - te
        tf0 = time.time()
        hit_pairs = {(h["a"], h["b"]) for h in hits}
        fine, fine_pair = None, None
        for (px, py_), (_, x, tx, y, ty) in cand.items():
            if (px, py_) in hit_pairs:
                continue
            f = fine_clear(x, tx, y, ty)
            if f is not None and (fine is None or f < fine):
                fine, fine_pair = f, [x, y]
        tf0 = time.time() - tf0
        mres.append({"motion": label, "groups": sorted(moved_groups), "poses": len(poses), "collisions": len(hits),
                     "worst_overlap_mm3": round(worst, 3),
                     "min_clearance_mesh_mm": round(clear, 3) if clear < 1e9 else None,
                     "nearest_pair": [near[0], near[2]] if near else None, "nearest_exact_mm": exact,
                     "fine_clearance_mm": None if fine is None else round(fine, 3), "fine_pair": fine_pair,
                     "hits": hits[:16], "booleans": nb,
                     "seconds": {"all": round(time.time() - tm0, 1), "booleans": round(tb, 1), "exact": round(te, 1),
                                 "fine": round(tf0, 1)}})
        print("[qa] %-34s collisions %d, worst %.2f mm3, nearest %s %s mesh / %s exact (%.0f s: %d booleans %.0f s, "
              "exact %.0f s)" % (label, len(hits), worst, "-".join([near[0], near[2]]) if near else "-",
                                 round(clear, 3) if clear < 1e9 else "-", exact, time.time() - tm0, nb, tb, te), flush=True)
        if fine is not None:
            print("[qa]     dense clearance %.3f mm %s (%.0f s)" % (fine, "-".join(fine_pair), tf0), flush=True)
        if hits:
            pairs = {}
            for h in hits:
                k = "%s-%s" % (h["a"], h["b"])
                pairs[k] = max(pairs.get(k, 0.0), h["overlap_mm3"])
            print("[qa]     hits: " + ", ".join("%s %.1f" % kv for kv in sorted(pairs.items())), flush=True)
    res = {"parts": names, "rest": rest, "motion": mres, "checks": checks, "seconds": round(time.time() - t0, 1),
           "clearance_method": "mesh: nearest sample (vertices and centroids of 0.05 mm tessellations split to edges <= 0.8 mm); exact: BRepExtrema for the nearest pair of each motion (when it has no collision)",
           "boolean_filter": "B-rep boolean only for pairs whose samples come within 0.15 mm, have a sample within 1 mm less than 0.1 mm in front of the other surface, or lie inside the other's box behind its surface",
           "pairs_sampled": stats["pairs"], "rest_booleans": stats["booleans"],
           "rest_same_group": "skipped (--batch)" if a.batch else "checked",
           "rest_collisions": sum(1 for r in rest if r["kind"] == "collision"),
           "motion_collisions": sum(m["collisions"] for m in mres),
           "rest_fine_clearance_mm": None if rest_fine[1] is None else [round(rest_fine[0], 3)] + rest_fine[1:],
           "min_fine_clearance_mm": min([f for f in [rest_fine[0] if rest_fine[1] else None] +
                                         [m["fine_clearance_mm"] for m in mres] if f is not None], default=None),
           "fine_method": "dense samples (0.02 mm tessellation, edges <= 0.25 mm where two parts meet): distance to "
                          "the tangent plane at the nearest sample, never below the point distance less 0.13 mm"}
    json.dump(res, open(a.out, "w", encoding="utf-8"), indent=1)
    for r in rest:
        print("[qa] rest %-16s %-16s %s %.3f mm3 / %.3f mm%s" % (r["a"], r["b"], r["kind"], r["overlap_mm3"],
                                                                 r["clearance_mm"], " (same group)" if r["same_group"] else ""))
    print("[qa] %d rest collisions, %d motion collisions, %d boolean checks, %.0f s" % (
        res["rest_collisions"], res["motion_collisions"], checks, res["seconds"]))


if __name__ == "__main__":
    main()

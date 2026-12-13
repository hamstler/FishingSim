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

from cad.rod_glb import smooth_normals, write_assembly, write_part  # noqa: E402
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
    "shrink": {"baseColorFactor": [0.025, 0.025, 0.027, 1], "metallicFactor": 0.0, "roughnessFactor": 0.6},
    "blank_tip": {"baseColorFactor": [0.9, 0.45, 0.1, 1], "metallicFactor": 0.0, "roughnessFactor": 0.25},
}


def materials_for(spec):
    """The GLB's materials: the defaults with the spec's own colours (catalogue rods: spec["materials"])."""
    out = {k: dict(v) for k, v in MATERIALS.items()}
    for k, v in spec.get("materials", {}).items():
        out.setdefault(k, {}).update(v)
    return out


def tessellate(solid, tol, ang):
    """Meshes the solid (OCC keeps a shape's first triangulation and ignores coarser requests: dropped first) and
    gives every vertex the B-rep surface's own normal at its UV point. Normals averaged from OCC's long thin
    triangles strayed up to 20 degrees on the lofted whippings and shaded smooth surfaces as lumps.
    Returns (V mm, T, N)."""
    from OCP.BRep import BRep_Tool
    from OCP.BRepGProp import BRepGProp_Face
    from OCP.BRepMesh import BRepMesh_IncrementalMesh
    from OCP.BRepTools import BRepTools
    from OCP.gp import gp_Pnt, gp_Vec
    from OCP.TopAbs import TopAbs_REVERSED
    from OCP.TopLoc import TopLoc_Location
    BRepTools.Clean_s(solid.wrapped)
    BRepMesh_IncrementalMesh(solid.wrapped, tol, True, ang, True)     # relative, as build123d meshes
    Vs, Ts, Ns, off = [], [], [], 0
    pnt, vec = gp_Pnt(), gp_Vec()
    for f in solid.faces():
        loc = TopLoc_Location()
        tri = BRep_Tool.Triangulation_s(f.wrapped, loc)
        if tri is None:
            continue
        trsf = loc.Transformation()
        nn = tri.NbNodes()
        V = np.empty((nn, 3))
        N = np.zeros((nn, 3))
        prop = BRepGProp_Face(f.wrapped)
        has_uv = tri.HasUVNodes()
        for i in range(1, nn + 1):
            q = tri.Node(i).Transformed(trsf)
            V[i - 1] = (q.X(), q.Y(), q.Z())
            if has_uv:
                uv = tri.UVNode(i)
                prop.Normal(uv.X(), uv.Y(), pnt, vec)
                v = vec.Transformed(trsf)
                N[i - 1] = (v.X(), v.Y(), v.Z())
        rev = f.wrapped.Orientation() == TopAbs_REVERSED
        T = np.array([tri.Triangle(i).Get() for i in range(1, tri.NbTriangles() + 1)], np.int64) - 1
        if rev:
            T = T[:, ::-1]
        # where the surface gives no normal (a pole, no UV) take the area-weighted one
        fn = np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]])
        aw = np.zeros_like(V)
        for k in range(3):
            np.add.at(aw, T[:, k], fn)
        ln = np.linalg.norm(N, axis=1)
        bad = ln < 1e-12
        N[bad] = aw[bad]
        N /= np.maximum(np.linalg.norm(N, axis=1), 1e-20)[:, None]
        # BRepGProp_Face follows the face's orientation; make sure it points the way the triangles do
        if np.einsum("ij,ij->", aw, N) < 0:
            N = -N
        Vs.append(V)
        Ts.append(T + off)
        Ns.append(N)
        off += nn
    return np.vstack(Vs), np.vstack(Ts).astype(np.uint32), np.vstack(Ns)

def simplify(P, tol):
    """Douglas-Peucker on an open polyline of (r, y)."""
    P = np.asarray(P, float)
    if len(P) < 3:
        return P
    a, b = P[0], P[-1]
    d = b - a
    ln = np.linalg.norm(d)
    dist = np.abs(d[0] * (P[:, 1] - a[1]) - d[1] * (P[:, 0] - a[0])) / ln if ln > 1e-12 else np.linalg.norm(P - a, axis=1)
    i = int(np.argmax(dist))
    if dist[i] <= tol:
        return np.array([a, b])
    return np.vstack([simplify(P[:i + 1], tol)[:-1], simplify(P[i:], tol)])


def lathe_mesh(profile, n, tol, corner_deg=35.0):
    """A closed (r, y) profile turned about +Y into a mesh with n segments round: the profile is split at corners
    (> corner_deg) into smooth runs, each simplified to tol and given its own vertices (sharp edges stay sharp,
    normals inside a run are a clean lathe's). Faces point outwards."""
    P = [tuple(map(float, p)) for p in profile]
    if np.hypot(P[0][0] - P[-1][0], P[0][1] - P[-1][1]) > 1e-9:
        P.append(P[0])
    P = np.array(P)
    seg = np.diff(P, axis=0)
    keep = np.linalg.norm(seg, axis=1) > 1e-9
    P = np.vstack([P[:1], P[1:][keep]])
    m = len(P) - 1                                   # closed: P[m] == P[0]
    corners = [0]
    for i in range(1, m):
        u, v = P[i] - P[i - 1], P[i + 1] - P[i]
        c = np.dot(u, v) / (np.linalg.norm(u) * np.linalg.norm(v))
        if math.degrees(math.acos(max(-1.0, min(1.0, c)))) > corner_deg:
            corners.append(i)
    corners.append(m)
    ph = np.linspace(0, 2 * math.pi, n, endpoint=False)
    Vs, Ts, off = [], [], 0
    for a, b in zip(corners[:-1], corners[1:]):
        run = simplify(P[a:b + 1], tol)
        k = len(run)
        r, y = run[:, 0][:, None], run[:, 1][:, None]
        V = np.stack([r * np.sin(ph), np.repeat(y, n, 1), -r * np.cos(ph)], axis=2).reshape(-1, 3)
        T = []
        for i in range(k - 1):
            for j in range(n):
                j2 = (j + 1) % n
                p0, p1, p2, p3 = i * n + j, i * n + j2, (i + 1) * n + j, (i + 1) * n + j2
                if run[i, 0] > 1e-9:
                    T.append((p0, p2, p1))
                if run[i + 1, 0] > 1e-9:
                    T.append((p1, p2, p3))
        if not T:
            continue                                  # a run along the axis
        Vs.append(V)
        Ts.append(np.array(T, np.int64) + off)
        off += len(V)
    V, T = np.vstack(Vs), np.vstack(Ts)
    vol = np.einsum("ij,ij->i", V[T[:, 0]], np.cross(V[T[:, 1]], V[T[:, 2]])).sum()
    if vol < 0:
        T = T[:, ::-1]
    fn = np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]])
    N = np.zeros_like(V)
    for c in range(3):
        np.add.at(N, T[:, c], fn)
    N /= np.maximum(np.linalg.norm(N, axis=1), 1e-20)[:, None]
    return V, T.astype(np.uint32), N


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


def write_game(path, spec, rod, game_mesh, textures=None):
    """Rod > Handle (meshes by material), Seg0..Seg9 at their joints (meshes in the section's frame, the guide
    points), the mount empties. textures: the shared texture folder (rod_textures.py) -> UVs, tangents and textured
    materials (rod_uv.texture_tree), pictures referenced relative to the GLB."""
    def merged(lst):
        offs = np.cumsum([0] + [len(P) for P, _, _ in lst[:-1]])
        return (np.vstack([P for P, _, _ in lst]), np.vstack([T + o for (_, T, _), o in zip(lst, offs)]),
                np.vstack([N for _, _, N in lst]))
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
    for k in ("RodRoot", "ReelMount", "GripPoint", "RearGripPoint", "RodBendReference"):
        if k in pts:
            kids.append(empt(k, pts[k]))
            if k in ("GripPoint", "RearGripPoint") and getattr(rod, "grip", None):
                kids[-1]["extras"] = {"grip": rod.grip} if k == "GripPoint" else {"hand": "rear"}
    tree = {"name": spec["id"], "children": kids,
            "extras": {"generator": spec["generator"], "generator_version": spec["generator_version"],
                       "section_length_m": rod.section / 1000, **({"grip": rod.grip} if getattr(rod, "grip", None) else {})}}
    materials = materials_for(spec)
    if textures:
        from cad.rod_uv import texture_tree
        prefix = os.path.relpath(textures, os.path.dirname(os.path.abspath(path))).replace("\\", "/") + "/"
        tree, materials = texture_tree(tree, materials, spec, prefix)
    return write_assembly(path, tree, materials)


BUDGET_KEYS = ("hero", "lod1", "lod2", "lod3")
# Budgets (spec["budgets"]) are met by coarsening the guide train, never the handle, seat or blank: in first person the
# eye is at the reel, and a guide's size on screen falls with its distance from there.
NEAR_MM = 600.0           # guides within this of the seat centre keep their tolerance at every level
M_STEPS = (0.0, 0.25, 0.5, 0.75, 1.0, 1.5, 2.0, 3.0, 4.0, 6.0)
K_MAX = 16.0              # at most 16x the level's linear tolerance (angular x4, at most 1.3 rad)
# The rings and frames are what a guide is seen by: round rings went octagonal at k 3.6 (close-ups of the last guide
# and the tip-top, 2026-12-09), while the whippings' and resin's lofts carry most of the triangles. Their share of m:
RING_WEIGHT = 0.3         # *_Frame, *_Insert, TipTop_*: k = 1 + 0.3 m w, angular at most RING_ANG
RING_ANG = 0.9
DROP_ORDER = ("_Resin", "_WhipTrim", "_Insert", "_Whip", "_Frame")   # when even M_STEPS[-1] is over (P)


def scalable(name):
    return name.startswith("Guide") or name.startswith("TipTop_")


def level_tol(name, p, lv, tess):
    gt, ga = lv["game_small"] if p.material in tess["small_materials"] else lv["game"]
    return tuple(lv.get("overrides", {}).get(name, (gt, ga)))


def level_mesh(rod, name, p, lv, tol, cache):
    """(V mm, T, N) of a part on a level at tolerance tol = (linear mm, angular rad); lathed parts ignore tol.
    Cached, so the budget search and the build mesh each part and tolerance once."""
    if lv.get("lathe") and name in rod.profiles:
        key = (name, "lathe", lv["lathe"]["segments"], lv["lathe"]["tol"])
        if key not in cache:
            cache[key] = lathe_mesh(rod.profiles[name], lv["lathe"]["segments"], lv["lathe"]["tol"])
        return cache[key]
    proxy = bool(lv.get("proxies")) and name in rod.proxies
    key = (name, proxy, round(tol[0], 4), round(tol[1], 4))
    if key not in cache:
        cache[key] = tessellate(rod.proxies[name] if proxy else p.solid, tol[0], tol[1])
    return cache[key]


def ring_part(name):
    return name.startswith("TipTop_") or name.endswith("_Frame") or name.endswith("_Insert")


def tol_at(base, w, m, name=""):
    if ring_part(name):
        k = min(K_MAX, 1.0 + RING_WEIGHT * m * w)
        return (base[0] * k, min(max(base[1], RING_ANG), base[1] * math.sqrt(k)))
    k = min(K_MAX, 1.0 + m * w)
    return (base[0] * k, min(1.3, base[1] * math.sqrt(k)))


def fit_budgets(spec, rod, parts, levels, cache):
    """Per level with a budget: if the level as specified is over it, every guide and tip-top part's tolerance is
    multiplied by k = 1 + m x w, w = (distance from the seat centre - NEAR_MM) / NEAR_MM (0 when nearer), with the
    smallest m of M_STEPS that fits; if the last step is still over, guide parts are left out, farthest guide first,
    in DROP_ORDER. A rod within budget is meshed exactly as before.
    Returns per level {"tol": {name: (lin, ang)}, "drop": [names], "m": m, "triangles": n, "budget": b}."""
    tess = spec["tessellation"]
    budgets = spec.get("budgets") or {}
    out = []
    for li, lv in enumerate(levels):
        budget = budgets.get(BUDGET_KEYS[li]) if li < len(BUDGET_KEYS) else None
        res = {"tol": {}, "drop": [], "m": 0.0, "triangles": None, "budget": budget}
        out.append(res)
        if not isinstance(budget, (int, float)):
            continue
        fixed, scal = 0, []
        for n, p in parts.items():
            if any(fnmatch.fnmatch(n, pat) for pat in lv.get("drop", [])):
                continue
            base = level_tol(n, p, lv, tess)
            if scalable(n) and not (lv.get("lathe") and n in rod.profiles):
                scal.append((n, p, base, max(0.0, (p.y - rod.seat_y - NEAR_MM) / NEAR_MM)))
            else:
                fixed += len(level_mesh(rod, n, p, lv, base, cache)[1])

        def total(m, drop=()):
            return fixed + sum(len(level_mesh(rod, n, p, lv, tol_at(b, w, m, n), cache)[1])
                               for n, p, b, w in scal if n not in drop)

        m = M_STEPS[0]
        for m in M_STEPS:
            if total(m) <= budget:
                break
        drop = []
        if total(m) > budget:
            for suffix in DROP_ORDER:
                # farthest guide first, the tip-top last: LOD2 keeps only frames, and the highest one was always
                # TipTop_Frame (23 rods of V0.4.1 lost the tip-top; a missing intermediate guide reads less)
                for n, p, b, w in sorted(scal, key=lambda s: (s[0].startswith("TipTop_"), -s[1].y)):
                    if n.endswith(suffix):
                        drop.append(n)
                        if total(m, drop) <= budget:
                            break
                if total(m, drop) <= budget:
                    break
        res.update(m=m, drop=drop, triangles=total(m, drop),
                   tol={n: tol_at(b, w, m, n) for n, p, b, w in scal})
        if m > 0 or drop:
            print("[rod] budget %s %d: guide train m=%.2f (k up to %.1f), %d parts left out, %d triangles"
                  % (BUDGET_KEYS[li], budget, m, max([1.0] + [min(K_MAX, 1 + m * w) for *_, w in scal]),
                     len(drop), res["triangles"]), flush=True)
    return out


def main():
    spec_path, out = sys.argv[1], sys.argv[2]
    game = "--no-game" not in sys.argv
    master = "--no-master" not in sys.argv        # catalogue builds: game GLB + LODs only, no per-part masters
    textures = sys.argv[sys.argv.index("--textures") + 1] if "--textures" in sys.argv else None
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
    cache = {}
    fit = fit_budgets(spec, rod, parts, levels, cache) if game else [{"tol": {}, "drop": []} for _ in levels]
    for name, p in parts.items():
        if master:
            V, T, Nm = tessellate(p.solid, mt, ma)
            n = write_part(os.path.join(pdir, name + ".glb"), name, V, T, Nm)
        else:
            n = 0
        bb = p.solid.bounding_box()
        seg = rod.segment_of(p.y)
        manifest[name] = {"material": p.material, "section": seg, "y": round(p.y, 2), "valid": bool(p.solid.is_valid),
                          "volume_mm3": round(p.solid.volume, 2), "triangles_master": n,
                          "bbox_mm": [[round(v, 2) for v in bb.min], [round(v, 2) for v in bb.max]]}
        manifest[name].update({k: v for k, v in p.meta.items()})
        if game:
            for li, lv in enumerate(levels):
                if any(fnmatch.fnmatch(name, pat) for pat in lv.get("drop", [])) or name in fit[li]["drop"]:
                    continue
                tol = fit[li]["tol"].get(name) or level_tol(name, p, lv, tess)
                Vg, Tg, Ng = level_mesh(rod, name, p, lv, tol, cache)
                base = 0.0 if seg < 0 else rod.blank0 + seg * rod.section
                P = (Vg - np.array([0.0, base, 0.0])) * 0.001
                if li > 0 and not (lv.get("lathe") and name in rod.profiles):
                    # coarse OCC meshes of the LODs: long slivers across a curved patch shade in streaks with the
                    # surface's own normals (the lower grip and seat on LOD1); the welded, area-averaged ones look
                    # calmer there. Hero (li 0) keeps the surface normals.
                    P, Ng, Tg = smooth_normals(P, Tg, 40.0)
                manifest[name]["triangles_game" + lv["suffix"]] = int(len(Tg))
                meshes[li].setdefault((seg, p.material), []).append((P, Tg, Ng))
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
        sec_tris[seg] = sec_tris.get(seg, 0) + sum(len(T) for _, T, _ in lst)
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
            "budget_fit": {BUDGET_KEYS[i]: {"budget": f.get("budget"), "m": f.get("m"), "left_out": f["drop"],
                                            "triangles": f.get("triangles")}
                           for i, f in enumerate(fit) if i < len(BUDGET_KEYS)},
            "guide_moves": rod.guide_moves, "catalog": spec.get("catalog"), "bend": spec.get("bend"),
            "game_rod_data": spec.get("game"), "grip": getattr(rod, "grip", None), "log": rod.log}
    st = spec["seat"]
    slot_len = (st["fixed_hood"]["y0"] + st["fixed_hood"]["depth"]) - (st["sliding_hood"]["y1"] - st["sliding_hood"]["depth"])
    info["reel_foot_fit"] = {"foot_length": st["foot"]["length"], "slot_to_slot": round(slot_len, 2),
                             "spare": round(slot_len - st["foot"]["length"], 2)}
    if game:
        info["triangles_game_lods"] = {}
        for lv, gm in zip(levels, meshes):
            n = write_game(os.path.join(out, spec["id"] + lv["suffix"] + ".glb"), spec, rod, gm, textures)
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

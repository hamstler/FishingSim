"""Grip points of a catalogue reel for the angler's hands: points in the game json, empty nodes in the GLB, and QA.

    python -I cad/reel_grip.py PARTS_DIR GAME.glb          one model (its json beside the GLB)
    python -I cad/reel_grip.py --all FAMILY_DIR [--only ID...]   every family/game/reel_*.glb; report in
                                                           FAMILY_DIR/renders/grip/report.md (+ report.json)

The points are measured on the exact B-rep parts (PARTS_DIR/*.brep, real mm), in the generator frame like every other
point of the json (metres there; Unity negates x):
    HandlePivot, HandleAxis   the crank's turning axis (unit vector pointing out to the crank's side, -X here).
                              Centrepin: the spool's axis in the plane where the handles stand (they turn with it).
    KnobPivot, KnobAxis       a point on the knob's own spin axis where the knob meets the crank arm; the axis points
                              from the arm to the knob's tip. Spinning reels keep the generator's KnobPivot (the arm's
                              end, a few mm into the arm's end boss). Centrepin: the handles on the spool's face.
    KnobPivot2, KnobAxis2     the second knob of a double handle (baitcasters) or the second centrepin handle.
    KnobGrip, KnobGrip2       the middle of the knob along its axis (where the fingertips pinch it).
    ThumbRest                 baitcasters: on top of the thumb bar (away from the foot, -Z), in the middle of its
                              width: where the right thumb presses it.
    RimGripPoint              centrepins: on the outer rim of the spool's front flange, on the foot's (the rod's)
                              side: where the fingers touch the rim to slow the spool. Body frame: it does not turn.
The json gets "grip": {category, knobs, knob_diameter_mm (widest across the axis), knob_thickness_mm (narrowest
across: a paddle knob's thickness), knob_length_mm (along the axis), crank_arm_mm (KnobPivot's distance from the
HandleAxis line: the radius the hand turns on), knob_offset_mm (KnobPivot - HandlePivot along HandleAxis), qa}.

The GLB gets empty nodes of the same names (KnobPivot*, KnobGrip*, HandlePivot, ThumbRest, RimGripPoint), children
of the group that moves them: the crank's (Crank; Spool on a centrepin), ThumbBar, Body for the rim point.

QA (gate 0.5 mm, the request's tolerance): an axis point lies within 0.5 mm of a turning axis the part's own B-rep
carries (a surface of revolution, cylinder, cone or torus, or a circular edge, parallel to the stated axis within
0.5 deg: the lathed knobs and hubs are revolutions with no circle edges); a
contact point within 0.5 mm of the part's faces; every GLB node's position equals its json point (1 um)."""
import argparse
import glob
import json
import math
import os
import struct
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from cad.game_reel import mesh_at, read_brep  # noqa: E402

GATE = 0.5           # mm
NODE_TOL = 1e-6      # m
# Shared with the reel-build-2 session: its cad/closed_grip.py (spincasts, ice reels) appends ThumbButtonPivot and
# TriggerGripPoint to GRIP_NODES and calls compute(parts_dir, game) -> (out, parent, grip, qa, dims). Tell that session
# before renaming GRIP_NODES or changing compute's signature or return value.
GRIP_NODES = ("HandlePivot", "KnobPivot", "KnobPivot2", "KnobGrip", "KnobGrip2", "ThumbRest", "RimGripPoint")


def grip_category(cat):
    c = (cat or "").lower()
    if c.startswith("baitcast"):
        return "baitcasting"
    if c.startswith("centerpin") or c.startswith("centrepin"):
        return "centerpin"
    if c.startswith("spincast") or c.startswith("underspin"):
        return "spincast"
    if c.startswith("ice"):
        return "ice"
    return "spinning"


# ------------------------------------------------------------------ geometry
def circle_lines(shape, axis, tol=0.05):
    """The turning axes the shape's own B-rep carries, parallel to `axis`: the axes of its surfaces of revolution,
    cylinders, cones, tori and spheres' and of its circular edges (the lathed knobs have no circle edges, their
    faces are revolutions). A list of (point on the line (mm), number of faces/edges on it), most first."""
    from OCP.BRepAdaptor import BRepAdaptor_Curve, BRepAdaptor_Surface
    from OCP.GeomAbs import (GeomAbs_Circle, GeomAbs_Cone, GeomAbs_Cylinder, GeomAbs_SurfaceOfRevolution,
                             GeomAbs_Torus)
    a = np.asarray(axis, float) / np.linalg.norm(axis)
    axes = []
    for f in shape.faces():
        s = BRepAdaptor_Surface(f.wrapped)
        t = s.GetType()
        if t == GeomAbs_SurfaceOfRevolution:
            axes.append(s.AxeOfRevolution())
        elif t == GeomAbs_Cylinder:
            axes.append(s.Cylinder().Axis())
        elif t == GeomAbs_Cone:
            axes.append(s.Cone().Axis())
        elif t == GeomAbs_Torus:
            axes.append(s.Torus().Axis())
    for e in shape.edges():
        c = BRepAdaptor_Curve(e.wrapped)
        if c.GetType() == GeomAbs_Circle:
            axes.append(c.Circle().Axis())
    pts = []
    for ax in axes:
        d = ax.Direction()
        if abs(d.X() * a[0] + d.Y() * a[1] + d.Z() * a[2]) < math.cos(math.radians(0.5)):
            continue
        p = ax.Location()
        q = np.array([p.X(), p.Y(), p.Z()])
        pts.append(q - np.dot(q, a) * a)
    lines = []
    for q in pts:
        for ln in lines:
            if np.linalg.norm(ln[0] / ln[1] - q) < tol:
                ln[0] += q
                ln[1] += 1
                break
        else:
            lines.append([q.copy(), 1])
    return sorted([(ln[0] / ln[1], ln[1]) for ln in lines], key=lambda t: -t[1])


def off_axis(p, lines, axis):
    """The distance (mm) of point p from the nearest of the lines (all parallel to axis), and that line's count."""
    a = np.asarray(axis, float) / np.linalg.norm(axis)
    p = np.asarray(p, float)
    pp = p - np.dot(p, a) * a
    best = (float("inf"), 0)
    for q, n in lines:
        d = float(np.linalg.norm(pp - q))
        if d < best[0]:
            best = (d, n)
    return best


def faces_of(shape):
    from build123d import Compound
    return Compound(shape.faces()).wrapped


def surface_point(shape, p):
    """The distance (mm) from p to the shape's faces (not its inside) and the nearest point on them."""
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeVertex
    from OCP.BRepExtrema import BRepExtrema_DistShapeShape
    from OCP.gp import gp_Pnt
    v = BRepBuilderAPI_MakeVertex(gp_Pnt(*[float(x) for x in p])).Vertex()
    d = BRepExtrema_DistShapeShape(v, faces_of(shape))
    d.Perform()
    q = d.PointOnShape2(1)
    return float(d.Value()), np.array([q.X(), q.Y(), q.Z()])


def solid_dist(shape, p):
    """The distance (mm) from p to the shape's material: 0 inside a solid."""
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeVertex
    from OCP.BRepExtrema import BRepExtrema_DistShapeShape
    from OCP.gp import gp_Pnt
    v = BRepBuilderAPI_MakeVertex(gp_Pnt(*[float(x) for x in p])).Vertex()
    best = float("inf")
    for so in solids_of(shape):
        if inside(so, p):
            return 0.0
        d = BRepExtrema_DistShapeShape(v, so.wrapped)
        d.Perform()
        best = min(best, float(d.Value()))
    return best


def inside(solid, p):
    from OCP.BRepClass3d import BRepClass3d_SolidClassifier
    from OCP.gp import gp_Pnt
    from OCP.TopAbs import TopAbs_IN
    for so in solids_of(solid):
        c = BRepClass3d_SolidClassifier(so.wrapped, gp_Pnt(*[float(x) for x in p]), 1e-6)
        if c.State() == TopAbs_IN:
            return True
    return False


def facing(solid, p, out_dir, step=0.3):
    """True when p is on a face of the solid turned towards out_dir: a step out is outside, a step in inside."""
    o = np.asarray(out_dir, float) / np.linalg.norm(out_dir)
    return (not inside(solid, p + step * o)) and inside(solid, p - step * o)


def solids_of(shape):
    return list(shape.solids()) or [shape]


def verts(shape, tol=0.03, ang=0.2):
    V, _, _ = mesh_at(shape, tol, ang)
    return np.asarray(V, float)


def knob_measure(solid, pivot, axis):
    """Extent of a knob along its axis from the pivot (t0, t1 mm) and across it (widest, narrowest mm)."""
    a = np.asarray(axis, float) / np.linalg.norm(axis)
    V = verts(solid)
    t = (V - pivot) @ a
    P = (V - pivot) - np.outer(t, a)
    # the cross-section's principal directions: a paddle knob's width and thickness; the middle of its extent in
    # them lies on the axis for a symmetric knob (an independent check of the axis taken from the B-rep)
    Pc = P - P.mean(axis=0)
    w, vec = np.linalg.eigh(Pc.T @ Pc)
    ext, mid = [], []
    for i in range(3):
        c = P @ vec[:, i]
        if c.max() - c.min() > 1e-6:
            ext.append(float(c.max() - c.min()))
            mid.append(0.5 * float(c.max() + c.min()))
    order = np.argsort(ext)[-2:]
    ext = [ext[i] for i in order]
    off = float(np.hypot(*[mid[i] for i in order]))
    return float(t.min()), float(t.max()), max(ext), min(ext), off


# ------------------------------------------------------------------ the points of one reel
def compute(parts_dir, game):
    meta = json.load(open(os.path.join(parts_dir, "parts.json"), encoding="utf-8"))
    pts = meta["_points"]
    cat = grip_category(game.get("category"))
    groups = game["groups"]
    part_group = {p: g for g, gg in groups.items() for p in gg["parts"]}
    shapes = {}

    def shape(name):
        if name not in shapes:
            shapes[name] = read_brep(os.path.join(parts_dir, name + ".brep"))
        return shapes[name]

    X = np.array([-1.0, 0.0, 0.0])
    out, qa, parent = {}, [], {}
    knobs = []         # (point name suffix, part name, solid)
    if cat == "centerpin":
        handles = sorted(p for p in part_group if p.startswith("Handle") and os.path.exists(
            os.path.join(parts_dir, p + ".brep")))
        knobs = [(("" if i == 0 else str(i + 1)), h, shape(h)) for i, h in enumerate(handles)]
        crank_part = "Spool"
        hand_axis = np.array(pts.get("SpoolAxis", X), float)
    else:
        sol = solids_of(shape("Knob"))
        # a double handle's knobs: KnobPivot on the one nearer the foot (+Z), then +Y
        sol.sort(key=lambda s: (-round(s.center().Z, 3), -round(s.center().Y, 3)))
        knobs = [(("" if i == 0 else str(i + 1)), "Knob", s) for i, s in enumerate(sol)]
        crank_part = "Crank"
        hand_axis = np.array(pts.get("HandleAxis", X), float)
    hand_axis /= np.linalg.norm(hand_axis)
    knob_axis = X          # every knob of these families turns about X, pointing out to -X (checked below)

    crank_part_of = {"centerpin": "Spool"}
    crank_part_of = {cat: crank_part_of.get(cat, "Crank")}
    dims = []
    for sfx, part, s in knobs:
        lines = circle_lines(s, knob_axis)
        if not lines:
            raise RuntimeError("%s: no axis from circular edges" % part)
        q = lines[0][0]
        if sfx == "" and cat == "spinning" and "KnobPivot" in pts:
            piv = np.array(pts["KnobPivot"], float)          # the generator's arm end, kept
        else:
            V = verts(s)
            t = V @ knob_axis
            piv = q + float(t.min()) * knob_axis             # the knob's base on its axis, next to the arm
        t0, t1, dia, thick, off = knob_measure(s, piv, knob_axis)
        out["KnobPivot" + sfx] = piv
        out["KnobAxis" + sfx] = knob_axis
        out["KnobGrip" + sfx] = piv + 0.5 * (t0 + t1) * knob_axis
        parent["KnobPivot" + sfx] = parent["KnobGrip" + sfx] = part_group[part]
        dims.append(dict(dia=dia, thick=thick, length=t1 - t0, base_gap=t0))
        d, n = off_axis(piv, circle_lines(s, knob_axis), knob_axis)
        qa.append(dict(point="KnobPivot" + sfx, part=part, test="axis", dev_mm=round(d, 4), axis_refs=n))
        d, n = off_axis(out["KnobGrip" + sfx], circle_lines(s, knob_axis), knob_axis)
        qa.append(dict(point="KnobGrip" + sfx, part=part, test="axis", dev_mm=round(d, 4), axis_refs=n))
        # independent of the B-rep's axes: the knob's cross-section is centred on that axis (mesh, 0.03 mm chord)
        qa.append(dict(point="KnobAxis" + sfx, part=part, test="section_centre", dev_mm=round(off, 4)))
        # the pivot sits at the knob's junction with the arm: in (or within the gate of) the knob or the crank
        dm = min(solid_dist(s, piv), solid_dist(shape(crank_part_of[cat]), piv))
        qa.append(dict(point="KnobPivot" + sfx, part=part + "+" + crank_part_of[cat], test="material",
                       dev_mm=round(dm, 4)))
        if t0 < -0.5:
            raise RuntimeError("%s: KnobPivot%s %.2f mm inside the knob" % (part, sfx, -t0))

    crank = shape(crank_part)
    hl = circle_lines(crank, hand_axis)
    if cat == "centerpin":
        q = hl[0][0]                                       # the spool's own axis
        x_face = out["KnobPivot"][0] if knobs else float(verts(crank)[:, 0].min())
        hp = np.array([x_face, q[1], q[2]])                 # the spool turns about X (SpoolAxis)
    else:
        hp = np.array(pts["HandlePivot"], float)
    out["HandlePivot"] = hp
    out["HandleAxis"] = hand_axis
    parent["HandlePivot"] = part_group[crank_part]
    d, n = off_axis(hp, hl, hand_axis)
    qa.append(dict(point="HandlePivot", part=crank_part, test="axis", dev_mm=round(d, 4), axis_refs=n))

    if cat == "baitcasting" and "ThumbBar" in part_group:
        tb = shape("ThumbBar")
        V = verts(tb)
        xc = 0.5 * (V[:, 0].min() + V[:, 0].max())
        band = V[np.abs(V[:, 0] - xc) < 0.6]
        top = band[np.argmin(band[:, 2])]                 # away from the foot (+Z): the top of the bar
        d0, p = surface_point(tb, top)
        out["ThumbRest"] = p
        parent["ThumbRest"] = part_group["ThumbBar"]
        d, _ = surface_point(tb, p)
        qa.append(dict(point="ThumbRest", part="ThumbBar", test="surface", dev_mm=round(d, 4)))
        ok = facing(tb, p, (0, 0, -1))
        qa.append(dict(point="ThumbRest", part="ThumbBar", test="top_face", dev_mm=0.0 if ok else GATE + 1,
                       note="0.3 mm above (-Z) is outside the bar, 0.3 mm below inside"))
    if cat == "centerpin":
        sp = shape("Spool")
        V = verts(sp)
        r = np.hypot(V[:, 1], V[:, 2])
        rim = V[r > r.max() - 0.3]
        xm = 0.5 * (rim[:, 0].min() + rim[:, 0].max())
        front = rim[rim[:, 0] < xm]                       # the front flange's band (the handles' side, -X)
        x_mid = float(np.median(front[:, 0]))
        d0, p = surface_point(sp, (x_mid, 0.0, float(r.max())))
        out["RimGripPoint"] = p
        parent["RimGripPoint"] = "Body"
        d, _ = surface_point(sp, p)
        qa.append(dict(point="RimGripPoint", part="Spool", test="surface", dev_mm=round(d, 4)))
        rp = float(np.hypot(p[1], p[2]))
        qa.append(dict(point="RimGripPoint", part="Spool", test="outer_radius", dev_mm=round(abs(rp - r.max()), 4)))
        ok = facing(sp, p, (0, p[1] / rp, p[2] / rp))
        qa.append(dict(point="RimGripPoint", part="Spool", test="outer_face", dev_mm=0.0 if ok else GATE + 1,
                       note="0.3 mm out along the radius is outside the spool, 0.3 mm in inside"))

    kp = out.get("KnobPivot")
    grip = {"category": cat, "knobs": len(knobs)}
    if kp is not None:
        rel = kp - hp
        along = float(rel @ hand_axis)
        grip.update(knob_diameter_mm=round(dims[0]["dia"], 2), knob_thickness_mm=round(dims[0]["thick"], 2),
                    knob_length_mm=round(dims[0]["length"], 2),
                    crank_arm_mm=round(float(np.linalg.norm(rel - along * hand_axis)), 2),
                    knob_offset_mm=round(along, 2))
        if len(dims) > 1:
            k2 = out["KnobPivot2"] - hp
            grip["crank_arm2_mm"] = round(float(np.linalg.norm(k2 - (k2 @ hand_axis) * hand_axis)), 2)
    for g in qa:
        g["ok"] = bool(g["dev_mm"] <= GATE and g.get("axis_refs", 1) >= 1)
    return out, parent, grip, qa, dims


# ------------------------------------------------------------------ GLB
def read_glb(path):
    b = open(path, "rb").read()
    magic, ver, total = struct.unpack_from("<III", b, 0)
    jl, jt = struct.unpack_from("<II", b, 12)
    gltf = json.loads(b[20:20 + jl].decode())
    o = 20 + jl
    bl, bt = struct.unpack_from("<II", b, o)
    return gltf, b[o + 8:o + 8 + bl]


def write_glb(path, gltf, blob):
    js = json.dumps(gltf, separators=(",", ":")).encode()
    js += b" " * ((4 - len(js) % 4) % 4)
    blob = bytes(blob) + b"\0" * ((4 - len(blob) % 4) % 4)
    tmp = path + ".tmp"
    with open(tmp, "wb") as f:
        f.write(struct.pack("<III", 0x46546C67, 2, 12 + 8 + len(js) + 8 + len(blob)))
        f.write(struct.pack("<II", len(js), 0x4E4F534A) + js)
        f.write(struct.pack("<II", len(blob), 0x004E4942) + blob)
    os.replace(tmp, path)


def patch_glb(path, points_m, parent):
    gltf, blob = read_glb(path)
    nodes = gltf["nodes"]
    # drop the grip nodes of an earlier run (empty nodes of these names), renumbering the references
    keep = [i for i, n in enumerate(nodes) if not (n.get("name") in GRIP_NODES and "mesh" not in n
                                                    and not n.get("children"))]
    remap = {old: new for new, old in enumerate(keep)}
    nodes = [nodes[i] for i in keep]
    for n in nodes:
        if "children" in n:
            n["children"] = [remap[c] for c in n["children"] if c in remap]
    for sc in gltf["scenes"]:
        sc["nodes"] = [remap[c] for c in sc["nodes"] if c in remap]
    by_name = {n.get("name"): i for i, n in enumerate(nodes)}
    for nm in GRIP_NODES:
        if nm not in points_m:
            continue
        gi = by_name[parent[nm]]
        g = nodes[gi]
        t = np.array(points_m[nm]) - np.array(g.get("translation", [0, 0, 0]))
        nodes.append({"name": nm, "translation": [float(v) for v in t]})
        g.setdefault("children", []).append(len(nodes) - 1)
    gltf["nodes"] = nodes
    write_glb(path, gltf, blob)


def glb_positions(path):
    gltf, _ = read_glb(path)
    nodes = gltf["nodes"]
    out = {}

    def walk(i, base):
        n = nodes[i]
        p = base + np.array(n.get("translation", [0, 0, 0]), float)
        if n.get("name") in GRIP_NODES and "mesh" not in n:
            out[n["name"]] = p
        for c in n.get("children", []):
            walk(c, p)
    for r in gltf["scenes"][gltf.get("scene", 0)]["nodes"]:
        walk(r, np.zeros(3))
    return out


# ------------------------------------------------------------------ one reel
def apply(parts_dir, glb):
    jpath = os.path.splitext(glb)[0] + ".json"
    game = json.load(open(jpath, encoding="utf-8"))
    out, parent, grip, qa, dims = compute(parts_dir, game)
    m = 0.001
    P = game["points"]
    pm = {}
    for k, v in out.items():
        if "Axis" in k:
            P[k] = [round(float(x), 6) for x in v]
        else:
            P[k] = [float(x) * m for x in v]
            pm[k] = P[k]
    patch_glb(glb, pm, parent)
    got = glb_positions(glb)
    for k, v in pm.items():
        d = float(np.linalg.norm(got.get(k, np.full(3, 1e9)) - np.array(v)))
        qa.append(dict(point=k, part="GLB node", test="node", dev_mm=round(d * 1000, 6), ok=d <= NODE_TOL))
    grip["qa"] = {"passed": all(g["ok"] for g in qa), "gate_mm": GATE,
                  "max_dev_mm": round(max(g["dev_mm"] for g in qa if g["test"] != "node"), 4),
                  "checks": len(qa)}
    game["grip"] = grip
    json.dump(game, open(jpath, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    rep = {"id": game["id"], "parts": os.path.abspath(parts_dir), "grip": grip, "checks": qa,
           "knob_base_gap_mm": [round(d["base_gap"], 3) for d in dims]}
    json.dump(rep, open(os.path.join(parts_dir, "grip_qa.json"), "w", encoding="utf-8"), indent=1)
    return rep


def parts_dir_of(F, gid):
    d = os.path.join(F, gid[len("reel_"):])
    if os.path.isfile(os.path.join(d, "parts.json")):
        return d
    for pj in glob.glob(os.path.join(F, "*", "parts.json")):     # stage 1 built into <catalogue>_<size>
        try:
            if json.load(open(pj, encoding="utf-8"))["_meta"]["id"] == gid:
                return os.path.dirname(pj)
        except Exception:
            pass
    for pj in glob.glob(os.path.join(F, "*", "parts.json")):
        mid = json.load(open(pj, encoding="utf-8")).get("_meta", {}).get("id", "")
        if gid.startswith(mid) or mid.startswith(gid):
            return os.path.dirname(pj)
    raise FileNotFoundError(gid)


def report_md(reps, path):
    L = ["# Punkty chwytu kołowrotków: QA", "",
         "Bramka %.1f mm. Punkt-oś (HandlePivot, KnobPivot*, KnobGrip*) leży nie dalej niż bramka od osi obrotu, "
         "którą niesie B-rep części (powierzchnia obrotowa, walec, stożek, torus albo krawędź kołowa). Niezależnie: "
         "przekrój gałki jest wyśrodkowany na tej osi (siatka 0,03 mm), KnobPivot leży w materiale gałki lub ramienia. "
         "Punkt styku (ThumbRest, RimGripPoint) leży na powierzchni części i na jej właściwej stronie: wierzch belki "
         "(-Z), zewnętrzny promień obrzeża. Węzeł GLB = punkt json (1 µm). Ø gałki to największa szerokość w poprzek "
         "osi (przy gałce-łopatce: szerokość łopatki), grubość najmniejsza; ramię korbki to odległość KnobPivot od "
         "osi korbki (centerpin: od osi szpuli)." % GATE, "",
         "| Model | Kategoria | Gałki | Ø gałki | Grubość | Długość | Ramię korbki | Najw. odchyłka | Wynik |",
         "|---|---|---|---|---|---|---|---|---|"]
    for r in reps:
        g = r["grip"]
        L.append("| %s | %s | %d | %s | %s | %s | %s | %.3f mm | %s |" % (
            r["id"], g["category"], g["knobs"], g.get("knob_diameter_mm", "-"), g.get("knob_thickness_mm", "-"),
            g.get("knob_length_mm", "-"), g.get("crank_arm_mm", "-"), g["qa"]["max_dev_mm"],
            "OK" if g["qa"]["passed"] else "**NIE**"))
    n_ok = sum(1 for r in reps if r["grip"]["qa"]["passed"])
    L += ["", "Przeszło: %d z %d." % (n_ok, len(reps))]
    fails = [(r["id"], c) for r in reps for c in r["checks"] if not c["ok"]]
    if fails:
        L += ["", "## Niezaliczone", ""] + ["- %s: %s (%s, %s) %.4f mm" % (i, c["point"], c["part"], c["test"],
                                                                         c["dev_mm"]) for i, c in fails]
    open(path, "w", encoding="utf-8").write("\n".join(L) + "\n")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("parts", nargs="?")
    ap.add_argument("glb", nargs="?")
    ap.add_argument("--all", metavar="FAMILY_DIR")
    ap.add_argument("--only", nargs="*")
    a = ap.parse_args()
    if a.all:
        F = a.all
        reps = []
        for g in sorted(glob.glob(os.path.join(F, "game", "reel_*.glb"))):
            gid = os.path.basename(g)[:-4]
            if a.only and gid not in a.only:
                continue
            r = apply(parts_dir_of(F, gid), g)
            reps.append(r)
            print("[grip] %s %s max %.3f mm %s" % (gid, r["grip"]["category"], r["grip"]["qa"]["max_dev_mm"],
                                                   "OK" if r["grip"]["qa"]["passed"] else "FAIL"), flush=True)
        if not a.only:
            out = os.path.join(F, "renders", "grip")
            os.makedirs(out, exist_ok=True)
            json.dump(reps, open(os.path.join(out, "report.json"), "w", encoding="utf-8"), indent=1)
            report_md(reps, os.path.join(out, "report.md"))
        sys.exit(0 if all(r["grip"]["qa"]["passed"] for r in reps) else 1)
    r = apply(a.parts, a.glb)
    print(json.dumps(r["grip"], indent=1))
    sys.exit(0 if r["grip"]["qa"]["passed"] else 1)


if __name__ == "__main__":
    main()

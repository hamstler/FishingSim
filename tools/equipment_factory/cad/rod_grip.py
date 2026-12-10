"""Where the angler's hands hold a catalogue rod (GripPoint, RearGripPoint) and how thick the handle is there.

    python -I cad/rod_grip.py BUILDS [id ...]
        writes mounts_m.GripPoint / RearGripPoint and "grip" into BUILDS/<id>/<id>.json, moves the GripPoint empty
        and adds a RearGripPoint empty (grip info in the empty's extras) in every BUILDS/<id>/<id>*.glb (JSON chunk
        only, the meshes are untouched), then checks every GLB (grip_qa below) -> BUILDS/grip_qa.json; exit 1 on a fail

Frame: the game's RodRig frame (spec["frame"]): blank along +Y, the reel under the seat at -Z, mm (GLB: metres).

The hand rules (every catalogue rod has a fixed-spool reel under a pipe_downlocking seat, (D) specs/catalog):
- GripPoint = the right hand's palm centre on the rod's axis at the reel's stem (the reel foot's middle = the seat
  centre): the stem lies between the middle and ring fingers, two fingers in front of it, two behind ((P) the
  common spinning/float/feeder/carp hold; the Godot rig's KnuckleGap did the same). The hand wraps the seat body.
- RearGripPoint = the other hand's palm centre for two-handed casts (and pumping a fish): at the butt end of the
  rearmost grip, half a palm (HAND_W / 2) plus BUTT_GAP in front of the grip's start, so the little finger rests on
  the butt cap's edge. Left out (None) when the rear grip leaves no HAND_W + HAND_GAP behind the right hand.
- diameters: the grip's own profile (Catmull-Rom of its control points, as rod_spin lathes it) or the seat body's
  diameter; grip_qa measures the same on the meshes (+-TOL mm).
"""
import json
import math
import os
import struct
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

HAND_W = 88.0      # mm, an adult palm across the four fingers ((P) 80-95 mm)
BUTT_GAP = 4.0     # mm from the rear grip's start to the hand's edge
HAND_GAP = 10.0    # mm at least between the two hands
TOL = 0.5          # mm, grip_qa's diameter tolerance
GRIP_KEYS = ("rear_grip", "lower_grip", "fore_grip")

# style by catalogue category (spec["category"]); carp rods with an abbreviated duplex handle -> carp_duplex
STYLE = {"spin": "spinning", "spin_ul": "spinning", "spin_light": "spinning", "spin_finesse": "spinning",
         "spin_heavy": "spinning", "trout_area": "spinning", "jerk": "spinning_jerk", "sea_spin": "spinning_sea",
         "boat": "boat", "carp": "carp", "spod": "carp_spod", "catfish": "catfish", "bottom": "bottom",
         "feeder": "feeder", "picker": "feeder", "specimen": "feeder", "match": "match", "bolo": "bolo",
         "tele_float": "telescopic_float", "float_wood": "float", "surf": "surf"}


def catmull_open(P, per=16):
    """Catmull-Rom through open control points (ends repeated); the same curve as rod_spin.catmull_open."""
    P = np.asarray(P, float)
    Q = np.vstack([P[:1], P, P[-1:]])
    out = []
    for i in range(1, len(Q) - 2):
        p0, p1, p2, p3 = Q[i - 1], Q[i], Q[i + 1], Q[i + 2]
        for k in range(per):
            t = k / per
            out.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t
                              + (-p0 + 3 * p1 - 3 * p2 + p3) * t ** 3))
    out.append(P[-1])
    return np.array(out)


def grip_diameter(g, y):
    """A grip's outer diameter at y (rod_spin.profile_fn with 24 steps a span)."""
    P = np.array([(g["y0"] + t * (g["y1"] - g["y0"]), d / 2) for t, d in g["profile"]])
    C = catmull_open(P, 24)
    o = np.argsort(C[:, 0])
    return 2 * float(np.interp(y, C[o, 0], C[o, 1]))


def style_of(spec):
    cat, handle = spec.get("category"), (spec.get("catalog") or {}).get("handle")
    if cat == "carp" and handle == "carp_abbrev":
        return "carp_duplex"
    return STYLE.get(cat, cat)


def grip_for(spec):
    """-> ({"GripPoint": [x, y, z] mm, "RearGripPoint": [..] | None}, grip info dict)."""
    h, st = spec["handle"], spec["seat"]
    y_hand = float(spec["frame"]["seat_centre_y"])
    if not st["body_y0"] < y_hand < st["body_y1"]:
        raise ValueError("%s: the seat centre is off the seat body" % spec["id"])
    if not st["sliding_hood"]["y1"] < y_hand < st["fixed_hood"]["y0"]:
        raise ValueError("%s: the seat centre is under a hood" % spec["id"])
    d_hand = float(st["body_diameter"])
    rear = None
    rear_info = {}
    grips = [(k, h[k]) for k in GRIP_KEYS if h.get(k)]
    if grips:
        key, g = min(grips, key=lambda kg: kg[1]["y0"])
        lo, hi = g["y0"] + HAND_W / 2 + BUTT_GAP, g["y1"] - HAND_W / 2
        y_rear = lo if lo <= hi else (g["y0"] + g["y1"]) / 2
        if y_rear + HAND_W / 2 + HAND_GAP <= y_hand - HAND_W / 2:
            rear = [0.0, round(y_rear, 3), 0.0]
            rear_info = {"diameter_mm_rear": round(grip_diameter(g, y_rear), 2), "rear_part": key,
                         "rear_material": g["material"]}
    info = {"style": style_of(spec), "handle": (spec.get("catalog") or {}).get("handle"),
            "reel": "fixed_spool_under",
            "diameter_mm_at_grip": round(d_hand, 2), "diameter_mm_rear": rear_info.get("diameter_mm_rear"),
            "trigger": False, "seat_type": st["type"], "two_handed": rear is not None,
            "hand_part": "seat_body", "rear_part": rear_info.get("rear_part"),
            "rear_material": rear_info.get("rear_material"),
            "reel_stem_y_mm": y_hand, "hand_width_mm": HAND_W,
            "seat_body_y_mm": [st["body_y0"], st["body_y1"]],
            "note": "GripPoint = right palm centre on the axis at the reel stem (stem between middle and ring "
                    "fingers); RearGripPoint = left palm centre at the butt end of the rearmost grip (two-handed "
                    "cast/pumping); rig frame: blank +Y, reel at -Z"}
    return {"GripPoint": [0.0, y_hand, 0.0], "RearGripPoint": rear}, info


# ----------------------------------------------------------------------------------------- GLB JSON-chunk patch
def read_glb(path):
    data = open(path, "rb").read()
    jl, = struct.unpack_from("<I", data, 12)
    g = json.loads(data[20:20 + jl])
    return g, data[20 + jl:]


def write_glb(path, g, rest):
    js = json.dumps(g, separators=(",", ":")).encode("utf-8")
    js += b" " * (-len(js) % 4)
    out = struct.pack("<III", 0x46546C67, 2, 12 + 8 + len(js) + len(rest)) + struct.pack("<II", len(js), 0x4E4F534A)
    tmp = path + ".tmp"
    with open(tmp, "wb") as f:
        f.write(out + js + rest)
    os.replace(tmp, path)


def patch_glb(path, pts_mm, info):
    g, rest = read_glb(path)
    root = g["nodes"][g["scenes"][0]["nodes"][0]]
    kids = root["children"]
    by_name = {g["nodes"][i]["name"]: i for i in kids}
    for name in ("GripPoint", "RearGripPoint"):
        p = pts_mm[name]
        if p is None:
            if name in by_name:            # a handle that no longer allows it: an orphaned empty is harmless,
                g["nodes"][by_name[name]]["extras"] = {"unused": True}    # but say so
            continue
        nd = {"name": name, "translation": [p[0] / 1000, p[1] / 1000, p[2] / 1000],
              "extras": {"grip": info} if name == "GripPoint" else {"hand": "rear"}}
        if name in by_name:
            g["nodes"][by_name[name]] = nd
        else:
            g["nodes"].append(nd)
            kids.append(len(g["nodes"]) - 1)
    root.setdefault("extras", {})["grip"] = info
    write_glb(path, g, rest)


# ----------------------------------------------------------------------------------------- QA on the meshes
def _acc(g, blob, i):
    a = g["accessors"][i]
    v = g["bufferViews"][a["bufferView"]]
    dt = {5126: np.float32, 5125: np.uint32, 5123: np.uint16}[a["componentType"]]
    nc = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}[a["type"]]
    arr = np.frombuffer(blob, dt, a["count"] * nc, v.get("byteOffset", 0) + a.get("byteOffset", 0))
    return arr.reshape(-1, nc) if nc > 1 else arr


def handle_meshes(path):
    """[(name, P mm, T)] of every mesh under the Handle node (no transforms there: rig frame), + the node table."""
    g, rest = read_glb(path)
    bl, = struct.unpack_from("<I", rest, 0)
    blob = rest[8:8 + bl]
    nodes = g["nodes"]
    hid = next(i for i, n in enumerate(nodes) if n["name"] == "Handle")
    out = []
    stack = list(nodes[hid].get("children", []))
    while stack:
        i = stack.pop()
        n = nodes[i]
        stack += n.get("children", [])
        if "translation" in n and any(abs(t) > 1e-9 for t in n["translation"]):
            raise ValueError("%s: a translated node under Handle" % n["name"])
        if "mesh" in n:
            for pr in g["meshes"][n["mesh"]]["primitives"]:
                P = _acc(g, blob, pr["attributes"]["POSITION"]).astype(np.float64) * 1000
                T = _acc(g, blob, pr["indices"]).astype(np.int64).reshape(-1, 3)
                out.append((n["name"], P, T))
    return out, g


def slice_segments(meshes, y):
    """The meshes' cross-section with the plane Y = y as 2D segments (x, z): (A, B) arrays."""
    y = y + 1e-7                                  # no vertex exactly on the plane
    As, Bs = [], []
    for _, P, T in meshes:
        V = P[T]                                  # (n, 3, 3)
        s = V[:, :, 1] - y
        m = (s.min(1) < 0) & (s.max(1) > 0)
        V, s = V[m], s[m]
        if not len(V):
            continue
        cuts = []
        for a, b in ((0, 1), (1, 2), (2, 0)):
            c = s[:, a] * s[:, b] < 0
            t = np.where(c, s[:, a] / np.where(c, s[:, a] - s[:, b], 1), 0)
            Q = V[:, a] + (V[:, b] - V[:, a]) * t[:, None]
            cuts.append((c, Q[:, [0, 2]]))
        # a crossing triangle has exactly two crossing edges: take them in order
        first = np.where(cuts[0][0], 0, 1)
        second = np.where(cuts[0][0] & cuts[1][0], 1, 2)
        Q = np.stack([c[1] for c in cuts])        # (3, n, 2)
        idx = np.arange(len(V))
        As.append(Q[first, idx])
        Bs.append(Q[second, idx])
    if not As:
        return np.zeros((0, 2)), np.zeros((0, 2))
    return np.vstack(As), np.vstack(Bs)


def measure(meshes, y, rays=180):
    """Rays from the axis in the slice plane: the farthest crossing of each ray with the cross-section is the part's
    outer radius that way. -> (diameter = 2 x the rays' 90th percentile: the seat's grooves, foot channel and window
    lower some rays, polygon chords the others a little; share of rays that hit: 1 = the axis lies inside)."""
    A, B = slice_segments(meshes, y)
    if not len(A):
        return None, 0.0
    ang = np.linspace(0, 2 * math.pi, rays, endpoint=False)
    D = np.stack([np.cos(ang), np.sin(ang)], 1)    # (r, 2)
    E = B - A                                       # (s, 2)
    # A + u E = t D  ->  solve per (ray, segment)
    den = D[:, None, 0] * E[None, :, 1] - D[:, None, 1] * E[None, :, 0]
    ok = np.abs(den) > 1e-12
    den = np.where(ok, den, 1)
    t = (A[None, :, 0] * E[None, :, 1] - A[None, :, 1] * E[None, :, 0]) / den
    u = (A[None, :, 0] * D[:, None, 1] - A[None, :, 1] * D[:, None, 0]) / den
    hit = ok & (t > 0) & (u >= 0) & (u <= 1)
    far = np.where(hit, t, 0).max(1)
    cover = float((far > 0).mean())
    if not (far > 0).any():
        return None, 0.0
    return 2 * float(np.percentile(far[far > 0], 90)), cover


def grip_qa(path, pts_mm, info, strict=True):
    """strict: the diameters must match the mesh +-TOL (the hero GLB, which the hands hold); else (LODs) a
    mismatch is only a warning (LOD1 tessellates the grips with 8 sides, LOD2/3 lathe them with 12/10)."""
    meshes, g = handle_meshes(path)
    names = {n["name"]: n for n in g["nodes"]}
    res = {"glb": os.path.basename(path), "fails": [], "warnings": []}
    for name, key in (("GripPoint", "diameter_mm_at_grip"), ("RearGripPoint", "diameter_mm_rear")):
        p = pts_mm[name]
        if p is None:
            continue
        nd = names.get(name)
        if nd is None:
            res["fails"].append("%s: no node" % name)
            continue
        t = np.array(nd["translation"]) * 1000
        if np.abs(t - np.array(p)).max() > 0.01:
            res["fails"].append("%s: node at %s, json %s" % (name, t.round(3).tolist(), p))
        if abs(p[0]) > 1e-6 or abs(p[2]) > 1e-6:
            res["fails"].append("%s: off the axis" % name)
        d, cover = measure(meshes, p[1])
        res[name] = {"y_mm": p[1], "diameter_mesh": None if d is None else round(d, 3),
                     "diameter_json": info[key], "angle_cover": round(cover, 3)}
        if d is None or cover < 0.97:
            res["fails"].append("%s: the axis is not inside a part (cover %.2f)" % (name, cover))
        elif abs(d - info[key]) > TOL:
            (res["fails"] if strict else res["warnings"]).append("%s: mesh %.2f mm vs json %.2f mm" % (name, d, info[key]))
    return res


def main():
    builds = sys.argv[1]
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    ids = sys.argv[2:] or sorted(d for d in os.listdir(builds)
                                 if os.path.exists(os.path.join(builds, d, d + ".json"))
                                 and os.path.exists(os.path.join(here, "specs", "catalog", d + ".json")))
    report, fails, styles = [], 0, {}
    for rid in ids:
        spec = json.load(open(os.path.join(here, "specs", "catalog", rid + ".json"), encoding="utf-8"))
        pts, info = grip_for(spec)
        # the hands close on the hero mesh: where it strays from the design by more than TOL (OCC left the bulge of
        # the carp_abbrev rear grips without rings, 2026-12-10), the JSON carries the mesh's diameter and the design's
        hero = os.path.join(builds, rid, rid + ".glb")
        if os.path.exists(hero):
            meshes, _ = handle_meshes(hero)
            for name, key in (("GripPoint", "diameter_mm_at_grip"), ("RearGripPoint", "diameter_mm_rear")):
                if pts[name] is None:
                    continue
                d, _ = measure(meshes, pts[name][1])
                if d is not None and abs(d - info[key]) > TOL:
                    info[key + "_design"] = info[key]
                    info[key] = round(d, 2)
                    info["diameter_source"] = "hero mesh where it strays from the design by > %.1f mm" % TOL
        jp = os.path.join(builds, rid, rid + ".json")
        js = json.load(open(jp, encoding="utf-8"))
        for k, p in pts.items():
            js["mounts_m"][k] = None if p is None else [round(v / 1000, 6) for v in p]
        js["grip"] = info
        with open(jp, "w", encoding="utf-8") as f:
            json.dump(js, f, indent=1, ensure_ascii=False)
        styles[info["style"]] = styles.get(info["style"], 0) + 1
        for lv in ("", "_lod1", "_lod2", "_lod3"):
            glb = os.path.join(builds, rid, rid + lv + ".glb")
            if not os.path.exists(glb):
                report.append({"id": rid, "glb": os.path.basename(glb), "fails": ["missing"]})
                fails += 1
                continue
            patch_glb(glb, pts, info)
            r = grip_qa(glb, pts, info, strict=(lv == ""))
            r["id"] = rid
            report.append(r)
            if r["fails"]:
                fails += 1
                print(rid, lv or "hero", r["fails"], flush=True)
    def errs(lod):
        return [abs(r[k]["diameter_mesh"] - r[k]["diameter_json"]) for r in report for k in ("GripPoint", "RearGripPoint")
                if k in r and r[k]["diameter_mesh"] is not None and r["glb"].endswith(lod + ".glb")
                and (lod or "_lod" not in r["glb"])]
    d = errs("")
    summary = {"rods": len(ids), "glbs": len(report), "failed": fails,
               "diameter_error_mm_note": "hero GLB (strict); LODs as warnings", "styles": styles,
               "two_handed": sum(1 for r in report if "RearGripPoint" in r and r["glb"].endswith(".glb")
                                 and "_lod" not in r["glb"]),
               "diameter_error_mm": {"max": round(max(d), 3) if d else None,
                                     "mean": round(float(np.mean(d)), 3) if d else None},
               "tolerance_mm": TOL,
               "lod_diameter_error_mm": {lv: round(max(errs(lv)), 3) for lv in ("_lod1", "_lod2", "_lod3")
                                         if errs(lv)},
               "warnings": sum(len(r.get("warnings", [])) for r in report)}
    with open(os.path.join(builds, "grip_qa.json"), "w", encoding="utf-8") as f:
        json.dump({"summary": summary, "glbs": report}, f, indent=1, ensure_ascii=False)
    print(json.dumps(summary, indent=1))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())

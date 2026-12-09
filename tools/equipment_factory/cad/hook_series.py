"""The game's hooks as factory models: one GLB per hook item (data/tackle/hooks/*.tres), real size, its own shape, eye,
wire and finish. B-rep first (cad/bait_hook.py: validity, mass, barbs), then the game's light tube mesh on the same
centreline. Millimetres in the generator, metres in the GLB.

    X:/Gra/FishingSim/build/venv/Scripts/python.exe -I tools/equipment_factory/cad/hook_series.py OUT_DIR [ids...]
        [--install] [--jobs N]

OUT_DIR/<id>.glb + <id>.json; --install copies them to assets/models/hooks/ (CI's convert step carries them to
StreamingAssets/Models/hooks, FloatRig loads "hooks/<item id>").

GLB frame (the bait models' frame, so a hook drops into a bait model in place of its own): glTF metres, +Y up the
shank, the hook's plane XY with the point towards +X, origin = LineAttach (the eye's centre, or the knot under a
spade). Nodes: <id>_Hook (the mesh) and empties at the mount points (LineAttach, EyeCentre, BendBottom, GapeCentre,
PointTip, BarbTip, ShankTop).

Finishes are glTF factors (base colour, metallic, roughness); camo adds a mottled COLOR_0 (glTF multiplies it into
the base colour). The colours are estimates (S) of the plated and lacquered finishes in makers' catalogues.
"""
import json
import math
import os
import re
import struct
import sys
from concurrent.futures import ProcessPoolExecutor

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
REPO = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
from cad.bait_hook import Hook, label  # noqa: E402
from cad.glb import vertex_normals  # noqa: E402

SPEC = os.path.join(os.path.dirname(HERE), "specs", "bait_hooks.json")
DEST = os.path.join(REPO, "assets", "models", "hooks")
GENERATOR = "hook_series"
VERSION = "0.3.0"

# base colour (linear), metallic, roughness
FINISHES = {
    "nickel": ((0.70, 0.69, 0.66), 1.0, 0.13),
    "black_nickel": ((0.10, 0.10, 0.11), 1.0, 0.20),
    "bronze": ((0.50, 0.32, 0.15), 1.0, 0.26),
    "gold": ((0.85, 0.62, 0.28), 1.0, 0.18),
    "red": ((0.42, 0.025, 0.02), 0.55, 0.26),
    "blue": ((0.035, 0.085, 0.36), 0.6, 0.24),
    "green": ((0.06, 0.17, 0.05), 0.5, 0.3),
    "tin": ((0.62, 0.63, 0.65), 1.0, 0.36),
    "ptfe": ((0.05, 0.055, 0.06), 0.25, 0.55),
    "camo": ((1.0, 1.0, 1.0), 0.15, 0.62),
}
CAMO = [(0.16, 0.15, 0.07), (0.09, 0.07, 0.04), (0.06, 0.1, 0.045), (0.22, 0.2, 0.12)]


def read_tres(path):
    out = {"id": os.path.splitext(os.path.basename(path))[0]}
    for line in open(path, encoding="utf-8"):
        m = re.match(r'(\w+) = (.*)$', line.strip())
        if m:
            k, v = m.groups()
            out[k] = v.strip('"')
    return out


def items(ids=None):
    folder = os.path.join(REPO, "data", "tackle", "hooks")
    got = [read_tres(os.path.join(folder, f)) for f in sorted(os.listdir(folder)) if f.endswith(".tres")]
    return [g for g in got if not ids or g["id"] in ids]


def camo_colours(P_mm, wire):
    """Three-colour blotches a few wires across, from a sum of sines over the position (deterministic)."""
    s = 1.0 / (2.5 * wire)
    f = (np.sin(P_mm[:, 0] * s * 1.3 + 0.7) + np.sin(P_mm[:, 1] * s * 1.9 + 2.1) + np.sin(P_mm[:, 2] * s * 1.1)
         + 0.6 * np.sin((P_mm[:, 0] + P_mm[:, 2]) * s * 2.7))
    idx = np.clip(((f + 3.2) / 6.4 * len(CAMO)).astype(int), 0, len(CAMO) - 1)
    return np.array([CAMO[i] for i in idx], np.float32)


def to_gltf(p_mm, origin_mm):
    q = np.asarray(p_mm, float) - origin_mm
    return [float(q[0]) * 0.001, float(q[2]) * 0.001, float(-q[1]) * 0.001]


def write_glb(path, hid, V_mm, T, origin_mm, finish, points, colours=None):
    P = np.stack([V_mm[:, 0] - origin_mm[0], V_mm[:, 2] - origin_mm[2], -(V_mm[:, 1] - origin_mm[1])],
                 axis=1).astype(np.float32) * 0.001
    N = vertex_normals(P.astype(np.float64), T).astype(np.float32)
    I = T.astype(np.uint32).ravel()
    chunks = [P.tobytes(), N.tobytes()] + ([colours.tobytes()] if colours is not None else []) + [I.tobytes()]

    def pad(b):
        return b + b"\0" * ((4 - len(b) % 4) % 4)
    views, blob = [], b""
    for k, c in enumerate(chunks):
        views.append({"buffer": 0, "byteOffset": len(blob), "byteLength": len(c),
                      "target": 34963 if k == len(chunks) - 1 else 34962})
        blob += pad(c)
    acc = [{"bufferView": 0, "componentType": 5126, "count": len(P), "type": "VEC3",
            "min": P.min(axis=0).tolist(), "max": P.max(axis=0).tolist()},
           {"bufferView": 1, "componentType": 5126, "count": len(N), "type": "VEC3"}]
    attrs = {"POSITION": 0, "NORMAL": 1}
    if colours is not None:
        acc.append({"bufferView": 2, "componentType": 5126, "count": len(colours), "type": "VEC3"})
        attrs["COLOR_0"] = 2
    acc.append({"bufferView": len(chunks) - 1, "componentType": 5125, "count": len(I), "type": "SCALAR"})
    col, met, rough = FINISHES[finish]
    nodes = [{"name": hid, "children": list(range(1, 2 + len(points)))},
             {"name": hid + "_Hook", "mesh": 0}]
    for k, p in points.items():
        nodes.append({"name": k, "translation": to_gltf(p, origin_mm)})
    gltf = {
        "asset": {"version": "2.0", "generator": "equipment_factory cad/hook_series.py " + VERSION},
        "scene": 0, "scenes": [{"nodes": [0]}], "nodes": nodes,
        "materials": [{"name": "Hook_" + finish, "pbrMetallicRoughness": {
            "baseColorFactor": list(col) + [1.0], "metallicFactor": met, "roughnessFactor": rough}}],
        "meshes": [{"name": hid + "_Hook", "primitives": [{"attributes": attrs, "indices": len(acc) - 1, "material": 0}]}],
        "buffers": [{"byteLength": len(blob)}], "bufferViews": views, "accessors": acc,
    }
    js = json.dumps(gltf, separators=(",", ":")).encode()
    js += b" " * ((4 - len(js) % 4) % 4)
    with open(path, "wb") as f:
        f.write(struct.pack("<III", 0x46546C67, 2, 12 + 8 + len(js) + 8 + len(blob)))
        f.write(struct.pack("<II", len(js), 0x4E4F534A) + js)
        f.write(struct.pack("<II", len(blob), 0x004E4942) + blob)
    return len(T)


def build(item, out):
    spec = json.load(open(SPEC, encoding="utf-8"))
    hid = item["id"]
    real = int(item["RealSize"])
    pat = spec["patterns"][item["Pattern"]]
    hook = {"pattern": item["Pattern"], "size": real, "eye": item.get("Eye", pat["eye"]),
            "wire_mm": float(item["WireMm"]), "finish": item["Finish"]}
    H = Hook(hook, pat)
    sol = H.solid()
    valid = bool(sol.is_valid)
    V, T = H.lod0_mesh(sides=10, max_turn=7.0)   # finer than the bait models' hooks: the shop shows it close
    pts = H.points()
    origin = np.array(pts["LineAttach"], float)
    colours = camo_colours(V, H.d) if item["Finish"] == "camo" else None
    ntri = write_glb(os.path.join(out, hid + ".glb"), hid, V, T, origin, item["Finish"], pts, colours)
    bb = sol.bounding_box()
    info = {
        "id": hid, "generator": GENERATOR, "generator_version": VERSION, "series": item.get("Series", ""),
        "stars": int(item.get("Stars", 3)), "pattern": item["Pattern"], "eye": H.p["eye"], "finish": item["Finish"],
        "size": real, "label": label(real), "wire_mm": round(H.d, 3),
        "length_mm": round(bb.max.Z - bb.min.Z, 2), "hook_length_mm": round(H.L, 2),
        "gape_mm": round(H.gc - H.d, 2), "throat_mm": round(pts["PointTip"][2] - H.d, 2),
        "valid": valid, "mass_g": round(sol.volume * 7.85e-3, 4), "triangles": ntri,
        "status": H.status,
        "points": {k: [round(v, 6) for v in to_gltf(p, origin)] for k, p in pts.items()},
        "frame": "glTF metres, +Y up the shank, the hook's plane XY, the point towards +X, origin = LineAttach",
    }
    json.dump(info, open(os.path.join(out, hid + ".json"), "w", encoding="ascii"), indent=1)
    return "%-28s %-5s %-12s %-5s %-12s L %5.2f wire %.3f gape %5.2f  valid=%s %5d tris %.4f g" % (
        hid, info["label"], info["pattern"], info["eye"], info["finish"], H.L, H.d, info["gape_mm"], valid, ntri,
        info["mass_g"])


def _job(args):
    item, out = args
    try:
        return build(item, out)
    except Exception as e:  # noqa: BLE001 - report and go on with the rest
        return "FAILED %s: %r" % (item["id"], e)


def main():
    a = sys.argv[1:]
    install = "--install" in a
    jobs = 1
    if "--jobs" in a:
        jobs = int(a[a.index("--jobs") + 1])
        del a[a.index("--jobs"):a.index("--jobs") + 2]
    a = [x for x in a if x != "--install"]
    out, ids = a[0], set(a[1:])
    os.makedirs(out, exist_ok=True)
    todo = items(ids)
    failed = 0
    with ProcessPoolExecutor(max_workers=jobs) as ex:
        for line in ex.map(_job, [(it, out) for it in todo]):
            print("[hook]", line, flush=True)
            failed += line.startswith("FAILED")
    print("%d hooks, %d failed" % (len(todo), failed))
    if install and not failed:
        import shutil
        os.makedirs(DEST, exist_ok=True)
        total = 0
        for it in todo:
            for ext in (".glb", ".json"):
                shutil.copyfile(os.path.join(out, it["id"] + ext), os.path.join(DEST, it["id"] + ext))
            total += os.path.getsize(os.path.join(DEST, it["id"] + ".glb"))
        print("installed %d into %s, %.2f MB" % (len(todo), DEST, total / 1e6))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())

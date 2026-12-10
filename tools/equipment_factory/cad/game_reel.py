"""The factory reel for the game: one GLB with the moving groups, three levels of detail and the pivots.

    python -I cad/game_reel.py PARTS_DIR OUT.glb [--lod "0.05,0.3;0.2,0.6;0.5,1.0"]

PARTS_DIR is build_cad.py's output (every part as an exact .brep beside its .glb, parts.json with _points and _winding).
Each part is tessellated again from its B-rep at every level (chord tolerance mm, angle rad), so LOD1/LOD2 are true
coarser meshes of the same surfaces, not a decimated copy. Parts of one moving group and one finish are joined.

Nodes (glTF; the frame is the generator's own, mm -> m, x y z kept: glTFast's x flip then gives Unity (-x, y, z), the
mirror that turns the right-handed generator frame into Unity's left-handed one with the crank on the angler's left):
    <Group>                 Body | Spool | Rotor | Bail | Crank; the group's mesh vertices are relative to its pivot
      <Group>_<finish>_L<n> one mesh per finish and level (n = 0, 1, 2)
Each group node stands at its pivot (translation), so the file opened as it is shows the assembled reel.
The pivots, the crank's arm and the wound line's dimensions go to OUT.json next to the GLB (the same file name),
in metres in the generator frame (Unity reads them with x negated, like the Meshy reels' json)."""
import argparse
import glob
import json
import os
import struct
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from cad.glb import tessellate  # noqa: E402

# moving group of each part (its pivot point from parts.json _points) and its finish (the game's material)
GROUPS = {
    "Body": ("ReelRoot", ["Body", "SidePlate", "RearProtector", "Screws"]),
    "Spool": ("SpoolPivot", ["Spool", "LineClip", "DragKnob"]),
    "Rotor": ("RotorPivot", ["Rotor"]),
    "Bail": ("BailPivot", ["BailArm", "Roller", "BailWire", "BailHolder", "BailScrews"]),
    "Crank": ("HandlePivot", ["Crank", "Knob"]),
}
FINISH = {
    "Body": "gunmetal", "SidePlate": "gunmetal", "DragKnob": "gunmetal",
    "RearProtector": "rubber", "LineClip": "rubber", "Knob": "rubber",
    "Rotor": "graphite", "Spool": "copper", "Crank": "satin",
    "Screws": "steel", "BailArm": "steel", "Roller": "steel", "BailWire": "steel", "BailHolder": "steel",
    "BailScrews": "steel",
}
# parts too small to see at the far level (mm, the bounding box's longest side)
FAR_MIN = 4.5


def read_brep(path):
    from build123d import Shape
    from OCP.BRep import BRep_Builder
    from OCP.BRepTools import BRepTools
    from OCP.TopoDS import TopoDS_Shape
    sh = TopoDS_Shape()
    BRepTools.Read_s(sh, path, BRep_Builder())
    return Shape.cast(sh)


def mesh_at(shape, tol, ang):
    from OCP.BRepTools import BRepTools
    BRepTools.Clean_s(shape.wrapped)      # drop the previous level's triangulation
    return tessellate(shape, tol, ang)


class Glb:
    def __init__(self):
        self.blob = bytearray()
        self.views, self.accessors, self.meshes, self.nodes = [], [], [], []

    def _view(self, data, target):
        while len(self.blob) % 4:
            self.blob.append(0)
        self.views.append({"buffer": 0, "byteOffset": len(self.blob), "byteLength": len(data), "target": target})
        self.blob += data
        return len(self.views) - 1

    def mesh(self, name, V, T, N):
        P = (V * 0.001).astype(np.float32)
        Nf = N.astype(np.float32)
        I = T.astype(np.uint32).ravel()
        a0 = len(self.accessors)
        self.accessors += [
            {"bufferView": self._view(P.tobytes(), 34962), "componentType": 5126, "count": len(P), "type": "VEC3",
             "min": P.min(axis=0).tolist(), "max": P.max(axis=0).tolist()},
            {"bufferView": self._view(Nf.tobytes(), 34962), "componentType": 5126, "count": len(Nf), "type": "VEC3"},
            {"bufferView": self._view(I.tobytes(), 34963), "componentType": 5125, "count": len(I), "type": "SCALAR"}]
        self.meshes.append({"name": name, "primitives": [{"attributes": {"POSITION": a0, "NORMAL": a0 + 1},
                                                           "indices": a0 + 2}]})
        self.nodes.append({"name": name, "mesh": len(self.meshes) - 1})
        return len(self.nodes) - 1

    def group(self, name, children, at):
        self.nodes.append({"name": name, "children": children, "translation": [float(v) * 0.001 for v in at]})
        return len(self.nodes) - 1

    def write(self, path, roots):
        gltf = {"asset": {"version": "2.0", "generator": "equipment_factory cad/game_reel.py"},
                "scene": 0, "scenes": [{"nodes": roots}], "nodes": self.nodes, "meshes": self.meshes,
                "buffers": [{"byteLength": len(self.blob)}], "bufferViews": self.views, "accessors": self.accessors}
        js = json.dumps(gltf, separators=(",", ":")).encode()
        js += b" " * ((4 - len(js) % 4) % 4)
        blob = bytes(self.blob) + b"\0" * ((4 - len(self.blob) % 4) % 4)
        with open(path, "wb") as f:
            f.write(struct.pack("<III", 0x46546C67, 2, 12 + 8 + len(js) + 8 + len(blob)))
            f.write(struct.pack("<II", len(js), 0x4E4F534A) + js)
            f.write(struct.pack("<II", len(blob), 0x004E4942) + blob)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("parts")
    ap.add_argument("out")
    ap.add_argument("--spec", help="the reel's spec json (oscillation stroke, foot length)")
    ap.add_argument("--lod", default="0.05,0.3;0.2,0.6;0.5,1.0")
    a = ap.parse_args()
    levels = [tuple(float(v) for v in s.split(",")) for s in a.lod.split(";")]
    meta = json.load(open(os.path.join(a.parts, "parts.json"), encoding="utf-8"))
    pts = meta["_points"]
    spec = json.load(open(a.spec, encoding="utf-8")) if a.spec else {}
    shapes = {os.path.basename(f)[:-5]: read_brep(f) for f in glob.glob(os.path.join(a.parts, "*.brep"))}
    g = Glb()
    roots, report = [], {}
    for gname, (pivot, parts) in GROUPS.items():
        p0 = np.array(pts[pivot], float)
        kids = []
        for lvl, (tol, ang) in enumerate(levels):
            by_finish = {}
            for part in parts:
                if part not in shapes:
                    continue
                s = shapes[part]
                bb = s.bounding_box()
                if lvl == len(levels) - 1 and max(bb.size.X, bb.size.Y, bb.size.Z) < FAR_MIN:
                    continue
                V, T, N = mesh_at(s, tol, ang)
                by_finish.setdefault(FINISH[part], []).append((V - p0, T, N))
            for fin, items in by_finish.items():
                Vs, Ts, Ns, base = [], [], [], 0
                for V, T, N in items:
                    Vs.append(V)
                    Ts.append(T + base)
                    Ns.append(N)
                    base += len(V)
                V, T, N = np.concatenate(Vs), np.concatenate(Ts), np.concatenate(Ns)
                name = "%s_%s_L%d" % (gname, fin, lvl)
                kids.append(g.mesh(name, V, T, N))
                report.setdefault("L%d" % lvl, {})[name] = int(len(T))
        roots.append(g.group(gname, kids, p0))
    g.write(a.out, roots)
    m = 0.001
    w = meta.get("_winding", {})
    frames = {
        "generator": "cad/game_reel.py", "frame": "generator (m): +Y spool axis forwards, +Z towards the foot, crank -X",
        "pivots": {k: [v * m for v in pts[p]] for k, (p, _) in GROUPS.items()},
        "foot": [v * m for v in pts["ReelFoot"]],
        "knob": [v * m for v in pts["KnobPivot"]],
        "line_exit": [v * m for v in pts["LineExitPoint"]],
        "bail_axis": pts.get("BailAxis", [1, 0, 0]),
        "bail_open_sign": pts.get("BailOpenSign", -1.0),
        "winding": {"core_radius": w.get("CoreRadius", 0) * m, "max_radius": w.get("MaxWindingRadius", 0) * m,
                    "start": w.get("WindingStartY", 0) * m, "end": w.get("WindingEndY", 0) * m,
                    "taper": w.get("WindingTaper", 0) * m, "capacity_m": w.get("LineCapacity_m", 0),
                    "capacity_line_mm": w.get("LineCapacityLineDiameter_mm", 0)},
        "oscillation_stroke": spec.get("gear", {}).get("oscillation_stroke", 15.0) * m,
        "foot_length": spec.get("stem", {}).get("foot_length", 52.0) * m,
        "gear_ratio": spec.get("gear", {}).get("ratio"),
        "triangles": {k: sum(v.values()) for k, v in report.items()},
        "levels": [{"chord_mm": t, "angle_rad": an} for t, an in levels],
    }
    json.dump(frames, open(os.path.splitext(a.out)[0] + ".json", "w"), indent=1)
    for k, v in report.items():
        print("[game_reel] %s %d triangles: %s" % (k, sum(v.values()), v))
    print("[game_reel] %s %.1f MB" % (a.out, os.path.getsize(a.out) / 1e6))


if __name__ == "__main__":
    main()

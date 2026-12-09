"""Minimal GLB writer for tessellated B-rep parts: one mesh, one primitive (POSITION + NORMAL + indices), no material.
The generator's frame (mm; +Y spool axis forward, +Z towards the foot) goes to glTF (metres, +Y up) as
(x, z, -y) * 0.001 with the glTF node left at identity, so Blender's and Unity's importers read the part in place.
build123d's own export_gltf turned parts that carried a Location (moved lathes) by 90 degrees; this writer reads
every triangle in global coordinates instead."""
import json
import struct

import numpy as np


def tessellate(shape, tol=0.012, ang=0.12):
    verts, tris = shape.tessellate(tol, ang)
    V = np.array([[v.X, v.Y, v.Z] for v in verts], np.float64)
    T = np.array(tris, np.uint32).reshape(-1, 3)
    return V, T


def vertex_normals(V, T):
    N = np.zeros_like(V)
    fn = np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]])
    for k in range(3):
        np.add.at(N, T[:, k], fn)
    ln = np.linalg.norm(N, axis=1)
    ln[ln == 0] = 1
    return N / ln[:, None]


def write_glb(path, name, V_mm, T):
    P = np.stack([V_mm[:, 0], V_mm[:, 2], -V_mm[:, 1]], axis=1).astype(np.float32) * 0.001
    N = vertex_normals(P.astype(np.float64), T).astype(np.float32)
    I = T.astype(np.uint32).ravel()
    pb, nb, ib = P.tobytes(), N.tobytes(), I.tobytes()

    def pad(b):
        return b + b"\0" * ((4 - len(b) % 4) % 4)
    blob = pad(pb) + pad(nb) + pad(ib)
    o1 = len(pad(pb))
    o2 = o1 + len(pad(nb))
    gltf = {
        "asset": {"version": "2.0", "generator": "equipment_factory cad/glb.py"},
        "scene": 0, "scenes": [{"nodes": [0]}], "nodes": [{"name": name, "mesh": 0}],
        "meshes": [{"name": name, "primitives": [{"attributes": {"POSITION": 0, "NORMAL": 1}, "indices": 2}]}],
        "buffers": [{"byteLength": len(blob)}],
        "bufferViews": [{"buffer": 0, "byteOffset": 0, "byteLength": len(pb), "target": 34962},
                        {"buffer": 0, "byteOffset": o1, "byteLength": len(nb), "target": 34962},
                        {"buffer": 0, "byteOffset": o2, "byteLength": len(ib), "target": 34963}],
        "accessors": [
            {"bufferView": 0, "componentType": 5126, "count": len(P), "type": "VEC3",
             "min": P.min(axis=0).tolist(), "max": P.max(axis=0).tolist()},
            {"bufferView": 1, "componentType": 5126, "count": len(N), "type": "VEC3"},
            {"bufferView": 2, "componentType": 5125, "count": len(I), "type": "SCALAR"}],
    }
    js = json.dumps(gltf, separators=(",", ":")).encode()
    js += b" " * ((4 - len(js) % 4) % 4)
    with open(path, "wb") as f:
        f.write(struct.pack("<III", 0x46546C67, 2, 12 + 8 + len(js) + 8 + len(blob)))
        f.write(struct.pack("<II", len(js), 0x4E4F534A) + js)
        f.write(struct.pack("<II", len(blob), 0x004E4942) + blob)
    return len(T)

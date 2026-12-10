"""GLB writing for rods: the rod's frame is the game's RodRig frame (+Y along the blank, the guides at -Z), which is
already glTF's (+Y up, right-handed), so points go out as (x, y, z) * 0.001 without a turn (the reel's cad/glb.py
turns a Z-up frame instead).

write_part(path, name, V_mm, T)                   one mesh, for the clay renders
write_assembly(path, nodes, meshes, materials)    a node tree (mesh = (P, T, material) or (P, T, N, material)) with meshes, named materials and empties
"""
import json
import struct

import numpy as np


def smooth_normals(P, T, crease_deg=40.0, weld=1e-6):
    """Welds coincident points (OCC writes each B-rep face as its own patch), then gives each triangle corner the
    welded vertex's area-weighted normal unless it differs from the face's by more than crease_deg (a real edge:
    the corner keeps the face normal). Returns (P2, N2, T2) with the vertices split where the normals differ."""
    key = np.round(P / weld).astype(np.int64)
    _, wid, inv = np.unique(key, axis=0, return_index=True, return_inverse=True)
    inv = inv.ravel()
    W = P[wid]
    Tw = inv[T]
    fn = np.cross(W[Tw[:, 1]] - W[Tw[:, 0]], W[Tw[:, 2]] - W[Tw[:, 0]])
    vn = np.zeros_like(W)
    for k in range(3):
        np.add.at(vn, Tw[:, k], fn)
    vn /= np.maximum(np.linalg.norm(vn, axis=1), 1e-20)[:, None]
    fu = fn / np.maximum(np.linalg.norm(fn, axis=1), 1e-20)[:, None]
    cos = np.cos(np.radians(crease_deg))
    corners_v = Tw.ravel()
    corners_f = np.repeat(np.arange(len(Tw)), 3)
    n = vn[corners_v]
    sharp = np.einsum("ij,ij->i", n, fu[corners_f]) < cos
    n[sharp] = fu[corners_f][sharp]
    # unique (vertex, normal) pairs
    q = np.concatenate([corners_v[:, None].astype(np.float64), np.round(n * 1e4)], axis=1)
    _, first, inv2 = np.unique(q, axis=0, return_index=True, return_inverse=True)
    inv2 = inv2.ravel()
    P2 = W[corners_v[first]]
    N2 = n[first]
    T2 = inv2.reshape(-1, 3)
    keep = np.linalg.norm(fn, axis=1) > 1e-30
    return P2, N2, T2[keep]


class _Buf:
    def __init__(self):
        self.blob = bytearray()
        self.views = []
        self.accessors = []

    def add(self, arr, target, ctype, typ, minmax=False):
        b = arr.tobytes()
        off = len(self.blob)
        self.blob += b + b"\0" * ((4 - len(b) % 4) % 4)
        self.views.append({"buffer": 0, "byteOffset": off, "byteLength": len(b), "target": target})
        acc = {"bufferView": len(self.views) - 1, "componentType": ctype,
               "count": int(arr.shape[0]) if typ != "SCALAR" else int(arr.size), "type": typ}
        if minmax:
            acc["min"] = arr.min(axis=0).tolist()
            acc["max"] = arr.max(axis=0).tolist()
        self.accessors.append(acc)
        return len(self.accessors) - 1


def _finish(path, gltf, buf):
    gltf["buffers"] = [{"byteLength": len(buf.blob)}]
    gltf["bufferViews"] = buf.views
    gltf["accessors"] = buf.accessors
    js = json.dumps(gltf, separators=(",", ":")).encode()
    js += b" " * ((4 - len(js) % 4) % 4)
    blob = bytes(buf.blob)
    with open(path, "wb") as f:
        f.write(struct.pack("<III", 0x46546C67, 2, 12 + 8 + len(js) + 8 + len(blob)))
        f.write(struct.pack("<II", len(js), 0x4E4F534A) + js)
        f.write(struct.pack("<II", len(blob), 0x004E4942) + blob)


def _mesh(buf, name, P_m, T, material=None, crease=40.0, N=None, UV=None, TAN=None):
    """N: the surface's own normals per vertex (rod_build.tessellate); without them they are averaged from the
    triangles (smooth_normals). UV, TAN (rod_uv): texture coordinates and glTF tangents per vertex (with N)."""
    if UV is not None:
        P2, N2, T2 = P_m.astype(np.float64), N.astype(np.float64), T.astype(np.int64)
    elif N is not None:
        P2, N2, T2 = P_m.astype(np.float64), N.astype(np.float64), T.astype(np.int64)
    else:
        P2, N2, T2 = smooth_normals(P_m.astype(np.float64), T.astype(np.int64), crease)
    a = buf.add(P2.astype(np.float32), 34962, 5126, "VEC3", True)
    b = buf.add(N2.astype(np.float32), 34962, 5126, "VEC3")
    c = buf.add(T2.astype(np.uint32).ravel(), 34963, 5125, "SCALAR")
    prim = {"attributes": {"POSITION": a, "NORMAL": b}, "indices": c}
    if UV is not None:
        prim["attributes"]["TEXCOORD_0"] = buf.add(np.asarray(UV, np.float32), 34962, 5126, "VEC2")
        prim["attributes"]["TANGENT"] = buf.add(np.asarray(TAN, np.float32), 34962, 5126, "VEC4")
    if material is not None:
        prim["material"] = material
    return {"name": name, "primitives": [prim]}, len(T2)


def write_part(path, name, V_mm, T, N=None):
    buf = _Buf()
    mesh, n = _mesh(buf, name, V_mm * 0.001, T, N=N)
    gltf = {"asset": {"version": "2.0", "generator": "equipment_factory cad/rod_glb.py"}, "scene": 0,
            "scenes": [{"nodes": [0]}], "nodes": [{"name": name, "mesh": 0}], "meshes": [mesh]}
    _finish(path, gltf, buf)
    return n


def write_assembly(path, tree, materials):
    """tree: {"name", "translation" (m)?, "mesh": (P_m, T, material_name) | (P_m, T, N, material_name) |
    {"P", "T", "N", "UV", "TAN", "material"}?, "children": [...], "extras"?}.
    materials: {name: {"baseColorFactor", "metallicFactor", "roughnessFactor", "_textures"?}}; _textures (rod_uv)
    = {"base", "orm", "normal"}: picture URIs relative to the GLB (shared, not embedded). Returns triangles written."""
    buf = _Buf()
    nodes, meshes = [], []
    mat_names = list(materials)
    images, textures = [], []

    def tex(uri):
        if uri not in images:
            images.append(uri)
            textures.append({"sampler": 0, "source": len(images) - 1})
        return images.index(uri)

    mats = []
    for k, v in materials.items():
        pbr = {kk: vv for kk, vv in v.items() if not kk.startswith("_")}
        m = {"name": k, "pbrMetallicRoughness": pbr}
        t = v.get("_textures")
        if t:
            pbr["baseColorTexture"] = {"index": tex(t["base"])}
            pbr["metallicRoughnessTexture"] = {"index": tex(t["orm"])}
            m["occlusionTexture"] = {"index": tex(t["orm"])}
            m["normalTexture"] = {"index": tex(t["normal"]), "scale": float(t.get("normal_scale", 1.0))}
            m["extras"] = {"texture_kind": t.get("kind")}
        mats.append(m)
    total = [0]

    def emit(nd):
        i = len(nodes)
        node = {"name": nd["name"]}
        nodes.append(node)
        if nd.get("translation") is not None:
            node["translation"] = [float(v) for v in nd["translation"]]
        if nd.get("extras"):
            node["extras"] = nd["extras"]
        if isinstance(nd.get("mesh"), dict):
            d = nd["mesh"]
            m = d["material"]
            mesh, n = _mesh(buf, nd["name"], d["P"], d["T"], mat_names.index(m) if m in mat_names else None,
                            N=d["N"], UV=d["UV"], TAN=d["TAN"])
            meshes.append(mesh)
            node["mesh"] = len(meshes) - 1
            total[0] += n
        elif nd.get("mesh") is not None:
            if len(nd["mesh"]) == 4:
                P, T, N, m = nd["mesh"]
            else:
                (P, T, m), N = nd["mesh"], None
            mesh, n = _mesh(buf, nd["name"], P, T, mat_names.index(m) if m in mat_names else None, N=N)
            meshes.append(mesh)
            node["mesh"] = len(meshes) - 1
            total[0] += n
        kids = [emit(c) for c in nd.get("children", [])]
        if kids:
            node["children"] = kids
        return i

    root = emit(tree)
    gltf = {"asset": {"version": "2.0", "generator": "equipment_factory cad/rod_glb.py"}, "scene": 0,
            "scenes": [{"nodes": [root]}], "nodes": nodes, "meshes": meshes, "materials": mats}
    if images:
        gltf["images"] = [{"uri": u} for u in images]
        gltf["textures"] = textures
        gltf["samplers"] = [{"magFilter": 9729, "minFilter": 9987, "wrapS": 10497, "wrapT": 10497}]
    _finish(path, gltf, buf)
    return total[0]

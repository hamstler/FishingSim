"""UVs, tangents and textured materials for the rods' game GLBs (the material stage, V0.5).

Every rod part is turned about the blank's axis (the rig's +Y through x = z = 0; sections sit on it), so the
textures are tiles in real millimetres wrapped round that axis: u = the angle x n / 2 pi, v = the rig's y / tile,
n = the whole number of tiles round the part's middle radius (no seam; parts under 3/4 of a tile round take
their true fraction and a seam at -z). Faces across the axis (grip ends, hood rims:
|normal y| > 0.75) get a flat projection on x, z; guide frames and rings (KINDS uv "box") a box projection by the
face's main axis. Each connected piece starts its tiles at its own random offset (two cork grips never show the same
rings). The seam of the wrap lies at -z, the guides' side. Tangents follow glTF (+u, bitangent towards -v).

    texture_tree(tree, spec, tex_prefix)   adds UV/TANGENT to the write_assembly tree's meshes, textures to materials
    retexture(glb_in, glb_out, spec, tex_dir)    the same on a written GLB (no OCC rebuild)

    X:/Gra/FishingSim/build/venv/Scripts/python.exe -I tools/equipment_factory/cad/rod_uv.py BUILDS TEX_DIR [ids...]
        re-dresses BUILDS/<id>/<id>*.glb in place from BUILDS/<id>/<id>.json's spec (catalogue: specs/catalog)
"""
import glob
import hashlib
import json
import os
import struct
import sys

import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from cad.rod_textures import KINDS  # noqa: E402

AXIAL_FLAT = 0.75        # |normal y| above this: flat projection (grip ends, rims)

# the GLB's material -> texture kind (None: plain factors; ceramic rings and epoxy are smooth)
MATERIAL_KIND = {"cork": "cork", "eva": "eva", "shrink": "shrink", "rubber": "rubber", "seat": "seat",
                 "metal_alu": "alu", "metal_frame": "frame", "thread": "thread", "thread_trim": "thread",
                 "blank_tip": "blank_f0", "ceramic": None, "epoxy": None,
                 "cork_flor": "cork_flor", "cork_agglo": "cork_agglo", "cork_burl": "cork_burl",
                 "cork_rubber": "cork_rubber"}
GRIPS = ("rear_grip", "lower_grip", "fore_grip")


def cork_material(grade):
    """look.cork's grade -> the GLB material ("standard" keeps the plain "cork")."""
    return "cork" if grade in (None, "standard") else "cork_" + grade


def split_cork(P, T, y0, spec):
    """The handle's cork mesh (every grip in one) split by grade: each triangle goes to the grip whose span (frame
    mm, spec["handle"]) is nearest its centroid, the grip's grade from spec["look"]["cork"]. Returns
    [(material, P, T, vertex index map)], or None when the spec gives no grades."""
    look = (spec.get("look") or {}).get("cork")
    h = spec.get("handle") or {}
    spans = [(h[k]["y0"], h[k]["y1"], look.get(k.split("_")[0])) for k in GRIPS if h.get(k)] if look else []
    if not spans:
        return None
    yc = (y0 + P[T, 1].mean(1)) * 1000.0
    dist = np.stack([np.maximum(a - yc, 0) + np.maximum(yc - b, 0) for a, b, _ in spans], 1)
    which = np.argmin(dist, 1)
    out = {}
    for i, (_, _, g) in enumerate(spans):
        out.setdefault(cork_material(g), []).append(np.nonzero(which == i)[0])
    parts = []
    for mat, idx in out.items():
        tris = T[np.concatenate(idx)]
        if not len(tris):
            continue
        used = np.unique(tris)
        remap = np.full(len(P), -1, np.int64)
        remap[used] = np.arange(len(used))
        parts.append((mat, used, remap[tris]))
    return parts


def kind_of(material, spec):
    if material == "blank":
        return "blank_f%d" % int((spec.get("look") or {}).get("finish") or 0)
    return MATERIAL_KIND.get(material)


def _seed(*parts):
    return int(hashlib.md5("/".join(map(str, parts)).encode()).hexdigest()[:8], 16)


def components(P, T, weld=1e-6):
    key = np.round(P / weld).astype(np.int64)
    _, inv = np.unique(key, axis=0, return_inverse=True)
    inv = inv.ravel()
    W = inv[T]
    a = np.concatenate([W[:, 0], W[:, 1], W[:, 2]])
    b = np.concatenate([W[:, 1], W[:, 2], W[:, 0]])
    m = int(inv.max()) + 1
    n, lab = connected_components(coo_matrix((np.ones(len(a)), (a, b)), shape=(m, m)), directed=False)
    return n, lab[inv]                    # per original vertex


def uv_tangents(P, T, N, y0, kind, name_seed):
    """P (m, the node's frame), T, N; y0 = the node's rig y (m). Returns (P2, N2, T2, UV, TAN) with vertices split
    where the projection or the wrap differs."""
    spec = KINDS[kind]
    tile = spec["tile_mm"] / 1000.0
    T = T.astype(np.int64)
    ncomp, comp = components(P, T)
    e1, e2 = P[T[:, 1]] - P[T[:, 0]], P[T[:, 2]] - P[T[:, 0]]
    fn = np.cross(e1, e2)
    fn /= np.maximum(np.linalg.norm(fn, axis=1), 1e-30)[:, None]
    r = np.hypot(P[:, 0], P[:, 2])
    theta = np.arctan2(P[:, 0], P[:, 2])                       # 0 at +z (up), the seam at -z (the guides)
    if spec["uv"] == "box":
        ax = np.argmax(np.abs(fn), axis=1)                     # 0 x, 1 y, 2 z
        proj = 1 + ax                                          # 1..3
    else:
        # 0 wrap; 2 flat on x, z (faces across the axis); 3 walls facing round the axis (the sides of a whipping
        # over a guide's foot: wrapped, their edges along the radius got no length in u, v) on (r, y)
        cen = P[T].mean(1)
        tdir = np.stack([np.cos(np.arctan2(cen[:, 0], cen[:, 2])), np.zeros(len(T)),
                         -np.sin(np.arctan2(cen[:, 0], cen[:, 2]))], 1)
        proj = np.where(np.abs(fn[:, 1]) > AXIAL_FLAT, 2,
                        np.where(np.abs(np.einsum("ij,ij->i", fn, tdir)) > AXIAL_FLAT, 3, 0))
    th = theta[T]
    wrap = np.zeros_like(T)
    cyl = (proj == 0) | ((proj == 2) & (spec.get("flat") == "polar"))
    span = th.max(1) - th.min(1)
    cross = cyl & (span > np.pi)
    wrap[cross] = (th[cross] < 0).astype(np.int64)
    key = (T * 8 + proj[:, None] * 2 + wrap).ravel()
    uk, first, inv = np.unique(key, return_index=True, return_inverse=True)
    inv = inv.ravel()
    old = uk // 8
    pk = (uk % 8) // 2
    wk = uk % 2
    P2, N2 = P[old], N[old]
    c2 = comp[old]
    # per component: tiles round its middle radius, random offsets
    rng = np.random.default_rng(name_seed)
    offs = rng.random((ncomp, 2))
    nrep = np.ones(ncomp)
    for c in range(ncomp):
        rc = r[comp == c]
        around = 2 * np.pi * np.median(rc) / tile
        # whole tiles round (no seam) where the part is at least 3/4 of a tile round; thinner parts (the blank's
        # upper sections, 1-3 mm across) take their true share of a tile and a seam at -z, the guides' side:
        # one tile forced round a 1 mm tip squeezed the texture 6x (rod_material_qa)
        nrep[c] = np.round(around) if around >= 0.75 else around
    yv = P2[:, 1] + y0
    UV = np.zeros((len(old), 2))
    th2 = theta[old] + 2 * np.pi * wk
    m = pk == 0
    UV[m, 0] = th2[m] / (2 * np.pi) * nrep[c2[m]]
    UV[m, 1] = -yv[m] / tile
    if spec["uv"] == "box":
        for p, (a, b) in ((1, (2, 1)), (2, (0, 2)), (3, (0, 1))):  # x -> (z, y), y -> (x, z), z -> (x, y)
            m = pk == p
            A = P2[m, a] if a != 1 else yv[m]
            B = P2[m, b] if b != 1 else yv[m]
            UV[m, 0], UV[m, 1] = A / tile, -B / tile
    else:
        m = pk == 2
        if spec.get("flat") == "polar":                       # turned faces: rings round the axis
            UV[m, 0] = th2[m] / (2 * np.pi) * nrep[c2[m]]
            UV[m, 1] = -r[old][m] / tile
        else:
            UV[m, 0], UV[m, 1] = P2[m, 0] / tile, -P2[m, 2] / tile
        m = pk == 3
        UV[m, 0], UV[m, 1] = r[old][m] / tile, -yv[m] / tile
    UV += offs[c2]
    # keep the numbers small: each component shifted by whole tiles
    for c in range(ncomp):
        mc = c2 == c
        if mc.any():
            UV[mc] -= np.floor(UV[mc].min(0))
    T2 = inv.reshape(-1, 3)
    # tangents (Lengyel), bitangent towards -v (glTF)
    p0, p1, p2 = P2[T2[:, 0]], P2[T2[:, 1]], P2[T2[:, 2]]
    q0, q1, q2 = UV[T2[:, 0]], UV[T2[:, 1]], UV[T2[:, 2]]
    E1, E2 = p1 - p0, p2 - p0
    du1, dv1 = q1[:, 0] - q0[:, 0], q1[:, 1] - q0[:, 1]
    du2, dv2 = q2[:, 0] - q0[:, 0], q2[:, 1] - q0[:, 1]
    det = du1 * dv2 - du2 * dv1
    ok = np.abs(det) > 1e-14
    rr = np.where(ok, 1.0 / np.where(ok, det, 1.0), 0.0)[:, None]
    sdir = (E1 * dv2[:, None] - E2 * dv1[:, None]) * rr
    tdir = (E2 * du1[:, None] - E1 * du2[:, None]) * rr
    S = np.zeros_like(P2)
    Tt = np.zeros_like(P2)
    for k in range(3):
        np.add.at(S, T2[:, k], sdir)
        np.add.at(Tt, T2[:, k], tdir)
    Nn = N2 / np.maximum(np.linalg.norm(N2, axis=1), 1e-20)[:, None]
    tan = S - Nn * np.einsum("ij,ij->i", Nn, S)[:, None]
    ln = np.linalg.norm(tan, axis=1)
    bad = ln < 1e-12
    if bad.any():                                              # any direction across the normal
        alt = np.where(np.abs(Nn[bad, 0:1]) < 0.9, np.array([[1.0, 0, 0]]), np.array([[0, 1.0, 0]]))
        tb = alt - Nn[bad] * np.einsum("ij,ij->i", Nn[bad], alt)[:, None]
        tan[bad] = tb
        ln[bad] = np.linalg.norm(tb, axis=1)
    tan /= np.maximum(ln, 1e-20)[:, None]
    w = np.where(np.einsum("ij,ij->i", np.cross(Nn, tan), -Tt) < 0, -1.0, 1.0)
    TAN = np.concatenate([tan, w[:, None]], 1)
    return P2, N2, T2, UV, TAN


def textured_material(name, factors, kind, tex_prefix):
    m = dict(factors)
    if kind is None:
        return m
    if not KINDS[kind]["tint"]:
        m["baseColorFactor"] = [1.0, 1.0, 1.0, 1.0]
    m["metallicFactor"] = 1.0
    m["roughnessFactor"] = 1.0
    m["_textures"] = {"base": tex_prefix + kind + "_base.png", "orm": tex_prefix + kind + "_orm.png",
                      "normal": tex_prefix + kind + "_nrm.png", "kind": kind}
    return m


def _mesh_materials(nd):
    m = nd.get("mesh")
    out = [m["material"]] if isinstance(m, dict) else []
    for c in nd.get("children", []):
        out += _mesh_materials(c)
    return out


def texture_tree(tree, materials, spec, tex_prefix):
    """tree as rod_glb.write_assembly takes it (meshes (P, T, N, material) in metres, translations in metres).
    Returns (tree, materials) with UV/TAN meshes (dicts) and textured materials."""
    rid = spec.get("id", "rod")

    def walk(nd, y_parent):
        y = y_parent + (nd.get("translation") or [0, 0, 0])[1]
        mesh = nd.get("mesh")
        if mesh is not None and not isinstance(mesh, dict):
            if len(mesh) == 4:
                P, T, N, mat = mesh
            else:
                (P, T, mat), N = mesh, None
            P, T = np.asarray(P, float), np.asarray(T)
            parts = split_cork(P, T, y, spec) if mat == "cork" and N is not None else None
            if parts is None:
                parts = [(mat, np.arange(len(P)), T)]
            meshes = []
            for pm, used, pt in parts:
                kind = kind_of(pm, spec)
                if kind is not None and N is not None:
                    P2, N2, T2, UV, TAN = uv_tangents(P[used], pt, np.asarray(N, float)[used], y, kind,
                                                      _seed(rid, nd["name"], *([pm] if pm != mat else [])))
                    meshes.append({"P": P2, "T": T2, "N": N2, "UV": UV, "TAN": TAN, "material": pm})
                else:
                    meshes.append(nd["mesh"])
            nd["mesh"] = meshes[0]
            for (pm, _, _), m in zip(parts[1:], meshes[1:]):      # other grades: child nodes at the same place
                nd.setdefault("children", []).append({"name": nd["name"] + "_" + pm.split("_", 1)[-1], "mesh": m})
                used_mats.add(pm)
        for c in nd.get("children", []):
            walk(c, y)

    used_mats = set()
    walk(tree, 0.0)
    for nd_mat in list(used_mats) + [m for m in _mesh_materials(tree) if m.startswith("cork_")]:
        if nd_mat not in materials:
            materials[nd_mat] = dict(materials["cork"])
    mats = {k: textured_material(k, v, kind_of(k, spec), tex_prefix) for k, v in materials.items()}
    return tree, mats


# ----------------------------------------------------------------------------------------- reading a written GLB
def read_glb(path):
    data = open(path, "rb").read()
    magic, ver, ln = struct.unpack_from("<III", data, 0)
    jl, jt = struct.unpack_from("<II", data, 12)
    g = json.loads(data[20:20 + jl])
    bl, bt = struct.unpack_from("<II", data, 20 + jl)
    blob = data[28 + jl:28 + jl + bl]
    return g, blob


def _acc(g, blob, i):
    a = g["accessors"][i]
    v = g["bufferViews"][a["bufferView"]]
    dt = {5126: np.float32, 5125: np.uint32, 5123: np.uint16}[a["componentType"]]
    nc = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}[a["type"]]
    arr = np.frombuffer(blob, dt, a["count"] * nc, v.get("byteOffset", 0) + a.get("byteOffset", 0))
    return arr.reshape(-1, nc) if nc > 1 else arr


def glb_tree(path):
    """(tree, materials) of a GLB written by rod_glb.write_assembly."""
    g, blob = read_glb(path)
    mats = {}
    names = []
    for m in g.get("materials", []):
        pbr = dict(m.get("pbrMetallicRoughness", {}))
        for k in ("baseColorTexture", "metallicRoughnessTexture"):
            pbr.pop(k, None)
        mats[m["name"]] = pbr
        names.append(m["name"])

    def node(i):
        n = g["nodes"][i]
        nd = {"name": n["name"]}
        if "translation" in n:
            nd["translation"] = n["translation"]
        if "extras" in n:
            nd["extras"] = n["extras"]
        if "mesh" in n:
            pr = g["meshes"][n["mesh"]]["primitives"][0]
            P = _acc(g, blob, pr["attributes"]["POSITION"]).astype(np.float64)
            N = _acc(g, blob, pr["attributes"]["NORMAL"]).astype(np.float64)
            T = _acc(g, blob, pr["indices"]).astype(np.int64).reshape(-1, 3)
            nd["mesh"] = (P, T, N, names[pr["material"]] if "material" in pr else None)
        if "children" in n:
            nd["children"] = [node(c) for c in n["children"]]
        return nd

    return node(g["scenes"][0]["nodes"][0]), mats


def retexture(glb_in, glb_out, spec, tex_dir):
    from cad.rod_glb import write_assembly
    tree, mats = glb_tree(glb_in)
    prefix = os.path.relpath(tex_dir, os.path.dirname(os.path.abspath(glb_out))).replace("\\", "/") + "/"
    tree, mats = texture_tree(tree, mats, spec, prefix)
    return write_assembly(glb_out, tree, mats)


def spec_for(builds, rid):
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    for p in (os.path.join(builds, rid, "spec.json"), os.path.join(here, "specs", "catalog", rid + ".json"),
              os.path.join(here, "specs", rid + ".json")):
        if os.path.exists(p):
            return json.load(open(p, encoding="utf-8"))
    raise FileNotFoundError("no spec for " + rid)


def main():
    builds, tex = sys.argv[1], sys.argv[2]
    ids = sys.argv[3:] or sorted(d for d in os.listdir(builds) if os.path.exists(os.path.join(builds, d, d + ".glb")))
    for rid in ids:
        spec = spec_for(builds, rid)
        for f in sorted(glob.glob(os.path.join(builds, rid, rid + "*.glb"))):
            n = retexture(f, f, spec, tex)
            print("[rod_uv] %s %d triangles" % (os.path.basename(f), n), flush=True)


if __name__ == "__main__":
    main()

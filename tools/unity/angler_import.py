#!/usr/bin/env python3
"""The factory angler (Project Precision: V0.3 body, V0.5 fishing clips) for the Unity game, in one command.

    python -I tools/unity/angler_import.py [--v03 DIR_OR_GLB] [--v05 DIR] [--out DIR] [--max 2048]
    python -I tools/unity/angler_import.py --gear-only [--rod rod_raiden_270] [--reel reel_r001_hokuto_szczyt_c2500s]
    python -I tools/unity/angler_import.py --clips-only [--v05 DIR]

Defaults: the newest builds in X:/Gra/angler-factory-builds (v03* with angler_v03.glb, v05 with angler_anim_v05.glb)
into unity/Assets/StreamingAssets/Models/angler. Run it again when the model-catalog session releases the final V0.3 or
the angler-anim session the final V0.5 clips: the game reads only what this writes, nothing in the code names a build.

What it writes (ModelLibrary ids angler/angler_v03 and angler/angler_anim_v05):
  angler_v03.glb       the body as built (65-bone skeleton, its meshes, materials and pictures), plus LOD meshes made
                       here (<mesh>_LOD1 ~40 %, <mesh>_LOD2 ~15 % of the triangles): solid meshes by vertex clustering
                       that keeps the UV islands apart, cut-out strand cards (hair, brows, lashes: alphaMode MASK) by
                       leaving out whole cards (50 % / 20 % of them; clustering crumpled the cards); teeth, tongue and the
                       cornea left out from LOD1, eyes, brows and lashes too from LOD2; the albedo pictures without alpha
                       re-encoded as JPEG (normal maps and cut-outs stay PNG); the scene is named AnglerScene, the same as
                       the clips' (the clips' paths start there).
  angler_v03.json      the source's json (pelvis_scale, materials) + "lods" (meshes per level, triangles) + "source" +
                       "iris" (the irises' centres on the eye picture in Unity's UV, u0 v0 u1 v1: one iris twice when the
                       eyes share it) and "iris_radius", found on the picture for FS/Eye.
  angler_anim_v05.glb  the clips only: every node (skeleton and the drive nodes Rod, Rod_Seg0..9, Reel, Reel_*), the 15
                       animations and their data; no meshes, skins or pictures (29 MB -> ~3 MB).
  factory/<rod>.glb/.json, factory/<reel>.glb/.json and textures/*.png: the angler's gear (AnglerMotion.FactoryRodId /
                       FactoryReelId) as Project Precision built it (X:/Gra/equipment-factory-builds: rod_catalog/<rod>/,
                       family/game/), unchanged; the rod's glb names its pictures ../textures/<name>.png, copied beside.
  angler_anim_v05.json clips.json's facts per clip (length, loop, events, physics) + what the game needs, measured here
                       by forward kinematics on the clips: crank turns per second and in all (> 0 forwards), the crank's
                       angle at t = 0, the cast's back pose (the rod's highest pitch before the release), the bail's open
                       span, the rod's pitch range, the feet's lowest point (the soles on the ground).
"""
import argparse
import glob
import io
import json
import os
import struct
import sys

import numpy as np
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
BUILDS = "X:/Gra/angler-factory-builds"
SCENE = "AnglerScene"

CT = {5126: np.float32, 5123: np.uint16, 5125: np.uint32, 5121: np.uint8, 5122: np.int16, 5120: np.int8}
NC = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}


def read_glb(path):
    data = open(path, "rb").read()
    magic, _, length = struct.unpack_from("<4sII", data, 0)
    if magic != b"glTF":
        raise SystemExit(f"{path}: not a glb")
    off, js, binary = 12, None, b""
    while off < length:
        clen, ctype = struct.unpack_from("<II", data, off)
        chunk = data[off + 8: off + 8 + clen]
        if ctype == 0x4E4F534A:
            js = json.loads(chunk.decode("utf-8"))
        elif ctype == 0x004E4942:
            binary = chunk
        off += 8 + clen
    return js, binary


def write_glb(path, js, binary):
    jb = json.dumps(js, separators=(",", ":")).encode("utf-8")
    jb += b" " * ((4 - len(jb) % 4) % 4)
    binary = bytes(binary) + b"\0" * ((4 - len(binary) % 4) % 4)
    total = 12 + 8 + len(jb) + (8 + len(binary) if binary else 0)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(struct.pack("<4sII", b"glTF", 2, total))
        f.write(struct.pack("<II", len(jb), 0x4E4F534A))
        f.write(jb)
        if binary:
            f.write(struct.pack("<II", len(binary), 0x004E4942))
            f.write(binary)


def accessor(js, binary, i):
    a = js["accessors"][i]
    bv = js["bufferViews"][a["bufferView"]]
    off = bv.get("byteOffset", 0) + a.get("byteOffset", 0)
    n = NC[a["type"]]
    dt = np.dtype(CT[a["componentType"]])
    stride = bv.get("byteStride", 0)
    if stride and stride != n * dt.itemsize:
        raw = np.frombuffer(binary, dtype=np.uint8, count=stride * a["count"], offset=off).reshape(a["count"], stride)
        arr = raw[:, : n * dt.itemsize].copy().view(dt)
    else:
        arr = np.frombuffer(binary, dtype=dt, count=a["count"] * n, offset=off).copy()
    return arr.reshape(a["count"], n)


class Writer:
    """Appends buffer views and accessors to a glb's json and binary."""

    def __init__(self, js, binary):
        self.js, self.bin = js, bytearray(binary)

    def view(self, data, target=None):
        while len(self.bin) % 4:
            self.bin.append(0)
        v = {"buffer": 0, "byteOffset": len(self.bin), "byteLength": len(data)}
        if target:
            v["target"] = target
        self.bin += data
        self.js["bufferViews"].append(v)
        return len(self.js["bufferViews"]) - 1

    def acc(self, arr, ctype, kind, target=None, minmax=False):
        arr = np.ascontiguousarray(arr.astype(CT[ctype]))
        a = {"bufferView": self.view(arr.tobytes(), target), "componentType": ctype, "count": len(arr), "type": kind}
        if minmax:
            a["min"] = arr.min(axis=0).tolist()
            a["max"] = arr.max(axis=0).tolist()
        self.js["accessors"].append(a)
        return len(self.js["accessors"]) - 1


# ---------------------------------------------------------------------------------------------------------- LODs
def islands(count, tris):
    """Connected components of the triangle graph: glTF splits vertices at UV seams, so these are the UV islands."""
    parent = np.arange(count)

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for a, b, c in tris:
        ra, rb, rc = find(a), find(b), find(c)
        parent[rb] = ra
        parent[find(rc)] = ra
    return np.array([find(i) for i in range(count)])


def cluster(pos, tris, isl, cell):
    keys = np.concatenate([np.floor(pos / cell).astype(np.int64), isl[:, None].astype(np.int64)], axis=1)
    _, cid = np.unique(keys, axis=0, return_inverse=True)
    cid = cid.reshape(-1)
    t = cid[tris]
    keep = (t[:, 0] != t[:, 1]) & (t[:, 1] != t[:, 2]) & (t[:, 0] != t[:, 2])
    t = t[keep]
    t = np.unique(np.sort(t, axis=1), axis=0, return_index=True)[1]
    return cid, keep, t


def simplify(attrs, tris, target, labels=None):
    """Vertex clustering to about <target> triangles, the UV islands kept apart (no smear across seams). Each cluster
    keeps the attributes of its member nearest the members' mean (valid skin weights, UVs of its own island)."""
    pos = attrs["POSITION"]
    isl = islands(len(pos), tris)
    size = np.ptp(pos, axis=0).max()
    lo, hi = size / 2000.0, size / 4.0
    best = None
    for _ in range(18):
        cell = np.sqrt(lo * hi)
        cid, keep, _ = cluster(pos, tris, isl, cell)
        t = cid[tris][keep]
        n = len(np.unique(np.sort(t, axis=1), axis=0))
        if best is None or abs(n - target) < abs(best[2] - target):
            best = (cell, cid, n)
        if abs(n - target) < target * 0.04:
            break
        if n > target:
            lo = cell
        else:
            hi = cell
    cell, cid, _ = best
    k = cid.max() + 1
    mean = np.zeros((k, 3))
    np.add.at(mean, cid, pos)
    mean /= np.bincount(cid, minlength=k)[:, None]
    d = np.linalg.norm(pos - mean[cid], axis=1)
    order = np.lexsort((d, cid))
    first = order[np.r_[True, cid[order][1:] != cid[order][:-1]]]
    rep = np.empty(k, dtype=np.int64)
    rep[cid[first]] = first
    out = {}
    for name, arr in attrs.items():
        v = arr[rep].copy()
        if name == "POSITION":
            v = mean.astype(arr.dtype)
        elif name == "NORMAL":
            nsum = np.zeros((k, 3))
            np.add.at(nsum, cid, arr)
            v = (nsum / np.maximum(np.linalg.norm(nsum, axis=1, keepdims=True), 1e-9)).astype(arr.dtype)
        out[name] = v
    t = cid[tris]
    ok = (t[:, 0] != t[:, 1]) & (t[:, 1] != t[:, 2]) & (t[:, 0] != t[:, 2])
    t = t[ok]
    _, uniq = np.unique(np.sort(t, axis=1), axis=0, return_index=True)
    t = t[np.sort(uniq)]
    if labels is not None:
        labels = np.asarray(labels)[ok][np.sort(uniq)]
    # drop the unused vertices
    used = np.unique(t)
    remap = -np.ones(k, dtype=np.int64)
    remap[used] = np.arange(len(used))
    for name in out:
        out[name] = out[name][used]
    if labels is not None:
        return out, remap[t], labels
    return out, remap[t]


LOD_SHARE = {1: 0.4, 2: 0.15}
CARD_SHARE = {1: 0.5, 2: 0.2}
LOD_DROP = {1: {"Teeth", "Tongue", "Cornea"}, 2: {"Teeth", "Tongue", "Cornea", "Eyes", "Brows", "Lashes"}}


def thin_cards(attrs, tris, share):
    """Strand cards (hair, brows): every card (a connected piece) kept or left out whole, about <share> of them, spread
    evenly over the head (chosen by a hash of the card's centre, the same every run)."""
    pos = attrs["POSITION"]
    isl = islands(len(pos), tris)
    comp = isl[tris[:, 0]]
    ids, inv, counts = np.unique(comp, return_inverse=True, return_counts=True)
    inv = inv.reshape(-1)
    centre = np.zeros((len(ids), 3))
    np.add.at(centre, inv, pos[tris[:, 0]])
    centre /= counts[:, None]
    h = np.mod(np.sin(centre @ np.array([1298.98, 7823.3, 3771.9])) * 43758.5453, 1.0)
    keep = h < share
    if len(ids) < 20:
        # a few big cards (v11's lashes: 4 strips, one per lid): a hash picks none or all of them, and the lid goes bald;
        # keep every card whole
        keep[:] = True
    t = tris[keep[inv]]
    used = np.unique(t)
    remap = -np.ones(len(pos), dtype=np.int64)
    remap[used] = np.arange(len(used))
    return {name: arr[used] for name, arr in attrs.items()}, remap[t], len(ids)


def add_lods(js, binary):
    w = Writer(js, binary)
    scene_root = js["nodes"][js["scenes"][0]["nodes"][0]]
    mesh_nodes = [(i, n) for i, n in enumerate(js["nodes"]) if "mesh" in n]
    report = {0: {}, 1: {}, 2: {}}
    for ni, node in mesh_nodes:
        mesh = js["meshes"][node["mesh"]]
        prims = list(mesh["primitives"])
        report[0][node["name"]] = 0
        per_level = {1: [], 2: []}
        if len(prims) > 1 and len({json.dumps(p["attributes"], sort_keys=True) for p in prims}) == 1:
            # several materials over one vertex set (the Meshy body, meshy_body.py: cloth and skin): simplified
            # together, the coarse triangles split by material again over one new vertex set (glTFast keeps one
            # renderer with sub-meshes only for primitives on the same accessors)
            attrs = {k: accessor(js, binary, v) for k, v in prims[0]["attributes"].items()}
            tl = [accessor(js, binary, p["indices"]).reshape(-1, 3).astype(np.int64) for p in prims]
            tris = np.vstack(tl)
            lab = np.concatenate([np.full(len(t), k) for k, t in enumerate(tl)])
            report[0][node["name"]] = len(tris)
            for level in (1, 2):
                if node["name"] in LOD_DROP[level]:
                    continue
                out, t, tlab = simplify(attrs, tris, max(int(len(tris) * LOD_SHARE[level]), 60), labels=lab)
                new_attrs = {}
                for name, arr in out.items():
                    src = js["accessors"][prims[0]["attributes"][name]]
                    new_attrs[name] = w.acc(arr, src["componentType"], src["type"], 34962, minmax=name == "POSITION")
                for k, p in enumerate(prims):
                    sel = t[tlab == k]
                    if len(sel):
                        idx = w.acc(sel.reshape(-1, 1), 5125, "SCALAR", 34963)
                        per_level[level].append(({"attributes": dict(new_attrs), "indices": idx,
                                                  "material": p.get("material", 0), "mode": 4}, len(sel)))
            prims = []
        for prim in prims:
            tris = accessor(js, binary, prim["indices"]).reshape(-1, 3).astype(np.int64)
            report[0][node["name"]] += len(tris)
            attrs = {k: accessor(js, binary, v) for k, v in prim["attributes"].items()}
            used = np.unique(tris)
            if len(prims) > 1:
                remap = -np.ones(len(next(iter(attrs.values()))), dtype=np.int64)
                remap[used] = np.arange(len(used))
                attrs = {k: v[used] for k, v in attrs.items()}
                tris = remap[tris]
            cards = js["materials"][prim["material"]].get("alphaMode") == "MASK" if "material" in prim else False
            for level in (1, 2):
                if node["name"] in LOD_DROP[level]:
                    continue
                if cards:
                    out, t, n_cards = thin_cards(attrs, tris, CARD_SHARE[level])
                    print(f"  {node['name']} LOD{level}: {len(t)} of {len(tris)} triangles ({CARD_SHARE[level]:.0%} of {n_cards} cards)")
                else:
                    target = max(int(len(tris) * LOD_SHARE[level]), 60)
                    out, t = simplify(attrs, tris, target)
                new_attrs = {}
                for name, arr in out.items():
                    src = js["accessors"][prim["attributes"][name]]
                    new_attrs[name] = w.acc(arr, src["componentType"], src["type"], 34962, minmax=name == "POSITION")
                idx = w.acc(t.reshape(-1, 1), 5125, "SCALAR", 34963)
                per_level[level].append(({"attributes": new_attrs, "indices": idx, "material": prim.get("material", 0), "mode": 4}, len(t)))
        for level in (1, 2):
            if not per_level[level]:
                continue
            t_count = sum(n for _, n in per_level[level])
            js["meshes"].append({"name": f"{mesh.get('name', node['name'])}_LOD{level}",
                                 "primitives": [p for p, _ in per_level[level]]})
            nn = {"name": f"{node['name']}_LOD{level}", "mesh": len(js["meshes"]) - 1}
            if "skin" in node:
                nn["skin"] = node["skin"]
            js["nodes"].append(nn)
            scene_root.setdefault("children", []).append(len(js["nodes"]) - 1)
            report[level][node["name"]] = t_count
    return w, report


SKIN_MAX = 4096   # the skin's atlas keeps the factory's 4K (face and hands: ~1.2 px a millimetre); the game compresses it
# the garments the factory paints at 4096 keep it too (the user, 2026-12-14: "tekstury wysokiej jakości"; block compressed
# in the game: ~21 MB a garment with its normal map and roughness)
CLOTH_4K = {"shirt", "trousers", "vest"}


def recode_pictures(js, binary, max_side, skin_max=SKIN_MAX):
    """Albedo without alpha -> JPEG 92; normal maps and alpha stay PNG; all at most max_side, the skin's at most
    skin_max. The skin's metal-roughness alpha (its thinness for the light) is capped at 247: 1 means "no map" to FS/Skin,
    and the game's block compression would round the ears' 1.0 onto it."""
    normal_images, skin_images, skin_mr = set(), set(), set()
    src_of = lambda t: js["textures"][t["index"]]["source"]
    for m in js.get("materials", []):
        if "normalTexture" in m:
            normal_images.add(src_of(m["normalTexture"]))
        if m.get("name", "").lower() in CLOTH_4K:
            pbr = m.get("pbrMetallicRoughness", {})
            for t in (m.get("normalTexture"), pbr.get("baseColorTexture"), pbr.get("metallicRoughnessTexture")):
                if t:
                    skin_images.add(src_of(t))
        if m.get("name", "").lower() == "skin":
            pbr = m.get("pbrMetallicRoughness", {})
            for t in (m.get("normalTexture"), m.get("occlusionTexture"), pbr.get("baseColorTexture"), pbr.get("metallicRoughnessTexture")):
                if t:
                    skin_images.add(src_of(t))
            if pbr.get("metallicRoughnessTexture"):
                skin_mr.add(src_of(pbr["metallicRoughnessTexture"]))
    views = [binary[v.get("byteOffset", 0): v.get("byteOffset", 0) + v["byteLength"]] for v in js["bufferViews"]]
    for ii, im in enumerate(js.get("images", [])):
        data = views[im["bufferView"]]
        pic = Image.open(io.BytesIO(data))
        pic.load()
        if ii in skin_mr and pic.mode == "RGBA":
            a = np.asarray(pic).copy()
            a[..., 3] = np.minimum(a[..., 3], 247)
            pic = Image.fromarray(a, "RGBA")
        limit = skin_max if ii in skin_images else max_side
        if max(pic.size) > limit:
            k = limit / max(pic.size)
            pic = pic.resize((max(1, round(pic.size[0] * k)), max(1, round(pic.size[1] * k))), Image.LANCZOS)
        buf = io.BytesIO()
        has_alpha = pic.mode in ("RGBA", "LA") and np.asarray(pic.getchannel("A")).min() < 250
        if ii in normal_images or has_alpha:
            pic.save(buf, "PNG", optimize=False)
            im["mimeType"] = "image/png"
        else:
            pic.convert("RGB").save(buf, "JPEG", quality=92)
            im["mimeType"] = "image/jpeg"
        views[im["bufferView"]] = buf.getvalue()
    # rebuild the binary from the views
    out = bytearray()
    for v, data in zip(js["bufferViews"], views):
        while len(out) % 4:
            out.append(0)
        v["byteOffset"] = len(out)
        v["byteLength"] = len(data)
        out += data
    return bytes(out)


def find_irises(js, binary):
    """The irises on the eye material's picture: saturated or dark round blobs on the light sclera (the painted shadow of
    the lid is grey, so it is left out). Returns ([u0, v0, u1, v1] in Unity's UV (v up), radius in UV) or None."""
    from scipy import ndimage
    mats = [m for m in js.get("materials", []) if m.get("name", "").lower() in ("eyes", "eye")]
    tex = mats[0].get("pbrMetallicRoughness", {}).get("baseColorTexture") if mats else None
    if tex is None:
        return None
    view = js["bufferViews"][js["images"][js["textures"][tex["index"]]["source"]]["bufferView"]]
    pic = Image.open(io.BytesIO(binary[view.get("byteOffset", 0): view.get("byteOffset", 0) + view["byteLength"]]))
    side = 512
    a = np.asarray(pic.convert("RGB").resize((side, side), Image.BILINEAR)).astype(np.float32) / 255.0
    hi, lo = a.max(axis=2), a.min(axis=2)
    sat = (hi - lo) / np.maximum(hi, 1e-4)
    mask = ((sat > 0.2) & (hi < 0.85)) | (hi < 0.12)
    mask = ndimage.binary_fill_holes(ndimage.binary_opening(mask, iterations=2))
    labels, n = ndimage.label(mask)
    blobs = []
    for i in range(1, n + 1):
        ys, xs = np.nonzero(labels == i)
        if len(xs) < side * side * 0.004:
            continue
        r = np.sqrt(len(xs) / np.pi)
        # round: the blob fills most of its bounding circle
        if len(xs) / (np.pi * max(np.ptp(xs), np.ptp(ys)) ** 2 / 4 + 1) < 0.6:
            continue
        blobs.append((len(xs), xs.mean() / side, 1.0 - ys.mean() / side, r / side))
    blobs = sorted(blobs, reverse=True)[:2]
    if not blobs:
        return None
    blobs = sorted(blobs, key=lambda b: b[1])
    u0, v0 = blobs[0][1], blobs[0][2]
    u1, v1 = blobs[-1][1], blobs[-1][2]
    radius = float(np.mean([b[3] for b in blobs]))
    return [round(float(x), 4) for x in (u0, v0, u1, v1)], round(radius, 4)


def metric_uv(js, binary):
    """TEXCOORD_1 in metres on the skin and the clothes, for the game's pores and weave (FS/Skin, FS/Cloth: a pore or a
    thread is a fixed size on the body whatever the atlas gives that part). The clothes' TEXCOORD_1 counts tiles of
    their photographed cloth (material extras detail_map.tile_m metres a tile): scaled to metres. The body has none:
    each UV island's UVs times its metres per UV unit (from the bind pose's areas). Returns the new binary and a
    report; the levels of detail made after it carry the set along."""
    w = Writer(js, binary)
    rep = {}
    for mesh in js["meshes"]:
        for prim in mesh["primitives"]:
            mat = js["materials"][prim["material"]] if "material" in prim else {}
            att = prim["attributes"]
            dm = mat.get("extras", {}).get("detail_map", {})
            if "TEXCOORD_1" in att and dm.get("tile_m"):
                uv1 = accessor(js, binary, att["TEXCOORD_1"]).astype(np.float64) * float(dm["tile_m"])
                rep[mesh.get("name")] = f"cloth tiles x {dm['tile_m']} m"
            elif "TEXCOORD_1" not in att and mat.get("name", "").lower() == "skin" and "TEXCOORD_0" in att:
                pos = accessor(js, binary, att["POSITION"]).astype(np.float64)
                uv = accessor(js, binary, att["TEXCOORD_0"]).astype(np.float64)
                tris = accessor(js, binary, prim["indices"]).reshape(-1, 3).astype(np.int64)
                isl = islands(len(pos), tris)
                comp = isl[tris[:, 0]]
                a3 = 0.5 * np.linalg.norm(np.cross(pos[tris[:, 1]] - pos[tris[:, 0]], pos[tris[:, 2]] - pos[tris[:, 0]]), axis=1)
                e1, e2 = uv[tris[:, 1]] - uv[tris[:, 0]], uv[tris[:, 2]] - uv[tris[:, 0]]
                a2 = 0.5 * np.abs(e1[:, 0] * e2[:, 1] - e1[:, 1] * e2[:, 0])
                ids, inv = np.unique(comp, return_inverse=True)
                s3, s2 = np.zeros(len(ids)), np.zeros(len(ids))
                np.add.at(s3, inv.reshape(-1), a3)
                np.add.at(s2, inv.reshape(-1), a2)
                k_isl = np.sqrt(s3 / np.maximum(s2, 1e-12))
                k = np.zeros(len(pos))
                k[tris[:, 0]] = k_isl[inv.reshape(-1)]
                k[tris[:, 1]] = k_isl[inv.reshape(-1)]
                k[tris[:, 2]] = k_isl[inv.reshape(-1)]
                uv1 = uv * k[:, None]
                big = np.argsort(-s3)[:6]
                rep[mesh.get("name")] = {"islands": int(len(ids)),
                                         "m_per_uv_largest": [round(float(k_isl[i]), 3) for i in big]}
            else:
                continue
            att["TEXCOORD_1"] = w.acc(uv1.astype(np.float32), 5126, "VEC2", 34962)
    # primitives over one vertex set (the Meshy body's cloth and skin) keep one attribute set: the skin's metres to all
    for mesh in js["meshes"]:
        with1 = [p for p in mesh["primitives"] if "TEXCOORD_1" in p["attributes"]]
        for p in mesh["primitives"]:
            if "TEXCOORD_1" not in p["attributes"]:
                for q in with1:
                    if q["attributes"]["POSITION"] == p["attributes"]["POSITION"]:
                        p["attributes"]["TEXCOORD_1"] = q["attributes"]["TEXCOORD_1"]
                        break
    if rep:
        print("metric TEXCOORD_1:", json.dumps(rep))
    return bytes(w.bin), rep


def body(src_glb, src_json, out_dir, max_side, name="angler_v03"):
    js, binary = read_glb(src_glb)
    js["scenes"][0]["name"] = SCENE
    iris = find_irises(js, binary)
    binary = recode_pictures(js, binary, max_side)
    binary, uv_report = metric_uv(js, binary)
    w, report = add_lods(js, binary)
    js["buffers"] = [{"byteLength": len(w.bin)}]
    out = os.path.join(out_dir, name + ".glb")
    write_glb(out, js, w.bin)
    meta = json.load(open(src_json, encoding="utf-8")) if os.path.exists(src_json) else {}
    meta["lods"] = {str(k): v for k, v in report.items()}
    meta["lod_triangles"] = {str(k): int(sum(v.values())) for k, v in report.items()}
    meta["source"] = os.path.abspath(src_glb).replace("\\", "/")
    meta["metric_uv1"] = uv_report
    if iris is not None:
        meta["iris"], meta["iris_radius"] = iris
        print(f"irises at {iris[0]} (Unity UV), radius {iris[1]}")
    json.dump(meta, open(os.path.join(out_dir, name + ".json"), "w", encoding="utf-8"), indent=1)
    print(f"body: {out} ({os.path.getsize(out) / 1e6:.1f} MB), triangles per level {meta['lod_triangles']}")


# ---------------------------------------------------------------------------------------------------------- clips
def qm(q):
    x, y, z, w_ = q
    return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w_), 2 * (x * z + y * w_)],
                     [2 * (x * y + z * w_), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w_)],
                     [2 * (x * z - y * w_), 2 * (y * z + x * w_), 1 - 2 * (x * x + y * y)]])


class Fk:
    def __init__(self, js, binary):
        self.js, self.bin, self.N = js, binary, js["nodes"]
        self.idx = {n.get("name"): i for i, n in enumerate(self.N)}
        self.parent = {c: i for i, n in enumerate(self.N) for c in n.get("children", [])}
        self.cache = {}

    def curves(self, anim):
        key = id(anim)
        if key not in self.cache:
            out = []
            for ch in anim["channels"]:
                s = anim["samplers"][ch["sampler"]]
                out.append((ch["target"]["node"], ch["target"]["path"], accessor(self.js, self.bin, s["input"])[:, 0],
                            accessor(self.js, self.bin, s["output"])))
            self.cache[key] = out
        return self.cache[key]

    def sample(self, anim, t):
        loc = {}
        for i, n in enumerate(self.N):
            loc[i] = [np.array(n.get("translation", [0, 0, 0]), float), np.array(n.get("rotation", [0, 0, 0, 1]), float),
                      np.array(n.get("scale", [1, 1, 1]), float)]
        for node, path, ti, v in self.curves(anim):
            k = int(np.clip(np.searchsorted(ti, t), 0, len(ti) - 1))
            if k > 0 and ti[k] > t:
                a = (t - ti[k - 1]) / (ti[k] - ti[k - 1])
                val = v[k - 1] * (1 - a) + v[k] * a
                if path == "rotation":
                    val = val / np.linalg.norm(val)
            else:
                val = v[k]
            loc[node][{"translation": 0, "rotation": 1, "scale": 2}[path]] = np.array(val, float)
        world = {}

        def w(i):
            if i not in world:
                t_, r, s = loc[i]
                m = np.eye(4)
                m[:3, :3] = qm(r) * s
                m[:3, 3] = t_
                world[i] = w(self.parent[i]) @ m if i in self.parent else m
            return world[i]

        return lambda name: w(self.idx[name])


def clip_facts(fk, anim, info):
    fps = info.get("fps", 30)
    length = max(accessor(fk.js, fk.bin, s["input"])[-1, 0] for s in anim["samplers"])
    times = np.linspace(0.0, length, max(2, int(round(length * fps)) + 1))
    turns, prev, total, pitch, bail, foot = [], None, 0.0, [], [], []
    for t in times:
        w = fk.sample(anim, t)
        reel, crank, rod, bl = w("Reel"), w("Reel_Crank"), w("Rod"), w("Reel_Bail")
        rot = np.linalg.inv(reel[:3, :3]) @ crank[:3, :3]
        ang = np.arctan2(rot[2, 1], rot[1, 1])
        if prev is not None:
            total += (ang - prev + np.pi) % (2 * np.pi) - np.pi
        prev = ang
        # V0.5's convention: turning forwards is a negative angle about the crank's +X in glTF (measured on reel_loop)
        turns.append(-total / (2 * np.pi))
        ax = rod[:3, 1]
        # the blank's elevation in the angler's vertical plane (he faces +Z): 90 = upright, > 90 back over his head
        pitch.append(float(np.degrees(np.arctan2(ax[1], ax[2]))))
        # the bail's opening: the bail's turn about its own hinge relative to the rotor (Reel_Rotor)
        rb = np.linalg.inv(w("Reel_Rotor")[:3, :3]) @ bl[:3, :3]
        bail.append(float(np.degrees(np.arccos(np.clip((np.trace(rb) - 1) / 2, -1, 1)))))
        foot.append(min(w(n)[1, 3] for n in ("ball_l", "ball_r", "foot_l", "foot_r")))
    turns = np.array(turns)
    crank0 = 0.0
    w0 = fk.sample(anim, 0.0)
    rot0 = np.linalg.inv(w0("Reel")[:3, :3]) @ w0("Reel_Crank")[:3, :3]
    crank0 = float(np.degrees(np.arctan2(rot0[2, 1], rot0[1, 1])))
    facts = {k: info[k] for k in ("length", "loop", "events", "physics", "kind", "status", "crank_turns", "turns_per_second",
                                   "line_m", "line_per_turn_m", "spool_slip_turns", "line_given_m", "lift_deg", "drag_turn_deg",
                                   "drag_setting_change") if k in info}
    facts["length"] = float(length)
    facts["crank_turns_total"] = round(float(turns[-1]), 4)
    facts["crank_turns_curve"] = [round(float(x), 4) for x in turns]
    facts["crank_deg_at_0"] = round(crank0, 2)
    facts["rod_pitch_deg"] = [round(min(pitch), 1), round(max(pitch), 1)]
    facts["rod_pitch_curve"] = [round(x, 1) for x in pitch]
    opened = [t for t, b in zip(times, bail) if b > 45.0]
    facts["bail_open_s"] = [round(float(opened[0]), 3), round(float(opened[-1]), 3)] if opened else None
    facts["feet_lowest_m"] = round(float(min(foot)), 4)
    release = (info.get("events") or {}).get("release")
    if release is not None:
        before = [(p, t) for p, t in zip(pitch, times) if t <= release]
        facts["back_s"] = round(float(max(before)[1]), 3)
        facts["back_pitch_deg"] = round(float(max(before)[0]), 1)
    facts["curve_fps"] = fps
    return facts


def clips(src_glb, clips_json, out_dir, name="angler_anim_v05"):
    js, binary = read_glb(src_glb)
    info = json.load(open(clips_json, encoding="utf-8")) if os.path.exists(clips_json) else {"clips": {}}
    fk = Fk(js, binary)
    facts = {}
    for anim in js["animations"]:
        facts[anim["name"]] = clip_facts(fk, anim, info["clips"].get(anim["name"], {}))
    # the clips only: nodes without meshes/skins, the animations and their accessors
    used = sorted({s[k] for a in js["animations"] for s in a["samplers"] for k in ("input", "output")})
    w = Writer({"bufferViews": [], "accessors": []}, b"")
    remap = {}
    for i in used:
        arr = accessor(js, binary, i)
        a = js["accessors"][i]
        remap[i] = w.acc(arr, a["componentType"], a["type"], None, minmax=i in {s["input"] for an in js["animations"] for s in an["samplers"]})
    out = {"asset": {"version": "2.0", "generator": "tools/unity/angler_import.py (from " + js["asset"].get("generator", "?") + ")"},
           "scene": 0, "scenes": [{"name": SCENE, "nodes": js["scenes"][0]["nodes"]}],
           "nodes": [{k: v for k, v in n.items() if k not in ("mesh", "skin")} for n in js["nodes"]],
           "animations": [{"name": a["name"], "channels": a["channels"],
                           "samplers": [dict(s, input=remap[s["input"]], output=remap[s["output"]]) for s in a["samplers"]]} for a in js["animations"]],
           "bufferViews": w.js["bufferViews"], "accessors": w.js["accessors"], "buffers": [{"byteLength": len(w.bin)}]}
    path = os.path.join(out_dir, name + ".glb")
    write_glb(path, out, w.bin)
    meta = {"id": info.get("id", "angler_anim"), "fps": info.get("fps", 30), "gear_ratio": info.get("gear_ratio"),
            "reel": info.get("reel"), "rod": info.get("rod"), "conventions": info.get("conventions"),
            "source": os.path.abspath(src_glb).replace("\\", "/"), "clips": facts}
    json.dump(meta, open(os.path.join(out_dir, name + ".json"), "w", encoding="utf-8"), indent=1)
    print(f"clips: {path} ({os.path.getsize(path) / 1e6:.1f} MB), {len(facts)} clips")
    for name, f in facts.items():
        extra = f" back {f['back_s']} s at {f['back_pitch_deg']} deg" if "back_s" in f else ""
        print(f"  {name:20s} {f['length']:.2f} s, crank {f['crank_turns_total']:+.2f} turns, rod pitch {f['rod_pitch_deg']}, "
              f"bail open {f['bail_open_s']}, feet {f['feet_lowest_m']:+.3f} m{extra}")


EQUIP = "X:/Gra/equipment-factory-builds"


def gear(rod, reel, models):
    """The angler's rod and reel from the equipment factory's builds into Models/factory (and the rod's pictures)."""
    import shutil
    sources = [(os.path.join(EQUIP, "rod_catalog", rod, rod + ".glb"), True),
               (os.path.join(EQUIP, "family", "game", reel + ".glb"), False)]
    os.makedirs(os.path.join(models, "factory"), exist_ok=True)
    for glb, pictures in sources:
        for path in (glb, glb[:-4] + ".json"):
            if not os.path.exists(path):
                raise SystemExit(f"missing {path}")
            shutil.copy2(path, os.path.join(models, "factory", os.path.basename(path)))
        if not pictures:
            continue
        js, _ = read_glb(glb)
        for image in js.get("images", []):
            uri = image.get("uri")
            if not uri:
                continue
            src = os.path.normpath(os.path.join(os.path.dirname(glb), uri))
            dst = os.path.normpath(os.path.join(models, "factory", uri))
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copy2(src, dst)
        print(f"gear {os.path.basename(glb)}: {len(js.get('images', []))} pictures")
    print(f"gear {rod} + {reel} into {models}")


def newest(pattern, must):
    found = [d for d in glob.glob(pattern) if os.path.exists(os.path.join(d, must))]
    if not found:
        raise SystemExit(f"nothing like {pattern} with {must}")
    return max(found, key=lambda d: os.path.getmtime(os.path.join(d, must)))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--v03", default="", help="folder with angler_v03.glb/.json (default: the newest v03* build)")
    ap.add_argument("--v05", default="", help="folder with angler_anim_v06.glb or angler_anim_v05.glb and clips.json "
                    "(default: v05; the V0.6 clips: X:/Gra/angler-factory-builds/v06)")
    ap.add_argument("--out", default=os.path.join(ROOT, "unity", "Assets", "StreamingAssets", "Models", "angler"))
    ap.add_argument("--max", type=int, default=2048)
    ap.add_argument("--rod", default="rod_raiden_270", help="the angler's factory rod (rod_catalog/<id>)")
    ap.add_argument("--reel", default="reel_r001_hokuto_szczyt_c2500s", help="the angler's factory reel (family/game/<id>)")
    ap.add_argument("--gear-only", action="store_true", help="only the rod and the reel")
    ap.add_argument("--clips-only", action="store_true", help="only the V0.5 clips (the body as it is)")
    ap.add_argument("--body-glb", default="", help="the body's glb when it is not angler_v03.glb (anglerka_v01.glb)")
    ap.add_argument("--as", dest="as_name", default="", help="write the body and the clips as <name>.glb/.json and "
                    "<name>_anim.glb/.json (the female angler: --as anglerka_v01; default angler_v03, angler_anim_v05)")
    a = ap.parse_args()
    if a.clips_only:
        v05 = a.v05 or os.path.join(BUILDS, "v05")
        print("clips from " + v05 + " into " + a.out)
        clips(anim_glb(v05), os.path.join(v05, "clips.json"), a.out, *([a.as_name + "_anim"] if a.as_name else []))
        return
    gear(a.rod, a.reel, os.path.dirname(a.out))
    if a.gear_only:
        return
    v03 = a.v03 or (os.path.dirname(a.body_glb) if a.body_glb else newest(os.path.join(BUILDS, "v03*"), "angler_v03.glb"))
    v05 = a.v05 or os.path.join(BUILDS, "v05")
    if v03.endswith(".glb"):
        v03 = os.path.dirname(v03)
    os.makedirs(a.out, exist_ok=True)
    print(f"V0.3 from {v03}\nV0.5 from {v05}\ninto {a.out}")
    src = a.body_glb or os.path.join(v03, "angler_v03.glb")
    body(src, os.path.splitext(src)[0] + ".json", a.out, a.max, *([a.as_name] if a.as_name else []))
    clips(anim_glb(v05), os.path.join(v05, "clips.json"), a.out, *([a.as_name + "_anim"] if a.as_name else []))


def anim_glb(folder):
    """The clip factory's GLB in a build folder: angler_anim_v06.glb (V0.6 on) or angler_anim_v05.glb. The game keeps
    its ModelLibrary id angler/angler_anim_v05 for either (the clip names, events and nodes did not change)."""
    for name in ("angler_anim_v06.glb", "angler_anim_v05.glb"):
        if os.path.exists(os.path.join(folder, name)):
            return os.path.join(folder, name)
    # a build named by its spec's id (the female angler's round: anglerka_anim_r40.glb): the folder's only *_anim_*.glb
    own = sorted(f for f in os.listdir(folder) if f.endswith(".glb") and "_anim_" in f) if os.path.isdir(folder) else []
    if len(own) == 1:
        return os.path.join(folder, own[0])
    return os.path.join(folder, "angler_anim_v05.glb")


if __name__ == "__main__":
    main()

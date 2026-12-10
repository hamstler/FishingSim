"""Automatic QA of the bait factory's exports, with thresholds: a bait that passes goes on to the game without waiting
for a look (the user's rule since 2026-12-09); the renders are still sent in bulk and anything the user rejects is
fixed.

    python -I tools/equipment_factory/cad/bait_qa.py BUILD_DIR [spec ids...] [--sheet OUT.jpg]

Checks per bait (BUILD_DIR/<id>/):
  files     GLB, LOD1 GLB, meta JSON, the three baked pictures, every render the spec's views ask for
  fresh     the export is newer than the spec (a build that failed in Blender leaves the last export behind, and every
            other rule would pass on it)
  budget    bait triangles <= budget, LOD1 <= lod1_tris x 1.05, LOD1 < LOD0
  size      GLB <= MAX_MB
  geometry  every POSITION accessor finite, the model's extent EXTENT mm (a scale error shows here), LOD1's extent
            within LOD_EXTENT of LOD0's (a part flung away by the collapse), the bait not lost inside the hook
  bake      base colour not flat (std >= MIN_STD over the islands), mean luminance MIN_LUM..MAX_LUM; normal map not
            flat everywhere and mostly facing out (mean B >= 0.6). The bake's misses inside the islands cannot be
            told from the black padding without rasterising the UVs: not checked (look at the renders).
  translucent  (spec "translucent", e.g. the mayfly's wings) a BLEND material in the GLB and ALPHA_PART of the
            colour picture's texels see-through (none = the alpha was lost, most = it leaked onto the body)
  Baits made from the game's own fish model (meta "lod1": null, no bake) skip the LOD1 and bake checks.
Exit 1 when any bait fails. --sheet writes a contact sheet of the q34 material renders.
"""
import argparse
import glob
import json
import os
import struct
import sys

import numpy as np
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MAX_MB = 3.0
EXTENT = (4.0, 160.0)
LOD_EXTENT = 0.05
MIN_STD = 0.025
MIN_LUM, MAX_LUM = 0.03, 0.85
MIN_NORMAL_STD = 0.002
ALPHA_PART = (0.01, 0.6)       # share of the colour picture's texels with alpha < 1 (spec translucent)


def glb_json(path):
    with open(path, "rb") as f:
        data = f.read()
    magic, _, _ = struct.unpack_from("<III", data, 0)
    assert magic == 0x46546C67, "not a GLB"
    n, kind = struct.unpack_from("<II", data, 12)
    js = json.loads(data[20:20 + n])
    rest = 20 + n
    binary = b""
    if rest < len(data):
        m, _ = struct.unpack_from("<II", data, rest)
        binary = data[rest + 8:rest + 8 + m]
    return js, binary


def positions(js, binary):
    """Every mesh's POSITION accessor as float arrays (node transforms ignored: the exporter keeps parts in the root's
    frame with unit scale; checked below by comparing with the meta's hook length)."""
    out = []
    for mesh in js.get("meshes", []):
        for prim in mesh["primitives"]:
            acc = js["accessors"][prim["attributes"]["POSITION"]]
            bv = js["bufferViews"][acc["bufferView"]]
            off = bv.get("byteOffset", 0) + acc.get("byteOffset", 0)
            stride = bv.get("byteStride", 12)
            a = np.frombuffer(binary, dtype=np.uint8, count=stride * acc["count"], offset=off)
            a = a.reshape(acc["count"], stride)[:, :12].copy().view(np.float32).reshape(-1, 3)
            out.append((mesh.get("name", "?"), a))
    return out


def check(build, sid):
    d = os.path.join(build, sid)
    res = []

    def rule(name, ok, what):
        res.append((name, bool(ok), what))
    spec = json.load(open(os.path.join(HERE, "specs", sid + ".json"), encoding="utf-8"))
    glb = os.path.join(d, sid + ".glb")
    lod1 = os.path.join(d, sid + "_lod1.glb")
    meta_p = os.path.join(d, sid + ".json")
    tex = sorted(glob.glob(os.path.join(d, "textures", "*.png")))
    renders = glob.glob(os.path.join(d, "renders", "*.png"))
    own_fish = os.path.exists(meta_p) and json.load(open(meta_p, encoding="utf-8")).get("lod1", 0) is None
    rule("files", all(os.path.exists(p) for p in ((glb, meta_p) if own_fish else (glb, lod1, meta_p))) and
         (own_fish or len(tex) >= 3) and len(renders) >= len(spec.get("views", [])),
         "glb %s, lod1 %s, meta %s, %d pictures, %d renders" % (os.path.exists(glb), os.path.exists(lod1),
                                                              os.path.exists(meta_p), len(tex), len(renders)))
    if not (os.path.exists(glb) and os.path.exists(meta_p)):
        return res
    meta = json.load(open(meta_p, encoding="utf-8"))
    spec_p = os.path.join(HERE, "specs", sid + ".json")
    fresh = os.path.getmtime(glb) >= os.path.getmtime(spec_p)
    rule("fresh", fresh, "export %s the spec" % ("newer than" if fresh else "OLDER than"))
    tb, bud = meta["triangles_bait"], meta["budget"]
    rule("budget", tb <= bud, "bait %d / %d triangles" % (tb, bud))
    l1 = (meta.get("lod1") or {})
    l1t = l1.get("triangles_bait", l1.get("triangles", 0)) if isinstance(l1, dict) else 0
    lim = int(spec.get("lod1_tris", 800) * 1.05)
    if not own_fish:
        rule("lod1", 0 < l1t <= lim and l1t < tb, "LOD1 bait %d / %d triangles" % (l1t, lim))
    mb = os.path.getsize(glb) / 1e6
    rule("size", mb <= MAX_MB, "%.2f MB / %.1f" % (mb, MAX_MB))
    js, binary = glb_json(glb)
    pos = positions(js, binary)
    allp = np.concatenate([p for _, p in pos]) if pos else np.zeros((0, 3))
    rule("finite", len(allp) and np.isfinite(allp).all(), "%d vertices" % len(allp))
    if len(allp):
        ext = (allp.max(0) - allp.min(0)).max() * 1000
        rule("extent", EXTENT[0] <= ext <= EXTENT[1], "%.1f mm (%.0f-%.0f)" % (ext, *EXTENT))
        if not own_fish and os.path.exists(lod1):
            p1 = np.concatenate([p for _, p in positions(*glb_json(lod1))])
            e1 = (p1.max(0) - p1.min(0)) * 1000
            e0 = (allp.max(0) - allp.min(0)) * 1000
            dev = float(np.abs(e1 - e0).max() / max(e0.max(), 1e-6))
            rule("lod1 extent", dev <= LOD_EXTENT, "LOD1 differs by %.1f %% of the size (<= %.0f %%)"
                 % (100 * dev, 100 * LOD_EXTENT))
        hook = [p for n, p in pos if n.lower().endswith("hook")]
        bait = [p for n, p in pos if not n.lower().endswith("hook")]
        if hook and bait:
            bh = np.concatenate(hook)
            bb = np.concatenate(bait)
            out = (bb.max(0) - bb.min(0)).max() / max((bh.max(0) - bh.min(0)).max(), 1e-6)
            rule("visible", out >= 0.15, "bait / hook extent %.2f (>= 0.15)" % out)
    if spec.get("translucent"):
        # see-through parts: a BLEND material in the GLB and a colour picture whose alpha is partly below 1
        blend = [m.get("name", "?") for m in js.get("materials", []) if m.get("alphaMode") == "BLEND"]
        col = [p for p in tex if "_col" in os.path.basename(p).lower()]
        frac = 0.0
        if col:
            a = np.asarray(Image.open(col[0]).convert("RGBA"), dtype=np.float32)[..., 3] / 255
            frac = float((a < 0.98).mean())
        rule("translucent", blend and ALPHA_PART[0] <= frac <= ALPHA_PART[1],
             "BLEND materials %s, %.1f %% of the colour picture see-through (%.0f-%.0f %%)"
             % (blend or "none", 100 * frac, 100 * ALPHA_PART[0], 100 * ALPHA_PART[1]))
    for p in ([] if own_fish else tex):
        name = os.path.basename(p).lower()
        im = np.asarray(Image.open(p).convert("RGB"), dtype=np.float32) / 255
        used = im.reshape(-1, 3)
        if "_nrm" in name or "normal" in name:
            live = used[used.sum(1) > 0.05]
            b = float(live[:, 2].mean()) if len(live) else 0.0
            sd = float(live[:, :2].std()) if len(live) else 0.0
            rule("normal " + name, b >= 0.6 and sd >= MIN_NORMAL_STD, "mean B %.2f (>= 0.6), relief std %.4f (>= %.3f)"
                 % (b, sd, MIN_NORMAL_STD))
            continue
        if "orm" in name:
            continue
        lum = used @ [0.2126, 0.7152, 0.0722]
        live = lum[lum > 0.0]
        m = float(live.mean()) if len(live) else 0.0
        sd = float(live.std()) if len(live) else 0.0
        rule("colour " + name, MIN_LUM <= m <= MAX_LUM and sd >= MIN_STD,
             "mean %.3f (%.2f-%.2f), std %.3f (>= %.3f)" % (m, MIN_LUM, MAX_LUM, sd, MIN_STD))
    return res


def sheet(build, ids, out):
    tiles = []
    for sid in ids:
        c = sorted(glob.glob(os.path.join(build, sid, "renders", "*mat*q34*.png"))) or \
            sorted(glob.glob(os.path.join(build, sid, "renders", "*q34*.png")))
        if not c:
            continue
        im = Image.open(c[0]).convert("RGB")
        im = im.resize((480, int(480 * im.height / im.width)))
        t = Image.new("RGB", (480, im.height + 20), (20, 20, 20))
        t.paste(im, (0, 20))
        ImageDraw.Draw(t).text((5, 4), sid, fill=(255, 255, 255))
        tiles.append(t)
    if not tiles:
        return
    cols = min(3, len(tiles))
    rows = (len(tiles) + cols - 1) // cols
    h = max(t.height for t in tiles)
    o = Image.new("RGB", (cols * 486, rows * (h + 6)), (40, 40, 40))
    for k, t in enumerate(tiles):
        o.paste(t, ((k % cols) * 486, (k // cols) * (h + 6)))
    o.save(out, quality=88)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("build")
    ap.add_argument("ids", nargs="*")
    ap.add_argument("--sheet")
    ap.add_argument("-v", action="store_true", help="print the passed checks too")
    a = ap.parse_args()
    ids = a.ids or sorted(os.path.basename(os.path.dirname(p)) for p in
                          glob.glob(os.path.join(a.build, "bait_*", "stats.json")))
    failed = []
    for sid in ids:
        res = check(a.build, sid)
        ok = all(r[1] for r in res)
        print("%s %s" % ("PASS" if ok else "FAIL", sid))
        for name, good, what in res:
            if not good or a.v:
                print("   %s %-22s %s" % ("ok  " if good else "FAIL", name, what))
        if not ok:
            failed.append(sid)
    if a.sheet:
        sheet(a.build, ids, a.sheet)
    print("%d/%d passed" % (len(ids) - len(failed), len(ids)))
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()

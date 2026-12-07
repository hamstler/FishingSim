#!/usr/bin/env python3
"""Photographed leaves for the user's Meshy plant set: every leaf card of a plant (tools/assets/plants_export.py) shows
the same flat, one-colour picture of its Meshy leaf. This cuts four whole leaves out of a CC0 ambientCG leaf atlas
(LeafSetNNN_2K-JPG.zip: _Color + _Opacity), matches them to the Meshy leaf's own colour (the forest keeps its tones,
the leaves get veins, shading and differences between them) and writes a 2048x1024 atlas per plant:

    left half  = 2x2 cells of 512 px, one photographed leaf each, standing on its stalk (FS/PlantLeaf picks a cell per
                 card by the card's random phase, _Photo 1);
    right half = the Meshy atlas's own right half, scaled up (side views of sprays, the white corner of fruit/flowers).

    python3 -I tools/assets/leaf_atlases.py ZIP_DIR [plant ...]

ZIP_DIR holds the downloaded LeafSetNNN_2K-JPG.zip files; the result goes to assets/textures/leaves/<plant>_t.webp
(converted for Unity like the other sets: StreamingAssets/Textures/leaves/<plant>_t.png). CREDITS: ambientCG, CC0.
"""
import io
import json
import os
import struct
import sys
import zipfile

import numpy as np
from PIL import Image, ImageFilter

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
PLANTS = os.path.join(ROOT, "assets", "models", "plants")
OUT = os.path.join(ROOT, "assets", "textures", "leaves")

# plant -> ambientCG leaf set (shape closest to the species)
SETS = {
    "oak": "LeafSet016",       # oak leaves
    "birch": "LeafSet014",     # ovate, serrated
    "hazel": "LeafSet024",     # round, double-serrated
    "maple": "LeafSet010",     # palmate
    "rowan": "LeafSet002",     # pinnate sprays
    "willow": "LeafSet022",    # long, narrow
    "elder": "LeafSet002",     # pinnate
    "dogwood": "LeafSet022",   # elliptic
    "rose": "LeafSet014",      # small ovate, serrated leaflets (no rose set: the birch's leaves are the closest)
}
CELL = 1024       # the atlas is 2 CELL x CELL
SUB = CELL // 2   # one photographed leaf per SUB x SUB cell of the left half


def meshy_leaf(plant):
    """The plant's Meshy leaf atlas (RGBA) from its .glb."""
    b = open(os.path.join(PLANTS, plant + ".glb"), "rb").read()
    jl = struct.unpack("<I", b[12:16])[0]
    j = json.loads(b[20:20 + jl])
    data = b[20 + jl + 8:]
    for m in j["materials"]:
        if not m.get("name", "").startswith("Leaf"):
            continue
        t = m["pbrMetallicRoughness"]["baseColorTexture"]["index"]
        tex = j["textures"][t]
        src = tex.get("source", tex.get("extensions", {}).get("EXT_texture_webp", {}).get("source"))
        view = j["bufferViews"][j["images"][src]["bufferView"]]
        o = view.get("byteOffset", 0)
        return Image.open(io.BytesIO(data[o:o + view["byteLength"]])).convert("RGBA")
    raise SystemExit(f"{plant}: no Leaf material")


def photo_set(zip_dir, set_id):
    """Colour (RGB), opacity (L) and OpenGL normal map (RGB) of an ambientCG leaf atlas."""
    with zipfile.ZipFile(os.path.join(zip_dir, set_id + "_2K-JPG.zip")) as z:
        colour = Image.open(io.BytesIO(z.read(f"{set_id}_2K-JPG_Color.jpg"))).convert("RGB")
        alpha = Image.open(io.BytesIO(z.read(f"{set_id}_2K-JPG_Opacity.jpg"))).convert("L")
        normal = Image.open(io.BytesIO(z.read(f"{set_id}_2K-JPG_NormalGL.jpg"))).convert("RGB")
    return colour, alpha, normal


# the leaf's relief (veins, midrib, the blade's waves) baked into its colour, lit from the upper left, and the photo's
# fine contrast raised: the game shows a leaf 50-150 px across through the atlas's smaller mips, where the scans'
# faint veins vanished and the leaves read as smooth green patches (the user's close-up)
RELIEF = 1.1        # how strongly the normal map's shading darkens/lightens the colour
DETAIL = 1.6        # local (vein-scale) contrast of the photo's luminance
LIGHT = np.array([-0.4, 0.5, 0.77]) / np.linalg.norm([-0.4, 0.5, 0.77])


def relief(rgb, normal, mask):
    """rgb (h, w, 3 float) with the normal map's shading and a stronger vein-scale contrast."""
    n = normal / 127.5 - 1.0
    n /= np.maximum(np.linalg.norm(n, axis=2, keepdims=True), 1e-4)
    shade = (n @ LIGHT) / LIGHT[2]                    # 1 on a flat leaf
    rgb = rgb * np.clip(1.0 + RELIEF * (shade[..., None] - 1.0), 0.55, 1.45)
    lum = rgb @ np.array([0.3, 0.59, 0.11])
    r = max(2, rgb.shape[0] // 90)                    # about a vein's spacing apart
    m = mask[..., None].astype(np.float32)
    local = box(lum[..., None] * m, r)[..., 0] / np.maximum(box(m, r)[..., 0], 1e-3)
    ratio = np.where(mask, (local + (lum - local) * DETAIL) / np.maximum(lum, 1.0), 1.0)
    return rgb * np.clip(ratio, 0.5, 1.6)[..., None]


def leaves(colour, alpha, normal, count=4):
    """The `count` largest whole leaves (connected opaque areas not touching the border), as RGBA crops."""
    a = np.asarray(alpha) > 127
    h, w = a.shape
    label = np.zeros((h, w), np.int32)
    boxes = []
    n = 0
    # flood fill with a stack (the atlases hold a handful of leaves)
    for y0 in range(0, h, 4):
        for x0 in range(0, w, 4):
            if not a[y0, x0] or label[y0, x0]:
                continue
            n += 1
            stack = [(y0, x0)]
            label[y0, x0] = n
            ys, xs = [], []
            while stack:
                y, x = stack.pop()
                ys.append(y)
                xs.append(x)
                for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    yy, xx = y + dy, x + dx
                    if 0 <= yy < h and 0 <= xx < w and a[yy, xx] and not label[yy, xx]:
                        label[yy, xx] = n
                        stack.append((yy, xx))
            y1, y2, x1, x2 = min(ys), max(ys), min(xs), max(xs)
            if len(ys) < 2000 or y1 == 0 or x1 == 0 or y2 == h - 1 or x2 == w - 1:
                continue
            boxes.append((len(ys), n, x1, y1, x2 + 1, y2 + 1))
    boxes.sort(reverse=True)
    out = []
    rgba = np.dstack([np.asarray(colour), np.asarray(alpha)])
    nor = np.asarray(normal, np.float32)
    for _, k, x1, y1, x2, y2 in boxes[:count]:
        crop = rgba[y1:y2, x1:x2].copy()
        crop[..., 3] = np.where(label[y1:y2, x1:x2] == k, crop[..., 3], 0)   # only this leaf
        mask = crop[..., 3] > 127
        crop[..., :3] = np.clip(relief(crop[..., :3].astype(np.float32), nor[y1:y2, x1:x2], mask), 0, 255).astype(np.uint8)
        out.append(Image.fromarray(crop, "RGBA"))
    if len(out) < count:
        raise SystemExit(f"only {len(out)} whole leaves found")
    while len(out) < count:
        out.append(out[len(out) % len(out)])
    return out


def mean_rgb(img):
    p = np.asarray(img, np.float32)
    m = p[..., 3] > 127
    return p[..., :3][m].mean(0)


def box(x, r):
    """Box blur of an (h, w, c) float array with radius r (summed-area table)."""
    pad = np.pad(x, ((r + 1, r), (r + 1, r), (0, 0)), mode="edge")
    c = pad.cumsum(0).cumsum(1)
    k = 2 * r + 1
    return (c[k:, k:] - c[:-k, k:] - c[k:, :-k] + c[:-k, :-k]) / (k * k)


def bleed(img):
    """Transparent pixels take the colour of the nearest leaf (no dark fringes once mipmapped)."""
    p = np.asarray(img, np.float32)
    rgb, a = p[..., :3], (p[..., 3:] > 127).astype(np.float32)
    out = rgb * a
    done = a.copy()
    small = 4                                  # work on a quarter-size copy for the far fill
    for r in (2, 8, 32, 96):
        bc, bw = box(out * done, r), box(done, r)
        new = (done < 0.5) & (bw > 1e-4)
        out = np.where(new, bc / np.maximum(bw, 1e-6), out)
        done = np.maximum(done, new.astype(np.float32))
    out = np.where(done > 0.5, out, rgb.mean((0, 1)))
    return Image.fromarray(np.dstack([np.clip(out, 0, 255), p[..., 3:]]).astype(np.uint8), "RGBA")


def build(plant, zip_dir):
    meshy = meshy_leaf(plant)
    W, H = meshy.size
    target = mean_rgb(meshy.crop((0, 0, W // 2, H)))
    colour, alpha, normal = photo_set(zip_dir, SETS[plant])
    atlas = Image.new("RGBA", (2 * CELL, CELL), (0, 0, 0, 0))
    for k, leaf in enumerate(leaves(colour, alpha, normal)):
        # colour: the Meshy leaf's mean, the photo's own variation kept (each leaf a little apart from the others)
        p = np.asarray(leaf, np.float32)
        m = p[..., 3] > 127
        own = p[..., :3][m].mean(0)
        lum = lambda c: 0.3 * c[..., 0] + 0.59 * c[..., 1] + 0.11 * c[..., 2]
        scale = target / np.maximum(own, 1.0)
        shift = 1.0 + 0.08 * (k - 1.5) / 1.5                          # four leaves, four shades
        rgb = p[..., :3] * scale * shift
        # keep the photo's own light/dark (veins, shading) but limit its contrast a little
        l0 = lum(p[..., :3])[..., None] / max(float(lum(own[None])[0]), 1.0)
        rgb = rgb / np.maximum(l0, 1e-3) * (1.0 + (l0 - 1.0) * 1.0)
        leaf = Image.fromarray(np.dstack([np.clip(rgb, 0, 255), p[..., 3:]]).astype(np.uint8), "RGBA")
        # standing on its stalk at the cell's foot, as tall as the cell (the cards were cut to the Meshy leaf's cell)
        s = min((SUB * 0.97) / leaf.height, (SUB * 0.97) / leaf.width)
        leaf = leaf.resize((max(1, round(leaf.width * s)), max(1, round(leaf.height * s))), Image.LANCZOS)
        cx, cy = (k % 2) * SUB, (k // 2) * SUB
        atlas.alpha_composite(leaf, (cx + (SUB - leaf.width) // 2, cy + SUB - leaf.height - SUB // 128))
    atlas = bleed(atlas)
    right = meshy.crop((W // 2, 0, W, H)).resize((CELL, CELL), Image.LANCZOS)
    atlas.paste(right, (CELL, 0))
    os.makedirs(OUT, exist_ok=True)
    path = os.path.join(OUT, plant + "_t.webp")
    atlas.save(path, "WEBP", quality=92, method=6, exact=True)
    print(f"{plant}: {SETS[plant]} -> {os.path.relpath(path, ROOT)} ({os.path.getsize(path) // 1024} KB), mean {target.round(1)}")


def main():
    zip_dir = sys.argv[1]
    plants = sys.argv[2:] or list(SETS)
    for p in plants:
        build(p, zip_dir)


if __name__ == "__main__":
    main()

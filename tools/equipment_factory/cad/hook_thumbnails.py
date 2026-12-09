"""The shop's hook pictures: one per hook series, from the transparent renders of cad/hook_sheet_blender.py.

    python -I tools/equipment_factory/cad/hook_thumbnails.py RENDER_DIR GLB_DIR

RENDER_DIR holds <hook id>.png (one hook of each series, --transparent 1), GLB_DIR the matching <hook id>.json
(cad/hook_series.py: its series). Writes assets/icons/hooks/<series>.png (cropped, 152 px, kept for
tools/unity/pack_tackle_thumbnails.py) and puts them into the Unity atlas in place
(unity/Assets/StreamingAssets/Inventory/gear.png + gear.txt, keys hooks/<series>; GameRoot.InventoryIcon), so the
atlas need not be packed again from every render.
"""
import json
import os
import sys

from PIL import Image, ImageFilter

REPO = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", ".."))
ICONS = os.path.join(REPO, "assets", "icons", "hooks")
ATLAS = os.path.join(REPO, "unity", "Assets", "StreamingAssets", "Inventory")
CELL, COLUMNS = 160, 16


def halo(im):
    """A soft light glow under the wire: black nickel and teflon hooks vanish on the shop's dark panels otherwise."""
    a = im.getchannel("A").filter(ImageFilter.MaxFilter(5)).filter(ImageFilter.GaussianBlur(2.2))
    glow = Image.new("RGBA", im.size, (225, 232, 235, 0))
    glow.putalpha(a.point(lambda v: int(v * 0.42)))
    glow.alpha_composite(im)
    return glow


def main():
    renders, glbs = sys.argv[1], sys.argv[2]
    os.makedirs(ICONS, exist_ok=True)
    pictures = {}
    for f in sorted(os.listdir(renders)):
        if not f.endswith(".png"):
            continue
        meta = json.load(open(os.path.join(glbs, f[:-4] + ".json")))
        im = Image.open(os.path.join(renders, f)).convert("RGBA")
        box = im.getchannel("A").point(lambda a: 255 if a > 8 else 0).getbbox()
        if box is None:
            raise SystemExit("empty render: " + f)
        im = im.crop(box)
        im.thumbnail((CELL - 8, CELL - 8), Image.Resampling.LANCZOS)
        im = halo(im)
        im.save(os.path.join(ICONS, meta["series"] + ".png"))
        pictures["hooks/" + meta["series"]] = im
    keys = [k for k in open(os.path.join(ATLAS, "gear.txt"), encoding="utf-8").read().splitlines() if k]
    old = Image.open(os.path.join(ATLAS, "gear.png")).convert("RGBA")
    cells = {}
    for i, k in enumerate(keys):
        x, y = i % COLUMNS * CELL, i // COLUMNS * CELL
        cells[k] = old.crop((x, y, x + CELL, y + CELL))
    for k, im in pictures.items():
        cell = Image.new("RGBA", (CELL, CELL), (0, 0, 0, 0))
        cell.paste(im, ((CELL - im.width) // 2, (CELL - im.height) // 2))
        cells[k] = cell
    keys = sorted(cells)
    atlas = Image.new("RGBA", (COLUMNS * CELL, (len(keys) + COLUMNS - 1) // COLUMNS * CELL))
    for i, k in enumerate(keys):
        atlas.paste(cells[k], (i % COLUMNS * CELL, i // COLUMNS * CELL))
    atlas.save(os.path.join(ATLAS, "gear.png"), optimize=True)
    with open(os.path.join(ATLAS, "gear.txt"), "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(keys) + "\n")
    print("%d hook pictures, atlas %dx%d, %d cells" % (len(pictures), atlas.width, atlas.height, len(keys)))


if __name__ == "__main__":
    main()

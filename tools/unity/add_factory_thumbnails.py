"""Puts Project Precision's thumbnails (build/local/inventory_thumbnails/factory_*.png, render_factory_thumbnails.py)
into the inventory atlas (unity/Assets/StreamingAssets/Inventory/gear.png + gear.txt, 160 px cells, 16 a row) beside
the pictures already in it, under the keys factory/<model id> (GameRoot.InventoryIcon looks a factory rod's or reel's
model id up first). The atlas's other cells are kept as they are, so the Meshy renders need not be made again; a
factory key already in it is replaced. Run from the repository root (the venv python).
"""
import sys
from pathlib import Path

from PIL import Image

sys.stdout.reconfigure(encoding="utf-8")
root = Path(__file__).resolve().parents[2]
out = root / "unity/Assets/StreamingAssets/Inventory"
renders = root / "build/local/inventory_thumbnails"
cell, columns = 160, 16

atlas = Image.open(out / "gear.png").convert("RGBA")
keys = (out / "gear.txt").read_text(encoding="utf8").split()
cells = {}
for i, key in enumerate(keys):
    x, y = i % columns * cell, i // columns * cell
    cells[key] = atlas.crop((x, y, x + cell, y + cell))

added = 0
# rods and reels under factory/<model id>; the lures (render_factory_thumbnails.py --lures) under their item ids l_*
for path in sorted(list(renders.glob("factory_*.png")) + list(renders.glob("l_*.png"))):
    key = "factory/" + path.stem[len("factory_"):] if path.stem.startswith("factory_") else path.stem
    with Image.open(path) as source:
        image = source.convert("RGBA")
    box = image.getbbox()
    if box is None:
        raise SystemExit(f"Empty render: {path}")
    image = image.crop(box)
    image.thumbnail((cell - 8, cell - 8), Image.Resampling.LANCZOS)
    tile = Image.new("RGBA", (cell, cell))
    tile.alpha_composite(image, ((cell - image.width) // 2, (cell - image.height) // 2))
    added += key not in cells
    cells[key] = tile

keys = sorted(cells)
result = Image.new("RGBA", (columns * cell, ((len(keys) + columns - 1) // columns) * cell))
for i, key in enumerate(keys):
    result.alpha_composite(cells[key], (i % columns * cell, i // columns * cell))
result.save(out / "gear.png", optimize=True)
(out / "gear.txt").write_text("\n".join(keys) + "\n", encoding="utf8")
print(f"{added} factory thumbnails added, {len(keys)} in the atlas ({result.width}x{result.height})")

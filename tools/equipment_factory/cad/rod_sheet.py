"""Contact sheet that keeps each render's proportions (the rod's shots differ: long side views, 4:3 close-ups).

    python rod_sheet.py OUT.jpg WIDTH a.png b.png + c.png d.png e.png + ...

"+" starts a new row (not "/": Git Bash turns a lone "/" into a Windows path); every row is WIDTH wide, its images share the width equally and keep their aspect.
"""
import sys

from PIL import Image, ImageDraw

out, width, args = sys.argv[1], int(sys.argv[2]), sys.argv[3:]
rows, row = [], []
for a in args:
    if a == "+":
        rows.append(row)
        row = []
    else:
        row.append(a)
rows.append(row)
rows = [r for r in rows if r]

placed = []
for r in rows:
    w = width // len(r)
    ims = []
    for f in r:
        im = Image.open(f).convert("RGB")
        ims.append((f, im.resize((w, round(im.height * w / im.width)), Image.LANCZOS)))
    placed.append(ims)
height = sum(max(im.height for _, im in r) for r in placed)
sheet = Image.new("RGB", (width, height), (40, 40, 40))
d = ImageDraw.Draw(sheet)
y = 0
for r in placed:
    x = 0
    for f, im in r:
        sheet.paste(im, (x, y))
        d.text((x + 8, y + 6), f.replace("\\", "/").split("/")[-1], fill=(235, 220, 120))
        x += im.width
    y += max(im.height for _, im in r)
sheet.save(out, quality=82)

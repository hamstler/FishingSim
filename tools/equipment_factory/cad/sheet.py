"""Joins control renders into one contact sheet: python sheet.py OUT.jpg COLS a.png b.png ..."""
import sys

from PIL import Image, ImageDraw

out, cols, files = sys.argv[1], int(sys.argv[2]), sys.argv[3:]
ims = [Image.open(f).convert("RGB") for f in files]
w, h = ims[0].size
rows = (len(ims) + cols - 1) // cols
s = Image.new("RGB", (w * cols, h * rows), (40, 40, 40))
d = ImageDraw.Draw(s)
for i, (f, im) in enumerate(zip(files, ims)):
    x, y = (i % cols) * w, (i // cols) * h
    s.paste(im.resize((w, h)), (x, y))
    d.text((x + 8, y + 6), f.replace("\\", "/").split("/")[-1], fill=(235, 220, 120))
s.save(out, quality=88)

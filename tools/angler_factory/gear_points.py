"""Project Precision, the smoke's gear close-ups labelled like docs/montaz_3_wedki_3_kolowrotki.jpg (game round 56).

The smoke (Smoke.Angler.cs, GearClose) writes NAME.png and NAME.json: the screen positions of the rod's GripPoint,
RearGripPoint and ReelMount, the reel's own ReelFoot, KnobPivot, HandlePivot and BailPivot, and the gear's errors
(AnglerMotion.MountReport). This draws each point as a coloured ring with its name, a line from the reel's foot to the
rod's mount when they part, and the errors under the picture.

    python -I gear_points.py SHOTS_DIR OUT_DIR [--sheet before_dir]   (one labelled png per json; --sheet adds
    before/after pairs of the same names side by side as gear_before_after.jpg)
"""
import argparse
import glob
import json
import os

from PIL import Image, ImageDraw, ImageFont

COLOURS = {"GripPoint": (40, 110, 230), "RearGripPoint": (30, 160, 70), "ReelMount": (220, 30, 30), "ReelFoot": (255, 150, 150),
           "KnobPivot": (170, 50, 200), "BailPivot": (80, 80, 80), "HandlePivot": (240, 140, 0)}


def label(png, js, out):
    im = Image.open(png).convert("RGB")
    d = json.load(open(js, encoding="utf-8"))
    W, H = im.size
    pad = 70
    canvas = Image.new("RGB", (W, H + pad), (30, 32, 36))
    canvas.paste(im, (0, 0))
    dr = ImageDraw.Draw(canvas)
    font = ImageFont.truetype("C:/Windows/Fonts/segoeui.ttf", max(14, W // 90))
    small = ImageFont.truetype("C:/Windows/Fonts/segoeui.ttf", max(12, W // 110))
    pts = d.get("points", {})
    r = max(6, W // 160)
    k = 0
    for name, (x, y, z) in pts.items():
        if z <= 0:
            continue
        c = COLOURS.get(name, (255, 255, 255))
        dr.ellipse((x - r, y - r, x + r, y + r), outline=c, width=3)
        dr.ellipse((x - 2, y - 2, x + 2, y + 2), fill=c)
        # labels in a column on the right, joined by a line, like the drawing
        lx, ly = int(W * 0.66), int(H * 0.08) + k * int(font.size * 1.6)
        dr.line((x, y, lx - 6, ly + font.size // 2), fill=c, width=2)
        dr.text((lx, ly), name, fill=c, font=font, stroke_width=2, stroke_fill=(255, 255, 255))
        k += 1
    if "ReelMount" in pts and "ReelFoot" in pts:
        a, b = pts["ReelMount"], pts["ReelFoot"]
        dr.line((a[0], a[1], b[0], b[1]), fill=(255, 0, 0), width=2)
    dr.text((10, H + 6), os.path.splitext(os.path.basename(png))[0], fill=(240, 240, 240), font=font)
    dr.text((10, H + 6 + font.size + 6), d.get("report", ""), fill=(200, 220, 200), font=small)
    canvas.save(out, quality=90)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("shots")
    ap.add_argument("out")
    ap.add_argument("--sheet", default="", help="a before shots folder: pairs before/after side by side")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    made = {}
    for js in sorted(glob.glob(os.path.join(a.shots, "gear_*.json"))):
        png = js[:-5] + ".png"
        if os.path.exists(png):
            made[os.path.basename(png)] = label(png, js, os.path.join(a.out, os.path.basename(js)[:-5] + ".jpg"))
    print(f"[gear_points] {len(made)} close-ups labelled -> {a.out}")
    if a.sheet:
        rows = []
        for name, after in sorted(made.items()):
            js = os.path.join(a.sheet, name[:-4] + ".json")
            if os.path.exists(js) and os.path.exists(js[:-5] + ".png"):
                before = label(js[:-5] + ".png", js, os.path.join(a.out, "before_" + name[:-4] + ".jpg"))
                rows.append((before, after))
        if rows:
            ims = [(Image.open(b), Image.open(f)) for b, f in rows]
            w = max(i.width for p in ims for i in p)
            h = max(i.height for p in ims for i in p)
            sheet = Image.new("RGB", (2 * w, len(ims) * h), (255, 255, 255))
            for k, (b, f) in enumerate(ims):
                sheet.paste(b, (0, k * h))
                sheet.paste(f, (w, k * h))
            p = os.path.join(a.out, "gear_before_after.jpg")
            sheet.save(p, quality=85)
            print(f"[gear_points] {len(rows)} before/after pairs -> {p}")


if __name__ == "__main__":
    main()

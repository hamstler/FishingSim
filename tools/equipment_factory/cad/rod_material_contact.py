"""Contact sheet of rod_material_sheet.py's close-ups: one row per rod, one column per shot, captions.

    X:/Gra/FishingSim/build/venv/Scripts/python.exe -I tools/equipment_factory/cad/rod_material_contact.py \
        RENDERS OUT.jpg id1,id2,... [shot1,shot2,...] [--width 480] [--caption id=text ...]
"""
import os
import sys

from PIL import Image, ImageDraw, ImageFont


def font(size):
    for f in ("C:/Windows/Fonts/segoeui.ttf", "C:/Windows/Fonts/arial.ttf", "DejaVuSans.ttf"):
        try:
            return ImageFont.truetype(f, size)
        except OSError:
            continue
    return ImageFont.load_default()


def main():
    a = sys.argv[1:]
    width, caps, pos = 480, {}, []
    i = 0
    while i < len(a):
        if a[i] == "--width":
            width = int(a[i + 1])
            i += 2
        elif a[i] == "--caption":
            k, v = a[i + 1].split("=", 1)
            caps[k] = v
            i += 2
        else:
            pos.append(a[i])
            i += 1
    renders, out, ids = pos[0], pos[1], pos[2].split(",")
    shots = (pos[3] if len(pos) > 3 else "handle,grip,macro,butt,seat,guide,whip,blank,tip").split(",")
    h = int(width * 2 / 3)
    top, left = 34, 0
    head = 26
    sheet = Image.new("RGB", (width * len(shots), top + len(ids) * (h + head)), (24, 26, 28))
    d = ImageDraw.Draw(sheet)
    f1, f2 = font(20), font(17)
    for c, s in enumerate(shots):
        d.text((c * width + 8, 6), s, fill=(235, 200, 120), font=f1)
    for r, rid in enumerate(ids):
        y = top + r * (h + head)
        d.text((8, y + 3), caps.get(rid, rid), fill=(230, 230, 230), font=f2)
        for c, s in enumerate(shots):
            p = os.path.join(renders, "%s_%s.png" % (rid, s))
            if os.path.exists(p):
                im = Image.open(p).convert("RGB").resize((width, h), Image.LANCZOS)
                sheet.paste(im, (left + c * width, y + head))
    sheet.save(out, quality=90)
    print("[rod_material_contact] wrote", out)


if __name__ == "__main__":
    main()

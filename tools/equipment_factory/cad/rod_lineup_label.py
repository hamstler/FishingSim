"""Adds captions to rod_lineup.py's renders: OUT/SHEET_full.png + SHEET.json -> OUT/SHEET_full_lab.png (left
margin with series, length, action, test curve / casting weight, and a metre scale along the bottom).

    python -I cad/rod_lineup_label.py OUT SHEET"""
import json
import os
import sys

from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
CAT = os.path.join(os.path.dirname(HERE), "catalog", "rod_catalog.json")


def font(size):
    for f in ("C:/Windows/Fonts/segoeui.ttf", "C:/Windows/Fonts/arial.ttf"):
        if os.path.exists(f):
            return ImageFont.truetype(f, size)
    return ImageFont.load_default()


def main():
    out, sheet = sys.argv[1], sys.argv[2]
    meta = json.load(open(os.path.join(out, sheet + ".json"), encoding="utf-8"))
    items = {it["id"]: it for it in json.load(open(CAT, encoding="utf-8"))["items"]}
    for shot in ("full", "handle"):
        p = os.path.join(out, "%s_%s.png" % (sheet, shot))
        if not os.path.exists(p):
            continue
        im = Image.open(p).convert("RGB")
        s = meta["shots"][shot]
        H = im.height
        margin = 560
        canvas = Image.new("RGB", (im.width + margin, H + 60), (24, 26, 30))
        canvas.paste(im, (margin, 0))
        d = ImageDraw.Draw(canvas)
        f1, f2 = font(26), font(19)
        zt, zb = meta["z_top"], meta["z_bottom"]
        for r in meta["rows"]:
            it = items.get(r["id"], {})
            y = int((zt - r["z"]) / (zt - zb) * H)
            rating = ("%g-%g g" % tuple(it["casting_weight_g"])) if it.get("casting_weight_g") else \
                ("%.2f lb" % it.get("test_curve_nominal_lb", 0))
            d.text((16, y - 30), "%s %s  %.2f m" % (it.get("brand", ""), it.get("model", r["id"]), r["length_m"]),
                   font=f1, fill=(235, 236, 240))
            d.text((16, y + 2), "%s · %s · %s · %d cz.%s · %.0f g blank" % (
                it.get("category", ""), it.get("action", ""), rating, it.get("pieces", 0),
                " tele" if it.get("telescopic") else "", it.get("blank_mass_g", 0)), font=f2, fill=(200, 170, 110))
        # metre scale
        x0, x1 = s["x0"], s["x1"]
        ppm = im.width / (x1 - x0)
        m = 0
        while -0.33 + m <= x1:
            x = margin + int((-0.33 + m - x0) * ppm)
            d.line([(x, H + 4), (x, H + 18)], fill=(180, 180, 185), width=2)
            d.text((x + 4, H + 18), "%d m" % m if shot == "full" else "%.2f m" % m, font=f2, fill=(180, 180, 185))
            m += 1 if shot == "full" else 0.25
        canvas.save(os.path.join(out, "%s_%s_lab.png" % (sheet, shot)))
        print("[lineup-label]", os.path.join(out, "%s_%s_lab.png" % (sheet, shot)))


if __name__ == "__main__":
    main()

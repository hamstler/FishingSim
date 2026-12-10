"""Game-distance check of the lure LODs (PROJECT PRECISION, v0.6).

Reads the renders made by
    PREFIX=v6px_<level>_ cad/lure_render.sh ID game q34 900x600 64 --glb <level glb> --sizes 320,160,80,40
(BUILD/renders/ID/v6px_<level>_q34_<w>.png, level = hero, lod1, lod2, lod3: the lure as many pixels wide as the game
shows it), compares every LOD with the hero at the same width and writes
  - a sheet (rows: lure x width, columns: hero, LOD1, LOD2, LOD3, each blown up with nearest pixels so the real pixels
    stay visible; under each its error),
  - report.json and a markdown table: per lure and width the error of each level and the cheapest level within the
    tolerance, i.e. the measured switch widths.

Error of a level against the hero at one width (both renders share the camera, fitted to the same bounds; the
renders are on a transparent film, the coverage is the alpha):
  colour = mean |RGB difference| / 255 over the pixels either image covers (the object, not the backdrop), in %;
  outline = pixels covered by exactly one of the two / pixels covered by either, in %.
A level passes at a width when colour <= COLOUR_TOL and outline <= OUTLINE_TOL.

    python -I cad/lure_lodcheck.py OUT_DIR ID [ID ...] [--build DIR] [--sheet-sizes 160,80,40]
"""
import json
import os
import sys

import numpy as np
from PIL import Image, ImageDraw

LEVELS = ("hero", "lod1", "lod2", "lod3")
SIZES = (320, 160, 80, 40)
COLOUR_TOL = 4.0     # % mean colour difference over the object
OUTLINE_TOL = 8.0    # % of the object's pixels on one outline only
CELL = (240, 160)


BACKDROP = (118, 120, 122)     # the studio's grey, for pictures rendered on a transparent film


def picture(p):
    """RGB over the studio grey (a transparent render) and the coverage mask: alpha > 0.5, or for an opaque render
    every pixel that differs from the border's grey (unreliable for a lure coloured like the backdrop)."""
    im = Image.open(p)
    if im.mode == "RGBA":
        a = np.asarray(im, dtype=np.float32)
        al = a[..., 3:] / 255.0
        rgb = a[..., :3] * al + np.array(BACKDROP, np.float32) * (1 - al)
        return rgb, al[..., 0] > 0.5
    rgb = np.asarray(im.convert("RGB"), dtype=np.float32)
    bg = np.median(np.concatenate([rgb[0], rgb[-1], rgb[:, 0], rgb[:, -1]]), axis=0)
    return rgb, np.abs(rgb - bg).max(axis=2) > 6.0


def load(build, lure, level, w):
    p = os.path.join(build, "renders", lure, "v6px_%s_q34_%d.png" % (level, w))
    if not os.path.exists(p):
        return None
    return picture(p)


def error(a, b):
    (ia, ma), (ib, mb) = a, b
    union = ma | mb
    n = max(int(union.sum()), 1)
    colour = float(np.abs(ia - ib).mean(axis=2)[union].sum() / n / 255 * 100)
    outline = float((ma ^ mb).sum() / n * 100)
    return round(colour, 2), round(outline, 2)


def main():
    a = sys.argv[1:]
    build = "X:/Gra/equipment-factory-builds/lures"
    sheet_sizes = (160, 80, 40)
    if "--build" in a:
        i = a.index("--build")
        build = a[i + 1]
        del a[i:i + 2]
    if "--sheet-sizes" in a:
        i = a.index("--sheet-sizes")
        sheet_sizes = tuple(int(t) for t in a[i + 1].split(","))
        del a[i:i + 2]
    out, lures = a[0], a[1:]
    os.makedirs(out, exist_ok=True)
    report = {"colour_tol": COLOUR_TOL, "outline_tol": OUTLINE_TOL, "lures": {}}
    rows = []
    for lure in lures:
        r = report["lures"][lure] = {}
        for w in SIZES:
            hero = load(build, lure, "hero", w)
            if hero is None:
                continue
            e = {}
            for lv in LEVELS[1:]:
                img = load(build, lure, lv, w)
                if img is not None:
                    e[lv] = dict(zip(("colour", "outline"), error(hero, img)))
            ok = [lv for lv in LEVELS[1:] if lv in e and e[lv]["colour"] <= COLOUR_TOL
                  and e[lv]["outline"] <= OUTLINE_TOL]
            # the cheapest level that passes, provided every richer level passes too (no lucky coarse level)
            best = "hero"
            for lv in LEVELS[1:]:
                if lv in ok:
                    best = lv
                else:
                    break
            r[str(w)] = {"errors": e, "cheapest": best}
            if w in sheet_sizes:
                rows.append((lure, w, e))
    with open(os.path.join(out, "lod_report.json"), "w", encoding="utf-8") as f:
        json.dump(report, f, indent=1)
    md = ["| Przynęta | Szerokość px | LOD1 kolor / obrys % | LOD2 | LOD3 | Najtańszy w tolerancji |",
          "|---|---|---|---|---|---|"]
    for lure, r in report["lures"].items():
        for w, x in r.items():
            cells = []
            for lv in LEVELS[1:]:
                v = x["errors"].get(lv)
                cells.append("%.1f / %.1f" % (v["colour"], v["outline"]) if v else "-")
            md.append("| %s | %s | %s | %s |" % (lure.replace("lure_", ""), w, " | ".join(cells),
                                                  x["cheapest"].upper() if x["cheapest"] != "hero" else "hero"))
    with open(os.path.join(out, "lod_report.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(md) + "\n")
    print("\n".join(md))
    # sheet
    cw, ch = CELL
    head = 22
    sheet = Image.new("RGB", (cw * 4 + 150, head + len(rows) * (ch + 18)), (40, 40, 42))
    d = ImageDraw.Draw(sheet)
    for k, lv in enumerate(LEVELS):
        d.text((150 + k * cw + 6, 5), lv.upper(), fill=(240, 220, 120))
    for i, (lure, w, e) in enumerate(rows):
        y = head + i * (ch + 18)
        d.text((6, y + ch // 2 - 12), lure.replace("lure_", ""), fill=(230, 230, 230))
        d.text((6, y + ch // 2 + 2), "%d px (x%d)" % (w, cw // w), fill=(170, 170, 170))
        for k, lv in enumerate(LEVELS):
            p = os.path.join(build, "renders", lure, "v6px_%s_q34_%d.png" % (lv, w))
            if not os.path.exists(p):
                continue
            im = Image.fromarray(picture(p)[0].astype(np.uint8))
            f = cw // w
            im = im.resize((im.width * f, im.height * f), Image.NEAREST)
            box = im.crop((0, 0, min(cw, im.width), min(ch, im.height)))
            sheet.paste(box, (150 + k * cw, y))
            if lv in e:
                v = e[lv]
                good = v["colour"] <= COLOUR_TOL and v["outline"] <= OUTLINE_TOL
                d.text((150 + k * cw + 4, y + ch + 2), "kolor %.1f%%  obrys %.1f%%" % (v["colour"], v["outline"]),
                       fill=(150, 220, 150) if good else (240, 130, 110))
    sheet.save(os.path.join(out, "lod_sheet.png"))
    print("[lodcheck] wrote", os.path.join(out, "lod_sheet.png"))


if __name__ == "__main__":
    main()

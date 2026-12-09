"""Catalogue sheet of a lure series (PROJECT PRECISION, 0.7): rows = sizes, columns = colourways.

Reads the series' expanded specs (BUILD/specs/<id>.json, cad/lure_series.py) and the colourway renders
    PREFIX=cat_ cad/lure_render.sh <id> mat <view> 640x400 32 --colourways 1
(BUILD/renders/<id>/cat_cw_<key>_<view>.png) and writes OUT/<series>_catalog.jpg: each cell captioned with the
colourway's name, a game mark (the game's item id exists) and the size's label. Optional size line-up
(BUILD/renders/<id>/<prefix>lineup_side.png, rendered with one fixed camera distance) as a last row.

    python -I cad/lure_catalog.py OUT SERIES [SERIES ...] [--view q34] [--prefix cat_] [--build DIR]
    python -I cad/lure_catalog.py OUT --overview SERIES [SERIES ...]   (one row per series)
"""
import json
import os
import sys

from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from cad.lure_series import SERIES, expand  # noqa: E402

CELL = (320, 200)
HEAD = 34
LEFT = 120


def font(size):
    for f in ("C:/Windows/Fonts/segoeui.ttf", "C:/Windows/Fonts/arial.ttf"):
        if os.path.exists(f):
            return ImageFont.truetype(f, size)
    return ImageFont.load_default()


def lineup_of(build, sp, prefix):
    """The size lineup render of a spec: from above (plates: spoons, spinners) when there is one, else the side."""
    for v in ("top", "side"):
        p = os.path.join(build, "renders", sp["id"], prefix + "lineup_%s.png" % v)
        if os.path.exists(p):
            return p
    return os.path.join(build, "renders", sp["id"], prefix + "lineup_side.png")


def sheet(series, out, build, view, prefix):
    sr, specs = expand(os.path.join(SERIES, series + ".json"))
    keys = [c["key"] for c in specs[0]["colourways"]]
    names = {c["key"]: c["name"] for c in specs[0]["colourways"]}
    lineup = [lineup_of(build, sp, prefix) for sp in specs]
    has_lineup = all(os.path.exists(p) for p in lineup)
    W = LEFT + CELL[0] * len(keys)
    H = HEAD + (CELL[1] + 22) * len(specs) + (CELL[1] + 22 if has_lineup else 0)
    im = Image.new("RGB", (W, H), (34, 35, 37))
    dr = ImageDraw.Draw(im)
    f1, f2 = font(15), font(13)
    title = "%s · %s" % (sr["series"], specs[0]["display"].get("brand", "") + " " + specs[0]["display"].get("model", ""))
    dr.text((10, 8), title, fill=(235, 235, 235), font=f1)
    missing = 0
    for i, sp in enumerate(specs):
        y = HEAD + i * (CELL[1] + 22)
        # a rig's label (size · rig) on two lines: the column is narrow
        for k, part in enumerate(sp["display"].get("size_label", sp["size"]).split(" · ", 1)):
            dr.text((10, y + CELL[1] // 2 - 8 + 18 * k), part, fill=(230, 230, 230) if not k else (235, 200, 90),
                    font=f1)
        game = {c["key"]: c["game_item"] for c in sp["colourways"]}
        for j, k in enumerate(keys):
            x = LEFT + j * CELL[0]
            p = os.path.join(build, "renders", sp["id"], "%scw_%s_%s.png" % (prefix, k, view))
            if os.path.exists(p):
                c = Image.open(p).convert("RGB")
                c.thumbnail((CELL[0] - 4, CELL[1] - 4))
                im.paste(c, (x + 2, y + 2))
            else:
                missing += 1
                dr.rectangle((x + 2, y + 2, x + CELL[0] - 2, y + CELL[1] - 2), outline=(120, 60, 60))
            lab = names[k] + ("  [gra]" if game.get(k) else "")
            dr.text((x + 6, y + CELL[1] + 2), lab, fill=(235, 200, 90) if game.get(k) else (205, 205, 205), font=f2)
    if has_lineup:
        y = HEAD + len(specs) * (CELL[1] + 22)
        dr.text((10, y + CELL[1] // 2 - 8), "rozmiary\n(1 skala)", fill=(230, 230, 230), font=f1)
        x = LEFT
        for sp, p in zip(specs, lineup):
            c = Image.open(p).convert("RGB")
            c.thumbnail((CELL[0] * 2 - 4, CELL[1] - 4))
            im.paste(c, (x + 2, y + 2))
            dr.text((x + 6, y + CELL[1] + 2), sp["display"].get("size_label", sp["size"]), fill=(205, 205, 205), font=f2)
            x += c.size[0] + 6
    path = os.path.join(out, "%s_catalog.jpg" % sr["series"])
    im.save(path, quality=86)
    print("[catalog] %s: %d sizes x %d colourways, %d missing -> %s" % (sr["series"], len(specs), len(keys), missing,
                                                                      path))


def overview(series_list, out, build, view, prefix, name="catalog_overview.jpg", cell=(200, 125), pick=None):
    """One row per series: its middle size (or pick[series]) in every colourway, then the sizes side by side at one
    scale (the lineup renders)."""
    rows = []
    for s in series_list:
        sr, specs = expand(os.path.join(SERIES, s + ".json"))
        specs = [x for x in specs if not x.get("rig")]
        sp = specs[len(specs) // 2] if not pick or s not in pick else next(x for x in specs if x["size"] == pick[s])
        rows.append((sr, sp, specs))
    ncol = max(len(sp["colourways"]) for _, sp, _ in rows)
    lw = cell[0] * 3
    W = LEFT + 30 + cell[0] * ncol + lw
    H = HEAD + (cell[1] + 18) * len(rows)
    im = Image.new("RGB", (W, H), (34, 35, 37))
    dr = ImageDraw.Draw(im)
    f1, f2 = font(14), font(11)
    dr.text((10, 8), "PROJECT PRECISION przynęty 0.7.0: serie x kolorystyki (środkowy rozmiar) | rozmiary w jednej skali",
            fill=(235, 235, 235), font=f1)
    for i, (sr, sp, specs) in enumerate(rows):
        y = HEAD + i * (cell[1] + 18)
        d = sp["display"]
        dr.text((8, y + 8), sr["series"], fill=(235, 235, 235), font=f2)
        dr.text((8, y + 26), "%s %s" % (d.get("brand", ""), d.get("model", "")), fill=(200, 200, 200), font=f2)
        dr.text((8, y + 44), "%s, %d rozm." % (d.get("size_label", sp["size"]), len(specs)), fill=(200, 200, 200),
                font=f2)
        for j, c in enumerate(sp["colourways"]):
            x = LEFT + 30 + j * cell[0]
            pth = os.path.join(build, "renders", sp["id"], "%scw_%s_%s.png" % (prefix, c["key"], view))
            if os.path.exists(pth):
                ci = Image.open(pth).convert("RGB")
                ci.thumbnail((cell[0] - 2, cell[1] - 2))
                im.paste(ci, (x + 1, y + 1))
            dr.text((x + 4, y + cell[1] + 1), c["name"][:30] + (" [gra]" if c.get("game_item") else ""),
                    fill=(235, 200, 90) if c.get("game_item") else (190, 190, 190), font=f2)
        x = LEFT + 30 + ncol * cell[0] + 6
        lineup = [lineup_of(build, s2, prefix) for s2 in specs]
        ims = [Image.open(q).convert("RGB") for q in lineup if os.path.exists(q)]
        if ims:
            # crop each lineup frame to its middle third (same camera distance: the sizes keep their scale)
            ws = (lw - 6) // len(ims)
            for k, li in enumerate(ims):
                w0, h0 = li.size
                sc = cell[1] / h0
                li = li.resize((int(w0 * sc), cell[1]))
                cx = li.size[0] // 2
                li = li.crop((max(0, cx - ws // 2), 0, max(0, cx - ws // 2) + ws, cell[1]))
                im.paste(li, (x + k * ws, y))
    path = os.path.join(out, name)
    im.save(path, quality=88)
    print("[catalog] overview %d series -> %s" % (len(rows), path))


def main():
    a = sys.argv[1:]
    opt = {"--view": "q34", "--prefix": "cat_", "--build": os.environ.get("LURE_BUILD",
                                                                         "X:/Gra/equipment-factory-builds/lures")}
    for k in list(opt):
        if k in a:
            i = a.index(k)
            opt[k] = a[i + 1]
            del a[i:i + 2]
    over = "--overview" in a
    if over:
        a.remove("--overview")
    out = a[0]
    os.makedirs(out, exist_ok=True)
    if over:
        overview(a[1:], out, opt["--build"], opt["--view"], opt["--prefix"])
        return
    for s in a[1:]:
        sheet(s, out, opt["--build"], opt["--view"], opt["--prefix"])


if __name__ == "__main__":
    main()

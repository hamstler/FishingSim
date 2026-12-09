"""Dimensioned axial section of the empty spool, drawn from the same exact profile the solid is turned from.

    python -I cad/section_drawing.py SPEC.json OUT.png

Shows the spool's full section (both halves, hatched), the winding space (blue) with the wound radius at
0/25/50/75/100 % fill, and dimensions: lip and core diameters, winding width, lip clearances, skirt; a table of
the capacity by line diameter from the same volume law the game's LineWindingMesh uses (packing factor
cad.winding.PACKING: an assumed value for this model, not a measured one).
"""
import json
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from PIL import Image, ImageDraw, ImageFont  # noqa: E402

from cad import shapes as S  # noqa: E402
from cad.reel_front import FrontDragReel  # noqa: E402
from cad.winding import PACKING, capacity_m, wound_radius  # noqa: E402

K = 15.0          # px per mm
W, H = 1700, 1250
OX, OY = 230.0, 540.0   # drawing origin: y = 10 mm at OX, the axis at OY


def font(sz):
    for f in ("arial.ttf", "DejaVuSans.ttf", "segoeui.ttf"):
        try:
            return ImageFont.truetype(f, sz)
        except OSError:
            pass
    return ImageFont.load_default()


def main():
    spec_path, out = sys.argv[1], sys.argv[2]
    spec = json.load(open(spec_path, encoding="utf-8"))
    reel = FrontDragReel(spec)
    reel.spool()
    w = reel.winding
    poly = reel.spool_profile()
    prof = S.fillet_closed([(r, y) for r, y, _ in poly], [c for _, _, c in poly], 10)
    y_min = min(y for _, y in prof) - 2.0

    def P(y, r):
        return (OX + (y - y_min) * K, OY - r * K)

    img = Image.new("RGB", (W, H), (250, 250, 247))
    d = ImageDraw.Draw(img)
    f1, f2, f3 = font(22), font(18), font(15)
    ink, dim, blue = (30, 30, 34), (170, 40, 30), (40, 100, 190)
    # axis
    d.line([P(y_min - 1, 0), P(y_min + 38, 0)], fill=(120, 120, 120), width=1)
    for x0 in range(int(P(y_min - 1, 0)[0]), int(P(y_min + 38, 0)[0]), 22):
        d.line([(x0, OY), (x0 + 12, OY)], fill=(90, 90, 90), width=2)
    # winding space + fill levels (both halves)
    y0, y1 = w["WindingStartY"], w["WindingEndY"]
    core = w["CoreRadius"]
    Rmax = w["MaxWindingRadius"]
    for sgn in (1, -1):
        box = [P(y0, sgn * Rmax), P(y1, sgn * (core - w["WindingTaper"] / 2))]
        xs, ys = sorted([box[0][0], box[1][0]]), sorted([box[0][1], box[1][1]])
        d.rectangle([xs[0], ys[0], xs[1], ys[1]], fill=(214, 228, 248))
        for k, fill in enumerate((0.0, 0.25, 0.5, 0.75, 1.0)):
            rw = wound_radius(w, fill)
            d.line([P(y0, sgn * rw), P(y1, sgn * rw)], fill=blue, width=2 if k in (0, 4) else 1)
            if sgn > 0:
                d.text((P(y0, rw)[0] + 4, P(y0, rw)[1] - 16), "%d %%" % round(fill * 100), fill=blue, font=f3)
    # section (hatched solid), both halves
    for sgn in (1, -1):
        pts = [P(y, sgn * r) for r, y in prof]
        mask = Image.new("L", (W, H), 0)
        ImageDraw.Draw(mask).polygon(pts, fill=255)
        hatch = Image.new("RGB", (W, H), (226, 226, 222))
        hd = ImageDraw.Draw(hatch)
        for c in range(-H, W, 9):
            hd.line([(c, 0), (c + H, H)], fill=(120, 120, 126), width=1)
        img.paste(hatch, (0, 0), mask)
        d.line(pts + [pts[0]], fill=ink, width=2)

    def hdim(ya, yb, r, text, up=True):
        a, b = P(ya, r), P(yb, r)
        d.line([a, b], fill=dim, width=1)
        for p in (a, b):
            d.line([(p[0], p[1] - 7), (p[0], p[1] + 7)], fill=dim, width=1)
        tw = d.textlength(text, font=f2)
        d.text(((a[0] + b[0]) / 2 - tw / 2, a[1] - 26 if up else a[1] + 6), text, fill=dim, font=f2)

    def vdim(y, r, text, dx=0):
        a, b = P(y, r), P(y, -r)
        a, b = (a[0] + dx, a[1]), (b[0] + dx, b[1])
        d.line([a, b], fill=dim, width=1)
        for p in (a, b):
            d.line([(p[0] - 7, p[1]), (p[0] + 7, p[1])], fill=dim, width=1)
        im = Image.new("RGBA", (300, 30), (0, 0, 0, 0))
        ImageDraw.Draw(im).text((0, 0), text, fill=dim + (255,), font=f2)
        im = im.rotate(90, expand=True)
        tw = d.textlength(text, font=f2)
        img.paste(im, (int(a[0] - 26), int((a[1] + b[1]) / 2 - 150)), im)
        _ = tw

    st = reel.spool_stations()
    sp = spec['spool']
    vdim(st['y_w1'] + 1.3, sp['lip_radius'], "Ø%.1f warga przednia" % (2 * sp['lip_radius']), dx=8 * K)
    vdim(st['y_rl'] + 0.8, sp['rear_lip_radius'], "Ø%.1f warga tylna" % (2 * sp['rear_lip_radius']), dx=-5.2 * K)
    vdim((y0 + y1) / 2, core, "Ø%.1f rdzeń" % (2 * core), dx=0)
    vdim(st['y_sk0'] + 2.0, sp['skirt_radius'], "Ø%.1f fartuch" % (2 * sp['skirt_radius']), dx=-7.4 * K)
    hdim(y0, y1, Rmax + 2.2, "szer. nawoju %.1f" % (y1 - y0))
    hdim(st['y_sk0'], st['y_fr'], -sp['skirt_radius'] - 3.4, "długość szpuli %.1f" % (st['y_fr'] - st['y_sk0']), up=False)
    # front lip clearance
    a, b = P(y1 - 0.5, Rmax), P(y1 - 0.5, sp['lip_radius'])
    d.line([(a[0] + 40, a[1]), (a[0] + 40, b[1])], fill=dim, width=2)
    d.text((a[0] + 48, b[1] - 2), "luz wargi %.1f" % sp['front_lip_clearance'], fill=dim, font=f3)
    # title and table
    d.text((40, 24), "KAMINARI RAIDEN 3000 — szpula (pusta), przekrój osiowy 1:1 x %.0f px/mm, wymiary w mm" % K,
           fill=ink, font=f1)
    d.text((40, 62), "Profil = ten sam łańcuch linii i łuków, z którego tokarka (lathe) robi bryłę B-rep. "
                     "Niebieskie: przestrzeń nawoju i promień przy 0/25/50/75/100 %.", fill=(80, 80, 80), font=f3)
    tx, ty = 40, H - 215
    d.text((tx, ty), "Pojemność z prawa objętości (pakowanie %.2f — założenie modelu, nie pomiar):" % PACKING,
           fill=ink, font=f2)
    rows = [("żyłka mono", 0.12), ("żyłka mono", 0.16), ("żyłka mono", 0.20), ("żyłka mono", 0.25),
            ("plecionka", 0.10), ("plecionka", 0.14)]
    for i, (kind, dia) in enumerate(rows):
        d.text((tx + (i % 3) * 420, ty + 36 + (i // 3) * 30), "%s %.2f mm: %d m" % (kind, dia, capacity_m(w, dia)),
               fill=ink, font=f2)
    d.text((tx, ty + 110), "r_nawoju(f) = sqrt(r_rdzenia² + f·(R_max² − r_rdzenia²)),  L = π(R_max² − r²)·B·k / (π d²/4)",
           fill=(80, 80, 80), font=f3)
    d.text((tx, ty + 136), "R_max = %.2f (warga %.1f − luz %.1f), r_rdzenia = %.2f, B = %.2f" % (
        Rmax, sp['lip_radius'], sp['front_lip_clearance'], core - w['WindingTaper'] / 2, y1 - y0), fill=(80, 80, 80),
        font=f3)
    img.save(out)
    print("[section]", out, {k: round(v, 3) if isinstance(v, float) else v for k, v in w.items()})


if __name__ == '__main__':
    main()

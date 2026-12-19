"""Quick geometry preview of a build_family.py output without Blender (a numpy z-buffer, orthographic, flat Lambert
shading in each part's finish colour). A working check of shapes between builds, never a deliverable render.

    python -I cad/quick_preview.py PARTS_DIR OUT.png [--views q34_l,side_l,front,top] [--size 520]"""
import argparse
import glob
import json
import os
import sys

import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from cad.game_reel import mesh_at, read_brep  # noqa: E402

VIEWS = {"side_r": (1, 0, 0), "side_l": (-1, 0, 0), "front": (0, 1, 0), "back": (0, -1, 0), "top": (0, 0, -1),
         "q34": (0.75, 0.55, -0.42), "q34_l": (-0.75, 0.55, -0.42), "q34_back": (-0.7, -0.6, -0.35)}


def basis(d):
    f = -np.array(d, float)
    f /= np.linalg.norm(f)
    up = np.array([0, 0, -1.0])
    if abs(f @ up) > 0.95:
        up = np.array([0, 1.0, 0])
    r = np.cross(f, up)
    r /= np.linalg.norm(r)
    u = np.cross(r, f)
    return r, u, f


def render(tris, cols, d, size, lo, hi):
    r, u, f = basis(d)
    c = (lo + hi) / 2
    rad = np.linalg.norm(hi - lo) / 2 * 1.05
    img = np.full((size, size, 3), 70, np.float32)
    zb = np.full((size, size), np.inf, np.float32)
    light = -f * 0.6 + r * 0.3 + u * 0.7
    light /= np.linalg.norm(light)
    for T, col in zip(tris, cols):
        P = T - c
        X = (P @ r / rad * 0.5 + 0.5) * size
        Y = (0.5 - P @ u / rad * 0.5) * size
        Z = P @ f
        n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
        nl = np.linalg.norm(n, axis=1)
        ok = nl > 1e-12
        n[ok] /= nl[ok, None]
        shade = 0.25 + 0.75 * np.abs(n @ light)
        for k in np.nonzero(ok)[0]:
            xs, ys, zs = X[k], Y[k], Z[k]
            x0, x1 = int(max(0, np.floor(xs.min()))), int(min(size - 1, np.ceil(xs.max())))
            y0, y1 = int(max(0, np.floor(ys.min()))), int(min(size - 1, np.ceil(ys.max())))
            if x1 < x0 or y1 < y0:
                continue
            gx, gy = np.meshgrid(np.arange(x0, x1 + 1) + 0.5, np.arange(y0, y1 + 1) + 0.5)
            (ax, bx, cx), (ay, by, cy) = xs, ys
            den = (by - cy) * (ax - cx) + (cx - bx) * (ay - cy)
            if abs(den) < 1e-9:
                continue
            w0 = ((by - cy) * (gx - cx) + (cx - bx) * (gy - cy)) / den
            w1 = ((cy - ay) * (gx - cx) + (ax - cx) * (gy - cy)) / den
            w2 = 1 - w0 - w1
            m = (w0 >= -1e-6) & (w1 >= -1e-6) & (w2 >= -1e-6)
            if not m.any():
                continue
            z = w0 * zs[0] + w1 * zs[1] + w2 * zs[2]
            sub = zb[y0:y1 + 1, x0:x1 + 1]
            m &= z < sub
            sub[m] = z[m]
            img[y0:y1 + 1, x0:x1 + 1][m] = np.array(col, np.float32) * shade[k]
    return Image.fromarray(np.clip(img, 0, 255).astype(np.uint8))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("parts")
    ap.add_argument("out")
    ap.add_argument("--views", default="q34_l,side_l,front,top")
    ap.add_argument("--size", type=int, default=520)
    a = ap.parse_args()
    meta = json.load(open(os.path.join(a.parts, "parts.json"), encoding="utf-8"))
    tris, cols = [], []
    for f in sorted(glob.glob(os.path.join(a.parts, "*.brep"))):
        name = os.path.basename(f)[:-5]
        V, T, N = mesh_at(read_brep(f), 0.25, 0.7)
        tris.append(V[T])
        fin = meta.get(name, {}).get("finish") or {"colour": (0.5, 0.5, 0.5)}
        col = np.array(fin["colour"], float)
        col = 60 + 195 * np.clip(col / max(0.25, col.max()) * min(1.0, col.max() * 2.5 + 0.25), 0, 1)
        cols.append(col)
    allp = np.concatenate([t.reshape(-1, 3) for t in tris])
    lo, hi = allp.min(0), allp.max(0)
    views = a.views.split(",")
    sheet = Image.new("RGB", (a.size * len(views), a.size), (40, 40, 40))
    for i, v in enumerate(views):
        im = render(tris, cols, VIEWS[v], a.size, lo, hi)
        ImageDraw.Draw(im).text((6, 4), v, fill=(235, 220, 120))
        sheet.paste(im, (i * a.size, 0))
    sheet.save(a.out)
    print(a.out)


if __name__ == "__main__":
    main()

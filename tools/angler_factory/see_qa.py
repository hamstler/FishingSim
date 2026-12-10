"""Project Precision, the angler V0.3: can one see any face that was removed under the clothes?

    python -I tools/angler_factory/see_qa.py MODEL.glb [--hidden hidden_faces.npz] [--px 2.5] [--out DIR]

outfit.py removes the skin and the inner layers under the clothes and writes those faces, in the modelled pose, to
hidden_faces.npz next to the glb (those that came out through the layer over them apart, as <id>__out). A removed
face that one could see is a hole: one looks past where it was into the body or the inside of a garment (black slits
beside a vest's edge, a dark band under a collar). This draws the model from 48 directions (every 30 degrees round
it, from 30 and 10 degrees above and below) with a z-buffer at --px mm a pixel, orthographic, the visible meshes and
the removed faces apart; a pixel is a hole where a removed face lies in front of every visible surface and what one
sees there instead lies more than 15 mm behind it (a cavity: the inside of the body or of a garment's far side).
Skin that came out through a layer (Body__out: a toe through a boot's side, removed because it showed) is no hole; a
garment's face that came out (beside a vest's armhole) can be one. From below only what a camera above the ground and
at least CAMERA_NEAR away could see counts (not up a boot's sole). outfit.py's restore_visible uses the same test
(seen_through). No Blender: plain numpy, about two minutes.

Writes DIR/see_qa.json (hole pixels per view and per removed layer, where they are) and DIR/see_qa.png (the views
with holes, shaded by mesh, holes red, cropped round them); exit 1 when any view has more than LIMIT hole pixels.
"""
import argparse
import json
import os
import sys

import numpy as np
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "assets"))
import rig_qa as rq  # noqa: E402

CAVITY = 0.015        # what one sees past a removed face lies this much behind it
CAMERA_NEAR = 0.3     # a camera stands above the ground and at least this far from what it sees
LIMIT = 0             # hole pixels allowed per view
YAWS = range(0, 360, 30)
PITCHES = (-30, -10, 10, 30)
GREYS = {"Body": (222, 184, 160), "Shirt": (70, 90, 200), "Vest": (60, 170, 70), "Trousers": (120, 110, 80),
         "Boots": (90, 60, 40), "Hat": (150, 130, 90), "Hair": (60, 45, 30), "Eyes": (240, 240, 240)}


def raster(T, W, H):
    """T: (n, 3, 3) triangles in pixel x, pixel y, depth (smaller is nearer). Returns per pixel the nearest depth (inf
    where empty) and the triangle's index (-1). Triangles are grouped by the size of their pixel box and done at once
    per group."""
    zbuf = np.full(W * H, np.inf)
    ibuf = np.full(W * H, -1, np.int64)
    if not len(T):
        return zbuf, ibuf
    x0 = np.floor(T[:, :, 0].min(1)).astype(np.int64)
    y0 = np.floor(T[:, :, 1].min(1)).astype(np.int64)
    size = np.maximum(np.ceil(T[:, :, 0].max(1)).astype(np.int64) - x0, np.ceil(T[:, :, 1].max(1)).astype(np.int64) - y0) + 1
    prev = 0
    pix_all, z_all, t_all = [], [], []
    for s in (2, 4, 8, 16, 32, 64, 128, 256, 512, 1024, 4096):
        grp = np.where((size > prev) & (size <= s))[0]
        prev = s
        if not len(grp):
            continue
        gy, gx = np.mgrid[0:s, 0:s]
        gx, gy = gx.ravel(), gy.ravel()
        step = max(1, 4_000_000 // (s * s))
        for c in range(0, len(grp), step):
            ids = grp[c:c + step]
            t = T[ids]
            px = x0[ids][:, None] + gx[None]
            py = y0[ids][:, None] + gy[None]
            cx, cy = px + 0.5, py + 0.5
            a, b, cc = t[:, 0], t[:, 1], t[:, 2]
            den = (b[:, 1] - cc[:, 1]) * (a[:, 0] - cc[:, 0]) + (cc[:, 0] - b[:, 0]) * (a[:, 1] - cc[:, 1])
            ok_t = np.abs(den) > 1e-12
            den = np.where(ok_t, den, 1.0)
            w0 = ((b[:, 1] - cc[:, 1])[:, None] * (cx - cc[:, 0, None]) + (cc[:, 0] - b[:, 0])[:, None] * (cy - cc[:, 1, None])) / den[:, None]
            w1 = ((cc[:, 1] - a[:, 1])[:, None] * (cx - cc[:, 0, None]) + (a[:, 0] - cc[:, 0])[:, None] * (cy - cc[:, 1, None])) / den[:, None]
            w2 = 1 - w0 - w1
            inside = (w0 >= 0) & (w1 >= 0) & (w2 >= 0) & ok_t[:, None] & (px >= 0) & (px < W) & (py >= 0) & (py < H)
            if not inside.any():
                continue
            z = w0 * a[:, 2, None] + w1 * b[:, 2, None] + w2 * cc[:, 2, None]
            k, m = np.nonzero(inside)
            pix_all.append(py[k, m] * W + px[k, m])
            z_all.append(z[k, m])
            t_all.append(ids[k])
    if not pix_all:
        return zbuf, ibuf
    pix, z, tri = np.concatenate(pix_all), np.concatenate(z_all), np.concatenate(t_all)
    o = np.lexsort((z, pix))
    pix, z, tri = pix[o], z[o], tri[o]
    first = np.r_[True, pix[1:] != pix[:-1]]
    zbuf[pix[first]] = z[first]
    ibuf[pix[first]] = tri[first]
    return zbuf, ibuf


def view_dirs(yaws=YAWS, pitches=PITCHES):
    """(yaw, pitch, towards-the-camera direction, right, up) for every view."""
    out = []
    for pitch in pitches:
        for yaw in yaws:
            yr, pr = np.radians(yaw), np.radians(pitch)
            cdir = np.array([np.sin(yr) * np.cos(pr), np.sin(pr), np.cos(yr) * np.cos(pr)])
            right = np.cross([0.0, 1.0, 0.0], cdir)
            right /= np.linalg.norm(right)
            out.append((yaw, pitch, cdir, right, np.cross(cdir, right)))
    return out


def reachable(hid_T, ih, pitch):
    """Per pixel: could a camera see the removed face there from this view? From below (pitch < 0) only where the
    face lies higher than CAMERA_NEAR x sin|pitch| over the ground (y 0): a camera nearer than CAMERA_NEAR is not
    used, and a lower point would need it under the ground (up a boot's sole, under the toes)."""
    if pitch >= 0:
        return np.ones(len(ih), bool)
    h = hid_T[np.maximum(ih, 0)][:, :, 1].mean(1)
    return h > CAMERA_NEAR * np.sin(np.radians(-pitch))


def seen_through(vis_T, hid_T, px_m, cavity=CAVITY):
    """Which of the removed triangles hid_T one sees in front of a cavity from any of the views (the visible ones
    vis_T hide them), as a bool per triangle, and the hole pixels per view."""
    allP = np.concatenate([vis_T.reshape(-1, 3), hid_T.reshape(-1, 3)])
    centre = (allP.min(0) + allP.max(0)) / 2
    radius = float(np.linalg.norm(allP - centre, axis=1).max()) + 0.02
    N = int(np.ceil(2 * radius / px_m))
    seen = np.zeros(len(hid_T), bool)
    per_view = []
    for yaw, pitch, cdir, right, up in view_dirs():
        def proj(T):
            Q = T - centre
            return np.stack([(Q @ right + radius) / px_m, (radius - Q @ up) / px_m, -(Q @ cdir)], axis=-1)
        zv, _ = raster(proj(vis_T), N, N)
        zh, ih = raster(proj(hid_T), N, N)
        hole = np.isfinite(zh) & (zh < zv - cavity)
        hole &= reachable(hid_T, ih, pitch)
        seen[ih[hole]] = True
        per_view.append(int(hole.sum()))
    return seen, per_view


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("model")
    ap.add_argument("--hidden", default=None)
    ap.add_argument("--px", type=float, default=2.5, help="mm a pixel")
    ap.add_argument("--out", default=None)
    a = ap.parse_args()
    out = a.out or os.path.join(os.path.dirname(os.path.abspath(a.model)), "see_qa")
    os.makedirs(out, exist_ok=True)
    hid_path = a.hidden or os.path.join(os.path.dirname(os.path.abspath(a.model)), "hidden_faces.npz")
    model = rq.Model(a.model)
    bm, _ = model.skin_matrices(model.bind_local())
    vis_T, vis_src = [], []
    names = []
    for k, m in enumerate(model.meshes):
        P, _ = model.posed(bm, m)
        vis_T.append(P[m["I"]])
        vis_src.append(np.full(len(m["I"]), k))
        names.append(m["name"].split(".")[0])
    vis_T, vis_src = np.concatenate(vis_T), np.concatenate(vis_src)
    hz = np.load(hid_path)
    # skin removed because it came out through the layer over it (Body__out: a toe through a boot's cap) is no hole;
    # a garment's face that came out (beside a vest's armhole) may be one, as outfit.py's restore_visible takes it
    hid_names = [n for n in hz.files if n != "Body__out"]
    hid_T = np.concatenate([hz[n] for n in hid_names]).astype(float) if hid_names else np.zeros((0, 3, 3))
    hid_src = np.concatenate([np.full(len(hz[n]), i) for i, n in enumerate(hid_names)]) if hid_names else np.zeros(0, int)
    allP = vis_T.reshape(-1, 3)
    centre = (allP.min(0) + allP.max(0)) / 2
    radius = float(np.linalg.norm(allP - centre, axis=1).max()) + 0.02
    px = a.px / 1000
    N = int(np.ceil(2 * radius / px))
    views, holes_by_layer, shots = [], {n: 0 for n in hid_names}, []
    for yaw, pitch, cdir, right, up in view_dirs():
        if True:
            def proj(T):
                Q = T - centre
                return np.stack([(Q @ right + radius) / px, (radius - Q @ up) / px, -(Q @ cdir)], axis=-1)
            zv, iv = raster(proj(vis_T), N, N)
            zh, ih = raster(proj(hid_T), N, N)
            hole = np.isfinite(zh) & (zh < zv - CAVITY)
            hole &= reachable(hid_T, ih, pitch)
            n_h = int(hole.sum())
            rec = {"yaw": yaw, "pitch": pitch, "hole_pixels": n_h}
            if n_h:
                layers = hid_src[ih[hole]]
                rec["by_layer"] = {hid_names[i]: int((layers == i).sum()) for i in np.unique(layers)}
                for nm, c in rec["by_layer"].items():
                    holes_by_layer[nm] += c
                cen = hid_T[ih[hole]].mean(1)
                rec["where"] = np.round(np.median(cen, 0), 3).tolist()
                # shaded picture of this view (only kept when it has holes)
                src = np.where(iv >= 0, vis_src[np.maximum(iv, 0)], -1)
                T = vis_T[np.maximum(iv, 0)]
                n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
                n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
                shade = 0.35 + 0.65 * np.abs(n @ cdir)
                img = np.full((N * N, 3), 255, np.uint8)
                for k, nm in enumerate(names):
                    sel = src == k
                    img[sel] = (np.array(GREYS.get(nm, (170, 170, 170)))[None] * shade[sel, None]).astype(np.uint8)
                img[hole] = (255, 0, 0)
                img = img.reshape(N, N, 3)
                ys, xs = np.nonzero(hole.reshape(N, N))
                cy, cx = int(np.median(ys)), int(np.median(xs))
                h = 90
                crop = Image.fromarray(img[max(cy - h, 0):cy + h, max(cx - h, 0):cx + h]).resize((360, 360), Image.NEAREST)
                shots.append((n_h, f"yaw {yaw} pitch {pitch}: {n_h}", crop))
            views.append(rec)
    worst = sorted(views, key=lambda r: -r["hole_pixels"])
    report = {"model": a.model, "px_mm": a.px, "views": len(views), "limit_pixels_per_view": LIMIT,
              "views_with_holes": int(sum(r["hole_pixels"] > 0 for r in views)),
              "hole_pixels_total": int(sum(r["hole_pixels"] for r in views)),
              "by_layer": holes_by_layer, "worst": worst[:8], "pass": all(r["hole_pixels"] <= LIMIT for r in views)}
    json.dump(report, open(os.path.join(out, "see_qa.json"), "w"), indent=1)
    if shots:
        shots.sort(key=lambda s: -s[0])
        shots = shots[:12]
        sheet = Image.new("RGB", (360 * 4, 380 * ((len(shots) + 3) // 4)), "white")
        dr = ImageDraw.Draw(sheet)
        for i, (_, label, im) in enumerate(shots):
            x, y = 360 * (i % 4), 380 * (i // 4)
            sheet.paste(im, (x, y + 20))
            dr.text((x + 4, y + 4), label, fill=(0, 0, 0))
        sheet.save(os.path.join(out, "see_qa.png"))
    print(json.dumps({k: v for k, v in report.items() if k != "worst"}, indent=1))
    for r in worst[:8]:
        if r["hole_pixels"]:
            print(r)
    sys.exit(0 if report["pass"] else 1)


if __name__ == "__main__":
    main()

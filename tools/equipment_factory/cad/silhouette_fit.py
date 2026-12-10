"""Silhouette fit of the generated reel to a reference photo (OpenCV + SciPy), as a measurement, not a copy.

    python -I cad/silhouette_fit.py PARTS_DIR PHOTO OUT_DIR [--bg-tol 26]

1. The photo's reel is segmented from a plain studio backdrop (Lab distance from the border's median colour,
   morphological clean-up, the largest component; a soft cast shadow is cut by its darkness).
2. The model's parts (the GLBs as built, generator frame in mm) are projected through a pinhole camera; the
   silhouette is splatted on a grid and closed. Free parameters: the camera (3 angles, 3 translations, focal) and
   the pose of the moving parts (rotor turn about the spool axis, crank turn about its axis); no shape parameter is
   changed, so the result measures the shape.
3. SciPy (Powell from several yaws) maximises IoU at a low resolution, then IoU and the symmetric mean contour
   distance (Chamfer) are measured at full size; the scale comes from the projected 48 mm front lip.
Outputs OUT_DIR/fit_overlay.png (photo, its outline red, the model's green), fit_masks.png and fit.json.
"""
import json
import math
import os
import struct
import sys

import cv2
import numpy as np
from scipy.optimize import minimize
from scipy.spatial import cKDTree

STATIC = ["Body", "SidePlate", "RearProtector", "Screws"]
SPOOL = ["Spool", "LineClip", "DragKnob", "Line_100"]
ROTOR = ["Rotor", "BailArm", "Roller", "BailWire", "BailHolder", "BailScrews"]
CRANK = ["Crank", "Knob"]


def read_glb(path):
    b = open(path, "rb").read()
    jl = struct.unpack_from("<I", b, 12)[0]
    js = json.loads(b[20:20 + jl])
    bin0 = 20 + jl + 8
    acc, views = js["accessors"], js["bufferViews"]

    def arr(i, dt, n):
        v = views[acc[i]["bufferView"]]
        return np.frombuffer(b, dt, acc[i]["count"] * n, bin0 + v.get("byteOffset", 0) + acc[i].get("byteOffset", 0))

    P = arr(0, np.float32, 3).reshape(-1, 3).astype(float)
    I = arr(2, np.uint32, 1).reshape(-1, 3)
    # glb (x, z, -y) * 0.001 -> generator mm
    V = np.stack([P[:, 0], -P[:, 2], P[:, 1]], 1) * 1000.0
    return V, I


def dense_points(V, T):
    """Vertices + triangle centroids + edge midpoints: enough density for a splatted silhouette."""
    a, b, c = V[T[:, 0]], V[T[:, 1]], V[T[:, 2]]
    return np.concatenate([V, (a + b + c) / 3, (a + b) / 2, (b + c) / 2, (c + a) / 2])


def rot_axis(axis, ang):
    axis = np.asarray(axis, float) / np.linalg.norm(axis)
    K = np.array([[0, -axis[2], axis[1]], [axis[2], 0, -axis[0]], [-axis[1], axis[0], 0]])
    return np.eye(3) + math.sin(ang) * K + (1 - math.cos(ang)) * K @ K


def photo_mask(img, tol):
    lab = cv2.cvtColor(img, cv2.COLOR_BGR2LAB).astype(np.float32)
    h, w = lab.shape[:2]
    border = np.concatenate([lab[:8].reshape(-1, 3), lab[-8:].reshape(-1, 3), lab[:, :8].reshape(-1, 3),
                             lab[:, -8:].reshape(-1, 3)])
    bg = np.median(border, 0)
    d = np.linalg.norm(lab - bg, axis=2)
    m = (d > tol).astype(np.uint8)
    # a cast shadow: the backdrop's own hue, only darker -> a and b close to the backdrop's
    ab = np.linalg.norm(lab[:, :, 1:] - bg[1:], axis=2)
    shadow = (ab < 6) & (lab[:, :, 0] < bg[0]) & (lab[:, :, 0] > bg[0] - 70)
    m[shadow] = 0
    k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9))
    m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, k)
    m = cv2.morphologyEx(m, cv2.MORPH_OPEN, k)
    n, lab_, st, _ = cv2.connectedComponentsWithStats(m)
    if n > 1:
        big = 1 + int(np.argmax(st[1:, cv2.CC_STAT_AREA]))
        m = (lab_ == big).astype(np.uint8)
    # fill holes (the gaps between the bail and the spool stay open: they are holes connected to nothing)
    return m


class Model:
    def __init__(self, parts_dir):
        meta = json.load(open(os.path.join(parts_dir, "parts.json")))
        pts = meta.get("_points", {})
        self.crank_axis = np.array(pts.get("HandlePivot", (0, -17.5, -2.5)), float)
        self.groups = {}
        for g, names in (("static", STATIC), ("spool", SPOOL), ("rotor", ROTOR), ("crank", CRANK)):
            P = []
            for n in names:
                p = os.path.join(parts_dir, n + ".glb")
                if os.path.exists(p):
                    V, T = read_glb(p)
                    P.append(dense_points(V, T))
            self.groups[g] = np.concatenate(P) if P else np.zeros((0, 3))

    def posed(self, rotor_deg, crank_deg):
        Rr = rot_axis((0, 1, 0), math.radians(rotor_deg))
        Rc = rot_axis((1, 0, 0), math.radians(crank_deg))
        c = self.crank_axis
        return np.concatenate([self.groups["static"], self.groups["spool"], self.groups["rotor"] @ Rr.T,
                               (self.groups["crank"] - c) @ Rc.T + c])


def camera(params):
    yaw, pitch, roll, tx, ty, tz, f = params[:7]
    # base: looking from -X at the crank side, image right = +Y (spool forward), image down = +Z (foot)
    B = np.array([[0, 1, 0], [0, 0, 1], [1, 0, 0]], float)
    R = rot_axis((0, 1, 0), math.radians(yaw)) @ rot_axis((1, 0, 0), math.radians(pitch)) @ \
        rot_axis((0, 0, 1), math.radians(roll)) @ B
    return R, np.array([tx, ty, tz]), f


def project(P, params, w, h):
    R, t, f = camera(params)
    C = P @ R.T + t
    z = np.maximum(C[:, 2], 1.0)
    return np.stack([f * C[:, 0] / z + w / 2, f * C[:, 1] / z + h / 2], 1)


def splat(uv, w, h, close):
    m = np.zeros((h, w), np.uint8)
    u = np.round(uv).astype(int)
    ok = (u[:, 0] >= 0) & (u[:, 0] < w) & (u[:, 1] >= 0) & (u[:, 1] < h)
    m[u[ok, 1], u[ok, 0]] = 1
    k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (close, close))
    return cv2.morphologyEx(cv2.dilate(m, k), cv2.MORPH_ERODE, k)


def iou(a, b):
    i = np.logical_and(a, b).sum()
    u = np.logical_or(a, b).sum()
    return i / u if u else 0.0


def contour_pts(m):
    cs, _ = cv2.findContours(m.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    return np.concatenate([c.reshape(-1, 2) for c in cs]).astype(float) if cs else np.zeros((0, 2))


def main():
    parts, photo, out = sys.argv[1], sys.argv[2], sys.argv[3]
    tol = float(sys.argv[sys.argv.index("--bg-tol") + 1]) if "--bg-tol" in sys.argv else 26.0
    os.makedirs(out, exist_ok=True)
    img = cv2.imread(photo)
    H, W = img.shape[:2]
    pm = photo_mask(img, tol)
    model = Model(parts)
    s = 480.0 / W
    w, h = int(W * s), int(H * s)
    pm_s = cv2.resize(pm, (w, h), interpolation=cv2.INTER_NEAREST)
    ys, xs = np.nonzero(pm)
    print("[fit] photo mask %d px, bbox x %d..%d y %d..%d" % (len(xs), xs.min(), xs.max(), ys.min(), ys.max()))

    def loss(p, res_w=w, res_h=h, ref=pm_s):
        q = np.array(p, float)
        P = model.posed(q[7], q[8])[::3 if res_w <= 480 else 1]
        uv = project(P, q, res_w, res_h)
        return 1.0 - iou(splat(uv, res_w, res_h, 5), ref)

    # starting cameras: distance so that ~150 mm fill the frame, several yaws/pitches
    best = None
    for yaw0 in (-35, -20, -5, 10):
        for pitch0 in (-15, 5):
            f0 = w * 1.6
            p0 = [yaw0, pitch0, 0, -10.0, -25.0, f0 * 150.0 / (0.8 * w), f0, 0.0, 0.0]
            r = minimize(loss, p0, method="Powell", options=dict(maxiter=4000, xtol=1e-3, ftol=1e-4))
            print("[fit] start yaw %+d pitch %+d -> IoU %.3f" % (yaw0, pitch0, 1 - r.fun))
            if best is None or r.fun < best.fun:
                best = r
    # refine at full size
    p = np.array(best.x, float)
    p_full = p.copy()
    p_full[6] = p[6] / s
    r2 = minimize(lambda q: loss(q, W // 2, H // 2, cv2.resize(pm, (W // 2, H // 2), interpolation=cv2.INTER_NEAREST)),
                  np.r_[p[:6], p[6] / s / 2, p[7:]], method="Powell", options=dict(maxiter=3000, xtol=1e-3, ftol=1e-5))
    q = np.array(r2.x, float)
    q[6] *= 2
    P = model.posed(q[7], q[8])
    mm = splat(project(P, q, W, H), W, H, 9)
    final_iou = iou(mm, pm)
    a, b = contour_pts(mm), contour_pts(pm)
    d_ab = cKDTree(b).query(a)[0]
    d_ba = cKDTree(a).query(b)[0]
    # scale: the front lip (r 24 mm at y of the lip crown) projected
    lip = np.array([[24 * math.cos(t), 40.0, 24 * math.sin(t)] for t in np.linspace(0, 2 * math.pi, 64)])
    uvl = project(lip, q, W, H)
    px_per_mm = (uvl.max(0) - uvl.min(0)).max() / 48.0
    res = dict(photo=os.path.basename(photo), iou=round(float(final_iou), 4),
               chamfer_mean_px=round(float((d_ab.mean() + d_ba.mean()) / 2), 2),
               chamfer_mean_mm=round(float((d_ab.mean() + d_ba.mean()) / 2 / px_per_mm), 2),
               hausdorff95_mm=round(float(max(np.percentile(d_ab, 95), np.percentile(d_ba, 95)) / px_per_mm), 2),
               px_per_mm=round(float(px_per_mm), 2),
               camera=dict(yaw=q[0], pitch=q[1], roll=q[2], t=list(q[3:6]), focal_px=q[6]),
               pose=dict(rotor_deg=q[7], crank_deg=q[8]),
               note="camera and the moving parts' pose fitted; no shape parameter changed")
    json.dump(res, open(os.path.join(out, "fit.json"), "w"), indent=1, default=float)
    over = (img * 0.55).astype(np.uint8)
    cv2.drawContours(over, cv2.findContours(pm, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)[0], -1, (40, 40, 235), 3)
    cv2.drawContours(over, cv2.findContours(mm, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)[0], -1, (60, 230, 60), 3)
    cv2.putText(over, "IoU %.3f  Chamfer %.2f mm  95%% %.2f mm   red: photo  green: model V0.3" % (
        res["iou"], res["chamfer_mean_mm"], res["hausdorff95_mm"]), (30, 60), cv2.FONT_HERSHEY_SIMPLEX, 1.3,
        (255, 255, 255), 3)
    cv2.imwrite(os.path.join(out, "fit_overlay.png"), over)
    vis = np.zeros((H, W, 3), np.uint8)
    vis[pm > 0] = (40, 40, 200)
    vis[mm > 0] += np.array((0, 180, 0), np.uint8)
    cv2.imwrite(os.path.join(out, "fit_masks.png"), vis)
    print("[fit]", json.dumps(res, default=float))


if __name__ == "__main__":
    main()

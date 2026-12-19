"""The angler's body from a Meshy model (V0.4m): a generated, textured T-pose figure put on the V0.3 skeleton.

    python -I tools/angler_factory/meshy_body.py MESHY.glb REF_BODY.glb OUT.glb [--head-share 0.5] [--report OUT.json]

The clips (angler_anim_v0x.glb) turn the joints only (translations on root, pelvis and the gear's nodes): the grips on
the rod and the reel were solved for the V0.3 skeleton's bone lengths, so the skeleton stays exactly V0.3's and the
Meshy mesh is moved onto it, not the other way round:

1. the reference body (angler_v03.glb: Body, clothes, hat, hair) skinned into its skeleton's rest (a T-pose) = the
   weight source and the landmarks' target;
2. landmarks measured the same way on both: the soles, the crotch, the arms' axis height, the top; the torso's half
   width under the arms; per arm the wrist (the narrowest across the arm between the cuff and the palm) and the tip of
   the middle finger; per leg the leg's centre by height;
3. the Meshy mesh warped piecewise-linearly onto the reference's landmarks: heights through soles/crotch/arms/top, the
   arm along its length through torso/wrist/tip with its axis moved onto the reference's arm axis, the legs' centres
   onto the reference's;
4. skin weights: each vertex takes the weights at the closest point of the reference surface (barycentric, four
   strongest kept), smoothed twice over the mesh's edges (the hands only once);
5. split for the game: "HeadMeshy" = the triangles whose corners are mostly on the head and neck (hidden in first person
   with the head's parts; not "Hat": Outfit(hat: false) switches the hat off, and here it carries the face), "Body" = the rest; one material "meshy" (the game dresses it FS/LitTex).

The reference's own node tree is written unchanged (the scene AnglerScene, the 65 joints, their rest), the bind
matrices are the rest's inverses.
"""
import argparse
import json
import os
import struct
import sys

import numpy as np
import trimesh
from scipy.spatial.transform import Rotation


# ------------------------------------------------------------------ glb io
def load(path):
    b = open(path, "rb").read()
    n = struct.unpack("<I", b[12:16])[0]
    g = json.loads(b[20:20 + n])
    rest = b[20 + n:]
    blob = rest[8:8 + struct.unpack("<I", rest[:4])[0]] if rest else b""
    return g, blob


def acc(g, blob, i):
    a = g["accessors"][i]
    v = g["bufferViews"][a["bufferView"]]
    nc = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}[a["type"]]
    dt = {5126: "<f4", 5125: "<u4", 5123: "<u2", 5121: "u1"}[a["componentType"]]
    o = v.get("byteOffset", 0) + a.get("byteOffset", 0)
    stride = v.get("byteStride", 0)
    item = np.dtype(dt).itemsize * nc
    if stride and stride != item:
        raw = np.frombuffer(blob, np.uint8, stride * (a["count"] - 1) + item, o)
        idx = np.arange(a["count"])[:, None] * stride + np.arange(item)[None]
        return np.frombuffer(raw[idx].tobytes(), dt).reshape(a["count"], nc).astype(np.float64 if dt == "<f4" else np.int64)
    arr = np.frombuffer(blob, dt, a["count"] * nc, o).reshape(a["count"], nc)
    if a.get("normalized") and dt in ("u1", "<u2"):
        arr = arr / (255.0 if dt == "u1" else 65535.0)
    return arr.astype(np.float64) if arr.dtype.kind == "f" else arr.astype(np.int64)


def local_m(n):
    if "matrix" in n:
        return np.array(n["matrix"], np.float64).reshape(4, 4).T
    M = np.eye(4)
    M[:3, :3] = Rotation.from_quat(n.get("rotation", [0, 0, 0, 1])).as_matrix() * np.array(n.get("scale", [1, 1, 1]))
    M[:3, 3] = n.get("translation", [0, 0, 0])
    return M


def worlds(g):
    N = g["nodes"]
    par = {c: i for i, n in enumerate(N) for c in n.get("children", [])}
    W = {}

    def w(i):
        if i not in W:
            W[i] = local_m(N[i]) if i not in par else w(par[i]) @ local_m(N[i])
        return W[i]
    for i in range(len(N)):
        w(i)
    return W


# ------------------------------------------------------------------ the reference in its rest
def reference(path):
    g, blob = load(path)
    W = worlds(g)
    skin = g["skins"][0]
    joints = skin["joints"]
    ibm = acc(g, blob, skin["inverseBindMatrices"]).reshape(-1, 4, 4).transpose(0, 2, 1)
    S = np.stack([W[j] @ ibm[k] for k, j in enumerate(joints)])
    Vs, Fs, Ws_, names = [], [], [], []
    off = 0
    for i, n in enumerate(g["nodes"]):
        if "mesh" not in n or "skin" not in n:
            continue
        m = g["meshes"][n["mesh"]]
        if "_LOD" in m["name"] or m["name"] in ("Eyes", "Cornea", "Teeth", "Tongue", "Lashes", "Brows"):
            continue
        for p in m["primitives"]:
            at = p["attributes"]
            P = acc(g, blob, at["POSITION"])
            J = acc(g, blob, at["JOINTS_0"])
            Wt = acc(g, blob, at["WEIGHTS_0"])
            Wt = Wt / np.maximum(Wt.sum(1, keepdims=True), 1e-9)
            Ph = np.c_[P, np.ones(len(P))]
            X = np.zeros((len(P), 3))
            for c in range(4):
                X += Wt[:, c:c + 1] * np.einsum("nij,nj->ni", S[J[:, c]], Ph)[:, :3]
            F = acc(g, blob, p["indices"]).reshape(-1, 3)
            dense = np.zeros((len(P), len(joints)))
            np.add.at(dense, (np.repeat(np.arange(len(P)), 4), J.ravel()), Wt.ravel())
            Vs.append(X)
            Fs.append(F + off)
            Ws_.append(dense)
            names += [m["name"]] * len(F)
            off += len(P)
    return dict(g=g, W=W, joints=joints, V=np.vstack(Vs), F=np.vstack(Fs), Wd=np.vstack(Ws_), tri_mesh=np.array(names))


# ------------------------------------------------------------------ landmarks
def landmarks(V, hand_len=None, wrist_x=None):
    y, x, z = V[:, 1], V[:, 0], V[:, 2]
    L = {"bottom": y.min(), "top": y.max()}
    mid = np.abs(x) < 0.015
    L["crotch"] = y[mid & (y < 1.2) & (y > 0.4)].min()
    # the arms' axis: the arm's points well outside the torso
    arm = np.abs(x) > 0.45
    L["arm_y"] = float(np.median(y[arm]))
    L["arm_z"] = float(np.median(z[arm]))
    # the torso's half width a hand under the armpits
    band = (y > L["arm_y"] - 0.15) & (y < L["arm_y"] - 0.11)
    L["torso_hw"] = float(np.percentile(np.abs(x[band]), 99.5))
    for s, nm in ((1, "l"), (-1, "r")):
        sx = s * x
        tip = sx.max()
        L[f"tip_{nm}"] = float(tip)
        # the wrist: the reference's hand joint, on the Meshy mesh the same hand length back from the fingertip
        # (the narrowest width gave nothing steady: 3 and 6 cm on the two arms of one model)
        L[f"wrist_{nm}"] = float(wrist_x) if wrist_x is not None else float(tip - hand_len)
    return L


def arm_axis(V, s, xs, ay):
    """The arm's centre (y, z) at |x| = xs (one side)."""
    out = []
    sx = s * V[:, 0]
    for c in xs:
        sel = (np.abs(sx - c) < 0.01) & (np.abs(V[:, 1] - ay) < 0.15)
        if sel.sum() < 4:
            out.append(out[-1] if out else (ay, 0.0))
            continue
        P = V[sel]
        out.append(((np.percentile(P[:, 1], 95) + np.percentile(P[:, 1], 5)) / 2,
                    (np.percentile(P[:, 2], 95) + np.percentile(P[:, 2], 5)) / 2))
    return np.array(out)


def leg_centre(V, s, ys, crotch):
    out = []
    for c in ys:
        sel = (np.abs(V[:, 1] - c) < 0.01) & (s * V[:, 0] > 0.0) & (np.abs(V[:, 0]) < 0.4)
        if sel.sum() < 4:
            out.append(out[-1] if out else (s * 0.1, 0.0))
            continue
        P = V[sel]
        out.append(((P[:, 0].max() + P[:, 0].min()) / 2, (np.percentile(P[:, 2], 95) + np.percentile(P[:, 2], 5)) / 2))
    return np.array(out)


def smooth01(t):
    t = np.clip(t, 0, 1)
    return t * t * (3 - 2 * t)


def fit_smooth(grid, vals, deg=3):
    """A measured centre line smoothed (a cubic over the grid): 1 cm bands of a 100k mesh jitter by millimetres."""
    out = np.empty_like(vals)
    for c in range(vals.shape[1]):
        out[:, c] = np.polyval(np.polyfit(grid, vals[:, c], deg), grid)
    return out


def bone_line(pts, axis, grid):
    """The skeleton's chain (joint positions) as a line over `axis` (0: x, 1: y): the other two coordinates at grid."""
    pts = np.asarray(pts)
    o = np.argsort(pts[:, axis])
    k = [c for c in range(3) if c != axis]
    return np.c_[np.interp(grid, pts[o, axis], pts[o, k[0]]), np.interp(grid, pts[o, axis], pts[o, k[1]])]


def warp(V, A, B, refV, skel):
    """V (Meshy mesh, landmarks A) onto the reference (landmarks B; its arm and leg centre lines from the skeleton,
    skel: joint name -> rest position; the V0.3 sleeves and trousers are 1.5-2.6k triangles and their measured
    centres jumped by centimetres from band to band: the legs came out serrated)."""
    X = V.copy()
    # heights through the soles, the arms and the top only: the Meshy trousers' legs touch down to ~0.70 m and a
    # crotch knot there stretched the thighs
    ky_a = [A["bottom"], A["arm_y"], A["top"]]
    ky_b = [B["bottom"], B["arm_y"], B["top"]]
    f = float(np.clip(B["torso_hw"] / A["torso_hw"], 0.85, 1.0))
    X[:, 1] = np.interp(V[:, 1], ky_a, ky_b)
    Ay = dict(A, arm_y=B["arm_y"])
    # arms
    for s, nm in ((1, "l"), (-1, "r")):
        sx = s * V[:, 0]
        ka = [0.0, A["torso_hw"], A[f"wrist_{nm}"], A[f"tip_{nm}"]]
        kb = [0.0, f * A["torso_hw"], B[f"wrist_{nm}"], B[f"tip_{nm}"]]
        side = sx > 0
        nx = np.interp(sx, ka, kb, right=None)
        over = sx > ka[-1]
        nx[over] = kb[-1] + (sx[over] - ka[-1]) * (kb[-1] - kb[-2]) / (ka[-1] - ka[-2])
        on_arm = side & (np.abs(X[:, 1] - B["arm_y"]) < 0.2)
        a_w = smooth01((sx - A["torso_hw"]) / 0.08) * on_arm
        # the torso narrowed by f, the arm along the knots
        X[:, 0] = np.where(side, s * np.where(on_arm, nx, f * sx), X[:, 0])
        # the axis onto the reference's
        grid = np.linspace(A["torso_hw"], A[f"tip_{nm}"], 60)
        ca = fit_smooth(grid, arm_axis(np.c_[V[:, 0], X[:, 1], V[:, 2]], s, grid, B["arm_y"]))
        gb = np.interp(grid, ka, kb)
        chain = [skel[f"{j}_{nm}"] * [s, 1, 1] for j in ("upperarm", "lowerarm", "hand", "middle_01", "middle_04_leaf")]
        cb = bone_line(chain, 0, gb)
        # the mesh's centre over the joints' line at the shoulder kept (the sleeve hangs under the bone): the
        # Meshy arm's own offset from its axis at its root, the reference's line moved by the same
        cb = cb + (ca[0] - cb[0])[None] * (1 - smooth01((grid - grid[0]) / 0.15))[:, None]
        dy = np.interp(sx, grid, cb[:, 0] - ca[:, 0])
        dz = np.interp(sx, grid, cb[:, 1] - ca[:, 1])
        X[:, 1] += a_w * dy
        X[:, 2] += a_w * dz
    # legs: their centres
    for s in (1, -1):
        grid = np.linspace(A["bottom"] + 0.01, A["crotch"] - 0.03, 40)
        ca = fit_smooth(grid, leg_centre(np.c_[V[:, 0] * f, V[:, 1], V[:, 2]], s, grid, A["crotch"]))
        gb = np.interp(grid, ky_a, ky_b)
        nm = "l" if s == 1 else "r"
        chain = [skel[f"{j}_{nm}"] for j in ("thigh", "calf", "foot")]
        cb = bone_line(chain, 1, gb)
        # the trouser leg's centre is in front of the ankle joint over the boot: the Meshy leg's own offset at the
        # sole and at the crotch kept, only the line between them follows the bones
        off = ca - bone_line(chain, 1, np.interp(grid, ky_a, ky_b))
        lin = fit_smooth(grid, off, 1)
        lin[:, 0] = 0.0  # across: the leg's centre on the bones (the stance is the skeleton's)
        cb = cb + lin
        sel = (s * V[:, 0] > 0) & (V[:, 1] < A["crotch"] + 0.05)
        wl = smooth01((A["crotch"] + 0.05 - V[:, 1]) / 0.12)
        dx = np.interp(V[:, 1], grid, cb[:, 0] - ca[:, 0])
        dz = np.interp(V[:, 1], grid, cb[:, 1] - ca[:, 1])
        X[sel, 0] += (wl * dx)[sel]
        X[sel, 2] += (wl * dz)[sel]
    return X


# ------------------------------------------------------------------ weights
def regions(X, ref, B):
    """Each Meshy vertex's region and each reference triangle's allowed regions: the nearest reference point alone
    gave the vest's sides the arm's weights (the Meshy figure is 2-8 cm wider: median 16 mm, p95 79 mm apart)."""
    names = [ref["g"]["nodes"][j]["name"] for j in ref["joints"]]
    W0 = ref["W"]
    jn = dict(zip(names, ref["joints"]))
    sh = W0[jn["upperarm_l"]][0, 3]
    hip = W0[jn["thigh_l"]][1, 3]
    x, y = X[:, 0], X[:, 1]
    lab = np.full(len(X), "torso", object)
    for s, nm in ((1, "l"), (-1, "r")):
        lab[(s * x > 0) & (y < hip - 0.1)] = "leg_" + nm
        lab[(s * x > sh) & (np.abs(y - B["arm_y"]) < 0.2)] = "arm_" + nm
    dom = ref["Wd"][ref["F"]].sum(1).argmax(1)
    dn = np.array(names, object)[dom]
    allow = {}
    for nm in "lr":
        allow["arm_" + nm] = np.array([n.endswith("_" + nm) and n.split("_")[0] in (
            "clavicle", "upperarm", "lowerarm", "hand", "index", "middle", "ring", "pinky", "thumb") for n in dn])
        allow["leg_" + nm] = np.array([(n.endswith("_" + nm) and n.split("_")[0] in ("thigh", "calf", "foot", "ball"))
                                      or n == "pelvis" for n in dn])
    allow["torso"] = np.array([n.split("_")[0] in ("root", "pelvis", "spine", "neck", "Head", "clavicle", "upperarm",
                                                    "thigh") for n in dn])
    return lab, allow


def transfer(X, ref, Fm, hands, B):
    lab, allow = regions(X, ref, B)
    n = len(X)
    Wd = np.zeros((n, ref["Wd"].shape[1]))
    d = np.zeros(n)
    for r, ok in allow.items():
        sel = lab == r
        if not sel.any():
            continue
        F = ref["F"][ok]
        tm = trimesh.Trimesh(ref["V"], F, process=False)
        P, dd, tri = trimesh.proximity.ProximityQuery(tm).on_surface(X[sel])
        bc = trimesh.triangles.points_to_barycentric(tm.triangles[tri], P)
        bc = np.clip(bc, 0, None)
        bc /= bc.sum(1, keepdims=True)
        Wd[sel] = np.einsum("nk,nkj->nj", bc, ref["Wd"][F[tri]])
        d[sel] = dd
    # smoothing over the mesh's edges (four passes: the region borders)
    E = trimesh.Trimesh(X, Fm, process=False).edges_unique
    for it in range(4):
        acc_ = np.zeros_like(Wd)
        cnt = np.zeros(n)
        np.add.at(acc_, E[:, 0], Wd[E[:, 1]])
        np.add.at(acc_, E[:, 1], Wd[E[:, 0]])
        np.add.at(cnt, E[:, 0], 1)
        np.add.at(cnt, E[:, 1], 1)
        avg = acc_ / np.maximum(cnt, 1)[:, None]
        k = np.full((n, 1), 0.5) if it == 0 else np.where(hands, 0.0, 0.5)[:, None]
        Wd = (1 - k) * Wd + k * avg
    top = np.argsort(-Wd, 1)[:, :4]
    w4 = np.take_along_axis(Wd, top, 1)
    w4 /= np.maximum(w4.sum(1, keepdims=True), 1e-9)
    return top, w4, d


# ------------------------------------------------------------------ skin
def grow_skin(X, Fm, seeds, box, crease_deg):
    """Faces reached from the seed faces over edges that are not a sharp inward fold (the brim and the collar meet the
    skin in a concave crease; the face's own folds are shallower), inside box(face centres)."""
    # welded by position: the remesh splits its vertices along the UV seams, and the growth stopped at every seam
    _, inv = np.unique(np.round(X, 6), axis=0, return_inverse=True)
    inv = inv.ravel()
    Xw = np.zeros((inv.max() + 1, 3))
    Xw[inv] = X
    tm = trimesh.Trimesh(Xw, inv[Fm], process=False)
    adj = tm.face_adjacency
    ang = np.degrees(tm.face_adjacency_angles)
    convex = tm.face_adjacency_convex
    ok = convex | (ang < crease_deg)
    inside = box(tm.triangles_center)
    import scipy.sparse as sp
    import scipy.sparse.csgraph as cg
    e = adj[ok & inside[adj[:, 0]] & inside[adj[:, 1]]]
    G = sp.coo_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), shape=(len(Fm), len(Fm)))
    n, lab = cg.connected_components(G, directed=False)
    keep = np.unique(lab[seeds])
    return np.isin(lab, keep) & inside


CB, UP, NR = 1.63, 0.035, 0.102   # the collar's top behind, the nape over the brim's rim, the skull's radius there


def skin_faces(X, Fm, B, crease_deg=50.0):
    """Per triangle: the hands past the cuffs (skin_mask) and the head's skin grown from the nose and the cheeks
    (grow_skin): a box by the head's axis gave the narrow bucket hat's brim (r 0.11-0.13 m, as the face's) to the
    skin and the face's middle to the cloth."""
    vmask, info = skin_mask(X, B)
    hands = vmask[Fm].all(1) & (np.abs(X[Fm][:, :, 0]).min(1) > 0.5)
    C = X[Fm].mean(1)
    hz = info["head_z"]
    nose = np.argmax(np.where((np.abs(C[:, 0]) < 0.01) & (C[:, 1] > 1.6) & (C[:, 1] < 1.68), C[:, 2], -9))
    cheeks = [int(np.argmin(np.linalg.norm(C - [s * 0.05, 1.62, hz + 0.08], axis=1))) for s in (1, -1)]
    chin = int(np.argmax(np.where((np.abs(C[:, 0]) < 0.01) & (C[:, 1] > 1.55) & (C[:, 1] < 1.6), C[:, 2], -9)))
    # the brim's rim per sector (the farthest point from the head's axis between 1.62 and 1.78 m): on this fused mesh
    # the brim meets the forehead without a fold (a 40 deg growth took the hat and the shirt), the skin stays under
    # the rim's height; the collar: under the jaw, farther than 9.5 cm from the axis
    r = np.hypot(X[:, 0], X[:, 2] - hz)
    th = np.arctan2(X[:, 0], X[:, 2] - hz)
    sec = ((th + np.pi) / (2 * np.pi) * 36).astype(int) % 36
    rim = np.zeros(36)
    for k in range(36):
        sel = np.where((sec == k) & (X[:, 1] > 1.62) & (X[:, 1] < 1.78) & (r < 0.3))[0]
        rim[k] = X[sel[np.argmax(r[sel])], 1] if len(sel) else 1.7
    info["rim"] = rim.round(3).tolist()
    # the collar's top per sector (sides and back): going up, the last 2 mm band whose outermost point stands 1.5 cm
    # or more off the neck's narrowest radius there (the collar stands off the neck; fixed heights cut 1-2 cm of neck)
    ctop = np.full(36, 1.6)
    for k in range(36):
        sk = sec == k
        ys = np.arange(1.50, 1.65, 0.002)
        rmax = np.array([r[sk & (np.abs(X[:, 1] - yy) < 0.001)].max() if (sk & (np.abs(X[:, 1] - yy) < 0.001)).any()
                         else np.nan for yy in ys])
        neck = np.nanmin(np.where((ys > 1.55) & (ys < 1.645), rmax, np.nan))
        # from below, the first band back near the neck (the ears and the jaw stand off higher up: the highest band
        # off the neck found them at 1.644 m)
        for i, yy in enumerate(ys):
            if not np.isnan(rmax[i]) and rmax[i] <= neck + 0.012:
                ctop[k] = yy
                break
    info["collar_top"] = ctop.round(3).tolist()

    def box(c):
        rc = np.hypot(c[:, 0], c[:, 2] - hz)
        k = ((np.arctan2(c[:, 0], c[:, 2] - hz) + np.pi) / (2 * np.pi) * 36).astype(int) % 36
        # the collar: the neck shows down to 1.53 m in the shirt's opening in front (within 30 deg of the face's
        # direction, 4 cm of the mid-line), elsewhere the collar stands to 1.60 m (a radius cut took the chin)
        front = (np.abs(np.arctan2(c[:, 0], c[:, 2] - hz)) < np.radians(30)) & (np.abs(c[:, 0]) < 0.04)
        # the collar rises toward the back: 1.565 m beside the opening, 1.575 at the sides, 1.615 behind
        deg = np.degrees(np.abs(np.arctan2(c[:, 0], c[:, 2] - hz)))
        # beside the face the jaw stands off the neck too: the fixed 1.565 m there, the measured collar from 60 deg
        low = np.where(front, 1.53, np.where(deg < 60, 1.565, np.maximum(ctop[k] + 0.003, 1.56)))
        # the nape: the brim falls toward the back (rim 1.636 m behind), so the head meets it higher than the rim;
        # above the rim the skin only near the skull (the brim's underside is farther out), up to UP over the rim
        up = np.interp(deg, [115, 145, 180], [0.0, UP, UP])
        near = (c[:, 1] < rim[k] - 0.006) | ((c[:, 1] < rim[k] + up) & (rc < NR))
        return (c[:, 1] > low) & near & (rc < 0.16)
    # the ears (behind a sharp fold the growth from the face does not cross): their outermost point a side
    ears = []
    for s in (1, -1):
        sel = (C[:, 1] > 1.6) & (C[:, 1] < 1.65) & (np.abs(C[:, 2] - hz) < 0.04) & (s * C[:, 0] > 0) & (np.abs(C[:, 0]) < 0.095)
        if sel.any():
            ears.append(int(np.where(sel)[0][np.argmax(s * C[sel, 0])]))
    info["ears"] = [C[e].round(3).tolist() for e in ears]
    head = grow_skin(X, Fm, [nose, chin] + cheeks + ears, box, crease_deg)
    info["head_faces"] = int(head.sum())
    return hands | head, info


def skin_mask(X, B):
    """The bare skin by its place on the T-posed, fitted mesh (not by the picture's colours): the hands past the
    shirt's cuffs and the head under the hat's brim. Returns a bool per vertex and what was found.

    - the cuff: going out along the arm from 6 cm inside the wrist joint, the first 2 mm band whose height is under
      0.75 of the sleeve's there (the sleeve 8.5 cm, the wrist 5 cm on the V0.4 Meshy model: x = 0.698 m);
    - the brim: around the head's axis, in 24 sectors, the lowest point farther than 0.13 m from the axis above 1.58 m
      (the bucket hat's brim falls toward the back: 1.64 m behind, 1.70 m in front); the skin is the head under
      it, down to the collar (the part of the mesh farther than 7.5 cm from the neck's axis under the jaw is the
      shirt's collar)."""
    x, y, z = X[:, 0], X[:, 1], X[:, 2]
    info = {}
    skin = np.zeros(len(X), bool)
    for s, nm in ((1, "l"), (-1, "r")):
        sx = s * x
        w = B[f"wrist_{nm}"]
        band = lambda c: (np.abs(sx - c) < 0.003) & (np.abs(y - B["arm_y"]) < 0.1)
        ref_h = np.ptp(y[band(w - 0.06)])
        cuff = None
        low = []
        for c in np.arange(w - 0.05, w + 0.05, 0.002):
            sel = band(c)
            low.append(sel.sum() > 3 and np.ptp(y[sel]) < 0.75 * ref_h)
            # four bands in a row (one thin band at a fold of the cuff read as the wrist: 0.667 for 0.698 m)
            if len(low) >= 4 and all(low[-4:]):
                cuff = float(c - 0.006)
                break
        cuff = cuff if cuff is not None else w
        info[f"cuff_{nm}"] = cuff
        skin |= sx > cuff + 0.002
    # the head's axis: midway between the back of the skull and the face on the mid-line under the nose (a median of
    # the head's points sat behind it, with the brim hanging at the back)
    mid = (y > 1.595) & (y < 1.625) & (np.abs(x) < 0.02)
    hz = float((z[mid].min() + z[mid].max()) / 2)
    info["head_z"] = hz
    r = np.hypot(x, z - hz)
    th = np.arctan2(x, z - hz)
    sec = ((th + np.pi) / (2 * np.pi) * 24).astype(int) % 24
    brim = np.full(24, 9.0)
    for k in range(24):
        sel = (sec == k) & (r > 0.128) & (y > 1.62) & (r < 0.3)  # the nose's tip is 0.117 from the axis
        if sel.any():
            brim[k] = y[sel].min()
    brim = np.where(brim > 8, np.median(brim[brim < 8]), brim)
    info["brim"] = brim.round(3).tolist()
    # under the brim's height and inside it (the brim's underside is at r > 0.118)
    head = (y < brim[sec] - 0.004) & (y > 1.50) & (r < 0.125)
    collar = (y < 1.585) & (r > 0.095)
    skin |= head & ~collar
    return skin, info


def skin_transfer(path, X, Fm, SKIN, info):
    """The head's skin from another body built here (both warped onto the same skeleton): each face's centroid takes
    the material of the nearest point on that body's surface (its rest pose); the hands keep the cuff's plane."""
    g, b = load(path)
    V, T, L = [], [], []
    off = 0
    for m in g["meshes"]:
        for pr in m["primitives"]:
            P = acc(g, b, pr["attributes"]["POSITION"]).astype(np.float64)
            F = acc(g, b, pr["indices"]).reshape(-1, 3).astype(np.int64)
            nm = g["materials"][pr["material"]].get("name", "") if "material" in pr else ""
            V.append(P); T.append(F + off); L.append(np.full(len(F), nm == "skin"))
            off += len(P)
    src = trimesh.Trimesh(np.vstack(V), np.vstack(T), process=False)
    lab = np.concatenate(L)
    c = X[Fm].mean(1)
    head = np.abs(c[:, 0]) < 0.5
    _, d, tri = trimesh.proximity.closest_point(src, c[head])
    out = SKIN.copy()
    out[np.where(head)[0]] = lab[tri]
    info["skin_from"] = dict(path=path, median_mm=float(np.median(d) * 1000), p99_mm=float(np.percentile(d, 99) * 1000))
    return out


def weld(X):
    _, inv = np.unique(np.round(X, 6), axis=0, return_inverse=True)
    return inv.ravel()


def cut_skin(X, N, UV, Fm, J4, W4, skin, info, B, iters=12):
    """The skin's border cut through the triangles along a smooth line instead of following their edges (a border by
    whole triangles, ~1 cm, read ragged, and single triangles were left on the brim): a signed value per vertex, the
    triangles crossing its zero split there (new vertices on the edges: position, normal, UV and the four strongest
    joints of both ends interpolated).

    - the hands: |x| - the cuff's x (the cuff's plane exactly);
    - the head: the selected triangles' share at each vertex, smoothed `iters` times over the welded mesh, minus 0.5
      (stray single triangles fall under 0.5 and go)."""
    n = len(X)
    inv = weld(X)
    nw = inv.max() + 1
    cx = np.abs(X[Fm][:, :, 0]).min(1)
    head_f = skin & (cx < 0.5)
    # the head's share per welded vertex
    share = np.zeros(nw)
    cnt = np.zeros(nw)
    np.add.at(share, inv[Fm].ravel(), np.repeat(head_f.astype(float), 3))
    np.add.at(cnt, inv[Fm].ravel(), 1)
    share /= np.maximum(cnt, 1)
    Fw = inv[Fm]
    E = np.unique(np.sort(np.vstack([Fw[:, [0, 1]], Fw[:, [1, 2]], Fw[:, [2, 0]]]), axis=1), axis=0)
    deg = np.bincount(E.ravel(), minlength=nw).astype(float)
    for _ in range(iters):
        acc_ = np.zeros(nw)
        np.add.at(acc_, E[:, 0], share[E[:, 1]])
        np.add.at(acc_, E[:, 1], share[E[:, 0]])
        share = 0.5 * share + 0.5 * acc_ / np.maximum(deg, 1)
    g = share[inv] - 0.5
    # the hands: the cuff's plane
    for s, nm in ((1, "l"), (-1, "r")):
        arm = (s * X[:, 0] > 0.5) & (np.abs(X[:, 1] - B["arm_y"]) < 0.2)
        g = np.where(arm, s * X[:, 0] - info[f"cuff_{nm}"] + 0.004, g)  # the cuff's rim: 4 mm short of the band
    g = np.where(np.abs(g) < 1e-7, 1e-7, g)

    # the split
    Xs, Ns, UVs, Js, Ws = [X], [N], [UV], [J4], [W4]
    extra = {}
    nxt = [n]

    def mid(i, j):
        key = (min(i, j), max(i, j))
        if key in extra:
            return extra[key]
        t = g[i] / (g[i] - g[j])
        p = X[i] + t * (X[j] - X[i])
        nn = N[i] + t * (N[j] - N[i])
        nn /= max(np.linalg.norm(nn), 1e-9)
        uv = UV[i] + t * (UV[j] - UV[i])
        w = {}
        for J_, W_, k in ((J4[i], W4[i], 1 - t), (J4[j], W4[j], t)):
            for jj, ww in zip(J_, W_):
                w[int(jj)] = w.get(int(jj), 0.0) + float(ww) * k
        top = sorted(w.items(), key=lambda q: -q[1])[:4]
        top += [(0, 0.0)] * (4 - len(top))
        tw = np.array([q[1] for q in top])
        Xs.append(p[None]); Ns.append(nn[None]); UVs.append(uv[None])
        Js.append(np.array([[q[0] for q in top]])); Ws.append((tw / max(tw.sum(), 1e-9))[None])
        extra[key] = nxt[0]
        nxt[0] += 1
        return extra[key]

    pos = g[Fm] > 0
    mixed = pos.any(1) & ~pos.all(1)
    F_out = [Fm[~mixed]]
    L_out = [pos[~mixed].all(1)]
    for f in np.where(mixed)[0]:
        a = Fm[f]
        p = pos[f]
        lone = int(np.where(p != (p.sum() >= 2))[0][0])
        i, j, k = a[lone], a[(lone + 1) % 3], a[(lone + 2) % 3]
        pj, pk = mid(i, j), mid(i, k)
        side = bool(p[lone])
        F_out.append(np.array([[i, pj, pk], [pj, j, k], [pj, k, pk]]))
        L_out.append(np.array([side, not side, not side]))
    Fn = np.vstack(F_out)
    Ln = np.concatenate(L_out)
    info["cut_triangles"] = int(mixed.sum())
    return (np.vstack(Xs), np.vstack(Ns), np.vstack(UVs), Fn, np.vstack(Js).astype(np.int64), np.vstack(Ws), Ln)


# ------------------------------------------------------------------ write
def write(out, ref, meshy_g, meshy_blob, X, N, UV, Fm, J4, W4, head_share):
    g0 = ref["g"]
    joints = ref["joints"]
    names = [g0["nodes"][j]["name"] for j in joints]
    head_ids = [names.index(n) for n in ("Head", "neck_01")]
    hw = np.isin(J4, head_ids) * W4
    tri_head = hw.sum(1)[Fm].mean(1) > head_share
    parts = {"Body": Fm[~tri_head], "HeadMeshy": Fm[tri_head]}
    tri_skin = SKIN
    skin_of = {"Body": tri_skin[~tri_head], "HeadMeshy": tri_skin[tri_head]}

    bin_ = bytearray()
    views, accs = [], []

    def add(arr, comp, typ, target=None, minmax=False):
        nonlocal bin_
        while len(bin_) % 4:
            bin_ += b"\0"
        raw = np.ascontiguousarray(arr).tobytes()
        v = {"buffer": 0, "byteOffset": len(bin_), "byteLength": len(raw)}
        if target:
            v["target"] = target
        views.append(v)
        bin_ += raw
        a = {"bufferView": len(views) - 1, "componentType": comp, "count": int(len(arr)), "type": typ}
        if minmax:
            a["min"] = arr.min(0).tolist()
            a["max"] = arr.max(0).tolist()
        accs.append(a)
        return len(accs) - 1

    # images from the Meshy model
    images, textures = [], []
    for im in meshy_g.get("images", []):
        v = meshy_g["bufferViews"][im["bufferView"]]
        data = meshy_blob[v.get("byteOffset", 0):v.get("byteOffset", 0) + v["byteLength"]]
        while len(bin_) % 4:
            bin_ += b"\0"
        views.append({"buffer": 0, "byteOffset": len(bin_), "byteLength": len(data)})
        bin_ += data
        images.append({"bufferView": len(views) - 1, "mimeType": im.get("mimeType", "image/png")})
    for t in meshy_g.get("textures", []):
        textures.append({"source": t["source"]})
    mat = json.loads(json.dumps(meshy_g["materials"][0]))
    mat["name"] = "meshy"
    mat_skin = json.loads(json.dumps(mat))
    mat_skin["name"] = "skin"
    samplers = meshy_g.get("samplers", [])
    if samplers:
        for t in textures:
            t["sampler"] = 0
        samplers = samplers[:1]

    # vertices shared by both parts (each part re-indexes its own)
    meshes, mesh_nodes = [], []
    for nm, F in parts.items():
        used = np.unique(F)
        remap = -np.ones(len(X), np.int64)
        remap[used] = np.arange(len(used))
        attrs = {
            "POSITION": add(X[used].astype("<f4"), 5126, "VEC3", 34962, True),
            "NORMAL": add(N[used].astype("<f4"), 5126, "VEC3", 34962),
            "TEXCOORD_0": add(UV[used].astype("<f4"), 5126, "VEC2", 34962),
            "JOINTS_0": add(J4[used].astype("<u2"), 5123, "VEC4", 34962),
            "WEIGHTS_0": add(W4[used].astype("<f4"), 5126, "VEC4", 34962),
        }
        prims = []
        for mi, sel in ((0, ~skin_of[nm]), (1, skin_of[nm])):
            if sel.any():
                ind = add(remap[F[sel]].astype("<u4").ravel(), 5125, "SCALAR", 34963)
                prims.append({"attributes": attrs, "indices": ind, "material": mi})
        meshes.append({"name": nm, "primitives": prims})

    W = ref["W"]
    ibm = np.stack([np.linalg.inv(W[j]).T for j in joints]).astype("<f4")
    ibm_acc = add(ibm.reshape(-1, 16), 5126, "MAT4")

    # the node tree: the reference's, its mesh nodes out, ours in
    old = g0["nodes"]
    keep = [i for i, n in enumerate(old) if "mesh" not in n]
    newidx = {o: k for k, o in enumerate(keep)}
    nodes = []
    for o in keep:
        n = {k: v for k, v in old[o].items() if k not in ("children", "skin", "mesh")}
        ch = [newidx[c] for c in old[o].get("children", []) if c in newidx]
        if ch:
            n["children"] = ch
        nodes.append(n)
    # the reference's mesh nodes' parent
    par = {c: i for i, n in enumerate(old) for c in n.get("children", [])}
    mesh_parent = next((par.get(i) for i, n in enumerate(old) if "mesh" in n), None)
    for k, m in enumerate(meshes):
        nodes.append({"name": m["name"], "mesh": k, "skin": 0})
        idx = len(nodes) - 1
        if mesh_parent is not None:
            nodes[newidx[mesh_parent]].setdefault("children", []).append(idx)
    scene = json.loads(json.dumps(g0["scenes"][g0.get("scene", 0)]))
    scene["nodes"] = [newidx[i] for i in scene["nodes"] if i in newidx]
    if mesh_parent is None:
        scene["nodes"] += [len(nodes) - 2, len(nodes) - 1]
    skin = {"joints": [newidx[j] for j in joints], "inverseBindMatrices": ibm_acc}
    if "skeleton" in g0["skins"][0]:
        skin["skeleton"] = newidx[g0["skins"][0]["skeleton"]]
    gj = {"asset": {"version": "2.0", "generator": "angler_factory/meshy_body.py"}, "scene": 0, "scenes": [scene],
          "nodes": nodes, "meshes": meshes, "skins": [skin], "materials": [mat, mat_skin], "textures": textures,
          "images": images, "accessors": accs, "bufferViews": views, "buffers": [{"byteLength": len(bin_)}]}
    if samplers:
        gj["samplers"] = samplers
    js = json.dumps(gj).encode()
    js += b" " * (-len(js) % 4)
    bin_ += b"\0" * (-len(bin_) % 4)
    with open(out, "wb") as f:
        f.write(struct.pack("<III", 0x46546C67, 2, 12 + 8 + len(js) + 8 + len(bin_)))
        f.write(struct.pack("<II", len(js), 0x4E4F534A) + js)
        f.write(struct.pack("<II", len(bin_), 0x004E4942) + bytes(bin_))
    return {k: int(len(v)) for k, v in parts.items()}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("meshy")
    ap.add_argument("ref")
    ap.add_argument("out")
    ap.add_argument("--head-share", type=float, default=0.5)
    ap.add_argument("--report", default="")
    ap.add_argument("--crease", type=float, default=50.0, help="the skin's growth stops at concave folds sharper")
    ap.add_argument("--skin-from", default="",
                    help="a body this script built from the same Meshy model (another density): its head skin taken by "
                         "the nearest point of its surface, the approved mask kept on a finer mesh")
    a = ap.parse_args()
    ref = reference(a.ref)
    mg, mb = load(a.meshy)
    Wm = worlds(mg)
    ni = next(i for i, n in enumerate(mg["nodes"]) if "mesh" in n)
    pr = mg["meshes"][mg["nodes"][ni]["mesh"]]["primitives"][0]
    V = acc(mg, mb, pr["attributes"]["POSITION"])
    V = (np.c_[V, np.ones(len(V))] @ Wm[ni].T)[:, :3]
    Nn = acc(mg, mb, pr["attributes"]["NORMAL"]) @ Wm[ni][:3, :3].T
    UV = acc(mg, mb, pr["attributes"]["TEXCOORD_0"])
    Fm = acc(mg, mb, pr["indices"]).reshape(-1, 3)
    W0 = ref["W"]
    jn = {ref["g"]["nodes"][j]["name"]: j for j in ref["joints"]}
    B = landmarks(ref["V"], wrist_x=W0[jn["hand_l"]][0, 3])
    B["wrist_r"] = float(-W0[jn["hand_r"]][0, 3])
    A = landmarks(V, hand_len=B["tip_l"] - B["wrist_l"])
    skel = {nm: W0[j][:3, 3] for nm, j in jn.items()}
    X = warp(V, A, B, ref["V"], skel)
    joints = [ref["g"]["nodes"][j]["name"] for j in ref["joints"]]
    # the hands: past the wrist
    hands = np.abs(X[:, 0]) > B["wrist_l"] - 0.01
    J4, W4, dist = transfer(X, ref, Fm, hands, B)
    # normals of the warped mesh
    Nw = trimesh.Trimesh(X, Fm, process=False).vertex_normals
    global SKIN
    SKIN, skin_info = skin_faces(X, Fm, B, a.crease)
    if a.skin_from:
        SKIN = skin_transfer(a.skin_from, X, Fm, SKIN, skin_info)
    X, Nw, UV, Fm, J4, W4, SKIN = cut_skin(X, Nw, UV, Fm, J4, W4, SKIN, skin_info, B)
    parts = write(a.out, ref, mg, mb, X, Nw, UV, Fm, J4, W4, a.head_share)
    rep = {"meshy": A, "ref": B, "parts": parts, "skin": dict(skin_info, triangles=int(SKIN.sum())), "transfer_dist_mm": {
        "median": float(np.median(dist) * 1000), "p95": float(np.percentile(dist, 95) * 1000),
        "max": float(dist.max() * 1000)}}
    print(json.dumps(rep, indent=1))
    if a.report:
        json.dump(rep, open(a.report, "w"), indent=1)


if __name__ == "__main__":
    main()

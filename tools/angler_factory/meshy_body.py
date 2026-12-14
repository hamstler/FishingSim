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


# ------------------------------------------------------------------ write
def write(out, ref, meshy_g, meshy_blob, X, N, UV, Fm, J4, W4, head_share):
    g0 = ref["g"]
    joints = ref["joints"]
    names = [g0["nodes"][j]["name"] for j in joints]
    head_ids = [names.index(n) for n in ("Head", "neck_01")]
    hw = np.isin(J4, head_ids) * W4
    tri_head = hw.sum(1)[Fm].mean(1) > head_share
    parts = {"Body": Fm[~tri_head], "HeadMeshy": Fm[tri_head]}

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
        ind = add(remap[F].astype("<u4").ravel(), 5125, "SCALAR", 34963)
        meshes.append({"name": nm, "primitives": [{"attributes": attrs, "indices": ind, "material": 0}]})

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
          "nodes": nodes, "meshes": meshes, "skins": [skin], "materials": [mat], "textures": textures,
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
    parts = write(a.out, ref, mg, mb, X, Nw, UV, Fm, J4, W4, a.head_share)
    rep = {"meshy": A, "ref": B, "parts": parts, "transfer_dist_mm": {
        "median": float(np.median(dist) * 1000), "p95": float(np.percentile(dist, 95) * 1000),
        "max": float(dist.max() * 1000)}}
    print(json.dumps(rep, indent=1))
    if a.report:
        json.dump(rep, open(a.report, "w"), indent=1)


if __name__ == "__main__":
    main()

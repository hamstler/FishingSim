"""Project Precision, the angler: the body generator (V0.1, no clothes yet).

    python -I tools/angler_factory/body.py SPEC OUT_DIR [--src MPFB_DATA]

Reads only CC0 data (MakeHuman's base mesh hm08, its macro targets, MPFB's game_engine rig and weights as JSON); no
MPFB or MakeHuman code runs. Steps, all numpy:

1. the base mesh (OBJ, decimetres, +Y up, facing +Z) with every macro target the spec's sliders call for, weighted the
   way MakeHuman's macro modifiers combine them (gender x age x muscle x weight, x race, x height, x proportions);
2. the joints of the game_engine rig from the morphed joint cubes (the mean of each "joint-*" vertex group);
3. scaled uniformly to the spec's stature (sole to the top of the head), the soles on y = 0;
4. every bone swung (no twist) onto the direction of the same bone in the game skeleton's rest (anims_male.glb, a
   T-pose), parents first, the mesh following by linear blend skinning with the rig's weights;
5. written onto the game skeleton itself (the 65 joints, their rest rotations, positions moved to this body; joints
   the rig lacks placed by the skeleton's own offsets), so the game's 23 animations play on it unchanged;
6. measurements (stature, span, segment lengths, symmetry) into OUT_DIR/measure.json.

Output: OUT_DIR/<id>.glb (mesh "Body", skin, material "skin"), <id>.json (sex, pelvis_scale like the villagers').
"""
import argparse
import gzip
import json
import os
import sys

import numpy as np
from scipy.spatial import cKDTree
from scipy.spatial.transform import Rotation

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools", "assets"))
import quaternius as qt  # noqa: E402

DEFAULT_SRC = os.environ.get("ANGLER_SRC", "X:/Gra/angler-factory-src/mpfb2/src/mpfb/data")
RENAME = {"head": "Head", "Root": "root"}
SWINGS = {}


# ------------------------------------------------------------------ the base mesh and targets
def load_obj(path):
    V, VT, faces, fuv = [], [], [], []
    for line in open(path, encoding="utf-8"):
        if line.startswith("v "):
            V.append([float(x) for x in line.split()[1:4]])
        elif line.startswith("vt "):
            VT.append([float(x) for x in line.split()[1:3]])
        elif line.startswith("f "):
            idx = [p.split("/") for p in line.split()[1:]]
            faces.append([int(p[0]) - 1 for p in idx])
            fuv.append([int(p[1]) - 1 if len(p) > 1 and p[1] else -1 for p in idx])
    return np.array(V, np.float64), np.array(VT, np.float64), faces, fuv


def vertex_groups(src):
    g = json.load(open(os.path.join(src, "mesh_metadata", "basemesh_vertex_groups.json")))
    out = {}
    for k, ranges in g.items():
        if isinstance(ranges, list):
            idx = []
            for r in ranges:
                idx.extend(range(r[0], r[1] + 1))
            out[k] = np.array(idx, np.int64)
    return out


_targets = {}


def target(src, rel, n, folder="macrodetails"):
    key = folder + "/" + rel
    if key in _targets:
        return _targets[key]
    path = os.path.join(src, "targets", folder, rel + ".target.gz") if folder else         os.path.join(src, "targets", rel + ".target.gz")
    d = np.zeros((n, 3))
    if os.path.exists(path):
        for line in gzip.open(path, "rt"):
            p = line.split()
            if len(p) == 4:
                d[int(p[0])] = (float(p[1]), float(p[2]), float(p[3]))
    else:
        d = None
    _targets[key] = d
    return d


def blend(value, anchors, labels):
    """Weights of the labels at anchors for a slider value (piecewise linear)."""
    w = {l: 0.0 for l in labels}
    if value <= anchors[0]:
        w[labels[0]] = 1.0
        return w
    for i in range(len(anchors) - 1):
        a, b = anchors[i], anchors[i + 1]
        if value <= b:
            f = (value - a) / (b - a)
            w[labels[i]] += 1 - f
            w[labels[i + 1]] += f
            return w
    w[labels[-1]] = 1.0
    return w


def macro_targets(m):
    """(target path under macrodetails, weight) for the spec's sliders, MakeHuman's macro combinations."""
    gender = blend(m["gender"], [0, 1], ["female", "male"])
    age = blend(m["age"], [0, 0.1875, 0.5, 1], ["baby", "child", "young", "old"])
    muscle = blend(m["muscle"], [0, 0.5, 1], ["minmuscle", "averagemuscle", "maxmuscle"])
    weight = blend(m["weight"], [0, 0.5, 1], ["minweight", "averageweight", "maxweight"])
    h = m.get("height", 0.5)
    height = {"minheight": max(0.0, (0.5 - h) * 2), "maxheight": max(0.0, (h - 0.5) * 2)}
    p = m.get("proportions", 0.5)
    prop = {"uncommonproportions": max(0.0, (0.5 - p) * 2), "idealproportions": max(0.0, (p - 0.5) * 2)}
    race = m.get("race", {"caucasian": 1.0})
    out = []
    for g, wg in gender.items():
        for a, wa in age.items():
            if wg * wa == 0:
                continue
            for r, wr in race.items():
                out.append((f"{r}-{g}-{a}", wg * wa * wr))
            for mu, wm in muscle.items():
                for we, ww in weight.items():
                    base = wg * wa * wm * ww
                    if base == 0:
                        continue
                    out.append((f"universal-{g}-{a}-{mu}-{we}", base))
                    for hk, wh in height.items():
                        if wh:
                            out.append((f"height/{g}-{a}-{mu}-{we}-{hk}", base * wh))
                    for pk, wp in prop.items():
                        if wp:
                            out.append((f"proportions/{g}-{a}-{mu}-{we}-{pk}", base * wp))
    return [(k, w) for k, w in out if w > 1e-6]


# ------------------------------------------------------------------ the game skeleton
def game_skeleton(path):
    g = qt.Gltf(path)
    nodes = g.j["nodes"]
    joints = g.j["skins"][0]["joints"]
    parent = {c: i for i, n in enumerate(nodes) for c in n.get("children", [])}
    world = {}

    def local(i):
        n = nodes[i]
        return (np.array(n.get("translation", [0, 0, 0]), np.float64),
                Rotation.from_quat(n.get("rotation", [0, 0, 0, 1])))

    def world_of(i):
        if i not in world:
            t, q = local(i)
            if i in parent:
                pt, pq = world_of(parent[i])
                world[i] = (pt + pq.apply(t), pq * q)
            else:
                world[i] = (t, q)
        return world[i]

    bones = []
    for i in joints:
        wt, wq = world_of(i)
        bones.append(dict(index=i, name=nodes[i]["name"], parent=parent.get(i), pos=wt, rot=wq, local=local(i)))
    return g, bones


def swing(have, want):
    have = have / np.linalg.norm(have)
    want = want / np.linalg.norm(want)
    axis = np.cross(have, want)
    s, c = np.linalg.norm(axis), float(np.dot(have, want))
    if s < 1e-9:
        if c > 0:
            return Rotation.identity()
        perp = np.cross(have, [1, 0, 0] if abs(have[0]) < 0.9 else [0, 1, 0])
        return Rotation.from_rotvec(perp / np.linalg.norm(perp) * np.pi)
    return Rotation.from_rotvec(axis / s * np.arctan2(s, c))


def rigid(rot, centre, after=None):
    """4x4: rotate about centre (then the parent's transform before it, if given)."""
    m = np.eye(4)
    m[:3, :3] = rot.as_matrix()
    m[:3, 3] = centre - rot.apply(centre)
    return m if after is None else m @ after


# ------------------------------------------------------------------ build
def make_body(spec, src):
    """The morphed, scaled, rigged body as a context dict (all base-mesh vertices incl. helpers, metres)."""
    V0, VT, faces, fuv = load_obj(os.path.join(src, "3dobjs", "base.obj"))
    groups = vertex_groups(src)
    n = len(V0)
    V = V0.copy()
    used = []
    for rel, w in macro_targets(spec["macros"]):
        d = target(src, rel, n)
        if d is None:
            raise SystemExit(f"missing target {rel}")
        V += w * d
        used.append([rel, round(w, 4)])
    # MakeHuman's detail targets (CC0, e.g. "eyes/l-eye-bag-incr": the face's forms), after the macros as MakeHuman
    # applies them; keys are paths under targets/, values the slider weights; "status" and "*_status" skipped
    for rel, w in spec.get("detail_targets", {}).items():
        if rel.endswith("status"):
            continue
        d = target(src, rel, n, folder="")
        if d is None:
            raise SystemExit(f"missing target {rel}")
        V += float(w) * d
        used.append([rel, round(float(w), 4)])
    body_idx = groups["body"]
    nbody = int(body_idx.max()) + 1

    # joints from the cubes, then the stature
    rig = json.load(open(os.path.join(src, "rigs", "standard", "rig.game_engine.json")))
    wjs = json.load(open(os.path.join(src, "rigs", "standard", "weights.game_engine.json")))["weights"]

    def point(p):
        if p["strategy"] == "CUBE":
            return V[groups[p["cube_name"]]].mean(0)
        return V[np.array(p["vertex_indices"])].mean(0)
    heads = {k: point(b["head"]) for k, b in rig.items()}
    tails = {k: point(b["tail"]) for k, b in rig.items()}
    Vb = V[:nbody]
    low, top = Vb[:, 1].min(), Vb[:, 1].max()
    scale = spec["stature"]["value"] / (top - low)
    shift = np.array([0.0, -low, 0.0])

    def to_m(p):
        return (p + shift) * scale
    V = to_m(V)
    heads = {k: to_m(v) for k, v in heads.items()}
    tails = {k: to_m(v) for k, v in tails.items()}
    rest_V = V.copy()

    # weights (all bones, normalised) of the body's vertices
    names = list(rig)
    bidx = {k: i for i, k in enumerate(names)}
    W = np.zeros((nbody, len(names)))
    for b, lst in wjs.items():
        if b not in bidx:
            continue
        for vi, w in lst:
            if vi < nbody:
                W[vi, bidx[b]] += w
    s = W.sum(1)
    unweighted = int((s <= 0).sum())
    W[s > 0] /= s[s > 0, None]
    W = smooth_weights(W, faces, nbody, spec.get("weights", {}), names)
    if spec.get("hands"):
        HANDS.clear()
        HANDS.update(resize_hands(V, nbody, W, names, rig, heads, tails, spec["hands"]))
        rest_V = V.copy()

    # swing onto the game skeleton's T-pose, parents first
    skel_glb, bones = game_skeleton(spec_path_skeleton(spec))
    tgt = {b["name"]: b for b in bones}
    order, seen = [], set()

    def visit(k):
        if k in seen:
            return
        p = rig[k].get("parent")
        if p:
            visit(p)
        seen.add(k)
        order.append(k)
    for k in names:
        visit(k)
    swung = spec.get("swing", {}).get("bones", [""])
    G = {}
    for k in order:
        p = rig[k].get("parent")
        P = G[p] if p else np.eye(4)
        h = (P @ np.append(heads[k], 1))[:3]
        t = (P @ np.append(tails[k], 1))[:3]
        name = RENAME.get(k, k)
        if name == "root" or name not in tgt or not name.startswith(tuple(swung)):
            G[k] = P            # the torso keeps its modelled shape (see the spec's "swing")
            continue
        # aim: from the joint to its chain child's joint in both skeletons (the bones' own axes differ: MPFB's pelvis
        # points along the spine, the game's elsewhere, and swinging by axes bent the waist 37 degrees and back);
        # a bone without a child: its tail against the game's leaf joint, or its +Y axis
        c = chain_child(k, rig)
        cn = RENAME.get(c, c) if c else None
        if c and cn in tgt:
            have = (P @ np.append(heads[c], 1))[:3] - h
            want = tgt[cn]["pos"] - tgt[name]["pos"]
        else:
            have = t - h
            leaf = [b for b in bones if b["parent"] == tgt[name]["index"] and b["name"].endswith("leaf")]
            want = (leaf[0]["pos"] - tgt[name]["pos"]) if leaf else tgt[name]["rot"].apply([0.0, 1.0, 0.0])
        if spec.get("swing", {}).get("aim", "joints") == "axes":
            have, want = t - h, tgt[name]["rot"].apply([0.0, 1.0, 0.0])
        sw = swing(have, want)
        SWINGS[name] = round(float(np.degrees(sw.magnitude())), 2)
        G[k] = rigid(sw, h, P)
    M = np.stack([G[k] for k in names])                        # (bones, 4, 4)
    Vh = np.c_[V[:nbody], np.ones(nbody)]
    posed = np.einsum("vb,bij,vj->vi", W, M, Vh)[:, :3]
    pos = {RENAME.get(k, k): (G[rig[k]["parent"]] if rig[k].get("parent") else np.eye(4)) @ np.append(heads[k], 1)
           for k in names}
    pos = {k: v[:3] for k, v in pos.items()}

    # the game skeleton moved to these joints
    height_scale = pos["Head"][1] / tgt["Head"]["pos"][1]
    jpos = {}
    for b in bones:          # parents come first in the skin's joint list
        if b["name"] in pos and b["name"] != "root":
            jpos[b["name"]] = pos[b["name"]]
        else:
            par = skel_glb.j["nodes"][b["parent"]]["name"] if b["parent"] is not None else None
            if par in jpos:
                jpos[b["name"]] = jpos[par] + (b["pos"] - tgt[par]["pos"]) * height_scale
            else:
                jpos[b["name"]] = b["pos"] * np.array([1.0, 0.0, 1.0])

    # bind: the T-pose (the mesh swung there) or the modelled pose (the mesh as MakeHuman shapes it, each joint's
    # bind matrix carried back by its swing, so an animation deforms the modelled surface once, not via the T-pose)
    bind_modelled = spec.get("bind", {}).get("pose", "modelled") == "modelled"
    Gname = {}
    for b in bones:
        mh = {v: k for k, v in RENAME.items()}.get(b["name"], b["name"])
        if mh in G and b["name"] != "root":
            Gname[b["name"]] = G[mh]
        else:
            par = skel_glb.j["nodes"][b["parent"]]["name"] if b["parent"] is not None else None
            Gname[b["name"]] = Gname.get(par, np.eye(4))
    jnames = [b["name"] for b in bones]
    jindex = {k: i for i, k in enumerate(jnames)}
    ctx = dict(spec=spec, src=src, V=V, VT=VT, faces=faces, fuv=fuv, groups=groups, nbody=nbody, W=W, names=names,
               bones=bones, skel_glb=skel_glb, tgt=tgt, G=G, Gname=Gname if bind_modelled else None, jpos=jpos,
               posed=posed, bind_modelled=bind_modelled, col=np.array([jindex[RENAME.get(k, k)] for k in names]),
               used=used, unweighted=unweighted, scale=scale, rest_V=rest_V)
    return ctx


def bind_joints(ctx):
    """Every joint's place in the mesh's own space (the bind pose: the inverse of write_glb's inverse bind matrix)."""
    out = {}
    for b in ctx["bones"]:
        m = np.eye(4)
        m[:3, :3] = b["rot"].as_matrix()
        m[:3, 3] = ctx["jpos"][b["name"]]
        inv = np.linalg.inv(m)
        if ctx["Gname"] is not None:
            inv = inv @ ctx["Gname"][b["name"]]
        out[b["name"]] = np.linalg.inv(inv)[:3, 3]
    return out


HAND_FINGERS = ("thumb", "index", "middle", "ring", "pinky")
HANDS = {}


def _nearest_on_chain(X, pts):
    """Nearest point on a polyline (k, 3) for each X (n, 3): the point and the segment's unit direction."""
    best = np.full(len(X), np.inf)
    Q = np.zeros_like(X)
    Dn = np.zeros_like(X)
    for a, b in zip(pts[:-1], pts[1:]):
        ab = b - a
        L2 = max(float(ab @ ab), 1e-12)
        t = np.clip((X - a) @ ab / L2, 0.0, 1.0)
        q = a + t[:, None] * ab
        d = np.linalg.norm(X - q, axis=1)
        m = d < best
        best[m], Q[m], Dn[m] = d[m], q[m], ab / np.sqrt(L2)
    return Q, Dn


def resize_hands(V, nbody, W, names, rig, heads, tails, opt):
    """Make the hands smaller in place (V: all vertices in metres; heads/tails: joints, changed in place).

    scale: the whole hand about the wrist joint (lengths of the palm and the fingers, the palm's width and depth, the
    nails and the knuckles alike), blended by the vertex's weight on the hand and finger bones, so the wrist, where
    the forearm's weight takes over, does not move. finger_across / finger_depth: on top of that, each finger is made
    thinner about its own bones (across the palm / through it), blended by its weight on that finger. The skeleton
    keeps its bones, names and hierarchy; the hand's joints are moved with the same scale (bones only shorter)."""
    s = float(opt.get("scale", 1.0))
    ta, td = float(opt.get("finger_across", 1.0)), float(opt.get("finger_depth", 1.0))
    col = {k: i for i, k in enumerate(names)}
    rep = {}
    for side in ("l", "r"):
        sx = "_" + side
        wrist = heads["hand" + sx].copy()
        hand_bones = [k for k in names if k.endswith(sx) and (k.startswith("hand") or k.startswith(HAND_FINGERS))]
        h = W[:, [col[k] for k in hand_bones]].sum(1)
        P = V[:nbody]
        # the frame across the palm, from the knuckles (before scaling: directions do not change)
        A = heads["pinky_01" + sx] - heads["index_01" + sx]
        Lh = heads["middle_01" + sx] - wrist
        Lh /= np.linalg.norm(Lh)
        A -= (A @ Lh) * Lh
        A /= np.linalg.norm(A)
        # 1. the whole hand about the wrist
        f = 1.0 - h * (1.0 - s)
        P[:] = wrist + (P - wrist) * f[:, None]
        for k in hand_bones:
            if k != "hand" + sx:
                heads[k] = wrist + (heads[k] - wrist) * s
            tails[k] = wrist + (tails[k] - wrist) * s
        # 2. each finger thinner about its bones
        moved = 0.0
        for fn in HAND_FINGERS:
            chain = [k for k in (f"{fn}_01{sx}", f"{fn}_02{sx}", f"{fn}_03{sx}") if k in col]
            if not chain:
                continue
            wf = W[:, [col[k] for k in chain]].sum(1)
            sel = np.where(wf > 1e-3)[0]
            pts = np.array([heads[k] for k in chain] + [tails[chain[-1]]])
            X = P[sel]
            Q, Dn = _nearest_on_chain(X, pts)
            r = X - Q
            r -= (r * Dn).sum(1)[:, None] * Dn
            a2 = A - (Dn @ A)[:, None] * Dn
            a2 /= np.maximum(np.linalg.norm(a2, axis=1, keepdims=True), 1e-9)
            d2 = np.cross(Dn, a2)
            if fn == "thumb":           # the thumb lies turned against the palm: evenly round it
                ka = kd = 0.5 * (ta + td)
            else:
                ka, kd = ta, td
            ra, rd = (r * a2).sum(1), (r * d2).sum(1)
            w = wf[sel]
            new = X - r + a2 * (ra * (1 - w * (1 - ka)))[:, None] + d2 * (rd * (1 - w * (1 - kd)))[:, None] +                 (r - a2 * ra[:, None] - d2 * rd[:, None])
            moved = max(moved, float(np.linalg.norm(new - X, axis=1).max()))
            P[sel] = new
        rep[side] = {"vertices_scaled": int((h > 1e-3).sum()), "finger_thinning_max_mm": round(moved * 1000, 2)}
    rep.update(scale=s, finger_across=ta, finger_depth=td)
    return rep


def build(spec, out_dir, src):
    """The body alone (V0.1): Body mesh, material skin."""
    os.makedirs(out_dir, exist_ok=True)
    ctx = make_body(spec, src)
    V, nbody = ctx["V"], ctx["nbody"]
    P3 = V[:nbody] if ctx["bind_modelled"] else ctx["posed"]
    keep = [i for i, f in enumerate(ctx["faces"]) if max(f) < nbody]
    body = skinned_mesh(ctx, keep, P3, ctx["W"], "Body", 0)
    write_glb(os.path.join(out_dir, spec["id"] + ".glb"), spec, ctx, [body], [SKIN_MATERIAL])
    tgt, jpos = ctx["tgt"], ctx["jpos"]
    info = {"id": spec["id"], "sex": "M", "generator": spec["generator"], "generator_version": spec["generator_version"],
            "pelvis_scale": round(float(jpos["pelvis"][1] / tgt["pelvis"]["pos"][1]), 4),
            "hair": [], "materials": {"skin": {"roughness_value": 0.55}}}
    json.dump(info, open(os.path.join(out_dir, spec["id"] + ".json"), "w"), indent=1)

    meas = measure(spec, ctx["rest_V"][:nbody], ctx["posed"], jpos, ctx["W"], ctx["names"])
    meas.update(dict(vertices=body["vertices"], triangles=int(len(body["T"])), body_vertices=nbody,
                     unweighted=ctx["unweighted"], dropped_weight_max=body["dropped"], targets=ctx["used"],
                     scale_dm_to_m=round(float(ctx["scale"]), 6), pelvis_scale=info["pelvis_scale"]))
    json.dump(meas, open(os.path.join(out_dir, "measure.json"), "w"), indent=1)
    return meas


SKIN_MATERIAL = {"name": "skin", "pbrMetallicRoughness": {"baseColorFactor": [0.8, 0.62, 0.52, 1],
                                                          "metallicFactor": 0, "roughnessFactor": 0.55}}


def skinned_mesh(ctx, keep, P, W, name, material, faces=None, fuv=None, VT=None, VT1=None):
    """Faces (indices into P/W, quads or triangles) split at UV seams into a skinned triangle mesh: smooth normals over
    the welded surface, the four strongest joints per vertex. VT1: a second UV set over the same UV vertices (OBJ
    convention like VT), written as TEXCOORD_1."""
    faces = ctx["faces"] if faces is None else faces
    fuv = ctx["fuv"] if fuv is None else fuv
    VT = ctx["VT"] if VT is None else VT
    pairs, tri = {}, []
    for i in keep:
        f, u = faces[i], fuv[i]
        ids = []
        for v, t in zip(f, u):
            key = (v, t)
            if key not in pairs:
                pairs[key] = len(pairs)
            ids.append(pairs[key])
        for a in range(1, len(ids) - 1):
            tri.append((ids[0], ids[a], ids[a + 1]))
    vmap = np.array([k[0] for k in pairs], np.int64)
    tmap = np.array([k[1] for k in pairs], np.int64)
    T = np.array(tri, np.uint32)
    Nw = np.zeros((len(P), 3))
    fn = np.cross(P[vmap[T[:, 1]]] - P[vmap[T[:, 0]]], P[vmap[T[:, 2]]] - P[vmap[T[:, 0]]])
    for c in range(3):
        np.add.at(Nw, vmap[T[:, c]], fn)
    Nw /= np.maximum(np.linalg.norm(Nw, axis=1), 1e-12)[:, None]
    top4 = np.argsort(-W, axis=1)[:, :4]
    w4 = np.take_along_axis(W, top4, 1)
    dropped = float((1 - w4.sum(1)).max())
    w4 /= np.maximum(w4.sum(1), 1e-12)[:, None]
    J = ctx["col"][top4]
    out = dict(name=name, material=material, vmap=vmap, vertices=int(len(vmap)), dropped=round(dropped, 4),
               P=P[vmap].astype(np.float32), N=Nw[vmap].astype(np.float32),
               UV=np.c_[VT[tmap, 0], 1 - VT[tmap, 1]].astype(np.float32), T=T,
               J=J[vmap].astype(np.uint16), W=w4[vmap].astype(np.float32))
    if VT1 is not None:
        VT1 = np.asarray(VT1)
        out["UV1"] = np.c_[VT1[tmap, 0], 1 - VT1[tmap, 1]].astype(np.float32)
    return out


def chain_child(k, rig):
    """The child that continues a bone's chain: the middle one (spine before the thighs, neck before the clavicles,
    the middle finger of a hand)."""
    kids = [c for c, b in rig.items() if b.get("parent") == k]
    if not kids:
        return None
    for pref in ("spine", "neck", "head", "middle_01", "upperarm", "lowerarm", "hand", "calf", "foot", "ball"):
        for c in kids:
            if c.startswith(pref):
                return c
    central = [c for c in kids if not c.endswith(("_l", "_r"))]
    return (central or kids)[0] if len(kids) == 1 or central else None


def smooth_weights(W, faces, nbody, opt, names):
    """Laplacian smoothing of the skin weights over the body's edges (spec "weights": iterations, factor, bones):
    only vertices that carry some weight of the listed bones move, so the blend regions of those joints widen and
    the triangles across them share the bend instead of a few folding."""
    it = int(opt.get("iterations", 0))
    if it <= 0:
        return W
    a = float(opt.get("factor", 0.5))
    rows, cols = [], []
    for f in faces:
        if max(f) >= nbody:
            continue
        for i in range(len(f)):
            rows += [f[i], f[(i + 1) % len(f)]]
            cols += [f[(i + 1) % len(f)], f[i]]
    from scipy.sparse import csr_matrix
    A = csr_matrix((np.ones(len(rows)), (rows, cols)), shape=(nbody, nbody))
    A.data[:] = 1.0
    deg = np.asarray(A.sum(1)).ravel()
    cols_b = [names.index(b) for b in opt.get("bones", names) if b in names]
    mask = W[:, cols_b].sum(1) > 0.0
    for _ in range(it):
        avg = (A @ W) / np.maximum(deg, 1)[:, None]
        W = np.where(mask[:, None], (1 - a) * W + a * avg, W)
        W /= np.maximum(W.sum(1, keepdims=True), 1e-12)
    return W


def spec_path_skeleton(spec):
    rel = spec["source"]["skeleton"].split()[0]
    return os.path.join(ROOT, rel)


def write_glb(path, spec, ctx, meshes, materials, images=None):
    """The game skeleton (moved to this body's joints) with skinned meshes. images: list of (png/webp bytes, mime);
    a material refers to them by texture index (one texture per image)."""
    bones, skel_glb, jpos, Gbind = ctx["bones"], ctx["skel_glb"], ctx["jpos"], ctx["Gname"]
    w = qt.Writer()
    nodes, index = [], {}
    for b in bones:
        index[b["index"]] = len(nodes)
        nodes.append({"name": b["name"]})
    tgt = {b["name"]: b for b in bones}
    for b in bones:
        nd = nodes[index[b["index"]]]
        q = b["local"][1].as_quat()
        nd["rotation"] = [float(x) for x in q]
        if b["parent"] is not None and b["parent"] in index:
            pname = skel_glb.j["nodes"][b["parent"]]["name"]
            rel = jpos[b["name"]] - jpos[pname]
            nd["translation"] = [float(x) for x in tgt[pname]["rot"].inv().apply(rel)]
            nodes[index[b["parent"]]].setdefault("children", []).append(index[b["index"]])
        else:
            nd["translation"] = [float(x) for x in jpos[b["name"]]]
    ibm = []
    for b in bones:
        m = np.eye(4)
        m[:3, :3] = b["rot"].as_matrix()
        m[:3, 3] = jpos[b["name"]]
        inv = np.linalg.inv(m)
        if Gbind is not None:
            inv = inv @ Gbind[b["name"]]       # the joint in the modelled pose = swing^-1 x its T-pose frame
        ibm.append(inv.T.reshape(-1))
    joints = [index[b["index"]] for b in bones]
    skin = {"joints": joints, "inverseBindMatrices": w.add(np.array(ibm, np.float32), "MAT4", 5126),
            "skeleton": joints[0]}
    gl_meshes, mesh_nodes = [], []
    for k, m in enumerate(meshes):
        attrs = {"POSITION": w.add(m["P"], "VEC3", 5126, 34962, minmax=True),
                 "NORMAL": w.add(m["N"], "VEC3", 5126, 34962),
                 "TEXCOORD_0": w.add(m["UV"], "VEC2", 5126, 34962),
                 "JOINTS_0": w.add(m["J"], "VEC4", 5123, 34962),
                 "WEIGHTS_0": w.add(m["W"], "VEC4", 5126, 34962)}
        if "UV1" in m:
            attrs["TEXCOORD_1"] = w.add(m["UV1"], "VEC2", 5126, 34962)
        prim = {"attributes": attrs, "indices": w.add(m["T"].reshape(-1), "SCALAR", 5125, 34963),
                "material": m["material"]}
        gl_meshes.append({"name": m["name"], "primitives": [prim]})
        mesh_nodes.append(len(nodes))
        nodes.append({"name": m["name"], "mesh": k, "skin": 0})
    roots = [index[b["index"]] for b in bones if b["parent"] is None or b["parent"] not in index]
    # an identity "Armature" over the skeleton and the meshes, as in the villagers' files (rig_qa compares parents)
    nodes.append({"name": "Armature", "children": roots + mesh_nodes})
    gltf = {"asset": {"version": "2.0", "generator": "angler_factory/body.py " + spec["generator_version"]},
            "scene": 0, "scenes": [{"nodes": [len(nodes) - 1]}], "nodes": nodes,
            "meshes": gl_meshes, "skins": [skin], "materials": materials}
    used = sorted({e for m in materials for e in m.get("extensions", {})})
    if used:
        gltf["extensionsUsed"] = used
    if images:
        gl_images = []
        for data, mime in images:
            while len(w.bin) % 4:
                w.bin.append(0)
            w.views.append({"buffer": 0, "byteOffset": len(w.bin), "byteLength": len(data)})
            w.bin.extend(data)
            gl_images.append({"bufferView": len(w.views) - 1, "mimeType": mime})
        gltf["images"] = gl_images
        gltf["samplers"] = [{"magFilter": 9729, "minFilter": 9987, "wrapS": 10497, "wrapT": 10497}]
        gltf["textures"] = [{"sampler": 0, "source": i} for i in range(len(gl_images))]
    w.save(path, gltf)
    imp = path + ".import"
    if os.path.exists(imp):
        os.remove(imp)          # quaternius.keep writes a Godot .import; this project is Unity now


def measure(spec, rest, posed, jpos, W, names):
    def d(a, b):
        return round(float(np.linalg.norm(jpos[a] - jpos[b])), 4)

    def dominant(*bones):
        cols = [names.index(b) for b in bones if b in names]
        return W[:, cols].sum(1) > 0.5
    foot = dominant("foot_l", "ball_l")
    m = {
        "stature_m": round(float(rest[:, 1].max() - rest[:, 1].min()), 4),
        "stature_target_m": spec["stature"]["value"],
        "stature_tpose_m": round(float(posed[:, 1].max() - posed[:, 1].min()), 4),
        "arm_span_tpose_m": round(float(posed[:, 0].max() - posed[:, 0].min()), 4),
        "shoulder_joint_centres_m": d("upperarm_l", "upperarm_r"),
        "hip_joint_centres_m": d("thigh_l", "thigh_r"),
        "upper_arm_m": d("upperarm_l", "lowerarm_l"),
        "forearm_m": d("lowerarm_l", "hand_l"),
        "thigh_m": d("thigh_l", "calf_l"),
        "shank_m": d("calf_l", "foot_l"),
        "foot_length_m": round(float(np.ptp(rest[foot, 2])), 4),
        "head_joint_height_m": round(float(jpos["Head"][1]), 4),
    }
    m["arm_span_to_stature"] = round(m["arm_span_tpose_m"] / m["stature_m"], 4)
    # left-right symmetry of the modelled body: each vertex against the mirror of the nearest one
    mir = rest * np.array([-1.0, 1.0, 1.0])
    dist, _ = cKDTree(rest).query(mir)
    m["symmetry_max_mm"] = round(float(dist.max() * 1000), 3)
    m["symmetry_p99_mm"] = round(float(np.percentile(dist, 99) * 1000), 3)
    lim = spec["qa"]
    m["checks"] = {
        "stature": abs(m["stature_m"] - spec["stature"]["value"]) <= spec["stature"]["tolerance"],
        "symmetry": m["symmetry_max_mm"] <= lim["symmetry_mm"],
        "arm_span": lim["arm_span_to_stature"][0] <= m["arm_span_to_stature"] <= lim["arm_span_to_stature"][1],
    }
    return m


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("spec")
    ap.add_argument("out")
    ap.add_argument("--src", default=DEFAULT_SRC)
    a = ap.parse_args()
    spec = json.load(open(a.spec, encoding="utf-8"))
    m = build(spec, a.out, a.src)
    print(json.dumps({k: v for k, v in m.items() if k != "targets"}, indent=1))
    print("[body] targets:", len(m["targets"]))


if __name__ == "__main__":
    main()

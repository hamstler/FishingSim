"""Project Precision, the angler: the body's QA in every animation of the game (V0.1).

    python -I tools/angler_factory/qa.py MODEL.glb [--frames 12] [--fit-pelvis] [--out DIR]

Plays all of anims_male.glb's animations (each at FRAMES evenly spaced times, the pelvis scaled by the json's
pelvis_scale as the game's PelvisFit does) on the body with numpy skinning (tools/assets/rig_qa.py's Model) and
measures, per pose:

  stretch   triangles with an edge over 1.8x or under 0.45x its rest length and changed by more than 5 mm
  thrown    vertices more than 0.6 m from every joint
  contact   "pure" vertices (>= 0.9 of their weight in one part) of one part inside another part's surface:
            arms in the torso, arm in arm, leg in leg, arms in the legs; depth in mm along the other surface's normal,
            counted within 5 cm of it
  ground    the lowest vertex of the standing animations (sole height, mm)

--fit-pelvis first sets the json's pelvis_scale so that the soles of Idle_Loop rest on the ground (the scale moves the
whole figure's height through the pelvis's animated translation) and writes it back.
Limits ((W), the factory's own): stretch share <= 0.5 % in every pose, thrown 0, standing soles within -5..+15 mm.
Contact depths are reported, not gated: the shared animations were made for other proportions.
Writes DIR/qa.json and DIR/qa.md.
"""
import argparse
import json
import os
import sys

import numpy as np
from scipy.spatial import cKDTree

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "assets"))
import rig_qa as rq  # noqa: E402

PARTS = {
    "torso": ["pelvis", "spine_01", "spine_02", "spine_03", "neck_01", "Head", "clavicle_l", "clavicle_r"],
    "arm_l": ["upperarm_l", "lowerarm_l", "hand_l"], "arm_r": ["upperarm_r", "lowerarm_r", "hand_r"],
    "leg_l": ["thigh_l", "calf_l", "foot_l", "ball_l"], "leg_r": ["thigh_r", "calf_r", "foot_r", "ball_r"],
}
PAIRS = [("arm_l", "torso"), ("arm_r", "torso"), ("arm_l", "arm_r"), ("leg_l", "leg_r"),
         ("arm_l", "leg_l"), ("arm_r", "leg_r")]
STANDING = ("Idle_Loop", "Idle_Talking_Loop", "Idle_Torch_Loop", "Idle_Lantern_Loop", "Idle_No_Loop",
            "Idle_FoldArms_Loop", "Interact", "Consume", "Yes", "Walk_Loop", "TreeChopping_Loop", "Farm_Watering")
STRETCH, SHRINK, MOVED = 1.8, 0.45, 0.005
LIMITS = {"stretch_share": 0.005, "thrown": 0, "ground_mm": [-5.0, 20.0], "vs_reference_mm": 15.0}


def part_of(model, mesh):
    """Each vertex's part (index into PARTS) when >= 0.9 of its weight is there, else -1."""
    names = model.names
    keys = list(PARTS)
    share = np.zeros((len(mesh["P"]), len(keys)))
    W = mesh["W"] / np.maximum(mesh["W"].sum(1, keepdims=True), 1e-9)
    for k, key in enumerate(keys):
        bones = PARTS[key]
        hit = np.zeros_like(W, dtype=bool)
        for c in range(4):
            jn = np.array([names[j] for j in mesh["J"][:, c]])
            hit[:, c] = np.isin(jn, bones)
        share[:, k] = (W * hit).sum(1)
    part = np.full(len(W), -1)
    best = share.argmax(1)
    ok = share.max(1) >= 0.9
    part[ok] = best[ok]
    return part, keys


def finger_aware(model, mesh, part, keys):
    """Fingers count as their hand's arm."""
    names = model.names
    W = mesh["W"] / np.maximum(mesh["W"].sum(1, keepdims=True), 1e-9)
    for side in "lr":
        k = keys.index("arm_" + side)
        fingers = [i for i, n in enumerate(names) if n.endswith("_" + side) and n.split("_")[0] in
                   ("thumb", "index", "middle", "ring", "pinky", "hand", "lowerarm", "upperarm")]
        s = sum(W[:, c] * np.isin(mesh["J"][:, c], fingers) for c in range(4))
        part[s >= 0.9] = k
    return part


def contacts(P, N, part, keys):
    out = {}
    trees = {}
    for a, b in PAIRS:
        ia, ib = np.where(part == keys.index(a))[0], np.where(part == keys.index(b))[0]
        if len(ia) == 0 or len(ib) == 0:
            continue
        if b not in trees:
            trees[b] = cKDTree(P[ib])
        d, j = trees[b].query(P[ia])
        q = ib[j]
        depth = -np.einsum("ij,ij->i", P[ia] - P[q], N[q])
        inside = (depth > 0) & (d < 0.05)
        dd = depth[inside]
        out[f"{a}>{b}"] = dict(max_mm=round(float(dd.max() * 1000), 1) if len(dd) else 0.0,
                               over5mm=int((dd > 0.005).sum()), over20mm=int((dd > 0.02).sum()))
    return out


SKIP_MESHES = ("Brows", "Eyes", "Lashes", "Hair", "Head_Hood", "Teeth", "Tongue")


def merged_mesh(model):
    """The skinned surfaces that make the figure (a villager: skin, outfit and shoes), joined into one."""
    ms = [m for m in model.meshes if not m["name"].startswith(SKIP_MESHES)]
    # a game file holds its coarser levels too (Body_LOD1, ...): QA_LOD=n checks level n (a part without it keeps its
    # full mesh), else the full meshes alone
    lod = int(os.environ.get("QA_LOD", "0") or 0)
    names = {m["name"] for m in ms}
    ms = [m for m in ms if "_LOD" not in m["name"]]
    if lod:
        ms = [next((n for n in model.meshes if n["name"] == f"{m['name']}_LOD{lod}"), m)
              if f"{m['name']}_LOD{lod}" in names else m for m in ms]
    out = {k: np.concatenate([m[k] for m in ms]) for k in ("P", "N", "J", "W")}
    off = np.cumsum([0] + [len(m["P"]) for m in ms])
    out["I"] = np.concatenate([m["I"] + o for m, o in zip(ms, off)])
    out["name"] = "+".join(m["name"] for m in ms)
    return out


def evaluate(path, frames, fit, write_back, anims_path=None):
    """Every animation of anims_<sex>.glb (or of the glb at anims_path: the factory's fishing clips, made for this
    very skeleton, so no pelvis scale) at FRAMES times on the model: stretch, thrown, contacts, soles."""
    model = rq.Model(path)
    anims = rq.Animations(model.info.get("sex", "M"), anims_path)
    mesh = merged_mesh(model)
    part, keys = part_of(model, mesh)
    part = finger_aware(model, mesh, part, keys)
    bind_mats, _ = model.skin_matrices(model.bind_local())
    B, _ = model.posed(bind_mats, mesh)
    I = mesh["I"]
    e_bind = np.stack([np.linalg.norm(B[I[:, a]] - B[I[:, b]], axis=1) for a, b in ((0, 1), (1, 2), (2, 0))], 1)
    pelvis = float(model.info.get("pelvis_scale", 1.0)) if not anims_path else 1.0

    def volume(P):
        # an open surface (eye sockets, a villager's separate clothes): about its own centre, so moving the figure
        # does not change it
        P = P - P.mean(0)
        return float(np.einsum("ij,ij->i", P[I[:, 0]], np.cross(P[I[:, 1]], P[I[:, 2]])).sum() / 6.0)
    v_bind = volume(B)

    # rig_qa scales the pelvis translation's y, but these files' root turns Z up: scale the axis that is world-up in
    # the pelvis's parent instead (what a pelvis fit in the game has to do in world terms)
    pi = model.joints[model.names.index("pelvis")]
    par_world = model.world(model.rest_local)[model.parent[pi]]
    up_local = np.linalg.inv(par_world[:3, :3]) @ np.array([0.0, 1.0, 0.0])
    up_local /= np.linalg.norm(up_local)

    def pose(name, f, ps):
        local = anims.sample(model, name, f, 1.0)
        t = local[pi][:3, 3]
        local[pi][:3, 3] = t + (ps - 1.0) * np.dot(t, up_local) * up_local
        mats, world = model.skin_matrices(local)
        P, N = model.posed(mats, mesh)
        return P, N, world

    fitted = None
    if fit and not anims_path:
        # the lowest sole over Idle_Loop's frames is linear in the pelvis scale (slope = the pelvis's animated height)
        lows = [pose("Idle_Loop", f, pelvis)[0][:, 1].min() for f in np.linspace(0, 1, frames, endpoint=False)]
        a = anims.by_name["Idle_Loop"]
        ty = None
        for c in a["channels"]:
            if anims.g.j["nodes"][c["target"]["node"]]["name"] == "pelvis" and c["target"]["path"] == "translation":
                ty = float((anims.g.read(a["samplers"][c["sampler"]]["output"]) @ up_local).mean())
        if ty:
            fitted = round(pelvis - float(np.mean(lows)) / ty, 4)
            if write_back:
                info_path = path[:-4] + ".json"
                info = json.load(open(info_path))
                info["pelvis_scale_from_joints"] = info.get("pelvis_scale_from_joints", pelvis)
                info["pelvis_scale"] = fitted
                json.dump(info, open(info_path, "w"), indent=1)
            pelvis = fitted
    res = {"model": path, "mesh": mesh["name"], "vertices": int(len(mesh["P"])), "triangles": int(len(I)),
           "pelvis_scale": pelvis, "pelvis_fitted": fitted,
           "parts_pure_vertices": {k: int((part == i).sum()) for i, k in enumerate(keys)}, "animations": {}}
    for name in anims.by_name:
        rows = []
        for f in np.linspace(0, 1, frames, endpoint=False):
            P, N, world = pose(name, f, pelvis)
            e = np.stack([np.linalg.norm(P[I[:, a]] - P[I[:, b]], axis=1) for a, b in ((0, 1), (1, 2), (2, 0))], 1)
            r = e / np.maximum(e_bind, 1e-6)
            bad = (((r > STRETCH) | (r < SHRINK)) & (np.abs(e - e_bind) > MOVED)).any(1)
            where = {}
            if bad.any():
                dom = mesh["J"][I[bad, 0], np.argmax(mesh["W"][I[bad, 0]], 1)]
                for j in dom:
                    where[model.names[j]] = where.get(model.names[j], 0) + 1
            jp = np.array([world[ni][:3, 3] for ni in model.joints])
            far, _ = cKDTree(jp).query(P)
            rows.append(dict(t=round(float(f), 3), stretch_share=round(float(bad.mean()), 5), stretch_at=where,
                             volume_change=round(volume(P) / v_bind - 1.0, 4),
                             thrown=int((far > 0.6).sum()), low_mm=round(float(P[:, 1].min() * 1000), 1),
                             contacts=contacts(P, N, part, keys)))
        res["animations"][name] = rows
    return res


def summary(rows):
    return dict(stretch=max(r["stretch_share"] for r in rows), thrown=max(r["thrown"] for r in rows),
                low_min=min(r["low_mm"] for r in rows), low_max=max(r["low_mm"] for r in rows),
                contact=max((max((c["max_mm"] for c in r["contacts"].values()), default=0.0) for r in rows)))


def run(path, frames, fit, out_dir, reference, anims_path=None):
    me = evaluate(path, frames, fit, True, anims_path)
    ref = evaluate(reference, frames, True, False) if reference and not anims_path else None
    standing = set(me["animations"]) if anims_path else set(STANDING)   # the fishing clips all stand
    report = {"model": me, "reference": ref, "limits": LIMITS}
    rows, fails = [], {"stretch": [], "thrown": [], "ground": [], "ground_vs_reference": []}
    contact_worst = {}
    for name, r in me["animations"].items():
        s = summary(r)
        rs = summary(ref["animations"][name]) if ref else None
        if s["stretch"] > max(LIMITS["stretch_share"], rs["stretch"] if rs else 0):
            fails["stretch"].append(name)
        if s["thrown"] > LIMITS["thrown"]:
            fails["thrown"].append(name)
        if name in standing and not (LIMITS["ground_mm"][0] <= s["low_min"] and s["low_max"] <= LIMITS["ground_mm"][1]):
            fails["ground"].append(name)
        if rs and (abs(s["low_min"] - rs["low_min"]) > LIMITS["vs_reference_mm"]
                   or abs(s["low_max"] - rs["low_max"]) > LIMITS["vs_reference_mm"]):
            fails["ground_vs_reference"].append(name)
        rows.append((name, s, rs))
        for row in r:
            for k, v in row["contacts"].items():
                cw = contact_worst.setdefault(k, {"max_mm": 0.0, "where": ""})
                if v["max_mm"] > cw["max_mm"]:
                    cw.update(max_mm=v["max_mm"], where=f"{name}@{row['t']}")
    report["fails"] = fails
    report["checks"] = {k: not v for k, v in fails.items()}
    report["contact_worst"] = contact_worst
    os.makedirs(out_dir, exist_ok=True)
    json.dump(report, open(os.path.join(out_dir, "qa.json"), "w"), indent=1)
    L = LIMITS
    lines = [f"# Angler QA: {os.path.basename(path)}", "",
             f"{len(me['animations'])} animations x {frames} frames; {me['vertices']} vertices, {me['triangles']} "
             f"triangles; pelvis_scale {me['pelvis_scale']}" + (" (fitted: Idle_Loop's soles on the ground)" if fit else ""),
             (f"Reference: {os.path.basename(str(ref['model']))} ({ref['mesh']}, pelvis_scale {ref['pelvis_scale']} fitted "
              "the same way), the villager already in the game, through the same checks." if ref else ""), "",
             "Limits (W, the factory's own): stretched triangles (an edge > 1.8x or < 0.45x its rest length and moved "
             f"> 5 mm) <= {L['stretch_share'] * 100:.1f} % of the triangles or no more than the reference; thrown "
             f"vertices {L['thrown']}; soles in the standing animations {L['ground_mm'][0]}..{L['ground_mm'][1]} mm; "
             f"in every animation within {L['vs_reference_mm']} mm of the reference's soles. Contacts (pure arm/leg "
             "vertices inside another part, mm along its normal) are reported, not gated.", "",
             "| animation | stretch % | ref % | soles mm | ref soles mm | deepest contact mm | ref mm |",
             "|---|---|---|---|---|---|---|"]
    for name, s, rs in rows:
        lines.append(f"| {name}{' (standing)' if name in STANDING else ''} | {s['stretch'] * 100:.2f} | "
                     f"{rs['stretch'] * 100:.2f} | {s['low_min']} .. {s['low_max']} | {rs['low_min']} .. {rs['low_max']} | "
                     f"{s['contact']} | {rs['contact']} |" if rs else
                     f"| {name} | {s['stretch'] * 100:.2f} | | {s['low_min']} .. {s['low_max']} | | {s['contact']} | |")
    lines += ["", "| contact | deepest | pose |", "|---|---|---|"]
    lines += [f"| {k} | {v['max_mm']} mm | {v['where']} |" for k, v in contact_worst.items()]
    lines += ["", "checks: " + ", ".join(f"{k} {'ok' if v else 'FAIL ' + ', '.join(fails[k])}"
                                         for k, v in report["checks"].items())]
    open(os.path.join(out_dir, "qa.md"), "w", encoding="utf-8").write("\n".join(lines) + "\n")
    return report


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("model")
    ap.add_argument("--frames", type=int, default=12)
    ap.add_argument("--fit-pelvis", action="store_true")
    ap.add_argument("--out", default=None)
    ap.add_argument("--reference", default="mh_male_worker")
    ap.add_argument("--anims", default=None, help="a glb of clips for this skeleton (the factory's fishing clips) "
                                                  "instead of the shared villager animations; no reference, no pelvis fit")
    a = ap.parse_args()
    out = a.out or os.path.join(os.path.dirname(a.model), "qa")
    r = run(a.model, a.frames, a.fit_pelvis, out, a.reference, a.anims)
    print(open(os.path.join(out, "qa.md"), encoding="utf-8").read())
    sys.exit(0 if all(r["checks"].values()) else 1)


if __name__ == "__main__":
    main()

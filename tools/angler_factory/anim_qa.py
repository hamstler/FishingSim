"""Project Precision, the angler V0.5: QA of the fishing animation clips (numpy + scipy).

    python -I tools/angler_factory/anim_qa.py specs/angler_anim_v05.json BUILD_DIR [--skeleton OTHER.glb]
           [--every 1] [--out DIR]

Reads BUILD_DIR/frames.npz and clips.json (anim_build.py), skins the angler (the spec's skeleton GLB, or --skeleton:
the same skeleton with another mesh, e.g. V0.3's) at every frame (--every n: every n-th) and measures against limits
set in the spec's "qa" block before the clips were measured:

  stretch     triangles of the body and the clothes with an edge over 1.8x its rest length and longer by > 2 cm
              (torn), share of all triangles
  arm_torso   forearms and hands (sleeves and skin: vertices >= 0.9 on lowerarm, hand, fingers) inside the torso's
              surfaces (vest, shirt, trousers, skin: >= 0.9 on pelvis, spine, neck, clavicles): depth along the
              nearest torso vertex's normal, within 2 cm of it, mm. The skin under the clothes was cut away in V0.2,
              so the torso's skin alone has holes (a 5 cm search reached skin 5 cm off and measured nonsense); the
              upper arm is left out (at the armpit the sleeve runs under the vest by design). qa.py's whole-arm
              measure on the clothed figure is reported as cloth_arm_torso
              next to the game's Idle_Loop measured the same way (cloth_idle_mm): there the shirt's sleeve slides under
              the vest's armhole, layers that do not show; it is information, not a check.
  hands       the deepest hand vertex inside the rod or the reel (signed distance to the real meshes, posed per frame:
              crank, rotor, bail, spool, drag knob), mm, per part
  holds       while a grip holds (its weight >= 0.99; the knob >= 0.999): the right palm's gap to the seat; the left knob pinch (thumb
              and index on the knob) at every crank angle; fingers vs the turning rotor, bail and crank arm
  reach       |shoulder->wrist| / arm length; the legs likewise
  wrist       flexion / extension / radial / ulnar deviation of each hand against its forearm, deg
  feet        foot joints' slide from the clip's first frame (mm) and the soles' lowest point (mm above the ground)
  rod_body    the rod (handle and the blank's first two sections) inside the figure without its hands (body and
              clothes: depth along the nearest vertex's normal, within 3 cm), mm
  reel        the crank turns forwards in the reeling clips
Writes DIR/anim_qa.json and DIR/anim_qa.md; exit 1 when a limit fails.
"""
import argparse
import json
import os
import sys
import time

import numpy as np
from scipy.spatial import cKDTree

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import anim_core as ac  # noqa: E402
import anim_grip as ag  # noqa: E402
import anim_motion as am  # noqa: E402
import qa  # noqa: E402
from anim_build import resolve  # noqa: E402

STRETCH_MESHES = ("Body", "Shirt", "Trousers", "Vest", "Boots")


def wrist_angles(rig, local, side):
    """Hand against forearm (deg): flexion (+) / extension (-), radial (+) / ulnar (-) deviation."""
    return ac.wrist_angles(rig, local, side)


def parallel(a, out):
    """Every clip in its own process (--clips NAME --out OUT/qa_parts/NAME), at most a.jobs at once, then the reports
    joined in the clips' order into OUT/anim_qa.json and anim_qa.md (as one process writes them)."""
    import subprocess
    import time
    info = json.load(open(os.path.join(a.build, "clips.json")))
    names = a.clips.split(",") if a.clips else list(info["clips"])
    base = [sys.executable, "-I", os.path.abspath(__file__), a.spec, a.build, "--every", str(a.every)]
    if a.skeleton:
        base += ["--skeleton", a.skeleton]
    env = dict(os.environ, OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1")
    running, todo, logs = [], list(names), {}
    while todo or running:
        while todo and len(running) < a.jobs:
            fr = ac.free_ram_gb()
            if running and fr is not None and fr < float(os.environ.get("ANIM_QA_WORKER_GB", "1.5")) + \
                    float(os.environ.get("ANIM_RAM_RESERVE_GB", "4")):
                break
            n = todo.pop(0)
            d = os.path.join(out, "qa_parts", n)
            os.makedirs(d, exist_ok=True)
            logs[n] = open(os.path.join(d, "qa.log"), "w", encoding="utf-8")
            running.append((n, subprocess.Popen(base + ["--clips", n, "--out", d], stdout=logs[n],
                                                stderr=subprocess.STDOUT, env=env)))
            time.sleep(2.0)  # let it grow before the next free-RAM reading
        for n, pr in list(running):
            if pr.poll() is not None:
                running.remove((n, pr))
                logs[n].close()
        if running:
            time.sleep(0.5)
    report, fails, first = {}, [], {}
    for n in names:
        d = os.path.join(out, "qa_parts", n)
        try:
            part = json.load(open(os.path.join(d, "anim_qa.json")))
        except (OSError, ValueError):
            print(f"[qa] {n}: FAIL no report (see {d}/qa.log)")
            fails.append(f"{n}: no report")
            continue
        first = first or part
        report.update(part["clips"])
        fails += part["fails"]
        for line in open(os.path.join(d, "qa.log"), encoding="utf-8"):
            if line.startswith(f"[qa] {n}:"):
                print(line.rstrip())
    write_report(out, dict(skeleton=first.get("skeleton", ""), limits=first.get("limits", {}), clips=report, fails=fails))
    return 1 if fails else 0


def write_report(out, res):
    json.dump(res, open(os.path.join(out, "anim_qa.json"), "w"), indent=1, default=float)
    with open(os.path.join(out, "anim_qa.md"), "w", encoding="utf-8") as fh:
        fh.write(f"# Angler V0.5 animation QA\n\nSkeleton/mesh: `{res['skeleton']}`\n\n")
        for name, r in res["clips"].items():
            fh.write(f"## {name}: {'PASS' if r['pass'] else 'FAIL'} ({r['frames']} frames)\n\n")
            for w, ok in r["checks"]:
                fh.write(f"- {'ok' if ok else '**FAIL**'}: {w}\n")
            fh.write("\n")
    print(f"[qa] {len(res['fails'])} failures -> {out}/anim_qa.md")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("spec")
    ap.add_argument("build")
    ap.add_argument("--skeleton", default="")
    ap.add_argument("--every", type=int, default=1)
    ap.add_argument("--out", default="")
    ap.add_argument("--clips", default="")
    ap.add_argument("--jobs", type=int, default=1, help="clips checked in parallel, one process each")
    a = ap.parse_args()
    ac.memory_guard(what=f"anim_qa {getattr(a, 'clips', '') or 'all'}")
    spec = json.load(open(resolve(a.spec)))
    lim = spec["qa"]
    out = a.out or a.build
    os.makedirs(out, exist_ok=True)
    if a.jobs > 1:
        sys.exit(parallel(a, out))
    info = json.load(open(os.path.join(a.build, "clips.json")))
    d = np.load(os.path.join(a.build, "frames.npz"))
    skel = a.skeleton or resolve(spec["skeleton"])
    rig = ac.Rig(skel)
    base_rig = ac.Rig(resolve(spec["skeleton"]))
    assert rig.jnames == base_rig.jnames, "the skeleton differs from the clips' skeleton"
    # the clips' poses are per node of the V0.2 file; another mesh (V0.3) may add nodes (teeth, tongue): matched by name
    pairs = [(i, base_rig.index[n]) for n, i in rig.index.items() if n in base_rig.index]
    rest = rig.pose()

    def remap(loc):
        if len(rig.index) == len(base_rig.index) and all(i == j for i, j in pairs):
            return list(loc)
        out = [m.copy() for m in rest]
        for i, j in pairs:
            out[i] = loc[j]
        return out
    rod = ac.Rod(resolve(spec["rod"]["glb"]), resolve(spec["rod"].get("json", "")))
    reel = ac.Reel(resolve(spec["reel"]["glb"]), spec["reel"].get("level", "L1"))
    reel_in_rod = reel.place_on(rod.points["ReelMount"])
    model = rig.model

    # the figure for stretch and arm-torso contacts
    meshes = [m for m in rig.meshes if m["name"] in STRETCH_MESHES]
    mesh = {k: np.concatenate([m[k] for m in meshes]) for k in ("P", "N", "J", "W")}
    off = np.cumsum([0] + [len(m["P"]) for m in meshes])
    I = np.concatenate([m["I"] + o for m, o in zip(meshes, off)])
    mname = np.concatenate([np.full(len(m["P"]), m["name"], dtype=object) for m in meshes])
    Wn_ = mesh["W"] / np.maximum(mesh["W"].sum(1, keepdims=True), 1e-9)

    def share(prefixes, side=None):
        bs = [i for i, nm in enumerate(rig.jnames) if nm.split("_")[0] in prefixes and (side is None or nm.endswith("_" + side))]
        return sum(Wn_[:, c] * np.isin(mesh["J"][:, c], bs) for c in range(Wn_.shape[1]))
    fore_ids = {s_: np.where(share(("lowerarm", "hand", "thumb", "index", "middle", "ring", "pinky"), s_) >= 0.9)[0]
                for s_ in "lr"}
    torso_ids = np.where(share(("pelvis", "spine", "neck", "clavicle")) >= 0.9)[0]
    # the forearms' outer surfaces (sleeve, cuff, wrist skin): the hand's check covers only the hand's own vertices, so
    # the open bail passing through the left wrist on the way to the butt (cast_prep, game round 41) went unseen
    arm_ids = {s_: np.where(share(("lowerarm",), s_) >= 0.5)[0] for s_ in "lr"}
    REEL_MOVING = ["reel_" + k for k in reel.parts]      # every part by its exact name (materials split them)
    # the bail's wire is thinner than the sleeve's vertex spacing: its own points are tested inside the forearm and hand
    # surfaces instead (8 nearest figure vertices, as the rod's points against the figure)
    bail_parts = [(k, V[::3]) for k, (V, F, g) in reel.parts.items() if k.split("_")[0] == "Bail"]
    armhand_ids = {s_: np.where(share(("lowerarm", "hand", "thumb", "index", "middle", "ring", "pinky"), s_) >= 0.5)[0]
                   for s_ in "lr"}
    part, keys = qa.part_of(model, mesh)
    part = qa.finger_aware(model, mesh, part, keys)
    W0 = rig.world(rig.pose())
    B, _ = rig.skin(W0, mesh)
    e_rest = np.stack([np.linalg.norm(B[I[:, p]] - B[I[:, q]], axis=1) for p, q in ((0, 1), (1, 2), (2, 0))], 1)
    # (the extended control, 2026-12-12) the joints' regions for the skin's deformation: a triangle belongs to a region
    # when all three corners lean >= 0.5 on its bones (hand with the fingers, forearm, upper arm, shoulder)
    REGIONS = {"hand": ("hand", "thumb", "index", "middle", "ring", "pinky"), "forearm": ("lowerarm",),
               "upperarm": ("upperarm",), "shoulder": ("clavicle",)}
    reg_tris = {}
    for s_ in "lr":
        for rn, pre in REGIONS.items():
            v_ = share(pre, s_) >= 0.5
            t_ = np.where(v_[I].all(1))[0]
            if len(t_):
                reg_tris[f"{rn}_{s_}"] = t_
    body = rig.mesh("Body")
    hands = {s: ac.Hand(rig, s) for s in "lr"}
    hand_ids = {s: hands[s].verts for s in "lr"}
    seg_own = {}
    for s in "lr":
        for f in ac.FINGERS:
            for k in (1, 2, 3):
                b = f"{f}_0{k}_{s}"
                ids = hands[s].seg_verts[b]
                if k < 3:
                    nxt = set(hands[s].seg_verts[f"{f}_0{k + 1}_{s}"])
                    ids = np.array([i for i in ids if i not in nxt])
                seg_own[b] = ids
    boots = rig.mesh("Boots") if any(m["name"] == "Boots" for m in rig.meshes) else body
    # the rod and reel surfaces (built once; posed per frame by their placements)
    rod_surf = {n: ac.Surface(V, F, n) for n, (V, F, seg) in rod.parts.items() if seg < 0}
    rod_pts = [(V[::7], seg) for n, (V, F, seg) in rod.parts.items() if seg < 2]
    from scipy.spatial import cKDTree
    handpart = np.zeros(len(mesh["P"]), bool)
    hb = [i for i, nm in enumerate(rig.jnames) if nm.split("_")[0] in ("hand", "thumb", "index", "middle", "ring", "pinky")]
    Wn = mesh["W"] / np.maximum(mesh["W"].sum(1, keepdims=True), 1e-9)
    handpart = sum(Wn[:, c] * np.isin(mesh["J"][:, c], hb) for c in range(4)) > 0.2
    fig_ids = np.where(~handpart)[0]
    reel_surf = {k: ac.Surface(V, F, k) for k, (V, F, g) in reel.parts.items()}

    def obstacles(Mrod, th, ba, dr, sl):
        ob = ac.Obstacles()
        for n, s in rod_surf.items():
            ob.add(n, s, Mrod)
        ob.add("Handle_env", rod.envelope, Mrod)
        pf = reel.part_frames(th, ba, dr, sl)
        for k, s in reel_surf.items():
            kk = k.split("_")[0]
            ob.add("reel_" + k, s, Mrod @ reel_in_rod @ (pf[kk] if kk in pf else pf[reel.parts[k][2]]))
        return ob

    # the clothed figure's arm-in-torso in the game's own Idle_Loop: the layering baseline
    import rig_qa as rq  # noqa: E402
    an = rq.Animations("M")
    cloth_idle = 0.0
    idle_torn, idle_shrunk = {}, {}
    for tt in np.linspace(0.0, 2.4, 6):
        Wi = rig.world([np.asarray(x, np.float64) for x in an.sample(model, "Idle_Loop", float(tt), 1.0)])
        Pi, Ni = rig.skin(Wi, mesh)
        ci = qa.contacts(Pi, Ni, part, keys)
        cloth_idle = max(cloth_idle, ci.get("arm_l>torso", {}).get("max_mm", 0.0), ci.get("arm_r>torso", {}).get("max_mm", 0.0))
        # the skin's regions in the same standing idle (arms down: the rest is the T-pose, so the armpits fold there too)
        ei = np.stack([np.linalg.norm(Pi[I[:, p]] - Pi[I[:, q]], axis=1) for p, q in ((0, 1), (1, 2), (2, 0))], 1)
        ti = ((ei > qa.STRETCH * e_rest) & (ei - e_rest > 0.02)).any(1)
        si = ((ei < qa.SHRINK * e_rest) & (e_rest - ei > 0.005)).any(1)
        for rk, t_ in reg_tris.items():
            idle_torn[rk] = max(idle_torn.get(rk, 0.0), float(ti[t_].mean()))
            idle_shrunk[rk] = max(idle_shrunk.get(rk, 0.0), float(si[t_].mean()))

    names = a.clips.split(",") if a.clips else list(info["clips"])
    report = {}
    fails = []
    for name in names:
        meta = info["clips"][name]
        fr = {k.split("|", 1)[1]: d[k] for k in d.files if k.startswith(name + "|")}
        n = len(fr["t"])
        idx = list(range(0, n, a.every))
        r = dict(stretch_share=0.0, arm_torso_mm=0.0, cloth_arm_torso_mm=0.0, rod_body_mm=0.0, hand_into=dict(r=(0.0, ""), l=(0.0, "")),
                 arm_into=dict(r=(0.0, "", -1), l=(0.0, "", -1)),
                 right_palm_gap_mm=[], knob_pinch_mm=[], knob_fingers_vs_moving_mm=0.0, reach_r=0.0, reach_l=0.0,
                 legs=0.0, wrist=dict(r=[0, 0, 0, 0], l=[0, 0, 0, 0]), foot_slide_mm=0.0, soles_mm=[1e9, -1e9],
                 frames=len(idx), thumb_gear_mm=(-99.0, -1), region_torn={}, region_shrunk={}, arm_leg_mm=(0.0, "", -1))
        feet0 = None
        for f in idx:
            local = remap(fr["local"][f].astype(np.float64))
            W = rig.world(local)
            P, N = rig.skin(W, mesh)
            e = np.stack([np.linalg.norm(P[I[:, p]] - P[I[:, q]], axis=1) for p, q in ((0, 1), (1, 2), (2, 0))], 1)
            torn = ((e > qa.STRETCH * e_rest) & (e - e_rest > 0.02)).any(1)
            r["stretch_share"] = max(r["stretch_share"], float(torn.mean()))
            shrunk = ((e < qa.SHRINK * e_rest) & (e_rest - e > 0.005)).any(1)
            for rk, t_ in reg_tris.items():
                vt, vs = float(torn[t_].mean()), float(shrunk[t_].mean())
                if vt > r["region_torn"].get(rk, (0.0, -1))[0]:
                    r["region_torn"][rk] = (vt, int(f))
                if vs > r["region_shrunk"].get(rk, (0.0, -1))[0]:
                    # where: the collapsed triangles' meshes and their place along the region's bone (0 its joint, 1 the next)
                    hit = t_[shrunk[t_]]
                    rn_, sd_ = rk.rsplit("_", 1)
                    j0, j1 = {"upperarm": ("upperarm", "lowerarm"), "forearm": ("lowerarm", "hand"), "shoulder": ("clavicle", "upperarm"),
                              "hand": ("hand", "middle_01")}[rn_]
                    a0, a1 = W[rig.index[f"{j0}_{sd_}"]][:3, 3], W[rig.index[f"{j1}_{sd_}"]][:3, 3]
                    cen = P[I[hit]].mean(1)
                    along = (cen - a0) @ (a1 - a0) / max(float((a1 - a0) @ (a1 - a0)), 1e-9)
                    ms_ = {str(m_): int(c_) for m_, c_ in zip(*np.unique(mname[I[hit, 0]], return_counts=True))}
                    r["region_shrunk"][rk] = (vs, int(f), dict(meshes=ms_, along=[round(float(x_), 2) for x_ in np.percentile(along, (10, 50, 90))]) if len(hit) else {})
            # the forearms and hands (outer surfaces: sleeves, skin) inside the torso's outer surfaces (vest, shirt,
            # trousers, skin), within 2 cm of the nearest torso vertex
            tt = cKDTree(P[torso_ids])
            for s_, ids_ in fore_ids.items():
                dd_, jj_ = tt.query(P[ids_])
                q_ = torso_ids[jj_]
                dep = -np.einsum("ij,ij->i", P[ids_] - P[q_], N[q_])
                dep[dd_ > 0.02] = -1.0
                k_ = int(np.argmax(dep))
                if dep[k_] * 1000 > r["arm_torso_mm"]:
                    r["arm_torso_mm"] = round(float(dep[k_] * 1000), 1)
                    r["arm_torso_at"] = dict(frame=f, side=s_, arm_mesh=str(mname[ids_[k_]]), torso_mesh=str(mname[q_[k_]]))
            c = qa.contacts(P, N, part, keys)
            at = max(c.get("arm_l>torso", {}).get("max_mm", 0.0), c.get("arm_r>torso", {}).get("max_mm", 0.0))
            r["cloth_arm_torso_mm"] = max(r["cloth_arm_torso_mm"], at)
            for k_ in ("arm_l>leg_l", "arm_r>leg_r", "leg_l>leg_r"):
                v_ = c.get(k_, {}).get("max_mm", 0.0)
                if v_ > r["arm_leg_mm"][0]:
                    r["arm_leg_mm"] = (v_, k_, int(f))
            # the rod in the figure
            segs = rod.seg_frames(fr["bend"][f])
            Mr = fr["Mrod"][f]
            Q = np.concatenate([(V @ (Mr @ (segs[sg] if sg >= 0 else np.eye(4)))[:3, :3].T +
                                 (Mr @ (segs[sg] if sg >= 0 else np.eye(4)))[:3, 3]) for V, sg in rod_pts])
            tree = cKDTree(P[fig_ids])
            # inside only where the point lies under the surface of most of its 8 nearest vertices (the depth is
            # their median): one nearest vertex misjudged points past a sleeve's cuff (its rim's normal) and by
            # folds whose normals turn inwards as inside, 30 mm away from the cloth (see ANGLER_V05.md)
            dq8, jq8 = tree.query(Q, k=8)
            q8 = fig_ids[jq8]
            dep8 = -np.einsum("ikj,ikj->ik", Q[:, None, :] - P[q8], N[q8])
            dq, q = dq8[:, 0], q8[:, 0]
            depth = np.median(dep8, axis=1)
            ins = (depth > 0) & ((dep8 > 0).sum(1) >= 6) & (dq < 0.03)
            if os.environ.get("QA_ROD_NEAREST"):
                depth = dep8[:, 0]
                ins = (depth > 0) & (dq < 0.03)
            if ins.any():
                k_ = int(np.argmax(np.where(ins, depth, -1.0)))
                if depth[k_] * 1000 > r["rod_body_mm"]:
                    r["rod_body_mm"] = float(depth[k_] * 1000)
                    bw = mesh["J"][q[k_]][mesh["W"][q[k_]] > 0.2]
                    # where on the rod: the point's place along it, from the reel seat (m, + towards the tip)
                    along = float((np.linalg.inv(Mr) @ np.r_[Q[k_], 1.0])[1] - rod.points["ReelMount"][1])
                    r["rod_body_at"] = dict(frame=f, mesh=str(mname[q[k_]]), bones=[rig.jnames[x] for x in bw],
                                            rod_from_seat_m=round(along, 3))
            th, ba, dr, sl = (float(fr[k][f]) for k in ("theta", "bail", "drag", "slip"))
            ob = obstacles(fr["Mrod"][f], th, ba, dr, sl)
            PB, _ = rig.skin(W, body)
            for s in "lr":
                dd, who = ob.signed(PB[hand_ids[s]], 0.03)
                j = int(np.argmin(dd))
                if -dd[j] * 1000 > lim["hand_into_mm"]:
                    # every frame over the limit, for finding where a path goes through the gear
                    vi_ = hand_ids[s][j]
                    r.setdefault("hand_into_frames", []).append(
                        (s, int(f), round(float(fr["t"][f]), 3), round(float(-dd[j] * 1000), 1), str(who[j]),
                         rig.jnames[int(body["J"][vi_][int(np.argmax(body["W"][vi_]))])]))
                if -dd[j] * 1000 > r["hand_into"][s][0]:
                    r["hand_into"][s] = (round(float(-dd[j] * 1000), 2), str(who[j]))
                    vi = hand_ids[s][j]
                    r.setdefault("hand_into_at", {})[s] = dict(
                        frame=int(f), bone=rig.jnames[int(body["J"][vi][int(np.argmax(body["W"][vi]))])])
            for s in "lr":
                dd, who = ob.signed(P[arm_ids[s]], 0.03, names=REEL_MOVING)
                j = int(np.argmin(dd))
                if -dd[j] * 1000 > r["arm_into"][s][0]:
                    r["arm_into"][s] = (round(float(-dd[j] * 1000), 2), str(who[j]), int(f))
            pfb = reel.part_frames(th, ba, dr, sl)
            Mb = fr["Mrod"][f].astype(np.float64) @ reel_in_rod @ pfb["Bail"]
            QB = np.concatenate([V_ @ Mb[:3, :3].T + Mb[:3, 3] for _, V_ in bail_parts])
            for s in "lr":
                ids_ = armhand_ids[s]
                tr_ = cKDTree(P[ids_])
                dqb, jqb = tr_.query(QB, k=8)
                depb = -np.einsum("ikj,ikj->ik", QB[:, None, :] - P[ids_][jqb], N[ids_][jqb])
                insb = (np.median(depb, axis=1) > 0) & ((depb > 0).sum(1) >= 6) & (dqb[:, 0] < 0.02)
                if insb.any():
                    mdb = np.median(depb, axis=1)
                    kb_ = int(np.argmax(np.where(insb, mdb, -1.0)))
                    v_ = float(mdb[kb_] * 1000)
                    if v_ > r["arm_into"][s][0]:
                        vb_ = ids_[jqb[kb_, 0]]
                        bone_ = rig.jnames[int(mesh["J"][vb_][int(np.argmax(mesh["W"][vb_]))])]
                        r["arm_into"][s] = (round(v_, 2), f"reel_Bail wire inside, {bone_}", int(f))
            rw = fr["right_w"][f]
            lw = fr["left_w"][f]
            if rw[0] >= 0.99 and lim.get("motion"):
                # rule G: the right thumb's last segment on the gear while the seat grip holds
                dd, _ = ob.signed(PB[seg_own["thumb_03_r"]], 0.03)
                v_ = float(np.min(dd[np.isfinite(dd)]) * 1000) if np.isfinite(dd).any() else 99.0
                if v_ > r["thumb_gear_mm"][0]:
                    r["thumb_gear_mm"] = (round(v_, 2), int(f))
            if rw[0] >= 0.99 or rw[2] >= 0.99:
                palm = hands["r"].palm_ids
                dd, _ = ob.signed(PB[palm], 0.03)
                r["right_palm_gap_mm"].append(float(np.percentile(dd[np.isfinite(dd)], 5) * 1000) if np.isfinite(dd).any() else 99.0)
            if lw[0] >= 0.999:     # on the knob (a transit's first frame, 0.99x, already moves off: hand-into judges it)
                pin = []
                for b in ("thumb_03_l", "index_03_l"):
                    dd, who = ob.signed(PB[seg_own[b]], 0.03, names=["reel_Knob"])
                    pin.append(float(dd.min() * 1000))
                r["knob_pinch_mm"].append(pin)
                if os.environ.get("QA_PINCH_FRAMES"):
                    print(f"[pinch] {name} f {f} t {float(fr['t'][f]):.3f} left_w {np.round(lw, 3).tolist()} "
                          f"thumb {pin[0]:.2f} index {pin[1]:.2f} mm", flush=True)
                mv = ["reel_Rotor", "reel_Bail", "reel_Crank", "reel_Spool", "reel_DragKnob", "reel_Body"]
                dd, who = ob.signed(PB[hand_ids["l"]], 0.03, names=mv)
                r["knob_fingers_vs_moving_mm"] = max(r["knob_fingers_vs_moving_mm"], float(-dd.min() * 1000))
            r["reach_r"] = max(r["reach_r"], float(fr["arm_r"][f]))
            r["reach_l"] = max(r["reach_l"], float(fr["arm_l"][f]))
            r["legs"] = max(r["legs"], float(max(fr["leg_l"][f], fr["leg_r"][f])))
            for s in "lr":
                fl, dv = wrist_angles(rig, local, s)
                if os.environ.get("QA_WRIST_FRAMES"):
                    print(f"[wrist] {name} f {f} t {float(fr['t'][f]):.3f} {s} flex {fl:.1f} dev {dv:.1f}", flush=True)
                w = r["wrist"][s]
                w[0] = max(w[0], fl)
                w[1] = max(w[1], -fl)
                w[2] = max(w[2], dv)
                w[3] = max(w[3], -dv)
            feet = np.array([W[rig.index[f"foot_{s}"]][:3, 3] for s in "lr"])
            if feet0 is None:
                feet0 = feet
            r["foot_slide_mm"] = max(r["foot_slide_mm"], float(np.linalg.norm(feet - feet0, axis=1).max() * 1000))
            PBo, _ = rig.skin(W, boots)
            low = float(PBo[:, 1].min() * 1000)
            r["soles_mm"] = [min(r["soles_mm"][0], low), max(r["soles_mm"][1], low)]
        # summarise
        gap = r.pop("right_palm_gap_mm")
        r["right_palm_gap_mm"] = [round(min(gap), 2), round(max(gap), 2)] if gap else None
        pin = np.array(r.pop("knob_pinch_mm"))
        r["knob_pinch_mm"] = dict(thumb=[round(float(pin[:, 0].min()), 2), round(float(pin[:, 0].max()), 2)],
                                  index=[round(float(pin[:, 1].min()), 2), round(float(pin[:, 1].max()), 2)]) \
            if len(pin) else None
        r["wrist"] = {s: [round(v, 1) for v in w] for s, w in r["wrist"].items()}
        for k in ("stretch_share", "arm_torso_mm", "cloth_arm_torso_mm", "rod_body_mm", "knob_fingers_vs_moving_mm", "reach_r", "reach_l", "legs",
                  "foot_slide_mm"):
            r[k] = round(r[k], 4)
        r["soles_mm"] = [round(v, 1) for v in r["soles_mm"]]
        # limits
        chk = []

        def need(ok, what):
            chk.append((what, bool(ok)))
            if not ok:
                fails.append(f"{name}: {what}")
        need(r["stretch_share"] <= lim["stretch_share"], f"stretch {r['stretch_share'] * 100:.2f} % <= {lim['stretch_share'] * 100} %")
        need(r["arm_torso_mm"] <= lim["arm_torso_mm"], f"arm in torso {r['arm_torso_mm']} mm <= {lim['arm_torso_mm']}")
        need(r["rod_body_mm"] <= lim["rod_body_mm"], f"rod in the figure {r['rod_body_mm']:.1f} mm <= {lim['rod_body_mm']}")
        # the extended control (2026-12-12): arms in the thighs and the legs in each other, the skin's tearing and collapse
        # joint by joint (hand, wrist/forearm, elbow/upper arm, shoulder) against the game's standing Idle_Loop: the rest
        # lengths are the T-pose's, so arms hanging down already fold the armpit (the sleeves under the vest stay (info),
        # by design since V0.5: a sleeve in the vest's armhole is hidden; the visible arm in the torso is arm_torso_mm)
        if "arm_leg_mm" in lim:
            v_, k_, f_ = r["arm_leg_mm"]
            need(v_ <= lim["arm_leg_mm"], f"arm in the thigh / leg in leg {v_} mm ({k_}, frame {f_}) <= {lim['arm_leg_mm']}")
        if "region_share" in lim:
            for rk, (v_, f_) in sorted(r["region_torn"].items()):
                b_ = idle_torn.get(rk, 0.0)
                need(v_ <= b_ + lim["region_share"], f"skin torn at the {rk} {v_ * 100:.2f} % of its triangles (frame {f_}) <= the Idle_Loop's {b_ * 100:.2f} + {lim['region_share'] * 100:.0f} %")
            for rk, (v_, f_, *w_) in sorted(r["region_shrunk"].items()):
                b_ = idle_shrunk.get(rk, 0.0)
                wh = w_[0] if w_ else {}
                need(v_ <= b_ + lim["region_share"], f"skin collapsed at the {rk} {v_ * 100:.2f} % of its triangles (frame {f_}; "
                     f"{wh.get('meshes', {})}, along the bone {wh.get('along', [])}) <= the Idle_Loop's {b_ * 100:.2f} + {lim['region_share'] * 100:.0f} %")
        for s in "lr":
            need(r["hand_into"][s][0] <= lim["hand_into_mm"],
                 f"{s} hand into the rod/reel {r['hand_into'][s][0]} mm ({r['hand_into'][s][1]}) <= {lim['hand_into_mm']}")
        for s in "lr":
            lim_a = lim.get("arm_into_mm", lim["hand_into_mm"])
            need(r["arm_into"][s][0] <= lim_a,
                 f"{s} forearm into the reel {r['arm_into'][s][0]} mm ({r['arm_into'][s][1]}, frame {r['arm_into'][s][2]}) <= {lim_a}")
        if r["right_palm_gap_mm"]:
            g0, g1 = r["right_palm_gap_mm"]
            need(g0 >= lim["palm_gap_mm"][0] and g1 <= lim["palm_gap_mm"][1],
                 f"right palm on the seat {g0}..{g1} mm in {lim['palm_gap_mm']}")
        if r["knob_pinch_mm"]:
            for k_ in ("thumb", "index"):
                v0, v1 = r["knob_pinch_mm"][k_]
                need(v0 >= -lim["hand_into_mm"] and v1 <= lim["contact_mm"],
                     f"knob pinch {k_} {v0}..{v1} mm at every crank angle in [-{lim['hand_into_mm']}, {lim['contact_mm']}]")
            need(r["knob_fingers_vs_moving_mm"] <= lim["moving_into_mm"],
                 f"left hand into the turning parts {r['knob_fingers_vs_moving_mm']:.2f} mm <= {lim['moving_into_mm']}")
        need(max(r["reach_r"], r["reach_l"]) <= lim["reach"], f"arm reach {max(r['reach_r'], r['reach_l']):.3f} <= {lim['reach']}")
        need(r["legs"] <= lim["reach"], f"leg reach {r['legs']:.3f} <= {lim['reach']}")
        for s in "lr":
            fl, ex, ra, ul = r["wrist"][s]
            wl = lim["wrist_deg"]
            need(fl <= wl[0] and ex <= wl[1] and ra <= wl[2] and ul <= wl[3],
                 f"{s} wrist flex {fl} ext {ex} radial {ra} ulnar {ul} within {wl}")
        need(r["foot_slide_mm"] <= lim["foot_slide_mm"], f"feet slide {r['foot_slide_mm']:.1f} mm <= {lim['foot_slide_mm']}")
        need(lim["soles_mm"][0] <= r["soles_mm"][0] and r["soles_mm"][1] <= lim["soles_mm"][1],
             f"soles {r['soles_mm']} mm within {lim['soles_mm']}")
        th = fr["theta"]
        if meta.get("crank_turns"):
            need(np.all(np.diff(th) >= -1e-9), "the crank turns forwards only")
        # (info) the elbows' largest move from one frame to the next, over every frame: a swivel that flips to
        # another branch shows as a jump of tens of centimetres
        el = {s: [] for s in "lr"}
        for f in range(n):
            Wf = rig.world(remap(fr["local"][f].astype(np.float64)))
            for s in "lr":
                el[s].append(Wf[rig.index[f"lowerarm_{s}"]][:3, 3])
        r["elbow_step_mm"] = {s: round(float(np.linalg.norm(np.diff(np.array(el[s]), axis=0), axis=1).max() * 1000), 1)
                              if n > 1 else 0.0 for s in "lr"}
        chk.append((f"(info) the elbows' largest step a frame: r {r['elbow_step_mm']['r']} mm, l {r['elbow_step_mm']['l']} mm", True))
        # the anatomy rules A-G (docs/FishingEquipmentFactory/ANATOMIA_REGULY_RUCHU.md), limits in the spec's qa.motion
        mlim = lim.get("motion")
        if mlim:
            evs = dict(meta.get("events") or {})
            ev, cw = list(evs.values()), None
            if name.startswith(("cast_overhead", "cast_side")) and "release" in evs:
                cs = spec["cast"]
                ev += [cs["back_seconds"], cs["back_seconds"] + cs["pause"]]
                cw = (cs["back_seconds"] + cs["pause"], evs["release"])
            mres, mchk = am.measure(base_rig, fr["local"], meta.get("fps", 30), name, mlim, loop=meta.get("loop", False),
                                    events=ev, left_w=fr["left_w"], cast_window=cw)
            for w_, ok_ in mchk:
                need(ok_, w_)
            if r["thumb_gear_mm"][1] >= 0:
                g_, gf_ = r["thumb_gear_mm"]
                need(g_ <= mlim["thumb_on_gear_mm"],
                     f"G r thumb on the gear {g_:.2f} <= {mlim['thumb_on_gear_mm']} mm (frame {gf_}, "
                     f"{float(fr['t'][gf_]):.2f} s)")
            r["motion"] = mres
            # I: the heights of a held rod (qa.motion.height; the user on game round 54: "why are the elbows still so
            # high?"): in the holding, reeling and fighting clips the elbows at least elbow_below_shoulder_m under the
            # shoulders and the reel (its mount on the seat) no higher over the pelvis than the clip's limit
            hl = mlim.get("height")
            if hl and name in hl["clips"]:
                ix_ = base_rig.index
                worst_el = {s_: (9.0, 0) for s_ in "lr"}
                worst_reel = (-9.0, 0)
                # the angle rule (v06 round 41): the upper arm within upperarm_vertical_max_deg of the vertical and the
                # elbow within elbow_side_max_m of the torso's side; a clip may hold only up to hold_until_s (the strike)
                angle_rule = "upperarm_vertical_max_deg" in hl
                worst_ang = {s_: (-1.0, 0, 0.0, 0.0, 0.0) for s_ in "lr"}
                worst_side = {s_: (-1.0, 0, 0.0, 0.0) for s_ in "lr"}
                until_ = hl.get("hold_until_s", {}).get(name)
                for f in range(len(fr["local"])):
                    Wf = base_rig.world([np.asarray(m, np.float64) for m in fr["local"][f]])
                    for s_ in "lr":
                        d_ = Wf[ix_[f"upperarm_{s_}"]][1, 3] - Wf[ix_[f"lowerarm_{s_}"]][1, 3]
                        if d_ < worst_el[s_][0] and (until_ is None or float(fr["t"][f]) <= until_):
                            worst_el[s_] = (d_, f)
                    if angle_rule and (until_ is None or float(fr["t"][f]) <= until_):
                        J_ = {k_: Wf[ix_[k_]][:3, 3] for k_ in ("upperarm_l", "upperarm_r", "lowerarm_l", "lowerarm_r",
                                                                  "hand_l", "hand_r", "pelvis")}
                        hint_ = 0.5 * (J_["hand_l"] + J_["hand_r"]) - J_["pelvis"]
                        hint_[1] = 0.0
                        for s_ in "lr":
                            a_, dd_, o_, fw_ = am.arm_hang(J_["upperarm_l"], J_["upperarm_r"], J_[f"lowerarm_{s_}"], s_,
                                                           hint_, hl["chest_half_depth_m"])
                            if a_ > worst_ang[s_][0]:
                                worst_ang[s_] = (a_, f, dd_, o_, fw_)
                            if dd_ > worst_side[s_][0]:
                                worst_side[s_] = (dd_, f, o_, fw_)
                    ry = (fr["Mrod"][f].astype(np.float64) @ reel_in_rod)[1, 3] - Wf[ix_["pelvis"]][1, 3]
                    if ry > worst_reel[0] and (until_ is None or float(fr["t"][f]) <= until_):
                        worst_reel = (ry, f)
                for s_ in "lr":
                    if angle_rule:
                        a_, f_, dd_, o_, fw_ = worst_ang[s_]
                        need(a_ <= hl["upperarm_vertical_max_deg"],
                             f"I {s_} upper arm {a_:.0f} deg from the vertical <= {hl['upperarm_vertical_max_deg']:.0f} "
                             f"(frame {f_}, {float(fr['t'][f_]):.2f} s; elbow {o_ * 100:.1f} cm out, {fw_ * 100:.1f} cm ahead of the shoulder)")
                        dd_, f_, o_, fw_ = worst_side[s_]
                        need(dd_ <= hl["elbow_side_max_m"],
                             f"I {s_} elbow {dd_ * 100:.1f} cm from the torso's side <= {hl['elbow_side_max_m'] * 100:.0f} "
                             f"(frame {f_}, {float(fr['t'][f_]):.2f} s; {o_ * 100:.1f} cm out, {fw_ * 100:.1f} cm ahead of the shoulder, "
                             f"half the chest {hl['chest_half_depth_m'] * 100:.0f} cm)")
                        continue
                    d_, f_ = worst_el[s_]
                    need(d_ >= hl["elbow_below_shoulder_m"],
                         f"I {s_} elbow {d_ * 100:.1f} cm under the shoulder >= {hl['elbow_below_shoulder_m'] * 100:.0f} "
                         f"(frame {f_}, {float(fr['t'][f_]):.2f} s)")
                lim_r = hl["reel_above_pelvis_m"].get(name, hl["reel_above_pelvis_m"]["default"])
                need(worst_reel[0] <= lim_r, f"I reel {worst_reel[0] * 100:.1f} cm over the pelvis <= {lim_r * 100:.0f} "
                                             f"(frame {worst_reel[1]}, {float(fr['t'][worst_reel[1]]):.2f} s)")
                r["height"] = dict(elbow_below_shoulder_cm={s_: round(worst_el[s_][0] * 100, 1) for s_ in "lr"},
                                   upperarm_vertical_deg={s_: round(worst_ang[s_][0], 1) for s_ in "lr"},
                                   elbow_side_cm={s_: round(worst_side[s_][0] * 100, 1) for s_ in "lr"},
                                   reel_above_pelvis_cm=round(worst_reel[0] * 100, 1))
        r["cloth_idle_mm"] = round(cloth_idle, 1)
        chk.append((f"(info) cloth layers arm in torso {r['cloth_arm_torso_mm']} mm (the game's Idle_Loop: {cloth_idle:.1f} mm)", True))
        r["checks"] = chk
        r["pass"] = all(ok for _, ok in chk)
        report[name] = r
        print(f"[qa] {name}: {'PASS' if r['pass'] else 'FAIL'} " +
              "; ".join(w for w, ok in chk if not ok))
    res = dict(skeleton=skel, limits=lim, clips=report, fails=fails)
    write_report(out, res)
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()

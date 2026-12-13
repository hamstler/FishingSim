"""Measure the angler's hands in the modelled (bind) pose: wrist joint to the middle fingertip, palm width at the
knuckles, each finger's cross-section (width across the palm x depth through it) half way along its first phalanx.
Usage: python -I hand_measure.py MODEL.glb [--json OUT]"""
import argparse
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets"))
import rig_qa as rq  # noqa: E402

FINGERS = ("thumb", "index", "middle", "ring", "pinky")


def frames(model, W, side):
    """Joint positions and the hand's frame (L along to the middle knuckle, A across index -> pinky, D through
    the palm) in the bind pose."""
    J = {model.names[ni]: W[ni][:3, 3] for ni in model.joints}
    s = "_" + side
    wrist = J["hand" + s]
    L = J["middle_01" + s] - wrist
    L /= np.linalg.norm(L)
    A = J["pinky_01" + s] - J["index_01" + s]
    A -= A.dot(L) * L
    A /= np.linalg.norm(A)
    D = np.cross(L, A)
    return J, wrist, L, A, D


def measure(path):
    model = rq.Model(path)
    meshes = {m["name"]: m for m in model.meshes}
    bind_local = model.bind_local()
    mats, _ = model.skin_matrices(bind_local)
    W = model.world(bind_local)
    body = meshes["Body"]
    P = model.posed(mats, body)[0]
    jn = [model.names[ni] for ni in model.joints]
    allP = np.concatenate([model.posed(mats, m)[0] for m in model.meshes])
    out = {"height_mm": round(float((allP[:, 1].max() - allP[:, 1].min()) * 1000), 1)}
    Wf = np.zeros((len(body["P"]), len(jn)))
    np.add.at(Wf, (np.repeat(np.arange(len(body["P"])), body["J"].shape[1]), body["J"].ravel()), body["W"].ravel())
    Wf /= np.maximum(Wf.sum(1, keepdims=True), 1e-9)
    body = dict(body, Wfull=Wf)
    for side in ("l", "r"):
        J, wrist, L, A, D = frames(model, W, side)
        s = "_" + side
        # the hand's vertices: weighted mostly to hand/finger bones of this side
        cols = [i for i, n in enumerate(jn) if n.endswith(s) and (n.startswith("hand") or n.startswith(FINGERS))]
        hw = body["Wfull"][:, cols].sum(1)
        sel = hw > 0.5
        H = P[sel]
        rel = H - wrist
        tip_mid = J["middle_03" + s]
        # fingertip: the farthest vertex along the middle finger's last bone beyond its joint
        d3 = J["middle_03" + s] - J["middle_02" + s]
        d3 /= np.linalg.norm(d3)
        mcols = [jn.index("middle_03" + s)]
        mv = P[body["Wfull"][:, mcols].sum(1) > 0.5]
        tip = mv[np.argmax((mv - tip_mid) @ d3)]
        length = float(np.linalg.norm(tip - wrist))
        # palm width at the knuckles: vertices within 1 cm along L of the knuckle line, extent along A
        kn = np.mean([J[f + "_01" + s] for f in ("index", "middle", "ring", "pinky")], 0)
        tcols = [i for i, n in enumerate(jn) if n.startswith("thumb") and n.endswith(s)]
        no_thumb = body["Wfull"][sel][:, tcols].sum(1) < 0.05
        band = (np.abs((H - kn) @ L) < 0.006) & no_thumb
        aa = (H[band] - kn) @ A
        palm = float(aa.max() - aa.min())
        res = {"wrist_to_middle_tip_mm": round(length * 1000, 1), "palm_width_mm": round(palm * 1000, 1)}
        for f in FINGERS:
            k1, k2 = ("_02", "_03") if f == "thumb" else ("_01", "_02")
            a, b = J[f + k1 + s], J[f + k2 + s]
            ax = b - a
            ln = np.linalg.norm(ax)
            ax /= ln
            mid = a + 0.5 * ln * ax
            fc = [jn.index(f + k1 + s)]
            fv = P[body["Wfull"][:, fc].sum(1) > 0.4]
            near = np.abs((fv - mid) @ ax) < 0.003
            q = fv[near] - mid
            q -= np.outer(q @ ax, ax)
            a2 = A - A.dot(ax) * ax
            a2 /= np.linalg.norm(a2)
            d2 = np.cross(ax, a2)
            w = (q @ a2).max() - (q @ a2).min() if len(q) else 0
            d = (q @ d2).max() - (q @ d2).min() if len(q) else 0
            res[f] = {"width_mm": round(float(w) * 1000, 1), "depth_mm": round(float(d) * 1000, 1),
                      "section_bone": f + k1, "bone_mm": round(float(ln) * 1000, 1)}
        out[side] = res
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("model")
    ap.add_argument("--json")
    a = ap.parse_args()
    r = measure(a.model)
    print(json.dumps(r, indent=1))
    if a.json:
        json.dump(r, open(a.json, "w"), indent=1)

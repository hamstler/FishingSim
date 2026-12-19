"""Project Precision, the angler V0.5: scene files for anim_render.py (numpy only).

A Scene collects objects (faces, a material key, UVs and their vertices for every frame) and polylines (the line),
and the camera views; save() writes the npz anim_render.py reads in Blender.
"""
import json
import os

import numpy as np

ROD_FINISH = {"blank": "blank", "cork": "cork", "metal_alu": "metal_alu", "rubber": "rubber", "seat": "seat",
              "ceramic": "ceramic", "metal_frame": "metal_frame", "thread": "thread"}
REEL_FINISH = {"Body": "gunmetal", "Body_rubber": "rubber", "Body_steel": "steel", "Spool": "copper",
               "Spool_rubber": "rubber", "DragKnob": "gunmetal", "Rotor": "graphite", "Bail": "steel",
               "Crank": "satin", "Knob": "rubber"}


class Scene:
    def __init__(self, tex_dir="", resolution="960x960"):
        self.obj = {}            # name -> dict(F, mat, UV, frames=[V...])
        self.rigid = {}          # name -> dict(F, mat, V, frames=[M...])
        self.lines = {}          # name -> dict(width, frames=[pts...])
        self.views = []
        self.labels = []
        self.tex_dir = tex_dir
        self.resolution = resolution

    def add_frame(self, label, objects, lines=None, rigid=None):
        """objects: name -> (V, F, mat, UV or None); lines: name -> (points, width); rigid: name -> (V, F, mat, M)
        (the vertices once, a 4x4 per frame)."""
        self.labels.append(label)
        for name, (V, F, mat, M) in (rigid or {}).items():
            if name not in self.rigid:
                self.rigid[name] = dict(F=np.asarray(F, np.int32), mat=mat, V=np.asarray(V, np.float32), frames=[])
            self.rigid[name]["frames"].append(np.asarray(M, np.float32))
        for name, (V, F, mat, UV) in objects.items():
            if name not in self.obj:
                self.obj[name] = dict(F=np.asarray(F, np.int32), mat=mat, UV=UV, frames=[])
            self.obj[name]["frames"].append(np.asarray(V, np.float32))
        for name, (pts, w) in (lines or {}).items():
            if name not in self.lines:
                self.lines[name] = dict(width=w, frames=[])
            self.lines[name]["frames"].append(np.asarray(pts, np.float32))

    def save(self, path):
        arr = {"objects": np.array(list(self.obj) + list(self.rigid)), "views": np.array(json.dumps(self.views)),
               "frames": np.array(self.labels), "tex_dir": np.array(self.tex_dir),
               "resolution": np.array(self.resolution)}
        for name, o in self.obj.items():
            n = len(o["frames"])
            assert n == len(self.labels), (name, n, len(self.labels))
            arr[f"F_{name}"] = o["F"]
            arr[f"V_{name}"] = np.stack(o["frames"])
            arr[f"mat_{name}"] = np.array(o["mat"])
            if o["UV"] is not None:
                arr[f"UV_{name}"] = np.asarray(o["UV"], np.float32)
        for name, o in self.rigid.items():
            assert len(o["frames"]) == len(self.labels), (name, len(o["frames"]))
            arr[f"F_{name}"] = o["F"]
            arr[f"V_{name}"] = o["V"]
            arr[f"M_{name}"] = np.stack(o["frames"])
            arr[f"mat_{name}"] = np.array(o["mat"])
        if self.lines:
            arr["lines"] = np.array(list(self.lines))
            for name, ln in self.lines.items():
                m = max(len(p) for p in ln["frames"])
                # pad every frame to the same point count (repeat the last point)
                fr = [np.concatenate([p, np.repeat(p[-1:], m - len(p), 0)]) for p in ln["frames"]]
                arr[f"L_{name}"] = np.stack(fr)
                arr[f"W_{name}"] = np.array(ln["width"])
        os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
        np.savez_compressed(path, **arr)


def rod_objects(rod, M, bend=None):
    """The rod's parts placed by M (world_from_rod 4x4)."""
    out = {}
    posed = rod.posed(bend)
    for name, V in posed.items():
        fin = name.split("_", 1)[1] if "_" in name else name
        Vw = V @ M[:3, :3].T + M[:3, 3]
        out["rod_" + name] = (Vw, rod.parts[name][1], ROD_FINISH.get(fin, "seat"), None)
    return out


def family_finish(fin):
    """A render finish for a family reel's material name (<finish>_<rgb hex>): the nearest of anim_render's."""
    kind, _, hx = fin.rpartition("_")
    try:
        lum = sum(int(hx[i:i + 2], 16) for i in (0, 2, 4)) / (3 * 255.0)
        warm = int(hx[0:2], 16) > int(hx[4:6], 16) + 30
    except ValueError:
        kind, lum, warm = fin, 0.2, False
    if kind in ("eva", "rubber"):
        return "rubber"
    if kind == "graphite" or kind.startswith("satin_plastic"):
        return "graphite"
    if kind == "polished":
        return "steel"
    if kind == "brushed":
        return "satin"
    return "copper" if warm and lum > 0.3 else ("steel" if lum > 0.6 else "gunmetal")


def reel_objects(reel, M, theta=0.0, bail=0.0, drag=0.0):
    out = {}
    fins = getattr(reel, "finish", None)
    for key, V in reel.posed(theta, bail, drag).items():
        Vw = V @ M[:3, :3].T + M[:3, 3]
        mat = family_finish(fins[key]) if fins else REEL_FINISH.get(key, "gunmetal")
        out["reel_" + key] = (Vw, reel.parts[key][1], mat, None)
    return out


def subset_faces(F, keep):
    """Faces whose three vertices are all in `keep` (bool mask), re-indexed; and the vertex ids kept."""
    ids = np.where(keep)[0]
    remap = -np.ones(len(keep), np.int64)
    remap[ids] = np.arange(len(ids))
    ok = keep[F].all(1)
    return remap[F[ok]], ids

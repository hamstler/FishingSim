"""Renders of a catalogue reel built by build_family.py (Blender, headless, through the heavy queue):

    blender -b --factory-startup --python tools/equipment_factory/cad/family_render.py -- PARTS_DIR OUT_DIR
        [--views side_r,front,q34,...] [--res 1600x1200] [--samples 96] [--prefix x_] [--look clay|pbr]
        [--up -z|+z] [--wire] [--zoom 1.5]

The same studio rig (efactory.studio) and materials (efactory.mat) as cad/clay.py, which is the V0.4 benchmark's
renderer and stays untouched; the difference is that each part's finish comes from parts.json ("finish": kind,
colour, roughness, axis), so every family carries its own palette. clay = one neutral matt grey (geometry only).
--up: which generator axis points up in the picture (-z: the reel stands on its foot like a spinning reel's product
photo; +z: the foot down, a baitcaster or centrepin sitting on the rod)."""
import json
import math
import os
import sys

import bpy
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from efactory.studio import Studio, frame_distance, setup_render  # noqa: E402

MM = 0.001
VIEWS = {
    "side_r": (1, 0, 0), "side_l": (-1, 0, 0), "front": (0, 1, 0), "back": (0, -1, 0), "top": (0, 0, -1),
    "foot": (0, 0, 1), "q34": (0.75, 0.55, -0.42), "q34_back": (-0.7, -0.6, -0.35), "q34_low": (0.8, 0.45, 0.3),
    "q34_l": (-0.75, 0.55, -0.42), "q34_r_back": (0.7, -0.6, -0.35),
}


def args():
    a = sys.argv[sys.argv.index("--") + 1:]
    o = {"views": "side_r,front,back,top,q34", "res": "1600x1200", "samples": 96, "prefix": "", "look": "clay",
         "up": "-z", "wire": False, "frame": None, "zoom": 1.0}
    pos = []
    i = 0
    while i < len(a):
        if a[i] == "--wire":
            o["wire"] = True
            i += 1
        elif a[i].startswith("--"):
            o[a[i][2:]] = a[i + 1]
            i += 2
        else:
            pos.append(a[i])
            i += 1
    o["src"], o["out"] = pos[0], pos[1]
    return o


def clay_material(name="Clay", grey=0.42):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (grey, grey, grey, 1)
    b.inputs["Roughness"].default_value = 0.55
    return m


def finish_material(f, name):
    from efactory import mat as M
    if not f:
        return None
    k, c = f["kind"], tuple(f["colour"])
    r = f.get("rough", 0.3)
    if k == "anodized":
        return M.anodized(c, name, r, f.get("axis", "Y"), turned=f.get("turned", True))
    if k == "polished":
        return M.polished(c, name, r)
    if k == "brushed":
        return M.brushed(c, name, r, f.get("axis", "X"))
    if k == "graphite":
        return M.graphite_satin(c, name)
    if k == "satin_plastic":
        return M.satin_plastic(c, name, r)
    if k == "rubber":
        return M.rubber(c, name)
    if k == "eva":
        return M.eva(c, name)
    if k == "cork":
        return M.eva(c, name)
    raise ValueError(k)


def main():
    o = args()
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob)
    rx, ry = (int(v) for v in o["res"].split("x"))
    setup_render(int(o["samples"]), (rx, ry))
    meta = json.load(open(os.path.join(o["src"], "parts.json"), encoding="utf-8"))
    clay = clay_material()
    cache = {}
    obs = []
    for name in sorted(k for k in meta if not k.startswith("_")):
        before = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=os.path.join(o["src"], name + ".glb"))
        new = [x for x in bpy.data.objects if x not in before and x.type == 'MESH']
        if not new:
            continue
        bpy.ops.object.select_all(action='DESELECT')
        for x in new:
            x.select_set(True)
        bpy.context.view_layer.objects.active = new[0]
        if len(new) > 1:
            bpy.ops.object.join()
        ob = bpy.context.view_layer.objects.active
        bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
        ob.name = name
        ob.data.materials.clear()
        mt = clay
        if o["look"] == "pbr":
            f = meta[name].get("finish")
            key = json.dumps(f, sort_keys=True)
            if key not in cache:
                cache[key] = finish_material(f, name + "_mat") or clay
            mt = cache[key]
        ob.data.materials.append(mt)
        for p in ob.data.polygons:
            p.use_smooth = True
        obs.append(ob)
    for x in list(bpy.data.objects):
        if x.type == 'EMPTY':
            bpy.data.objects.remove(x)
    tris = sum(sum(len(p.vertices) - 2 for p in ob.data.polygons) for ob in obs)
    print("[render] %d parts, %d triangles" % (len(obs), tris))
    if o["wire"]:
        wm = clay_material("Wire", 0.02)
        for ob in obs:
            mod = ob.modifiers.new("wire", 'WIREFRAME')
            mod.thickness = 0.00006
            mod.use_replace = False
            mod.material_offset = 1
            ob.data.materials.append(wm)
    lo = Vector((1e9, 1e9, 1e9))
    hi = -lo
    for ob in obs:
        for c in ob.bound_box:
            w = ob.matrix_world @ Vector(c)
            lo = Vector(map(min, lo, w))
            hi = Vector(map(max, hi, w))
    centre, radius = (lo + hi) / 2, (hi - lo).length / 2
    if o.get("frame"):
        f = [float(t) for t in o["frame"].split("/")]
        centre, radius = Vector(f[:3]) * MM, f[3] * MM
    st = Studio()
    up = (0, 0, -1) if o["up"] == "-z" else (0, 0, 1)
    for v in [v for v in o["views"].split(",") if v]:
        if v.startswith("macro:"):
            _, nm, tgt, d, r = v.split(":")
            tgt = Vector([float(t) for t in tgt.split("/")])
            d = Vector([float(t) for t in d.split("/")])
            dist = frame_distance(float(r) * MM, 85.0, aspect=ry / rx)
            st.shoot(os.path.join(o["out"], "%s%s.png" % (o["prefix"], nm)), tgt, d, dist, 85.0,
                     up if abs(d.normalized().z) < 0.95 else (0, 1, 0))
            continue
        d = Vector(VIEWS[v])
        if o["up"] == "+z":
            d = Vector((d.x, d.y, -d.z))
        dist = frame_distance(radius, 85.0, aspect=ry / rx) / float(o["zoom"])
        u = up if abs(d.normalized().z) < 0.95 else (0, 1, 0)
        st.shoot(os.path.join(o["out"], "%s%s.png" % (o["prefix"], v)), centre / MM, tuple(d), dist, 85.0, u)


main()

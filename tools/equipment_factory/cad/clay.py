"""Clay control renders of the B-rep parts (Blender, headless, through the heavy queue):

    blender -b --factory-startup --python tools/equipment_factory/cad/clay.py -- PARTS_DIR OUT_DIR
        [--parts Body,CoverL] [--views side_r,front,...] [--res 1600x1200] [--samples 96] [--prefix body_]
        [--wire] [--explode MM]

One uniform grey material (no colours, markings or textures), the studio rig of efactory.studio. The reel stands on
its foot like a product photo (picture up = away from the foot = -Z of the generator's frame).
--wire adds a wireframe pass of the tessellation (shows the triangle density the GLB will carry).
--explode moves each part out along its pivot's axis by MM (parts.json "explode" direction)."""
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
    # name: (direction from the target to the camera in the generator's frame, lens)
    "side_r": ((1, 0, 0), 85),           # crank-free side (+X)
    "side_l": ((-1, 0, 0), 85),          # crank side
    "front": ((0, 1, 0), 85),
    "back": ((0, -1, 0), 85),
    "top": ((0, 0, -1), 85),             # from away from the foot (the reel's underside when fishing)
    "foot": ((0, 0, 1), 85),
    "q34": ((0.75, 0.55, -0.42), 85),
    "q34_back": ((-0.7, -0.6, -0.35), 85),
    "q34_low": ((0.8, 0.45, 0.3), 85),
}


def args():
    a = sys.argv[sys.argv.index("--") + 1:]
    o = {"parts": None, "views": "side_r,front,back,top,q34", "res": "1600x1200", "samples": 96, "prefix": "",
         "wire": False, "explode": 0.0, "macro": None}
    pos = []
    i = 0
    while i < len(a):
        if a[i].startswith("--"):
            k = a[i][2:]
            if k == "wire":
                o["wire"] = True
                i += 1
                continue
            o[k] = a[i + 1]
            i += 2
        else:
            pos.append(a[i])
            i += 1
    o["src"], o["out"] = pos[0], pos[1]
    return o


# exploded view: each part's direction (generator frame) times --explode mm
EXPLODE = {"Spool": (0, 1.0, 0), "DragKnob": (0, 1.9, 0), "Rotor": (0, 0.45, 0), "Bail": (0, 0.45, -0.5),
           "Roller": (0.35, 0.45, -0.5), "Crank": (-0.7, 0, 0), "Knob": (-1.1, 0, 0), "CoverL": (-0.35, 0, 0),
           "CoverR": (0.35, 0, 0)}


def clay_material(name="Clay", grey=0.42):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (grey, grey, grey, 1)
    b.inputs["Roughness"].default_value = 0.48
    b.inputs["Metallic"].default_value = 0.0
    try:
        b.inputs["Specular IOR Level"].default_value = 0.45
    except KeyError:
        pass
    return m


def wire_material():
    m = bpy.data.materials.new("Wire")
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (0.03, 0.03, 0.035, 1)
    b.inputs["Roughness"].default_value = 0.8
    return m


def weld_and_shade(ob, angle_deg=40.0):
    """OCC writes every B-rep face as its own triangle patch with its own normals, and boolean-trimmed faces carry
    sliver triangles whose interpolated normals streak. Weld the patches, drop the imported normals and let the
    mesh shade smooth with sharp edges only where faces meet at more than angle_deg (real crease lines)."""
    import bmesh
    me = ob.data
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6)
    bmesh.ops.dissolve_degenerate(bm, edges=bm.edges, dist=1e-6)
    bm.to_mesh(me)
    bm.free()
    if me.has_custom_normals:
        bpy.context.view_layer.objects.active = ob
        bpy.ops.mesh.customdata_custom_splitnormals_clear()
    for p in me.polygons:
        p.use_smooth = True
    lim = math.radians(angle_deg)
    for e in me.edges:
        e.use_edge_sharp = False
    import bmesh as _b
    bm = _b.new()
    bm.from_mesh(me)
    for e in bm.edges:
        if len(e.link_faces) == 2 and e.calc_face_angle(0.0) > lim:
            e.smooth = False
    bm.to_mesh(me)
    bm.free()


def import_parts(src, names, explode):
    meta = json.load(open(os.path.join(src, "parts.json")))
    clay = clay_material()
    line_clay = clay_material("ClayLine", 0.16)      # the wound line a darker grey (value only, no colour)
    obs = []
    for name in sorted(k for k in meta if not k.startswith("_")):
        if names and name not in names:
            continue
        before = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=os.path.join(src, name + ".glb"))
        new = [o for o in bpy.data.objects if o not in before and o.type == 'MESH']
        if not new:
            continue
        bpy.ops.object.select_all(action='DESELECT')
        for o in new:
            o.select_set(True)
        bpy.context.view_layer.objects.active = new[0]
        if len(new) > 1:
            bpy.ops.object.join()
        ob = bpy.context.view_layer.objects.active
        # cad/glb.py writes (x, z, -y) in metres and Blender's importer turns it back: the frame round-trips
        bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
        ob.name = name
        ob.data.materials.clear()
        ob.data.materials.append(line_clay if name.startswith("Line") else clay)
        weld_and_shade(ob)
        ex = meta[name].get("explode") or EXPLODE.get(name) or (EXPLODE["Spool"] if name.startswith("Line") else None)
        if explode and ex:
            ob.location = Vector(ex) * explode * MM
        obs.append(ob)
    # drop the empties the importer made
    for o in list(bpy.data.objects):
        if o.type == 'EMPTY':
            bpy.data.objects.remove(o)
    return obs, meta


def add_wire(obs):
    wm = wire_material()
    for ob in obs:
        mod = ob.modifiers.new("wire", 'WIREFRAME')
        mod.thickness = 0.00006
        mod.use_replace = False
        mod.use_even_offset = False
        mod.material_offset = 1
        ob.data.materials.append(wm)


def bounds(obs):
    lo = Vector((1e9, 1e9, 1e9))
    hi = -lo
    for ob in obs:
        for c in ob.bound_box:
            w = ob.matrix_world @ Vector(c)
            lo = Vector(map(min, lo, w))
            hi = Vector(map(max, hi, w))
    return lo, hi


def main():
    o = args()
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob)
    rx, ry = (int(v) for v in o["res"].split("x"))
    setup_render(int(o["samples"]), (rx, ry))
    names = set(o["parts"].split(",")) if o["parts"] else None
    obs, meta = import_parts(o["src"], names, float(o["explode"]))
    tris = sum(sum(len(p.vertices) - 2 for p in ob.data.polygons) for ob in obs)
    print("[clay] parts %s, %d triangles" % ([ob.name for ob in obs], tris))
    for ob in obs:
        lo, hi = bounds([ob])
        print("[clay]   %-10s %s .. %s mm" % (ob.name, tuple(round(v / MM, 1) for v in lo),
                                              tuple(round(v / MM, 1) for v in hi)))
    if o["wire"]:
        add_wire(obs)
    lo, hi = bounds(obs)
    centre = (lo + hi) / 2
    radius = (hi - lo).length / 2
    st = Studio()
    up = (0, 0, -1)
    views = [v for v in o["views"].split(",") if v]
    for v in views:
        if v.startswith("macro:"):
            # macro:name:x/y/z:dx/dy/dz:radius_mm (slashes: the view list itself is comma separated)
            _, nm, tgt, d, r = v.split(":")
            tgt = Vector([float(t) for t in tgt.split("/")]) * MM
            d = Vector([float(t) for t in d.split("/")])
            dist = frame_distance(float(r) * MM, 85.0, aspect=ry / rx)
            st.shoot(os.path.join(o["out"], "%s%s.png" % (o["prefix"], nm)), tgt / MM, d, dist, 85.0,
                     up if abs(d.normalized().z) < 0.95 else (0, 1, 0))
            continue
        d, lens = VIEWS[v]
        dist = frame_distance(radius, lens, aspect=ry / rx)
        u = up if abs(Vector(d).normalized().z) < 0.95 else (0, 1, 0)
        st.shoot(os.path.join(o["out"], "%s%s.png" % (o["prefix"], v)), centre / MM, d, dist, lens, u)


main()

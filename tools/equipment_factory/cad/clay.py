"""Clay control renders of the B-rep parts (Blender, headless, through the heavy queue):

    blender -b --factory-startup --python tools/equipment_factory/cad/clay.py -- PARTS_DIR OUT_DIR
        [--parts Body,CoverL] [--views side_r,front,...] [--res 1600x1200] [--samples 96] [--prefix body_]
        [--wire] [--explode MM] [--look clay|glossy|zebra|pbr] [--normals occ|weld]

One uniform grey material (no colours, markings or textures), the studio rig of efactory.studio. The reel stands on
its foot like a product photo (picture up = away from the foot = -Z of the generator's frame).
--wire adds a wireframe pass of the tessellation (shows the triangle density the GLB will carry).
--explode moves each part out along its pivot's axis by MM (parts.json "explode" direction).
--look: clay = neutral matt grey (geometry); glossy = black lacquer under long strip lights (a reflection that bends
or breaks shows a curvature fault); zebra = stripes of the reflection vector (continuity: stripes that jump = G0,
kink = G1, flow smoothly = G2); pbr = the production materials.
--normals: occ (default) keeps the exact surface normals cad/glb.py writes from the B-rep; weld re-derives them by
welding the patches and averaging (V0.2's GLBs carry averaged normals, use weld for them)."""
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
         "wire": False, "explode": 0.0, "macro": None, "look": "clay", "normals": "occ", "frame": None}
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


# the wound line's look in PBR renders: colour, kind (mono/braid/fluoro), diameter mm (env CLAY_LINE=kind:diam:r/g/b)
_lv = os.environ.get("CLAY_LINE", "mono:0.16:0.62/0.66/0.6").split(":")
LINE_LOOK = (tuple(float(c) for c in _lv[2].split("/")), _lv[0], float(_lv[1]))

# exploded view: each part's direction (generator frame) times --explode mm
EXPLODE = {"Spool": (0, 1.0, 0), "DragKnob": (0, 1.9, 0), "Rotor": (0, 0.45, 0), "Bail": (0, 0.45, -0.5),
           "Roller": (0.35, 0.45, -0.5), "Crank": (-0.7, 0, 0), "Knob": (-1.1, 0, 0), "CoverL": (-0.35, 0, 0),
           "CoverR": (0.35, 0, 0), "SidePlate": (0.5, 0, 0), "Screws": (0.9, 0, 0), "RearProtector": (0, -0.4, -0.15),
           "BailWire": (0, 0.45, -0.5), "BailArm": (0.2, 0.45, -0.5), "BailHolder": (-0.2, 0.45, -0.5),
           "BailScrews": (0.5, 0.45, -0.5), "LineClip": (0.3, 1.0, 0)}


def glossy_material():
    """Black lacquer: a mirror-like dielectric; the strip lights draw long highlights whose shape shows curvature."""
    m = bpy.data.materials.new("Glossy")
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (0.012, 0.012, 0.013, 1)
    b.inputs["Roughness"].default_value = 0.035
    b.inputs["Metallic"].default_value = 0.0
    try:
        b.inputs["Specular IOR Level"].default_value = 0.8
    except KeyError:
        pass
    return m


def zebra_material(n=14.0):
    """Emission stripes from the world-space reflection vector (the classic surface-continuity check)."""
    m = bpy.data.materials.new("Zebra")
    m.use_nodes = True
    nt = m.node_tree
    for nd in list(nt.nodes):
        nt.nodes.remove(nd)
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    tc = nt.nodes.new('ShaderNodeTexCoord')
    sep = nt.nodes.new('ShaderNodeSeparateXYZ')
    nt.links.new(tc.outputs['Reflection'], sep.inputs[0])
    mul = nt.nodes.new('ShaderNodeMath')
    mul.operation = 'MULTIPLY'
    mul.inputs[1].default_value = n * math.pi
    nt.links.new(sep.outputs['X'], mul.inputs[0])
    sn = nt.nodes.new('ShaderNodeMath')
    sn.operation = 'SINE'
    nt.links.new(mul.outputs[0], sn.inputs[0])
    gt = nt.nodes.new('ShaderNodeMath')
    gt.operation = 'GREATER_THAN'
    gt.inputs[1].default_value = 0.0
    nt.links.new(sn.outputs[0], gt.inputs[0])
    mix = nt.nodes.new('ShaderNodeMix')
    mix.data_type = 'RGBA'
    nt.links.new(gt.outputs[0], mix.inputs['Factor'])
    mix.inputs['A'].default_value = (0.02, 0.02, 0.02, 1)
    mix.inputs['B'].default_value = (0.95, 0.95, 0.95, 1)
    em = nt.nodes.new('ShaderNodeEmission')
    nt.links.new(mix.outputs['Result'], em.inputs['Color'])
    nt.links.new(em.outputs[0], out.inputs['Surface'])
    return m


def inspection_world():
    """Glossy look: a black world (reflections show only the strips), mid-dark grey behind the part."""
    w = bpy.context.scene.world
    nt = w.node_tree
    for nd in nt.nodes:
        if nd.type == 'BACKGROUND' and abs(nd.inputs['Strength'].default_value - 0.6) < 1e-3:
            nd.inputs['Strength'].default_value = 0.0
    cam_bgs = [nd for nd in nt.nodes if nd.type == 'BACKGROUND' and abs(nd.inputs['Strength'].default_value - 1.0) < 1e-3]
    for nd in cam_bgs:
        nd.inputs['Color'].default_value = (0.11, 0.115, 0.12, 1)


def strip_rig(centre, radius):
    """Long thin rectangular lights over the part, parallel to the spool axis, plus two low side strips: their
    reflections run as bands across every surface (an automotive light tunnel)."""
    obs = []
    d = max(0.18, radius * 3.2)
    for i, a in enumerate((-60, -36, -12, 12, 36, 60, 105, -105)):
        ld = bpy.data.lights.new("Strip%d" % i, 'AREA')
        ld.shape = 'RECTANGLE'
        ld.size = 0.012 * d / 0.18
        ld.size_y = 1.6 * d
        ld.energy = 9.0 * (d / 0.18) ** 2
        ob = bpy.data.objects.new(ld.name, ld)
        bpy.context.scene.collection.objects.link(ob)
        ob.visible_camera = False
        r = math.radians(a)
        # in the X-Z plane round the spool axis (Y); "up" in the picture is -Z
        pos = centre + Vector((d * math.sin(r), 0.0, -d * math.cos(r)))
        ob.location = pos
        dirv = (centre - pos).normalized()
        ob.rotation_euler = dirv.to_track_quat('-Z', 'Y').to_euler()
        obs.append(ob)
    return obs


def pbr_library():
    """The KAMINARI RAIDEN finishes (efactory.mat): what each part is made of and how it was finished."""
    from efactory import mat as M
    gun = (0.055, 0.058, 0.064)
    copper = (0.56, 0.24, 0.12)
    lib = {
        'Body': M.anodized(gun, 'Body_AnodizedCast', 0.34, 'X', turned=False),
        'SidePlate': M.anodized(gun, 'SidePlate_AnodizedMachined', 0.28, 'X', turned=True),
        'RearProtector': M.satin_plastic((0.03, 0.031, 0.034), 'Protector_PA66', 0.55),
        'Screws': M.polished((0.8, 0.8, 0.82), 'Screw_Stainless', 0.12),
        'Rotor': M.graphite_satin((0.032, 0.034, 0.038), 'Rotor_CarbonComposite'),
        'Spool': M.anodized(copper, 'Spool_AnodizedMachined', 0.26, 'Y', turned=True),
        'DragKnob': M.anodized((0.045, 0.046, 0.05), 'Drag_AnodizedKnurled', 0.3, 'Y', turned=True),
        'Bail': M.anodized(gun, 'BailArm_Anodized', 0.3, 'X', turned=False),
        'BailArm': M.anodized(gun, 'BailArm_Anodized', 0.3, 'X', turned=False),
        'BailHolder': M.anodized(gun, 'BailHolder_Anodized', 0.3, 'X', turned=False),
        'BailWire': M.polished((0.82, 0.82, 0.84), 'BailWire_Stainless', 0.08),
        'BailScrews': M.polished((0.8, 0.8, 0.82), 'BailScrew_Stainless', 0.12),
        'Roller': M.polished((0.86, 0.86, 0.88), 'Roller_TiN', 0.06),
        'Crank': M.brushed((0.55, 0.56, 0.58), 'Crank_MachinedAlu', 0.22, 'X'),
        'Knob': M.eva((0.04, 0.04, 0.043), 'Knob_EVA'),
        'LineClip': M.rubber((0.05, 0.05, 0.055), 'LineClip_Elastomer'),
    }
    return lib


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


def import_parts(src, names, explode, look="clay", normals="occ"):
    meta = json.load(open(os.path.join(src, "parts.json")))
    clay = clay_material()
    line_clay = clay_material("ClayLine", 0.16)      # the wound line a darker grey (value only, no colour)
    if look == "glossy":
        clay = line_clay = glossy_material()
    elif look == "zebra":
        clay = line_clay = zebra_material()
    lib = pbr_library() if look == "pbr" else {}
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
        if look == "pbr":
            from efactory import mat as M
            if name.startswith("Line"):
                lib.setdefault("_line", M.wound_line(LINE_LOOK[0], LINE_LOOK[1], LINE_LOOK[2], "Line_Wound"))
                ob.data.materials.append(lib["_line"])
            else:
                ob.data.materials.append(lib.get(name, clay))
        else:
            ob.data.materials.append(line_clay if name.startswith("Line") else clay)
        if normals == "weld":
            weld_and_shade(ob)
        else:
            for p in ob.data.polygons:
                p.use_smooth = True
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
    obs, meta = import_parts(o["src"], names, float(o["explode"]), o["look"], o["normals"])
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
    if o.get("frame"):
        # a fixed framing (cx/cy/cz/radius, mm): identical cameras for comparisons between versions
        f = [float(t) for t in o["frame"].split("/")]
        centre, radius = Vector(f[:3]) * MM, f[3] * MM
    print("[clay] frame %s / %.1f mm" % (tuple(round(v / MM, 2) for v in centre), radius / MM))
    st = Studio()
    if o["look"] in ("glossy", "zebra"):
        st.power = [0.0, 0.0, 0.0, 0.0]
        inspection_world()
        if o["look"] == "glossy":
            strip_rig(centre, radius)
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

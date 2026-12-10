"""Clay control renders of a rod's B-rep parts (Blender, headless, through the heavy queue):

    blender -b --factory-startup --python tools/equipment_factory/cad/rod_clay.py -- BUILD_DIR OUT_DIR
        [--shots full_side,handle_q34,...] [--samples 96] [--prefix v01_] [--wire]

BUILD_DIR is rod_build.py's output (parts/*.glb, parts/parts.json, <id>.json). One uniform grey material, the studio
of efactory.studio. The rod lies along +X (butt left), the guides and the reel side down (-Z), like a product photo.
Shot targets are given in the rod's own frame (RodRig, mm) and read from <id>.json (guides, mounts)."""
import glob
import json
import math
import os
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from efactory.studio import Studio, setup_render  # noqa: E402

MM = 0.001
# glTF import gives Blender (x, -z, y) of the rig frame; this turns it into (y, -x, z): the rod along +X, guides down
TURN = Matrix(((0, 0, 1, 0), (-1, 0, 0, 0), (0, -1, 0, 0), (0, 0, 0, 1)))


def rig(p):
    """A rig-frame point (mm) -> Blender (mm)."""
    return Vector((p[1], -p[0], p[2]))


def args():
    a = sys.argv[sys.argv.index("--") + 1:]
    o = {"shots": "", "samples": 96, "prefix": "", "wire": False, "game": False, "bend": "0", "lod": "", "look": False}
    pos = []
    i = 0
    while i < len(a):
        if a[i] in ("--wire", "--game", "--look"):
            o[a[i][2:]] = True
            i += 1
        elif a[i].startswith("--"):
            o[a[i][2:]] = a[i + 1]
            i += 2
        else:
            pos.append(a[i])
            i += 1
    o["src"], o["out"] = pos[0], pos[1]
    return o


def clay_material(name, grey, rough=0.48):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (grey, grey, grey, 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = 0.0
    try:
        b.inputs["Specular IOR Level"].default_value = 0.45
    except KeyError:
        pass
    return m


def weld_and_shade(ob, angle_deg=40.0):
    """As cad/clay.py: weld OCC's face patches, recompute normals, sharp only where faces meet above angle_deg."""
    me = ob.data
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-7)
    bmesh.ops.dissolve_degenerate(bm, edges=bm.edges, dist=1e-8)
    lim = math.radians(angle_deg)
    for e in bm.edges:
        e.smooth = not (len(e.link_faces) == 2 and e.calc_face_angle(0.0) > lim)
    for f in bm.faces:
        f.smooth = True
    bm.to_mesh(me)
    bm.free()
    if me.has_custom_normals:
        bpy.context.view_layer.objects.active = ob
        bpy.ops.mesh.customdata_custom_splitnormals_clear()


# --look: a colour preview (flat PBR values per factory material, a procedural bump for cork), NOT the materials stage
LOOK = {
    "blank": dict(color=(0.018, 0.020, 0.024), rough=0.32, metal=0.0, coat=1.0, coat_rough=0.04),
    "cork": dict(color=(0.48, 0.33, 0.19), rough=0.78, metal=0.0, bump=("cork", 0.35)),
    "seat": dict(color=(0.030, 0.031, 0.034), rough=0.45, metal=0.0),
    "metal_alu": dict(color=(0.12, 0.33, 0.36), rough=0.28, metal=1.0),
    "metal_frame": dict(color=(0.62, 0.63, 0.65), rough=0.18, metal=1.0),
    "ceramic": dict(color=(0.10, 0.10, 0.11), rough=0.08, metal=0.0, coat=1.0, coat_rough=0.02),
    "thread": dict(color=(0.010, 0.025, 0.060), rough=0.35, metal=0.0, coat=1.0, coat_rough=0.03),
    "thread_trim": dict(color=(0.10, 0.55, 0.52), rough=0.30, metal=0.6, coat=1.0, coat_rough=0.03),
    "epoxy": dict(color=(0.9, 0.9, 0.88), rough=0.03, metal=0.0, transmission=1.0),
    "rubber": dict(color=(0.020, 0.020, 0.022), rough=0.85, metal=0.0),
}


def look_material(key):
    name = "Look_" + key
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    v = LOOK.get(key, dict(color=(0.5, 0.5, 0.5), rough=0.5, metal=0.0))
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*v["color"], 1)
    b.inputs["Roughness"].default_value = v["rough"]
    b.inputs["Metallic"].default_value = v["metal"]
    for k_in, k in (("Coat Weight", "coat"), ("Coat Roughness", "coat_rough"), ("Transmission Weight", "transmission")):
        if k in v:
            try:
                b.inputs[k_in].default_value = v[k]
            except KeyError:
                pass
    if "bump" in v:
        # cork granules: fine Voronoi pits over a noise mottle, in object space (mm-sized cells)
        tc = nt.nodes.new("ShaderNodeTexCoord")
        vor = nt.nodes.new("ShaderNodeTexVoronoi")
        vor.inputs["Scale"].default_value = 900.0
        noi = nt.nodes.new("ShaderNodeTexNoise")
        noi.inputs["Scale"].default_value = 260.0
        mix = nt.nodes.new("ShaderNodeMath")
        mix.operation = 'MULTIPLY_ADD'
        mix.inputs[1].default_value = 0.6
        bump = nt.nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = v["bump"][1]
        bump.inputs["Distance"].default_value = 0.0004
        nt.links.new(tc.outputs["Object"], vor.inputs["Vector"])
        nt.links.new(tc.outputs["Object"], noi.inputs["Vector"])
        nt.links.new(vor.outputs["Distance"], mix.inputs[0])
        nt.links.new(noi.outputs["Fac"], mix.inputs[2])
        nt.links.new(mix.outputs[0], bump.inputs["Height"])
        nt.links.new(bump.outputs["Normal"], b.inputs["Normal"])
        # mottled colour
        ramp = nt.nodes.new("ShaderNodeValToRGB")
        ramp.color_ramp.elements[0].color = (v["color"][0] * 0.62, v["color"][1] * 0.6, v["color"][2] * 0.55, 1)
        ramp.color_ramp.elements[1].color = (min(1, v["color"][0] * 1.18), min(1, v["color"][1] * 1.15), v["color"][2], 1)
        nt.links.new(noi.outputs["Fac"], ramp.inputs["Fac"])
        nt.links.new(ramp.outputs["Color"], b.inputs["Base Color"])
    return m


def import_parts(src, look=False):
    meta = json.load(open(os.path.join(src, "parts", "parts.json")))
    clay = clay_material("Clay", 0.42)
    obs = []
    for name in sorted(k for k in meta if not k.startswith("_")):
        before = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=os.path.join(src, "parts", name + ".glb"))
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
        bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
        ob.data.transform(TURN)
        ob.name = name
        ob.data.materials.clear()
        ob.data.materials.append(look_material(meta[name]["material"]) if look else clay)
        if ob.data.has_custom_normals:
            # the part GLBs carry normals taken from the B-rep surfaces (rod_build.tessellate): show those, as the
            # game will; recomputing them from OCC's long thin triangles is what drew lumps on the whippings
            for f in ob.data.polygons:
                f.use_smooth = True
        else:
            weld_and_shade(ob)
        obs.append(ob)
    for o in list(bpy.data.objects):
        if o.type == 'EMPTY':
            bpy.data.objects.remove(o)
    return obs, meta


def import_game(src, info, bend_deg, lod=""):
    """The game GLB itself (as the game gets it): checks the node tree and the mounts, and bends it by turning each
    section's node about its joint (bend_deg per joint, chained like RodBendModel's joints) to show that the guides
    and whippings ride with their sections."""
    path = os.path.join(src, info["id"] + ("_lod%s" % lod if lod else "") + ".glb")
    bpy.ops.import_scene.gltf(filepath=path)
    clay = clay_material("Clay", 0.42)
    root = [o for o in bpy.data.objects if o.parent is None and o.type == 'EMPTY' and o.name.startswith("rod_")][0]
    names = sorted(o.name for o in root.children)
    print("[rod_clay] game GLB root %s children %s" % (root.name, names))
    sec = info["section_length_mm"] * MM
    b = math.radians(float(bend_deg))
    M = None
    for i in range(10):
        seg = bpy.data.objects["Seg%d" % i]
        if M is None:
            M = seg.matrix_local.copy() @ Matrix.Rotation(b, 4, 'X')
        else:
            M = M @ Matrix.Translation((0, 0, sec)) @ Matrix.Rotation(b, 4, 'X')
        seg.matrix_local = M
    bpy.context.view_layer.update()
    # mounts: world positions back in the rig frame (mm), against the JSON
    worst = 0.0
    for ob in bpy.data.objects:
        if ob.type == 'EMPTY' and ob.name in info["mounts_m"] and float(bend_deg) == 0:
            w = ob.matrix_world.translation
            rigp = (w.x / MM, w.z / MM, -w.y / MM)
            want = [v * 1000 for v in info["mounts_m"][ob.name]]
            err = max(abs(a - c) for a, c in zip(rigp, want))
            worst = max(worst, err)
            print("[rod_clay] mount %-16s rig %s json %s err %.3f mm" % (ob.name, tuple(round(v, 2) for v in rigp),
                                                                        tuple(round(v, 2) for v in want), err))
    print("[rod_clay] mounts worst error %.4f mm" % worst)
    turn = bpy.data.objects.new("Turn", None)
    bpy.context.scene.collection.objects.link(turn)
    turn.matrix_world = TURN
    root.parent = turn
    obs = [o for o in bpy.data.objects if o.type == 'MESH']
    for ob in obs:
        ob.data.materials.clear()
        ob.data.materials.append(clay)
    print("[rod_clay] game meshes %d, triangles %d" % (len(obs), sum(len(o.data.polygons) for o in obs)))
    return obs


def add_wire(obs, thickness_m):
    wm = bpy.data.materials.get("Wire") or clay_material("Wire", 0.03, 0.8)
    for ob in obs:
        mod = ob.modifiers.new("wire", 'WIREFRAME')
        mod.thickness = thickness_m
        mod.use_replace = False
        mod.use_even_offset = False
        mod.material_offset = 1
        ob.data.materials.append(wm)


def shots(info):
    """name: (rig target mm, direction from target to camera (Blender), half-width of the frame mm, resolution)."""
    g = {str(x["index"]): x for x in info["guides"]}
    m = {k: [v * 1000 for v in p] for k, p in info["mounts_m"].items()}
    L, butt = info["length_mm"], info["frame"]["butt_y"]
    mid = butt + L / 2
    g0, g4, g6, gt = g["0"], g["4"], g["6"], g["tip"]
    S = {
        "full_side": ((0, mid, -20), (0, -1, 0), L * 0.53, (3600, 800)),
        "bent_side": ((0, mid - 250, -520), (0, -1, 0), L * 0.47, (3000, 1500)),
        "full_q34": ((0, mid, -20), (-0.35, -1, 0.42), L * 0.5, (3600, 1100)),
        "handle_side": ((0, -40, -10), (0, -1, 0), 330, (2400, 1000)),
        "handle_q34_below": ((0, -40, -10), (0.35, -0.8, -0.5), 320, (2400, 1100)),
        "seat_q34": ((0, 95, -8), (0.35, -0.75, -0.55), 72, (1600, 1200)),
        "seat_top": ((0, 95, 4), (-0.25, -0.45, 0.85), 70, (1600, 1200)),
        "nut_thread": ((0, 38, -2), (0.15, -1, -0.25), 24, (1600, 1200)),
        "hood_mouth": ((0, 121, -11), (-0.75, -0.45, -0.5), 20, (1600, 1200)),
        "stripper": ((0, g0["y"] - 4, g0["centre_z"] * 0.55), (0.45, -0.85, -0.25), 30, (1600, 1200)),
        "stripper_front": ((0, g0["y"], g0["centre_z"] * 0.55), (1, -0.08, -0.05), 26, (1600, 1200)),
        "guide_whip": ((0, g4["y"] - 6, g4["centre_z"] * 0.5), (0.3, -0.9, -0.42), 11, (1600, 1200)),
        "guide_small_side": ((0, g6["y"] - 3.5, g6["centre_z"] * 0.5), (0, -1, 0), 9, (1600, 1200)),
        "tip_top": ((0, gt["y"] - 3, gt["centre_z"] * 0.5), (0.5, -0.8, -0.3), 7.5, (1600, 1200)),
        "ferrule": ((0, m["FerruleFemale"][1] + 6, 0), (0.25, -1, 0.25), 22, (1600, 1200)),
        "butt_cap": ((0, -322, 0), (-0.8, -0.5, -0.3), 20, (1600, 1200)),
        "hook_keeper": ((0, 266, -6), (0.35, -0.85, -0.4), 10, (1600, 1200)),
    }
    return S


def main():
    o = args()
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob)
    info = json.load(open([f for f in glob.glob(os.path.join(o["src"], "*.json")) if not f.endswith("parts.json")][0]))
    obs = import_game(o["src"], info, o["bend"], o["lod"]) if o["game"] else import_parts(o["src"], o["look"])[0]
    print("[rod_clay] %d parts, %d triangles" % (len(obs), sum(len(ob.data.polygons) for ob in obs)))
    S = shots(info)
    want = [s for s in o["shots"].split(",") if s] or list(S)
    st = Studio()
    for name in want:
        tgt, d, half, res = S[name]
        setup_render(int(o["samples"]), res)
        if o["wire"]:
            for ob in obs:
                for md in list(ob.modifiers):
                    ob.modifiers.remove(md)
            add_wire(obs, max(0.00002, half * MM * 0.0009))
        lens = 85.0
        hfov = math.atan(18.0 / lens)
        dist = half * MM * 1.08 / math.tan(hfov)
        dv = Vector(d).normalized()
        up = (0, 0, 1) if abs(dv.z) < 0.95 else (1, 0, 0)
        st.shoot(os.path.join(o["out"], "%s%s.png" % (o["prefix"], name)), rig(tgt), dv, dist, lens, up)


main()

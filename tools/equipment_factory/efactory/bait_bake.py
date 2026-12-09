"""Bakes a bait's Cycles look into game textures (Blender, inside bait_build's export).

The game's LOD of a bait is its master mesh collapsed to a budget; the master keeps the procedural Cycles material
(pores, specks, mucus, segment creases as bump). Per bait object:
  1. a fresh non-overlapping UV layout on the light mesh ("UVMap" = TEXCOORD_0), the motion layer kept as the second
     layer ("Motion" = TEXCOORD_1);
  2. selected-to-active bakes from the master onto the light mesh: base colour (diffuse colour only), tangent normal
     (the master's shape and its bump), roughness;
  3. roughness packed into a glTF ORM picture (R occlusion 1, G roughness, B metallic) and a glTF-safe material with the
     three pictures; the pictures are saved as PNG beside the GLB (textures/) and packed into it by the exporter.
"""
import os

import bmesh
import bpy
import numpy as np


def _gpu(sc):
    sc.render.engine = 'CYCLES'
    try:
        prefs = bpy.context.preferences.addons["cycles"].preferences
        for kind in ("OPTIX", "CUDA"):
            try:
                prefs.compute_device_type = kind
            except TypeError:
                continue
            prefs.get_devices()
            gpus = [d for d in prefs.devices if d.type == kind]
            if gpus:
                for d in prefs.devices:
                    d.use = d.type == kind
                sc.cycles.device = 'GPU'
                return kind
    except Exception:
        pass
    sc.cycles.device = 'CPU'
    return 'CPU'


def _uv_layout(low, margin=0.02):
    """UVMap = a new smart-projected layout; Motion (if any) copied back as the second layer."""
    me = low.data
    motion = None
    if "Motion" in me.uv_layers:
        lay = me.uv_layers["Motion"]
        motion = np.zeros(len(me.loops) * 2, np.float32)
        lay.data.foreach_get("uv", motion)
    while me.uv_layers:
        me.uv_layers.remove(me.uv_layers[0])
    me.uv_layers.new(name="UVMap")
    bpy.ops.object.select_all(action='DESELECT')
    low.select_set(True)
    bpy.context.view_layer.objects.active = low
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.smart_project(angle_limit=1.15, island_margin=margin, area_weight=0.0, correct_aspect=True,
                             scale_to_bounds=False)
    bpy.ops.uv.pack_islands(margin=margin, rotate=True)
    bpy.ops.object.mode_set(mode='OBJECT')
    if motion is not None:
        m = me.uv_layers.new(name="Motion")
        m.data.foreach_set("uv", motion)
    me.uv_layers.active = me.uv_layers["UVMap"]


def _image(name, px, colour):
    im = bpy.data.images.new(name, px, px, alpha=False)          # 8-bit: a 16-bit normal map was 0.7 MB
    im.colorspace_settings.name = 'sRGB' if colour else 'Non-Color'
    return im


def _bake_into(low, image, kind, sc, extrusion, ray):
    """Points every material slot of the light mesh at one image node, bakes one pass."""
    for m in low.data.materials:
        nt = m.node_tree
        n = nt.nodes.get("BakeTarget") or nt.nodes.new('ShaderNodeTexImage')
        n.name = "BakeTarget"
        n.image = image
        nt.nodes.active = n
    b = sc.render.bake
    b.use_selected_to_active = True
    b.cage_extrusion = extrusion
    b.max_ray_distance = ray
    b.margin = 6
    b.target = 'IMAGE_TEXTURES'
    if kind == 'DIFFUSE':
        b.use_pass_direct = False
        b.use_pass_indirect = False
        b.use_pass_color = True
        bpy.ops.object.bake(type='DIFFUSE', pass_filter={'COLOR'}, margin=6)
    elif kind == 'NORMAL':
        b.normal_space = 'TANGENT'
        bpy.ops.object.bake(type='NORMAL', normal_space='TANGENT', margin=6)
    else:
        bpy.ops.object.bake(type=kind, margin=6)


def bake(high, low, name, out_dir, px=512, samples=8, metallic=0.0):
    """high: the master object (Cycles material), low: the collapsed copy (same shape, same materials).
    Returns the glTF material put on low (all its faces), and the picture paths."""
    sc = bpy.context.scene
    _gpu(sc)
    sc.cycles.samples = samples
    sc.cycles.use_denoising = False
    _uv_layout(low)
    # bake materials on the light mesh: one copy per slot (the image node is added to it, not to the master's)
    low.data.materials.clear()
    bm_mat = bpy.data.materials.new(name + "_bakeslot")
    bm_mat.use_nodes = True
    low.data.materials.append(bm_mat)
    for p in low.data.polygons:
        p.material_index = 0
    size = max(high.dimensions)
    extrusion = max(size * 0.02, 0.00005)
    ray = extrusion * 2.5
    bpy.ops.object.select_all(action='DESELECT')
    high.select_set(True)
    low.select_set(True)
    bpy.context.view_layer.objects.active = low
    col = _image(name + "_col", px, True)
    nrm = _image(name + "_nrm", px, False)
    rgh = _image(name + "_rgh", px, False)
    _bake_into(low, col, 'DIFFUSE', sc, extrusion, ray)
    _bake_into(low, nrm, 'NORMAL', sc, extrusion, ray)
    _bake_into(low, rgh, 'ROUGHNESS', sc, extrusion, ray)
    # ORM: R occlusion 1, G roughness, B metallic
    r = np.zeros(px * px * 4, np.float32)
    rgh.pixels.foreach_get(r)
    orm = bpy.data.images.new(name + "_orm", px, px, alpha=False)
    orm.colorspace_settings.name = 'Non-Color'
    o = np.ones(px * px * 4, np.float32)
    o[1::4] = r[0::4]
    o[2::4] = metallic
    orm.pixels.foreach_set(o)
    tex_dir = os.path.join(out_dir, "textures")
    os.makedirs(tex_dir, exist_ok=True)
    paths = {}
    for im, key in ((col, "col"), (nrm, "nrm"), (orm, "orm")):
        p = os.path.join(tex_dir, "%s_%s.png" % (name, key))
        im.filepath_raw = p
        im.file_format = 'PNG'
        im.save()
        paths[key] = p
    # the glTF material
    m = bpy.data.materials.new(name + "_game")
    m.use_nodes = True
    nt = m.node_tree
    pb = nt.nodes["Principled BSDF"]
    t_col = nt.nodes.new('ShaderNodeTexImage'); t_col.image = col
    t_orm = nt.nodes.new('ShaderNodeTexImage'); t_orm.image = orm
    t_nrm = nt.nodes.new('ShaderNodeTexImage'); t_nrm.image = nrm
    sep = nt.nodes.new('ShaderNodeSeparateColor')
    nm = nt.nodes.new('ShaderNodeNormalMap'); nm.uv_map = "UVMap"
    nt.links.new(t_col.outputs['Color'], pb.inputs['Base Color'])
    nt.links.new(t_orm.outputs['Color'], sep.inputs['Color'])
    nt.links.new(sep.outputs['Green'], pb.inputs['Roughness'])
    nt.links.new(sep.outputs['Blue'], pb.inputs['Metallic'])
    nt.links.new(t_nrm.outputs['Color'], nm.inputs['Color'])
    nt.links.new(nm.outputs['Normal'], pb.inputs['Normal'])
    low.data.materials.clear()
    low.data.materials.append(m)
    bpy.data.materials.remove(bm_mat)
    return m, paths

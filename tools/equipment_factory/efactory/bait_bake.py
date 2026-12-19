"""Bakes a bait's Cycles look into game textures (Blender, inside bait_build's export).

The game's LOD of a bait is its master mesh collapsed to a budget; the master keeps the procedural Cycles material
(pores, specks, mucus, segment creases as bump). Per bait object:
  1. a fresh non-overlapping UV layout on the light mesh ("UVMap" = TEXCOORD_0), the motion layer kept as the second
     layer ("Motion" = TEXCOORD_1);
  2. selected-to-active bakes from the master onto the light mesh: base colour (diffuse colour only), tangent normal
     (the master's shape and its bump), roughness;
  3. roughness packed into a glTF ORM picture (R occlusion 1, G roughness, B metallic) and a glTF-safe material with the
     three pictures; the pictures are saved as PNG beside the GLB (textures/) and packed into it by the exporter.
  4. see-through parts (an insect's wings: spec "translucent"): the faces that wore that material keep a second glTF
     material, the same pictures with the colour picture's alpha (BLEND); the alpha is painted from the baked colour
     over those faces' UV islands only: light membrane -> alpha_clear, dark veins and spots -> alpha_dark.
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


def _island_mask(low, faces, px, grow=3):
    """Texels covered by these faces in UVMap (rasterised triangle fans), grown by a few texels over the bake margin."""
    me = low.data
    uv = np.zeros(len(me.loops) * 2, np.float32)
    me.uv_layers["UVMap"].data.foreach_get("uv", uv)
    uv = uv.reshape(-1, 2) * px
    mask = np.zeros((px, px), bool)
    for fi in faces:
        p = me.polygons[fi]
        ls = list(range(p.loop_start, p.loop_start + p.loop_total))
        for k in range(1, len(ls) - 1):
            a, b, c = uv[ls[0]], uv[ls[k]], uv[ls[k + 1]]
            x0, x1 = int(max(0, np.floor(min(a[0], b[0], c[0])))), int(min(px - 1, np.ceil(max(a[0], b[0], c[0]))))
            y0, y1 = int(max(0, np.floor(min(a[1], b[1], c[1])))), int(min(px - 1, np.ceil(max(a[1], b[1], c[1]))))
            if x1 < x0 or y1 < y0:
                continue
            xs, ys = np.meshgrid(np.arange(x0, x1 + 1) + 0.5, np.arange(y0, y1 + 1) + 0.5)
            d = (b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1])
            if abs(d) < 1e-12:
                continue
            w0 = ((b[1] - c[1]) * (xs - c[0]) + (c[0] - b[0]) * (ys - c[1])) / d
            w1 = ((c[1] - a[1]) * (xs - c[0]) + (a[0] - c[0]) * (ys - c[1])) / d
            inside = (w0 >= -0.02) & (w1 >= -0.02) & (1 - w0 - w1 >= -0.02)
            mask[y0:y1 + 1, x0:x1 + 1] |= inside
    for _ in range(grow):
        g = mask.copy()
        g[1:] |= mask[:-1]; g[:-1] |= mask[1:]; g[:, 1:] |= mask[:, :-1]; g[:, :-1] |= mask[:, 1:]
        mask = g
    return mask


def _linear(c):
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def _luma(c):
    return 0.2126 * c[..., 0] + 0.7152 * c[..., 1] + 0.0722 * c[..., 2]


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


def bake(high, low, name, out_dir, px=512, samples=8, metallic=0.0, translucent=None, depth_mm=0.0):
    """high: the master object (Cycles material), low: the collapsed copy (same shape, same materials).
    translucent: {"faces": polygon indices of low, "light"/"dark": sRGB colours of the membrane and its veins,
    "alpha_clear"/"alpha_dark"} or None.
    depth_mm: how far the master's detail lies below the light mesh (a smoothed light mesh over pores): the rays reach
    that far in.
    Returns the glTF material put on low (all its faces, the see-through ones get a second), and the picture paths."""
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
    ray = extrusion * 2.5 + depth_mm * 0.001
    bpy.ops.object.select_all(action='DESELECT')
    high.select_set(True)
    low.select_set(True)
    bpy.context.view_layer.objects.active = low
    if translucent and translucent.get("faces"):
        col = bpy.data.images.new(name + "_col", px, px, alpha=True)      # RGBA: the wings' alpha goes in
        col.colorspace_settings.name = 'sRGB'
        col.alpha_mode = 'STRAIGHT'
    else:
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
    alpha_stats = None
    if translucent and translucent.get("faces"):
        mask = _island_mask(low, translucent["faces"], px)
        c = np.zeros(px * px * 4, np.float32)
        col.pixels.foreach_get(c)
        c = c.reshape(px, px, 4)
        # Image.pixels of an sRGB picture reads linear: the spec's sRGB colours are linearised to match
        lo, hi = (_luma(_linear(np.asarray(translucent[k], np.float32))) for k in ("dark", "light"))
        t = np.clip((hi - _luma(c[..., :3])) / max(hi - lo, 1e-3), 0.0, 1.0)
        a0, a1 = float(translucent.get("alpha_clear", 0.35)), float(translucent.get("alpha_dark", 0.9))
        c[..., 3] = np.where(mask, a0 + (a1 - a0) * t, 1.0)
        col.pixels.foreach_set(c.ravel())
        wing = c[..., 3][mask]
        alpha_stats = {"texels": int(mask.sum()), "alpha_mean": round(float(wing.mean()), 3),
                       "alpha_min": round(float(wing.min()), 3), "alpha_max": round(float(wing.max()), 3)}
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
    if alpha_stats is not None:
        w = m.copy()
        w.name = name + "_wing_game"
        wt = w.node_tree
        tc = next(n for n in wt.nodes if n.type == 'TEX_IMAGE' and n.image == col)
        wt.links.new(tc.outputs['Alpha'], wt.nodes["Principled BSDF"].inputs['Alpha'])
        for attr, val in (("surface_render_method", 'BLENDED'), ("blend_method", 'BLEND')):
            try:
                setattr(w, attr, val)
            except (AttributeError, TypeError):
                pass
        w.use_backface_culling = False
        low.data.materials.append(w)
        faces = np.zeros(len(low.data.polygons), np.int32)
        faces[np.asarray(translucent["faces"], np.int64)] = 1
        low.data.polygons.foreach_set("material_index", faces)
        paths["alpha"] = alpha_stats
    bpy.data.materials.remove(bm_mat)
    return m, paths

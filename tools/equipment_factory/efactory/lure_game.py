"""Game export of a lure (Blender headless): bakes the procedural Cycles materials into textures, decimates the master
to the spec's budgets (hero, LOD1-3), skins the soft tails and writes one GLB per level, then reads the hero GLB back
and checks it.

    blender -b --factory-startup --python tools/equipment_factory/efactory/lure_game.py -- \\
        BUILD_DIR LURE_ID OUT_DIR --spec SPEC.json [--samples 4] [--levels hero,lod1,lod2,lod3]

Textures (per baked part, its own atlas on a fresh Smart-UV layout, the master's UVs drive the procedural look):
  <part>_albedo.png (sRGB), <part>_orm.png (R = 1, G = roughness, B = metallic), <part>_normal.png (OpenGL tangent
  space, from the shaders' relief). Parts whose look is a plain factor (hooks, rings, wire, clear plastic, eyes) keep
  the master GLB's factor materials and get no texture. Size = spec textures.game (1024 up to 10 cm, 2048 above).
Output: OUT_DIR/<id>.glb (hero), <id>_lod1.glb .. _lod3.glb, OUT_DIR/<id>_textures/, <id>_game.json (report)."""
import json
import math
import os
import sys

import bpy
import bmesh  # noqa: F401
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from efactory import lure_mat  # noqa: E402
from efactory.lure_blender import import_lure, skin_soft, weigh_soft, weld_and_shade  # noqa: E402

BAKE_KEYS = {"body_paint", "lead_body", "soft_hollow", "lead_plate", "skirt", "spoon_paint", "spoon_metal", "soft_plastic", "soft_tail", "lead_paint", "blade_face", "tail_hair",
             "blade_back"}


# wire parts of the LODs come from builds at a lower tessellation (cad/lure_mesh.py LURE_TESS): a collapse of a
# 0.3 mm wire's tube flattens hooks into black fins long before the body shows any loss
# skirts of the hero too: their strands come from the 0.4 build (all the master's strands, 10 rows; a decimated
# master skirt broke the thin strands into wisps, and the LODs, which keep every strand, then differed from it)
TESS = {"hero": 0.4, "lod1": 0.15, "lod2": 0.08, "lod3": 0.05}
_FACTOR = {}
HIGH = {}           # baked object name -> its master copy (procedural materials) for the high -> low normal bakes
NORMAL_NODES = {}   # baked object name -> the game materials' normal-map image nodes
GAME_MATS = {}      # baked object name -> {material key: its textured game material}
LEVEL_NORMAL_NODES = {}  # rebuilt object name -> this level's game materials' normal-map image nodes
MANIFEST = {}
COLOURWAYS = []     # (key, finish) of the spec's other colourways: albedo + ORM baked on the same atlas (series)
PLATE_KEYS = ("blade_face", "blade_back", "spoon_paint", "spoon_metal")
# rebuilt plates (spoons, blades) take the normal map baked from the master (v0.8 check: willow LOD2 7.9 -> 6.2 %,
# spoon LOD3 passes from 160 px; LURE_PLATE_NFM=0 turns it off)
PLATE_NORMAL_FROM_MASTER = os.environ.get("LURE_PLATE_NFM", "1") == "1"
REBUILD_FROM = float(os.environ.get("LURE_REBUILD_FROM", "0.1"))  # LURE_TESS at or under which parts marked lod_rebuild (plates, jig heads) are swapped and re-baked


# polished hooks on LOD2-3 (seen at 40-80 px): at least this roughness. A 0.9 mm hook is a pixel or two wide there;
# the hero's thin highlight line averages over the pixel, while the 4-5-sided LOD wire mirrored the softbox off a
# whole face and read as a light grey hook (a rougher factor stands in for the averaged reflection, as specular
# anti-aliasing does)
LOD_HOOK_ROUGH = 0.5
# polished metal factor parts on LOD3 (0.8.1: the willow's brass body read 9.5-11 % too bright at 40-160 px): the
# coarse LOD3 body (a few facets) mirrored the softbox off whole faces where the hero's round body shows a thin line;
# the same specular anti-aliasing as the hooks', milder (LURE_LOD3_METAL_ROUGH=0 turns it off)
LOD3_METAL_ROUGH = float(os.environ.get("LURE_LOD3_METAL_ROUGH", "0.35"))
# plates (spoons, blades; 0.8.1, the pilker): the LODs' normal maps blurred by this many of their own pixels (lod1,
# lod2, lod3), so relief finer than the level's texel (a polished pilker's 0.3 mm grain, hammer dimples) averages as
# the hero's does under many samples a pixel. Off by default (""): 1.5,1.0,0.7 moved the four 0.8 LOD cases by
# +-0.7 % only, sometimes the wrong way (VISUAL_QA v0.8.1); e.g. LURE_PLATE_BLUR=1.5,1.0,0.7 to try it
PLATE_BLUR = [float(x) for x in os.environ.get("LURE_PLATE_BLUR", "").split(",") if x.strip()]
FAR_ROUGH = {}      # game_<key>_far material key -> its roughness floor (the colourway factors of the far variants)


def factor_material(key, finish, rough_min=None):
    """The game material of a part without a texture: the Cycles material of the key with every procedural link cut,
    so only factors are left (base colour, metallic, roughness, transmission + IOR for clear plastic, clear coat),
    which the glTF exporter writes (KHR_materials_transmission/ior/clearcoat). rough_min: a rougher variant
    (game_<key>_far) for the far LODs."""
    ck = key if rough_min is None else key + "_far"
    if ck in _FACTOR:
        return _FACTOR[ck]
    m = lure_mat.make(key, finish)
    m.name = "game_" + ck
    nt = m.node_tree
    b = principled(m)
    for sk in b.inputs:
        for ln in list(sk.links):
            nt.links.remove(ln)
    if rough_min is not None:
        b.inputs['Roughness'].default_value = max(b.inputs['Roughness'].default_value, rough_min)
        FAR_ROUGH[ck] = rough_min
    _FACTOR[ck] = m
    return m


def tris_of(obs):
    dg = bpy.context.evaluated_depsgraph_get()
    n = 0
    for ob in obs:
        ev = ob.evaluated_get(dg)
        me = ev.to_mesh()
        me.calc_loop_triangles()
        n += len(me.loop_triangles)
        ev.to_mesh_clear()
    return n


def swap_wires(meshes, glb, finish, rebuild=False, skirts_only=False, level=None):
    """Replaces the meshes of the untextured parts by the same nodes' meshes from a lower-tessellation build.
    Parts that became lighter (the wire parts) are marked lod_wire; the others stay in the decimation pool.
    With rebuild, textured parts whose node is marked lod_rebuild (spoon plate, spinner blade, jig head: rebuilt
    at a low resolution by the generator) are swapped too, marked lod_wire and lod_rebake (rebake_level); skirts
    on every level. skirts_only (the hero): nothing but the skirts."""
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=glb)
    new = [o for o in bpy.data.objects if o not in before]
    by = {o.name.split(".")[0]: o for o in new if o.type == 'MESH'}
    for ob in meshes:
        src = by.get(ob.name.split(".")[0])
        skirt = src is not None and (src.get("kind") == "skirt" or ob.get("kind") == "skirt")
        if (rebuild or skirt) and src is not None and ob.name in GAME_MATS and (src.get("lod_rebuild") or ob.get("lod_rebuild")):
            ob.data = src.data
            ob["lod_wire"] = True
            ob["lod_rebake"] = True
            ob["lod_normal_from_master"] = bool(src.get("lod_normal_from_master") or ob.get("lod_normal_from_master"))
            weld_and_shade(ob)
            # a skinned part (soft body, tail): the vertex groups live in the mesh (Blender 3+), so the new mesh
            # has neither the groups nor the weights; the armature modifier stays on the object
            weigh_soft(ob, MANIFEST)
            mod = ob.modifiers.get("LOD")
            if mod is not None:
                ob.modifiers.remove(mod)
            continue
        if skirts_only:
            continue
        if any(key_of(s.material) in BAKE_KEYS or s.material.name.startswith(ob.name.split(".")[0] + "_")
               for s in ob.material_slots if s.material):
            continue
        if src is None or len(src.data.polygons) >= 0.7 * len(ob.data.polygons):
            continue
        ob.data = src.data
        ob["lod_wire"] = True
        weld_and_shade(ob)
        for sl in ob.material_slots:
            if sl.material is not None:
                k = key_of(sl.material)
                far = rebuild and k.startswith("hook_")
                rough = LOD_HOOK_ROUGH if far else None
                if rough is None and level == "lod3" and LOD3_METAL_ROUGH > 0 and factor_values(k, finish)["metallic"] > 0.5:
                    rough = LOD3_METAL_ROUGH
                sl.material = factor_material(k, finish, rough)
        mod = ob.modifiers.get("LOD")
        if mod is not None:
            ob.modifiers.remove(mod)
    for o in new:
        bpy.data.objects.remove(o)


def args():
    a = sys.argv[sys.argv.index("--") + 1:]
    o = {"samples": "4", "levels": "hero,lod1,lod2,lod3", "spec": None, "colourways": "1"}
    pos = []
    i = 0
    while i < len(a):
        if a[i].startswith("--"):
            o[a[i][2:]] = a[i + 1]
            i += 2
        else:
            pos.append(a[i])
            i += 1
    o["build"], o["id"], o["out"] = pos
    return o


def key_of(mat):
    return mat.name.split(".")[0]


def principled(mat):
    return next(n for n in mat.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')


def output(mat):
    return next(n for n in mat.node_tree.nodes if n.type == 'OUTPUT_MATERIAL' and n.is_active_output)


STRAND_KEYS = ("skirt", "tail_hair")


def strand_layout(ob, src_uv, size):
    """The bake layout of a skirt or a hair tail (into the active "bake" UV layer). smart_project laid the long thin
    wavy strands in charts that folded over themselves and over each other, so on a small atlas one strand's colour
    covered another's (a red and white skirt baked mostly white on LOD2). Here every strand gets its own column:
    the generator's UV (u = the strand's index, v = along it) gives the column and the height, and the position
    across the strand (its rows' principal axis) the place within the column; the strands are laid in k bands so a
    column is at least 6 texels wide. The two broad faces of a 4-sided strand share their texels (one colour);
    the band round the collar (UV all 0) is unwrapped on its own into a strip at the right edge."""
    me = ob.data
    nv = len(me.vertices)
    P = np.empty(nv * 3)
    me.vertices.foreach_get("co", P)
    P = P.reshape(-1, 3)
    nl = len(me.loops)
    lv = np.empty(nl, np.int64)
    me.loops.foreach_get("vertex_index", lv)
    suv = np.empty(nl * 2)
    me.uv_layers[src_uv].data.foreach_get("uv", suv)
    suv = suv.reshape(-1, 2)
    U0 = np.zeros(nv); V0 = np.zeros(nv)
    U0[lv] = suv[:, 0]; V0[lv] = suv[:, 1]
    # connected parts (union-find over the edges)
    ne = len(me.edges)
    E = np.empty(ne * 2, np.int64)
    me.edges.foreach_get("vertices", E)
    E = E.reshape(-1, 2)
    par = np.arange(nv)

    def find(i):
        while par[i] != i:
            par[i] = par[par[i]]
            i = par[i]
        return i
    for a, b in E:
        ra, rb = find(a), find(b)
        if ra != rb:
            par[ra] = rb
    root = np.array([find(i) for i in range(nv)])
    comps = {}
    for i, r in enumerate(root):
        comps.setdefault(r, []).append(i)
    strands, others = [], []
    for vs in comps.values():
        vs = np.array(vs)
        (strands if np.ptp(V0[vs]) > 1e-4 else others).append(vs)
    # pieces of one strand (the crossed strips of a LOD ribbon) share its u: one column
    groups = {}
    for vs in strands:
        groups.setdefault(round(float(U0[vs].mean()), 6), []).append(vs)
    keys = sorted(groups)
    n = max(len(keys), 1)
    k = 1
    while k < 16 and 0.9 * size / math.ceil(n / k) < 6:
        k += 1
    cols = math.ceil(n / k)
    NU = np.full(nv, 0.95); NV = np.full(nv, 0.5)
    for i, vs in ((i, vs) for i, key in enumerate(keys) for vs in groups[key]):
        v = V0[vs]
        vn = (v - v.min()) / max(np.ptp(v), 1e-9)
        across = np.zeros(len(vs))
        rows = {}
        for j, val in enumerate(np.round(v, 5)):
            rows.setdefault(val, []).append(j)
        prev = None
        for val in sorted(rows):
            js = rows[val]
            if len(js) < 2:
                continue
            Q = P[vs[js]]
            c = Q.mean(0)
            _, _, vt = np.linalg.svd(Q - c, full_matrices=False)
            ax = vt[0]
            if prev is not None and np.dot(ax, prev) < 0:
                ax = -ax
            prev = ax
            across[js] = (Q - c) @ ax
        m = np.abs(across).max()
        frac = 0.5 + 0.4 * (across / m if m > 1e-12 else across)
        b, c = divmod(i, cols)
        NU[vs] = (c + frac) * 0.9 / cols
        NV[vs] = (b + 0.05 + 0.9 * vn) / k
    bake = me.uv_layers["bake"]
    nuv = np.stack([NU[lv], NV[lv]], 1)
    bake.data.foreach_set("uv", nuv.ravel())
    me.update()
    if others:
        sel = np.zeros(nv, bool)
        for vs in others:
            sel[vs] = True
        fsel = np.array([all(sel[v] for v in f.vertices) for f in me.polygons])
        bpy.ops.object.mode_set(mode='EDIT')
        bpy.ops.mesh.select_all(action='DESELECT')
        bpy.ops.object.mode_set(mode='OBJECT')
        me.polygons.foreach_set("select", fsel)
        bpy.ops.object.mode_set(mode='EDIT')
        bpy.ops.uv.smart_project(angle_limit=math.radians(60), island_margin=0.01, area_weight=0.0,
                                 correct_aspect=True, scale_to_bounds=True)
        bpy.ops.object.mode_set(mode='OBJECT')
        # the mode switches rebuild the mesh's layers: a layer reference from before them points at freed memory
        # (a write through it crashed Blender in the next bake: AttributeStorage::resize)
        me = ob.data
        bake = me.uv_layers["bake"]
        cur = np.empty(nl * 2)
        bake.data.foreach_get("uv", cur)
        cur = cur.reshape(-1, 2)
        ls = np.concatenate([np.arange(p.loop_start, p.loop_start + p.loop_total) for p, s in zip(me.polygons, fsel)
                             if s])
        q = cur[ls]
        lo, hi = q.min(0), q.max(0)
        q = (q - lo) / np.maximum(hi - lo, 1e-9)
        cur[ls] = np.stack([0.92 + 0.07 * q[:, 0], 0.01 + 0.98 * q[:, 1]], 1)
        bake.data.foreach_set("uv", cur.ravel())


def bake_object(ob, finish, size, tex_dir, samples, level=None):
    """Bakes the object's procedural materials into its own atlas: albedo, roughness, metallic (emission passes) and
    the tangent normal. Returns the final (baked) materials per slot key. With level (a part the generator rebuilt
    for a game LOD, see swap_wires) the pictures and game materials carry the level's suffix and no master copy is
    kept: the rebuilt mesh has the master's UV layout (planar for plates) and object space, so its own procedural
    look is the master's (a selected-to-active bake from the master missed through a deeply cupped plate: the
    low mesh's chords lie under the master's face)."""
    sfx = "" if level in (None, "hero") else "_" + level
    me = ob.data
    src_uv = me.uv_layers[0].name if me.uv_layers else None
    # fresh non-overlapping layout for the bake (merged parts such as body + paddle share the master's UV range)
    bake_uv = me.uv_layers.new(name="bake")
    me.uv_layers.active = bake_uv
    bake_uv.active_render = True
    bpy.ops.object.select_all(action='DESELECT')
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    if src_uv and all(key_of(s.material) in STRAND_KEYS for s in ob.material_slots if s.material):
        strand_layout(ob, src_uv, size)
    else:
        bpy.ops.object.mode_set(mode='EDIT')
        bpy.ops.mesh.select_all(action='SELECT')
        bpy.ops.uv.smart_project(angle_limit=math.radians(60), island_margin=0.004, area_weight=0.0,
                                 correct_aspect=True, scale_to_bounds=False)
        bpy.ops.uv.pack_islands(rotate=True, margin=0.004)
        bpy.ops.object.mode_set(mode='OBJECT')
    part = ob.name.split(".")[0]
    imgs = {}
    for ch, cs in (("albedo", 'sRGB'), ("rough", 'Non-Color'), ("metal", 'Non-Color'), ("normal", 'Non-Color')):
        im = bpy.data.images.new("%s_%s%s" % (part, ch, sfx), size, size, alpha=False, float_buffer=False)
        im.colorspace_settings.name = cs
        imgs[ch] = im
    # per-object copies of the procedural materials, reading the master UVs, with the bake target node active
    mats = []
    for slot in ob.material_slots:
        k = key_of(slot.material)
        pm = lure_mat.make(k, finish) if k in BAKE_KEYS else slot.material.copy()
        pm = pm.copy()
        pm.name = "%s__%s" % (k, part)
        for n in pm.node_tree.nodes:
            if n.type == 'UVMAP' and src_uv:
                n.uv_map = src_uv
        tn = pm.node_tree.nodes.new('ShaderNodeTexImage')
        pm.node_tree.nodes.active = tn
        mats.append((slot, k, pm, tn))
        slot.material = pm
    # the high copy for the per-level normal bakes (high -> low): master mesh, procedural materials (their relief),
    # master UVs; kept out of the scene until a bake links it
    if level is None:
        hi = ob.copy()
        hi.data = ob.data.copy()
        hi.name = ob.name.split(".")[0] + "__high"
        hi.modifiers.clear()
        hi.parent = None
        hi.matrix_world = ob.matrix_world.copy()
        HIGH[ob.name] = hi
    sc = bpy.context.scene
    sc.render.engine = 'CYCLES'
    sc.cycles.samples = samples
    sc.render.bake.margin = 6 if level is None else 3
    sc.render.bake.use_clear = True
    sc.render.bake.use_selected_to_active = False

    def emit_pass(channel, image):
        saved = []
        for slot, k, pm, tn in mats:
            tn.image = image
            nt = pm.node_tree
            b = principled(pm)
            out = output(pm)
            em = nt.nodes.new('ShaderNodeEmission')
            sock = b.inputs[channel]
            if sock.is_linked:
                nt.links.new(sock.links[0].from_socket, em.inputs['Color'])
            else:
                v = sock.default_value
                em.inputs['Color'].default_value = (tuple(v)[:3] + (1.0,)) if hasattr(v, "__len__") else (v, v, v, 1)
            old = out.inputs['Surface'].links[0].from_socket if out.inputs['Surface'].is_linked else None
            nt.links.new(em.outputs[0], out.inputs['Surface'])
            saved.append((nt, out, old, em))
        bpy.ops.object.bake(type='EMIT')
        for nt, out, old, em in saved:
            if old is not None:
                nt.links.new(old, out.inputs['Surface'])
            nt.nodes.remove(em)

    emit_pass('Base Color', imgs["albedo"])
    emit_pass('Roughness', imgs["rough"])
    emit_pass('Metallic', imgs["metal"])
    # the other colourways of a series: the same atlas (layout, normal map) with their own albedo and ORM in
    # <tex_dir>/<colourway>/, the same file names as the default's
    for cw_key, cw_finish in COLOURWAYS:
        base_mats = list(mats)
        cmats = []
        for slot, k, pm, tn in base_mats:
            if k in BAKE_KEYS:
                cm = lure_mat.make(k, cw_finish).copy()
                cm.name = "%s__%s__%s" % (k, part, cw_key)
                for n in cm.node_tree.nodes:
                    if n.type == 'UVMAP' and src_uv:
                        n.uv_map = src_uv
                ctn = cm.node_tree.nodes.new('ShaderNodeTexImage')
                cm.node_tree.nodes.active = ctn
                slot.material = cm
                cmats.append((slot, k, cm, ctn))
            else:
                cmats.append((slot, k, pm, tn))
        cimgs = {}
        for ch, cs in (("albedo", 'sRGB'), ("rough", 'Non-Color'), ("metal", 'Non-Color')):
            im = bpy.data.images.new("%s_%s%s__%s" % (part, ch, sfx, cw_key), size, size, alpha=False)
            im.colorspace_settings.name = cs
            cimgs[ch] = im
        mats[:] = cmats
        emit_pass('Base Color', cimgs["albedo"])
        emit_pass('Roughness', cimgs["rough"])
        emit_pass('Metallic', cimgs["metal"])
        mats[:] = base_mats
        for slot, k, pm, tn in base_mats:
            slot.material = pm
        cdir = os.path.join(tex_dir, cw_key)
        os.makedirs(cdir, exist_ok=True)
        write_png(cimgs["albedo"], os.path.join(cdir, "%s_albedo%s.png" % (part, sfx)))
        write_png(orm_image(cimgs["rough"], cimgs["metal"], size, "%s_orm%s__%s" % (part, sfx, cw_key)),
                  os.path.join(cdir, "%s_orm%s.png" % (part, sfx)))
        for im in list(cimgs.values()):
            bpy.data.images.remove(im)
        for slot, k, cm, ctn in cmats:
            if k in BAKE_KEYS:
                bpy.data.materials.remove(cm)
    for slot, k, pm, tn in mats:
        tn.image = imgs["normal"]
    sc.render.bake.normal_space = 'TANGENT'
    bpy.ops.object.bake(type='NORMAL')
    # ORM: R = 1 (no AO), G = roughness, B = metallic
    px = size * size
    rgh = np.empty(px * 4, np.float32)
    met = np.empty(px * 4, np.float32)
    imgs["rough"].pixels.foreach_get(rgh)
    imgs["metal"].pixels.foreach_get(met)
    orm = np.ones(px * 4, np.float32)
    orm[1::4] = rgh[0::4]
    orm[2::4] = met[0::4]
    im_orm = bpy.data.images.new("%s_orm%s" % (part, sfx), size, size, alpha=False)
    im_orm.colorspace_settings.name = 'Non-Color'
    im_orm.pixels.foreach_set(orm)
    saved = {}
    for ch, im in (("albedo", imgs["albedo"]), ("orm", im_orm), ("normal", imgs["normal"])):
        path = os.path.join(tex_dir, "%s_%s%s.png" % (part, ch, sfx))
        im.filepath_raw = path
        im.file_format = 'PNG'
        im.save()
        saved[ch] = im
    # the game materials: textures through the bake UV; clear coat kept as a factor
    for slot, k, pm, tn in mats:
        if k not in BAKE_KEYS:
            # factor material of the master (wire inside a segment, ...)
            continue
        gm = bpy.data.materials.new("%s_%s%s" % (part, k, sfx))
        gm.use_nodes = True
        nt = gm.node_tree
        b = principled(gm)
        uvn = nt.nodes.new('ShaderNodeUVMap')
        uvn.uv_map = "bake"
        ta = nt.nodes.new('ShaderNodeTexImage')
        ta.image = saved["albedo"]
        to = nt.nodes.new('ShaderNodeTexImage')
        to.image = saved["orm"]
        tnm = nt.nodes.new('ShaderNodeTexImage')
        tnm.image = saved["normal"]
        if level is None:
            NORMAL_NODES.setdefault(ob.name, []).append(tnm)
            GAME_MATS.setdefault(ob.name, {})[k] = gm
        else:
            LEVEL_NORMAL_NODES.setdefault(ob.name, []).append(tnm)
        for t in (ta, to, tnm):
            nt.links.new(uvn.outputs[0], t.inputs['Vector'])
        nt.links.new(ta.outputs['Color'], b.inputs['Base Color'])
        sep = nt.nodes.new('ShaderNodeSeparateColor')
        nt.links.new(to.outputs['Color'], sep.inputs[0])
        nt.links.new(sep.outputs['Green'], b.inputs['Roughness'])
        nt.links.new(sep.outputs['Blue'], b.inputs['Metallic'])
        nm = nt.nodes.new('ShaderNodeNormalMap')
        nm.uv_map = "bake"
        nt.links.new(tnm.outputs['Color'], nm.inputs['Color'])
        nt.links.new(nm.outputs['Normal'], b.inputs['Normal'])
        src_b = principled(pm)
        for nm_in in ("Coat Weight", "Coat Roughness"):
            if nm_in in src_b.inputs and nm_in in b.inputs and not src_b.inputs[nm_in].is_linked:
                b.inputs[nm_in].default_value = src_b.inputs[nm_in].default_value
        slot.material = gm
    # untextured slots of this object (a wire inside a segment, ...) get the factor materials
    for slot, k, pm, tn in mats:
        if k not in BAKE_KEYS:
            slot.material = factor_material(k, finish)
    # drop the master UV: the game material reads only the bake layout
    if src_uv:
        me.uv_layers.remove(me.uv_layers[src_uv])
    return {c: os.path.basename(saved[c].filepath_raw) for c in saved}


def orm_image(rough, metal, size, name):
    """ORM picture from the roughness and metallic passes: R = 1 (no AO), G = roughness, B = metallic."""
    px = size * size
    rgh = np.empty(px * 4, np.float32)
    met = np.empty(px * 4, np.float32)
    rough.pixels.foreach_get(rgh)
    metal.pixels.foreach_get(met)
    orm = np.ones(px * 4, np.float32)
    orm[1::4] = rgh[0::4]
    orm[2::4] = met[0::4]
    im = bpy.data.images.new(name, size, size, alpha=False)
    im.colorspace_settings.name = 'Non-Color'
    im.pixels.foreach_set(orm)
    return im


def write_png(im, path):
    im.filepath_raw = path
    im.file_format = 'PNG'
    im.save()


def factor_values(key, finish):
    """Base colour (linear), metallic and roughness factors of an untextured part's material for a finish. A far
    variant (<key>_far, the LODs' rougher copy) is its key's factors with the roughness floor it was made with
    (before 0.8.1 the colourway manifest gave the far hooks the unknown key's grey plastic)."""
    if key.endswith("_far") and key in FAR_ROUGH:
        out = factor_values(key[:-4], finish)
        out["roughness"] = round(max(out["roughness"], FAR_ROUGH[key]), 3)
        return out
    m = lure_mat.make(key, finish)
    b = principled(m)
    out = {"base_colour": [round(x, 4) for x in tuple(b.inputs['Base Color'].default_value)[:3]],
           "metallic": round(b.inputs['Metallic'].default_value, 3),
           "roughness": round(b.inputs['Roughness'].default_value, 3)}
    bpy.data.materials.remove(m)
    return out


def bake_level_normals(ob, size, tex_dir, lvl, nodes=None, extrusion=0.0003, distance=0.002):
    """Bakes the master's normals (its geometry and the shaders' relief) onto this level's decimated mesh, in the
    level mesh's own tangent space (a map baked on the master and reused on a decimated mesh smeared on thin plates
    such as a spinner blade). Writes <part>_normal[_lvl].png and points the game materials at it."""
    hi = HIGH.get(ob.name)
    if hi is None:
        return None
    sc = bpy.context.scene
    sc.collection.objects.link(hi)
    hi.matrix_world = ob.matrix_world.copy()
    part = ob.name.split(".")[0]
    nm = "%s_normal%s" % (part, "" if lvl == "hero" else "_" + lvl)
    im = bpy.data.images.new(nm, size, size, alpha=False)
    im.colorspace_settings.name = 'Non-Color'
    # pixels whose ray misses the master keep a flat normal (black = a normal pointing inwards shaded the thin rim
    # of a coarse paddle black)
    flat = np.empty(size * size * 4, np.float32)
    flat[0::4], flat[1::4], flat[2::4], flat[3::4] = 0.5, 0.5, 1.0, 1.0
    im.pixels.foreach_set(flat)
    tmp = []
    for sl in ob.material_slots:
        m = sl.material
        if m is None or not m.use_nodes:
            continue
        tn = m.node_tree.nodes.new('ShaderNodeTexImage')
        tn.image = im
        m.node_tree.nodes.active = tn
        tmp.append((m, tn))
    bpy.ops.object.select_all(action='DESELECT')
    hi.select_set(True)
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bk = sc.render.bake
    bk.use_selected_to_active = True
    bk.use_cage = False
    bk.cage_extrusion = extrusion
    bk.max_ray_distance = distance
    bk.normal_space = 'TANGENT'
    bk.margin = 4
    bk.use_clear = False
    bpy.ops.object.bake(type='NORMAL')
    bk.use_clear = True
    bk.use_selected_to_active = False
    for m, tn in tmp:
        m.node_tree.nodes.remove(tn)
    sc.collection.objects.unlink(hi)
    plate = any(k in sl.material.name for sl in ob.material_slots if sl.material for k in PLATE_KEYS)
    if plate and lvl in ("lod1", "lod2", "lod3") and len(PLATE_BLUR) >= 3:
        blur_normals(im, size, PLATE_BLUR[("lod1", "lod2", "lod3").index(lvl)])
    path = os.path.join(tex_dir, nm + ".png")
    im.filepath_raw = path
    im.file_format = 'PNG'
    im.save()
    for tnode in (NORMAL_NODES.get(ob.name, []) if nodes is None else nodes):
        tnode.image = im
    return nm


def blur_normals(im, size, sigma):
    """A Gaussian blur of a tangent-space normal map (sigma in its pixels), renormalised."""
    if sigma <= 0:
        return
    px = np.empty(size * size * 4, np.float32)
    im.pixels.foreach_get(px)
    a = px.reshape(size, size, 4)
    n = a[..., :3] * 2.0 - 1.0
    r = max(1, int(math.ceil(3 * sigma)))
    k = np.exp(-0.5 * (np.arange(-r, r + 1) / sigma) ** 2)
    k /= k.sum()
    for axis in (0, 1):
        pad = [(0, 0)] * 3
        pad[axis] = (r, r)
        p = np.pad(n, pad, mode='edge')
        n = sum(k[i] * np.take(p, range(i, i + size), axis=axis) for i in range(2 * r + 1))
    n /= np.maximum(np.linalg.norm(n, axis=-1, keepdims=True), 1e-6)
    a[..., :3] = n * 0.5 + 0.5
    im.pixels.foreach_set(a.reshape(-1))


def rebake_level(ob, size, tex_dir, lvl, finish, samples):
    """A part the generator rebuilt for this level (swap_wires with rebuild): its own atlas baked from the procedural
    materials on the rebuilt mesh, <part>_<channel>_<lvl>.png, into this level's game materials. A part whose relief
    is geometry the rebuilt mesh leaves out (a ripper's moulded rings: lod_normal_from_master) then takes its normal
    map from the master, selected-to-active with a 1 mm cage: the coarse rings' chords lie up to ~0.5 mm inside the
    master (a thick soft body, unlike a plate, has room for that)."""
    LEVEL_NORMAL_NODES.pop(ob.name, None)
    plate = any(k in s.material.name for s in ob.material_slots if s.material for k in PLATE_KEYS)
    out = bake_object(ob, finish, size, tex_dir, samples, level=lvl)
    if (ob.get("lod_normal_from_master") or (plate and PLATE_NORMAL_FROM_MASTER)) and ob.name in HIGH:
        bake_level_normals(ob, size, tex_dir, lvl, nodes=LEVEL_NORMAL_NODES.get(ob.name, []), extrusion=0.001,
                           distance=0.003)
    return out


def decimate_all(meshes, target):
    """One collapse ratio for every part, each part keeping at least a floor of triangles; modifier first in the stack
    (before the tail's armature). The collapse misses small ratios on small parts, so the ratio is corrected up to
    three times against the measured count (never above the target: a bit under it)."""
    total = sum(len(ob.data.polygons) for ob in meshes)
    ratio = min(1.0, target / max(total, 1))
    tris = 0
    for _ in range(4):
        for ob in meshes:
            mod = ob.modifiers.get("LOD") or ob.modifiers.new("LOD", 'DECIMATE')
            n = len(ob.data.polygons)
            floor = min(n, 24)
            mod.ratio = min(1.0, max(ratio, floor / max(n, 1)))
            mod.use_collapse_triangulate = True
            mod.delimit = {'UV', 'SEAM'}
            i = ob.modifiers.find("LOD")
            if i > 0:
                ob.modifiers.move(i, 0)
        tris = tris_of(meshes)
        if tris <= target or ratio >= 1.0:     # at most the budget (2 % over was allowed before 0.8.0)
            break
        ratio *= 0.99 * target / tris
    return ratio, tris


def check(path):
    """Reads the exported GLB's JSON: triangles, textures, skins, points and joints kept."""
    import struct
    b = open(path, 'rb').read()
    n = struct.unpack('<I', b[12:16])[0]
    j = json.loads(b[20:20 + n])
    tris = 0
    for m in j.get('meshes', []):
        for pr in m['primitives']:
            a = j['accessors'][pr['indices']] if 'indices' in pr else j['accessors'][pr['attributes']['POSITION']]
            tris += a['count'] // 3
    names = [nd.get('name') for nd in j['nodes']]
    return {"file": os.path.basename(path), "bytes": len(b), "triangles": tris, "meshes": len(j.get('meshes', [])),
            "materials": len(j.get('materials', [])), "images": len(j.get('images', [])),
            "skins": [(s.get('name'), len(s['joints'])) for s in j.get('skins', [])],
            "points": sorted(x for x in names if x and x.startswith('pt_')),
            "joints": sorted(nd.get('name') for nd in j['nodes'] if nd.get('extras', {}).get('joint'))}


def main():
    o = args()
    spec = json.load(open(o["spec"], encoding="utf-8"))
    finish = spec.get("finish", {})
    if o["colourways"] != "0":
        COLOURWAYS.extend((c["key"], c["finish"]) for c in spec.get("colourways", [])
                          if c["key"] != spec.get("colourway"))
    manifest = json.load(open(os.path.join(o["build"], o["id"] + ".json"), encoding="utf-8"))
    MANIFEST.update(manifest)
    os.makedirs(o["out"], exist_ok=True)
    tex_dir = os.path.join(o["out"], o["id"] + "_textures")
    os.makedirs(tex_dir, exist_ok=True)
    meshes = import_lure(os.path.join(o["build"], o["id"] + ".glb"))
    size = int(spec.get("textures", {}).get("game", 1024))
    master_tris = sum(len(ob.data.polygons) for ob in meshes)
    baked = {}
    for ob in meshes:
        keys = {key_of(s.material) for s in ob.material_slots if s.material}
        if keys & BAKE_KEYS:
            baked[ob.name] = bake_object(ob, finish, size, tex_dir, int(o["samples"]))
            print("[game] baked", ob.name, sorted(keys & BAKE_KEYS))
        else:
            for sl in ob.material_slots:
                if sl.material is not None:
                    sl.material = factor_material(key_of(sl.material), finish)
    skin_soft(manifest)
    budgets = spec.get("budgets", {})
    report = {"id": o["id"], "master_triangles": master_tris, "texture_size": size, "baked_parts": sorted(baked),
              "levels": []}
    for lvl in o["levels"].split(","):
        target = budgets.get(lvl)
        if not isinstance(target, (int, float)):
            continue
        if lvl in TESS:
            glb = os.path.join(o["build"], "tess", "t%03d" % round(TESS[lvl] * 100), o["id"] + ".glb")
            if os.path.exists(glb):
                swap_wires(meshes, glb, finish, rebuild=TESS[lvl] <= REBUILD_FROM, skirts_only=lvl == "hero", level=lvl)
        wires = [ob for ob in meshes if ob.get("lod_wire")]
        pool = [ob for ob in meshes if not ob.get("lod_wire")]
        wire_tris = tris_of(wires)
        # the bodies share what the wires leave of the budget (at least 25 % of it: an over-budget level is reported)
        ratio, tris = decimate_all(pool, max(target - wire_tris, 0.25 * target))
        nsize = max(128, size >> {"hero": 0, "lod1": 1, "lod2": 2, "lod3": 3}.get(lvl, 0))
        rebaked = []
        for ob in meshes:
            if ob.get("lod_rebake"):
                rebake_level(ob, nsize, tex_dir, lvl, finish, int(o["samples"]))
                rebaked.append(ob.name.split(".")[0])
            elif ob.name in HIGH:
                bake_level_normals(ob, nsize, tex_dir, lvl)
        name = o["id"] + ("" if lvl == "hero" else "_" + lvl) + ".glb"
        path = os.path.join(o["out"], name)
        bpy.ops.export_scene.gltf(filepath=path, export_format='GLB', export_extras=True, export_skins=True,
                                  export_apply=True, export_yup=True, export_image_format='AUTO',
                                  export_texcoords=True, export_normals=True, export_tangents=False)
        c = check(path)
        c.update({"level": lvl, "budget": target, "ratio": round(ratio, 4), "wire_triangles": wire_tris,
                  "tessellation": TESS.get(lvl, 1.0), "rebuilt": rebaked})
        report["levels"].append(c)
        print("[game] %s: %d tris (budget %d, wires %d), %d images, skins %s, %d points" % (
            name, c["triangles"], target, wire_tris, c["images"], c["skins"], len(c["points"])))
    if spec.get("colourways"):
        # colourway manifest: per colourway its texture folder (the default's pictures are in the GLBs and in
        # <id>_textures/) and the factors of the untextured parts (beads, the spinner's body, eyes, hooks)
        fkeys = sorted({k for k in _FACTOR})
        cws = []
        for c in spec["colourways"]:
            cws.append({"key": c["key"], "name": c.get("name"), "game_item": c.get("game_item"),
                        "default": c["key"] == spec.get("colourway"),
                        "textures": None if c["key"] == spec.get("colourway") else o["id"] + "_textures/" + c["key"],
                        "factors": {k: factor_values(k, c["finish"]) for k in fkeys}})
        report["colourways"] = [c["key"] for c in cws]
        json.dump({"id": o["id"], "series": spec.get("series"), "size": spec.get("size"), "colourways": cws},
                  open(os.path.join(o["out"], o["id"] + "_colourways.json"), "w", encoding="utf-8"), indent=1,
                  ensure_ascii=False)
    json.dump(report, open(os.path.join(o["out"], o["id"] + "_game.json"), "w", encoding="utf-8"), indent=1)


if __name__ == "__main__":
    main()

"""Exports the user's Meshy plant set (Blender files with a bark-textured wood mesh and leaves scattered by geometry
nodes, each leaf a ~1700-triangle model) as light game models: run inside Blender.

    blender -b PLANTS.blend --python tools/assets/plants_export.py -- OUT_DIR name=prefix[:wood_tris:leaf_tris] ...

For each plant (objects "<prefix> | drewno", "<prefix> | szczegolowe ulistnienie", optional "<prefix> | kwiaty i owoce"):
- the wood is decimated to wood_tris and keeps its "Kora UV" and the bark pictures of its first material;
- every leaf instance becomes a card (a broad leaf: one quad in the leaf's plane; a needle spray: two crossed quads),
  textured from a picture of the leaf model drawn here (front, and side for sprays) in its own colours; with more
  leaves than leaf_tris allows, a share is dropped and the rest grow to keep the crown's look;
- flowers and fruit are decimated and coloured per vertex (the atlas's white corner);
- vertex colours of the leaves: R tint, G a random phase, B 0, A the card's height from the leaf's base (flutter);
- the plant stands at its trunk's foot and is one unit high (the forest scales it like its own trees);
- written as OUT_DIR/<name>.glb (nodes Wood and Leaves, materials Bark and Leaf) and <name>_leaf.png.
"""
import bpy
import bmesh
import math
import os
import random
import sys

import numpy as np
from mathutils import Matrix, Vector

argv = sys.argv[sys.argv.index("--") + 1:]
OUT = argv[0]
os.makedirs(OUT, exist_ok=True)
JOBS = []
for a in argv[1:]:
    name, rest = a.split("=", 1)
    parts = rest.split(":")
    JOBS.append((name, parts[0], int(parts[1]) if len(parts) > 1 else 16000, int(parts[2]) if len(parts) > 2 else 60000))

ATLAS = 1024          # 2:1 atlas: left the leaf from the front, right from the side (sprays); white corner bottom right


def colour_of(mat):
    if mat is None or not mat.use_nodes:
        return (0.3, 0.45, 0.2, 1.0)
    for n in mat.node_tree.nodes:
        if n.type == "BSDF_PRINCIPLED":
            c = n.inputs["Base Color"].default_value
            return (c[0], c[1], c[2], 1.0)
    return (0.3, 0.45, 0.2, 1.0)


def raster(img, w, h, x0, y0, cw, ch, tris, cols, depth):
    """Fills triangles (2D in 0..1 of the cell) into img (h x w x 4 float), nearer (higher depth) on top."""
    zbuf = np.full((h, w), -1e9, dtype=np.float32)
    for (a, b, c), col, dz in zip(tris, cols, depth):
        P = np.array([a, b, c], dtype=np.float64)
        P[:, 0] = x0 + P[:, 0] * cw
        P[:, 1] = y0 + P[:, 1] * ch
        xmin, ymin = np.floor(P.min(0)).astype(int)
        xmax, ymax = np.ceil(P.max(0)).astype(int)
        xmin, ymin = max(xmin, 0), max(ymin, 0)
        xmax, ymax = min(xmax, w - 1), min(ymax, h - 1)
        if xmax < xmin or ymax < ymin:
            continue
        xs, ys = np.meshgrid(np.arange(xmin, xmax + 1) + 0.5, np.arange(ymin, ymax + 1) + 0.5)
        (x1, y1), (x2, y2), (x3, y3) = P
        det = (y2 - y3) * (x1 - x3) + (x3 - x2) * (y1 - y3)
        if abs(det) < 1e-9:
            continue
        l1 = ((y2 - y3) * (xs - x3) + (x3 - x2) * (ys - y3)) / det
        l2 = ((y3 - y1) * (xs - x3) + (x1 - x3) * (ys - y3)) / det
        l3 = 1 - l1 - l2
        inside = (l1 >= -0.01) & (l2 >= -0.01) & (l3 >= -0.01)
        z = zbuf[ymin:ymax + 1, xmin:xmax + 1]
        sel = inside & (dz >= z)
        z[sel] = dz
        tile = img[ymin:ymax + 1, xmin:xmax + 1]
        tile[sel] = col


def leaf_picture(template, spray, path):
    """The leaf model drawn flat in its own colours: front (x, y) in the left cell, side (z, y) in the right one."""
    me = template.data
    verts = np.array([v.co[:] for v in me.vertices])
    lo, hi = verts.min(0), verts.max(0)
    size = np.maximum(hi - lo, 1e-6)
    img = np.zeros((ATLAS // 2, ATLAS, 4), dtype=np.float32)
    light = Vector((0.3, 0.5, 0.8)).normalized()
    for cell, (ax, ay, az) in enumerate([(0, 1, 2), (2, 1, 0)]):
        if cell == 1 and not spray:
            break
        tris, cols, depth = [], [], []
        for p in me.polygons:
            idx = list(p.vertices)
            base = colour_of(me.materials[p.material_index] if p.material_index < len(me.materials) else None)
            shade = 0.72 + 0.4 * abs(p.normal.dot(light))
            col = tuple(min(1.0, (base[i] * shade) ** (1 / 2.2)) for i in range(3)) + (1.0,)   # linear -> sRGB picture
            for k in range(1, len(idx) - 1):
                tri = []
                for i in (idx[0], idx[k], idx[k + 1]):
                    v = verts[i]
                    tri.append(((v[ax] - lo[ax]) / size[ax], (v[ay] - lo[ay]) / size[ay]))
                tris.append(tri)
                cols.append(col)
                depth.append(float(np.mean([verts[i][az] for i in (idx[0], idx[k], idx[k + 1])])))
        pad = 4
        raster(img, ATLAS, ATLAS // 2, cell * ATLAS // 2 + pad, pad, ATLAS // 2 - 2 * pad, ATLAS // 2 - 2 * pad, tris, cols, depth)
    # the white corner for vertex-coloured flowers and fruit
    img[0:8, ATLAS - 8:ATLAS] = (1, 1, 1, 1)
    # colour pushed into the empty texels (no dark fringe when mipmapped), alpha kept; a needle spray's needles are
    # thickened first (drawn true to size they are a few texels wide and vanish once cut out at a distance)
    rgb, a = img[..., :3].copy(), img[..., 3] > 0.5
    for step in range(12):
        thicken = spray and step < 4
        filled = a.copy()
        acc = np.zeros_like(rgb)
        cnt = np.zeros(a.shape, dtype=np.float32)
        for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            sh = np.roll(np.roll(filled, dy, 0), dx, 1)
            acc += np.roll(np.roll(rgb, dy, 0), dx, 1) * sh[..., None]
            cnt += sh
        grow = (~filled) & (cnt > 0)
        rgb[grow] = acc[grow] / cnt[grow][:, None]
        a = a | grow
        if thicken:
            img[..., 3] = np.maximum(img[..., 3], grow.astype(np.float32))
    img[..., :3] = rgb
    out = bpy.data.images.new(os.path.basename(path), ATLAS, ATLAS // 2, alpha=True)
    out.pixels.foreach_set(img.ravel())
    out.filepath_raw = path
    out.file_format = "PNG"
    out.save()
    return out, lo, hi


def image_of(mat, socket):
    if mat is None or not mat.use_nodes:
        return None
    for n in mat.node_tree.nodes:
        if n.type == "BSDF_PRINCIPLED":
            for link in n.inputs[socket].links:
                node = link.from_node
                if node.type == "NORMAL_MAP":
                    for l2 in node.inputs["Color"].links:
                        if l2.from_node.type == "TEX_IMAGE":
                            return l2.from_node.image
                if node.type == "TEX_IMAGE":
                    return node.image
    return None


def export(name, prefix, wood_tris, leaf_tris):
    wood = bpy.data.objects.get(prefix + " | drewno")
    leaves = bpy.data.objects.get(prefix + " | szczegolowe ulistnienie")
    fruit = bpy.data.objects.get(prefix + " | kwiaty i owoce")
    if wood is None or leaves is None:
        print("PLANT", name, "missing objects")
        return
    origin = wood.matrix_world.translation.copy()
    dg = bpy.context.evaluated_depsgraph_get()
    # ---- the wood: decimated copy, its bark pictures
    wmesh = bpy.data.meshes.new_from_object(wood.evaluated_get(dg))
    bm = bmesh.new()
    bm.from_mesh(wmesh)
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    bm.to_mesh(wmesh)
    bm.free()
    wobj = bpy.data.objects.new("Wood", wmesh)
    bpy.context.scene.collection.objects.link(wobj)
    wobj.matrix_world = Matrix.Translation(-origin) @ wood.matrix_world
    ratio = min(1.0, wood_tris / max(1, len(wmesh.polygons)))
    if ratio < 1.0:
        dec = wobj.modifiers.new("dec", "DECIMATE")
        dec.ratio = ratio
        bpy.context.view_layer.objects.active = wobj
        with bpy.context.temp_override(object=wobj, active_object=wobj):
            bpy.ops.object.modifier_apply(modifier=dec.name)
    # the bark: the first of the wood's materials that has a picture (else the first one's colour)
    src_mat = next((m for m in wood.data.materials if image_of(m, "Base Color") is not None),
                   wood.data.materials[0] if wood.data.materials else None)
    bark = bpy.data.materials.new("Bark")
    bark.use_nodes = True
    nt = bark.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    diff = image_of(src_mat, "Base Color")
    nrm = image_of(src_mat, "Normal")
    if diff is not None:
        t = nt.nodes.new("ShaderNodeTexImage"); t.image = diff
        nt.links.new(t.outputs["Color"], bsdf.inputs["Base Color"])
    else:
        bsdf.inputs["Base Color"].default_value = colour_of(src_mat)
    if nrm is not None:
        t = nt.nodes.new("ShaderNodeTexImage"); t.image = nrm
        t.image.colorspace_settings.name = "Non-Color"
        nm = nt.nodes.new("ShaderNodeNormalMap")
        nt.links.new(t.outputs["Color"], nm.inputs["Color"])
        nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])
    wmesh.materials.clear()
    wmesh.materials.append(bark)
    for p in wmesh.polygons:
        p.material_index = 0

    # ---- the leaves: one card (or two crossed) per instance
    instances = []
    for inst in dg.object_instances:
        if inst.is_instance and inst.parent and inst.parent.original == leaves and inst.object.type == "MESH":
            instances.append((inst.object.original, inst.matrix_world.copy()))
    if not instances:
        print("PLANT", name, "no leaf instances")
        return
    template = instances[0][0]
    tverts = np.array([v.co[:] for v in template.data.vertices])
    tsize = tverts.max(0) - tverts.min(0)
    spray = tsize[2] > 0.5 * max(tsize[0], tsize[1])          # a needle spray stands in 3D; a leaf blade is flat
    atlas_path = os.path.join(OUT, name + "_leaf.png")
    atlas, lo, hi = leaf_picture(template, spray, atlas_path)
    per_leaf = 4 if spray else 2
    keep = min(1.0, leaf_tris / (len(instances) * per_leaf))
    grow = 1.0 / math.sqrt(keep)
    rnd = random.Random(7)
    lm = bpy.data.meshes.new("Leaves")
    bm = bmesh.new()
    col = bm.loops.layers.color.new("Col")
    uv = bm.loops.layers.uv.new("UVMap")
    shift = Matrix.Translation(-origin)
    count = 0
    for tmpl, mw in instances:
        if rnd.random() > keep:
            continue
        m = shift @ mw
        c = Vector(((lo[0] + hi[0]) / 2, lo[1], (lo[2] + hi[2]) / 2))     # the leaf's foot (its stalk end) at y = lo
        scale = Matrix.Diagonal((grow, grow, grow, 1.0))
        mm = m @ Matrix.Translation(c) @ scale @ Matrix.Translation(-c)
        tint = rnd.uniform(0.82, 1.0)
        phase = rnd.random()
        quads = [((lo[0], lo[1], 0.5 * (lo[2] + hi[2])), (hi[0], lo[1], 0.5 * (lo[2] + hi[2])),
                  (hi[0], hi[1], 0.5 * (lo[2] + hi[2])), (lo[0], hi[1], 0.5 * (lo[2] + hi[2])), 0)]
        if spray:
            mx = 0.5 * (lo[0] + hi[0])
            quads.append(((mx, lo[1], lo[2]), (mx, lo[1], hi[2]), (mx, hi[1], hi[2]), (mx, hi[1], lo[2]), 1))
        for *corners, cell in quads:
            vs = [bm.verts.new(mm @ Vector(p)) for p in corners]
            f = bm.faces.new(vs)
            us = [(0, 0), (1, 0), (1, 1), (0, 1)]
            for loop, (u, v), p in zip(f.loops, us, corners):
                pad = 4 / (ATLAS / 2)
                loop[uv].uv = ((cell + pad + u * (1 - 2 * pad)) * 0.5, pad + v * (1 - 2 * pad))
                h = (p[1] - lo[1]) / max(hi[1] - lo[1], 1e-6)
                loop[col] = (tint, phase, 0.0, h)
        count += 1
    # flowers and fruit: decimated, coloured per vertex, on the atlas's white corner
    if fruit is not None:
        fm = bpy.data.meshes.new_from_object(fruit.evaluated_get(dg))
        fobj = bpy.data.objects.new("FruitTmp", fm)
        bpy.context.scene.collection.objects.link(fobj)
        fobj.matrix_world = shift @ fruit.matrix_world
        r = min(1.0, 3000 / max(1, len(fm.polygons)))
        if r < 1.0:
            d = fobj.modifiers.new("dec", "DECIMATE"); d.ratio = r
            with bpy.context.temp_override(object=fobj, active_object=fobj):
                bpy.ops.object.modifier_apply(modifier=d.name)
        fm = fobj.data
        mats = [colour_of(m) for m in fm.materials] or [(0.7, 0.1, 0.1, 1)]
        for p in fm.polygons:
            c3 = mats[min(p.material_index, len(mats) - 1)]
            vs = [bm.verts.new(fobj.matrix_world @ fm.vertices[i].co) for i in p.vertices]
            try:
                f = bm.faces.new(vs)
            except ValueError:
                continue
            for loop in f.loops:
                loop[uv].uv = (1 - 2 / ATLAS, 1 - 2 / (ATLAS / 2))
                loop[col] = (c3[0], c3[1], c3[2], 0.0)
        bpy.data.objects.remove(fobj)
    bm.to_mesh(lm)
    bm.free()
    lobj = bpy.data.objects.new("Leaves", lm)
    bpy.context.scene.collection.objects.link(lobj)
    leaf = bpy.data.materials.new("Leaf")
    leaf.use_nodes = True
    nt = leaf.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    t = nt.nodes.new("ShaderNodeTexImage"); t.image = atlas
    nt.links.new(t.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(t.outputs["Alpha"], bsdf.inputs["Alpha"])
    if hasattr(leaf, "blend_method"):
        leaf.blend_method = "CLIP"
    lm.materials.append(leaf)

    # ---- one unit high, standing on its foot
    height = max(max((wobj.matrix_world @ Vector(c)).z for c in wobj.bound_box),
                 max((v.co.z for v in lm.vertices), default=0))
    s = Matrix.Diagonal((1 / height, 1 / height, 1 / height, 1.0))
    wobj.matrix_world = s @ wobj.matrix_world
    lm.transform(s)
    for o in list(bpy.context.scene.objects):
        o.select_set(o in (wobj, lobj))
    path = os.path.join(OUT, name + ".glb")
    bpy.ops.export_scene.gltf(filepath=path, use_selection=True, export_format="GLB", export_apply=True,
                              export_vertex_color="ACTIVE", export_image_format="AUTO", export_yup=True)
    print(f"PLANT {name}: wood {len(wobj.data.polygons)} tris, leaves {count}/{len(instances)} cards ({'sprays' if spray else 'blades'}), "
          f"height {height:.2f} m -> {path}")
    bpy.data.objects.remove(wobj)
    bpy.data.objects.remove(lobj)




def leaves_from_geometry(obj, keep_tris, rnd):
    """A mesh of real leaves (the willow): faces grouped by their leaf_id; each leaf's frame from its points (the
    longest spread = its length, the next = its width), its foot at the end nearer the leaf's wind pivot."""
    me = obj.data
    ids = me.attributes.get("leaf_id")
    piv = me.attributes.get("wind_pivot")
    groups = {}
    for p in me.polygons:
        lid = ids.data[p.vertices[0]].value if ids.domain == "POINT" else ids.data[p.index].value
        groups.setdefault(lid, set()).update(p.vertices)
    keys = list(groups)
    keep = min(1.0, keep_tris / (2 * len(keys)))
    grow = 1 / math.sqrt(keep)
    mw = obj.matrix_world
    cards = []
    for k in keys:
        if rnd.random() > keep:
            continue
        idx = list(groups[k])
        pts = np.array([(mw @ me.vertices[i].co)[:] for i in idx])
        c = pts.mean(0)
        _, _, vt = np.linalg.svd(pts - c, full_matrices=False)
        al, aw = vt[0], vt[1]
        pl = (pts - c) @ al
        pw = (pts - c) @ aw
        if piv is not None:
            foot = np.array((mw @ Vector(piv.data[idx[0]].vector[:]))[:])
            if np.dot(c - foot, al) < 0:
                al, pl = -al, -pl
        start = c + al * pl.min()
        L = (pl.max() - pl.min()) * grow
        W = max(pw.max() - pw.min(), 0.25 * (pl.max() - pl.min())) * grow
        cards.append((start, al, aw, L, W))
    return cards


def bark_material(src_mat):
    bark = bpy.data.materials.new("Bark")
    bark.use_nodes = True
    nt = bark.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    diff, nrm = image_of(src_mat, "Base Color"), image_of(src_mat, "Normal")
    if diff is not None:
        t = nt.nodes.new("ShaderNodeTexImage"); t.image = diff
        nt.links.new(t.outputs["Color"], bsdf.inputs["Base Color"])
    else:
        bsdf.inputs["Base Color"].default_value = colour_of(src_mat)
    if nrm is not None:
        t = nt.nodes.new("ShaderNodeTexImage"); t.image = nrm
        nm = nt.nodes.new("ShaderNodeNormalMap")
        nt.links.new(t.outputs["Color"], nm.inputs["Color"])
        nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])
    return bark


def willow_leaf_picture(base, path):
    """A willow leaf: a long narrow blade with a lighter midrib, in the leaf material's colour."""
    img = np.zeros((ATLAS // 2, ATLAS, 4), dtype=np.float32)
    H = Wc = ATLAS // 2
    ys, xs = np.mgrid[0:H, 0:Wc]
    t = (ys + 0.5) / H
    half = 0.5 * np.sin(np.clip(t, 0, 1) * math.pi) ** 0.8
    xn = (xs + 0.5) / Wc - 0.5
    inside = np.abs(xn) <= half * 0.98
    col = np.array([min(1.0, base[i] ** (1 / 2.2)) for i in range(3)])
    shade = 0.85 + 0.25 * (1 - np.abs(xn) / np.maximum(half, 1e-3))
    rgb = col[None, None, :] * shade[..., None]
    rgb[np.abs(xn) < 0.012] = np.minimum(1, col * 1.35)
    img[:, :Wc, :3] = rgb
    img[:, :Wc, 3] = inside
    img[0:8, ATLAS - 8:ATLAS] = (1, 1, 1, 1)
    rgbx, a = img[..., :3].copy(), img[..., 3] > 0.5
    for _ in range(12):
        filled = a.copy()
        acc = np.zeros_like(rgbx)
        cnt = np.zeros(a.shape, dtype=np.float32)
        for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            sh = np.roll(np.roll(filled, dy, 0), dx, 1)
            acc += np.roll(np.roll(rgbx, dy, 0), dx, 1) * sh[..., None]
            cnt += sh
        g = (~filled) & (cnt > 0)
        rgbx[g] = acc[g] / cnt[g][:, None]
        a = a | g
    img[..., :3] = rgbx
    atlas = bpy.data.images.new(os.path.basename(path), ATLAS, ATLAS // 2, alpha=True)
    atlas.pixels.foreach_set(img.ravel())
    atlas.filepath_raw = path
    atlas.file_format = "PNG"
    atlas.save()
    return atlas


def export_willow(name, wood_name, leaf_name, wood_tris, leaf_tris):
    wood = bpy.data.objects[wood_name]
    src_leaves = bpy.data.objects[leaf_name]
    for m in list(wood.modifiers) + list(src_leaves.modifiers):
        m.show_viewport = False                      # the wind modifiers off: the rest pose
    dg = bpy.context.evaluated_depsgraph_get()
    origin = wood.matrix_world.translation.copy()
    shift = Matrix.Translation(-origin)
    wmesh = bpy.data.meshes.new_from_object(wood.evaluated_get(dg))
    wobj = bpy.data.objects.new("Wood", wmesh)
    bpy.context.scene.collection.objects.link(wobj)
    wobj.matrix_world = shift @ wood.matrix_world
    ratio = min(1.0, wood_tris / max(1, sum(len(p.vertices) - 2 for p in wmesh.polygons)))
    if ratio < 1.0:
        dec = wobj.modifiers.new("dec", "DECIMATE")
        dec.ratio = ratio
        with bpy.context.temp_override(object=wobj, active_object=wobj):
            bpy.ops.object.modifier_apply(modifier=dec.name)
    wmesh = wobj.data
    wmesh.materials.clear()
    wmesh.materials.append(bark_material(wood.data.materials[0] if wood.data.materials else None))
    rnd = random.Random(11)
    cards = leaves_from_geometry(src_leaves, leaf_tris, rnd)
    lmat = src_leaves.data.materials[0] if src_leaves.data.materials else None
    atlas = willow_leaf_picture(colour_of(lmat), os.path.join(OUT, name + "_leaf.png"))
    lm = bpy.data.meshes.new("Leaves")
    bm = bmesh.new()
    colL = bm.loops.layers.color.new("Col")
    uvL = bm.loops.layers.uv.new("UVMap")
    pad = 4 / (ATLAS / 2)
    o = np.array(origin[:])
    for start, al, aw, L, W in cards:
        b = start - o
        corners = [b - aw * W / 2, b + aw * W / 2, b + aw * W / 2 + al * L, b - aw * W / 2 + al * L]
        vs = [bm.verts.new(Vector(p)) for p in corners]
        try:
            f = bm.faces.new(vs)
        except ValueError:
            continue
        tint, phase = rnd.uniform(0.82, 1.0), rnd.random()
        for loop, (uu, vv) in zip(f.loops, [(0, 0), (1, 0), (1, 1), (0, 1)]):
            loop[uvL].uv = ((pad + uu * (1 - 2 * pad)) * 0.5, pad + vv * (1 - 2 * pad))
            loop[colL] = (tint, phase, 0.0, vv)
    bm.to_mesh(lm)
    bm.free()
    lobj = bpy.data.objects.new("Leaves", lm)
    bpy.context.scene.collection.objects.link(lobj)
    leaf = bpy.data.materials.new("Leaf")
    leaf.use_nodes = True
    nt = leaf.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    t = nt.nodes.new("ShaderNodeTexImage"); t.image = atlas
    nt.links.new(t.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(t.outputs["Alpha"], bsdf.inputs["Alpha"])
    lm.materials.append(leaf)
    height = max(max((wobj.matrix_world @ Vector(cc)).z for cc in wobj.bound_box), max((v.co.z for v in lm.vertices), default=0))
    s = Matrix.Diagonal((1 / height, 1 / height, 1 / height, 1.0))
    wobj.matrix_world = s @ wobj.matrix_world
    lm.transform(s)
    for ob in list(bpy.context.scene.objects):
        ob.select_set(ob in (wobj, lobj))
    out = os.path.join(OUT, name + ".glb")
    bpy.ops.export_scene.gltf(filepath=out, use_selection=True, export_format="GLB", export_apply=True,
                              export_vertex_color="ACTIVE", export_image_format="AUTO", export_yup=True)
    print(f"PLANT {name}: wood {len(wobj.data.polygons)} tris, leaves {len(cards)} cards (real leaves), height {height:.2f} m -> {out}")


for job in JOBS:
    if job[1].startswith("@"):
        wood_name, leaf_name = job[1][1:].split(",")
        export_willow(job[0], wood_name, leaf_name, job[2], job[3])
    else:
        export(*job)

"""Shop thumbnails of Project Precision's rods and reels (unity/Assets/StreamingAssets/Models/factory), rendered with
Blender like tools/assets/render_tackle_thumbnails.py renders the Meshy ones: the same studio (three area lights, a
blue-grey world, transparent film, Cycles), the same framing (a rod's handle and butt section from the side, a reel
from the front left). The reels' meshes carry their finish in their names (<Group>_<finish>[_<rrggbb>]_L<n>, as
FactoryReel.FinishOf reads them), so the same plain finishes are made here; only LOD0 is kept.

    blender -b --factory-startup --python tools/unity/render_factory_thumbnails.py -- [--only rod_x,reel_y] [--missing] [--lures]

writes build/local/inventory_thumbnails/factory_<id>.png (320 px; with --lures <lure item id>.png for each lure item); --missing skips those already there. Then
tools/unity/add_factory_thumbnails.py puts them into the inventory atlas. Run from the repository root.
"""
import json
import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector

ROOT = Path.cwd()
MODELS = ROOT / "unity/Assets/StreamingAssets/Models/factory"
OUT = ROOT / "build/local/inventory_thumbnails"
OUT.mkdir(parents=True, exist_ok=True)
argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
only = set(argv[argv.index("--only") + 1].split(",")) if "--only" in argv else None
missing = "--missing" in argv

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.engine = "CYCLES"
scene.cycles.samples = 16
scene.cycles.use_denoising = True
scene.cycles.device = "CPU"
scene.render.resolution_x = scene.render.resolution_y = 320
scene.render.resolution_percentage = 100
scene.render.image_settings.color_mode = "RGBA"
scene.render.film_transparent = True
scene.world = bpy.data.worlds.new("Studio")
scene.world.use_nodes = True
scene.world.node_tree.nodes["Background"].inputs[0].default_value = (.37, .43, .53, 1)
scene.world.node_tree.nodes["Background"].inputs[1].default_value = .7
camera = bpy.data.objects.new("Camera", bpy.data.cameras.new("Camera"))
scene.collection.objects.link(camera)
scene.camera = camera
camera.data.type = "ORTHO"
camera.data.clip_start = .001
for name, position, energy, size in (("Key", (2, -3, 4), 530, 2.2), ("Fill", (-2, -2, 1), 260, 2.5), ("Rim", (1, 2, 3), 500, 1.8)):
    light = bpy.data.lights.new(name, "AREA")
    light.energy, light.size = energy, size
    obj = bpy.data.objects.new(name, light)
    scene.collection.objects.link(obj)
    obj.location = position
    obj.rotation_euler = (-obj.location).to_track_quat("-Z", "Y").to_euler()
studio = set(scene.objects)

# FactoryReel.MaterialFor: (sRGB colour, metallic, smoothness)
FINISHES = {
    "anodized": ((.16, .165, .18), .9, .6), "polished": ((.8, .8, .82), 1, .88), "brushed": ((.55, .56, .58), 1, .55),
    "satin_plastic": ((.05, .05, .055), 0, .45), "eva": ((.04, .04, .04), 0, .2), "gunmetal": ((.16, .165, .18), 1, .62),
    "rubber": ((.05, .05, .055), 0, .32), "graphite": ((.07, .072, .078), .2, .5), "copper": ((.56, .24, .12), 1, .66),
    "satin": ((.62, .63, .65), 1, .7),
}
materials = {}


def lin(v):
    return v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4


def finish_material(node):
    """The finish of a reel mesh named <Group>_<finish>[_<rrggbb>]_L<n> (None: not such a name)."""
    parts = node.split(".")[0].split("_")
    if len(parts) < 3 or len(parts[-1]) != 2 or parts[-1][0] != "L":
        return None
    hexa = parts[-2]
    colour = None
    if len(parts) >= 4 and len(hexa) == 6:
        try:
            rgb = int(hexa, 16)
            colour = ((rgb >> 16 & 255) / 255, (rgb >> 8 & 255) / 255, (rgb & 255) / 255)
            finish = "_".join(parts[1:-2])
        except ValueError:
            finish = parts[1]
    else:
        finish = parts[1]
    key = finish + "#" + (hexa if colour else "")
    if key in materials:
        return materials[key]
    base, metal, smooth = FINISHES.get(finish, ((.8, .8, .82), 1, .85))
    mat = bpy.data.materials.new("Factory_" + key)
    mat.use_nodes = True
    p = mat.node_tree.nodes.get("Principled BSDF")
    p.inputs["Base Color"].default_value = (*(lin(v) for v in (colour or base)), 1)
    p.inputs["Metallic"].default_value = metal
    p.inputs["Roughness"].default_value = 1 - smooth
    materials[key] = mat
    return mat


def render(key, direction, roll=0, frame=None, margin=1.15, at=None, size=None):
    """As render_tackle_thumbnails.render: frame = the objects the camera fits (default all); at/size: a fixed
    centre (Blender metres) and picture width instead."""
    objects = [o for o in scene.objects if o not in studio]
    bpy.context.view_layer.update()
    points = [o.matrix_world @ Vector(v) for o in (frame or objects) if o.type in {"MESH", "CURVE"} for v in o.bound_box]
    center = at if at is not None else Vector(tuple((min(p[k] for p in points) + max(p[k] for p in points)) * .5 for k in range(3)))
    for o in objects:
        if o.parent not in objects:
            o.location -= center
    camera.location = Vector(direction).normalized() * 7
    camera.rotation_euler = (-camera.location).to_track_quat("-Z", "Y").to_euler()
    camera.rotation_euler.rotate_axis("Z", math.radians(roll))
    inv = camera.rotation_euler.to_matrix().transposed()
    local = [inv @ (p - center) for p in points]
    camera.data.ortho_scale = size if size else max(max(p[i] for p in local) - min(p[i] for p in local) for i in (0, 1)) * margin
    scene.render.filepath = str(OUT / (key.replace("/", "_") + ".png"))
    bpy.ops.render.render(write_still=True)


def clear():
    for o in [o for o in scene.objects if o not in studio]:
        bpy.data.objects.remove(o, do_unlink=True)
    for block in (bpy.data.meshes, bpy.data.images):
        for item in list(block):
            if item.users == 0:
                block.remove(item)
    for mat in list(bpy.data.materials):
        if mat.users == 0 and not mat.name.startswith("Factory_"):
            bpy.data.materials.remove(mat)


def subtree(obj):
    yield obj
    for c in obj.children:
        yield from subtree(c)


def lure_thumbnails():
    """--lures: one picture per lure item (Models/factory/lure_*.json lists each colourway's items): the hero GLB with
    the colourway's pictures on its baked parts and its factors on the small parts, from the side and a little above."""
    n = 0
    for info_path in sorted(MODELS.glob("lure_*.json")):
        info = json.loads(info_path.read_text(encoding="utf8"))
        sid = info["id"]
        wanted = [cw for cw in info["colourways"] if cw.get("items")]
        if only:
            wanted = [cw for cw in wanted if sid in only or any(i in only for i in cw["items"])]
        if missing:
            wanted = [cw for cw in wanted if not all((OUT / (i + ".png")).is_file() for i in cw["items"])]
        if not wanted:
            continue
        bpy.ops.import_scene.gltf(filepath=str(MODELS / (sid + ".glb")))
        objects = [o for o in scene.objects if o not in studio]
        # the importer's bone shape (an Icosphere 2 m across, hidden) is no part of the lure: it made the soft baits
        # specks in the first test
        shapes = {pb.custom_shape for o in objects if o.type == "ARMATURE" for pb in o.pose.bones if pb.custom_shape}
        meshes = [o for o in objects if o.type == "MESH" and o not in shapes and not o.hide_render]
        bpy.context.view_layer.update()
        pts = [o.matrix_world @ Vector(v) for o in meshes for v in o.bound_box]
        dims = [max(p[k] for p in pts) - min(p[k] for p in pts) for k in range(3)]
        # seen along the thinnest side (a spoon from its face, a wobbler from its flank), a little from above and
        # from ahead; a lure lying flat (thinnest = up) from above, tilted towards its flank
        thin = min(range(3), key=lambda k: dims[k])
        long_ = max(range(3), key=lambda k: dims[k])
        # from the side the painted faces look at (a spoon's painted face, not its polished back)
        facing = Vector((0.0, 0.0, 0.0))
        painted = 0.0
        for o in meshes:
            names = [s.material.name if s.material else "" for s in o.material_slots]
            rot = o.matrix_world.to_3x3()
            for poly in o.data.polygons:
                if poly.material_index < len(names) and ("_paint" in names[poly.material_index] or "blade_face" in names[poly.material_index]):
                    facing += rot @ poly.normal * poly.area
                    painted += poly.area
        # a painted face turned one way (a spoon's) is the axis to look along: a bent narrow spoon's bounds are
        # thinner across than through, and it was seen edge-on as a bar
        if painted > 0 and facing.length > 0.5 * painted:
            thin = max(range(3), key=lambda k: abs(facing[k]))
            long_ = max((k for k in range(3) if k != thin), key=lambda k: dims[k])
        bladed = any("blade_face" in (s.material.name if s.material else "") for o in meshes for s in o.material_slots)
        d = [0.0, 0.0, 0.0]
        # a spinner more from the side: its blade's face and its body both
        d[thin] = (1.0 if facing[thin] > 1e-9 else -1.0) * (0.55 if bladed else 1.0)
        d[long_] += 0.22
        if thin != 2:
            d[2] += 0.35
        else:
            side = 3 - thin - long_
            d[side] -= 0.35
        direction = tuple(d)
        # the baked materials' pictures as imported (to swap) and the small parts' materials
        originals = {}
        for mat in {s.material for o in meshes for s in o.material_slots if s.material is not None}:
            if not mat.use_nodes:
                continue
            for node in mat.node_tree.nodes:
                if node.type == "TEX_IMAGE" and node.image is not None:
                    originals.setdefault(mat.name, []).append((node, node.image))
        loaded = {}
        for cw in wanted:
            for mat_name, nodes in originals.items():
                for node, image in nodes:
                    node.image = image
                    if cw.get("textures"):
                        stem = image.name.split(".")[0]
                        for kind in ("albedo", "orm"):
                            if stem.endswith("_" + kind):
                                f = MODELS.parent / (cw["textures"] + "/" + stem + ".png")
                                if f.is_file():
                                    if str(f) not in loaded:
                                        loaded[str(f)] = bpy.data.images.load(str(f))
                                        loaded[str(f)].colorspace_settings.name = image.colorspace_settings.name
                                    node.image = loaded[str(f)]
            used = {s.material.name: s.material for o in meshes for s in o.material_slots if s.material is not None}
            for key, f in (cw.get("factors") or {}).items():
                mat = used.get("game_" + key)
                p = mat.node_tree.nodes.get("Principled BSDF") if mat and mat.use_nodes else None
                if p is not None:
                    bc = f.get("base_colour", [.8, .8, .8])
                    p.inputs["Base Color"].default_value = (bc[0], bc[1], bc[2], 1)
                    p.inputs["Metallic"].default_value = f.get("metallic", 0)
                    p.inputs["Roughness"].default_value = f.get("roughness", .5)
            first = cw["items"][0]
            render(first, direction, 0, frame=meshes, margin=1.12)
            for other in cw["items"][1:]:
                (OUT / (other + ".png")).write_bytes((OUT / (first + ".png")).read_bytes())
            n += len(cw["items"])
            print(f"THUMB lure {sid} {cw['key']} -> {', '.join(cw['items'])}", flush=True)
        for image in loaded.values():
            bpy.data.images.remove(image)
        clear()
    print(f"THUMBS {n} lure items rendered -> {OUT}")


lures = "--lures" in argv
if lures:
    lure_thumbnails()

done = 0
for path in ([] if lures else sorted(MODELS.glob("*.glb"))):
    stem = path.stem
    if only and stem not in only:
        continue
    key = "factory/" + stem
    if missing and (OUT / (key.replace("/", "_") + ".png")).is_file():
        continue
    bpy.ops.import_scene.gltf(filepath=str(path))
    objects = [o for o in scene.objects if o not in studio]
    if stem.startswith("rod_"):
        # the handle, the reel seat and the butt of the blank (as the Meshy rods' thumbnails)
        named = {o.name.split(".")[0]: o for o in objects}
        for name, o in named.items():
            if name.startswith("Seg") and name[3:].isdigit() and int(name[3:]) > 1:
                for c in list(subtree(o)):
                    bpy.data.objects.remove(c, do_unlink=True)
        objects = [o for o in scene.objects if o not in studio]
        handle = [o for o in objects if o.name.startswith("Handle") and o.type == "MESH"]
        if not handle and "Handle" in named:
            handle = [o for o in subtree(named["Handle"]) if o.type == "MESH"]
        # factory handles run 0.1-0.74 m: fitted whole, a long one came out as a hairline; a fixed 0.42 m round the
        # reel seat (json mounts_m.ReelMount, glTF (x, y, z) -> Blender (x, -z, y)) shows the seat and the grips
        at = None
        info = path.with_suffix(".json")
        if info.is_file():
            mount = json.loads(info.read_text(encoding="utf8")).get("mounts_m", {}).get("ReelMount")
            if mount:
                at = Vector((mount[0], -mount[2], mount[1] + .04))
        render(key, (.35, -1, .2), -38, frame=handle or None, margin=1.05, at=at, size=.42 if at is not None else None)
    else:
        for o in objects:
            if o.type != "MESH":
                continue
            name = o.name if "_L" in o.name else (o.parent.name if o.parent else o.name)
            level = name.split(".")[0][-1]
            if "_L" in name and level in "12":
                bpy.data.objects.remove(o, do_unlink=True)
                continue
            if (mat := finish_material(name)) is not None:
                o.data.materials.clear()
                o.data.materials.append(mat)
        render(key, (-1, -1.3, .65), -18)
    clear()
    done += 1
    print(f"THUMB {key} ({done})", flush=True)
if not lures:
    print(f"THUMBS {done} rendered -> {OUT}")

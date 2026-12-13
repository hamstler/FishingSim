"""Shop thumbnails of Project Precision's rods and reels (unity/Assets/StreamingAssets/Models/factory), rendered with
Blender like tools/assets/render_tackle_thumbnails.py renders the Meshy ones: the same studio (three area lights, a
blue-grey world, transparent film, Cycles), the same framing (a rod's handle and butt section from the side, a reel
from the front left). The reels' meshes carry their finish in their names (<Group>_<finish>[_<rrggbb>]_L<n>, as
FactoryReel.FinishOf reads them), so the same plain finishes are made here; only LOD0 is kept.

    blender -b --factory-startup --python tools/unity/render_factory_thumbnails.py -- [--only rod_x,reel_y] [--missing]

writes build/local/inventory_thumbnails/factory_<id>.png (320 px); --missing skips those already there. Then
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


done = 0
for path in sorted(MODELS.glob("*.glb")):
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
print(f"THUMBS {done} rendered -> {OUT}")

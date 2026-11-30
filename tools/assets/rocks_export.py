"""Rock models for the slopes from Poly Haven's CC0 rocks (fetched by `polyhaven.py --model --res 4k <ids>` into
assets/models/<id>.glb, then moved to assets/models_src/rocks: the game never loads the raw scans): run in Blender.

    blender -b --python tools/assets/rocks_export.py -- OUT_DIR TRIS id [id ...]

Every mesh object of a model becomes its own rock (the moss sets hold several stones): transforms applied, decimated
to TRIS triangles (the game draws hundreds of them instanced), laid so its footprint's middle is at the origin and its
lowest point on y = 0, scaled so its longer side across the ground is 1 m (the game picks each rock's size), smooth
normals; written as OUT_DIR/<id>[_<n>].glb with its photographed pictures (WebP).
"""
import os
import sys

import bpy

argv = sys.argv[sys.argv.index("--") + 1:]
OUT = argv[0]
TRIS = int(argv[1])
IDS = argv[2:]
ROOT = os.path.join(os.path.dirname(__file__), "..", "..", "assets", "models_src", "rocks")
os.makedirs(OUT, exist_ok=True)


def clear():
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    for m in list(bpy.data.meshes):
        bpy.data.meshes.remove(m)


def tris(o):
    return sum(len(p.vertices) - 2 for p in o.data.polygons)


for mid in IDS:
    clear()
    bpy.ops.import_scene.gltf(filepath=os.path.join(ROOT, f"{mid}.glb"))
    meshes = [o for o in bpy.data.objects if o.type == "MESH"]
    # tiny bits of a set (pebbles, chips) are not worth a model of their own
    big = max(max(o.dimensions) for o in meshes)
    meshes = [o for o in meshes if max(o.dimensions) > big * 0.18]
    for n, o in enumerate(sorted(meshes, key=lambda o: -max(o.dimensions))):
        for other in bpy.data.objects:
            other.select_set(False)
        o.select_set(True)
        bpy.context.view_layer.objects.active = o
        o.parent = None
        bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
        # (a scan's seams stall one collapse short of the goal: again until it is within 10 %, welded first)
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.mesh.remove_doubles(threshold=0.0001)
        bpy.ops.object.mode_set(mode="OBJECT")
        for _ in range(4):
            t = tris(o)
            if t <= TRIS * 1.1:
                break
            d = o.modifiers.new("dec", "DECIMATE")
            d.ratio = TRIS / t
            bpy.ops.object.modifier_apply(modifier="dec")
        # footprint centre to the origin, the lowest point on the ground, 1 m across
        vs = [v.co for v in o.data.vertices]
        xs, ys, zs = [v.x for v in vs], [v.y for v in vs], [v.z for v in vs]
        cx, cy, z0 = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2, min(zs)
        k = 1.0 / max(max(xs) - min(xs), max(ys) - min(ys), 1e-6)
        for v in o.data.vertices:
            v.co.x = (v.co.x - cx) * k
            v.co.y = (v.co.y - cy) * k
            v.co.z = (v.co.z - z0) * k
        o.location = (0, 0, 0)
        for p in o.data.polygons:
            p.use_smooth = True
        name = mid if len(meshes) == 1 else f"{mid}_{n}"
        o.name = name
        o.data.name = name
        path = os.path.join(OUT, name + ".glb")
        bpy.ops.export_scene.gltf(filepath=path, use_selection=True, export_format="GLB", export_yup=True,
                                  export_image_format="WEBP", export_apply=True, export_tangents=True)
        print("ROCK", name, "tris", tris(o), "height", round((max(zs) - z0) * k, 3), "->", path)

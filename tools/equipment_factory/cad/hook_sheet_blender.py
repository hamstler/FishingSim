"""Renders hook GLBs (cad/hook_series.py) one tile each in the studio, for the QA contact sheets.

    blender -b --factory-startup --python tools/equipment_factory/cad/hook_sheet_blender.py -- OUT_DIR [--fixed R_MM]
        [--res 560x420] [--samples 40] [--transparent 1] a.glb b.glb ...

Each tile is OUT_DIR/<glb name>.png, a side view a little from the front (the hook's plane faces the camera). Without
--fixed every hook fills its tile (shapes compared); with --fixed R_MM all share one scale (sizes compared). --transparent 1: no backdrop (the shop's thumbnails).
"""
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)

import bpy  # noqa: E402
from mathutils import Vector  # noqa: E402

from efactory import studio  # noqa: E402


def main():
    a = sys.argv[sys.argv.index("--") + 1:]
    out = a.pop(0)
    fixed, res, samples, transparent = None, (560, 420), 40, False
    while a and a[0].startswith("--"):
        k = a.pop(0)
        v = a.pop(0)
        if k == "--fixed":
            fixed = float(v)
        elif k == "--res":
            res = tuple(int(x) for x in v.split("x"))
        elif k == "--samples":
            samples = int(v)
        elif k == "--transparent":
            transparent = v == "1"
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob)
    studio.setup_render(samples, res)
    bpy.context.scene.render.film_transparent = transparent
    st = studio.Studio()
    os.makedirs(out, exist_ok=True)
    for path in a:
        before = set(bpy.data.objects)
        path = os.path.abspath(path)
        # Blender 5's importer takes the file as a directory and a list of names
        bpy.ops.import_scene.gltf(filepath=path, directory=os.path.dirname(path) + os.sep,
                                  files=[{"name": os.path.basename(path)}])
        new = [ob for ob in bpy.data.objects if ob not in before]
        meshes = [ob for ob in new if ob.type == 'MESH']
        bpy.context.view_layer.update()
        pts = [ob.matrix_world @ Vector(c) for ob in meshes for c in ob.bound_box]
        lo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
        hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
        centre = (lo + hi) / 2
        radius = fixed * 0.001 if fixed else (hi - lo).length / 2
        dist = studio.frame_distance(radius, 85.0, aspect=res[1] / res[0])
        name = os.path.splitext(os.path.basename(path))[0]
        st.shoot(os.path.join(out, name + ".png"), tuple(centre / studio.MM), (0.28, -1.0, 0.18), dist, 85.0, (0, 0, 1))
        for ob in new:
            bpy.data.objects.remove(ob)


main()

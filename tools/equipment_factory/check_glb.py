"""Imports an exported GLB into an empty scene (as the game would get it), lists its node tree and renders it in the
studio, so the game LOD is checked by eye, not trusted from the master's renders.

    blender -b --factory-startup --python tools/equipment_factory/check_glb.py -- MODEL.glb OUT_DIR
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy  # noqa: E402
from mathutils import Vector  # noqa: E402

from efactory import studio  # noqa: E402

a = sys.argv[sys.argv.index("--") + 1:]
glb, out = a[0], a[1]
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o)
bpy.ops.import_scene.gltf(filepath=glb)
lo = Vector((1e9,) * 3)
hi = -lo
tris = 0
for o in bpy.data.objects:
    depth = 0
    p = o.parent
    while p:
        depth += 1
        p = p.parent
    n = sum(len(f.vertices) - 2 for f in o.data.polygons) if o.type == 'MESH' else 0
    tris += n
    print("[glb] %s%s %s %d" % ("  " * depth, o.name, o.type, n))
    if o.type == 'MESH':
        for c in o.bound_box:
            w = o.matrix_world @ Vector(c)
            lo = Vector(map(min, lo, w))
            hi = Vector(map(max, hi, w))
print("[glb] triangles %d, size mm %s" % (tris, [round((h - l) * 1000, 1) for l, h in zip(lo, hi)]))
studio.setup_render(96, (1200, 900))
st = studio.Studio()
c = (lo + hi) / 2 * 1000
far = studio.frame_distance((hi - lo).length / 2)
# glTF import turns +Y up back into Blender's Z up: the same views as the master
st.shoot(os.path.join(out, "glb_three_quarter.png"), tuple(c), (-0.72, 0.78, 0.32), far * 0.95, 85)
st.shoot(os.path.join(out, "glb_right.png"), tuple(c), (1, 0, 0), far, 85)

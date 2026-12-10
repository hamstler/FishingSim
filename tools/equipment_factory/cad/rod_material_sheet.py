"""Material close-ups of textured game GLBs (Blender, headless, through the heavy queue): each rod as the game gets it
(its own materials and shared textures, imported by Blender's glTF importer), photographed in the product studio.

    blender -b --factory-startup --python cad/rod_material_sheet.py -- BUILDS OUT id1,id2,... [--samples 96]
        [--shots handle,grip,macro,butt,seat,guide,whip,blank,tip] [--suffix ""|_lod1|...]

Writes OUT/<id>_<shot>.png. Frame: the rod along +X (x = rig y), guides down (-Z), camera from -Y."""
import json
import math
import os
import sys

import bpy
from mathutils import Matrix

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from efactory.studio import Studio, setup_render  # noqa: E402

TURN = Matrix(((0, 0, 1, 0), (-1, 0, 0, 0), (0, -1, 0, 0), (0, 0, 0, 1)))   # rig -> rod along +X, guides down


def args():
    a = sys.argv[sys.argv.index("--") + 1:]
    o = {"samples": "96", "shots": "handle,grip,macro,butt,seat,guide,whip,blank,tip", "suffix": ""}
    pos = []
    i = 0
    while i < len(a):
        if a[i].startswith("--"):
            o[a[i][2:]] = a[i + 1]
            i += 2
        else:
            pos.append(a[i])
            i += 1
    o["builds"], o["out"] = pos[0], pos[1]
    o["ids"] = [s.strip() for s in pos[2].split(",") if s.strip()]
    return o


def clear():
    for ob in list(bpy.data.objects):
        if ob.type in ('MESH', 'EMPTY'):
            bpy.data.objects.remove(ob)
    for m in list(bpy.data.meshes):
        bpy.data.meshes.remove(m)
    for m in list(bpy.data.materials):
        bpy.data.materials.remove(m)
    for im in list(bpy.data.images):
        if im.users == 0:
            bpy.data.images.remove(im)


def load(path):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=path)
    new = [o for o in bpy.data.objects if o not in before]
    root = [o for o in new if o.parent is None][0]
    turn = bpy.data.objects.new("Turn", None)
    bpy.context.scene.collection.objects.link(turn)
    turn.matrix_world = TURN
    root.parent = turn
    missing = [im.name for im in bpy.data.images if im.source == 'FILE' and not im.has_data and im.size[0] == 0]
    if missing:
        print("[rod_material_sheet] WARNING missing pictures:", missing, flush=True)
    return new


def shots(info):
    """name -> (target mm in the turned frame (x = rig y, z = rig z), direction from the target, distance m, lens)"""
    g0 = info["guides"][0]
    tip = info["length_mm"] - 330.0
    mid = 0.45 * tip
    front = (0.18, -1.0, 0.42)
    return {
        "handle": ((-60.0, 0, 0), (0.1, -1.0, 0.35), 0.62, 50),
        "grip":   ((-200.0, 0, 0), front, 0.2, 85),
        "macro":  ((-180.0, 0, 6.0), (0.05, -1.0, 0.6), 0.075, 100),
        "butt":   ((-318.0, 0, 0), (-0.8, -1.0, 0.3), 0.12, 85),
        "seat":   ((80.0, 0, -6.0), (0.25, -1.0, -0.15), 0.2, 85),
        "guide":  ((g0["y"], 0, g0["centre_z"] * 0.5), (0.35, -1.0, -0.25), max(0.11, -g0["centre_z"] * 0.0034), 85),
        "whip":   ((g0["y"], 0, -3.0), (0.15, -1.0, -0.3), 0.11, 85),
        "blank":  ((mid, 0, 0), (0.12, -1.0, 0.45), 0.07, 100),
        "tip":    ((tip - 18.0, 0, -2.0), (0.3, -1.0, 0.2), 0.07, 100),
    }


def main():
    o = args()
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob)
    setup_render(int(o["samples"]), (1400, 933))
    st = Studio()
    want = o["shots"].split(",")
    for rid in o["ids"]:
        clear()
        info = json.load(open(os.path.join(o["builds"], rid, rid + ".json"), encoding="utf-8"))
        load(os.path.join(o["builds"], rid, rid + o["suffix"] + ".glb"))
        for name, (tgt, d, dist, lens) in shots(info).items():
            if name not in want:
                continue
            st.shoot(os.path.join(o["out"], "%s%s_%s.png" % (rid, o["suffix"], name)), tgt, d, dist, lens=lens)
    print("[rod_material_sheet] done", flush=True)


if __name__ == "__main__":
    main()

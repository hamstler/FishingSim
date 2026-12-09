"""Lineup renders of catalogue rods (Blender, headless, through the heavy queue): the game GLBs as the game gets
them (their own PBR factors), side by side, butts aligned, guides down, at true scale.

    blender -b --factory-startup --python cad/rod_lineup.py -- BUILDS OUT SHEET id1,id2,... [--samples 64]

BUILDS/<id>/<id>.glb come from rod_catalog_build.py. Writes OUT/SHEET_full.png (orthographic, the whole length of
the longest rod) and OUT/SHEET_handle.png (the first 1.25 m from the butt), and OUT/SHEET.json (row order and the
rows' pixel heights) for rod_lineup_label.py, which adds the captions."""
import json
import math
import os
import sys

import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from efactory.studio import setup_render  # noqa: E402

TURN = Matrix(((0, 0, 1, 0), (-1, 0, 0, 0), (0, -1, 0, 0), (0, 0, 0, 1)))   # rig -> rod along +X, guides down
ROW = 0.095      # m between rods
BUTT = -0.33     # the rig's butt (m)


def args():
    a = sys.argv[sys.argv.index("--") + 1:]
    o = {"samples": "64"}
    pos = []
    i = 0
    while i < len(a):
        if a[i].startswith("--"):
            o[a[i][2:]] = a[i + 1]
            i += 2
        else:
            pos.append(a[i])
            i += 1
    o["builds"], o["out"], o["sheet"] = pos[0], pos[1], pos[2]
    o["ids"] = [s.strip() for s in pos[3].split(",") if s.strip()]
    return o


def load(builds, rid, z):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=os.path.join(builds, rid, rid + ".glb"))
    new = [o for o in bpy.data.objects if o not in before]
    root = [o for o in new if o.parent is None][0]
    turn = bpy.data.objects.new("Turn_" + rid, None)
    bpy.context.scene.collection.objects.link(turn)
    turn.matrix_world = Matrix.Translation((0, 0, z)) @ TURN
    root.parent = turn
    return [o for o in new if o.type == 'MESH']


def camera(x0, x1, z0, z1, res_x):
    cd = bpy.data.cameras.new("Cam")
    cd.type = 'ORTHO'
    w = x1 - x0
    h = z1 - z0
    cd.ortho_scale = max(w, h)
    cam = bpy.data.objects.new("Cam", cd)
    bpy.context.scene.collection.objects.link(cam)
    bpy.context.scene.camera = cam
    # from the front (-Y), a little from above so the guides' rings read
    tilt = math.radians(12)
    tgt = Vector(((x0 + x1) / 2, 0, (z0 + z1) / 2))
    d = Vector((0, -math.cos(tilt), math.sin(tilt)))
    cam.location = tgt + d * 5.0
    cam.rotation_euler = (-d).to_track_quat('-Z', 'Z').to_euler()
    cd.clip_start, cd.clip_end = 0.01, 20
    sc = bpy.context.scene
    sc.render.resolution_x = res_x
    sc.render.resolution_y = max(64, int(round(res_x * h / w)))
    return cam


def lights():
    for name, rot, e in (("KeySun", (math.radians(50), 0, math.radians(-25)), 3.2),
                         ("FillSun", (math.radians(70), 0, math.radians(150)), 0.8)):
        ld = bpy.data.lights.new(name, 'SUN')
        ld.energy = e
        ld.angle = math.radians(6)
        ob = bpy.data.objects.new(name, ld)
        ob.rotation_euler = rot
        bpy.context.scene.collection.objects.link(ob)


def main():
    o = args()
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob)
    setup_render(int(o["samples"]), (1600, 400))
    lights()
    infos = [json.load(open(os.path.join(o["builds"], rid, rid + ".json"), encoding="utf-8")) for rid in o["ids"]]
    longest = max(info["length_mm"] for info in infos) / 1000.0
    global ROW
    ROW = max(ROW, longest * 0.024)          # rows far enough apart for their captions in the full-length shot
    rows = []
    for i, (rid, info) in enumerate(zip(o["ids"], infos)):
        z = -i * ROW
        load(o["builds"], rid, z)
        rows.append({"id": rid, "z": z, "length_m": info["length_mm"] / 1000.0})
    os.makedirs(o["out"], exist_ok=True)
    z0, z1 = -(len(rows) - 1) * ROW - ROW * 0.7, ROW * 0.6
    meta = {"rows": rows, "row_m": ROW, "z_top": z1, "z_bottom": z0, "shots": {}}
    for name, x0, x1, res in (("full", BUTT - 0.08, BUTT + longest + 0.08, 3600),
                              ("handle", BUTT - 0.05, BUTT + 1.25, 2400)):
        cam = camera(x0, x1, z0, z1, res)
        sc = bpy.context.scene
        sc.render.filepath = os.path.join(o["out"], "%s_%s.png" % (o["sheet"], name))
        bpy.ops.render.render(write_still=True)
        meta["shots"][name] = {"x0": x0, "x1": x1, "w": sc.render.resolution_x, "h": sc.render.resolution_y}
        print("[rod_lineup] wrote", sc.render.filepath, flush=True)
        bpy.data.objects.remove(cam)
    json.dump(meta, open(os.path.join(o["out"], o["sheet"] + ".json"), "w", encoding="utf-8"), indent=1)


if __name__ == "__main__":
    main()

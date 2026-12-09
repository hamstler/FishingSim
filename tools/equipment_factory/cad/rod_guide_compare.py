"""Close-ups of one rod's guides in two builds (e.g. before and after a budget fit), one above the other (Blender,
headless, through the heavy queue).

    blender -b --factory-startup --python cad/rod_guide_compare.py -- BUILDS_A BUILDS_B ID OUT [--suffix _lod2]
        [--guides 1,mid,last,tip] [--samples 48]

Reads BUILDS_X/ID/ID<suffix>.glb and the guides from BUILDS_B/ID/ID.json. Writes OUT/ID<suffix>_g<name>_A.png and _B.png,
orthographic close-ups of each guide from in front and above."""
import json
import os
import sys

import bpy
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from cad.rod_lineup import lights, load  # noqa: E402
from efactory.studio import setup_render  # noqa: E402


def args():
    a = sys.argv[sys.argv.index("--") + 1:]
    o = {"suffix": "", "guides": "1,mid,last,tip", "samples": "48"}
    pos = []
    i = 0
    while i < len(a):
        if a[i].startswith("--"):
            o[a[i][2:]] = a[i + 1]
            i += 2
        else:
            pos.append(a[i])
            i += 1
    o["a"], o["b"], o["id"], o["out"] = pos
    return o


def main():
    o = args()
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob)
    setup_render(int(o["samples"]), (800, 800))
    lights()
    info = json.load(open(os.path.join(o["b"], o["id"], o["id"] + ".json"), encoding="utf-8"))
    rid = o["id"]
    gap = 0.07
    for k, (d, z) in enumerate(((o["a"], 0.0), (o["b"], -gap))):
        tmp = os.path.join(o["out"], "_link%d" % k)
        os.makedirs(os.path.join(tmp, rid), exist_ok=True)
        src = os.path.join(d, rid, rid + o["suffix"] + ".glb")
        dst = os.path.join(tmp, rid, rid + ".glb")
        if os.path.exists(dst):
            os.remove(dst)
        with open(src, "rb") as f, open(dst, "wb") as g:
            g.write(f.read())
        load(tmp, rid, z)
    guides = [g for g in info["guides"] if g["index"] != "tip"]
    tip = [g for g in info["guides"] if g["index"] == "tip"][0]
    pick = {"1": guides[0], "mid": guides[len(guides) // 2], "last": guides[-1], "tip": tip}
    sc = bpy.context.scene
    os.makedirs(o["out"], exist_ok=True)
    for name in o["guides"].split(","):
        g = pick[name.strip()]
        x = g["y"] / 1000.0
        hgt = abs(g.get("centre_z", 10.0)) / 1000.0
        for row, z in (("A", 0.0), ("B", -gap)):
            cd = bpy.data.cameras.new("Cam")
            cd.type = 'ORTHO'
            cd.ortho_scale = max(0.018, 2.4 * hgt)
            cam = bpy.data.objects.new("Cam", cd)
            sc.collection.objects.link(cam)
            sc.camera = cam
            d = Vector((0.45, -0.8, 0.35)).normalized()
            tgt = Vector((x, 0, z - hgt * 0.55))
            cam.location = tgt + d * 1.0
            cam.rotation_euler = (-d).to_track_quat('-Z', 'Z').to_euler()
            cd.clip_start, cd.clip_end = 0.01, 3
            sc.render.resolution_x = sc.render.resolution_y = 700
            sc.render.filepath = os.path.join(o["out"], "%s%s_g%s_%s.png" % (rid, o["suffix"], name.strip(), row))
            bpy.ops.render.render(write_still=True)
            print("[guide_compare] wrote", sc.render.filepath, flush=True)
            bpy.data.objects.remove(cam)

main()

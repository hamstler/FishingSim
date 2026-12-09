"""Equipment factory entry point (runs inside Blender, headless):

    blender -b --factory-startup --python tools/equipment_factory/build.py -- SPEC.json OUT_DIR [--render all|quick|none]
        [--views front,left,...] [--blend] [--samples N] [--res WxH]

Builds the model from its JSON spec, prints the part tree and triangle counts into OUT_DIR/stats.json, saves the
editable master as OUT_DIR/<id>_master.blend (with --blend) and renders the product views into OUT_DIR/renders/.
"""
import json
import math
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import bpy  # noqa: E402
from mathutils import Vector  # noqa: E402

from efactory import geo, mat, studio  # noqa: E402
from efactory.reel_spinning import SpinningReel  # noqa: E402


def args():
    a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    opt = {"render": "quick", "views": None, "blend": False, "samples": 160, "res": (1600, 1200), "export": False}
    pos = []
    i = 0
    while i < len(a):
        if a[i] == "--render":
            opt["render"] = a[i + 1]
            i += 2
        elif a[i] == "--views":
            opt["views"] = a[i + 1].split(",")
            i += 2
        elif a[i] == "--export":
            opt["export"] = True
            i += 1
        elif a[i] == "--blend":
            opt["blend"] = True
            i += 1
        elif a[i] == "--samples":
            opt["samples"] = int(a[i + 1])
            i += 2
        elif a[i] == "--res":
            w, h = a[i + 1].lower().split("x")
            opt["res"] = (int(w), int(h))
            i += 2
        else:
            pos.append(a[i])
            i += 1
    return pos[0], pos[1], opt


def clear():
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    for c in list(bpy.data.collections):
        bpy.data.collections.remove(c)


def tree(ob, depth=0, out=None):
    out = out if out is not None else []
    tris = geo.stats([ob]) if ob.type == 'MESH' else 0
    item = {"name": ob.name, "depth": depth, "type": ob.type, "tris": tris,
            "location_mm": [round(v / geo.MM, 3) for v in ob.matrix_world.translation]}
    if ob.type == 'MESH':
        use = {}
        for p in ob.data.polygons:
            use[p.material_index] = use.get(p.material_index, 0) + 1
        mats = [m.name if m else None for m in ob.data.materials]
        item["materials"] = {"%d:%s" % (i, mats[i] if i < len(mats) else "MISSING"): n for i, n in sorted(use.items())}
    out.append(item)
    for ch in sorted(ob.children, key=lambda o: o.name):
        tree(ch, depth + 1, out)
    return out


def bounds(objs):
    lo = Vector((1e9, 1e9, 1e9))
    hi = -lo
    for o in objs:
        if o.type != 'MESH':
            continue
        for c in o.bound_box:
            w = o.matrix_world @ Vector(c)
            lo = Vector(map(min, lo, w))
            hi = Vector(map(max, hi, w))
    return lo, hi


def mounts(reel):
    """Pivot and mount points: Blender frame in mm and the glTF frame in metres (glTF: x, z, -y of Blender)."""
    out = {}
    for ob in reel.objects['root'].children_recursive:
        if ob.type != 'EMPTY':
            continue
        p = ob.matrix_world.translation
        out[ob.name] = {"blender_mm": [round(v / geo.MM, 3) for v in p],
                        "gltf_m": [round(p.x, 6), round(p.z, 6), round(-p.y, 6)],
                        "parent": ob.parent.name if ob.parent else None}
    return out


def export_game(spec, out):
    """The game's hero LOD: the same generator without the modelled braid lay (a normal map's job), collapsed to the
    spec's hero budget (parts under 3000 triangles are kept whole), exported as GLB with the pivot tree."""
    clear()
    coll = geo.collection(spec["id"] + "_game")
    reel = SpinningReel(spec, mat.library(spec), coll)
    reel.game = True
    reel.build()
    reel.pose(0.0, 0.0, 0.5)
    bpy.context.view_layer.update()
    meshes = [o for o in coll.objects if o.type == 'MESH']
    total = geo.stats(meshes)
    budget = spec["budgets"]["hero"]
    # the body's voxel shell is dense on flat faces: it gets at most 40 % of the budget, the rest share what is left
    body = reel.objects['body']
    share = {body.name: min(1.0, 0.4 * budget / max(1, geo.stats([body])))}
    big = [o for o in meshes if geo.stats([o]) > 3000 and o.name not in share]
    small = total - geo.stats(big) - geo.stats([body])
    left = budget - small - geo.stats([body]) * share[body.name]
    ratio = max(0.02, min(1.0, left / max(1, geo.stats(big))))
    for o in big + [body]:
        d = o.modifiers.new("Decimate", 'DECIMATE')
        d.ratio = share.get(o.name, ratio)
        geo.apply_modifiers(o)
    # glTF keeps only constant factors: the procedural roughness/bump become their base values until the bake
    for m in bpy.data.materials:
        if not m.use_nodes:
            continue
        for n in m.node_tree.nodes:
            if n.type == 'BSDF_PRINCIPLED':
                for sock in ('Roughness', 'Normal', 'Tangent'):
                    for l in list(n.inputs[sock].links):
                        m.node_tree.links.remove(l)
    after = geo.stats(meshes)
    path = os.path.join(out, spec["id"] + ".glb")
    for o in bpy.data.objects:
        o.select_set(o.name in coll.objects)
    bpy.ops.export_scene.gltf(filepath=path, export_format='GLB', use_selection=True, export_yup=True,
                              export_apply=True)
    meta = {
        "id": spec["id"], "generator": spec["generator"], "generator_version": spec["generator_version"],
        "lod": "hero", "triangles": after, "triangles_before": total, "budget": budget,
        "frame": "glTF metres (+Y up, the spool axis along -Z = towards the rod tip, the crank on -X); Unity's "
                 "glTFast import mirrors x",
        "gear_ratio": spec["gear"]["ratio"], "oscillation_stroke_mm": spec["gear"]["oscillation_stroke"],
        "bail_open_deg": spec["bail"]["open_angle_deg"],
        "axes_blender": reel.axes,
        "mounts": mounts(reel),
        "parts": [{"name": o.name, "parent": o.parent.name if o.parent else None, "tris": geo.stats([o])}
                  for o in meshes],
    }
    json.dump(meta, open(os.path.join(out, spec["id"] + ".json"), "w"), indent=1)
    print("[export] %s: %d -> %d triangles (budget %d), %.1f MB" % (path, total, after, budget,
                                                                    os.path.getsize(path) / 1e6))


def main():
    spec_path, out, opt = args()
    os.makedirs(out, exist_ok=True)
    spec = json.load(open(spec_path, encoding="utf-8"))
    t0 = time.time()
    clear()
    coll = geo.collection(spec["id"])
    mats = mat.library(spec)
    reel = SpinningReel(spec, mats, coll)
    root = reel.build()
    pose = spec.get("pose", {})
    reel.pose(pose.get("bail_open", 0.0), pose.get("crank_deg", 0.0), 0.5)
    bpy.context.view_layer.update()
    t_build = time.time() - t0
    meshes = [o for o in coll.objects if o.type == 'MESH']
    lo, hi = bounds(meshes)
    info = {
        "id": spec["id"], "generator": spec["generator"], "generator_version": spec["generator_version"],
        "build_seconds": round(t_build, 1), "triangles_total": geo.stats(meshes),
        "bounds_mm": {"min": [round(v / geo.MM, 2) for v in lo], "max": [round(v / geo.MM, 2) for v in hi],
                      "size": [round((h - l) / geo.MM, 2) for l, h in zip(lo, hi)]},
        "parts": tree(root),
    }
    json.dump(info, open(os.path.join(out, "stats.json"), "w"), indent=1)
    print("[build] %s: %d triangles in %.1f s, size %s mm" % (spec["id"], info["triangles_total"], t_build,
                                                                info["bounds_mm"]["size"]))
    if opt["blend"]:
        bpy.ops.wm.save_as_mainfile(filepath=os.path.join(out, spec["id"] + "_master.blend"), compress=True)

    info["mounts"] = mounts(reel)
    info["axes_blender"] = reel.axes
    json.dump(info, open(os.path.join(out, "stats.json"), "w"), indent=1)
    if opt["render"] != "none":
        render(reel, lo, hi, out, opt, pose)
    if opt["export"]:
        export_game(spec, out)
    print("[build] done in %.1f s" % (time.time() - t0))


def render(reel, lo, hi, out, opt, pose):
    studio.setup_render(opt["samples"], opt["res"])
    st = studio.Studio()
    centre = (lo + hi) / 2 / geo.MM
    radius = (hi - lo).length / 2
    far = studio.frame_distance(radius)
    c = tuple(centre)
    o = reel.objects
    knob = o['knob'].matrix_world.translation / geo.MM
    roller = o['roller'].matrix_world.translation / geo.MM
    views = {
        "01_three_quarter": (c, (-0.72, 0.78, 0.32), far * 0.95, 85),
        "02_front": (c, (0, 1, 0), far, 85),
        "03_back": (c, (0, -1, 0), far, 85),
        "04_left_crank": (c, (-1, 0, 0), far, 85),
        "05_right": (c, (1, 0, 0), far, 85),
        "06_top": (c, (0, 0.001, 1), far, 85),
        "07_three_quarter_right": (c, (0.75, 0.62, -0.25), far * 0.95, 85),
        "10_macro_spool": ((0.0, 44.0, -14.0), (0.35, 1.0, -0.55), 0.11, 100),
        "11_macro_roller": (tuple(roller), tuple(Vector((roller.x, 0.0, roller.z)).normalized() * 1.0
                                                 + Vector((0.0, 0.9, 0.0))), 0.07, 100),
        "12_macro_knob": (tuple(knob), (-0.8, 0.6, 0.45), 0.11, 100),
        "13_macro_cover": ((14.0, -26.0, -12.0), (1.0, 0.25, 0.2), 0.13, 100),
        "14_macro_line": ((0.0, 35.0, -22.0), (0.15, 0.55, -1.0), 0.06, 100),
        "15_macro_rotor": ((22.0, 8.0, -12.0), (0.9, 0.35, -0.5), 0.1, 100),
    }
    wanted = opt["views"] or (list(views) + ["20_bail_open"] if opt["render"] == "all" else ["01_three_quarter", "02_front",
                                                                          "04_left_crank", "05_right"])
    rdir = os.path.join(out, "renders")
    for name in wanted:
        if name == "20_bail_open":
            reel.pose(1.0, pose.get("crank_deg", 0.0), 0.5)
            st.shoot(os.path.join(rdir, name + ".png"), c, (-0.72, 0.78, 0.32), far * 0.95, 85)
            reel.pose(pose.get("bail_open", 0.0), pose.get("crank_deg", 0.0), 0.5)
            continue
        tgt, d, dist, lens = views[name]
        up = (0, 1, 0) if name == "06_top" else (0, 0, 1)
        st.shoot(os.path.join(rdir, name + ".png"), tgt, d, dist, lens, up)


try:
    main()
except Exception:
    import traceback
    traceback.print_exc()
    sys.exit(1)

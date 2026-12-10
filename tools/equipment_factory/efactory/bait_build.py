"""Hook-bait factory entry point (Blender, headless, through the heavy queue):

    blender -b --factory-startup --python tools/equipment_factory/efactory/bait_build.py -- SPEC.json OUT_DIR
        --hooks HOOK_DIR [--render clay,mat,scale,wire|none] [--res 1400x1050] [--samples 96] [--export] [--blend]
        [--fish GLB]

SPEC is specs/bait_<id>.json. HOOK_DIR holds cad/bait_hook.py's output (<hook>.json, <hook>.glb, <hook>_lod0.glb).
Writes OUT_DIR/stats.json, renders into OUT_DIR/renders/<set>_<view>.png, with --export OUT_DIR/<id>.glb + <id>.json
(the game's LOD: the hook's LOD0 and the bait collapsed to the spec's budget, origin at LineAttach), with --blend the
editable master OUT_DIR/<id>_master.blend.
"""
import json
import math
import os
import sys
import time

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)

import bpy  # noqa: E402
import numpy as np  # noqa: E402
from mathutils import Vector  # noqa: E402

from efactory import bait_common as bc  # noqa: E402
from efactory import bait_bake, bait_mat, bait_more, bait_shapes, geo, studio  # noqa: E402

GENERATOR = "bait_build"
VERSION = "0.2.0"
REPO = os.path.dirname(os.path.dirname(HERE))


def args():
    a = sys.argv[sys.argv.index("--") + 1:]
    o = {"render": "clay,mat,scale", "res": "1400x1050", "samples": 96, "export": False, "blend": False,
         "hooks": None, "fish": None, "views": None}
    pos = []
    i = 0
    while i < len(a):
        if a[i] in ("--export", "--blend"):
            o[a[i][2:]] = True
            i += 1
        elif a[i].startswith("--"):
            o[a[i][2:]] = a[i + 1]
            i += 2
        else:
            pos.append(a[i])
            i += 1
    o["spec"], o["out"] = pos[0], pos[1]
    return o


def clear():
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob)
    for c in list(bpy.data.collections):
        bpy.data.collections.remove(c)


def build(spec, o, coll, mats, lod0=False):
    hid = spec["hook"]
    hook = bc.HookData(os.path.join(o["hooks"], hid + ".json"))
    hob = bc.import_glb(os.path.join(o["hooks"], hid + ("_lod0" if lod0 else "") + ".glb"), spec["id"] + "_Hook")
    for c in list(hob.users_collection):
        c.objects.unlink(hob)
    coll.objects.link(hob)
    bc.weld_and_shade(hob, 50.0)
    hob.data.materials.clear()
    hob.data.materials.append(bait_mat.hook_finish(hook.info["finish"]))
    kind = spec["kind"]
    if kind == "livebait":
        glb = o["fish"] or os.path.join(REPO, "assets", "fish", "meshy", spec["fish"]["species_id"] + ".glb")
        res = bait_shapes.livebait(spec, hook, coll, mats, glb)
        for ob in res["objects"]:
            for c in list(ob.users_collection):
                c.objects.unlink(ob)
            coll.objects.link(ob)
    else:
        res = {**bait_shapes.BUILDERS, **bait_more.BUILDERS}[kind](spec, hook, coll, mats)
    pts = dict(hook.pts)
    for k, v in res["points"].items():
        pts[k] = np.asarray(v, float)
    return hook, hob, res, pts


def tri_count(objs):
    return geo.stats([ob for ob in objs if ob.type == 'MESH'])


VIEWS = {
    # name: direction from the target to the camera (hook frame), picture up
    "q34": ((0.55, -0.75, 0.38), (0, 0, 1)),
    "side": ((0.0, -1.0, 0.0), (0, 0, 1)),
    "back": ((0.0, 1.0, 0.0), (0, 0, 1)),
    "front": ((1.0, 0.0, 0.0), (0, 0, 1)),
    "q34_back": ((-0.6, 0.7, 0.32), (0, 0, 1)),
    "top": ((0.0, -0.02, 1.0), (0, 1, 0)),
    "low": ((0.45, -0.8, -0.4), (0, 0, 1)),
}


def render_sets(spec, o, objs, pts, mats, hook):
    rx, ry = (int(v) for v in o["res"].split("x"))
    studio.setup_render(int(o["samples"]), (rx, ry))
    st = studio.Studio()
    meshes = [ob for ob in objs if ob.type == 'MESH']
    lo, hi = bc.bounds(meshes)
    centre = (lo + hi) / 2 / geo.MM
    radius = (hi - lo).length / 2
    sets = [s for s in o["render"].split(",") if s]
    rdir = bc.ensure_dir(os.path.join(o["out"], "renders"))
    views = spec.get("views", ["q34", "side", "front", "q34_back", "top"])
    macros = spec.get("macros", [])
    saved = {ob.name: list(ob.data.materials) for ob in meshes}
    clay = bc.clay()

    def shoot(tag, name, tgt_mm, d, r_m, up):
        dist = studio.frame_distance(r_m, 85.0, aspect=ry / rx)
        st.shoot(os.path.join(rdir, "%s_%s.png" % (tag, name)), tuple(tgt_mm), d, dist, 85.0, up)

    for s in sets:
        if s == "clay" or s == "wire":
            for ob in meshes:
                ob.data.materials.clear()
                for _ in saved[ob.name] or [None]:
                    ob.data.materials.append(clay)
            if s == "wire":
                wm = bc.flat("WireInk", (0.02, 0.02, 0.025), 0.8)
                for ob in meshes:
                    mod = ob.modifiers.new("wire", 'WIREFRAME')
                    mod.thickness = 0.000004 * max(1.0, radius / 0.01)
                    mod.use_replace = False
                    mod.use_even_offset = False
                    mod.material_offset = 64
                    ob.data.materials.append(wm)
                    mod.material_offset = len(ob.data.materials) - 1
            for v in (views if s == "clay" else ["q34", "side"]):
                d, up = VIEWS[v]
                shoot(s, v, centre, d, radius, up)
            for ob in meshes:
                for mod in list(ob.modifiers):
                    if mod.name == "wire":
                        ob.modifiers.remove(mod)
                ob.data.materials.clear()
                for m in saved[ob.name]:
                    ob.data.materials.append(m)
        elif s == "mat":
            for v in views:
                d, up = VIEWS[v]
                shoot("mat", v, centre, d, radius, up)
            for mc in macros:
                tgt = pts[mc["at"]] + np.asarray(mc.get("offset", (0, 0, 0)), float)
                d, up = VIEWS.get(mc.get("view", "q34"))
                d = mc.get("dir", d)
                shoot("macro", mc["name"], tgt, d, mc["radius_mm"] * geo.MM, up)
        elif s == "scale":
            # side view over a steel rule under the bait (real millimetres)
            size_x = (hi.x - lo.x) / geo.MM
            size_z = (hi.z - lo.z) / geo.MM
            if size_z > 1.3 * size_x:
                # a hanging bait: an upright rule beside it, 0 at the top (the eye), read downwards
                Lr = int(math.ceil((size_z + 4) / 10.0) * 10)
                rule = bc.ruler(meshes[0].users_collection[0], mats["rule"], mats["ink"], Lr,
                                (lo.x / geo.MM - 2.0, (hi.y / geo.MM) + 1.0, math.ceil(hi.z / geo.MM) + 1),
                                along=(0, 0, -1), up=(1, 0, 0))
            else:
                Lr = int(math.ceil((size_x + 8) / 10.0) * 10)
                rule = bc.ruler(meshes[0].users_collection[0], mats["rule"], mats["ink"], Lr,
                                (math.floor(lo.x / geo.MM) - 3, (hi.y / geo.MM) + 1.0, lo.z / geo.MM - 1.5))
            extra = [ob for ob in bpy.data.objects if ob.name.startswith("RulerNum")] + [rule]
            lo2, hi2 = bc.bounds(meshes + [rule])
            c2 = (lo2 + hi2) / 2 / geo.MM
            shoot("scale", "side", c2, (0.0, -1.0, 0.12), (hi2 - lo2).length / 2 * 0.92, (0, 0, 1))
            for ob in extra:
                bpy.data.objects.remove(ob)


def translucent(spec, ob):
    """The see-through faces of a joined bait (spec "translucent": {"material": the master material's name, e.g.
    "Wing", "light"/"dark": sRGB colours of the membrane and its veins, "alpha_clear"/"alpha_dark"}), or None."""
    t = spec.get("translucent")
    if not t:
        return None
    slots = {i for i, m in enumerate(ob.data.materials) if m is not None and m.name.split(".")[0] == t["material"]}
    faces = [p.index for p in ob.data.polygons if p.material_index in slots]
    if not faces:
        return None
    return dict(t, faces=faces)


def export(spec, o, hook_info):
    """The game's LOD: rebuilt with the hook's LOD0, the bait collapsed to its budget, glTF-safe materials, every
    object under one root at LineAttach; mount points as empties."""
    clear()
    coll = geo.collection(spec["id"] + "_game")
    mats = bait_mat.library(spec)
    hook, hob, res, pts = build(dict(spec, _export=True), o, coll, mats, lod0=True)
    bait = [ob for ob in res["objects"] if ob.type == 'MESH']
    # a builder may give the game a smoother mesh of a part (bread: without its pores, which a collapsed mesh turned
    # into a jagged outline): that mesh is the light one, the detailed part only the master the maps are baked from
    masters = {}
    for k, ob in enumerate(bait):
        sm = (res.get("low") or {}).get(ob.name)
        if sm is None:
            continue
        name = ob.name
        ob.name = name + "_detailed"
        sm.name = name
        masters[name] = ob
        bait[k] = sm
    if masters:
        res["objects"] = bait + [ob for ob in res["objects"] if ob.type != 'MESH']
    if spec["kind"] != "livebait" and len(bait) > 1:
        # one bait = one mesh, one baked texture set, one material in the game (an insect has ~40 parts)
        bpy.ops.object.select_all(action='DESELECT')
        for ob in bait:
            ob.select_set(True)
        bpy.context.view_layer.objects.active = bait[0]
        bpy.ops.object.join()
        joined = bpy.context.view_layer.objects.active
        joined.name = spec["id"] + "_Bait"
        res["objects"] = [joined]          # every builder returns meshes only
        bait = [joined]
    budget = spec.get("budget_tris", 4000)
    if spec["kind"] == "livebait":
        budget = max(budget, tri_count(bait))      # the game's own fish model is used as it is
    before = tri_count(bait)
    # the masters to bake from (the procedural Cycles look): every bait mesh but the game's own fish and tiny parts
    bakeable = [ob for ob in bait if spec["kind"] != "livebait" and tri_count([ob]) >= 200
                and spec.get("bake", True)]
    highs = {}
    for ob in bakeable:
        if ob.name in masters:
            h = masters.pop(ob.name)
            h.name = ob.name + "_master"
            highs[ob.name] = h
            continue
        h = ob.copy()
        h.data = ob.data.copy()
        h.name = ob.name + "_master"
        coll.objects.link(h)
        highs[ob.name] = h
    for h in masters.values():                     # (a detailed part that is not baked is not exported either)
        bpy.data.objects.remove(h)
    # parts only for the bake (a beetle's hairs), {game part name: object}: joined into that part's master, never into
    # the game's mesh (each part is baked from its own master only)
    for name, ob in res.get("bake_only", {}).items():
        target = highs.get(name) or highs.get(spec["id"] + "_Bait")     # (the parts are joined before the bake)
        if target is None:
            bpy.data.objects.remove(ob)
            continue
        bpy.ops.object.select_all(action='DESELECT')
        ob.select_set(True)
        target.select_set(True)
        bpy.context.view_layer.objects.active = target
        bpy.ops.object.join()
    if before > budget:
        ratio = budget / before
        for ob in bait:
            if tri_count([ob]) < 200:
                continue
            dm = ob.modifiers.new("Decimate", 'DECIMATE')
            dm.ratio = ratio
            geo.apply_modifiers(ob)
    after = tri_count(bait)
    baked = {}
    for ob in bakeable:
        h = highs[ob.name]
        _, paths = bait_bake.bake(h, ob, ob.name, o["out"], px=int(spec.get("bake_px", 512)),
                                  samples=int(spec.get("bake_samples", 16)), translucent=translucent(spec, ob),
                                  depth_mm=float(spec.get("bake_depth_mm", 0.0)))
        alpha = paths.pop("alpha", None)
        baked[ob.name] = {k: os.path.relpath(v, o["out"]).replace("\\", "/") for k, v in paths.items()}
        if alpha:
            baked[ob.name]["alpha"] = alpha
        bpy.data.objects.remove(h)
        if "Col" in ob.data.color_attributes:            # the colour is in the picture now: no COLOR_0 to multiply
            ob.data.color_attributes.remove(ob.data.color_attributes["Col"])
    for ob in bait + [hob]:
        if ob.name in baked:
            continue
        for i, m in enumerate(ob.data.materials):
            if m is None or (spec["kind"] == "livebait" and ob is not hob):
                continue
            ob.data.materials[i] = bait_mat.game_material(m, m.name + "_game")
    origin = pts["LineAttach"]
    root = bpy.data.objects.new(spec["id"], None)
    coll.objects.link(root)
    for ob in [hob] + res["objects"]:
        ob.location = ob.location - Vector(origin) * geo.MM
        ob.parent = root
    mounts = {}
    for k in ("LineAttach", "PointTip", "BarbTip", "EyeCentre", "BendBottom", "BaitHeld", "HairExit", "BoilieCentre"):
        if k not in pts:
            continue
        e = bpy.data.objects.new(k, None)
        coll.objects.link(e)
        p = (np.asarray(pts[k]) - origin)
        e.location = Vector(p) * geo.MM
        e.parent = root
        mounts[k] = {"hook_frame_mm": [round(float(v), 3) for v in pts[k]],
                     "gltf_m": [round(float(p[0]) * 1e-3, 6), round(float(p[2]) * 1e-3, 6), round(-float(p[1]) * 1e-3, 6)]}
    bpy.ops.object.select_all(action='DESELECT')
    for ob in coll.objects:
        ob.select_set(True)
    path = os.path.join(o["out"], spec["id"] + ".glb")
    kw = dict(filepath=path, export_format='GLB', use_selection=True, export_yup=True, export_apply=True)
    try:
        # by name: the "Col" layer made through bmesh is not the mesh's active colour attribute, and 'ACTIVE' dropped it
        bpy.ops.export_scene.gltf(**kw, export_vertex_color='NAME', export_vertex_color_name="Col",
                                  export_all_vertex_colors=False)
    except TypeError:
        bpy.ops.export_scene.gltf(**kw)
    # LOD1 (beyond ~1 m): the baked meshes collapsed further, the same pictures and mounts
    lod1_budget = int(spec.get("lod1_tris", 800))
    lod1_bait = [ob for ob in bait if spec["kind"] != "livebait"]
    lod1_before = tri_count(lod1_bait)
    if lod1_bait and lod1_before > lod1_budget:
        r1 = lod1_budget / lod1_before
        for ob in lod1_bait:
            if tri_count([ob]) < 120:
                continue
            dm = ob.modifiers.new("Decimate1", 'DECIMATE')
            dm.ratio = r1
            geo.apply_modifiers(ob)
    path1 = os.path.join(o["out"], spec["id"] + "_lod1.glb")
    lod1_after = tri_count(lod1_bait) if lod1_bait else 0
    if lod1_bait:
        kw1 = dict(kw, filepath=path1)
        try:
            bpy.ops.export_scene.gltf(**kw1, export_vertex_color='NAME', export_vertex_color_name="Col",
                                      export_all_vertex_colors=False)
        except TypeError:
            bpy.ops.export_scene.gltf(**kw1)
    meta = {
        "id": spec["id"], "generator": GENERATOR, "generator_version": VERSION, "kind": spec["kind"],
        "game_bait_id": spec.get("game_bait_id"), "hook": spec["hook"], "hook_label": hook_info["label"],
        "hook_size": hook_info["size"], "hook_length_mm": hook_info["length_mm"],
        "lod": "game LOD0", "triangles_bait": after, "triangles_bait_master": before, "budget": budget,
        "triangles_hook": tri_count([hob]),
        "frame": "glTF metres, +Y up; origin = LineAttach (the line's knot / eye centre); the hook's plane is XY, the "
                 "point towards +X",
        "mounts": mounts,
        "motion_uv": "TEXCOORD_1 (Blender 'Motion'): x = arc length from the hold (mm / 100), y = freedom 0..1",
        "parts": [{"name": ob.name, "tris": tri_count([ob])} for ob in [hob] + bait],
        "notes": res["notes"],
        "size_mb": round(os.path.getsize(path) / 1e6, 3),
        "baked": baked,
        "baked_note": "pictures packed in the GLB (copies in textures/): base colour (sRGB), tangent normal, ORM "
                      "(G roughness, B metallic); TEXCOORD_0 = the bake layout, TEXCOORD_1 = Motion",
        "lod1": {"file": os.path.basename(path1), "triangles_bait": lod1_after,
                 "size_mb": round(os.path.getsize(path1) / 1e6, 3)} if lod1_bait else None,
    }
    json.dump(meta, open(os.path.join(o["out"], spec["id"] + ".json"), "w"), indent=1)
    print("[export] %s: bait %d -> %d tris (budget %d), hook %d, %.2f MB" % (
        path, before, after, budget, meta["triangles_hook"], meta["size_mb"]))


def main():
    o = args()
    bc.ensure_dir(o["out"])
    if o["spec"].startswith("hook:"):
        hid = o["spec"][5:]
        spec = {"id": hid, "kind": "none", "hook": hid, "views": ["q34", "side", "front", "top"],
                "macros": [{"name": "point", "at": "PointTip", "offset": [0, 0, -1.2], "radius_mm": 2.2, "view": "q34"},
                           {"name": "eye", "at": "LineAttach", "offset": [0, 0, 0.3], "radius_mm": 2.0, "view": "q34"}]}
    else:
        spec = json.load(open(o["spec"], encoding="utf-8"))
    t0 = time.time()
    clear()
    coll = geo.collection(spec["id"])
    mats = bait_mat.library(spec)
    hook, hob, res, pts = build(spec, o, coll, mats)
    bpy.context.view_layer.update()
    objs = [hob] + res["objects"]
    lo, hi = bc.bounds(objs)
    info = {
        "id": spec["id"], "generator": GENERATOR, "generator_version": VERSION, "kind": spec["kind"],
        "hook": hook.info["id"], "hook_label": hook.info["label"], "build_seconds": round(time.time() - t0, 1),
        "triangles": {ob.name: tri_count([ob]) for ob in objs},
        "bounds_mm": {"min": [round(v / geo.MM, 2) for v in lo], "max": [round(v / geo.MM, 2) for v in hi],
                      "size": [round((h - l) / geo.MM, 2) for l, h in zip(lo, hi)]},
        "points_mm": {k: [round(float(x), 3) for x in v] for k, v in pts.items()},
        "notes": res["notes"],
    }
    if "length_mm" in res:
        info["bait_length_mm"] = round(res["length_mm"], 1)
    json.dump(info, open(os.path.join(o["out"], "stats.json"), "w"), indent=1)
    print("[bait] %s on %s %s: %s, size %s mm, %.1f s" % (spec["id"], hook.info["label"], hook.info["pattern"],
                                                         info["triangles"], info["bounds_mm"]["size"],
                                                         time.time() - t0))
    for n in res["notes"]:
        print("[bait]   " + n)
    if o["blend"]:
        bpy.ops.wm.save_as_mainfile(filepath=os.path.join(o["out"], spec["id"] + "_master.blend"), compress=True)
    if o["render"] != "none":
        render_sets(spec, o, objs, pts, mats, hook)
    if o["export"]:
        export(spec, o, hook.info)
    print("[bait] done in %.1f s" % (time.time() - t0))


try:
    main()
except Exception:
    import traceback
    traceback.print_exc()
    sys.exit(1)

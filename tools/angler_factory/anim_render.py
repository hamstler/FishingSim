"""Project Precision, the angler V0.5: renders of the fishing animations (Blender, headless) from a scene npz.

    blender -b --factory-startup --python anim_render.py -- SCENE.npz OUT_DIR [--engine EEVEE|CYCLES] [--samples N]

SCENE.npz (written by anim_build.py / anim_qa.py, numpy only):
    objects      names; for each name k: F_k (faces), V_k (frames x n x 3 float32, glTF frame: +Y up, figure facing +Z),
                 UV_k (optional), mat_k (material key); a rigid object has V_k (n x 3) and M_k (frames x 4 x 4)
    lines        names of polylines: L_k (frames x m x 3), width
    views        json: [{name, eye, target, lens | ortho, size}]
    frames       frame labels; tex_dir: the angler's textures (<Mesh>_a.png, _n.png)
Writes OUT_DIR/<view>/<frame:04d>.png. Materials: the angler's pictures, the rod and reel in plain PBR finishes
(cork, carbon blank, gunmetal, steel, rubber, copper spool, graphite rotor).
"""
import json
import os
import sys

FINISH = {
    # rod
    "cork": ((0.55, 0.40, 0.25), 0.0, 0.75), "blank": ((0.04, 0.045, 0.05), 0.0, 0.25),
    "metal_alu": ((0.10, 0.10, 0.11), 1.0, 0.35), "rubber": ((0.03, 0.03, 0.03), 0.0, 0.8),
    "seat": ((0.06, 0.06, 0.065), 0.0, 0.45), "ceramic": ((0.08, 0.08, 0.09), 0.0, 0.15),
    "metal_frame": ((0.55, 0.56, 0.58), 1.0, 0.25), "thread": ((0.05, 0.06, 0.08), 0.0, 0.35),
    # reel
    "gunmetal": ((0.16, 0.165, 0.18), 1.0, 0.38), "steel": ((0.72, 0.73, 0.75), 1.0, 0.18),
    "copper": ((0.55, 0.30, 0.17), 1.0, 0.3), "graphite": ((0.08, 0.08, 0.085), 0.0, 0.4),
    "satin": ((0.6, 0.61, 0.63), 1.0, 0.3),
    # line, props
    "line": ((0.85, 0.85, 0.80), 0.0, 0.4), "ground": ((0.42, 0.42, 0.40), 0.0, 0.9),
    "clay": ((0.62, 0.60, 0.57), 0.0, 0.55),
}


def main():
    import bpy
    import numpy as np
    from mathutils import Matrix, Vector

    args = sys.argv[sys.argv.index("--") + 1:]
    npz, out = args[0], args[1]
    engine = "EEVEE"
    samples = 32
    only = None
    if "--engine" in args:
        engine = args[args.index("--engine") + 1]
    if "--samples" in args:
        samples = int(args[args.index("--samples") + 1])
    if "--frames" in args:
        only = [int(x) for x in args[args.index("--frames") + 1].split(",")]
    d = np.load(npz, allow_pickle=True)
    views = json.loads(str(d["views"]))
    names = list(d["objects"])
    lines = list(d["lines"]) if "lines" in d else []
    nframes = len(d["frames"])
    tex_dir = str(d["tex_dir"]) if "tex_dir" in d else ""
    res = [int(x) for x in str(d["resolution"]).split("x")] if "resolution" in d else [960, 960]

    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    if engine.upper().startswith("EEVEE"):
        for e in ("BLENDER_EEVEE_NEXT", "BLENDER_EEVEE"):
            try:
                sc.render.engine = e
                break
            except TypeError:
                continue
        try:
            sc.eevee.taa_render_samples = samples
        except Exception:
            pass
        try:
            sc.eevee.use_shadows = True
        except Exception:
            pass
    else:
        sc.render.engine = "CYCLES"
        sc.cycles.samples = samples
        sc.cycles.use_denoising = True
        try:
            prefs = bpy.context.preferences.addons["cycles"].preferences
            prefs.compute_device_type = "OPTIX"
            prefs.get_devices()
            for dev in prefs.devices:
                dev.use = True
            sc.cycles.device = "GPU"
        except Exception:
            sc.cycles.device = "CPU"
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.render.film_transparent = False
    sc.view_settings.view_transform = "AgX" if "AgX" in [x.identifier for x in sc.view_settings.bl_rna.properties["view_transform"].enum_items] else "Standard"
    world = bpy.data.worlds.new("w")
    sc.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes["Background"]
    bg.inputs[0].default_value = (0.70, 0.76, 0.84, 1)
    bg.inputs[1].default_value = 0.9

    sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
    sun.data.energy = 3.2
    sun.data.angle = 0.15
    sun.rotation_euler = (np.radians(48), 0, np.radians(35))
    sc.collection.objects.link(sun)
    fill = bpy.data.objects.new("fill", bpy.data.lights.new("fill", "SUN"))
    fill.data.energy = 0.8
    fill.rotation_euler = (np.radians(70), 0, np.radians(-140))
    sc.collection.objects.link(fill)

    mats = {}

    def finish(key):
        if key in mats:
            return mats[key]
        m = bpy.data.materials.new(key)
        m.use_nodes = True
        b = m.node_tree.nodes["Principled BSDF"]
        col, met, rough = FINISH.get(key, FINISH["clay"])
        b.inputs["Base Color"].default_value = (*col, 1)
        b.inputs["Metallic"].default_value = met
        b.inputs["Roughness"].default_value = rough
        mats[key] = m
        return m

    def textured(name):
        key = "tex_" + name
        if key in mats:
            return mats[key]
        m = bpy.data.materials.new(key)
        m.use_nodes = True
        nt = m.node_tree
        b = nt.nodes["Principled BSDF"]
        b.inputs["Roughness"].default_value = 0.5 if name == "Body" else 0.8
        a = os.path.join(tex_dir, name + "_a.png")
        if os.path.exists(a):
            im = nt.nodes.new("ShaderNodeTexImage")
            im.image = bpy.data.images.load(a)
            nt.links.new(im.outputs["Color"], b.inputs["Base Color"])
            if name in ("Brows", "Lashes", "Hair"):
                nt.links.new(im.outputs["Alpha"], b.inputs["Alpha"])
                try:
                    m.blend_method = "CLIP"
                except Exception:
                    pass
        n = os.path.join(tex_dir, name + "_n.png")
        if os.path.exists(n):
            im = nt.nodes.new("ShaderNodeTexImage")
            im.image = bpy.data.images.load(n)
            im.image.colorspace_settings.name = "Non-Color"
            nm = nt.nodes.new("ShaderNodeNormalMap")
            nt.links.new(im.outputs["Color"], nm.inputs["Color"])
            nt.links.new(nm.outputs["Normal"], b.inputs["Normal"])
        if name == "Body":
            try:
                b.inputs["Subsurface Weight"].default_value = 0.12
                b.inputs["Subsurface Radius"].default_value = (0.01, 0.004, 0.0025)
            except Exception:
                pass
        mats[key] = m
        return m

    Cb = np.array([[1.0, 0, 0, 0], [0, 0, -1.0, 0], [0, 1.0, 0, 0], [0, 0, 0, 1.0]])

    def to_b(P):
        return np.c_[P[:, 0], -P[:, 2], P[:, 1]]          # glTF (Y up, +Z front) -> Blender (Z up, -Y front)

    objs = {}
    for nm in names:
        F = d[f"F_{nm}"]
        rigid = f"M_{nm}" in d
        V0 = d[f"V_{nm}"] if rigid else d[f"V_{nm}"][0]
        me = bpy.data.meshes.new(nm)
        me.from_pydata(to_b(V0).tolist(), [], F.tolist())
        me.update()
        smooth = str(d[f"mat_{nm}"]) not in ("metal_frame",)
        for poly in me.polygons:
            poly.use_smooth = smooth
        o = bpy.data.objects.new(nm, me)
        sc.collection.objects.link(o)
        mk = str(d[f"mat_{nm}"])
        if f"UV_{nm}" in d and mk.startswith("tex:"):
            uv = d[f"UV_{nm}"]
            layer = me.uv_layers.new(name="UV")
            loops = np.empty(len(me.loops), np.int64)
            me.loops.foreach_get("vertex_index", loops)
            layer.data.foreach_set("uv", np.c_[uv[loops, 0], 1.0 - uv[loops, 1]].ravel())
            me.materials.append(textured(mk[4:]))
        else:
            me.materials.append(finish(mk))
        objs[nm] = o
    # polylines as bevelled curves
    curves = {}
    for ln in lines:
        cu = bpy.data.curves.new(ln, "CURVE")
        cu.dimensions = "3D"
        cu.bevel_depth = float(d[f"W_{ln}"]) if f"W_{ln}" in d else 0.0004
        cu.bevel_resolution = 2
        sp = cu.splines.new("POLY")
        pts = d[f"L_{ln}"][0]
        sp.points.add(len(pts) - 1)
        o = bpy.data.objects.new(ln, cu)
        o.data.materials.append(finish("line"))
        sc.collection.objects.link(o)
        curves[ln] = (o, sp)
    # ground
    bpy.ops.mesh.primitive_plane_add(size=40, location=(0, 0, 0))
    ground = bpy.context.object
    ground.data.materials.append(finish("ground"))

    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    sc.collection.objects.link(cam)
    sc.camera = cam
    cam.data.clip_start = 0.01
    cam.data.clip_end = 100

    def set_view(v):
        eye = Vector(to_b(np.array([v["eye"]]))[0])
        tgt = Vector(to_b(np.array([v["target"]]))[0])
        cam.location = eye
        cam.rotation_euler = (tgt - eye).to_track_quat("-Z", "Y").to_euler()
        # clip_start: a camera at the angler's eyes cuts away his own head (the player's view)
        cam.data.clip_start = v.get("clip_start", 0.1)
        if "ortho" in v:
            cam.data.type = "ORTHO"
            cam.data.ortho_scale = v["ortho"]
        else:
            cam.data.type = "PERSP"
            cam.data.lens = v.get("lens", 50)
        if "res" in v:
            sc.render.resolution_x, sc.render.resolution_y = v["res"]
        else:
            sc.render.resolution_x, sc.render.resolution_y = res

    frames = range(nframes) if only is None else only
    for f in frames:
        for nm, o in objs.items():
            if f"M_{nm}" in d:
                M = d[f"M_{nm}"][f].astype(np.float64)
                o.matrix_world = Matrix((Cb @ M @ Cb.T).tolist())
                continue
            V = to_b(d[f"V_{nm}"][f].astype(np.float64))
            o.data.vertices.foreach_set("co", V.ravel())
            o.data.update()
        for ln, (o, sp) in curves.items():
            pts = to_b(d[f"L_{ln}"][f].astype(np.float64))
            co = np.c_[pts, np.ones(len(pts))]
            sp.points.foreach_set("co", co.ravel())
            o.data.update_tag()
        for v in views:
            if "frames" in v and f not in v["frames"]:
                continue
            set_view(v)
            os.makedirs(os.path.join(out, v["name"]), exist_ok=True)
            sc.render.filepath = os.path.join(out, v["name"], f"{f:04d}.png")
            bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    main()

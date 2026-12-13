"""Project Precision, the angler: clay renders of a body (V0.1) and a side-by-side with the angler now in the game.

    python -I tools/angler_factory/render.py MODEL.glb OUT_DIR [--compare GLB] [--blender EXE]

1. (numpy) poses the body: its modelled pose, the skeleton's rest (T-pose) and frames of the game's animations
   (anims_male.glb, the pelvis scaled by the json's pelvis_scale like qa.py), into OUT_DIR/poses.npz;
2. (Blender, headless) renders each as grey clay on a 10 cm grid, orthographic, from the front, side and back, and the
   comparison GLB (imported as it is) beside the body's idle pose at the same scale;
3. (PIL) joins the views into OUT_DIR/sheet_body.png, sheet_poses.png, sheet_compare.png with labels.

Run it through the heavy queue: bash /x/Gra/heavy-queue/run.sh "who: what" python -I tools/angler_factory/render.py ...
"""
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
BLENDER = "C:/Program Files/Blender Foundation/Blender 5.3/blender.exe"
POSES = [("Idle_Loop", 0.0), ("Walk_Loop", 0.25), ("Walk_Loop", 0.75), ("Idle_FoldArms_Loop", 0.5),
         ("TreeChopping_Loop", 0.4), ("Interact", 0.5), ("Sitting_Idle_Loop", 0.5), ("Crouch_Idle_Loop", 0.5),
         ("Farm_Harvest", 0.5)]


CLOTH_SHEEN = {"Shirt": (0.18, 0.5), "Trousers": (0.1, 0.5), "Vest": (0.08, 0.5), "Hat": (0.12, 0.5)}   # (W): 0.3-0.6 laid a silver haze


def material_factory(bpy, tex_dir):
    """The textured materials of a build (MODEL's textures/ folder), as render.py and final_look.py draw them."""
    mats = {}
    # per-material render hints the build wrote into <id>.json (spec items' material.render), e.g. a hair shell's
    # roughness and anisotropy: MakeHuman's ponytail cap is no strand-card set, its UVs do not run along the strands
    looks = {}
    import glob as _glob
    import json as _json
    for jf in _glob.glob(os.path.join(os.path.dirname(os.path.abspath(tex_dir)), "*.json")):
        try:
            jd = _json.load(open(jf, encoding="utf-8"))
        except Exception:
            continue
        if isinstance(jd, dict) and isinstance(jd.get("materials"), dict) and "meshes" in jd:
            looks = {k.lower(): v for k, v in jd["materials"].items()}

    def textured(name):
        """Principled material from <tex_dir>/<name>_a.png (+ _n.png normal map); cut-out alpha for hair-like parts."""
        if name in mats:
            return mats[name]
        mat = bpy.data.materials.new("m_" + name)
        mat.use_nodes = True
        nt = mat.node_tree
        bs = nt.nodes["Principled BSDF"]
        if name == "Cornea":
            # clear glass (IOR 1.376) for the camera, transparent for shadow rays (no caustic-dark eyes)
            bs.inputs["Base Color"].default_value = (1, 1, 1, 1)
            bs.inputs["Roughness"].default_value = 0.02
            bs.inputs["IOR"].default_value = 1.376
            bs.inputs["Transmission Weight"].default_value = 1.0
            out_ = nt.nodes["Material Output"]
            tr = nt.nodes.new("ShaderNodeBsdfTransparent")
            lp = nt.nodes.new("ShaderNodeLightPath")
            mix = nt.nodes.new("ShaderNodeMixShader")
            nt.links.new(lp.outputs["Is Shadow Ray"], mix.inputs["Fac"])
            nt.links.new(bs.outputs["BSDF"], mix.inputs[1])
            nt.links.new(tr.outputs["BSDF"], mix.inputs[2])
            nt.links.new(mix.outputs["Shader"], out_.inputs["Surface"])
            mats[name] = mat
            return mat
        bs.inputs["Roughness"].default_value = 0.8 if name != "Body" else 0.5
        a = os.path.join(tex_dir, name + "_a.png")
        col_sock = nrm_sock = rough_sock = nm = None
        if os.path.exists(a):
            im = nt.nodes.new("ShaderNodeTexImage")
            im.image = bpy.data.images.load(a)
            nt.links.new(im.outputs["Color"], bs.inputs["Base Color"])
            col_sock = im.outputs["Color"]
            if name in ("Brows", "Lashes", "Hair"):
                nt.links.new(im.outputs["Alpha"], bs.inputs["Alpha"])
                if name in ("Hair", "Brows"):
                    # strand cards: glossier, the highlight stretched across the strands (they run along v)
                    bs.inputs["Roughness"].default_value = 0.42
                    bs.inputs["Anisotropic"].default_value = 0.7
                    bs.inputs["Anisotropic Rotation"].default_value = 0.25
                    tg = nt.nodes.new("ShaderNodeTangent")
                    tg.direction_type = "UV_MAP"
                    tg.uv_map = "UV"
                    nt.links.new(tg.outputs["Tangent"], bs.inputs["Tangent"])
                    # dark hair reflects in its own colour more than white: the white lobe made the pressed band under
                    # the hat read grey against a rim light
                    bs.inputs["Specular IOR Level"].default_value = 0.3
                    nt.links.new(im.outputs["Color"], bs.inputs["Specular Tint"])
                    lk = looks.get(name.lower(), {})
                    for key, sock in (("roughness", "Roughness"), ("anisotropic", "Anisotropic"),
                                      ("anisotropic_rotation", "Anisotropic Rotation"), ("specular", "Specular IOR Level")):
                        if key in lk:
                            bs.inputs[sock].default_value = float(lk[key])
                    if lk.get("bump"):
                        # strand relief from the picture's brightness: a shell's painted strands catch the light as
                        # strands, not as one smooth plate
                        bump = nt.nodes.new("ShaderNodeBump")
                        bump.inputs["Strength"].default_value = float(lk["bump"])
                        bump.inputs["Distance"].default_value = 0.002
                        nt.links.new(im.outputs["Color"], bump.inputs["Height"])
                        nt.links.new(bump.outputs["Normal"], bs.inputs["Normal"])
                try:
                    mat.blend_method = "CLIP"
                except Exception:
                    pass
        n = os.path.join(tex_dir, name + "_n.png")
        if os.path.exists(n):
            im = nt.nodes.new("ShaderNodeTexImage")
            im.image = bpy.data.images.load(n)
            im.image.colorspace_settings.name = "Non-Color"
            nm = nt.nodes.new("ShaderNodeNormalMap")
            nt.links.new(im.outputs["Color"], nm.inputs["Color"])
            nt.links.new(nm.outputs["Normal"], bs.inputs["Normal"])
            nrm_sock = im.outputs["Color"]
        mr = os.path.join(tex_dir, name + "_mr.png")
        if os.path.exists(mr):
            # glTF metallic-roughness picture: G = roughness
            im = nt.nodes.new("ShaderNodeTexImage")
            im.image = bpy.data.images.load(mr)
            im.image.colorspace_settings.name = "Non-Color"
            sep = nt.nodes.new("ShaderNodeSeparateColor")
            nt.links.new(im.outputs["Color"], sep.inputs["Color"])
            nt.links.new(sep.outputs["Green"], bs.inputs["Roughness"])
            rough_sock = sep.outputs["Green"]
        dpath = os.path.join(tex_dir, name + "_d.png")
        if os.path.exists(dpath) and col_sock is not None:
            detail(nt, bs, dpath, col_sock, nrm_sock, rough_sock, nm)
        if name == "Body" and os.path.exists(mr):
            # the V0.3 skin: random-walk subsurface scattering through a few millimetres (red furthest), IOR 1.4,
            # a faint sheen of the fine body hair
            if hasattr(bs, "subsurface_method"):
                bs.subsurface_method = os.environ.get("FACTORY_SSS", "RANDOM_WALK_SKIN")
            bs.inputs["Subsurface Weight"].default_value = 1.0
            bs.inputs["Subsurface Radius"].default_value = (1.0, 0.35, 0.2)
            bs.inputs["Subsurface Scale"].default_value = 0.004
            bs.inputs["IOR"].default_value = 1.4
            bs.inputs["Sheen Weight"].default_value = 0.12
            bs.inputs["Sheen Roughness"].default_value = 0.35
        elif name == "Body":
            bs.inputs["Subsurface Weight"].default_value = 0.15
            bs.inputs["Subsurface Radius"].default_value = (0.01, 0.004, 0.0025)
        if name in CLOTH_SHEEN:
            # loose fibres on woven cloth: a soft sheen at grazing angles (HDRP's Fabric shader has the same lobe)
            bs.inputs["Sheen Weight"].default_value, bs.inputs["Sheen Roughness"].default_value = CLOTH_SHEEN[name]
        mats[name] = mat
        return mat

    def detail(nt, bs, dpath, col_sock, nrm_sock, rough_sock, nm):
        """fabric.py's HDRP detail map on the second UV set, decoded as HDRP's Lit shader does: albedo towards black
        or white by |2R - 1| (squared, in sqrt space), the detail normal (A, G) blended on the base one (RNM, the base's
        tangent frame), smoothness towards 0 or 1 by |2B - 1|."""
        L = nt.links.new
        uv = nt.nodes.new("ShaderNodeUVMap")
        uv.uv_map = "UV1"
        im = nt.nodes.new("ShaderNodeTexImage")
        im.image = bpy.data.images.load(dpath)
        im.image.colorspace_settings.name = "Non-Color"
        im.image.alpha_mode = "CHANNEL_PACKED"
        im.extension = "REPEAT"
        L(uv.outputs["UV"], im.inputs["Vector"])
        sep = nt.nodes.new("ShaderNodeSeparateColor")
        L(im.outputs["Color"], sep.inputs["Color"])

        def math(op, a, b=None, clamp=False):
            n = nt.nodes.new("ShaderNodeMath")
            n.operation = op
            n.use_clamp = clamp
            for k, v in enumerate((a, b)):
                if v is None:
                    continue
                if isinstance(v, (int, float)):
                    n.inputs[k].default_value = v
                else:
                    L(v, n.inputs[k])
            return n.outputs[0]

        def vmath(op, a, b=None, c=None):
            n = nt.nodes.new("ShaderNodeVectorMath")
            n.operation = op
            for k, v in enumerate((a, b, c)):
                if v is None:
                    continue
                if isinstance(v, (tuple, list)):
                    n.inputs[k].default_value = v
                else:
                    L(v, n.inputs[k])
            return n
        # albedo
        dA = math("MULTIPLY_ADD", sep.outputs["Red"], 2.0)
        dA.node.inputs[2].default_value = -1.0
        sA = math("MULTIPLY", math("ABSOLUTE", dA), 1.0, clamp=True)
        f = math("MULTIPLY", sA, sA)
        tgt = math("GREATER_THAN", dA, 0.0)
        cc = nt.nodes.new("ShaderNodeCombineColor")
        for ch in ("Red", "Green", "Blue"):
            L(tgt, cc.inputs[ch])
        g1 = nt.nodes.new("ShaderNodeGamma")
        g1.inputs["Gamma"].default_value = 0.5
        L(col_sock, g1.inputs["Color"])
        mx = nt.nodes.new("ShaderNodeMix")
        mx.data_type = "RGBA"
        by_id = lambda coll, ident: next(x for x in coll if x.identifier == ident)   # the Mix node repeats names
        L(f, by_id(mx.inputs, "Factor_Float"))
        L(g1.outputs["Color"], by_id(mx.inputs, "A_Color"))
        L(cc.outputs["Color"], by_id(mx.inputs, "B_Color"))
        g2 = nt.nodes.new("ShaderNodeGamma")
        g2.inputs["Gamma"].default_value = 2.0
        L(by_id(mx.outputs, "Result_Color"), g2.inputs["Color"])
        L(g2.outputs["Color"], bs.inputs["Base Color"])
        # normal: RNM of the detail on the base
        x = math("MULTIPLY_ADD", im.outputs["Alpha"], 2.0)
        x.node.inputs[2].default_value = -1.0
        y = math("MULTIPLY_ADD", sep.outputs["Green"], 2.0)
        y.node.inputs[2].default_value = -1.0
        z = math("SQRT", math("SUBTRACT", 1.0, math("ADD", math("MULTIPLY", x, x), math("MULTIPLY", y, y)), clamp=True))
        n2 = nt.nodes.new("ShaderNodeCombineXYZ")
        L(x, n2.inputs["X"])
        L(y, n2.inputs["Y"])
        L(z, n2.inputs["Z"])
        if nrm_sock is not None:
            n1 = vmath("MULTIPLY_ADD", nrm_sock, (2.0, 2.0, 2.0), (-1.0, -1.0, -1.0)).outputs["Vector"]
        else:
            n1c = nt.nodes.new("ShaderNodeCombineXYZ")
            n1c.inputs["Z"].default_value = 1.0
            n1 = n1c.outputs["Vector"]
        t = vmath("ADD", n1, (0.0, 0.0, 1.0)).outputs["Vector"]
        u = vmath("MULTIPLY", n2.outputs["Vector"], (-1.0, -1.0, 1.0)).outputs["Vector"]
        dot = vmath("DOT_PRODUCT", t, u).outputs["Value"]
        tz = nt.nodes.new("ShaderNodeSeparateXYZ")
        L(t, tz.inputs["Vector"])
        k_ = math("DIVIDE", dot, tz.outputs["Z"])
        sc = nt.nodes.new("ShaderNodeVectorMath")
        sc.operation = "SCALE"
        L(t, sc.inputs[0])
        L(k_, sc.inputs["Scale"])
        r = vmath("SUBTRACT", sc.outputs["Vector"], u).outputs["Vector"]
        enc = vmath("MULTIPLY_ADD", r, (0.5, 0.5, 0.5), (0.5, 0.5, 0.5)).outputs["Vector"]
        if nm is None:
            nm = nt.nodes.new("ShaderNodeNormalMap")
            L(nm.outputs["Normal"], bs.inputs["Normal"])
        nm.uv_map = "UV"
        L(enc, nm.inputs["Color"])
        # smoothness
        dS = math("MULTIPLY_ADD", sep.outputs["Blue"], 2.0)
        dS.node.inputs[2].default_value = -1.0
        s0 = math("SUBTRACT", 1.0, rough_sock if rough_sock is not None else bs.inputs["Roughness"].default_value)
        tS = math("GREATER_THAN", dS, 0.0)
        fS = math("MULTIPLY", math("ABSOLUTE", dS), 1.0, clamp=True)
        s1 = math("ADD", s0, math("MULTIPLY", math("SUBTRACT", tS, s0), fS))
        L(math("SUBTRACT", 1.0, s1), bs.inputs["Roughness"])

    return textured


# ------------------------------------------------------------------ Blender side
def blender_main(npz, compare, out, closeups=False):
    import bpy
    import numpy as np
    from mathutils import Vector

    d = np.load(npz, allow_pickle=True)
    labels = list(d["labels"])
    I = d["I"]
    ref_path = npz.replace("poses.npz", "poses_ref.npz")
    ref = np.load(ref_path, allow_pickle=True) if os.path.exists(ref_path) else None
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.samples = 48
    sc.cycles.transparent_max_bounces = 128     # layered hair cards: the default 8 ended rays in black
    sc.cycles.use_denoising = True
    sc.cycles.device = "CPU"
    sc.render.resolution_x, sc.render.resolution_y = 700, 1000
    sc.render.film_transparent = False
    sc.view_settings.view_transform = "Standard"
    world = bpy.data.worlds.new("w")
    sc.world = world
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs[0].default_value = (0.82, 0.84, 0.86, 1)
    world.node_tree.nodes["Background"].inputs[1].default_value = 0.55

    clay = bpy.data.materials.new("clay")
    clay.use_nodes = True
    b = clay.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (0.62, 0.6, 0.57, 1)
    b.inputs["Roughness"].default_value = 0.55

    def grid_mat(axes):
        """A 10 cm grid in world metres on the plane of two axes ("xz" a wall facing -Y, "yz" facing +X, "xy" floor)."""
        mat = bpy.data.materials.new("grid_" + axes)
        mat.use_nodes = True
        nt = mat.node_tree
        bs = nt.nodes["Principled BSDF"]
        bs.inputs["Roughness"].default_value = 0.9
        geo = nt.nodes.new("ShaderNodeNewGeometry")
        sep = nt.nodes.new("ShaderNodeSeparateXYZ")
        com = nt.nodes.new("ShaderNodeCombineXYZ")
        nt.links.new(geo.outputs["Position"], sep.inputs[0])
        idx = {"x": 0, "y": 1, "z": 2}
        nt.links.new(sep.outputs[idx[axes[0]]], com.inputs[0])
        nt.links.new(sep.outputs[idx[axes[1]]], com.inputs[1])
        br = nt.nodes.new("ShaderNodeTexBrick")
        br.offset = 0.0
        br.squash_frequency = 1
        br.inputs["Scale"].default_value = 1.0
        br.inputs["Mortar Size"].default_value = 0.0012
        br.inputs["Brick Width"].default_value = 0.1
        br.inputs["Row Height"].default_value = 0.1
        br.inputs["Color1"].default_value = (0.9, 0.9, 0.9, 1)
        br.inputs["Color2"].default_value = (0.9, 0.9, 0.9, 1)
        br.inputs["Mortar"].default_value = (0.5, 0.52, 0.56, 1)
        nt.links.new(com.outputs[0], br.inputs["Vector"])
        nt.links.new(br.outputs["Color"], bs.inputs["Base Color"])
        return mat
    grids = {k: grid_mat(k) for k in ("xz", "yz", "xy")}
    plain = bpy.data.materials.new("plain")
    plain.use_nodes = True
    plain.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.9, 0.9, 0.9, 1)

    def backdrop(name, rot_z, mat):
        """A wall behind the figure (gridded, for heights)."""
        bpy.ops.mesh.primitive_plane_add(size=1)
        wall = bpy.context.object
        wall.name = name
        wall.scale = (3.0, 2.4, 1)
        wall.rotation_euler = (np.pi / 2, 0, rot_z)
        wall.data.materials.append(mat)
        return wall

    sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
    sun.data.energy = 3.0
    sun.data.angle = float(os.environ.get("FACTORY_SUN_ANGLE", "0.2"))   # debugging shadows: a wider sun
    sun.rotation_euler = (np.radians(50), 0, np.radians(30))
    sc.collection.objects.link(sun)

    def make(name, P, I=I):
        me = bpy.data.meshes.new(name)
        V = np.c_[P[:, 0], -P[:, 2], P[:, 1]]          # glTF (Y up, +Z front) -> Blender (Z up, -Y front)
        me.from_pydata(V.tolist(), [], I.tolist())
        me.update()
        for poly in me.polygons:
            poly.use_smooth = True
        # smooth normals over the welded surface, as the glb has them: its vertices are split at UV seams, Blender
        # shaded each side of a seam on its own, and a strip of faces between two seams came out as a flat, lighter
        # patch (the "light patch on the neck" since V0.2)
        T = np.asarray(I, np.int64)
        if len(T) and T.ndim == 2 and T.shape[1] == 3:
            _, inv = np.unique(np.round(V / 1e-5).astype(np.int64), axis=0, return_inverse=True)
            inv = np.asarray(inv).ravel()
            fn = np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]])
            acc = np.zeros((inv.max() + 1, 3))
            for c in range(3):
                np.add.at(acc, inv[T[:, c]], fn)
            nv = acc[inv]
            nv /= np.maximum(np.linalg.norm(nv, axis=1, keepdims=True), 1e-12)
            me.normals_split_custom_set_from_vertices(nv.tolist())
        o = bpy.data.objects.new(name, me)
        o.data.materials.append(clay)
        sc.collection.objects.link(o)
        return o

    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    cam.data.type = "ORTHO"
    sc.collection.objects.link(cam)
    sc.camera = cam

    def shoot(path, target, view, scale=2.1, width=None):
        lo, hi = target
        cx, cy = (lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2
        h = 0.98
        cam.data.ortho_scale = scale
        if width:
            sc.render.resolution_x = width
        if view == "front":
            cam.location = (cx, cy - 6, h)
            cam.rotation_euler = (np.pi / 2, 0, 0)
        elif view == "back":
            cam.location = (cx, cy + 6, h)
            cam.rotation_euler = (np.pi / 2, 0, np.pi)
        elif view == "side":
            cam.location = (cx + 6, cy, h)
            cam.rotation_euler = (np.pi / 2, 0, np.pi / 2)
        elif view == "three":
            cam.location = (cx + 4.2, cy - 4.2, h + 0.9)
            cam.rotation_euler = (np.radians(80), 0, np.radians(45))
        walls = {"front": ((cx, cy + 1.2, 1.2), 0, grids["xz"]), "back": ((cx, cy - 1.2, 1.2), 0, grids["xz"]),
                 "side": ((cx - 1.2, cy, 1.2), np.pi / 2, grids["yz"]), "three": ((cx - 1.0, cy + 1.0, 1.2), np.pi / 4, plain)}
        at, rz, mat = walls[view]
        wall = backdrop("wall", rz, mat)
        wall.location = at
        bpy.ops.mesh.primitive_plane_add(size=8, location=(cx, cy, 0))
        floor = bpy.context.object
        floor.data.materials.append(grids["xy"])
        sc.render.filepath = path
        bpy.ops.render.render(write_still=True)
        for o in (wall, floor):
            bpy.data.objects.remove(o, do_unlink=True)

    def bounds(objs):
        """World bounds of the evaluated meshes (skinned and morphed as they render)."""
        dg = bpy.context.evaluated_depsgraph_get()
        lo = np.array([1e9] * 3)
        hi = -lo
        for o in objs:
            ev = o.evaluated_get(dg)
            me = ev.to_mesh()
            co = np.empty(len(me.vertices) * 3)
            me.vertices.foreach_get("co", co)
            co = co.reshape(-1, 3)
            M = np.array(ev.matrix_world)
            w = co @ M[:3, :3].T + M[:3, 3]
            ev.to_mesh_clear()
            lo = np.minimum(lo, w.min(0))
            hi = np.maximum(hi, w.max(0))
        return lo, hi

    tex_dir = str(d["tex_dir"]) if "tex_dir" in d else ""
    mesh_names = list(d["meshes"]) if "meshes" in d else []
    textured = material_factory(bpy, tex_dir)

    def make_set(label, k, src=d):
        if "meshes" not in src:
            I_ = src["I"]
            return [make(label, src[f"P{k}"], I_)]
        objs = []
        hide = set(filter(None, os.environ.get("FACTORY_HIDE", "").split(",")))   # debugging: leave meshes out
        for nm in list(src["meshes"]):
            if nm in hide:
                continue
            o = make(f"{label}_{nm}", src[f"P{k}_{nm}"], src[f"I_{nm}"])
            uv = src[f"UV_{nm}"]
            me = o.data
            layer = me.uv_layers.new(name="UV")
            loops = np.empty(len(me.loops), np.int64)
            me.loops.foreach_get("vertex_index", loops)
            co = np.c_[uv[loops, 0], 1.0 - uv[loops, 1]].ravel()
            layer.data.foreach_set("uv", co)
            if f"UV1_{nm}" in src:
                uv1 = src[f"UV1_{nm}"]
                l1 = me.uv_layers.new(name="UV1")
                l1.data.foreach_set("uv", np.c_[uv1[loops, 0], 1.0 - uv1[loops, 1]].ravel())
            me.materials.clear()
            me.materials.append(textured(nm))
            objs.append(o)
        return objs

    def remove(objs):
        for x in objs:
            bpy.data.objects.remove(x, do_unlink=True)

    os.makedirs(out, exist_ok=True)
    if closeups:
        # perspective close-ups of the modelled pose: where clothes meet skin and hair (rims, brim, collar, cuffs)
        o = make_set(labels[0], 0)
        lo, hi = bounds(o)
        cx, cy, top = (lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, hi[2]
        cam.data.type = "PERSP"
        cam.data.lens = 85
        sc.render.resolution_x, sc.render.resolution_y = 900, 900
        head = Vector((cx, cy, top - 0.13))
        neck = Vector((cx, cy, top - 0.30))
        wrist = Vector((lo[0] + 0.09 * (hi[0] - lo[0]), cy, top - 0.80))     # the left cuff (Blender -X)
        feet = Vector((cx, cy, 0.08))
        shots = [("head_front", head, (0, -1, 0.05), 0.9), ("head_side", head, (1, 0, 0.05), 0.9),
                 ("head_back", head, (0, 1, 0.1), 0.9), ("head_below", head, (0.3, -1, -0.45), 0.9),
                 ("collar_front", neck, (0.25, -1, 0.15), 1.0), ("collar_back", neck, (-0.2, 1, 0.2), 1.0),
                 ("cuff", wrist, (-0.2, -1, -0.1), 0.8), ("boots", feet, (0.5, -1, 0.35), 1.6)]
        if closeups == "cloth":
            # the clothes themselves (folds): chest, back, sleeve, waist, knees, the legs from the side
            chest, waist = Vector((cx, cy, top - 0.45)), Vector((cx, cy, top - 0.85))
            knees, shin = Vector((cx, cy, top - 1.25)), Vector((cx, cy, top - 1.35))
            arm = Vector((lo[0] + 0.22 * (hi[0] - lo[0]), cy, top - 0.55))
            shots = [("chest", chest, (0.3, -1, 0.1), 1.5), ("back", chest, (-0.3, 1, 0.1), 1.5),
                     ("sleeve", arm, (-0.5, -1, 0.1), 1.1), ("waist", waist, (0.25, -1, 0.0), 1.4),
                     ("knees", knees, (0.3, -1, 0.05), 1.4), ("legs_side", shin, (1, -0.25, 0.05), 1.9)]
        if closeups == "fabric":
            # the photographed cloth up close (fabric.py's detail maps): a sleeve, the collar, the vest, a thigh, a
            # boot and the hat from 0.35-0.5 m (the first person sees the sleeves nearer still)
            arm = Vector((lo[0] + 0.22 * (hi[0] - lo[0]), cy, top - 0.55))
            shots = [("linen_sleeve", arm, (-0.5, -1, 0.1), 0.35),
                     ("linen_collar", neck, (0.25, -1, 0.15), 0.45),
                     ("canvas_vest", Vector((cx + 0.08, cy, top - 0.48)), (0.2, -1, 0.05), 0.42),
                     ("denim_thigh", Vector((cx + 0.1, cy, top - 1.0)), (0.2, -1, 0.0), 0.45),
                     ("leather_boot", feet, (0.5, -1, 0.35), 0.55),
                     ("canvas_hat", head + Vector((0, 0, 0.1)), (0.3, -1, 0.4), 0.5)]
        if closeups == "hands":
            # the left hand from four sides, framed from the sleeve's end (not from the hand), so builds with
            # different hands share the frames
            dg = bpy.context.evaluated_depsgraph_get()
            sh = [x for x in o if x.name.endswith("_Shirt")]
            ev = sh[0].evaluated_get(dg)
            me = ev.to_mesh()
            co = np.empty(len(me.vertices) * 3)
            me.vertices.foreach_get("co", co)
            M = np.array(ev.matrix_world)
            S_ = co.reshape(-1, 3) @ M[:3, :3].T + M[:3, 3]
            ev.to_mesh_clear()
            sl = S_[S_[:, 0] < lo[0] + 0.25 * (hi[0] - lo[0])]         # the left sleeve (the arms stand out wide)
            z0 = sl[:, 2].min()
            end = sl[sl[:, 2] < z0 + 0.02].mean(0)
            up = sl[(sl[:, 2] > z0 + 0.10) & (sl[:, 2] < z0 + 0.14)].mean(0)
            along = (end - up) / np.linalg.norm(end - up)                  # down the forearm
            at = Vector(end + 0.09 * along)
            shots = [("hand_out", at, (-1, -0.25, 0.05), 0.55), ("hand_front", at, (0, -1, 0.05), 0.55),
                     ("hand_palm", at + Vector((0.01, 0, 0)), (0.45, -1, -0.3), 0.5),
                     ("fingers", at + Vector((0, 0, -0.05)), (-0.7, -1, 0.15), 0.32)]
        if closeups == "face":
            # the skin and the eyes up close: the face, one eye, the cheek and stubble, the back of a hand
            def verts(nm):
                dg = bpy.context.evaluated_depsgraph_get()
                for x in o:
                    if x.name.endswith("_" + nm):
                        ev = x.evaluated_get(dg)
                        me = ev.to_mesh()
                        co = np.empty(len(me.vertices) * 3)
                        me.vertices.foreach_get("co", co)
                        M = np.array(ev.matrix_world)
                        w = co.reshape(-1, 3) @ M[:3, :3].T + M[:3, 3]
                        ev.to_mesh_clear()
                        return w
                return None
            E = verts("Eyes")
            B = verts("Body")
            eye = Vector(E[E[:, 0] > cx].mean(0)) if E is not None else head + Vector((0.032, -0.08, 0.03))
            arm = B[(B[:, 0] < cx - 0.12) & (B[:, 2] > 0.5) & (B[:, 2] < 1.2)]
            hand = arm[arm[:, 2] < arm[:, 2].min() + 0.17].mean(0)
            hand = Vector(hand)
            cheek = eye + Vector((0.0, -0.01, -0.05))
            shots = [("face_front", head + Vector((0, 0, 0.02)), (0, -1, 0.05), 0.55),
                     ("face_three", head + Vector((0, 0, 0.02)), (0.7, -1, 0.08), 0.55),
                     ("eye", eye, (0.15, -1, 0.05), 0.16),
                     ("cheek", cheek, (0.8, -1, 0.0), 0.22),
                     ("hand", hand, (-0.6, -1, 0.3), 0.32)]
        sun.rotation_euler = (np.radians(50), 0, np.radians(30))
        for name, at, dirn, dist in shots:
            d_ = Vector(dirn).normalized()
            cam.location = at + d_ * dist
            cam.rotation_euler = (at - cam.location).to_track_quat("-Z", "Y").to_euler()
            wall = backdrop("wall", 0, plain)
            wall.location = at - d_ * 1.5
            wall.rotation_euler = (-d_).to_track_quat("Z", "Y").to_euler()
            sc.render.filepath = os.path.join(out, f"close_{name}.png")
            bpy.ops.render.render(write_still=True)
            bpy.data.objects.remove(wall, do_unlink=True)
        return
    for k, label in enumerate(labels):
        o = make_set(label, k)
        views = ("front", "side", "back") if label in ("modelled", "rest") else ("three",)
        for v in views:
            shoot(os.path.join(out, f"{k:02d}_{v}.png"), bounds(o), v, scale=2.1 if label != "rest" else 2.2)
        if ref is not None and views == ("three",):
            for x in o:
                x.hide_render = True
            r = make_set("ref_" + label, k, ref)
            shoot(os.path.join(out, f"{k:02d}_ref.png"), bounds(r), "three", scale=2.1)
            remove(r)
            for x in o:
                x.hide_render = False
        if label == "Idle_Loop@0.00" and compare:
            before = set(bpy.data.objects)
            bpy.ops.import_scene.gltf(filepath=compare)
            meshes = [x for x in bpy.data.objects if x not in before and x.type == "MESH"]
            body = max(meshes, key=lambda x: len(x.data.vertices))      # the figure; rod, reel and props go
            for x in meshes:
                if x is not body:
                    bpy.data.objects.remove(x, do_unlink=True)
            body.data.materials.clear()
            body.data.materials.append(clay)
            new = [body]
            lo, hi = bounds(new)
            shift = Vector((0.9 - (lo[0] + hi[0]) / 2, -(lo[1] + hi[1]) / 2, -lo[2]))
            for x in [x for x in bpy.data.objects if x not in before and x.parent is None]:
                x.location += shift
            bpy.context.view_layer.update()
            lo2, hi2 = bounds(new)
            json.dump({"compare_height_m": float(hi2[2] - lo2[2]), "compare_width_m": float(hi2[0] - lo2[0])},
                      open(os.path.join(out, "compare.json"), "w"))
            both = bounds(o + new)
            for v in ("front", "side"):
                shoot(os.path.join(out, f"compare_{v}.png"), both, v, scale=2.4, width=1000)
            sc.render.resolution_x = 700
            for x in [x for x in bpy.data.objects if x not in before]:
                bpy.data.objects.remove(x, do_unlink=True)
        remove(o)


# ------------------------------------------------------------------ numpy side
JOINT_MARKS = ("Head", "neck_01", "spine_03", "upperarm_l", "upperarm_r", "lowerarm_l", "lowerarm_r", "hand_l", "hand_r",
               "pelvis", "calf_l", "calf_r", "foot_l", "foot_r")


def prepare(model_path, out, npz_name="poses.npz", textured=False, clips=None, clip_poses=()):
    import numpy as np
    sys.path.insert(0, HERE)
    sys.path.insert(0, os.path.join(HERE, "..", "assets"))
    import rig_qa as rq
    import qa

    m = rq.Model(model_path)
    a = rq.Animations(m.info.get("sex", "M"))
    mesh = qa.merged_mesh(m)
    ps = float(m.info.get("pelvis_scale", 1.0))
    pi = m.joints[m.names.index("pelvis")]
    par_world = m.world(m.rest_local)[m.parent[pi]]
    up = np.linalg.inv(par_world[:3, :3]) @ np.array([0.0, 1.0, 0.0])
    up /= np.linalg.norm(up)
    # the pelvis height fitted like qa.py --fit-pelvis (Idle_Loop's soles on the ground), for both figures alike
    lows, tys = [], []
    for f in np.linspace(0, 1, 6, endpoint=False):
        loc = a.sample(m, "Idle_Loop", f, 1.0)
        tys.append(float(np.dot(loc[pi][:3, 3], up)))
        mats, _ = m.skin_matrices(loc)
        lows.append(m.posed(mats, mesh)[0][:, 1].min())
    ps = 1.0 - float(np.mean(lows)) / float(np.mean(tys))
    print(f"[render] {model_path}: pelvis_scale {ps:.4f} (json {m.info.get('pelvis_scale')})")
    poses = [("modelled", m.bind_local()), ("rest", m.rest_local)]
    for name, f in POSES:
        loc = a.sample(m, name, f, 1.0)
        t = loc[pi][:3, 3]
        loc[pi][:3, 3] = t + (ps - 1.0) * np.dot(t, up) * up
        poses.append((f"{name}@{f:.2f}", loc))
    if clips:
        # the game's fishing clips (made for this very skeleton: no pelvis scale), e.g. cast_overhead_p70@0.50
        ca = rq.Animations(m.info.get("sex", "M"), clips)
        for name, f in clip_poses:
            poses.append((f"{name}@{f:.2f}", ca.sample(m, name, f, 1.0)))
    arrays = {"I": mesh["I"], "labels": np.array([p[0] for p in poses]), "joint_names": np.array(JOINT_MARKS)}
    if textured:
        arrays["meshes"] = np.array([mm["name"] for mm in m.meshes])
        arrays["tex_dir"] = np.array(os.path.join(os.path.dirname(os.path.abspath(model_path)), "textures"))
        for mm in m.meshes:
            arrays[f"I_{mm['name']}"] = mm["I"]
            arrays[f"UV_{mm['name']}"] = mm["UV"]
            prim = m.g.j["meshes"][m.nodes[mm["node"]]["mesh"]]["primitives"][0]
            if "TEXCOORD_1" in prim["attributes"]:
                arrays[f"UV1_{mm['name']}"] = m.g.read(prim["attributes"]["TEXCOORD_1"]).astype(np.float64)
    for k, (label, loc) in enumerate(poses):
        mats, _ = m.skin_matrices(loc)
        wj = m.world(loc)
        arrays[f"J{k}"] = np.array([wj[m.joints[m.names.index(n)]][:3, 3] for n in JOINT_MARKS])
        if textured:
            for mm in m.meshes:
                arrays[f"P{k}_{mm['name']}"] = m.posed(mats, mm)[0]
        else:
            arrays[f"P{k}"] = m.posed(mats, mesh)[0]
    os.makedirs(out, exist_ok=True)
    np.savez(os.path.join(out, npz_name), **arrays)
    return [p[0] for p in poses]


def closeup_sheet(out, title, cloth=False, face=False, fabric=False, hands=False):
    from PIL import Image, ImageDraw
    names = ["head_front", "head_side", "head_back", "head_below", "collar_front", "collar_back", "cuff", "boots"]
    if cloth:
        names = ["chest", "back", "sleeve", "waist", "knees", "legs_side"]
    if face:
        names = ["face_front", "face_three", "eye", "cheek", "hand"]
    if hands:
        names = ["hand_out", "hand_front", "hand_palm", "fingers"]
    if fabric:
        names = ["linen_sleeve", "linen_collar", "canvas_vest", "denim_thigh", "leather_boot", "canvas_hat"]
    ims = [Image.open(os.path.join(out, f"close_{n}.png")).convert("RGB") for n in names]
    w, h = ims[0].size
    cols = 2 if hands else 3 if (cloth or face or fabric) else 4
    sheet = Image.new("RGB", (w * cols, h * 2 + 50), (245, 245, 245))
    dr = ImageDraw.Draw(sheet)
    dr.text((12, 10), f"{title}: close-ups of the modelled pose (Cycles)", fill=(20, 20, 20), font=font(30))
    for i, (im, n) in enumerate(zip(ims, names)):
        x, y = (i % cols) * w, 50 + (i // cols) * h
        sheet.paste(im, (x, y))
        dr.text((x + 10, y + 8), n, fill=(30, 30, 30), font=font(22))
    sheet.save(os.path.join(out, "sheet_cloth.png" if cloth else "sheet_face.png" if face else "sheet_hands.png" if hands else
                            "sheet_fabric.png" if fabric else "sheet_closeups.png"))


def font(size):
    from PIL import ImageFont
    for f in ("C:/Windows/Fonts/segoeui.ttf", "C:/Windows/Fonts/arial.ttf"):
        if os.path.exists(f):
            return ImageFont.truetype(f, size)
    return ImageFont.load_default()


def sheets(out, labels, title, textured=False):
    from PIL import Image, ImageDraw

    def join(files, names, path, head):
        ims = [Image.open(os.path.join(out, f)).convert("RGB") for f in files]
        w = sum(i.width for i in ims)
        h = max(i.height for i in ims) + 90
        sheet = Image.new("RGB", (w, h), (245, 245, 245))
        dr = ImageDraw.Draw(sheet)
        dr.text((16, 10), head, fill=(20, 20, 20), font=font(30))
        x = 0
        for im, n in zip(ims, names):
            sheet.paste(im, (x, 90))
            dr.text((x + 12, 56), n, fill=(60, 60, 60), font=font(22))
            x += im.width
        sheet.save(os.path.join(out, path))

    join(["00_front.png", "00_side.png", "00_back.png", "01_front.png"],
         ["modelled: front", "modelled: side", "modelled: back", "skeleton rest (T-pose)"], "sheet_body.png",
         f"{title}: " + ("textured, 10 cm grid" if textured else "the body, grey clay, 10 cm grid"))
    k0 = 2
    files = [f"{k:02d}_three.png" for k in range(k0, len(labels))]
    join(files, labels[k0:], "sheet_poses.png", f"{title}: the game's animations (anims_male.glb)")
    refs = [f"{k:02d}_ref.png" for k in range(k0, len(labels))]
    if all(os.path.exists(os.path.join(out, f)) for f in refs):
        join(refs, labels[k0:], "sheet_poses_ref.png", "mh_male_worker (the villager in the game) in the same frames")
        a = Image.open(os.path.join(out, "sheet_poses.png"))
        b = Image.open(os.path.join(out, "sheet_poses_ref.png"))
        both = Image.new("RGB", (max(a.width, b.width), a.height + b.height), (245, 245, 245))
        both.paste(a, (0, 0))
        both.paste(b, (0, a.height))
        both.save(os.path.join(out, "sheet_poses_vs_ref.png"))
    if os.path.exists(os.path.join(out, "compare_front.png")):
        c = json.load(open(os.path.join(out, "compare.json")))
        join(["compare_front.png", "compare_side.png"], ["front", "side"], "sheet_compare.png",
             f"{title} (left, Idle_Loop, 1.78 m) vs the angler's body in the game now (right, Meshy, rod and reel removed, "
             f"{c['compare_height_m']:.2f} m tall as posed)")


def main():
    if "--" in sys.argv:            # inside Blender
        args = sys.argv[sys.argv.index("--") + 1:]
        blender_main(args[0], args[1] if args[1] != "-" else None, args[2], args[3] if len(args) > 3 else False)
        return
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("model")
    ap.add_argument("out")
    ap.add_argument("--compare", default=None)
    ap.add_argument("--blender", default=BLENDER)
    ap.add_argument("--title", default="angler_v01")
    ap.add_argument("--reference", default="mh_male_worker", help="a villager id rendered in the same frames ('' = none)")
    ap.add_argument("--textured", action="store_true", help="every mesh with its pictures (MODEL's textures/ folder)")
    ap.add_argument("--closeups", action="store_true", help="only close-ups of the modelled pose (head, collar, cuff, boots)")
    ap.add_argument("--cloth", action="store_true", help="only close-ups of the clothes (chest, back, sleeve, waist, knees, legs)")
    ap.add_argument("--face", action="store_true", help="only close-ups of the skin and the eyes (face, eye, cheek, hand)")
    ap.add_argument("--fabric", action="store_true", help="only close-ups of the photographed cloth (sleeve, collar, vest, "
                    "thigh, boot, hat from 0.35-0.5 m)")
    ap.add_argument("--hands", action="store_true", help="only close-ups of the left hand (framed from the sleeve's end)")
    a = ap.parse_args()
    if a.closeups or a.cloth or a.face or a.fabric or a.hands:
        prepare(a.model, a.out, textured=a.textured)
        mode = "cloth" if a.cloth else "face" if a.face else "fabric" if a.fabric else "hands" if a.hands else "closeups"
        subprocess.run([a.blender, "-b", "--factory-startup", "--python", os.path.abspath(__file__), "--",
                        os.path.join(a.out, "poses.npz"), "-", a.out, mode], check=True)
        closeup_sheet(a.out, a.title, cloth=a.cloth, face=a.face, fabric=a.fabric, hands=a.hands)
        print("[render] close-ups in", a.out)
        return
    labels = prepare(a.model, a.out, textured=a.textured)
    if a.reference:
        prepare(a.reference, a.out, "poses_ref.npz")
    subprocess.run([a.blender, "-b", "--factory-startup", "--python", os.path.abspath(__file__), "--",
                    os.path.join(a.out, "poses.npz"), a.compare or "-", a.out], check=True)
    sheets(a.out, labels, a.title, a.textured)
    print("[render] sheets in", a.out)


if __name__ == "__main__":
    main()

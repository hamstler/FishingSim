"""Project Precision, the angler: the final look, rendered as photographs of one still pose.

    python -I tools/angler_factory/final_look.py MODEL.glb OUT_DIR [--res 3840] [--samples 384] [--cpu] [--shots a,b]
        [--pose Idle_Loop@0.00|modelled]

1. (numpy, render.prepare) poses the build with every mesh and its pictures (the game's Idle_Loop by default: standing
   at ease, arms down; "modelled" = the build's A-pose);
2. (Blender, Cycles on the GPU unless --cpu) welds each surface at its UV seams, smooths the skin and the clothes with
   two levels of Catmull-Clark (the cards, eyes, corneas, teeth and tongue as they are), dresses them with the very
   materials render.py uses (render.material_factory: the build's colour, normal, roughness and detail maps, skin SSS)
   and shoots them like photographs: AgX, real lenses with depth of field, an outdoor set on Poly Haven's HDRIs (the
   ground a shadow catcher) and a dark studio with soft boxes;
3. (PIL) joins the shots into OUT_DIR/sheet_final.png.

The geometry and the pictures are the build's: nothing here is painted for the photographs alone, so the game shows
the same surfaces (the subdivision is the static, close-up level of detail).
Run it through the heavy queue: bash /x/Gra/heavy-queue/run.sh "who: what" python -I tools/angler_factory/final_look.py ...
"""
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import render  # noqa: E402

HDRI = "X:/Gra/angler-factory-src/polyhaven"
SHOTS = ["full_day", "three_day", "back_day", "portrait_day", "portrait_gold", "profile_day", "studio_face",
         "studio_front", "studio_three", "eye", "skin_cheek", "hands", "hand_close", "cloth_chest", "boots",
         "hair_back", "hair_side", "nape", "hair_top", "collar", "collar_back", "armpit", "cuff_r", "cuff_l", "hem_waist", "hem_boot"]
NO_SUBDIV = {"Hair", "Brows", "Lashes", "Eyes", "Cornea", "Teeth", "Tongue"}


# ------------------------------------------------------------------ Blender side
def blender_main(npz, out, res, samples, cpu, shots, pose):
    import bpy
    import numpy as np
    from mathutils import Vector

    d = np.load(npz, allow_pickle=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.samples = samples
    sc.cycles.use_adaptive_sampling = True
    sc.cycles.adaptive_threshold = 0.006
    sc.cycles.transparent_max_bounces = 160      # hair cards in layers
    sc.cycles.max_bounces = 16
    sc.cycles.use_denoising = True
    sc.cycles.use_auto_tile = False     # whole frames in memory: the tile files in %TEMP% were deleted under a run
    try:
        sc.cycles.denoiser = "OPENIMAGEDENOISE"
        sc.cycles.denoising_input_passes = "RGB_ALBEDO_NORMAL"
    except Exception:
        pass
    if not cpu:
        prefs = bpy.context.preferences.addons["cycles"].preferences
        for kind in ("OPTIX", "CUDA"):
            try:
                prefs.compute_device_type = kind
                prefs.get_devices()
                devs = [x for x in prefs.devices if x.type == kind]
                if devs:
                    for x in prefs.devices:
                        x.use = x.type == kind
                    sc.cycles.device = "GPU"
                    print("[final] device", kind, [x.name for x in devs])
                    break
            except Exception as e:     # noqa: BLE001
                print("[final] no", kind, e)
    sc.view_settings.view_transform = "AgX"
    try:
        sc.view_settings.look = "AgX - Medium High Contrast"
    except Exception:
        pass
    sc.render.film_transparent = False

    textured = render.material_factory(bpy, str(d["tex_dir"]))

    def make(nm, P, I, UV, UV1):
        """One mesh, welded where the glb splits it at UV seams (one surface for the subdivision and the normals),
        its UV sets kept per corner."""
        V = np.c_[P[:, 0], -P[:, 2], P[:, 1]]          # glTF (Y up, +Z front) -> Blender (Z up, -Y front)
        key = np.round(V / 2e-6).astype(np.int64)
        _, first, inv = np.unique(key, axis=0, return_index=True, return_inverse=True)
        inv = np.asarray(inv).ravel()
        T = np.asarray(I, np.int64).reshape(-1, 3)
        Tw = inv[T]
        ok = (Tw[:, 0] != Tw[:, 1]) & (Tw[:, 1] != Tw[:, 2]) & (Tw[:, 0] != Tw[:, 2])
        T, Tw = T[ok], Tw[ok]
        me = bpy.data.meshes.new(nm)
        me.from_pydata(V[first].tolist(), [], Tw.tolist())
        me.update()
        loops = T.ravel()                               # from_pydata keeps the corner order of each triangle
        for lname, uv in (("UV", UV), ("UV1", UV1)):
            if uv is None:
                continue
            layer = me.uv_layers.new(name=lname)
            layer.data.foreach_set("uv", np.c_[uv[loops, 0], 1.0 - uv[loops, 1]].ravel())
        for poly in me.polygons:
            poly.use_smooth = True
        o = bpy.data.objects.new(nm, me)
        me.materials.append(textured(nm))
        sc.collection.objects.link(o)
        if nm not in NO_SUBDIV:
            m = o.modifiers.new("subdiv", "SUBSURF")
            m.levels = 1
            m.render_levels = 2
            m.uv_smooth = "PRESERVE_BOUNDARIES"
            m.boundary_smooth = "ALL"
        return o

    labels = [str(x) for x in d["labels"]]
    k = labels.index(pose) if pose in labels else 0
    # joints in Blender's frame (the close-ups of the openings aim at them)
    jn = [str(x) for x in d["joint_names"]] if "joint_names" in d else []
    jp = {n: Vector((float(q[0]), float(-q[2]), float(q[1]))) for n, q in zip(jn, d[f"J{k}"])} if jn else {}
    dbg = os.environ.get("FINAL_DEBUG_MIRROR")                       # e.g. "Cornea": that mesh as a plain mirror
    print("[final] pose", labels[k])
    objs = {}
    for nm in list(d["meshes"]):
        objs[nm] = make(nm, d[f"P{k}_{nm}"], d[f"I_{nm}"], d[f"UV_{nm}"], d[f"UV1_{nm}"] if f"UV1_{nm}" in d else None)
        if dbg and nm == dbg:
            mm = bpy.data.materials.new("dbg_mirror")
            mm.use_nodes = True
            b_ = mm.node_tree.nodes["Principled BSDF"]
            b_.inputs["Metallic"].default_value, b_.inputs["Roughness"].default_value = 1.0, 0.05
            objs[nm].data.materials[0] = mm

    def world_points(o):
        dg = bpy.context.evaluated_depsgraph_get()
        ev = o.evaluated_get(dg)
        me = ev.to_mesh()
        co = np.empty(len(me.vertices) * 3)
        me.vertices.foreach_get("co", co)
        ev.to_mesh_clear()
        return co.reshape(-1, 3)

    allp = np.vstack([world_points(o) for o in objs.values()])
    lo, hi = allp.min(0), allp.max(0)
    floor_z = float(world_points(objs["Boots"])[:, 2].min()) if "Boots" in objs else float(lo[2])
    eyes = world_points(objs["Eyes"])
    eye_c = eyes.mean(0)
    eye_l = eyes[eyes[:, 0] < eye_c[0]].mean(0)       # the figure's right eye is at Blender -X ... both kept
    eye_r = eyes[eyes[:, 0] >= eye_c[0]].mean(0)
    body = world_points(objs["Body"])
    hand_pts = []
    for side in (-1, 1):
        # the fingertips: the farthest out (arms spread) or the lowest (arms down) skin off the hips' line
        sel = body[(body[:, 0] - eye_c[0]) * side > 0.12]
        x = (sel[:, 0] - eye_c[0]) * side
        tip = sel[np.argmax(x)] if x.max() > 0.45 else sel[np.argmin(sel[:, 2])]
        near = sel[np.linalg.norm(sel - tip, axis=1) < 0.1]
        hand_pts.append(near.mean(0))
    print("[final] floor", floor_z, "eyes", eye_c, "hands", hand_pts)

    # ---- sets
    world = bpy.data.worlds.new("w")
    sc.world = world
    world.use_nodes = True
    wn = world.node_tree
    bg = wn.nodes["Background"]
    env = wn.nodes.new("ShaderNodeTexEnvironment")
    mapping = wn.nodes.new("ShaderNodeMapping")
    tc = wn.nodes.new("ShaderNodeTexCoord")
    wn.links.new(tc.outputs["Generated"], mapping.inputs["Vector"])
    wn.links.new(mapping.outputs["Vector"], env.inputs["Vector"])
    wn.links.new(env.outputs["Color"], bg.inputs["Color"])
    hdris = {}

    def hdri(name, strength, rot_deg):
        if name not in hdris:
            path = os.path.join(HDRI, name, f"{name}_2k.hdr")
            hdris[name] = bpy.data.images.load(path)
        env.image = hdris[name]
        bg.inputs["Strength"].default_value = strength
        mapping.inputs["Rotation"].default_value = (0, 0, np.radians(rot_deg))
        if not wn.links or not any(lk.to_node == bg and lk.from_node == env for lk in wn.links):
            wn.links.new(env.outputs["Color"], bg.inputs["Color"])

    def plain_world(c, strength):
        for lk in list(wn.links):
            if lk.to_node == bg and lk.to_socket.name == "Color":
                wn.links.remove(lk)
        bg.inputs["Color"].default_value = (*c, 1)
        bg.inputs["Strength"].default_value = strength

    # the ground: a shadow catcher outdoors, a seamless dark sweep in the studio
    bpy.ops.mesh.primitive_plane_add(size=40, location=(0, 0, floor_z))
    ground = bpy.context.object
    ground.name = "ground"
    ground.is_shadow_catcher = True
    gm = bpy.data.materials.new("ground")
    gm.use_nodes = True
    gm.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.3, 0.3, 0.3, 1)
    ground.data.materials.append(gm)

    bpy.ops.mesh.primitive_plane_add(size=1)
    sweep = bpy.context.object
    sweep.name = "sweep"
    bm = bpy.data.materials.new("sweep")
    bm.use_nodes = True
    bsw = bm.node_tree.nodes["Principled BSDF"]
    bsw.inputs["Base Color"].default_value = (0.045, 0.048, 0.052, 1)
    bsw.inputs["Roughness"].default_value = 0.9
    sweep.data.materials.append(bm)
    sweep.scale = (8, 8, 1)
    sweep.rotation_euler = (np.pi / 2, 0, 0)

    lights = []

    def area(name, loc, target, size, energy, color=(1, 1, 1)):
        li = bpy.data.lights.new(name, "AREA")
        li.shape = "RECTANGLE"
        li.size, li.size_y = size
        li.energy = energy
        li.color = color
        o = bpy.data.objects.new(name, li)
        o.location = loc
        dvec = Vector(target) - Vector(loc)
        o.rotation_euler = dvec.to_track_quat("-Z", "Y").to_euler()
        sc.collection.objects.link(o)
        lights.append(o)
        return o

    def clear_lights():
        for o in lights:
            bpy.data.objects.remove(o, do_unlink=True)
        lights.clear()

    def set_outdoor(name="resting_place", strength=1.0, rot=0.0):
        hdri(name, strength, rot)
        ground.hide_render = False
        sweep.hide_render = True
        clear_lights()

    def set_studio(at):
        plain_world((0.02, 0.022, 0.025), 1.0)
        ground.hide_render = True
        sweep.hide_render = False
        sweep.location = (at[0], at[1] + 1.6, at[2])
        clear_lights()
        h = Vector(at)
        area("key", h + Vector((-1.3, -1.5, 0.7)), h, (1.0, 1.4), 110, (1.0, 0.96, 0.9))
        area("fill", h + Vector((1.6, -1.2, 0.1)), h, (1.4, 1.4), 30, (0.9, 0.95, 1.0))
        area("rim", h + Vector((0.9, 1.3, 1.1)), h, (0.4, 1.2), 45, (1.0, 0.97, 0.92))
        area("rim2", h + Vector((-1.0, 1.2, 1.0)), h, (0.4, 1.2), 25, (0.92, 0.96, 1.0))
        # the eyes' catchlight, low at the lens's height: from above the hat's brim hid every light from the eyes
        # (a mirror cornea showed only the dark studio)
        area("catch", h + Vector((0.3, -1.45, -0.05)), h, (0.22, 0.14), 10, (1.0, 0.98, 0.95))

    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    sc.collection.objects.link(cam)
    sc.camera = cam

    def shoot(name, target, direction, dist, lens, size, fstop=None, focus=None, shift_y=0.0):
        if shots and name not in shots:
            return
        if os.environ.get("FINAL_SKIP_EXISTING") and os.path.exists(os.path.join(out, f"final_{name}.png")):
            return
        t = Vector(target)
        dvec = Vector(direction).normalized()
        cam.location = t + dvec * dist
        cam.rotation_euler = (-dvec).to_track_quat("-Z", "Y").to_euler()
        cam.data.lens = lens
        cam.data.sensor_width = 36
        cam.data.shift_y = shift_y
        cam.data.clip_start = 0.02
        cam.data.dof.use_dof = fstop is not None
        if fstop is not None:
            cam.data.dof.aperture_fstop = fstop
            cam.data.dof.focus_distance = (Vector(focus if focus is not None else target) - cam.location).length
        sc.render.resolution_x, sc.render.resolution_y = size
        path = os.path.join(out, f"final_{name}.png")
        sc.render.filepath = path
        print("[final] shot", name, flush=True)
        bpy.ops.render.render(write_still=True)

    W, H = res, int(res * 9 / 16)
    P_, L_ = (int(res * 9 / 16), res), (res, int(res * 9 / 16))
    sq = (int(res * 0.75), int(res * 0.75))
    mid_z = (floor_z + hi[2]) / 2
    centre = (float((lo[0] + hi[0]) / 2), float((lo[1] + hi[1]) / 2), mid_z)
    head = Vector(eye_c) + Vector((0, 0.03, 0.0))
    near_eye = Vector(eye_l) if True else Vector(eye_r)

    # outdoor, daylight (resting_place)
    set_outdoor("resting_place", 1.0, 40)
    shoot("full_day", centre, (0.05, -1, 0.06), 5.2, 70, P_, fstop=4.0, focus=head)
    shoot("three_day", centre, (0.75, -0.8, 0.1), 5.0, 70, P_, fstop=4.0, focus=head)
    shoot("back_day", centre, (-0.35, 1, 0.08), 5.0, 70, P_, fstop=4.0, focus=head)
    cornea_front = near_eye + Vector((0, -0.012, 0))                   # the cornea's apex, ~R in front of the centre
    shoot("portrait_day", head + Vector((0, 0, -0.08)), (0.35, -1, 0.05), 1.25, 85, P_, fstop=2.8, focus=cornea_front)
    shoot("profile_day", head + Vector((0, 0, -0.05)), (1, -0.1, 0.03), 1.0, 85, sq, fstop=2.8, focus=head)
    shoot("cloth_chest", head + Vector((0, 0, -0.42)), (0.3, -1, 0.1), 1.25, 70, sq, fstop=4.0,
          focus=head + Vector((0, -0.12, -0.42)))
    bt = world_points(objs["Boots"])
    boot = bt[bt[:, 0] > eye_c[0]].mean(0)                             # one boot (the stance is wide)
    shoot("boots", (boot[0], boot[1], floor_z + 0.1), (0.6, -1, 0.3), 0.9, 70, L_, fstop=4.0)
    if jp:
        # the openings and the layers' edges (QA's places: the hair from behind, the collar, the armpit, the cuffs,
        # the hems); Blender -X is the figure's right, -Y his front
        hd = jp["Head"]
        shoot("hair_back", hd + Vector((0, 0, 0.02)), (-0.45, 1, 0.12), 0.8, 85, sq, fstop=4.0)
        shoot("hair_side", hd + Vector((0, 0.02, 0.0)), (-1, 0.25, 0.05), 0.75, 85, sq, fstop=4.0)
        # the nape's hairline from behind and a little below, the crown from above and behind
        shoot("nape", hd + Vector((0, 0.05, -0.04)), (-0.3, 1, -0.12), 0.42, 85, sq, fstop=5.6)
        shoot("hair_top", hd + Vector((0, 0.01, 0.1)), (0.25, 0.6, 1), 0.62, 85, sq, fstop=4.0)
        nk = (jp["neck_01"] + jp["Head"]) / 2
        shoot("collar", nk + Vector((0, -0.04, -0.06)), (0.3, -1, 0.15), 0.5, 85, sq, fstop=5.6)
        shoot("collar_back", nk + Vector((0, 0.03, -0.06)), (-0.3, 1, 0.2), 0.5, 85, sq, fstop=5.6)
        ua = jp["upperarm_r"]
        shoot("armpit", ua + Vector((0.02, -0.03, -0.09)), (-0.75, -0.9, -0.25), 0.55, 70, sq, fstop=5.6)
        for nm_, side in (("cuff_r", "r"), ("cuff_l", "l")):
            wr = jp[f"hand_{side}"]
            el = jp[f"lowerarm_{side}"]
            shoot(nm_, wr + (el - wr).normalized() * 0.06, (-0.5 if side == "r" else 0.5, -1, 0.35), 0.38, 85, sq, fstop=5.6)
        pv = jp["pelvis"]
        shoot("hem_waist", pv + Vector((0, -0.05, 0.05)), (0.45, -1, 0.05), 0.75, 70, sq, fstop=5.6)
        ft = jp["calf_r"] * 0.35 + jp["foot_r"] * 0.65
        shoot("hem_boot", ft + Vector((0, -0.02, 0.02)), (-0.55, -1, 0.15), 0.6, 70, sq, fstop=5.6)
    # left hand: Blender -X is the figure's right; both hands are framed
    for i, hp in enumerate(hand_pts):
        if i == 0:
            shoot("hands", hp + Vector((0, 0, 0.04)), (-0.6, -1, 0.15), 0.75, 85, sq, fstop=4.0)
        else:
            shoot("hand_close", hp, (0.6, -1, 0.1), 0.42, 100, sq, fstop=5.6)
    # golden hour (lilienstein)
    set_outdoor("lilienstein", 1.0, 200)
    shoot("portrait_gold", head + Vector((0, 0, -0.08)), (-0.45, -1, 0.05), 1.25, 85, P_, fstop=2.8, focus=near_eye)
    # studio
    set_studio(head)
    shoot("studio_face", head + Vector((0, 0, -0.03)), (0.12, -1, 0.02), 0.85, 100, sq, fstop=5.6, focus=cornea_front)
    # straight on from where the eyes converge (eye.converge_m, 1.2 m): both should look into the lens, the gaze check
    shoot("studio_front", Vector(eye_c) + Vector((0, 0, -0.035)), (0, -1, 0.0), 1.2, 135, sq, fstop=5.6,
          focus=Vector(eye_c) + Vector((0, -0.012, 0)))
    shoot("studio_three", head + Vector((0, 0, -0.25)), (0.7, -1, 0.05), 1.9, 85, P_, fstop=4.0, focus=near_eye)
    # the skin's own texture: a macro of the cheek under the eye, lit by the studio key
    shoot("skin_cheek", near_eye + Vector((0, -0.005, -0.035)), (0.45, -1, 0.0), 0.22, 100, L_, fstop=8.0,
          focus=near_eye + Vector((0, -0.012, -0.035)))
    shoot("eye", near_eye + Vector((0, 0, -0.003)), (0.15, -1, 0.05), 0.17, 100, L_, fstop=11.0, focus=cornea_front)


# ------------------------------------------------------------------ sheets
def sheet(out, title):
    from PIL import Image, ImageDraw
    files = [s for s in SHOTS if os.path.exists(os.path.join(out, f"final_{s}.png"))]
    if not files:
        return
    th = 900
    ims = []
    for s in files:
        im = Image.open(os.path.join(out, f"final_{s}.png")).convert("RGB")
        ims.append((s, im.resize((int(im.width * th / im.height), th), Image.LANCZOS)))
    rows, row, wsum = [], [], 0
    for s, im in ims:
        if row and wsum + im.width > 3600:
            rows.append(row)
            row, wsum = [], 0
        row.append((s, im))
        wsum += im.width
    rows.append(row)
    W = max(sum(im.width for _, im in r) for r in rows)
    sheet_ = Image.new("RGB", (W, 60 + th * len(rows)), (18, 18, 20))
    dr = ImageDraw.Draw(sheet_)
    dr.text((14, 12), title, fill=(235, 235, 235), font=render.font(32))
    for k, r in enumerate(rows):
        x = 0
        for s, im in r:
            sheet_.paste(im, (x, 60 + k * th))
            dr.text((x + 10, 60 + k * th + 8), s, fill=(240, 240, 240), font=render.font(22))
            x += im.width
    sheet_.save(os.path.join(out, "sheet_final.jpg"), quality=92)


def main():
    if "--" in sys.argv:            # inside Blender
        a = sys.argv[sys.argv.index("--") + 1:]
        blender_main(a[0], a[1], int(a[2]), int(a[3]), a[4] == "cpu", [s for s in a[5].split(",") if s], a[6])
        return
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("model")
    ap.add_argument("out")
    ap.add_argument("--blender", default=render.BLENDER)
    ap.add_argument("--res", type=int, default=3840, help="the long side in pixels")
    ap.add_argument("--samples", type=int, default=384)
    ap.add_argument("--cpu", action="store_true")
    ap.add_argument("--shots", default="", help="comma-separated subset of " + ",".join(SHOTS))
    ap.add_argument("--title", default="angler: final look (Cycles, one still pose)")
    ap.add_argument("--no-prepare", action="store_true", help="reuse OUT/poses.npz")
    ap.add_argument("--clips", default="", help="a glb of the game's clips for this skeleton: --clip-poses from it")
    ap.add_argument("--clip-poses", default="hold_idle@0.5,cast_overhead_p70@0.5,cast_side_p70@0.46,land_hand@0.4",
                    help="clip@fraction, comma-separated: render with --pose cast_overhead_p70@0.50 etc.")
    ap.add_argument("--pose", default="Idle_Loop@0.00", help="'modelled' (the A-pose of the build) or a frame of "
                    "render.POSES, e.g. Idle_Loop@0.00 (the default: standing at ease, arms down)")
    a = ap.parse_args()
    if not a.no_prepare:
        cp = [(x.split("@")[0], float(x.split("@")[1])) for x in a.clip_poses.split(",") if x] if a.clips else ()
        render.prepare(a.model, a.out, textured=True, clips=a.clips or None, clip_poses=cp)
    subprocess.run([a.blender, "-b", "--factory-startup", "--python", os.path.abspath(__file__), "--",
                    os.path.join(a.out, "poses.npz"), a.out, str(a.res), str(a.samples), "cpu" if a.cpu else "gpu",
                    a.shots, a.pose], check=True)
    sheet(a.out, a.title)
    print("[final] renders in", a.out)


if __name__ == "__main__":
    main()

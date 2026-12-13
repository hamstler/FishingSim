"""Lure master in Blender (headless, through the heavy queue): imports the factory GLB, welds and shades the B-rep
patches, gives every material key its Cycles material (or one clay grey), skins soft tails onto an armature,
renders control views and macros, and exports the game GLB.

    blender -b --factory-startup --python tools/equipment_factory/efactory/lure_blender.py -- \
        BUILD_DIR LURE_ID OUT_DIR [--mode clay|mat|game] [--glb OTHER.glb] [--views side,top,q34,...] [--res 1600x1000] [--samples 128]
        [--prefix x_] [--export GAME.glb] [--blend MASTER.blend] [--wire] [--scale] [--yaw DEG] [--floor 0.2]

Views (the lure's frame after import: nose -Y, up +Z, left +X):
  side (from the left), side_r, top, bottom, front, back, q34, q34_back, q34_low
  macro:<name>:<object or pt_ point>:<dx>/<dy>/<dz>:<radius mm>   a close-up framed on that object/point
--scale puts a 1 mm grid plane under the lure (top view on a measuring mat)."""
import json
import math
import os
import sys

import bpy
import bmesh
from mathutils import Vector, Matrix, Quaternion

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from efactory.studio import Studio, setup_render  # noqa: E402
from efactory import lure_mat  # noqa: E402

VIEWS = {
    "side": ((1, 0, 0), (0, 0, 1)), "side_r": ((-1, 0, 0), (0, 0, 1)),
    "top": ((0, 0, 1), (-1, 0, 0)), "bottom": ((0, 0, -1), (1, 0, 0)),
    "front": ((0, -1, 0), (0, 0, 1)), "back": ((0, 1, 0), (0, 0, 1)),
    "q34": ((0.72, -0.5, 0.42), (0, 0, 1)), "q34_back": ((0.6, 0.62, 0.38), (0, 0, 1)),
    "q34_low": ((0.75, -0.45, -0.32), (0, 0, 1)), "q34_top": ((0.45, -0.3, 0.85), (0, 0, 1)),
}
# wires and hooks: 100 deg, so the 4-5-sided wire of the game LODs (cad/lure_mesh.py tube) stays a smooth round
# wire (at 70 its 72-90 deg edges were split: a square bar whose lit face showed the hook light on LOD2-3)
SMOOTH_ANGLE = {"default": 35.0, "steel_wire": 100.0, "hook_black_nickel": 100.0, "hook_bronze": 100.0,
                "hook_red": 100.0, "steel_leader": 100.0,
                "steel_ring": 50.0, "body_paint": 60.0, "lead_body": 60.0, "soft_hollow": 60.0, "lead_plate": 60.0, "skirt": 60.0, "tail_hair": 60.0, "soft_plastic": 60.0, "soft_tail": 60.0,
                "lead_paint": 60.0, "brass_polished": 50.0, "lip_clear": 40.0}


def set_floor(level):
    """Lifts the lower half of the studio's world (seen only in reflections; studio.py keeps it near black) to a grey
    of this level: a polished mirror (a swivel housing, a chrome blade) then shows the shape instead of the dark
    floor. Changes this render only; the camera still sees the studio's grey."""
    w = bpy.context.scene.world
    for n in w.node_tree.nodes:
        if n.type == 'VALTORGB':
            n.color_ramp.elements[0].color = (level, level * 1.02, level * 1.05, 1)
            n.color_ramp.elements[0].position = 0.2
            print("[lure] floor in reflections lifted to %.2f" % level)


def args():
    a = sys.argv[sys.argv.index("--") + 1:]
    o = {"mode": "clay", "views": "side,top,q34", "res": "1600x1000", "samples": 128, "prefix": "", "export": None,
         "blend": None, "wire": False, "scale": False, "hide": "", "yaw": "0", "floor": None,
         "bend": "0", "sizes": "", "frame": "", "colourways": "0", "dist": ""}
    pos = []
    i = 0
    while i < len(a):
        if a[i].startswith("--"):
            k = a[i][2:]
            if k in ("wire", "scale"):
                o[k] = True
                i += 1
                continue
            o[k] = a[i + 1]
            i += 2
        else:
            pos.append(a[i])
            i += 1
    o["build"], o["id"], o["out"] = pos[0], pos[1], pos[2]
    return o


def weld_and_shade(ob):
    me = ob.data
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=2e-8)
    bm.to_mesh(me)
    bm.free()
    if me.has_custom_normals:
        bpy.context.view_layer.objects.active = ob
        bpy.ops.mesh.customdata_custom_splitnormals_clear()
    mats = [m.name.split(".")[0] for m in me.materials]
    bm = bmesh.new()
    bm.from_mesh(me)
    for f in bm.faces:
        f.smooth = True
    for e in bm.edges:
        if len(e.link_faces) != 2:
            continue
        f0, f1 = e.link_faces
        key = mats[f0.material_index] if f0.material_index < len(mats) else "default"
        lim = math.radians(SMOOTH_ANGLE.get(key, SMOOTH_ANGLE["default"]))
        if f0.material_index != f1.material_index or e.calc_face_angle(0.0) > lim:
            e.smooth = False
    bm.to_mesh(me)
    bm.free()


def import_lure(path):
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob)
    bpy.ops.import_scene.gltf(filepath=path)
    # Blender 5.x's glTF importer gives imported bones a display shape (an "Icosphere" mesh object, 1 m): not a part
    shapes = {pb.custom_shape for a in bpy.data.objects if a.type == 'ARMATURE' for pb in a.pose.bones
              if pb.custom_shape is not None}
    for ob in shapes:
        bpy.data.objects.remove(ob)
    meshes = [o for o in bpy.data.objects if o.type == 'MESH']
    for ob in meshes:
        weld_and_shade(ob)
    return meshes


def clay_material(name="Clay", grey=0.42):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (grey, grey, grey, 1)
    b.inputs["Roughness"].default_value = 0.48
    b.inputs["Metallic"].default_value = 0.0
    return m


def assign(meshes, mode, finish):
    clay = clay_material()
    cache = {}
    for ob in meshes:
        for i, slot in enumerate(ob.material_slots):
            if slot.material is None:
                continue
            key = slot.material.name.split(".")[0]
            if mode == "clay":
                slot.material = clay
                continue
            if key not in cache:
                cache[key] = lure_mat.make(key, finish)
            slot.material = cache[key]


def skin_soft(manifest):
    """Armature for the soft tails: bones from the manifest (mm, glTF frame of the node), weights by distance along
    the chain (each vertex between two bone heads blends them linearly, smoothed)."""
    bones = manifest.get("bones") or []
    if not bones:
        return None
    by_node = {}
    for b in bones:
        by_node.setdefault(b["node"], []).append(b)
    arms = []
    for node, bl in by_node.items():
        ob = bpy.data.objects.get(node)
        if ob is None:
            continue
        ad = bpy.data.armatures.new(node + "_Rig")
        arm = bpy.data.objects.new(node + "_Rig", ad)
        bpy.context.scene.collection.objects.link(arm)
        arm.parent = ob.parent
        arm.matrix_parent_inverse = Matrix.Identity(4)
        arm.matrix_basis = ob.matrix_basis.copy()
        bpy.context.view_layer.objects.active = arm
        bpy.ops.object.mode_set(mode='EDIT')

        def g2b(p):  # glTF (x, y, z) mm -> Blender (x, -z, y) m in the node's frame
            return Vector((p[0] * 0.001, -p[2] * 0.001, p[1] * 0.001))
        ebs = {}
        for b in bl:
            eb = ad.edit_bones.new(b["name"])
            eb.head = g2b(b["head"])
            eb.tail = g2b(b["tail"])
            if b.get("parent"):
                eb.parent = ebs[b["parent"]]
                eb.use_connect = True
            ebs[b["name"]] = eb
        bpy.ops.object.mode_set(mode='OBJECT')
        weigh_chain(ob, bl)
        mod = ob.modifiers.new("Armature", 'ARMATURE')
        mod.object = arm
        arms.append(arm)
    return arms


def pose_bend(deg):
    """Bends every soft chain sideways (about the lure's up, Blender world Z) by deg per bone: the check that the
    skin's weights follow the bones on every LOD (a part left unweighted stays straight, a torn weight stretches)."""
    if not deg:
        return 0
    n = 0
    for arm in [o for o in bpy.data.objects if o.type == 'ARMATURE']:
        for pb in arm.pose.bones:
            if pb.parent is None:
                continue        # the root bone holds the part on the hook (the game leaves it at rest too)
            # the axis in the bone's rest frame; parents turn about the same world axis, so it stays valid
            axis = (arm.matrix_world.to_3x3() @ pb.bone.matrix_local.to_3x3()).inverted() @ Vector((0, 0, 1))
            pb.rotation_mode = 'QUATERNION'
            pb.rotation_quaternion = Quaternion(axis.normalized(), math.radians(deg))
            n += 1
    bpy.context.view_layer.update()
    print("[lure] bent %d bones by %.1f deg each" % (n, deg))
    return n


def weigh_soft(ob, manifest):
    """(Re)assigns the chain weights of a skinned part, e.g. after its mesh was swapped for a game LOD's."""
    bl = [b for b in manifest.get("bones") or [] if b["node"] == ob.name.split(".")[0]]
    if bl:
        weigh_chain(ob, bl)


def weigh_chain(ob, bl):
    """Weights along a bone chain. Each vertex is placed along the chain by its nearest point on the polyline of the
    bone heads (arc length from the first head; a straight chain gives the plain distance along it, a curled one,
    a twister's tail, follows the curl) and blends the two bones whose middles it lies between (smoothstep), so the
    weights are continuous across every joint. In front of the first bone's middle it is the first bone (the stiff
    front of the body), past the last bone's middle the last.
    Up to 0.5.0 the chain was walked the wrong way (the front of the body went to the last bone, all the rest to the
    first) and the weights jumped at each joint: unseen in a straight pose, torn in a bent one (found in v0.6)."""
    import numpy as np

    def g2b(p):
        return np.array([p[0] * 0.001, -p[2] * 0.001, p[1] * 0.001])
    pts = np.array([g2b(b["head"]) for b in bl] + [g2b(bl[-1]["tail"])])
    seg = pts[1:] - pts[:-1]
    slen = np.linalg.norm(seg, axis=1)
    cum = np.concatenate([[0.0], np.cumsum(slen)])
    mid = (cum[:-1] + cum[1:]) / 2
    names = [b["name"] for b in bl]
    groups = {n: (ob.vertex_groups.get(n) or ob.vertex_groups.new(name=n)) for n in names}
    nvert = len(ob.data.vertices)
    for g in groups.values():
        g.remove(list(range(nvert)))
    co = np.empty(nvert * 3)
    ob.data.vertices.foreach_get("co", co)
    co = co.reshape(-1, 3)
    # nearest point on every segment (the first and last run on beyond their ends)
    rel = co[:, None, :] - pts[None, :-1, :]
    u = (rel * seg[None]).sum(-1) / np.maximum(slen ** 2, 1e-12)
    lo = np.where(np.arange(len(seg)) == 0, -np.inf, 0.0)
    hi = np.where(np.arange(len(seg)) == len(seg) - 1, np.inf, 1.0)
    u = np.clip(u, lo[None], hi[None])
    d = np.linalg.norm(rel - u[..., None] * seg[None], axis=-1)
    k = d.argmin(1)
    t = cum[k] + u[np.arange(nvert), k] * slen[k]
    W = np.zeros((nvert, len(names)))
    W[t <= mid[0], 0] = 1.0
    W[t >= mid[-1], -1] = 1.0
    for b in range(len(names) - 1):
        sel = (t > mid[b]) & (t < mid[b + 1])
        if b == 0:
            sel &= t > mid[0]
        x = (t[sel] - mid[b]) / max(mid[b + 1] - mid[b], 1e-12)
        sm = x * x * (3 - 2 * x)
        W[sel, b], W[sel, b + 1] = 1 - sm, sm
    for b, n in enumerate(names):
        for w in np.unique(np.round(W[:, b], 4)):
            if w <= 0:
                continue
            idx = np.nonzero(np.round(W[:, b], 4) == w)[0].tolist()
            groups[n].add(idx, float(w), 'REPLACE')


def scale_mat():
    """A cutting-mat grid: 1 mm lines, heavier every 10 mm (object space, metres)."""
    m = bpy.data.materials.new("ScaleGrid")
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    tc = nt.nodes.new('ShaderNodeTexCoord')
    sep = nt.nodes.new('ShaderNodeSeparateXYZ')
    nt.links.new(tc.outputs['Object'], sep.inputs[0])

    def lines(period, width):
        outs = []
        for ax in ('X', 'Y'):
            mul = nt.nodes.new('ShaderNodeMath')
            mul.operation = 'MULTIPLY'
            mul.inputs[1].default_value = 1.0 / period
            nt.links.new(sep.outputs[ax], mul.inputs[0])
            fr = nt.nodes.new('ShaderNodeMath')
            fr.operation = 'PINGPONG'
            fr.inputs[1].default_value = 0.5
            nt.links.new(mul.outputs[0], fr.inputs[0])
            lt = nt.nodes.new('ShaderNodeMath')
            lt.operation = 'LESS_THAN'
            lt.inputs[1].default_value = width / period
            nt.links.new(fr.outputs[0], lt.inputs[0])
            outs.append(lt)
        mx = nt.nodes.new('ShaderNodeMath')
        mx.operation = 'MAXIMUM'
        nt.links.new(outs[0].outputs[0], mx.inputs[0])
        nt.links.new(outs[1].outputs[0], mx.inputs[1])
        return mx
    fine = lines(0.001, 0.00004)
    big = lines(0.01, 0.00012)
    mix1 = nt.nodes.new('ShaderNodeMix')
    mix1.data_type = 'RGBA'
    mix1.inputs['A'].default_value = (0.11, 0.24, 0.17, 1)
    mix1.inputs['B'].default_value = (0.42, 0.55, 0.46, 1)
    nt.links.new(fine.outputs[0], mix1.inputs['Factor'])
    mix2 = nt.nodes.new('ShaderNodeMix')
    mix2.data_type = 'RGBA'
    nt.links.new(mix1.outputs['Result'], mix2.inputs['A'])
    mix2.inputs['B'].default_value = (0.85, 0.9, 0.86, 1)
    nt.links.new(big.outputs[0], mix2.inputs['Factor'])
    nt.links.new(mix2.outputs['Result'], b.inputs['Base Color'])
    b.inputs['Roughness'].default_value = 0.7
    return m


def bounds(obs):
    lo = Vector((1e9, 1e9, 1e9))
    hi = -lo
    for ob in obs:
        if ob.type != 'MESH':
            continue
        dg = bpy.context.evaluated_depsgraph_get()
        ev = ob.evaluated_get(dg)
        me = ev.to_mesh()
        mw = ob.matrix_world
        for v in me.vertices:
            w = mw @ v.co
            lo = Vector(map(min, lo, w))
            hi = Vector(map(max, hi, w))
        ev.to_mesh_clear()
    return lo, hi


def fit_distance(obs, target, d, up, lens, aspect, margin=1.1, radius=None):
    """Distance at which everything (or a sphere of `radius` round target) fits the frame from direction d."""
    d = Vector(d).normalized()
    upv = Vector(up)
    f = -d
    right = f.cross(upv).normalized()
    u = right.cross(f).normalized()
    sensor = 36.0
    tan_h = (sensor / 2) / lens
    tan_v = tan_h * aspect
    if radius is not None:
        return radius * margin / tan_v + radius
    best = 0.0
    dg = bpy.context.evaluated_depsgraph_get()
    for ob in obs:
        if ob.type != 'MESH':
            continue
        ev = ob.evaluated_get(dg)
        me = ev.to_mesh()
        mw = ob.matrix_world
        vs = me.vertices
        for vi in range(0, len(vs), 3):
            v = vs[vi]
            p = mw @ v.co - target
            x, y, z = p.dot(right), p.dot(u), p.dot(d)
            best = max(best, z + abs(x) * margin / tan_h, z + abs(y) * margin / tan_v)
        ev.to_mesh_clear()
    return best


def main():
    o = args()
    path = o.get("glb") or os.path.join(o["build"], o["id"] + ".glb")
    manifest = json.load(open(os.path.join(o["build"], o["id"] + ".json"), encoding="utf-8"))
    spec_finish = {}
    colourways = []
    sp = o.get("spec")
    if sp:
        spec = json.load(open(sp, encoding="utf-8"))
        spec_finish = spec.get("finish", {})
        if o["colourways"] != "0":
            # a series' size: every colourway shot with the same camera, prefix cw_<key>_
            colourways = [(c["key"], c["finish"]) for c in spec.get("colourways", [])]
    meshes = import_lure(path)
    hide = set(filter(None, o["hide"].split(",")))
    for ob in meshes:
        if ob.name.split(".")[0] in hide:
            ob.hide_render = True
    yaw = float(o["yaw"])
    if yaw:
        # pose the hinged segments (Seg1, Seg2, ...: hinge axis = the node's local glTF Y = Blender local Z)
        for ob in bpy.data.objects:
            nm = ob.name.split(".")[0]
            if nm.startswith("Seg") and nm[3:].isdigit() and int(nm[3:]) > 0:
                ob.rotation_mode = 'XYZ'
                ob.rotation_euler[2] += math.radians(yaw)
        bpy.context.view_layer.update()
    if o["mode"] != "game":     # game: the GLB's own (baked) materials, as the game will show them
        assign(meshes, o["mode"], spec_finish)
    arms = skin_soft(manifest) if o["mode"] == "mat" or o["export"] else None
    pose_bend(float(o["bend"]))
    rx, ry = (int(v) for v in o["res"].split("x"))
    setup_render(int(o["samples"]), (rx, ry))
    if o["floor"] is not None:
        set_floor(float(o["floor"]))
    sc = bpy.context.scene
    # clear parts: rays through glass see the camera's backdrop (as on a product table), not the dark lower world
    wnt = sc.world.node_tree
    lp = next(n for n in wnt.nodes if n.type == 'LIGHT_PATH')
    mixn = next(n for n in wnt.nodes if n.type == 'MIX_SHADER')
    mx = wnt.nodes.new('ShaderNodeMath')
    mx.operation = 'MAXIMUM'
    wnt.links.new(lp.outputs['Is Camera Ray'], mx.inputs[0])
    wnt.links.new(lp.outputs['Is Transmission Ray'], mx.inputs[1])
    wnt.links.new(mx.outputs[0], mixn.inputs['Fac'])
    sc.cycles.transmission_bounces = 12
    sc.cycles.transparent_max_bounces = 16
    if o["wire"]:
        wm = clay_material("Wire", 0.03)
        for ob in meshes:
            mod = ob.modifiers.new("wire", 'WIREFRAME')
            mod.thickness = 0.000012
            mod.use_replace = False
            mod.material_offset = len(ob.material_slots)
            ob.data.materials.append(wm)
    vis = [m for m in meshes if not m.hide_render]
    lo, hi = bounds(vis)
    centre = (lo + hi) / 2
    print("[lure] %s %d objects, %d tris, bounds %s .. %s mm" % (
        o["id"], len(meshes), sum(len(m.data.polygons) for m in meshes),
        tuple(round(v * 1000, 1) for v in lo), tuple(round(v * 1000, 1) for v in hi)))
    if o["scale"]:
        bpy.ops.mesh.primitive_plane_add(size=0.4, location=(centre.x, centre.y, lo.z - 0.0002))
        pl = bpy.context.active_object
        pl.data.materials.append(scale_mat())
        pl.location.x = round(centre.x, 2)
        pl.location.y = round(centre.y, 2)
    st = Studio()
    lens = 100.0
    for v in [v for v in o["views"].split(",") if v]:
        if v.startswith("macro:"):
            _, nm, tgt, dd, r = v.split(":")
            ob = bpy.data.objects.get(tgt)
            if ob is None:
                print("[lure] no object", tgt)
                continue
            if ob.type == 'MESH':
                l2, h2 = bounds([ob])
                target = (l2 + h2) / 2
            else:
                target = ob.matrix_world.translation.copy()
            d = Vector([float(t) for t in dd.split("/")])
            up = (0, 0, 1) if abs(d.normalized().z) < 0.95 else (-1, 0, 0)
            dist = fit_distance(vis, target, d, up, lens, ry / rx, radius=float(r) * 0.001)
            st.shoot(os.path.join(o["out"], "%s%s.png" % (o["prefix"], nm)), target * 1000, d, dist, lens, up)
            continue
        d, up = VIEWS[v]
        if o["sizes"]:
            # game-distance check: the lure as many pixels wide as the game shows it (no denoiser: it smears the
            # few pixels the game would alias; the game's TAA is closer to plain supersampling)
            sc.cycles.use_denoising = False
            # transparent film: lure_lodcheck takes the outline from the alpha (a silver body the backdrop's grey
            # fooled a colour threshold) and lays the pixels over the grey itself
            sc.render.film_transparent = True
            sc.render.image_settings.color_mode = 'RGBA'
            # one frame for every level: the hero's render writes its centre and distance (--frame FILE), the
            # levels' renders read them, so a level whose bounds differ by a hair is not framed a pixel apart (the
            # outline check counted that shift as error)
            fc, fd = centre, fit_distance(vis, centre, d, up, lens, ry / rx)
            if o["frame"]:
                if os.path.exists(o["frame"]):
                    fr = json.load(open(o["frame"])).get(v)
                    if fr:
                        fc, fd = Vector(fr["centre"]), fr["dist"]
                else:
                    json.dump({v: {"centre": list(fc), "dist": fd}}, open(o["frame"], "w"))
            for w in (int(t) for t in o["sizes"].split(",")):
                sc.render.resolution_x, sc.render.resolution_y = w, max(8, int(round(w * ry / rx)))
                st.shoot(os.path.join(o["out"], "%s%s_%d.png" % (o["prefix"], v, w)), fc * 1000, d, fd, lens, up)
            continue
        # --dist M: a fixed camera distance (the sizes of a series side by side at one scale)
        dist = float(o["dist"]) if o["dist"] else fit_distance(vis, centre, d, up, lens, ry / rx)
        if colourways:
            for key, fin in colourways:
                assign(meshes, "mat", fin)
                st.shoot(os.path.join(o["out"], "%scw_%s_%s.png" % (o["prefix"], key, v)), centre * 1000, d, dist,
                         lens, up)
            continue
        st.shoot(os.path.join(o["out"], "%s%s.png" % (o["prefix"], v)), centre * 1000, d, dist, lens, up)
    if o["blend"]:
        bpy.ops.wm.save_as_mainfile(filepath=o["blend"])
    if o["export"]:
        bpy.ops.export_scene.gltf(filepath=o["export"], export_format='GLB', export_extras=True,
                                  export_skins=True, export_apply=False, export_yup=True)
        print("[lure] exported", o["export"])


if __name__ == "__main__":
    main()

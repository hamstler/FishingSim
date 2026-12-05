"""Exports the user's posed Meshy angler with his rod and reel (Wedkarstwo/Retrieve/*.blend) for the game: run in
Blender.

    blender -b Spinning-Retrieve-v3.blend --python tools/assets/retrieve_export.py -- OUT.glb [body_tris] [part_tris]

(body_tris: the body without the arms; the forearms and hands keep their full detail)

- the finger curl shape key is baked in, the pose becomes the rest pose (the game turns bones from it: identity = the
  user's retrieve pose), the body is decimated to body_tris (60k) with its skin kept;
- the rod and the reel keep their hierarchy (Kolowrotek/Rotor, /Korba, /Szpula, Kablak, Galka-korby, Wedka/Szczytowka,
  Chwyt-dloni ...) so the game can turn the rotor and the crank, slide the spool and swing the bail; very dense parts are
  decimated to part_tris (3000) each.
"""
import bpy
import sys

argv = sys.argv[sys.argv.index("--") + 1:]
OUT = argv[0]
BODY = int(argv[1]) if len(argv) > 1 else 60000
PART = int(argv[2]) if len(argv) > 2 else 3000

arm = next(o for o in bpy.data.objects if o.type == "ARMATURE")
body = next(o for o in bpy.data.objects if o.type == "MESH" and o.parent == arm)
equip = next(o for o in bpy.data.objects if o.name.endswith("Retrieve equipment"))
ctx = bpy.context
for o in ctx.scene.objects:
    o.hide_set(False)
    o.hide_viewport = False


def apply_mod(obj, mod):
    with ctx.temp_override(object=obj, active_object=obj, selected_objects=[obj]):
        bpy.ops.object.modifier_apply(modifier=mod.name)


# ---- the body: shape keys baked (the finger curl at its value), the pose applied and made the rest pose
if body.data.shape_keys:
    body.shape_key_add(name="__mix", from_mix=True)
    keys = body.data.shape_keys.key_blocks
    mix = keys["__mix"]
    co = [v.co.copy() for v in mix.data]
    for k in list(keys):
        body.shape_key_remove(k)
    for v, c in zip(body.data.vertices, co):
        v.co = c
armmod = next(m for m in body.modifiers if m.type == "ARMATURE")
name = armmod.name
apply_mod(body, armmod)                                   # the mesh now in the pose
# the pose becomes the rest pose: every edit bone set to its posed matrix, the pose cleared
posed = {pb.name: pb.matrix.copy() for pb in arm.pose.bones}
ctx.view_layer.objects.active = arm
arm.select_set(True)
bpy.ops.object.mode_set(mode="EDIT")
for eb in arm.data.edit_bones:
    eb.matrix = posed[eb.name]
# a twist bone half way down each forearm (the rig had none: the hand's turn about the forearm all fell on one joint
# and the sleeve flattened like a sweet wrapper; the game shares the turn between the forearm and this bone)
forearms = {}
for side in ("Left", "Right"):
    fa, hand = arm.data.edit_bones.get(side + "ForeArm"), arm.data.edit_bones.get(side + "Hand")
    if fa is None or hand is None:
        continue
    tw = arm.data.edit_bones.new(side + "ForeArmTwist")
    tw.head = fa.head.lerp(hand.head, 0.5)
    tw.tail = hand.head.copy()
    tw.roll = fa.roll
    tw.parent = fa
    tw.use_connect = False
    forearms[side] = (fa.head.copy(), hand.head.copy())
bpy.ops.object.mode_set(mode="OBJECT")
from mathutils import Matrix
for pb in arm.pose.bones:
    pb.matrix_basis = Matrix.Identity(4)
# the forearm's skin shared out: from the elbow (all ForeArm) to the wrist (all the twist bone)
to_arm = arm.matrix_world.inverted() @ body.matrix_world
for side, (elbow, wrist) in forearms.items():
    fg = body.vertex_groups.get(side + "ForeArm")
    if fg is None:
        continue
    tg = body.vertex_groups.new(name=side + "ForeArmTwist")
    seg = wrist - elbow
    length2 = max(seg.length_squared, 1e-8)
    for v in body.data.vertices:
        w = next((e.weight for e in v.groups if e.group == fg.index), 0.0)
        if w <= 0.0:
            continue
        t = max(0.0, min(1.0, (to_arm @ v.co - elbow).dot(seg) / length2))
        s_ = max(0.0, min(1.0, (t - 0.15) / 0.75))
        share = w * s_ * s_ * (3 - 2 * s_)
        if share > 0.001:
            fg.add([v.index], w - share, "REPLACE")
            tg.add([v.index], share, "REPLACE")
m = body.modifiers.new(name, "ARMATURE")
m.object = arm
tris = sum(len(p.vertices) - 2 for p in body.data.polygons)
# the forearms and hands (what the player sees of himself) keep their scanned detail, the upper arms half of it; only
# the rest of the body, hardly seen from his own eyes, comes down to BODY triangles (a uniform cut to 60k left the
# hands faceted and blurred, the user found them too coarse)
detail = body.vertex_groups.new(name="detail")
names = {g.index: g.name for g in body.vertex_groups}
arm_tris = 0
for v in body.data.vertices:
    w = 0.0
    for e in v.groups:
        n = names.get(e.group, "")
        if "ForeArm" in n or "Hand" in n:
            w += e.weight
        elif n in ("LeftArm", "RightArm"):
            w += 0.5 * e.weight
    if w > 0.02:
        detail.add([v.index], min(1.0, w), "REPLACE")
gi = detail.index
kept = {v.index for v in body.data.vertices for e in v.groups if e.group == gi and e.weight > 0.5}
arm_tris = sum(len(p.vertices) - 2 for p in body.data.polygons if all(i in kept for i in p.vertices))
print("RETRIEVE arms keep", arm_tris, "of", tris)
if tris > BODY + arm_tris:
    d = body.modifiers.new("dec", "DECIMATE")
    d.ratio = (BODY + arm_tris) / tris
    d.vertex_group = "detail"
    d.vertex_group_factor = 8.0
    d.invert_vertex_group = True      # weight 1 = kept (tested: without the inversion the arms went first)
    with ctx.temp_override(object=body, active_object=body, selected_objects=[body]):
        bpy.ops.object.modifier_move_to_index(modifier="dec", index=0)
    apply_mod(body, d)
body.vertex_groups.remove(body.vertex_groups["detail"])   # not a bone: kept out of the skin
body.name = "Angler"

# ---- the rod and reel: dense parts decimated
for o in [o for o in bpy.data.objects if o.type == "MESH" and o is not body]:
    t = sum(len(p.vertices) - 2 for p in o.data.polygons)
    if t > PART:
        d = o.modifiers.new("dec", "DECIMATE")
        d.ratio = PART / t
        apply_mod(o, d)

for o in ctx.scene.objects:
    o.select_set(False)
keep = [arm, body, equip] + [o for o in bpy.data.objects if o.parent and (o.parent == equip or o.parent.name.startswith(("Kolowrotek", "Wedka")))]
for o in bpy.data.objects:
    if o in keep or any(o == k for k in keep):
        o.select_set(True)
# every descendant of the equipment
def walk(o):
    o.select_set(True)
    for c in o.children:
        walk(c)
walk(equip)
walk(arm)
bpy.ops.export_scene.gltf(filepath=OUT, use_selection=True, export_format="GLB", export_apply=False, export_skins=True,
                          export_animations=False, export_morph=False, export_yup=True, export_image_format="AUTO")
print("RETRIEVE exported", OUT, "body tris", sum(len(p.vertices) - 2 for p in body.data.polygons))

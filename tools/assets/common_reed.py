"""Common reed (Phragmites australis, trzcina pospolita): one clump for Fishfold's shores, in three levels of detail.

    blender -b --python tools/assets/common_reed.py [-- OUT.glb]

Run from the repository root; writes assets/models/plants/common_reed.glb (or OUT.glb). The clump is planned once
(seeded, so every run gives the same file) and built three times from the same plan, so the levels swap without a jump:

- ReedNear (~12k triangles): eleven culms 1.2-2.9 m on a ~0.3 m rootstock, jointed (a swollen dark node and the leaf
  sheath's rim at every node, internodes longer up the culm), two ranks of long narrow leaves (a folded blade with a
  midrib, widest a quarter up, arching out and down, twisting, some with dry tips), withered blades hanging at the
  foot, feathery purple-brown plumes (a nodding rachis with whorls of ascending branches, each carrying spikelets
  that fade from dark purple to silvery-pink hairs), two young culms without plumes and one pale last-year culm.
- ReedMid (~2.7k): the same culms with fewer sides and rings, flat leaves, each plume branch a feather-shaped fan.
- ReedFar (~0.3k): three-sided culms, two-row leaves, plumes of a few fans; thicker so they do not fall apart into
  single pixels in the distance.

No pictures: every vertex carries its colour, so the game draws all three with one simple opaque two-sided shader
(Unity: FS/Plant, Built-in pipeline; any lit vertex-colour shader with Cull Off works). COLOR_0: rgb = linear albedo,
a = stiffness (1 rooted .. 0 free): FS/Plant moves a vertex by (1 - a) with the foliage wind (_FoliageWind,
_FoliageTime), so the culms bend from the root up and the leaf tips stream further. Normals lean up so both faces of a
blade light alike. Metres, Y up (glTF), the rootstock's middle at the origin, the water line wherever the game puts it.
"""
import sys
from math import cos, sin, pi, sqrt
from pathlib import Path
from random import Random

import bpy
from mathutils import Vector, Matrix

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = Path(argv[0]) if argv else Path.cwd() / "assets/models/plants/common_reed.glb"

UP = Vector((0, 0, 1))
SWAY_HEIGHT = 3.0          # a vertex this high (m) is free to move fully
CULMS = 11
SHADE_LOW, SHADE_HEIGHT = 0.45, 1.7   # how much darker the foot of the clump is, and up to what height (m)


def lin(r, g, b):
    """sRGB 0-255 -> linear 0-1."""
    def one(c):
        c /= 255.0
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    return (one(r), one(g), one(b))


def mix(a, b, t):
    return tuple(x + (y - x) * t for x, y in zip(a, b))


def shade(c, f):
    return tuple(min(1.0, x * f) for x in c)


# colours (sRGB picked against photographs of late-summer reed beds and toned to the game's bright daylight, stored
# linear; the lower bed is darkened further by SHADE_LOW in Builder.point)
BASE_MUD = lin(70, 62, 44)        # the foot, under water and in mud
STRAW = lin(140, 124, 82)        # old sheaths on the lower culm
CULM = lin(92, 112, 54)          # green culm / sheaths higher up
PEDUNCLE = lin(120, 116, 68)      # the bare top internode under the plume
NODE = lin(70, 58, 38)            # the dark swollen node
SHEATH_RIM = lin(130, 122, 80)   # the sheath's pale rim just above the node
LEAF = lin(60, 88, 48)           # grey-green blade
LEAF_LIGHT = lin(80, 106, 58)    # midrib / young blade
LEAF_DRY = lin(140, 118, 74)      # dry tip
DEAD_LEAF = lin(130, 110, 74)     # withered blade at the foot
OLD = lin(132, 124, 102)          # last year's culm, bleached
OLD_PLUME = lin(140, 128, 114)
RACHIS = lin(76, 60, 48)
SPIKE_DARK = lin(62, 42, 52)      # purple-brown spikelet
SPIKE_MID = lin(90, 70, 80)
SPIKE_HAIR = lin(124, 112, 114)   # silky hairs, silvery pink


class Culm:
    pass


def plan():
    rng = Random(1907)
    culms = []
    young = {3, 8}
    dead = 6
    for i in range(CULMS):
        c = Culm()
        c.rng = Random(4000 + i * 37)
        c.kind = "dead" if i == dead else "young" if i in young else "flower"
        ang = i * 2.39996 + rng.uniform(-0.35, 0.35)
        r = 0.02 + 0.13 * sqrt((i + 0.5) / CULMS) * rng.uniform(0.8, 1.15)
        c.base = Vector((r * cos(ang), r * sin(ang), 0.0))
        outward = Vector((cos(ang), sin(ang), 0.0))
        side = Vector((-outward.y, outward.x, 0.0))
        c.lean = (outward + side * rng.uniform(-0.6, 0.6)).normalized()
        centre = 1.0 - r / 0.16                                    # inner culms grow taller
        if c.kind == "young":
            c.height = rng.uniform(1.2, 1.6)
        elif c.kind == "dead":
            c.height = 2.25
        else:
            c.height = 1.75 + 1.05 * max(0.0, min(1.0, 0.35 + 0.65 * centre)) * rng.uniform(0.82, 1.08)
        c.height = min(c.height, 2.9)
        c.tilt = rng.uniform(0.02, 0.07) * (0.6 + 1.2 * r / 0.15)
        c.bend = rng.uniform(0.05, 0.14) * (1.4 if c.kind == "dead" else 1.0)
        c.radius = 0.0045 + 0.0035 * (c.height - 1.2) / 1.7 + rng.uniform(-0.0005, 0.0005)
        # internodes lengthen up the culm; the top one (the peduncle) is the longest
        n = 7 + int(c.height * 2.0)
        lengths = [1.11 ** k for k in range(n)]
        lengths[-1] *= 2.1
        total = sum(lengths)
        f, c.nodes = 0.0, []
        for L in lengths[:-1]:
            f += L / total
            c.nodes.append(f)
        c.phi = rng.uniform(0, 2 * pi)                             # first leaf's side
        # leaves: one per node, alternating sides
        c.leaves = []
        for k, t in enumerate(c.nodes):
            z = t * c.height
            if c.kind == "dead":
                if k < 2 or c.rng.random() < 0.6:
                    continue
                c.leaves.append(dict(t=t, phi=c.phi + k * pi + c.rng.uniform(-0.4, 0.4), dead=True,
                                     length=c.rng.uniform(0.12, 0.26), width=0.008, pitch=c.rng.uniform(0.5, 0.9),
                                     droop=c.rng.uniform(1.8, 2.4), twist=c.rng.uniform(-2.5, 2.5)))
                continue
            if z < 0.28:
                continue
            low = z < 0.22 * c.height + 0.25
            if low:                                                # the lowest leaves have withered
                if c.rng.random() < 0.55:
                    c.leaves.append(dict(t=t, phi=c.phi + k * pi + c.rng.uniform(-0.5, 0.5), dead=True,
                                         length=c.rng.uniform(0.14, 0.3), width=0.009, pitch=c.rng.uniform(0.5, 0.9),
                                         droop=c.rng.uniform(1.7, 2.5), twist=c.rng.uniform(-2.0, 2.0)))
                continue
            pos = (t - 0.2) / 0.8
            length = (0.26 + 0.24 * sin(pi * min(1.0, pos * 1.1)) ** 0.6) * (c.height / 2.4) ** 0.5
            if k == len(c.nodes) - 1:
                length *= 0.7                                      # the flag leaf
            c.leaves.append(dict(t=t, phi=c.phi + k * pi + c.rng.uniform(-0.35, 0.35) + k * 0.12, dead=False,
                                 length=length * c.rng.uniform(0.85, 1.12),
                                 width=c.rng.uniform(0.010, 0.0135) * (0.85 + 0.3 * sin(pi * pos)),
                                 pitch=c.rng.uniform(0.5, 0.85), droop=c.rng.uniform(0.8, 1.4) * (0.5 + length),
                                 twist=c.rng.uniform(-1.4, 1.4), dry=c.rng.random() < 0.35))
        # the plume
        c.plume = None
        if c.kind != "young":
            p = dict()
            p["length"] = (0.28 + 0.14 * (c.height - 1.7) / 1.2) * c.rng.uniform(0.92, 1.1)
            p["nod"] = c.rng.uniform(0.35, 0.6) * (1.4 if c.kind == "dead" else 1.0)
            p["nod_dir"] = (c.lean + side * c.rng.uniform(-0.5, 0.5)).normalized()
            branches = []
            levels = 12
            for m in range(levels):
                v = 0.03 + 0.92 * m / levels + c.rng.uniform(-0.02, 0.02)
                count = 3 if m < 5 else 2
                for b in range(count):
                    branches.append(dict(
                        v=v, phi=c.rng.uniform(0, 2 * pi) if b == 0 else branches[-1]["phi"] + 2 * pi / count
                        + c.rng.uniform(-0.5, 0.5),
                        length=p["length"] * (0.55 - 0.42 * v) * c.rng.uniform(0.8, 1.15),
                        rise=c.rng.uniform(0.3, 0.5), droop=c.rng.uniform(0.2, 0.45), seed=c.rng.randrange(1 << 30)))
            p["branches"] = branches
            c.plume = p
        culms.append(c)
    return culms


class Builder:
    def __init__(self, lod):
        self.lod = lod                    # 0 near, 1 mid, 2 far
        self.thick = (1.0, 1.4, 2.3)[lod]
        self.v, self.n, self.c, self.f = [], [], [], []

    def point(self, p, n, col, extra=0.0):
        s = min(1.0, max(0.0, p.z / SWAY_HEIGHT)) ** 1.5 + extra
        self.v.append(p.copy())
        n = n.normalized() if n.length > 1e-6 else UP.copy()
        self.n.append(n)
        f = 1.0 - SHADE_LOW * max(0.0, 1.0 - p.z / SHADE_HEIGHT) ** 1.5   # the bed's own shade low down
        self.c.append((*(x * f for x in col), 1.0 - min(1.0, max(0.0, s))))
        return len(self.v) - 1

    def tube(self, path, radii, cols, sides, extra=None):
        """Rings round a path, closed side faces (open ends: the ends are never seen)."""
        start = len(self.v)
        for j, (p, r, col) in enumerate(zip(path, radii, cols)):
            axis = (path[min(j + 1, len(path) - 1)] - path[max(j - 1, 0)]).normalized()
            u = axis.cross(Vector((0.31, 0.9, 0.1))).normalized()
            w = axis.cross(u)
            for i in range(sides):
                a = 2 * pi * i / sides
                d = cos(a) * u + sin(a) * w
                self.point(p + d * r * self.thick, d + UP * 0.15, col, extra[j] if extra else 0.0)
            if j:
                for i in range(sides):
                    a = start + (j - 1) * sides + i
                    b = start + (j - 1) * sides + (i + 1) % sides
                    self.f.append((a, b, b + sides, a + sides))

    def mesh(self, name, material):
        me = bpy.data.meshes.new(name)
        me.from_pydata([tuple(p) for p in self.v], [], self.f)
        me.update()
        me.materials.append(material)
        attr = me.color_attributes.new(name="Col", type="FLOAT_COLOR", domain="POINT")
        attr.data.foreach_set("color", [x for c in self.c for x in c])
        me.color_attributes.active_color = attr
        me.normals_split_custom_set_from_vertices([tuple(n) for n in self.n])
        obj = bpy.data.objects.new(name, me)
        bpy.context.collection.objects.link(obj)
        me.calc_loop_triangles()
        print(f"{name}: {len(me.loop_triangles)} triangles, {len(self.v)} vertices")
        return obj


def stalk(c, t):
    return c.base + UP * (c.height * t) + c.lean * (c.height * (c.tilt * t + c.bend * t ** 1.7))


def stalk_dir(c, t):
    return (stalk(c, min(1.0, t + 0.01)) - stalk(c, max(0.0, t - 0.01))).normalized()


def culm_colour(c, t):
    z = t * c.height
    if c.kind == "dead":
        return mix(BASE_MUD, OLD, min(1.0, z / 0.3))
    if z < 0.3:
        return mix(BASE_MUD, STRAW, z / 0.3)
    if t < 0.3:
        return mix(STRAW, CULM, min(1.0, (z - 0.3) / (0.3 * c.height)))
    if t > c.nodes[-1]:
        return mix(CULM, PEDUNCLE, (t - c.nodes[-1]) / (1.0 - c.nodes[-1]))
    return CULM


def build_culm(b, c):
    rings, radii, cols = [], [], []

    def ring(t, r, col):
        rings.append(stalk(c, t)); radii.append(r); cols.append(col)

    def radius(t):
        return c.radius * (1.0 - 0.55 * t)

    if b.lod == 0:
        ring(0.0, radius(0), culm_colour(c, 0))
        for t in c.nodes:
            dz = 1.0 / c.height
            ring(t - 0.01 * dz, radius(t), culm_colour(c, t))
            ring(t, radius(t) * 1.3, mix(shade(NODE, 1.3) if c.kind == "dead" else NODE, culm_colour(c, t), 0.25))
            rim = SHEATH_RIM if c.kind != "dead" else shade(OLD, 1.05)
            ring(t + 0.012 * dz, radius(t) * 1.1, mix(rim, culm_colour(c, t), 0.4))
        ring(1.0, radius(1.0), culm_colour(c, 1.0))
        sides = 5
    elif b.lod == 1:
        ring(0.0, radius(0), culm_colour(c, 0))
        for k, t in enumerate(c.nodes):
            if k % 2 == 1:
                ring(t, radius(t) * 1.15, mix(NODE, culm_colour(c, t), 0.5))
        ring(1.0, radius(1.0), culm_colour(c, 1.0))
        sides = 4
    else:
        for t in (0.0, 0.5, 1.0):
            ring(t, radius(t), culm_colour(c, t))
        sides = 3
    b.tube(rings, radii, cols, sides)


def build_leaf(b, c, leaf):
    t = leaf["t"]
    root = stalk(c, t) + stalk_dir(c, t) * 0.02
    axis = stalk_dir(c, t)
    out = Vector((cos(leaf["phi"]), sin(leaf["phi"]), 0.0))
    out = (out - axis * out.dot(axis)).normalized()
    rows = (7, 4, 2)[b.lod]
    L = leaf["length"]
    width = leaf["width"] * (1.0, 1.5, 2.2)[b.lod]
    dead = leaf["dead"]
    base_col = DEAD_LEAF if dead else mix(LEAF, LEAF_LIGHT, c.rng.random() * 0.25)
    if c.kind == "dead":
        base_col = shade(OLD, 0.97)
    p = root.copy()
    pts = []
    for j in range(rows + 1):
        u = j / rows
        ang = leaf["pitch"] + leaf["droop"] * u ** 1.4      # from vertical, growing as the blade arches over
        d = (axis * cos(ang) + out * sin(ang)).normalized()
        if j:
            p = p + d * (L / rows)
        pts.append((u, p.copy(), d))
    first = None
    for j, (u, p, d) in enumerate(pts):
        side = d.cross(out if abs(d.dot(out)) < 0.95 else UP).normalized()
        tw = leaf["twist"] * u * u
        side = Matrix.Rotation(tw, 3, d) @ side
        upper = side.cross(d).normalized()
        if upper.z < 0:
            upper = -upper
        w = width * min(1.0, 0.45 + 0.55 * u / 0.18) * max(0.0, 1.0 - max(0.0, (u - 0.25) / 0.75) ** 1.5)
        if j == rows:
            w = 0.0
        col = base_col
        if not dead and leaf.get("dry") and u > 0.8:
            col = mix(base_col, LEAF_DRY, (u - 0.8) / 0.2)
        n = (upper + UP * 1.0).normalized()
        extra = 0.14 * u * u * (L / 0.4)
        if b.lod == 0:
            fold = upper * (w * 0.35)
            row = [b.point(p - side * w + fold, n, shade(col, 0.92), extra),
                   b.point(p, n, mix(col, LEAF_LIGHT, 0.35) if not dead else col, extra),
                   b.point(p + side * w + fold, n, shade(col, 0.92), extra)]
        else:
            row = [b.point(p - side * w, n, col, extra), b.point(p + side * w, n, col, extra)]
        if first is not None:
            if b.lod == 0:
                a0, a1, a2 = first
                b0, b1, b2 = row
                if j == rows:
                    b.f.extend(((a0, b1, a1), (a1, b1, a2)))
                else:
                    b.f.extend(((a0, b0, b1, a1), (a1, b1, b2, a2)))
            else:
                a0, a1 = first
                b0, b1 = row
                b.f.append((a0, b0, b1, a1) if j < rows else (a0, b0, a1))
        first = row


def rachis(c, v):
    p = c.plume
    top = stalk(c, 1.0)
    d = stalk_dir(c, 1.0)
    return top + d * (p["length"] * v) + p["nod_dir"] * (p["length"] * p["nod"] * v * v) - UP * (
        p["length"] * 0.12 * p["nod"] * v ** 3)


def build_plume(b, c):
    """A nodding panicle: whorls of branches hugging the rachis, each a chain of spikelet tufts (a dark purple
    base fading to silvery hairs at the tip), crossed in pairs so the plume stays full from every side."""
    p = c.plume
    dead = c.kind == "dead"
    lo, mid, hi = (shade(OLD_PLUME, 0.78), OLD_PLUME, shade(OLD_PLUME, 1.1)) if dead else (SPIKE_DARK, SPIKE_MID, SPIKE_HAIR)
    if b.lod < 2:
        vs = [0, 0.25, 0.5, 0.75, 1.0] if b.lod == 0 else [0, 0.5, 1.0]
        b.tube([rachis(c, v) for v in vs], [0.0022 * (1 - 0.7 * v) for v in vs],
               [mix(PEDUNCLE if not dead else OLD, RACHIS, v) for v in vs], 4 if b.lod == 0 else 3,
               [0.03 * v for v in vs])
    if b.lod == 2:
        # far: the plume's outline as four crossed feathers along the rachis
        for k in range(4):
            v = 0.12 + 0.24 * k
            at = rachis(c, v)
            d = (rachis(c, min(1.0, v + 0.05)) - rachis(c, max(0.0, v - 0.05))).normalized()
            feather(b, at, (d + p["nod_dir"] * 0.35).normalized(), p["length"] * (0.5 - 0.1 * k),
                    p["length"] * (0.13 - 0.02 * k), k * 0.8, mix(lo, mid, 0.3), mix(mid, hi, 0.6), 0.03 + 0.05 * v)
        return
    branches = p["branches"]
    tufts, size = {0: (6, 1.0), 1: (3, 1.6)}[b.lod]
    if b.lod == 1:
        branches = branches[::2]
    for br in branches:
        rng = Random(br["seed"])
        root = rachis(c, br["v"])
        axis = (rachis(c, min(1.0, br["v"] + 0.02)) - rachis(c, max(0.0, br["v"] - 0.02))).normalized()
        out = Vector((cos(br["phi"]), sin(br["phi"]), 0.0))
        out = (out - axis * out.dot(axis)).normalized()
        out = (out + p["nod_dir"] * 0.6).normalized()             # the plume opens to the side it nods to
        L = br["length"]

        def along(u):
            return root + axis * (L * (1 - br["rise"]) * u) + out * (L * br["rise"] * 1.3 * u) - UP * (
                L * br["droop"] * u * u) + p["nod_dir"] * (L * 0.2 * u * u)

        for s in range(tufts):
            u = (0.1 + 0.9 * (s + 0.5) / tufts) if tufts > 1 else 0.55
            u = min(1.0, u + rng.uniform(-0.06, 0.06))
            at = along(u)
            tang = (along(min(1.0, u + 0.05)) - along(max(0.0, u - 0.05))).normalized()
            side0 = tang.cross(UP).normalized() if abs(tang.z) < 0.97 else Vector((1, 0, 0))
            ln = (0.03 - 0.008 * u) * size * rng.uniform(0.8, 1.2)
            wd = ln * rng.uniform(0.2, 0.28)
            spin = rng.uniform(0, pi)
            d = (tang + side0 * rng.uniform(-0.35, 0.35) + UP * rng.uniform(-0.05, 0.2)).normalized()
            base = at - d * (ln * 0.25)
            tip = base + d * ln
            col_b = mix(lo, mid, rng.random() * 0.45)
            col_t = mix(mid, hi, 0.45 + rng.random() * 0.55)
            feather(b, base, d, ln, wd, spin, col_b, col_t, 0.03 + 0.06 * u)


def feather(b, base, d, length, width, spin, col_b, col_t, extra):
    """Two crossed diamonds from base along d: a spikelet tuft, or a whole plume's outline far away."""
    tip = base + d * length
    midp = base.lerp(tip, 0.42)
    for k in range(2):
        sidev = Matrix.Rotation(spin + k * pi / 2, 3, d) @ (d.cross(UP).normalized()
                                                             if abs(d.z) < 0.97 else Vector((1, 0, 0)))
        n = d.cross(sidev)
        n = (n if n.z >= 0 else -n) + UP * 0.6
        i0 = b.point(base, n, col_b, extra)
        i1 = b.point(midp + sidev * width, n, mix(col_b, col_t, 0.55), extra)
        i2 = b.point(tip, n, col_t, extra + 0.01)
        i3 = b.point(midp - sidev * width, n, mix(col_b, col_t, 0.55), extra)
        b.f.append((i0, i1, i2, i3))


def build(lod, culms, material):
    b = Builder(lod)
    for c in culms:
        if lod == 2 and c.kind == "young" and c.base.length > 0.08:
            continue
        build_culm(b, c)
        leaves = c.leaves
        if lod == 1:
            leaves = [lf for k, lf in enumerate(leaves) if not lf["dead"] or k % 2 == 0]
        elif lod == 2:
            leaves = [lf for k, lf in enumerate(leaves) if not lf["dead"] and k % 2 == 1]
        for leaf in leaves:
            build_leaf(b, c, leaf)
        if c.plume:
            build_plume(b, c)
    return b.mesh(("ReedNear", "ReedMid", "ReedFar")[lod], material)


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    material = bpy.data.materials.new("Reed")
    material.use_nodes = True
    nt = material.node_tree
    vc = nt.nodes.new("ShaderNodeVertexColor")
    vc.layer_name = "Col"
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    nt.links.new(vc.outputs["Color"], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = 0.75
    material.use_backface_culling = False
    culms = plan()
    objs = [build(lod, culms, material) for lod in range(3)]
    for o in objs:
        o.select_set(True)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.export_scene.gltf(filepath=str(OUT), use_selection=True, export_yup=True, export_normals=True,
                              export_vertex_color="ACTIVE", export_all_vertex_colors=False, export_texcoords=False,
                              export_materials="EXPORT", export_apply=False)
    print("wrote", OUT)


main()

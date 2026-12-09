"""Original reel designs for Fishfold's invented brands, built parametrically and rendered in Blender (headless only):

    blender -b --factory-startup --python tools/assets/reel_designs.py -- OUT_DIR [design ...] [--samples N] [--glb]

Every design is a generic fixed-spool reel put together from the parts every such reel has (foot, stem, gearbox body
with a side cover, rotor cup with two arms, line roller and bail wire, spool with a skirt and a front drag knob or a
rear drag and a freespool lever, crank arm and knob), with this brand's own proportions, lines and colours from the
DESIGNS table below. Nothing is traced from a real product: no logos, no names, no one maker's distinctive shapes.
Proportions follow the published spool sizes of each size class (docs/reel_designs/README.md) and the game's own
SpoolCapacity table, so a design built at its modelled size matches the spool the game winds the line on.

Writes OUT_DIR/<id>_{hero,side,front,top}.png (+ <id>.glb with --glb) and OUT_DIR/<id>.json (the dimensions used, in
mm, for the design sheet).
"""
import json
import math
import os
import sys

import bpy
import bmesh
from mathutils import Vector, Matrix

ARGV = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []


def _opt(name, default, cast=str):
    if name in ARGV:
        i = ARGV.index(name)
        v = ARGV[i + 1]
        del ARGV[i:i + 2]
        return cast(v)
    return default


SAMPLES = _opt("--samples", 96, int)
GLB = "--glb" in ARGV
if GLB:
    ARGV.remove("--glb")
OUT = os.path.abspath(ARGV[0] if ARGV else "reel_designs_out")
ONLY = ARGV[1:]

# Spool sizes per class (mm): full winding radius, core radius, winding width (SpoolCapacity.Table).
SPOOL_TABLE = [(1000, 19, 13, 12), (2500, 22, 15, 14), (4000, 25, 17, 16), (5000, 27, 18, 18), (8000, 32, 21, 22),
               (10000, 35, 23, 25)]


def spool_of(size):
    size = max(SPOOL_TABLE[0][0], min(size, SPOOL_TABLE[-1][0] * 1.6))
    for a, b in zip(SPOOL_TABLE, SPOOL_TABLE[1:]):
        if size <= b[0]:
            t = (math.log(size) - math.log(a[0])) / (math.log(b[0]) - math.log(a[0]))
            return tuple(a[k] + (b[k] - a[k]) * t for k in (1, 2, 3))
    a, b = SPOOL_TABLE[-2], SPOOL_TABLE[-1]
    t = (math.log(size) - math.log(b[0])) / (math.log(b[0]) - math.log(a[0]))
    return tuple(b[k] + (b[k] - a[k]) * t for k in (1, 2, 3))


# The designs. Colours are linear-ish sRGB triples; finish: roughness, metallic.
DESIGNS = {
    "hokuto_mizu": dict(
        brand="Hokuto", series="Mizu", size=2000, kind="spinning",
        title="Hokuto Mizu 2000: lekki spinningowy",
        idea="Wąska, smukła sylwetka z jednego łuku: korpus jak kropla, ramiona rotora otwarte (prześwit w kształcie liścia), "
             "płytka szpula z wysokim kołnierzem, korbka jednoramienna z płaską gałką I.",
        body=dict(length=46, width=30, height=40, shape="drop", cover="ring"),
        stem=dict(height=62, sweep=-6, width=9), foot=dict(length=56),
        rotor=dict(arms="leaf", cup_len=14), spool=dict(skirt=10, lip=2.2, taper=0.0, drag="front_small", shallow=True),
        crank=dict(arm=44, knob="I", fold=True),
        colors=dict(body=(0.86, 0.88, 0.9), rotor=(0.86, 0.88, 0.9), spool=(0.62, 0.64, 0.68), accent=(0.05, 0.25, 0.55),
                    knob=(0.05, 0.05, 0.06), line=(0.85, 0.85, 0.8), bail=(0.8, 0.8, 0.82)),
        finish=dict(body=(0.3, 0.75), spool=(0.22, 0.9)),
        notes="Perłowe srebro z granatowym paskiem na krawędzi rotora i na pokrywie. Bez nadruków rozmiaru.",
    ),
    "fjordline_fjell": dict(
        brand="Fjordline", series="Fjell", size=2000, kind="spinning",
        title="Fjordline Fjell 2000: lekki uniwersalny",
        idea="Spokojny, skandynawski wzór: zaokrąglony korpus jak otoczak, pełne ramiona rotora z jednym owalnym otworem, "
             "szpula w kolorze kości z szarym pasem, korbka z miękką gałką T.",
        body=dict(length=50, width=33, height=42, shape="pebble", cover="flat"),
        stem=dict(height=64, sweep=0, width=10), foot=dict(length=58),
        rotor=dict(arms="oval", cup_len=15), spool=dict(skirt=11, lip=2.0, taper=0.0, drag="front", shallow=False),
        crank=dict(arm=46, knob="T", fold=True),
        colors=dict(body=(0.17, 0.27, 0.3), rotor=(0.17, 0.27, 0.3), spool=(0.82, 0.8, 0.74), accent=(0.55, 0.6, 0.62),
                    knob=(0.82, 0.8, 0.74), line=(0.9, 0.9, 0.86), bail=(0.78, 0.78, 0.8)),
        finish=dict(body=(0.55, 0.1), spool=(0.4, 0.2)),
        notes="Matowy morski grafit (zieleń fiordu), szpula kremowa z szarą obwódką, gałka kremowa.",
    ),
    "hokuto_kaiten": dict(
        brand="Hokuto", series="Kaiten", size=4000, kind="spinning",
        title="Hokuto Kaiten 4000: średni z przednim hamulcem",
        idea="Techniczny, kanciasty: korpus z fazowanymi krawędziami, rotor z trzema trójkątnymi okienkami na każdym ramieniu, "
             "frezowana szpula z rowkami na kołnierzu, korbka z okrągłą gałką.",
        body=dict(length=56, width=36, height=48, shape="faceted", cover="ring"),
        stem=dict(height=72, sweep=-4, width=11), foot=dict(length=62),
        rotor=dict(arms="triangles", cup_len=17), spool=dict(skirt=12, lip=2.6, taper=0.0, drag="front", shallow=False,
                                                              grooves=True, ports=6),
        crank=dict(arm=52, knob="round", fold=True),
        colors=dict(body=(0.1, 0.1, 0.11), rotor=(0.1, 0.1, 0.11), spool=(0.55, 0.57, 0.6), accent=(0.75, 0.12, 0.08),
                    knob=(0.08, 0.08, 0.09), line=(0.32, 0.46, 0.28), bail=(0.8, 0.8, 0.82)),
        finish=dict(body=(0.35, 0.05), spool=(0.25, 0.95)),
        notes="Grafitowy czarny z ognistą czerwienią na krawędziach (pierścień pokrywy, linia rotora), szpula szczotkowane aluminium.",
    ),
    "fjordline_frispole": dict(
        brand="Fjordline", series="Frispole", size=6000, kind="freespool",
        title="Fjordline Frispole 6000: z wolnym biegiem",
        idea="Kołowrotek z wolnym biegiem: tylna gałka wolnego biegu i dźwignia na grzbiecie korpusu, szeroki rotor z pełnymi "
             "ramionami, szpula z głębokim fartuchem i klipsem żyłki, korbka z gałką T.",
        body=dict(length=72, width=42, height=56, shape="pebble", cover="flat", rear=True),
        stem=dict(height=82, sweep=2, width=13), foot=dict(length=68),
        rotor=dict(arms="solid", cup_len=19), spool=dict(skirt=16, lip=2.6, taper=0.0, drag="front", shallow=False, clip=True),
        crank=dict(arm=60, knob="T", fold=True), freespool=True,
        colors=dict(body=(0.12, 0.2, 0.18), rotor=(0.12, 0.2, 0.18), spool=(0.12, 0.2, 0.18), accent=(0.86, 0.6, 0.18),
                    knob=(0.1, 0.1, 0.1), line=(0.45, 0.35, 0.22), bail=(0.78, 0.78, 0.8)),
        finish=dict(body=(0.5, 0.1), spool=(0.45, 0.25)),
        notes="Butelkowa zieleń, złocisty bursztyn na dźwigni wolnego biegu i klipsie, czarna gałka.",
    ),
    "kaminari_longcast": dict(
        brand="Kaminari", series="Long Cast", size=8000, kind="bigpit",
        title="Kaminari Long Cast 8000: dalekorzutowy z wolnym biegiem",
        idea="Dalekorzutowy: długa stożkowa szpula (skok 30+ mm), błyskawicowy przetłoczony grzbiet rotora, tylna dźwignia "
             "wolnego biegu, długie ramię korbki z dużą gałką power.",
        body=dict(length=78, width=44, height=60, shape="faceted", cover="ring", rear=True),
        stem=dict(height=92, sweep=-8, width=14), foot=dict(length=72),
        rotor=dict(arms="bolt", cup_len=22), spool=dict(skirt=14, lip=3.0, taper=0.45, drag="front_big", shallow=False,
                                                         long=1.35, clip=True, ports=8),
        crank=dict(arm=66, knob="power", fold=True), freespool=True,
        colors=dict(body=(0.05, 0.05, 0.06), rotor=(0.05, 0.05, 0.06), spool=(0.7, 0.72, 0.75), accent=(0.95, 0.78, 0.1),
                    knob=(0.05, 0.05, 0.06), line=(0.2, 0.3, 0.2), bail=(0.82, 0.82, 0.84)),
        finish=dict(body=(0.3, 0.2), spool=(0.2, 0.95)),
        notes="Czarny połysk z żółtym akcentem błyskawicy, szpula polerowane aluminium.",
    ),
    "ironwood_titan": dict(
        brand="Ironwood", series="Titan", size=12000, kind="heavy",
        title="Ironwood Titan 12000: sumowy, mocny hamulec",
        idea="Ciężki, warsztatowy: masywny korpus z żebrami, krótki gruby stelaż stopki, rotor z pełnymi ramionami i grubym "
             "kabłąkiem, szpula metalowa z dużą gałką hamulca, krótka korbka z gałką z drewna.",
        body=dict(length=86, width=52, height=68, shape="ribbed", cover="flat"),
        stem=dict(height=96, sweep=0, width=17), foot=dict(length=78),
        rotor=dict(arms="solid", cup_len=24), spool=dict(skirt=18, lip=3.4, taper=0.0, drag="front_big", shallow=False),
        crank=dict(arm=62, knob="wood", fold=False),
        colors=dict(body=(0.32, 0.3, 0.27), rotor=(0.32, 0.3, 0.27), spool=(0.55, 0.53, 0.5), accent=(0.6, 0.35, 0.15),
                    knob=(0.45, 0.26, 0.12), line=(0.2, 0.2, 0.22), bail=(0.7, 0.7, 0.72)),
        finish=dict(body=(0.5, 0.85), spool=(0.4, 0.9)),
        notes="Surowy grafitowo-brązowy metal (jak kuta stal), miedziane śruby, gałka z orzecha.",
    ),
    "ostoja_klasyk": dict(
        brand="Ostoja", series="Klasyk", size=3000, kind="spinning",
        title="Ostoja Klasyk 3000: tani uniwersalny (propozycja)",
        idea="Klasyczny, prosty i tani: obły korpus z tworzywa, rotor z prostymi pełnymi ramionami, szpula z tworzywa z "
             "zapasową płytką szpulą, korbka składana z gałką T z tworzywa.",
        body=dict(length=54, width=35, height=45, shape="pebble", cover="flat"),
        stem=dict(height=68, sweep=0, width=11), foot=dict(length=60),
        rotor=dict(arms="solid", cup_len=16), spool=dict(skirt=12, lip=2.4, taper=0.0, drag="front", shallow=False),
        crank=dict(arm=50, knob="T", fold=True),
        colors=dict(body=(0.24, 0.16, 0.1), rotor=(0.24, 0.16, 0.1), spool=(0.75, 0.7, 0.58), accent=(0.75, 0.7, 0.58),
                    knob=(0.24, 0.16, 0.1), line=(0.85, 0.85, 0.8), bail=(0.75, 0.75, 0.75)),
        finish=dict(body=(0.6, 0.0), spool=(0.55, 0.0)),
        notes="Brązowy jak kora z beżowym (len) akcentem: barwy wędek Ostoja z jesionu.",
    ),
    "borealis_feeder": dict(
        brand="Borealis", series="Nord Feeder", size=4000, kind="feeder",
        title="Borealis Nord Feeder 4000: feederowy (propozycja)",
        idea="Szybki feederowy: szybkie przełożenie, płytka szpula z lekkim stożkiem (dalekie rzuty koszykiem), klips żyłki, "
             "smukły korpus z zorzowym gradientem na pokrywie, korbka z okrągłą gałką.",
        body=dict(length=58, width=36, height=48, shape="drop", cover="ring"),
        stem=dict(height=74, sweep=-5, width=11), foot=dict(length=62),
        rotor=dict(arms="leaf", cup_len=17), spool=dict(skirt=13, lip=2.4, taper=0.25, drag="front", shallow=True, clip=True,
                                                         long=1.15),
        crank=dict(arm=54, knob="round", fold=True),
        colors=dict(body=(0.06, 0.1, 0.16), rotor=(0.06, 0.1, 0.16), spool=(0.62, 0.66, 0.7), accent=(0.1, 0.75, 0.55),
                    knob=(0.06, 0.1, 0.16), line=(0.15, 0.2, 0.15), bail=(0.8, 0.8, 0.82)),
        finish=dict(body=(0.35, 0.15), spool=(0.25, 0.9)),
        notes="Nocny granat z zielono-turkusową zorzą na pierścieniu pokrywy i klipsie.",
    ),
}


# ---------------------------------------------------------------- geometry helpers (metres; +Y = towards the rod's tip)
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
# Poly Haven's CC0 studio HDRI (fetched into build/, not committed): dl.polyhaven.org/file/ph-assets/HDRIs/hdr/2k/studio_small_09_2k.hdr
HDRI = os.path.join(ROOT, "build", "hdri", "studio_small_09_2k.hdr")


def _lin(c):
    return tuple(x ** 2.2 for x in c)                 # the table's colours are sRGB


def mat(name, color, kind="paint", rough=0.4, metal=0.0):
    """Procedural PBR materials, sized in the reel's real metres:
    paint    lacquer over metal or composite: orange peel, a fine flake in the roughness, a clear coat;
    brushed  machined aluminium: concentric turning marks round the spool's axis (Y), anisotropic highlights;
    polished chromed steel or stainless (bail wire, roller, screws);
    anodised coloured anodising over brushed aluminium;
    rubber   soft-touch EVA/TPE: fine grain, dull;
    plastic  moulded plastic: faint texture, satin;
    line     wound monofilament: the turns as fine bands, crossing at the lay's angle;
    wood     varnished hardwood: rings and grain along the knob's axis (X)."""
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    N, Lk = nt.nodes, nt.links
    b = N.get("Principled BSDF")
    b.inputs["Base Color"].default_value = (*_lin(color), 1.0)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    tc = N.new("ShaderNodeTexCoord")

    def bump(height, strength, distance=0.0003):
        bp = N.new("ShaderNodeBump")
        bp.inputs["Strength"].default_value = strength
        bp.inputs["Distance"].default_value = distance
        Lk.new(height, bp.inputs["Height"])
        Lk.new(bp.outputs["Normal"], b.inputs["Normal"])
        return bp

    def noise(scale, detail=2.0, vector=None):
        n = N.new("ShaderNodeTexNoise")
        n.inputs["Scale"].default_value = scale
        n.inputs["Detail"].default_value = detail
        Lk.new(vector if vector is not None else tc.outputs["Object"], n.inputs["Vector"])
        return n

    def vary(socket, lo, hi, target):
        mr = N.new("ShaderNodeMapRange")
        mr.inputs["To Min"].default_value = lo
        mr.inputs["To Max"].default_value = hi
        Lk.new(socket, mr.inputs["Value"])
        Lk.new(mr.outputs["Result"], target)

    def radial():
        """(distance from the spool's axis, position along it, 0): constant round the axis."""
        sep = N.new("ShaderNodeSeparateXYZ")
        Lk.new(tc.outputs["Object"], sep.inputs[0])
        xz = N.new("ShaderNodeCombineXYZ")
        Lk.new(sep.outputs["X"], xz.inputs["X"])
        Lk.new(sep.outputs["Z"], xz.inputs["Z"])
        ln = N.new("ShaderNodeVectorMath")
        ln.operation = "LENGTH"
        Lk.new(xz.outputs[0], ln.inputs[0])
        out = N.new("ShaderNodeCombineXYZ")
        Lk.new(ln.outputs["Value"], out.inputs["X"])
        Lk.new(sep.outputs["Y"], out.inputs["Y"])
        return out.outputs[0]

    if kind == "paint":
        b.inputs["Coat Weight"].default_value = 0.75
        b.inputs["Coat Roughness"].default_value = 0.05
        bump(noise(700).outputs["Fac"], 0.05)
        v = N.new("ShaderNodeTexVoronoi")
        v.inputs["Scale"].default_value = 12000
        Lk.new(tc.outputs["Object"], v.inputs["Vector"])
        vary(v.outputs["Distance"], rough * 0.6, rough * 1.4, b.inputs["Roughness"])
    elif kind in ("brushed", "anodised"):
        b.inputs["Metallic"].default_value = 1.0
        b.inputs["Anisotropic"].default_value = 0.65
        tg = N.new("ShaderNodeTangent")
        tg.direction_type = "RADIAL"
        tg.axis = "Y"
        Lk.new(tg.outputs["Tangent"], b.inputs["Tangent"])
        marks = noise(2600, 1.0, radial())
        vary(marks.outputs["Fac"], rough * 0.6, rough * 1.5, b.inputs["Roughness"])
        bump(marks.outputs["Fac"], 0.12, 0.0001)
        if kind == "anodised":
            b.inputs["Coat Weight"].default_value = 0.3
    elif kind == "polished":
        b.inputs["Metallic"].default_value = 1.0
        vary(noise(400).outputs["Fac"], rough * 0.7, rough * 1.4, b.inputs["Roughness"])
    elif kind == "rubber":
        b.inputs["Specular IOR Level"].default_value = 0.3
        v = N.new("ShaderNodeTexVoronoi")
        v.inputs["Scale"].default_value = 5000
        Lk.new(tc.outputs["Object"], v.inputs["Vector"])
        bump(v.outputs["Distance"], 0.25, 0.0002)
        vary(noise(300).outputs["Fac"], rough * 0.85, rough * 1.1, b.inputs["Roughness"])
    elif kind == "plastic":
        bump(noise(1500).outputs["Fac"], 0.03)
        vary(noise(80).outputs["Fac"], rough * 0.85, rough * 1.15, b.inputs["Roughness"])
    elif kind == "line":
        b.inputs["Coat Weight"].default_value = 0.4
        b.inputs["Coat Roughness"].default_value = 0.15
        w1 = N.new("ShaderNodeTexWave")
        w1.wave_type = "BANDS"
        w1.bands_direction = "Y"
        w1.inputs["Scale"].default_value = 1000         # a 0.3 mm line
        Lk.new(tc.outputs["Object"], w1.inputs["Vector"])
        w2 = N.new("ShaderNodeTexWave")
        w2.wave_type = "BANDS"
        w2.bands_direction = "DIAGONAL"
        w2.inputs["Scale"].default_value = 420
        Lk.new(tc.outputs["Object"], w2.inputs["Vector"])
        mix = N.new("ShaderNodeMath")
        mix.operation = "MULTIPLY"
        Lk.new(w1.outputs["Fac"], mix.inputs[0])
        Lk.new(w2.outputs["Fac"], mix.inputs[1])
        bump(mix.outputs["Value"], 0.6, 0.00012)
        cr = N.new("ShaderNodeMixRGB")
        cr.inputs["Color1"].default_value = (*_lin(tuple(c * 0.62 for c in color)), 1)
        cr.inputs["Color2"].default_value = (*_lin(color), 1)
        Lk.new(w1.outputs["Fac"], cr.inputs["Fac"])
        Lk.new(cr.outputs[0], b.inputs["Base Color"])
    elif kind == "wood":
        b.inputs["Coat Weight"].default_value = 0.6
        b.inputs["Coat Roughness"].default_value = 0.12
        w = N.new("ShaderNodeTexWave")
        w.wave_type = "RINGS"
        w.rings_direction = "X"
        w.inputs["Scale"].default_value = 90
        w.inputs["Distortion"].default_value = 7
        w.inputs["Detail"].default_value = 3
        Lk.new(tc.outputs["Object"], w.inputs["Vector"])
        ramp = N.new("ShaderNodeValToRGB")
        ramp.color_ramp.elements[0].color = (*_lin(tuple(c * 0.55 for c in color)), 1)
        ramp.color_ramp.elements[1].color = (*_lin(tuple(min(1, c * 1.35) for c in color)), 1)
        Lk.new(w.outputs["Fac"], ramp.inputs["Fac"])
        Lk.new(ramp.outputs["Color"], b.inputs["Base Color"])
        bump(w.outputs["Fac"], 0.08)
    return m


def obj_from(bm, name, material, parent=None, smooth=True):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    if smooth:
        for p in me.polygons:
            p.use_smooth = True
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    ob.data.materials.append(material)
    if parent:
        ob.parent = parent
    return ob


def lathe(profile, segs=128, axis_origin=(0, 0, 0)):
    """profile: [(y, r)] along the spool's axis -> a surface of revolution about the Y axis through axis_origin."""
    bm = bmesh.new()
    rings = []
    ox, oy, oz = axis_origin
    for y, r in profile:
        ring = []
        for k in range(segs):
            a = 2 * math.pi * k / segs
            ring.append(bm.verts.new((ox + r * math.cos(a), oy + y, oz + r * math.sin(a))))
        rings.append(ring)
    for r0, r1 in zip(rings, rings[1:]):
        for k in range(segs):
            bm.faces.new((r0[k], r0[(k + 1) % segs], r1[(k + 1) % segs], r1[k]))
    for ring, flip in ((rings[0], True), (rings[-1], False)):
        if profile[0 if flip else -1][1] > 1e-5:
            f = bm.faces.new(ring[::-1] if flip else ring)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm


def superellipse(w, h, n=2.6, segs=48):
    pts = []
    for k in range(segs):
        a = 2 * math.pi * k / segs
        c, s = math.cos(a), math.sin(a)
        pts.append((math.copysign(abs(c) ** (2 / n), c) * w / 2, math.copysign(abs(s) ** (2 / n), s) * h / 2))
    return pts


def loft(path, sections, up=Vector((0, 0, 1)), cap=True):
    """Sweeps cross-sections along a polyline. path: [Vector]; sections: [(w, h, n)] or a function(t) -> (w, h, n);
    the section's first axis is across (path x up), the second the up direction made square to the path."""
    bm = bmesh.new()
    rings = []
    count = len(path)
    for i, p in enumerate(path):
        t = i / (count - 1)
        d = (path[min(i + 1, count - 1)] - path[max(i - 1, 0)]).normalized()
        side = d.cross(up)
        if side.length < 1e-6:
            side = d.cross(Vector((1, 0, 0)))
        side.normalize()
        u = side.cross(d).normalized()
        w, h, n = sections(t) if callable(sections) else sections[i]
        ring = [bm.verts.new(p + side * x + u * y) for x, y in superellipse(w, h, n)]
        rings.append(ring)
    segs = len(rings[0])
    for r0, r1 in zip(rings, rings[1:]):
        for k in range(segs):
            bm.faces.new((r0[k], r0[(k + 1) % segs], r1[(k + 1) % segs], r1[k]))
    if cap:
        bm.faces.new(rings[0][::-1])
        bm.faces.new(rings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm


def tube(points, radius, segs=14):
    return loft([Vector(p) for p in points], lambda t: (2 * radius, 2 * radius, 2.0), cap=True)


def bezier(p0, p1, p2, p3, n=24):
    out = []
    for i in range(n + 1):
        t = i / n
        a = (1 - t) ** 3; b = 3 * (1 - t) ** 2 * t; c = 3 * (1 - t) * t * t; d = t ** 3
        out.append(Vector(p0) * a + Vector(p1) * b + Vector(p2) * c + Vector(p3) * d)
    return out


def subtract(target, cutter):
    mod = target.modifiers.new("cut", "BOOLEAN")
    mod.operation = "DIFFERENCE"
    mod.object = cutter
    mod.solver = "EXACT"
    bpy.context.view_layer.objects.active = target
    bpy.ops.object.modifier_apply(modifier=mod.name)
    bpy.data.objects.remove(cutter, do_unlink=True)


def bevel(ob, width, segments=3):
    mod = ob.modifiers.new("bevel", "BEVEL")
    mod.width = width
    mod.segments = segments
    mod.limit_method = "ANGLE"
    mod.angle_limit = math.radians(35)


# ---------------------------------------------------------------- the reel
def build(d):
    mm = 0.001
    R, core, W = spool_of(d["size"])
    sp = d["spool"]
    longf = sp.get("long", 1.0)
    W = W * longf
    lipR = R + sp["lip"]                          # the spool's lips stand this far over the full winding
    rot = d["rotor"]
    body = d["body"]
    C = d["colors"]
    fb = d.get("finish", {})
    body_rough, body_metal = fb.get("body", (0.4, 0.3))
    spool_rough, spool_metal = fb.get("spool", (0.3, 0.8))
    paint_or = lambda metal: "brushed" if metal > 0.6 else "paint"
    knob_kind = {"wood": "wood"}.get(d["crank"]["knob"], "rubber" if d["kind"] != "spinning" or C["knob"][0] < 0.3 else "plastic")
    spool_kind = "brushed" if spool_metal > 0.6 else ("plastic" if spool_metal < 0.1 else "anodised")
    tag = d["brand"] + "_" + d["series"]
    M = dict(
        body=mat(tag + "_body", C["body"], paint_or(body_metal), body_rough, body_metal),
        rotor=mat(tag + "_rotor", C["rotor"], paint_or(body_metal), body_rough, body_metal),
        spool=mat(tag + "_spool", C["spool"], spool_kind, spool_rough, spool_metal),
        accent=mat(tag + "_accent", C["accent"], "anodised", 0.28, 1.0),
        knob=mat(tag + "_knob", C["knob"], knob_kind, 0.6 if knob_kind == "rubber" else 0.45, 0.0),
        drag=mat(tag + "_drag", C["knob"] if d["kind"] != "heavy" else C["spool"], "rubber" if d["kind"] != "heavy" else "brushed", 0.55, 0.0),
        line=mat(tag + "_line", C["line"], "line", 0.3, 0.0),
        bail=mat(tag + "_bail", C["bail"], "polished", 0.1, 1.0),
        steel=mat("steel", (0.78, 0.78, 0.8), "polished", 0.14, 1.0),
        cap=mat(tag + "_cap", C["spool"], "brushed", 0.22, 1.0),
        dark=mat("dark", (0.03, 0.03, 0.035), "rubber", 0.6, 0.0),
    )
    root = bpy.data.objects.new("Reel_" + d["series"], None)
    bpy.context.scene.collection.objects.link(root)
    dims = {}

    # --- along the axis (y, mm): the body behind 0, the rotor's cup from 0, the spool in front
    cup_len = rot["cup_len"]
    skirt = sp["skirt"]
    spool_rear = cup_len - skirt * 0.85            # the skirt hangs back over the cup
    bed0 = spool_rear + skirt + 2.0                # the rear lip
    bed1 = bed0 + W
    front = bed1 + 3.0
    cupR = core + 7.0 + d["size"] ** 0.33 * 0.55   # the rotor's cup, inside the skirt
    skirtR = max(lipR - 0.5, cupR + 2.2)

    # spool: skirt, rear lip, the bed (line), the front lip (conical on a long-cast spool), the drag knob
    taper = sp.get("taper", 0.0)
    prof = [(spool_rear, skirtR - 1.2), (spool_rear + 0.6, skirtR), (spool_rear + skirt, skirtR),
            (bed0 - 1.4, lipR + 0.2), (bed0 - 0.4, lipR), (bed0, core + 0.3), (bed1, core + 0.3)]
    if taper > 0:
        prof += [(bed1 + 0.5, R + 0.3), (bed1 + 0.5 + taper * 14, lipR + 0.6), (front + taper * 14, lipR + 0.8),
                 (front + taper * 14 + 0.8, core + 3)]
        front = front + taper * 14
    else:
        prof += [(bed1 + 0.4, lipR), (bed1 + 1.6, lipR + 0.3), (front, lipR - 0.6), (front + 0.6, core + 3)]
    spool_ob = obj_from(lathe([(y * mm, r * mm) for y, r in prof]), "Spool", M["spool"], root)
    # the wound line (to 1 mm under the lip, a little crowned)
    line_prof = [(bed0 + 0.2, core + 0.4), (bed0 + 0.3, R - 0.6), (bed0 + 1.2, R), ((bed0 + bed1) / 2, R + 0.15 * longf),
                 (bed1 - 1.2, R - (0.6 if taper else 0)), (bed1 - 0.3, R - 0.8), (bed1 - 0.2, core + 0.4)]
    obj_from(lathe([(y * mm, r * mm) for y, r in line_prof]), "Line", M["line"], root)
    # spool's grooves / accent band on the skirt
    band = [(spool_rear + skirt * 0.25, skirtR + 0.05), (spool_rear + skirt * 0.25 + 0.01, skirtR + 0.35),
            (spool_rear + skirt * 0.45, skirtR + 0.35), (spool_rear + skirt * 0.45 + 0.01, skirtR + 0.05)]
    obj_from(lathe([(y * mm, r * mm) for y, r in band]), "SpoolBand", M["accent"] if not sp.get("grooves") else M["dark"], root)
    # front drag knob
    dk = sp["drag"]
    if dk == "front_small":
        knob_prof = [(front, core + 1), (front + 2, core + 1), (front + 2.5, core - 1), (front + 8, core - 3), (front + 9, core - 6),
                     (front + 9.4, 0)]
    elif dk == "front_big":
        knob_prof = [(front, core + 3), (front + 3, core + 4), (front + 11, core + 3.5), (front + 13, core), (front + 14, 0)]
    else:
        knob_prof = [(front, core + 1), (front + 2, core + 2), (front + 9, core + 1), (front + 11, core - 3), (front + 11.6, 0)]
    knob_ob = obj_from(lathe([(y * mm, r * mm) for y, r in knob_prof], segs=96), "DragKnob", M["drag"], root)
    # knurled ribs round the drag knob
    ribs = bmesh.new()
    kr = max(r for _, r in knob_prof)
    for k in range(18):
        a = 2 * math.pi * k / 18
        c = Vector((math.cos(a), 0, math.sin(a)))
        rb = loft([Vector((0, (front + 3) * mm, 0)) + c * (kr + 0.2) * mm, Vector((0, (front + 9) * mm, 0)) + c * (kr + 0.2) * mm],
                  lambda t: (1.6 * mm, 1.0 * mm, 2.2))
        me = bpy.data.meshes.new("rib")
        rb.to_mesh(me)
        rb.free()
        ribs.from_mesh(me)
        bpy.data.meshes.remove(me)
    obj_from(ribs, "DragRibs", M["drag"], root)
    tip = front + (14 if dk == "front_big" else 11)
    if sp.get("clip"):
        c_ob = obj_from(loft([Vector((0, (spool_rear + 2) * mm, (skirtR + 0.9) * mm)),
                              Vector((0, (spool_rear + skirt - 1) * mm, (skirtR + 1.4) * mm))], lambda t: (5 * mm, 1.6 * mm, 3.0)),
                        "LineClip", M["accent"], root)
        c_ob.rotation_euler = (0, math.radians(-35), 0)

    # --- rotor: the cup, the two arms reaching forward over the skirt, the roller and the bail wire
    cup_prof = [(-1.5, core + 3), (-1.2, cupR - 2), (0, cupR), (cup_len * 0.6, cupR + 0.2), (cup_len, cupR - 0.8),
                (cup_len + 0.4, core + 1.5)]
    obj_from(lathe([(y * mm, r * mm) for y, r in cup_prof]), "RotorCup", M["rotor"], root)
    obj_from(lathe([(y * mm, r * mm) for y, r in [(cup_len * 0.15, cupR + 0.05), (cup_len * 0.15 + 0.01, cupR + 0.45),
                                                    (cup_len * 0.15 + 1.2, cupR + 0.45), (cup_len * 0.15 + 1.21, cupR + 0.05)]]),
            "RotorStripe", M["accent"], root)
    arm_out = skirtR + 4.0 + d["size"] ** 0.33 * 0.25    # the arms' tips stand off the skirt
    arm_front = spool_rear + skirt + 1.0             # the arms reach the spool's rear lip, the bail's ends at their tips
    arm_style = rot["arms"]
    tips = []
    for side in (-1, 1):
        a = Vector((side, 0, 0))
        p0 = Vector((0, cup_len * 0.1 * mm, 0)) + a * (cupR - 1.0) * mm
        p1 = Vector((0, cup_len * 0.55 * mm, 0)) + a * (cupR + 1.5) * mm
        p2 = Vector((0, (arm_front - 4) * mm, 0)) + a * (arm_out - 1.5) * mm
        p3 = Vector((0, arm_front * mm, 0)) + a * arm_out * mm
        path = bezier(p0, p1, p2, p3, 20)
        wide = {"leaf": 19, "oval": 19, "triangles": 20, "solid": 18, "bolt": 21}[arm_style] * (d["size"] / 3000) ** 0.18
        def sec(t, wide=wide):
            w = wide * (1.0 - 0.45 * t) * mm
            return (4.6 * mm * (1 - 0.3 * t), w, 3.0)   # thin radially, wide round the axis
        arm = obj_from(loft(path, sec, up=Vector((0, 0, 1))), f"RotorArm{side:+d}", M["rotor"], root)
        if arm_style in ("leaf", "oval", "triangles", "bolt"):
            holes = {"leaf": [(0.45, 6.5, 2.6)], "oval": [(0.45, 5.5, 3.5)], "triangles": [(0.3, 4, 3), (0.55, 4, 3), (0.78, 3, 2.5)],
                     "bolt": [(0.35, 5, 2.2), (0.62, 4, 2.0)]}[arm_style]
            for t, hl, hw in holes:
                i = int(t * (len(path) - 1))
                c = path[i]
                dirv = (path[i + 1] - path[i - 1]).normalized()
                cut = bpy.data.objects.new("cut", bpy.data.meshes.new("cut"))
                bpy.context.scene.collection.objects.link(cut)
                cb = loft([c - dirv * hl * 0.5 * mm, c + dirv * hl * 0.5 * mm],
                          lambda s, hw=hw: (10 * mm, hw * mm * (1 - 0.5 * abs(2 * s - 1)) if arm_style == "leaf" else hw * mm, 2.4),
                          up=Vector((0, 0, 1)))
                cb.to_mesh(cut.data)
                cb.free()
                subtract(arm, cut)
        bevel(arm, 0.5 * mm, 2)
        tips.append(p3)
    # roller (on the arm at +X) and the bail's wire from roller to the other arm, a half ring in front of the arms
    roller_c = tips[1] + Vector((0, 1.5 * mm, 0))
    roller = obj_from(lathe([(-3.0 * mm, 2.4 * mm), (-2.2 * mm, 3.1 * mm), (2.2 * mm, 3.1 * mm), (3.0 * mm, 2.4 * mm)],
                            segs=32), "Roller", M["steel"], root)
    roller.rotation_euler = (0, 0, math.radians(90))
    roller.location = roller_c + Vector((0, 0, 3.5 * mm))
    bail_r = arm_out * mm
    wire = []
    thick = {"spinning": 0.85, "feeder": 0.9, "freespool": 1.0, "bigpit": 1.1, "heavy": 1.35}[d["kind"]]
    for k in range(41):
        a = math.pi * k / 40                         # from +X round under the spool (away from the rod) to -X
        off = math.sin(a) * (W * 0.55 + 4) * mm
        wire.append(Vector((bail_r * math.cos(a), arm_front * mm + off, -bail_r * math.sin(a) * 1.02)))
    obj_from(tube(wire, thick * mm), "BailWire", M["bail"], root)
    for t in tips:
        obj_from(lathe([(-2 * mm, 3.2 * mm), (2 * mm, 3.2 * mm)], segs=24), "BailHub", M["steel"], root).location = t + Vector((0, 0, 0))

    # --- body (gearbox) behind the rotor, with a side cover on the crank's side (-X)
    L, BW, BH = body["length"], body["width"], body["height"]
    shape = body["shape"]
    def body_sec(t):
        # t: 0 front (at the rotor) .. 1 rear
        bulge = math.sin(math.pi * min(1.0, 0.15 + t * 0.95)) ** 0.6
        if shape == "drop":
            w = BW * (0.55 + 0.45 * bulge) * (1 - 0.35 * t ** 2)
            h = BH * (0.6 + 0.4 * bulge) * (1 - 0.45 * t ** 2.2)
            n = 2.2
        elif shape == "pebble":
            w = BW * (0.6 + 0.4 * bulge)
            h = BH * (0.62 + 0.38 * bulge) * (1 - 0.25 * t ** 3)
            n = 2.4
        elif shape == "faceted":
            w = BW * (0.6 + 0.4 * bulge)
            h = BH * (0.62 + 0.38 * bulge) * (1 - 0.3 * t ** 2.5)
            n = 4.0
        else:                                           # ribbed / heavy
            w = BW * (0.7 + 0.3 * bulge)
            h = BH * (0.7 + 0.3 * bulge)
            n = 3.4
        return (w * mm, h * mm, n)
    bpath = [Vector((0, -(1.0 + L * t) * mm, (BH * 0.06 * t) * mm)) for t in [k / 24 for k in range(25)]]
    body_ob = obj_from(loft(bpath, body_sec), "Body", M["body"], root)
    # the side cover: a disc on the crank's side with a ring of accent
    cover_y = -L * 0.45
    cov = lathe([(y * mm, r * mm) for y, r in [(0, 0), (0, BH * 0.36), (1.2, BH * 0.37), (2.0, BH * 0.33), (2.4, 0)]], segs=56)
    cov_ob = obj_from(cov, "SideCover", M["body"], root)
    cov_ob.rotation_euler = (0, 0, math.radians(90))
    cov_ob.location = (-(BW * 0.5 - 0.6) * mm, cover_y * mm, 0)
    if body["cover"] == "ring":
        ring = lathe([(y * mm, r * mm) for y, r in [(0, BH * 0.3), (0, BH * 0.36), (0.6, BH * 0.36), (0.6, BH * 0.3)]], segs=56)
        ring_ob = obj_from(ring, "CoverRing", M["accent"], root)
        ring_ob.rotation_euler = (0, 0, math.radians(90))
        ring_ob.location = (-(BW * 0.5 + 0.2) * mm, cover_y * mm, 0)
    if shape == "ribbed":
        for k in range(4):
            rb = loft([Vector(((BW * 0.5 + 0.4) * mm, -(L * (0.3 + k * 0.12)) * mm, -BH * 0.32 * mm)),
                       Vector(((BW * 0.5 + 0.4) * mm, -(L * (0.3 + k * 0.12)) * mm, BH * 0.32 * mm))],
                      lambda t: (2.2 * mm, 3.4 * mm, 3.0), up=Vector((0, 1, 0)))
            obj_from(rb, f"Rib{k}", M["body"], root)
        for a in range(4):                             # screws on the cover
            ang = math.pi / 4 + a * math.pi / 2
            s = obj_from(lathe([(0, 1.6 * mm), (0.8 * mm, 1.6 * mm), (1.2 * mm, 0)], segs=16), f"Screw{a}", M["accent"], root)
            s.rotation_euler = (0, 0, math.radians(90))
            s.location = (-(BW * 0.5 + 1.8) * mm, (cover_y + BH * 0.28 * math.cos(ang)) * mm, BH * 0.28 * math.sin(ang) * mm)
    # rear: a freespool's rear knob and lever, or a plain cap
    if body.get("rear"):
        rear_y = -(L + 1.0)
        rk = obj_from(lathe([(0, BH * 0.22 * mm), (-6 * mm, BH * 0.24 * mm), (-12 * mm, BH * 0.2 * mm), (-13 * mm, 0)], segs=48),
                      "RearKnob", M["knob"], root)
        rk.location = (0, rear_y * mm, BH * 0.06 * mm)
        lever = loft(bezier(Vector((0, rear_y * 0.82 * mm, BH * 0.45 * mm)), Vector((0, rear_y * 0.95 * mm, BH * 0.55 * mm)),
                            Vector((0, (rear_y - 6) * mm, BH * 0.55 * mm)), Vector((0, (rear_y - 12) * mm, BH * 0.42 * mm)), 12),
                     lambda t: (9 * mm * (1 - 0.3 * t), 3 * mm, 3.0))
        obj_from(lever, "FreespoolLever", M["accent"], root)
    # stem and foot: up from the body's top to the foot's plate (rod side +Z)
    st = d["stem"]
    foot_z = st["height"]
    sweep = st["sweep"]
    stem_path = bezier(Vector((0, -L * 0.42 * mm, BH * 0.3 * mm)), Vector((0, -L * 0.40 * mm, foot_z * 0.55 * mm)),
                       Vector((0, (-L * 0.42 + sweep) * mm, foot_z * 0.8 * mm)), Vector((0, (-L * 0.42 + sweep * 1.4) * mm, (foot_z - 2.0) * mm)), 20)
    obj_from(loft(stem_path, lambda t: (st["width"] * (1.0 - 0.35 * t) * mm, st["width"] * 1.6 * (1.0 - 0.5 * t) * mm, 2.6),
                  up=Vector((0, 1, 0))), "Stem", M["body"], root)
    fl = d["foot"]["length"]
    fy = (-L * 0.42 + sweep * 1.4)
    foot_path = [Vector((0, (fy - fl / 2) * mm, foot_z * mm)), Vector((0, fy * mm, (foot_z + 0.6) * mm)),
                 Vector((0, (fy + fl / 2) * mm, foot_z * mm))]
    obj_from(loft(foot_path, lambda t: (st["width"] * 1.25 * mm * (1 - 0.4 * abs(2 * t - 1) ** 3), 2.6 * mm, 3.2)),
             "Foot", M["body"], root)
    dims.update(foot_to_axis=round(foot_z, 1), foot_length=fl)

    # --- crank: a hub through the cover, the arm out and down, the knob
    ck = d["crank"]
    hub = Vector((-(BW * 0.5 + 3.0) * mm, cover_y * mm, 0))
    hub_ob = obj_from(lathe([(0, 5.5 * mm), (-4 * mm, 5.0 * mm), (-6 * mm, 3.5 * mm), (-7 * mm, 0)], segs=32), "CrankHub", M["steel"], root)
    hub_ob.rotation_euler = (0, 0, math.radians(-90))
    hub_ob.location = hub + Vector((2 * mm, 0, 0))
    arm_len = ck["arm"] * mm
    end = hub + Vector((-10 * mm, 0, -arm_len))
    arm_path = bezier(hub + Vector((-4 * mm, 0, 0)), hub + Vector((-9 * mm, 0, -arm_len * 0.25)),
                      end + Vector((0, 0, arm_len * 0.35)), end, 20)
    obj_from(loft(arm_path, lambda t: (6.5 * mm * (1 - 0.25 * t), 3.0 * mm, 3.0), up=Vector((1, 0, 0))), "CrankArm", M["body"], root)
    knob = ck["knob"]
    kx = end + Vector((-3 * mm, 0, 0))
    if knob in ("round", "power", "wood"):
        rr = {"round": 8.0, "power": 11.0, "wood": 10.0}[knob]
        ln = {"round": 16, "power": 24, "wood": 30}[knob]
        prof = [(0, 3 * mm), (-2 * mm, rr * 0.8 * mm), (-ln * 0.35 * mm, rr * mm), (-ln * 0.7 * mm, rr * mm),
                (-ln * mm, rr * 0.7 * mm), (-(ln + 1.2) * mm, 0)]
        if knob == "wood":
            prof = [(0, 3 * mm), (-1.5 * mm, rr * 0.85 * mm), (-ln * 0.5 * mm, rr * 1.05 * mm), (-ln * mm, rr * 0.85 * mm),
                    (-(ln + 1.0) * mm, 0)]
        ko = obj_from(lathe(prof, segs=40), "Knob", M["knob"], root)
        ko.rotation_euler = (0, 0, math.radians(-90))
        ko.location = kx
    else:
        if knob == "I":
            secs = lambda t: (9 * mm, 22 * mm * (0.75 + 0.25 * math.sin(math.pi * t)), 2.6)
            ln = 13
        else:   # T: a paddle across the arm
            secs = lambda t: (30 * mm * (0.7 + 0.3 * math.sin(math.pi * t)), 11 * mm, 2.5)
            ln = 15
        ko = obj_from(loft([Vector((0, 0, 0)), Vector((-ln * mm, 0, 0))], secs, up=Vector((0, 0, 1))), "Knob", M["knob"], root)
        ko.location = kx
    # --- the small parts that make it read as a real reel
    # the line roller's cheeks on the +X arm
    for dx in (-3.7, 3.7):
        ch = obj_from(lathe([(0, 0), (0, 4.4 * mm), (1.3 * mm, 4.2 * mm), (1.3 * mm, 0)], segs=32), "RollerCheek", M["rotor"], root)
        ch.rotation_euler = (0, 0, math.radians(90 if dx > 0 else -90))
        ch.location = roller.location + Vector((dx * mm, 0, 0))
    # a machined ring on the spool's front lip
    if not taper:
        ring_r = lipR + 0.35
        obj_from(lathe([(y * mm, r * mm) for y, r in [(bed1 + 0.55, ring_r - 0.3), (bed1 + 0.56, ring_r), (bed1 + 1.35, ring_r),
                                                       (bed1 + 1.36, ring_r - 0.3)]]), "LipRing",
                 M["dark"] if sp.get("grooves") else M["accent"], root)
    # ports through the skirt (lighter spool, a machined look)
    if sp.get("ports"):
        hole = min(2.6, skirt * 0.17)
        for k in range(sp["ports"]):
            a = 2 * math.pi * (k + 0.5) / sp["ports"]
            c = Vector((math.cos(a), 0, math.sin(a)))
            yc = (spool_rear + skirt * 0.62) * mm
            cut = bpy.data.objects.new("port", bpy.data.meshes.new("port"))
            bpy.context.scene.collection.objects.link(cut)
            cb = loft([Vector((0, yc, 0)) + c * (skirtR - 4) * mm, Vector((0, yc, 0)) + c * (skirtR + 3) * mm],
                      lambda t: (hole * 2 * mm, hole * 1.3 * mm, 2.0), up=Vector((0, 1, 0)))
            cb.to_mesh(cut.data)
            cb.free()
            subtract(spool_ob, cut)
    # screws on the side cover (the ribbed body has its own), a cap over the main gear's shaft on the other side
    if shape != "ribbed":
        for a in range(3):
            ang = math.pi / 2 + a * 2 * math.pi / 3
            s_ob = obj_from(lathe([(0, 1.3 * mm), (0.6 * mm, 1.3 * mm), (0.9 * mm, 0)], segs=16), f"Screw{a}", M["steel"], root)
            s_ob.rotation_euler = (0, 0, math.radians(90))
            s_ob.location = (-(BW * 0.5 + 1.6) * mm, (cover_y + BH * 0.27 * math.cos(ang)) * mm, BH * 0.27 * math.sin(ang) * mm)
    cap = obj_from(lathe([(0, 0), (0, BH * 0.17 * mm), (1.6 * mm, BH * 0.16 * mm), (2.4 * mm, BH * 0.1 * mm), (2.6 * mm, 0)], segs=48),
                   "GearCap", M["accent"] if body["cover"] == "ring" else M["body"], root)
    cap.rotation_euler = (0, 0, math.radians(-90))
    cap.location = ((BW * 0.5 - 0.8) * mm, cover_y * mm, 0)
    # the anti-reverse switch under the body's rear
    _, half_h, _ = body_sec(0.86)
    sw = loft([Vector((0, -L * 0.86 * mm, -(half_h * 0.5 - 1.5 * mm))), Vector((0, -L * 0.86 * mm, -(half_h * 0.5 + 4.5 * mm)))],
              lambda t: (7 * mm * (1 - 0.3 * t), 2.6 * mm, 2.8), up=Vector((0, 1, 0)))
    obj_from(sw, "AntiReverse", M["dark"], root)
    # the crank's knob: a collar on the arm, an end cap on a round knob
    collar = obj_from(lathe([(0, 3.4 * mm), (-3.0 * mm, 3.4 * mm), (-3.4 * mm, 2.6 * mm)], segs=24), "KnobCollar", M["steel"], root)
    collar.rotation_euler = (0, 0, math.radians(-90))
    collar.location = end
    if knob in ("round", "power", "wood"):
        ec = obj_from(lathe([(0, rr * 0.55 * mm), (-0.8 * mm, rr * 0.5 * mm), (-1.1 * mm, 0)], segs=32), "KnobCap",
                      M["steel"] if knob != "wood" else M["accent"], root)
        ec.rotation_euler = (0, 0, math.radians(-90))
        ec.location = kx + Vector((-(ln + (1.0 if knob == "wood" else 1.2) - 0.3) * mm, 0, 0))
    for o in root.children:
        o.select_set(False)
    dims.update(spool_lip_d=round(2 * lipR, 1), wound_d=round(2 * R, 1), core_d=round(2 * core, 1), winding_w=round(W, 1),
                stroke=round(W * 0.85, 1), body_length=L, body_width=BW, body_height=BH, crank_arm=ck["arm"],
                overall_length=round(L + 1 + tip + (13 if body.get("rear") else 0), 1))
    return root, dims


# ---------------------------------------------------------------- scene, camera, render
def setup_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    try:
        prefs = bpy.context.preferences.addons["cycles"].preferences
        for kind in ("OPTIX", "CUDA", "HIP", "METAL", "ONEAPI"):
            try:
                prefs.compute_device_type = kind
                prefs.get_devices()
                if any(dv.type == kind for dv in prefs.devices):
                    for dv in prefs.devices:
                        dv.use = True
                    sc.cycles.device = "GPU"
                    break
            except Exception:
                continue
    except Exception:
        pass
    sc.cycles.samples = SAMPLES
    sc.cycles.use_denoising = True
    sc.render.resolution_x, sc.render.resolution_y = 1400, 1000
    sc.render.film_transparent = True
    sc.render.image_settings.color_mode = "RGBA"
    sc.view_settings.view_transform = "AgX"
    world = bpy.data.worlds.new("Studio")
    sc.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes["Background"]
    # a soft studio gradient (brighter above), so metals have something to reflect
    tex = world.node_tree.nodes.new("ShaderNodeTexGradient")
    coord = world.node_tree.nodes.new("ShaderNodeTexCoord")
    mapn = world.node_tree.nodes.new("ShaderNodeMapping")
    mapn.inputs["Rotation"].default_value = (0, math.radians(-90), 0)
    ramp = world.node_tree.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (0.18, 0.19, 0.2, 1)
    ramp.color_ramp.elements[1].color = (0.95, 0.95, 0.95, 1)
    links = world.node_tree.links
    links.new(coord.outputs["Generated"], mapn.inputs["Vector"])
    links.new(mapn.outputs["Vector"], tex.inputs["Vector"])
    links.new(tex.outputs["Color"], ramp.inputs["Fac"])
    links.new(ramp.outputs["Color"], bg.inputs["Color"])
    bg.inputs["Strength"].default_value = 0.35
    lights = (("Key", (55, 0, -40), 5.0, 0.6), ("Rim", (60, 0, 150), 3.0, 0.4), ("Fill", (75, 0, 60), 1.2, 1.2))
    if os.path.exists(HDRI):
        # Poly Haven's small studio (CC0): soft boxes for the metals to mirror; one sun for a crisp shadow
        env = world.node_tree.nodes.new("ShaderNodeTexEnvironment")
        env.image = bpy.data.images.load(HDRI)
        emap = world.node_tree.nodes.new("ShaderNodeMapping")
        emap.inputs["Rotation"].default_value = (0, 0, math.radians(70))
        ecoord = world.node_tree.nodes.new("ShaderNodeTexCoord")
        links.new(ecoord.outputs["Generated"], emap.inputs["Vector"])
        links.new(emap.outputs["Vector"], env.inputs["Vector"])
        links.new(env.outputs["Color"], bg.inputs["Color"])
        bg.inputs["Strength"].default_value = 1.1
        lights = (("Key", (50, 0, -40), 2.2, 0.35),)
    for name, rot, energy, size in lights:
        ld = bpy.data.lights.new(name, "SUN")
        ld.energy = energy
        ld.angle = size
        lo = bpy.data.objects.new(name, ld)
        lo.rotation_euler = tuple(math.radians(a) for a in rot)
        sc.collection.objects.link(lo)
    # a floor that only catches the shadow
    bpy.ops.mesh.primitive_plane_add(size=4)
    floor = bpy.context.active_object
    floor.name = "Floor"
    floor.is_shadow_catcher = True
    return sc


def frame_camera(sc, root, direction, ortho=False, up=(0, 0, 1), margin=1.25):
    cam_d = bpy.data.cameras.new("Cam")
    cam = bpy.data.objects.new("Cam", cam_d)
    sc.collection.objects.link(cam)
    sc.camera = cam
    pts = []
    for o in root.children_recursive:
        if o.type == "MESH":
            pts += [o.matrix_world @ Vector(c) for c in o.bound_box]
    lo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    c = (lo + hi) / 2
    size = (hi - lo).length
    dvec = Vector(direction).normalized()
    if ortho:
        cam_d.type = "ORTHO"
        cam_d.ortho_scale = size * margin * 0.82
        cam.location = c + dvec * size * 3
    else:
        cam_d.lens = 85
        cam.location = c + dvec * size * 2.4 * margin
    look = (c - cam.location).normalized()
    # the camera's local Y towards the world's up (the reel's foot); looking straight down, towards +Y (the rod's tip)
    upv = Vector(up) if abs(Vector(up).dot(look)) < 0.95 else Vector((0, 1, 0))
    right = look.cross(upv).normalized()
    cam_up = right.cross(look).normalized()
    cam.rotation_euler = Matrix((right, cam_up, -look)).transposed().to_euler()
    cam_d.clip_start = 0.001
    sc.collection.objects.get("Floor").location.z = lo.z - 0.0005
    return cam


def render(sc, path):
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)


def main():
    os.makedirs(OUT, exist_ok=True)
    for key, d in DESIGNS.items():
        if ONLY and key not in ONLY:
            continue
        sc = setup_scene()
        root, dims = build(d)
        # the reel hangs under the rod in the game: show it foot up (as built), from the angler's left and above
        views = {"hero": ((-1.0, 0.9, 0.55), False), "side": ((-1, 0, 0), True), "front": ((0, 1, 0), True),
                 "top": ((0.0, -0.25, 1), True)}
        for name, (direction, ortho) in views.items():
            cam = frame_camera(sc, root, direction, ortho)
            render(sc, os.path.join(OUT, f"{key}_{name}.png"))
            bpy.data.objects.remove(cam, do_unlink=True)
        info = {k: v for k, v in d.items() if k in ("brand", "series", "size", "kind", "title", "idea", "notes", "colors")}
        info["dims_mm"] = dims
        json.dump(info, open(os.path.join(OUT, f"{key}.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        if GLB:
            bpy.ops.object.select_all(action="DESELECT")
            for o in root.children_recursive:
                o.select_set(True)
            bpy.ops.export_scene.gltf(filepath=os.path.join(OUT, f"{key}.glb"), use_selection=True)
        print(f"DESIGN {key}: {dims}")


main()

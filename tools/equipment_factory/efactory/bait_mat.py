"""Materials of the hook-bait factory (Cycles, node math only, nothing downloaded).

Bait bodies take their colouring from the mesh's "Col" attribute (the same colours the GLB carries to the game) and
add only micro detail in the shader (bump, roughness wander, speckle). Micro scales are real: object coordinates are
metres, so a noise scale of 10000 gives features of ~0.1 mm. Every value here is chosen by eye against photographs of
the real thing (P), not measured.
"""
import bpy

from . import mat as base


def _attr(nt, name="Col"):
    a = nt.nodes.new('ShaderNodeAttribute')
    a.attribute_name = name
    a.location = (-700, 300)
    return a


def _mix_rgb(nt, a, b, fac, blend='MULTIPLY'):
    m = nt.nodes.new('ShaderNodeMix')
    m.data_type = 'RGBA'
    m.blend_type = blend
    m.inputs['Factor'].default_value = fac
    nt.links.new(a, m.inputs[6])
    nt.links.new(b, m.inputs[7])
    return m.outputs[2]


def _sss(b, weight, radius, scale):
    for k, v in (('Subsurface Weight', weight), ('Subsurface Scale', scale)):
        if k in b.inputs:
            b.inputs[k].default_value = v
    if 'Subsurface Radius' in b.inputs:
        b.inputs['Subsurface Radius'].default_value = radius


def _thin_film(b, nm, ior=1.45):
    if 'Thin Film Thickness' in b.inputs:
        b.inputs['Thin Film Thickness'].default_value = nm
        b.inputs['Thin Film IOR'].default_value = ior


def _vary(nt, colour_socket, scale, amount):
    """Colour times a gentle low-frequency wander (no two millimetres alike)."""
    tc = base._tex_coord(nt)
    n = base._noise(nt, scale, 3.0, 0.5, tc.outputs['Object'], (-700, 50))
    mr = nt.nodes.new('ShaderNodeMapRange')
    mr.inputs['To Min'].default_value = 1 - amount
    mr.inputs['To Max'].default_value = 1 + amount
    nt.links.new(n.outputs['Fac'], mr.inputs['Value'])
    mul = nt.nodes.new('ShaderNodeVectorMath')
    mul.operation = 'SCALE'
    nt.links.new(colour_socket, mul.inputs[0])
    nt.links.new(mr.outputs['Result'], mul.inputs['Scale'])
    return mul.outputs[0], tc


# ---------------------------------------------------------------- hook finishes

FINISHES = {
    # base colour (linear), metallic, roughness, coat, note
    "nickel": ((0.70, 0.69, 0.66), 1.0, 0.13, 0.0, "bright nickel plate"),
    "black_nickel": ((0.10, 0.10, 0.11), 1.0, 0.2, 0.0, "black nickel: dark mirror"),
    "bronze": ((0.50, 0.32, 0.15), 1.0, 0.26, 0.0, "bronzed (lacquered brown) high carbon steel"),
    "red": ((0.42, 0.025, 0.02), 0.65, 0.28, 0.6, "red lacquer over steel"),
    "gold": ((0.85, 0.62, 0.28), 1.0, 0.18, 0.0, "gold plated"),
    "ptfe": ((0.05, 0.055, 0.06), 0.25, 0.55, 0.0, "PTFE (teflon) coat: matt dark grey, no glare"),
}


def hook_finish(kind, name=None):
    col, met, rough, coat, _ = FINISHES[kind]
    m, nt, b = base._bsdf(name or "Hook_" + kind)
    base._set(b, base=col, metallic=met, rough=rough, coat=coat, coat_rough=0.08)
    tc = base._rough_var(nt, b, rough, 0.04, 30000.0)
    # drawing marks along the wire and fine pitting of the plating: 10-30 um
    fine = base._noise(nt, 60000.0, 2.0, 0.5, tc.outputs['Object'], (-600, -300))
    base._bump(nt, b, fine.outputs['Fac'], 0.04, 0.000004)
    return m


# ---------------------------------------------------------------- baits

def worm(name="Worm"):
    """Earthworm skin: colour from Col, a wet mucus coat, iridescent cuticle (thin film), translucent flesh."""
    m, nt, b = base._bsdf(name)
    a = _attr(nt)
    c, tc = _vary(nt, a.outputs['Color'], 900.0, 0.12)
    nt.links.new(c, b.inputs['Base Color'])
    base._set(b, metallic=0.0, rough=0.42, coat=0.7, coat_rough=0.1, spec=0.5)
    _sss(b, 0.45, (1.0, 0.28, 0.18), 0.0014)
    # the mucus film is patchy: coat weight wanders 0.35..0.85 over a few millimetres
    nc = base._noise(nt, 350.0, 3.0, 0.6, tc.outputs['Object'], (-600, 600))
    mc = nt.nodes.new('ShaderNodeMapRange')
    mc.inputs['To Min'].default_value = 0.3
    mc.inputs['To Max'].default_value = 0.9
    nt.links.new(nc.outputs['Fac'], mc.inputs['Value'])
    nt.links.new(mc.outputs['Result'], b.inputs['Coat Weight'])
    _thin_film(b, 320.0, 1.42)
    # fine skin creases and setae pits (0.05-0.15 mm)
    n1 = base._noise(nt, 9000.0, 4.0, 0.55, tc.outputs['Object'], (-600, -350))
    base._bump(nt, b, n1.outputs['Fac'], 0.12, 0.00002)
    return m


def maggot(name="Maggot"):
    """Blowfly larva: creamy, very translucent, faintly moist; spinule bands show only as fine roughness."""
    m, nt, b = base._bsdf(name)
    a = _attr(nt)
    c, tc = _vary(nt, a.outputs['Color'], 1500.0, 0.06)
    nt.links.new(c, b.inputs['Base Color'])
    base._set(b, metallic=0.0, rough=0.42, coat=0.4, coat_rough=0.22, spec=0.45)
    _sss(b, 1.0, (1.0, 0.78, 0.5), 0.0016)
    n1 = base._noise(nt, 16000.0, 3.0, 0.5, tc.outputs['Object'], (-600, -350))
    base._bump(nt, b, n1.outputs['Fac'], 0.08, 0.00001)
    return m


def spiracle(name="Spiracle"):
    m, nt, b = base._bsdf(name)
    base._set(b, base=(0.07, 0.035, 0.015), metallic=0.0, rough=0.35, spec=0.5)
    return m


def corn(name="Corn"):
    """Canned sweet corn: waxy translucent pericarp over yellow endosperm, wet."""
    m, nt, b = base._bsdf(name)
    a = _attr(nt)
    c, tc = _vary(nt, a.outputs['Color'], 700.0, 0.06)
    nt.links.new(c, b.inputs['Base Color'])
    base._set(b, metallic=0.0, rough=0.3, coat=0.8, coat_rough=0.04, spec=0.5)
    _sss(b, 0.9, (1.0, 0.55, 0.12), 0.0022)
    n1 = base._noise(nt, 4000.0, 3.0, 0.5, tc.outputs['Object'], (-600, -350))
    base._bump(nt, b, n1.outputs['Fac'], 0.05, 0.00003)
    return m


def boilie(colour, speck_dark, speck_light, name="Boilie"):
    """A rolled and boiled paste ball: matt, dusty, with specks of crushed seed and meal, fine grain and pits."""
    m, nt, b = base._bsdf(name)
    base._set(b, base=colour)          # kept as the constant the GLB gets until the bake
    tc = base._tex_coord(nt)
    obj = tc.outputs['Object']
    # base mottling
    n0 = base._noise(nt, 600.0, 4.0, 0.6, obj, (-900, 400))
    r0 = nt.nodes.new('ShaderNodeValToRGB')
    r0.color_ramp.elements[0].color = (*[c * 0.82 for c in colour], 1)
    r0.color_ramp.elements[1].color = (*[min(1.0, c * 1.12) for c in colour], 1)
    nt.links.new(n0.outputs['Fac'], r0.inputs['Fac'])
    # specks: voronoi cells, a few dark and a few light (0.2-0.6 mm)
    col = r0.outputs['Color']
    for sc, colr, thr, seed in ((1700.0, speck_dark, 0.12, 0.0), (2400.0, speck_light, 0.1, 7.0)):
        v = nt.nodes.new('ShaderNodeTexVoronoi')
        v.inputs['Scale'].default_value = sc
        if 'Randomness' in v.inputs:
            v.inputs['Randomness'].default_value = 1.0
        mp = nt.nodes.new('ShaderNodeMapping')
        mp.inputs['Location'].default_value = (seed, seed * 0.5, 0)
        nt.links.new(obj, mp.inputs['Vector'])
        # warp the lookup with fine noise: particles become irregular crumbs, not discs
        wn = base._noise(nt, sc * 3.0, 2.0, 0.6, obj, (-1100, -200))
        wv = nt.nodes.new('ShaderNodeVectorMath')
        wv.operation = 'MULTIPLY_ADD'
        nt.links.new(wn.outputs['Color'], wv.inputs[0])
        wv.inputs[1].default_value = (0.35 / sc, 0.35 / sc, 0.35 / sc)
        nt.links.new(mp.outputs[0], wv.inputs[2])
        nt.links.new(wv.outputs[0], v.inputs['Vector'])
        # cells whose random colour is under thr become specks, the speck is the cell's centre disc
        sepc = nt.nodes.new('ShaderNodeSeparateColor')
        nt.links.new(v.outputs['Color'], sepc.inputs[0])
        lt = nt.nodes.new('ShaderNodeMath')
        lt.operation = 'LESS_THAN'
        lt.inputs[1].default_value = thr
        nt.links.new(sepc.outputs[0], lt.inputs[0])
        # each particle its own size: radius 0.12..0.42 of the cell from the cell's random green channel
        rad = nt.nodes.new('ShaderNodeMapRange')
        rad.inputs['To Min'].default_value = 0.12
        rad.inputs['To Max'].default_value = 0.42
        nt.links.new(sepc.outputs[1], rad.inputs['Value'])
        disc = nt.nodes.new('ShaderNodeMath')
        disc.operation = 'LESS_THAN'
        nt.links.new(v.outputs['Distance'], disc.inputs[0])
        nt.links.new(rad.outputs['Result'], disc.inputs[1])
        both = nt.nodes.new('ShaderNodeMath')
        both.operation = 'MULTIPLY'
        nt.links.new(lt.outputs[0], both.inputs[0])
        nt.links.new(disc.outputs[0], both.inputs[1])
        mix = nt.nodes.new('ShaderNodeMix')
        mix.data_type = 'RGBA'
        nt.links.new(both.outputs[0], mix.inputs['Factor'])
        nt.links.new(col, mix.inputs[6])
        shade = nt.nodes.new('ShaderNodeMapRange')
        shade.inputs['To Min'].default_value = 0.55
        shade.inputs['To Max'].default_value = 1.3
        nt.links.new(sepc.outputs[2], shade.inputs['Value'])
        sc_col = nt.nodes.new('ShaderNodeVectorMath')
        sc_col.operation = 'SCALE'
        sc_col.inputs[0].default_value = colr
        nt.links.new(shade.outputs['Result'], sc_col.inputs['Scale'])
        nt.links.new(sc_col.outputs[0], mix.inputs[7])
        col = mix.outputs[2]
    nt.links.new(col, b.inputs['Base Color'])
    base._set(b, metallic=0.0, rough=0.8, spec=0.4, sheen=0.25, sheen_rough=0.6)
    _sss(b, 0.08, (1.0, 0.6, 0.4), 0.0006)
    # grain: fine noise plus pits (voronoi F1 dips)
    g = base._noise(nt, 9000.0, 3.0, 0.6, obj, (-600, -350))
    pits = nt.nodes.new('ShaderNodeTexVoronoi')
    pits.inputs['Scale'].default_value = 2600.0
    nt.links.new(obj, pits.inputs['Vector'])
    pw = nt.nodes.new('ShaderNodeMath')
    pw.operation = 'POWER'
    pw.inputs[1].default_value = 0.4
    nt.links.new(pits.outputs['Distance'], pw.inputs[0])
    add = nt.nodes.new('ShaderNodeMath')
    add.operation = 'MULTIPLY_ADD'
    add.inputs[2].default_value = 0.0
    nt.links.new(g.outputs['Fac'], add.inputs[0])
    add.inputs[1].default_value = 0.6
    add2 = nt.nodes.new('ShaderNodeMath')
    add2.operation = 'ADD'
    nt.links.new(add.outputs[0], add2.inputs[0])
    nt.links.new(pw.outputs[0], add2.inputs[1])
    base._bump(nt, b, add2.outputs[0], 0.35, 0.00006)
    return m


def bread(name="Bread"):
    m, nt, b = base._bsdf(name)
    a = _attr(nt)
    c, tc = _vary(nt, a.outputs['Color'], 1200.0, 0.05)
    nt.links.new(c, b.inputs['Base Color'])
    base._set(b, metallic=0.0, rough=0.88, spec=0.35, sheen=0.4, sheen_rough=0.5)
    _sss(b, 0.25, (1.0, 0.9, 0.7), 0.0008)
    n1 = base._noise(nt, 7000.0, 5.0, 0.6, tc.outputs['Object'], (-600, -350))
    base._bump(nt, b, n1.outputs['Fac'], 0.3, 0.00005)
    return m


def braid(colour, name="Braid"):
    """Coated braid with its plaits: diagonal ridges from the UV (u round, v = mm / 100), 4 carriers, 1.1 mm lay."""
    m, nt, b = base._bsdf(name)
    base._set(b, base=colour, metallic=0.0, rough=0.5, sheen=0.4, sheen_rough=0.4, spec=0.45)
    uv = nt.nodes.new('ShaderNodeUVMap')
    uv.uv_map = "UVMap"
    sep = nt.nodes.new('ShaderNodeSeparateXYZ')
    nt.links.new(uv.outputs[0], sep.inputs[0])
    a = nt.nodes.new('ShaderNodeMath')
    a.operation = 'MULTIPLY'
    a.inputs[1].default_value = 100.0 / 1.1          # lays per mm
    nt.links.new(sep.outputs['Y'], a.inputs[0])
    u4 = nt.nodes.new('ShaderNodeMath')
    u4.operation = 'MULTIPLY_ADD'
    u4.inputs[1].default_value = 4.0
    nt.links.new(sep.outputs['X'], u4.inputs[0])
    nt.links.new(a.outputs[0], u4.inputs[2])
    sw = nt.nodes.new('ShaderNodeMath')
    sw.operation = 'PINGPONG'
    sw.inputs[1].default_value = 0.5
    nt.links.new(u4.outputs[0], sw.inputs[0])
    base._bump(nt, b, sw.outputs[0], 0.5, 0.00003)
    return m


def plastic_clear(colour, name="StopPlastic"):
    m, nt, b = base._bsdf(name)
    base._set(b, base=colour, metallic=0.0, rough=0.18, transmission=0.55, ior=1.49, spec=0.5)
    return m


def steel_rule(name="RuleSteel"):
    """Satin (matt-chromed) rule: a brushed mirror reflected the dark studio and the black ticks vanished on it."""
    m, nt, b = base._bsdf(name)
    base._set(b, base=(0.6, 0.6, 0.6), metallic=0.25, rough=0.5)
    return m


def ink(name="RuleInk"):
    m, nt, b = base._bsdf(name)
    base._set(b, base=(0.012, 0.012, 0.012), metallic=0.0, rough=0.6)
    return m


def library(spec):
    bt = spec.get("boilie", {})
    return {
        "worm": worm(), "maggot": maggot(), "spiracle": spiracle(), "corn": corn(), "bread": bread(),
        "boilie": boilie(tuple(bt.get("colour_lin", (0.5, 0.11, 0.035))), tuple(bt.get("speck_dark_lin", (0.03, 0.015, 0.008))),
                         tuple(bt.get("speck_light_lin", (0.7, 0.55, 0.25)))),
        "braid": braid(tuple(spec.get("hair", {}).get("colour_lin", (0.05, 0.065, 0.035)))),
        "stop": plastic_clear(tuple(spec.get("hair", {}).get("stop_colour_lin", (0.16, 0.22, 0.09)))),
        "rule": steel_rule(), "ink": ink(),
        **library_more(),
    }


def game_material(src, name):
    """A glTF-safe copy for the export: Base Color straight from the "Col" attribute (or the source's constant),
    constant roughness/metallic; glTF has no node math, the baked maps are the next step (BAIT_GENERATOR_SPEC.md)."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    sb = next((n for n in src.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'), None)
    uses_col = any(n.type == 'ATTRIBUTE' and n.attribute_name == "Col" for n in src.node_tree.nodes)
    if uses_col:
        ca = nt.nodes.new('ShaderNodeVertexColor')
        ca.layer_name = "Col"
        nt.links.new(ca.outputs['Color'], b.inputs['Base Color'])
    elif sb is not None:
        b.inputs['Base Color'].default_value = sb.inputs['Base Color'].default_value
    if sb is not None:
        for k in ('Metallic', 'Roughness'):
            b.inputs[k].default_value = sb.inputs[k].default_value
    return m


# ---------------------------------------------------------------- v0.2: grains, pellet, paste, insects

def organic(name, rough=0.5, coat=0.0, coat_rough=0.2, sss=0.0, sss_radius=(1.0, 0.8, 0.5), sss_scale=0.001,
            bump_scale=6000.0, bump=0.1, bump_dist=0.00003, vary=0.06, spec=0.5, film=0.0, sheen=0.0):
    """A body coloured by its "Col" attribute: roughness, wet coat, translucency and micro relief as parameters."""
    m, nt, b = base._bsdf(name)
    a = _attr(nt)
    c, tc = _vary(nt, a.outputs['Color'], 900.0, vary)
    nt.links.new(c, b.inputs['Base Color'])
    base._set(b, metallic=0.0, rough=rough, coat=coat, coat_rough=coat_rough, spec=spec, sheen=sheen, sheen_rough=0.5)
    if sss > 0:
        _sss(b, sss, sss_radius, sss_scale)
    if film > 0:
        _thin_film(b, film, 1.45)
    n1 = base._noise(nt, bump_scale, 4.0, 0.55, tc.outputs['Object'], (-600, -350))
    base._bump(nt, b, n1.outputs['Fac'], bump, bump_dist)
    return m


def _math(nt, op, a, b=None, clamp=False):
    n = nt.nodes.new('ShaderNodeMath')
    n.operation = op
    n.use_clamp = clamp
    for i, v in enumerate((a, b)):
        if v is None:
            continue
        if isinstance(v, (int, float)):
            n.inputs[i].default_value = v
        else:
            nt.links.new(v, n.inputs[i])
    return n.outputs[0]


def _wing_veins(nt, along=22.0, across=8.0, width=0.07):
    """Vein lines from the wing sheet's own UVMap (x across the chord, y along the wing): `across` longitudinal veins,
    `along` crossveins wavering a little; 1 on a vein. Drawn in the material, they stay sharp at any bake size (the
    sheet's 30 x 14 colour grid blurred them away)."""
    uv = nt.nodes.new('ShaderNodeUVMap')
    uv.uv_map = "UVMap"
    sep = nt.nodes.new('ShaderNodeSeparateXYZ')
    nt.links.new(uv.outputs['UV'], sep.inputs[0])
    x, y = sep.outputs['X'], sep.outputs['Y']

    def line(coord, k, w):
        f = _math(nt, 'FRACT', _math(nt, 'MULTIPLY', coord, k))
        return _math(nt, 'GREATER_THAN', _math(nt, 'ABSOLUTE', _math(nt, 'SUBTRACT', f, 0.5)), 0.5 - w / 2)
    wob = _math(nt, 'ADD', y, _math(nt, 'MULTIPLY', _math(nt, 'SINE', _math(nt, 'MULTIPLY', x, 19.0)), 0.006))
    return _math(nt, 'MAXIMUM', line(x, across, width), line(wob, along, width * 0.8))


def membrane(name="Wing"):
    """Insect wing: thin, see-through, faint interference colours, veins drawn from the sheet's UV; both faces drawn."""
    m, nt, b = base._bsdf(name)
    a = _attr(nt)
    mix = nt.nodes.new('ShaderNodeMix')
    mix.data_type = 'RGBA'
    mix.blend_type = 'MULTIPLY'
    nt.links.new(_wing_veins(nt), mix.inputs['Factor'])
    nt.links.new(a.outputs['Color'], mix.inputs[6])
    mix.inputs[7].default_value = (0.38, 0.36, 0.33, 1.0)
    nt.links.new(mix.outputs[2], b.inputs['Base Color'])
    base._set(b, metallic=0.0, rough=0.25, spec=0.5, transmission=0.55, ior=1.4)
    _thin_film(b, 380.0, 1.5)
    m.use_backface_culling = False
    return m


def library_more():
    return {
        "grain": organic("Grain", rough=0.38, coat=0.35, coat_rough=0.15, sss=0.6, sss_radius=(1.0, 0.85, 0.55),
                         sss_scale=0.0012, bump_scale=5000.0, bump=0.08),
        "hemp": organic("Hemp", rough=0.34, coat=0.5, coat_rough=0.12, sss=0.0, bump_scale=9000.0, bump=0.1),
        "pellet": organic("Pellet", rough=0.6, coat=0.25, coat_rough=0.3, bump_scale=2500.0, bump=0.35,
                          bump_dist=0.00008, vary=0.1),
        "paste": organic("Paste", rough=0.7, sss=0.3, sss_radius=(1.0, 0.85, 0.6), sss_scale=0.0008,
                         bump_scale=2200.0, bump=0.15, bump_dist=0.00006, sheen=0.2),
        "chitin": organic("Chitin", rough=0.45, coat=0.22, coat_rough=0.25, bump_scale=12000.0, bump=0.08, spec=0.5,
                          sheen=0.15),
        # cockchafer elytra and pronotum: matt under a felt of fine hairs (sheen), hardly any coat
        "hairy": organic("ChitinHairy", rough=0.74, coat=0.03, coat_rough=0.5, bump_scale=22000.0, bump=0.12,
                         spec=0.38, sheen=0.6),
        "grub": organic("Grub", rough=0.4, coat=0.35, coat_rough=0.2, sss=1.0, sss_radius=(1.0, 0.85, 0.6),
                        sss_scale=0.002, bump_scale=14000.0, bump=0.06),
        "soft": organic("SoftInsect", rough=0.45, coat=0.25, sss=0.6, sss_radius=(1.0, 0.8, 0.5), sss_scale=0.0008,
                        bump_scale=12000.0, bump=0.05),
        "wing": membrane(),
    }

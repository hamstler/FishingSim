"""Procedural PBR materials for Cycles (the master and the product renders).

Every material is built from node math only (no downloaded pictures), so a build is reproducible offline. Micro detail
is at real scale: texture coordinates are object space in metres, so a noise scale of 4000 means features of ~0.25 mm.
The game gets these surfaces through baked maps (see docs/FishingEquipmentFactory/MATERIAL_LIBRARY.md).
"""
import bpy

_cache = {}


def _bsdf(name):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    out.location = (600, 0)
    b = nt.nodes.new('ShaderNodeBsdfPrincipled')
    b.location = (300, 0)
    nt.links.new(b.outputs[0], out.inputs['Surface'])
    return m, nt, b


def _set(b, **kw):
    names = {
        'base': 'Base Color', 'metallic': 'Metallic', 'rough': 'Roughness', 'aniso': 'Anisotropic',
        'aniso_rot': 'Anisotropic Rotation', 'coat': 'Coat Weight', 'coat_rough': 'Coat Roughness',
        'spec': 'Specular IOR Level', 'sheen': 'Sheen Weight', 'sheen_rough': 'Sheen Roughness',
        'ior': 'IOR', 'transmission': 'Transmission Weight', 'sss': 'Subsurface Weight',
        'emit': 'Emission Color', 'emit_strength': 'Emission Strength',
    }
    for k, v in kw.items():
        sock = b.inputs.get(names[k])
        if sock is None:
            continue
        if k in ('base', 'emit'):
            sock.default_value = (v[0], v[1], v[2], 1.0)
        else:
            sock.default_value = v


def _tex_coord(nt):
    tc = nt.nodes.new('ShaderNodeTexCoord')
    tc.location = (-900, 0)
    return tc


def _noise(nt, scale, detail=4.0, rough=0.55, coord=None, loc=(-600, 0)):
    n = nt.nodes.new('ShaderNodeTexNoise')
    n.location = loc
    n.inputs['Scale'].default_value = scale
    n.inputs['Detail'].default_value = detail
    n.inputs['Roughness'].default_value = rough
    if coord is not None:
        nt.links.new(coord, n.inputs['Vector'])
    return n


def _bump(nt, b, height_socket, strength, distance=0.0002, loc=(0, -300)):
    bp = nt.nodes.new('ShaderNodeBump')
    bp.location = loc
    bp.inputs['Strength'].default_value = strength
    bp.inputs['Distance'].default_value = distance
    nt.links.new(height_socket, bp.inputs['Height'])
    nt.links.new(bp.outputs['Normal'], b.inputs['Normal'])
    return bp


def _rough_var(nt, b, base, spread, scale):
    """Roughness that wanders a little over the surface (no two spots identical, as on a real part)."""
    tc = _tex_coord(nt)
    n = _noise(nt, scale, 2.0, 0.5, tc.outputs['Object'], (-600, 250))
    mr = nt.nodes.new('ShaderNodeMapRange')
    mr.location = (-300, 250)
    mr.inputs['To Min'].default_value = base - spread
    mr.inputs['To Max'].default_value = base + spread
    nt.links.new(n.outputs['Fac'], mr.inputs['Value'])
    nt.links.new(mr.outputs['Result'], b.inputs['Roughness'])
    return tc


def _radial_tangent(nt, b, axis):
    t = nt.nodes.new('ShaderNodeTangent')
    t.location = (0, -550)
    t.direction_type = 'RADIAL'
    t.axis = axis
    nt.links.new(t.outputs['Tangent'], b.inputs['Tangent'])


def graphite_satin(colour, name='GraphiteSatin'):
    """Moulded graphite composite under a satin clear coat: fine moulding texture, soft highlight."""
    m, nt, b = _bsdf(name)
    _set(b, base=colour, metallic=0.0, rough=0.42, coat=0.45, coat_rough=0.16, spec=0.5)
    tc = _rough_var(nt, b, 0.42, 0.05, 900.0)
    fine = _noise(nt, 5200.0, 3.0, 0.6, tc.outputs['Object'], (-600, -300))
    _bump(nt, b, fine.outputs['Fac'], 0.05, 0.00004)
    return m


def anodized(colour, name='Anodized', rough=0.3, axis='Y', turned=True):
    """Anodized aluminium: coloured metal, anisotropic highlight from the turning marks round the axis."""
    m, nt, b = _bsdf(name)
    _set(b, base=colour, metallic=1.0, rough=rough, aniso=0.55 if turned else 0.0)
    tc = _rough_var(nt, b, rough, 0.04, 700.0)
    if turned:
        _radial_tangent(nt, b, axis)
        # turning grooves: rings at 0.06 mm pitch measured from the axis
        sep = nt.nodes.new('ShaderNodeSeparateXYZ')
        sep.location = (-700, -350)
        nt.links.new(tc.outputs['Object'], sep.inputs[0])
        comb = nt.nodes.new('ShaderNodeCombineXYZ')
        comb.location = (-550, -350)
        a, c = {'Y': ('X', 'Z'), 'X': ('Y', 'Z'), 'Z': ('X', 'Y')}[axis]
        nt.links.new(sep.outputs[a], comb.inputs['X'])
        nt.links.new(sep.outputs[c], comb.inputs['Y'])
        ln = nt.nodes.new('ShaderNodeVectorMath')
        ln.operation = 'LENGTH'
        ln.location = (-400, -350)
        nt.links.new(comb.outputs[0], ln.inputs[0])
        mul = nt.nodes.new('ShaderNodeMath')
        mul.operation = 'MULTIPLY'
        mul.inputs[1].default_value = 1.0 / 0.00006 * 6.283
        mul.location = (-250, -350)
        nt.links.new(ln.outputs['Value'], mul.inputs[0])
        sn = nt.nodes.new('ShaderNodeMath')
        sn.operation = 'SINE'
        sn.location = (-100, -350)
        nt.links.new(mul.outputs[0], sn.inputs[0])
        _bump(nt, b, sn.outputs[0], 0.03, 0.00002, (100, -350))
    return m


def polished(colour, name='Polished', rough=0.07):
    m, nt, b = _bsdf(name)
    _set(b, base=colour, metallic=1.0, rough=rough)
    tc = _rough_var(nt, b, rough, 0.02, 1500.0)
    scratches = _noise(nt, 9000.0, 1.0, 0.3, tc.outputs['Object'], (-600, -300))
    _bump(nt, b, scratches.outputs['Fac'], 0.015, 0.00001)
    return m


def brushed(colour, name='Brushed', rough=0.28, axis='X'):
    """Machined/brushed metal with an anisotropic streak round the given axis."""
    m, nt, b = _bsdf(name)
    _set(b, base=colour, metallic=1.0, rough=rough, aniso=0.6)
    _rough_var(nt, b, rough, 0.04, 800.0)
    _radial_tangent(nt, b, axis)
    return m


def titanium(name='Titanium'):
    m, nt, b = _bsdf(name)
    _set(b, base=(0.54, 0.53, 0.52), metallic=1.0, rough=0.2, aniso=0.25)
    _rough_var(nt, b, 0.2, 0.03, 1200.0)
    return m


def black_oxide(name='BlackOxide'):
    m, nt, b = _bsdf(name)
    _set(b, base=(0.07, 0.07, 0.075), metallic=1.0, rough=0.34)
    _rough_var(nt, b, 0.34, 0.05, 2000.0)
    return m


def eva(colour, name='EVA'):
    """Closed-cell EVA foam: matt, with pores of 0.1-0.3 mm."""
    m, nt, b = _bsdf(name)
    _set(b, base=colour, metallic=0.0, rough=0.82, spec=0.35, sheen=0.15, sheen_rough=0.6)
    tc = _tex_coord(nt)
    vor = nt.nodes.new('ShaderNodeTexVoronoi')
    vor.location = (-600, -300)
    vor.inputs['Scale'].default_value = 5200.0
    nt.links.new(tc.outputs['Object'], vor.inputs['Vector'])
    inv = nt.nodes.new('ShaderNodeMath')
    inv.operation = 'POWER'
    inv.inputs[1].default_value = 0.35
    inv.location = (-350, -300)
    nt.links.new(vor.outputs['Distance'], inv.inputs[0])
    _bump(nt, b, inv.outputs[0], 0.35, 0.00008)
    return m


def satin_plastic(colour, name='SatinPlastic', rough=0.5):
    m, nt, b = _bsdf(name)
    _set(b, base=colour, metallic=0.0, rough=rough, spec=0.5)
    tc = _rough_var(nt, b, rough, 0.05, 1000.0)
    fine = _noise(nt, 4000.0, 2.0, 0.5, tc.outputs['Object'], (-600, -300))
    _bump(nt, b, fine.outputs['Fac'], 0.04, 0.00003)
    return m


def rubber(colour, name='Rubber'):
    m, nt, b = _bsdf(name)
    _set(b, base=colour, metallic=0.0, rough=0.72, spec=0.4)
    tc = _rough_var(nt, b, 0.72, 0.06, 1500.0)
    fine = _noise(nt, 7000.0, 2.0, 0.5, tc.outputs['Object'], (-600, -300))
    _bump(nt, b, fine.outputs['Fac'], 0.06, 0.00003)
    return m


def braid(colour, name='Braid'):
    """Coated PE braid: soft sheen across the fibres."""
    m, nt, b = _bsdf(name)
    _set(b, base=colour, metallic=0.0, rough=0.5, sheen=0.5, sheen_rough=0.4, spec=0.45)
    tc = _tex_coord(nt)
    fib = _noise(nt, 30000.0, 1.0, 0.4, tc.outputs['Object'], (-600, -300))
    _bump(nt, b, fib.outputs['Fac'], 0.08, 0.00001)
    return m


def wound_line(colour, kind='mono', diameter_mm=0.16, name=None):
    """Line wound on a spool, procedurally (the same model as the game's FS/Tackle mode 10): two families of turns
    crossing at the oscillation's lay angle (pitch = the line's real diameter), layers that alternate in patches,
    lay bands 5 pitches wide, a highlight running round the spool (anisotropic, radial tangent about Y). Kinds:
    mono (glassy, a thin coat), braid (matt fibres with a sheen and fibre grain), fluoro (denser, darker, sharper
    glints). Hundreds of metres are never geometry: the mesh is the wound body, the turns are this shader."""
    m, nt, b = _bsdf(name or ('Line_' + kind))
    L = nt.links
    pitch = max(diameter_mm, 0.06) * 0.001
    tc = _tex_coord(nt)
    sep = nt.nodes.new('ShaderNodeSeparateXYZ')
    sep.location = (-1100, -200)
    L.new(tc.outputs['Object'], sep.inputs[0])

    def math(op, a, b_=None, loc=(0, 0), c_=None):
        if not isinstance(loc, tuple):          # math('MULTIPLY_ADD', a, b, c[, loc]): the third operand
            loc, c_ = (0, 0), loc
        n = nt.nodes.new('ShaderNodeMath')
        n.operation = op
        n.location = loc
        for i, v in enumerate((a, b_, c_)):
            if v is None:
                continue
            if isinstance(v, (int, float)):
                n.inputs[i].default_value = v
            else:
                L.new(v, n.inputs[i])
        return n.outputs[0]

    ang = math('ARCTAN2', sep.outputs['Z'], sep.outputs['X'], (-900, -100))
    r = math('SQRT', math('ADD', math('MULTIPLY', sep.outputs['X'], sep.outputs['X']),
                          math('MULTIPLY', sep.outputs['Z'], sep.outputs['Z'])), None, (-800, -100))
    u = math('MULTIPLY', ang, r, (-700, -100))
    lay = 0.076
    ua = math('MULTIPLY', u, lay, (-600, -100))
    A = math('ADD', sep.outputs['Y'], ua, (-500, -50))
    B = math('SUBTRACT', sep.outputs['Y'], ua, (-500, -150))
    two_pi = 6.2831853

    def wave(x, period, phase=0.0, loc=(0, 0)):
        c = math('COSINE', math('ADD', math('MULTIPLY', x, two_pi / period), phase), None, loc)
        return math('MULTIPLY_ADD', c, 0.5, 0.5)

    tA, tB = wave(A, pitch, 0.0, (-350, 0)), wave(B, pitch, 0.0, (-350, -100))
    lp = max(5 * pitch, 0.00076)
    lA, lB = wave(A, lp, 0.0, (-350, -200)), wave(B, lp, 1.3, (-350, -300))
    patch = _noise(nt, 140.0, 2.0, 0.5, tc.outputs['Object'], (-600, -450))
    ramp = nt.nodes.new('ShaderNodeMapRange')
    ramp.location = (-350, -450)
    ramp.inputs['From Min'].default_value = 0.42
    ramp.inputs['From Max'].default_value = 0.58
    ramp.interpolation_type = 'SMOOTHSTEP'
    L.new(patch.outputs['Fac'], ramp.inputs['Value'])
    mixT = nt.nodes.new('ShaderNodeMix')
    mixT.location = (-150, 0)
    L.new(ramp.outputs['Result'], mixT.inputs['Factor'])
    L.new(tA, mixT.inputs['A'])
    L.new(tB, mixT.inputs['B'])
    mixL = nt.nodes.new('ShaderNodeMix')
    mixL.location = (-150, -250)
    L.new(ramp.outputs['Result'], mixL.inputs['Factor'])
    L.new(lA, mixL.inputs['A'])
    L.new(lB, mixL.inputs['B'])
    height = math('MULTIPLY_ADD', mixL.outputs['Result'], 0.35, (0, -150), mixT.outputs['Result'])
    kd = {'mono': 1.0, 'braid': 0.6, 'fluoro': 1.25}[kind]
    _bump(nt, b, height, 0.55 * kd, pitch * 0.35, (150, -300))
    # colour: the turns' shading in the albedo is small (the relief does it), a little darker in the grooves
    tone = math('MULTIPLY_ADD', mixT.outputs['Result'], 0.14, (0, 100), 0.86)
    cmix = nt.nodes.new('ShaderNodeMix')
    cmix.data_type = 'RGBA'
    cmix.blend_type = 'MULTIPLY'
    cmix.location = (150, 150)
    cmix.inputs['Factor'].default_value = 1.0
    cmix.inputs[6].default_value = (colour[0], colour[1], colour[2], 1.0)
    L.new(tone, cmix.inputs[7])
    L.new(cmix.outputs[2], b.inputs['Base Color'])
    if kind == 'braid':
        _set(b, metallic=0.0, rough=0.5, sheen=0.55, sheen_rough=0.4, spec=0.4, aniso=0.45)
    elif kind == 'fluoro':
        _set(b, metallic=0.0, rough=0.13, coat=0.35, coat_rough=0.06, spec=0.6, aniso=0.7, ior=1.42)
    else:
        _set(b, metallic=0.0, rough=0.2, coat=0.2, coat_rough=0.1, spec=0.55, aniso=0.65, ior=1.53)
    _radial_tangent(nt, b, 'Y')
    return m


def print_paint(colour=(0.82, 0.82, 0.8), name='PrintPaint'):
    m, nt, b = _bsdf(name)
    _set(b, base=colour, metallic=0.0, rough=0.38, spec=0.5)
    return m


def library(spec):
    """The reel's materials from its spec (colours and finishes)."""
    sp = spec['spool']
    return {
        'body': graphite_satin(spec['body']['colour'], 'Body_GraphiteSatin'),
        'rotor': graphite_satin(spec['rotor']['colour'], 'Rotor_GraphiteSatin'),
        'spool': anodized(sp['colour'], 'Spool_Anodized', 0.3, 'Y'),
        'lip': polished([min(1.0, c * 1.25 + 0.08) for c in sp['colour']], 'Spool_PolishedLip', 0.06),
        'accent': anodized(sp['colour'], 'Accent_Anodized', 0.24, 'Y'),
        'accent_x': anodized(sp['colour'], 'Accent_Anodized_X', 0.24, 'X'),
        'drag': rubber(spec['drag_knob']['colour'], 'Drag_Rubber'),
        'cap': brushed((0.62, 0.62, 0.64), 'Cap_Brushed', 0.24, 'Y'),
        'wire': titanium('Bail_Titanium'),
        'steel': polished((0.78, 0.78, 0.8), 'Steel_Polished', 0.1),
        'screw': black_oxide('Screw_BlackOxide'),
        'crank': brushed(spec['crank']['colour'], 'Crank_Machined', 0.3, 'X'),
        'knob': eva((0.045, 0.045, 0.048), 'Knob_EVA'),
        'line': braid(spec['line']['colour'], 'Line_Braid'),
        'print': print_paint(),
        'print_gold': polished((0.83, 0.62, 0.32), 'Print_Gold', 0.25),
    }

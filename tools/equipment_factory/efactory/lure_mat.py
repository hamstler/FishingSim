"""Cycles materials of the lure factory, keyed like the GLB's material slots. Node trees only (no downloaded
textures); patterns read the factory's UVs (hard and soft bodies: u along the body 0 nose..1 tail, v round it, 0 top,
0.25 the left flank, 0.5 the belly; blanks: u across, v along) or object coordinates for micro relief (metres).

Scale of the micro detail (real size, not a texture repeat): hammer dimples ~1.4 mm, scale foil cells ~1.1-1.6 mm,
glitter flakes ~0.25 mm, soft plastic pores ~0.05 mm, polishing streaks along the part."""
import math

import bpy


# ------------------------------------------------------------------ helpers

def new(name):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    return m, nt, b


def sock(node, name, kind=None, out=False):
    coll = node.outputs if out else node.inputs
    for s in coll:
        if s.name == name and (kind is None or s.type == kind):
            return s
    raise KeyError(name)


def set_in(b, **kw):
    names = {"base": "Base Color", "metal": "Metallic", "rough": "Roughness", "ior": "IOR",
             "trans": "Transmission Weight", "coat": "Coat Weight", "coat_rough": "Coat Roughness",
             "aniso": "Anisotropic", "aniso_rot": "Anisotropic Rotation", "sss": "Subsurface Weight",
             "sss_scale": "Subsurface Scale", "sss_radius": "Subsurface Radius", "spec": "Specular IOR Level",
             "alpha": "Alpha", "sheen": "Sheen Weight", "coat_ior": "Coat IOR", "emit": "Emission Strength"}
    for k, v in kw.items():
        s = b.inputs[names[k]]
        if isinstance(v, (tuple, list)) and len(v) == 3 and s.type == 'RGBA':
            v = (*v, 1.0)
        s.default_value = v


def math_node(nt, op, a=None, b=None, c=None, clamp=False):
    n = nt.nodes.new('ShaderNodeMath')
    n.operation = op
    n.use_clamp = clamp
    for i, v in enumerate((a, b, c)):
        if v is None:
            continue
        if isinstance(v, (int, float)):
            n.inputs[i].default_value = v
        else:
            nt.links.new(v, n.inputs[i])
    return n.outputs[0]


def mix_rgb(nt, fac, a, b, blend='MIX'):
    n = nt.nodes.new('ShaderNodeMix')
    n.data_type = 'RGBA'
    n.blend_type = blend
    fs = sock(n, "Factor", 'VALUE')
    if isinstance(fac, (int, float)):
        fs.default_value = fac
    else:
        nt.links.new(fac, fs)
    for name, v in (("A", a), ("B", b)):
        s = sock(n, name, 'RGBA')
        if isinstance(v, (tuple, list)):
            s.default_value = (*v[:3], 1.0)
        else:
            nt.links.new(v, s)
    return sock(n, "Result", 'RGBA', out=True)


def uv_split(nt):
    uv = nt.nodes.new('ShaderNodeUVMap')
    sep = nt.nodes.new('ShaderNodeSeparateXYZ')
    nt.links.new(uv.outputs[0], sep.inputs[0])
    return sep.outputs['X'], sep.outputs['Y'], uv.outputs[0]


def obj_coord(nt):
    tc = nt.nodes.new('ShaderNodeTexCoord')
    return tc.outputs['Object']


def noise(nt, vec, scale, detail=3.0, rough=0.5, dim='3D'):
    n = nt.nodes.new('ShaderNodeTexNoise')
    n.noise_dimensions = dim
    n.inputs['Scale'].default_value = scale
    n.inputs['Detail'].default_value = detail
    n.inputs['Roughness'].default_value = rough
    if vec is not None:
        nt.links.new(vec, n.inputs['Vector'])
    return n.outputs['Fac']


def voronoi(nt, vec, scale, feature='F1', rnd=1.0, dim='3D', out='Distance'):
    n = nt.nodes.new('ShaderNodeTexVoronoi')
    n.voronoi_dimensions = dim
    n.feature = feature
    n.inputs['Scale'].default_value = scale
    n.inputs['Randomness'].default_value = rnd
    if vec is not None:
        nt.links.new(vec, n.inputs['Vector'])
    return n.outputs[out]


def bump(nt, b, height, strength, distance=0.0001, normal=None):
    n = nt.nodes.new('ShaderNodeBump')
    n.inputs['Strength'].default_value = strength
    n.inputs['Distance'].default_value = distance
    nt.links.new(height, n.inputs['Height'])
    if normal is not None:
        nt.links.new(normal, n.inputs['Normal'])
    nt.links.new(n.outputs['Normal'], b.inputs['Normal'])
    return n.outputs['Normal']


def ramp(nt, fac, stops, interp='LINEAR'):
    n = nt.nodes.new('ShaderNodeValToRGB')
    n.color_ramp.interpolation = interp
    els = n.color_ramp.elements
    while len(els) < len(stops):
        els.new(0.5)
    for e, (p, c) in zip(els, stops):
        e.position = p
        e.color = (*c[:3], 1.0)
    nt.links.new(fac, n.inputs['Fac'])
    return n.outputs['Color']


def smoothstep(nt, x, e0, e1):
    n = nt.nodes.new('ShaderNodeMapRange')
    n.interpolation_type = 'SMOOTHSTEP'
    n.inputs['From Min'].default_value = e0
    n.inputs['From Max'].default_value = e1
    nt.links.new(x, n.inputs['Value'])
    return n.outputs['Result']


def combine(nt, x, y, z=0.0):
    n = nt.nodes.new('ShaderNodeCombineXYZ')
    for i, v in enumerate((x, y, z)):
        if isinstance(v, (int, float)):
            n.inputs[i].default_value = v
        else:
            nt.links.new(v, n.inputs[i])
    return n.outputs[0]


def metal(name, colour, rough, aniso=0.0, streak_scale=None):
    m, nt, b = new(name)
    set_in(b, base=colour, metal=1.0, rough=rough, aniso=aniso)
    oc = obj_coord(nt)
    # roughness wanders a little (polishing is never perfectly even)
    rv = noise(nt, oc, 900.0, 4.0, 0.6)
    nt.links.new(math_node(nt, 'MULTIPLY_ADD', rv, rough * 0.5, rough * 0.75), b.inputs['Roughness'])
    if streak_scale:
        # fine streaks: noise stretched along the part's length (object Y after import = the lure's -Z)
        mp = nt.nodes.new('ShaderNodeMapping')
        mp.inputs['Scale'].default_value = (1.0, 0.04, 1.0)
        nt.links.new(oc, mp.inputs['Vector'])
        st = noise(nt, mp.outputs[0], streak_scale, 2.0, 0.5)
        bump(nt, b, st, 0.04, 0.00002)
    return m


# ------------------------------------------------------------------ painted hard bodies

def hard_paint(finish, name="body_paint"):
    """Lacquered moulded body: a paint gradient back/flank/belly, the pattern, a holographic scale foil showing
    through the thinner flank paint, a gill line, the mould's parting line on the back and belly, under a thick
    clear coat."""
    m, nt, b = new(name)
    u, v, uv = uv_split(nt)
    f = finish
    back = f.get("back", (0.3, 0.4, 0.1))
    flank = f.get("flank", (0.6, 0.65, 0.25))
    belly = f.get("belly", (0.95, 0.9, 0.85))
    # height round the body: cos(2 pi v) = 1 top .. -1 belly
    ang = math_node(nt, 'MULTIPLY', v, 2 * math.pi)
    hgt = math_node(nt, 'COSINE', ang)
    h01 = math_node(nt, 'MULTIPLY_ADD', hgt, 0.5, 0.5)
    # edges of the colour zones wander a little (sprayed paint)
    wob = noise(nt, combine(nt, math_node(nt, 'MULTIPLY', u, 6.0), math_node(nt, 'MULTIPLY', v, 3.0)), 3.0, 2.0, 0.5)
    hw = math_node(nt, 'ADD', math_node(nt, 'MULTIPLY_ADD', wob, 0.08, -0.04), h01)
    col = ramp(nt, hw, [(0.0, belly), (0.30, belly), (0.48, flank), (0.66, flank), (0.82, back), (1.0, back)])
    pat = f.get("pattern", "plain")
    dark = None
    if pat == "bars":
        nbar = f.get("bars", 6)
        # bars across the body from u 0.22 to 0.9, tapering towards the belly, edges broken by noise
        un = math_node(nt, 'MULTIPLY', math_node(nt, 'SUBTRACT', u, 0.2), nbar / 0.7)
        nz = noise(nt, combine(nt, math_node(nt, 'MULTIPLY', u, 40.0), math_node(nt, 'MULTIPLY', v, 25.0)), 1.0, 3, 0.6)
        un = math_node(nt, 'MULTIPLY_ADD', nz, 0.35, un)
        un = math_node(nt, 'MULTIPLY_ADD', hgt, f.get("bar_slant", 0.18), un)
        tri = math_node(nt, 'PINGPONG', un, 0.5)
        # wider over the back, narrowing down the flank
        tri = math_node(nt, 'MULTIPLY_ADD', hgt, -0.07, tri)
        band = smoothstep(nt, tri, 0.36, 0.2)  # 1 in the bar's middle
        span = smoothstep(nt, u, 0.18, 0.26)
        span = math_node(nt, 'MULTIPLY', span, smoothstep(nt, u, 0.93, 0.85))
        hmask = smoothstep(nt, hw, 0.35, 0.55)
        dark = math_node(nt, 'MULTIPLY', math_node(nt, 'MULTIPLY', band, span), hmask)
        col = mix_rgb(nt, math_node(nt, 'MULTIPLY', dark, 0.78), col, f.get("bar_colour", (0.07, 0.09, 0.04)))
    elif pat == "dots":
        vec = combine(nt, math_node(nt, 'MULTIPLY', u, f.get("length_mm", 130.0)),
                      math_node(nt, 'MULTIPLY', v, f.get("girth_mm", 70.0)))
        cells = voronoi(nt, vec, 1.0 / f.get("dot_pitch_mm", 4.5), 'F1', 1.0, '2D')
        dot = smoothstep(nt, cells, f.get("dot_mm", 0.9), f.get("dot_mm", 0.9) * 0.7)
        hmask = smoothstep(nt, hw, 0.45, 0.62)
        dark = math_node(nt, 'MULTIPLY', dot, hmask)
        # the lateral band (rainbow trout) before the dots
        if f.get("band"):
            bandm = math_node(nt, 'MULTIPLY', smoothstep(nt, hw, 0.36, 0.44), smoothstep(nt, hw, 0.6, 0.52))
            bandm = math_node(nt, 'MULTIPLY', bandm, smoothstep(nt, u, 0.12, 0.2))
            col = mix_rgb(nt, math_node(nt, 'MULTIPLY', bandm, 0.75), col, f["band"])
        col = mix_rgb(nt, dark, col, f.get("dot_colour", (0.05, 0.05, 0.04)))
    elif pat == "redhead":
        head = smoothstep(nt, math_node(nt, 'MULTIPLY_ADD', wob, 0.03, u), f.get("head_end", 0.22),
                          f.get("head_end", 0.22) - 0.03)
        col = mix_rgb(nt, head, col, f.get("accent", (0.85, 0.08, 0.06)))
    # red throat
    if f.get("throat"):
        th = math_node(nt, 'MULTIPLY', smoothstep(nt, u, 0.16, 0.06), smoothstep(nt, hw, 0.22, 0.08))
        col = mix_rgb(nt, math_node(nt, 'MULTIPLY', th, 0.85), col, f["throat"])
    # gill line: a thin dark arc just behind the head
    if f.get("gill"):
        gc = f.get("gill_u", 0.17)
        sin2 = math_node(nt, 'SUBTRACT', 1.0, math_node(nt, 'POWER', math_node(nt, 'ABSOLUTE', hgt), 2.0))
        arc = math_node(nt, 'MULTIPLY_ADD', sin2, -f.get("gill_bulge", 0.05), math_node(nt, 'SUBTRACT', u, gc))
        line = smoothstep(nt, math_node(nt, 'ABSOLUTE', arc), 0.0035, 0.001)
        line = math_node(nt, 'MULTIPLY', line, smoothstep(nt, math_node(nt, 'ABSOLUTE', hgt), 0.85, 0.6))
        col = mix_rgb(nt, math_node(nt, 'MULTIPLY', line, 0.4), col, (0.12, 0.08, 0.05))
    # holographic foil under the paint: scale cells, a hue that turns with the view
    L = f.get("length_mm", 90.0)
    C = f.get("girth_mm", 45.0)
    sv = combine(nt, math_node(nt, 'MULTIPLY', u, L), math_node(nt, 'MULTIPLY', v, C))
    scale_mm = f.get("scale_mm", 1.3)
    # a scale-pattern foil (the holographic sheets laid under lure paint): rows of slightly irregular scales; each
    # scale is lit from its covered front to its free rear edge, which the next scale's shadow outlines
    mp = nt.nodes.new('ShaderNodeMapping')
    mp.inputs['Scale'].default_value = (1.0, f.get("scale_aspect", 1.35), 1.0)
    nt.links.new(sv, mp.inputs['Vector'])
    sc = 1.0 / scale_mm
    vn = nt.nodes.new('ShaderNodeTexVoronoi')
    vn.voronoi_dimensions = '2D'
    vn.feature = 'F1'
    vn.inputs['Scale'].default_value = sc
    vn.inputs['Randomness'].default_value = f.get("scale_jitter", 0.35)
    nt.links.new(mp.outputs[0], vn.inputs['Vector'])
    ve = nt.nodes.new('ShaderNodeTexVoronoi')
    ve.voronoi_dimensions = '2D'
    ve.feature = 'DISTANCE_TO_EDGE'
    ve.inputs['Scale'].default_value = sc
    ve.inputs['Randomness'].default_value = f.get("scale_jitter", 0.35)
    nt.links.new(mp.outputs[0], ve.inputs['Vector'])
    cell = vn.outputs['Distance']
    edge = ve.outputs['Distance']
    dv = nt.nodes.new('ShaderNodeVectorMath')
    dv.operation = 'SUBTRACT'
    nt.links.new(mp.outputs[0], dv.inputs[0])
    nt.links.new(vn.outputs['Position'], dv.inputs[1])
    dsep = nt.nodes.new('ShaderNodeSeparateXYZ')
    nt.links.new(dv.outputs[0], dsep.inputs[0])
    dx = math_node(nt, 'MULTIPLY', dsep.outputs['X'], sc)          # -0.5 front .. +0.5 rear of the scale
    lit = math_node(nt, 'MULTIPLY_ADD', smoothstep(nt, dx, -0.45, 0.35), 0.5, 0.5)
    shadow = math_node(nt, 'MULTIPLY', smoothstep(nt, edge, 0.07, 0.0), smoothstep(nt, dx, 0.0, 0.25))
    lit = math_node(nt, 'MULTIPLY', lit, math_node(nt, 'SUBTRACT', 1.0, math_node(nt, 'MULTIPLY', shadow, 0.7)))
    cid = vn.outputs['Color']
    rsep = nt.nodes.new('ShaderNodeSeparateColor')
    nt.links.new(cid, rsep.inputs[0])
    rnd = rsep.outputs[0]
    lw = nt.nodes.new('ShaderNodeLayerWeight')
    lw.inputs['Blend'].default_value = 0.4
    # each scale is a small mirror at its own tilt: its own hue, turning with the view
    hue_in = math_node(nt, 'MULTIPLY_ADD', sock(lw, "Facing", out=True), 1.3, math_node(nt, 'MULTIPLY', rnd, 0.25))
    hsv = nt.nodes.new('ShaderNodeCombineColor')
    hsv.mode = 'HSV'
    nt.links.new(math_node(nt, 'FRACT', hue_in), hsv.inputs[0])
    hsv.inputs[1].default_value = f.get("foil_saturation", 0.22)
    nt.links.new(math_node(nt, 'MULTIPLY', lit, math_node(nt, 'MULTIPLY_ADD', rnd, 0.2, 0.8)), hsv.inputs[2])
    foil_col = hsv.outputs[0]
    foil_on = 0.0 if f.get("foil") in (None, "none") else 1.0
    # paint is thinner on the flanks: the foil shows there (and not where the bars/dots are painted on top)
    show = math_node(nt, 'MULTIPLY', smoothstep(nt, math_node(nt, 'ABSOLUTE', hgt), 0.85, 0.35),
                     foil_on * f.get("foil_show", 0.5))
    if dark is not None:
        show = math_node(nt, 'MULTIPLY', show, math_node(nt, 'SUBTRACT', 1.0, math_node(nt, 'MULTIPLY', dark, 0.8)))
    tinted = mix_rgb(nt, 0.6, foil_col, col, 'MULTIPLY')
    base = mix_rgb(nt, show, col, tinted)
    nt.links.new(base, b.inputs['Base Color'])
    nt.links.new(math_node(nt, 'MULTIPLY', show, 0.9), b.inputs['Metallic'])
    rough = math_node(nt, 'MULTIPLY_ADD', show, -0.2, 0.4)
    nt.links.new(rough, b.inputs['Roughness'])
    set_in(b, coat=f.get("clear_coat", 1.0), coat_rough=0.02, coat_ior=1.52)
    # relief under the coat: each scale a low dome with a faint rim (embossed in the mould), the mould's parting line
    dome = math_node(nt, 'POWER', math_node(nt, 'SUBTRACT', 1.0, smoothstep(nt, cell, 0.0, 0.75)), 1.5)
    rel = math_node(nt, 'MULTIPLY_ADD', shadow, -0.35, math_node(nt, 'MULTIPLY', dome, 0.4))
    rel = math_node(nt, 'ADD', rel, math_node(nt, 'MULTIPLY', lit, 0.6))
    rel = math_node(nt, 'MULTIPLY', rel, math_node(nt, 'ADD', show, 0.15))
    pw = 2 * math.pi * f.get("seam_mm", 0.3) / C
    part = smoothstep(nt, math_node(nt, 'ABSOLUTE', math_node(nt, 'SINE', ang)), pw, pw * 0.2)
    hsum = math_node(nt, 'MULTIPLY_ADD', part, 1.6, rel)
    bmp = nt.nodes.new('ShaderNodeBump')
    bmp.inputs['Strength'].default_value = 0.12
    bmp.inputs['Distance'].default_value = 0.00004
    nt.links.new(hsum, bmp.inputs['Height'])
    nt.links.new(bmp.outputs['Normal'], b.inputs['Normal'])
    # the clear coat keeps its own smooth normal (a thick lacquer fills the relief), with a faint orange peel
    op = noise(nt, obj_coord(nt), 2500.0, 2.0, 0.5)
    cb = nt.nodes.new('ShaderNodeBump')
    cb.inputs['Strength'].default_value = 0.03
    cb.inputs['Distance'].default_value = 0.00002
    nt.links.new(op, cb.inputs['Height'])
    nt.links.new(cb.outputs['Normal'], b.inputs['Coat Normal'])
    return m


# ------------------------------------------------------------------ plates (spoons, blades)

def plate_metal(name, colour, rough, hammered=False, dimple_mm=1.4):
    m, nt, b = new(name)
    set_in(b, base=colour, metal=1.0, rough=rough)
    oc = obj_coord(nt)
    rv = noise(nt, oc, 700.0, 3.0, 0.5)
    nt.links.new(math_node(nt, 'MULTIPLY_ADD', rv, rough * 0.7, rough * 0.65), b.inputs['Roughness'])
    if hammered:
        d = voronoi(nt, oc, 1.0 / (dimple_mm * 0.001), 'F1', 0.9)
        h = math_node(nt, 'POWER', d, 0.6)
        bump(nt, b, h, 0.35, 0.00012)
    else:
        st = noise(nt, oc, 4000.0, 2.0, 0.4)
        bump(nt, b, st, 0.02, 0.00001)
    return m


def plate_paint(finish, name="spoon_paint"):
    """Painted face of a spoon or a spinner blade: plate UV (u across, v along, 0 the line end .. 1 the hook end);
    a lacquer coat. Patterns (finish.pattern):
      plain / bars   main paint shading to the accent at the tail and the edges, bars across (the perch spoon)
      metal          the bare metal face (face_metal colour, polished or face_hammered)
      halves         metal front, the rear part painted in the accent from v = split (silver-red)
      stripes        metal with n painted accent stripes along the plate (gold-red)
      edge           main paint down the middle, bare metal at the edges (herring blue)
      dots           accent dots (dot_rel, pitch_rel: shares of the plate's width) over the main paint, or over the
                     metal face when face_metal is given
    plate_mm = (width, length) of the plate, written by the builder's spec (series expansion) for the dots."""
    m, nt, b = new(name)
    u, v, uv = uv_split(nt)
    f = finish
    main = f.get("main", (0.55, 0.62, 0.2))
    acc = f.get("accent", (0.95, 0.75, 0.15))
    pat = f.get("pattern", "plain")
    face_metal = f.get("face_metal")
    # colour: main in the middle, accent at the tail and the edges
    edge = math_node(nt, 'ABSOLUTE', math_node(nt, 'SUBTRACT', u, 0.5))
    if pat in ("plain", "bars"):
        col = mix_rgb(nt, smoothstep(nt, v, 0.55, 0.95), main, acc)
        col = mix_rgb(nt, math_node(nt, 'MULTIPLY', smoothstep(nt, edge, 0.25, 0.45), 0.5), col, acc)
    else:
        col = mix_rgb(nt, 0.0, main, acc)
    # where the face is bare metal (1) instead of paint (0)
    mmask = None
    if pat == "metal":
        mmask = 1.0
    elif pat == "halves":
        sp = f.get("split", 0.5)
        mmask = smoothstep(nt, v, sp + 0.012, sp - 0.012)
        col = mix_rgb(nt, 1.0, col, acc)
    elif pat == "stripes":
        n = f.get("stripes", 3)
        w = f.get("stripe_width", 0.18)
        # n stripes along the plate, evenly across the width (u), each w of its pitch wide
        ph = math_node(nt, 'FRACT', math_node(nt, 'MULTIPLY_ADD', u, n, 0.5))
        dist = math_node(nt, 'ABSOLUTE', math_node(nt, 'SUBTRACT', ph, 0.5))
        stripe = smoothstep(nt, dist, w * 0.5, w * 0.5 - 0.02)
        stripe = math_node(nt, 'MULTIPLY', stripe, smoothstep(nt, v, 0.06, 0.1))
        stripe = math_node(nt, 'MULTIPLY', stripe, smoothstep(nt, v, 0.95, 0.91))
        mmask = math_node(nt, 'SUBTRACT', 1.0, stripe)
        col = mix_rgb(nt, 1.0, col, acc)
    elif pat == "edge":
        mmask = smoothstep(nt, edge, f.get("edge_from", 0.24), f.get("edge_from", 0.24) + 0.06)
    elif pat == "dots":
        W, Lp = f.get("plate_mm", (23.0, 65.0))
        vec = combine(nt, math_node(nt, 'MULTIPLY', u, W), math_node(nt, 'MULTIPLY', v, Lp))
        pitch = f.get("pitch_rel", 0.26) * W
        cells = voronoi(nt, vec, 1.0 / pitch, 'F1', 0.8, '2D')
        # the voronoi distance is in cells (pitches), so the dot's radius too
        dr = 0.5 * f.get("dot_rel", 0.14) * W / pitch
        dot = smoothstep(nt, cells, dr, dr * 0.85)
        dot = math_node(nt, 'MULTIPLY', dot, smoothstep(nt, edge, 0.46, 0.4))
        if face_metal is not None:
            mmask = math_node(nt, 'SUBTRACT', 1.0, dot)
            col = mix_rgb(nt, 1.0, col, acc)
        else:
            col = mix_rgb(nt, dot, main, acc)
    st = f.get("sticker")
    smask = None
    if st:
        # a holographic prism-foil sticker cut to the plate's outline, inset by a margin (a share of the width):
        # fine cells (laser-cut prism pattern) each throwing its own hue, shifting with the view and strongest at
        # grazing angles (diffraction); metallic, smoother than the paint; a 0.08 mm step at its edge
        inset = st.get("inset", 0.07)
        outline = st.get("outline")
        if outline:
            from cad.lure_bodies import OUTLINES
            a_, b_ = OUTLINES[outline]
            # the outline's half-width at v (planar UV: u across the width, v along the length)
            hw = math_node(nt, 'MULTIPLY', math_node(nt, 'POWER', math_node(
                nt, 'SINE', math_node(nt, 'MULTIPLY', math_node(nt, 'POWER', v, a_), math.pi)), b_), 0.5)
            room = math_node(nt, 'SUBTRACT', math_node(nt, 'SUBTRACT', hw, inset), edge)
            smask = smoothstep(nt, room, 0.0, 0.012)
        else:
            smask = smoothstep(nt, edge, 0.5 - inset, 0.5 - inset - 0.012)
        smask = math_node(nt, 'MULTIPLY', smask, smoothstep(nt, v, st.get("v0", 0.07), st.get("v0", 0.07) + 0.012))
        smask = math_node(nt, 'MULTIPLY', smask, smoothstep(nt, v, st.get("v1", 0.93), st.get("v1", 0.93) - 0.012))
        oc0 = obj_coord(nt)
        cell = voronoi(nt, oc0, 1.0 / (st.get("cell_mm", 0.45) * 0.001), 'F1', 1.0, out='Color')
        sep = nt.nodes.new('ShaderNodeSeparateColor')
        nt.links.new(cell, sep.inputs[0])
        lw = nt.nodes.new('ShaderNodeLayerWeight')
        lw.inputs['Blend'].default_value = 0.5
        facing = sock(lw, "Facing", out=True)
        hue = math_node(nt, 'MULTIPLY_ADD', facing, st.get("hue_turn", 1.3),
                        math_node(nt, 'MULTIPLY_ADD', sep.outputs['Red'], 0.35, math_node(nt, 'MULTIPLY', v, 0.9)))
        hue = math_node(nt, 'FRACT', hue)
        cc = nt.nodes.new('ShaderNodeCombineColor')
        cc.mode = 'HSV'
        nt.links.new(hue, cc.inputs[0])
        # saturation rises towards grazing views (grazing = 1): sat x (1 - g + g x facing x 2), clamped
        g = st.get("grazing", 0.0)
        sat = math_node(nt, 'MULTIPLY', math_node(nt, 'MULTIPLY_ADD', facing, 2.0 * g, 1.0 - g),
                        st.get("saturation", 0.5), clamp=True)
        nt.links.new(sat, cc.inputs[1])
        cc.inputs[2].default_value = 0.95
        silver = math_node(nt, 'MULTIPLY', math_node(nt, 'MULTIPLY_ADD', facing, -g, 1.0), st.get("silver", 0.45))
        tint = mix_rgb(nt, silver, cc.outputs[0], (0.93, 0.94, 0.96))
        col = mix_rgb(nt, smask, col, tint)
    if f.get("pattern") == "bars":
        n = f.get("bars", 5)
        nz = noise(nt, combine(nt, math_node(nt, 'MULTIPLY', u, 12.0), math_node(nt, 'MULTIPLY', v, 18.0)), 1.0, 3, 0.6)
        vv = math_node(nt, 'MULTIPLY_ADD', nz, 0.25, math_node(nt, 'MULTIPLY', math_node(nt, 'SUBTRACT', v, 0.12),
                                                                n / 0.75))
        tri = math_node(nt, 'PINGPONG', vv, 0.5)
        band = smoothstep(nt, tri, 0.34, 0.18)
        band = math_node(nt, 'MULTIPLY', band, smoothstep(nt, v, 0.1, 0.16))
        band = math_node(nt, 'MULTIPLY', band, smoothstep(nt, v, 0.9, 0.82))
        band = math_node(nt, 'MULTIPLY', band, smoothstep(nt, edge, 0.47, 0.3))
        bar_op = f.get("bar_opacity", 0.85)
        col = mix_rgb(nt, math_node(nt, 'MULTIPLY', band, bar_op), col, f.get("bar_colour", (0.05, 0.07, 0.03)))
    else:
        band = None
    if mmask is not None:
        fm = face_metal if face_metal is not None else (0.92, 0.92, 0.94)
        col = mix_rgb(nt, mmask, col, fm)
    nt.links.new(col, b.inputs['Base Color'])
    set_in(b, rough=0.24, coat=1.0, coat_rough=0.015)
    oc = obj_coord(nt)
    relief = noise(nt, oc, 3000.0, 2.0, 0.5)
    if mmask is not None:
        # bare metal under the clear lacquer: metallic, smoother; the paint keeps the base's 0.24
        # face_rough: the bare metal's roughness (0.09 polished; a flat blade bait reads better satin, ~0.3)
        fr = f.get("face_rough", 0.09)
        if isinstance(mmask, float):
            set_in(b, metal=1.0, rough=fr)
        else:
            nt.links.new(mmask, b.inputs['Metallic'])
            nt.links.new(math_node(nt, 'MULTIPLY_ADD', mmask, fr - 0.24, 0.24), b.inputs['Roughness'])
        if f.get("face_hammered"):
            d = voronoi(nt, oc, 1.0 / (f.get("dimple_mm", 1.4) * 0.001), 'F1', 0.9)
            relief = math_node(nt, 'MULTIPLY_ADD', math_node(nt, 'POWER', d, 0.6), 12.0, relief)
    if smask is not None:
        # the foil shows where no bar is printed over it
        metal = smask if band is None else math_node(nt, 'MULTIPLY', smask, math_node(
            nt, 'SUBTRACT', 1.0, math_node(nt, 'MULTIPLY', band, f.get("bar_opacity", 0.85))))
        nt.links.new(metal, b.inputs['Metallic'])
        nt.links.new(math_node(nt, 'MULTIPLY_ADD', metal, -0.14, 0.24), b.inputs['Roughness'])
        # sticker edge step (0.08 mm) + a faint emboss of the prism cells
        relief = math_node(nt, 'MULTIPLY_ADD', smask, 4.0, relief)
        relief = math_node(nt, 'MULTIPLY_ADD', math_node(nt, 'MULTIPLY', smask, sep.outputs['Green']), 0.6, relief)
    bump(nt, b, relief, 0.03, 0.00002)
    return m


# ------------------------------------------------------------------ soft plastic, lead, clear parts

def soft_plastic(finish, name="soft_plastic"):
    f = finish
    m, nt, b = new(name)
    col = f.get("soft_colour", f.get("main", (0.92, 0.91, 0.86)))
    set_in(b, base=col, rough=0.42, sss=f.get("sss", 0.55), sss_scale=f.get("sss_mm", 3.5) * 0.001, spec=0.45)
    b.inputs['Subsurface Radius'].default_value = (1.0, 0.85, 0.7)
    oc = obj_coord(nt)
    if f.get("soft_back"):
        # darker back fading into the flank: by the height over the part's centre line (object Z, metres; the
        # tail's node sits on the body's axis), the border wandering a little
        sepo = nt.nodes.new('ShaderNodeSeparateXYZ')
        nt.links.new(oc, sepo.inputs[0])
        wob = noise(nt, oc, 400.0, 2.0, 0.5)
        up = math_node(nt, 'MULTIPLY_ADD', wob, 0.0012, sepo.outputs['Z'])
        lo_, hi_ = f.get("soft_back_from", -0.0012), f.get("soft_back_to", 0.0022)
        col = mix_rgb(nt, smoothstep(nt, up, lo_, hi_), col, f["soft_back"])
    belly = None
    if f.get("soft_belly"):
        # a light belly (frogs): below soft_belly_to (object Z, metres) the colour turns to soft_belly, the border
        # wandering a little
        sepb = nt.nodes.new('ShaderNodeSeparateXYZ')
        nt.links.new(oc, sepb.inputs[0])
        wob = noise(nt, oc, 500.0, 2.0, 0.5)
        zb = math_node(nt, 'MULTIPLY_ADD', wob, 0.0008, sepb.outputs['Z'])
        bt = f.get("soft_belly_to", -0.002)
        belly = smoothstep(nt, zb, bt + 0.0012, bt - 0.0004)
        col = mix_rgb(nt, belly, col, f["soft_belly"])
    sp = f.get("soft_spots")
    if sp:
        # irregular dark spots on the back and flanks (frogs, craws): voronoi cells of ~mm size on coordinates bent
        # by noise, a share `amount` of the cells shows a spot, none on the belly
        nz = nt.nodes.new('ShaderNodeTexNoise')
        nz.inputs['Scale'].default_value = 300.0
        nz.inputs['Detail'].default_value = 2.0
        nt.links.new(oc, nz.inputs['Vector'])
        off = nt.nodes.new('ShaderNodeVectorMath')
        off.operation = 'MULTIPLY_ADD'
        nt.links.new(nz.outputs['Color'], off.inputs[0])
        off.inputs[1].default_value = (sp.get("wobble", 0.6) * sp["mm"] * 0.001,) * 3
        nt.links.new(oc, off.inputs[2])
        sc = 1.0 / (sp["mm"] * 0.001 * 2.2)
        vd = voronoi(nt, off.outputs[0], sc, 'F1', 1.0, '3D', 'Distance')
        vc = voronoi(nt, off.outputs[0], sc, 'F1', 1.0, '3D', 'Color')
        sepc = nt.nodes.new('ShaderNodeSeparateColor')
        nt.links.new(vc, sepc.inputs[0])
        keep = smoothstep(nt, sepc.outputs[0], sp.get("amount", 0.6), sp.get("amount", 0.6) - 0.02)
        spot = math_node(nt, 'MULTIPLY', smoothstep(nt, vd, sp.get("size", 0.42), sp.get("size", 0.42) - 0.1), keep)
        if belly is not None:
            spot = math_node(nt, 'MULTIPLY', spot, math_node(nt, 'SUBTRACT', 1.0, belly))
        col = mix_rgb(nt, spot, col, sp["colour"])
    # pearl: a soft sheen that shifts with the view
    lw = nt.nodes.new('ShaderNodeLayerWeight')
    lw.inputs['Blend'].default_value = 0.3
    pearl = mix_rgb(nt, math_node(nt, 'MULTIPLY', sock(lw, "Facing", out=True), f.get("pearl", 0.35)), col,
                    f.get("pearl_colour", (0.82, 0.86, 0.95)))
    # glitter: flakes ~0.25 mm, a few catch the light (metallic), random tint
    fl = voronoi(nt, oc, 1.0 / (f.get("flake_mm", 0.28) * 0.001), 'F1', 1.0, '3D', 'Color')
    fd = voronoi(nt, oc, 1.0 / (f.get("flake_mm", 0.28) * 0.001), 'F1', 1.0, '3D', 'Distance')
    sep = nt.nodes.new('ShaderNodeSeparateColor')
    nt.links.new(fl, sep.inputs[0])
    pick = smoothstep(nt, sep.outputs[0], 1.0 - f.get("glitter", 0.08), 1.0 - f.get("glitter", 0.08) + 0.01)
    core = smoothstep(nt, fd, 0.42, 0.3)
    flake = math_node(nt, 'MULTIPLY', pick, core)
    gcol = f.get("glitter_colour", (0.85, 0.87, 0.92))
    base = mix_rgb(nt, flake, pearl, gcol)
    nt.links.new(base, b.inputs['Base Color'])
    nt.links.new(math_node(nt, 'MULTIPLY', flake, 0.95), b.inputs['Metallic'])
    nt.links.new(math_node(nt, 'MULTIPLY_ADD', flake, -0.3, 0.42), b.inputs['Roughness'])
    # micro pores of the moulding and flakes' edges
    pores = noise(nt, oc, 18000.0, 2.0, 0.5)
    h = math_node(nt, 'MULTIPLY_ADD', flake, 0.4, pores)
    if f.get("skin_mm"):
        # warty skin (frogs): soft bumps of ~skin_mm
        sk = noise(nt, oc, 1.0 / (f["skin_mm"] * 0.001), 2.0, 0.45)
        h = math_node(nt, 'MULTIPLY_ADD', sk, f.get("skin_depth", 6.0), h)
    bump(nt, b, h, 0.08, 0.00002)
    return m


def lead_paint(finish, name="lead_paint"):
    m, nt, b = new(name)
    # head_rough / head_coat: bare cast lead is rough and uncoated (0.5 / 0), powder paint glossy (0.22 / 0.6)
    set_in(b, base=finish.get("head_colour", (0.62, 0.05, 0.04)), rough=finish.get("head_rough", 0.22),
           coat=finish.get("head_coat", 0.6), coat_rough=0.08)
    bump(nt, b, noise(nt, obj_coord(nt), 2200.0, 3.0, 0.55), 0.05, 0.00003)
    return m


def clear(name, colour=(0.95, 0.97, 0.98), ior=1.585, rough=0.015, frost=0.0):
    m, nt, b = new(name)
    set_in(b, base=colour, trans=1.0, ior=ior, rough=rough, spec=0.5)
    if frost:
        bump(nt, b, noise(nt, obj_coord(nt), 6000.0, 2.0, 0.5), frost, 0.00001)
    return m


def eye_iris(finish, name="eye_iris"):
    """A holographic stick-on eye: a gold/silver foil with radial prism lines (object space radial)."""
    m, nt, b = new(name)
    oc = obj_coord(nt)
    sep = nt.nodes.new('ShaderNodeSeparateXYZ')
    nt.links.new(oc, sep.inputs[0])
    col = finish.get("iris", (0.92, 0.72, 0.22))
    set_in(b, base=col, metal=1.0, rough=0.12)
    # radial prism ridges: angle round the eye's centre in its own plane (x, y of the eye object)
    ang = math_node(nt, 'ARCTAN2', sep.outputs['Y'], sep.outputs['X'])
    rid = math_node(nt, 'SINE', math_node(nt, 'MULTIPLY', ang, 36.0))
    bump(nt, b, rid, 0.25, 0.00002)
    return m


def skirt_mat(finish, name="skirt"):
    """Silicone skirt strands: each strand's colour by its UV u (strand index / strands) from skirt_colours
    [[colour, share], ...] (shares of the strands, in order), slightly translucent rubber with a soft sheen and,
    with skirt_flake (a colour), fine metal flakes."""
    m, nt, b = new(name)
    u, v, uv = uv_split(nt)
    cols = finish.get("skirt_colours") or [[(0.9, 0.9, 0.88), 1.0]]
    tot = sum(s for _, s in cols)
    col = tuple(cols[0][0])
    acc = 0.0
    for i in range(1, len(cols)):
        acc += cols[i - 1][1] / tot
        col = mix_rgb(nt, math_node(nt, 'GREATER_THAN', u, acc), col, tuple(cols[i][0]))
    set_in(b, rough=0.42, sss=0.25, sss_scale=0.0005, sheen=0.3, coat=0.15, coat_rough=0.2)
    fl = finish.get("skirt_flake")
    if fl:
        cells = voronoi(nt, obj_coord(nt), 1.0 / 0.00025, 'F1', 1.0)
        flake = smoothstep(nt, cells, 0.18, 0.1)
        col = mix_rgb(nt, math_node(nt, 'MULTIPLY', flake, 0.8), col, tuple(fl))
        nt.links.new(math_node(nt, 'MULTIPLY', flake, 0.9), b.inputs['Metallic'])
    if isinstance(col, tuple):
        set_in(b, base=col)
    else:
        nt.links.new(col, b.inputs['Base Color'])
    return m

def hair_mat(finish, name="tail_hair"):
    """Hair of a dressed treble (bucktail): each hair's colour by its UV u from tail_colours [[colour, share], ...]
    as skirt_mat, darker towards the tie (v = 0); matt keratin with a soft sheen, no coat."""
    m, nt, b = new(name)
    u, v, uv = uv_split(nt)
    cols = finish.get("tail_colours") or [[(0.85, 0.08, 0.06), 1.0]]
    tot = sum(s for _, s in cols)
    col = tuple(cols[0][0])
    acc = 0.0
    for i in range(1, len(cols)):
        acc += cols[i - 1][1] / tot
        col = mix_rgb(nt, math_node(nt, 'GREATER_THAN', u, acc), col, tuple(cols[i][0]))
    root = math_node(nt, 'MULTIPLY_ADD', smoothstep(nt, v, 0.0, 0.25), 0.3, 0.7)
    cc = nt.nodes.new('ShaderNodeCombineColor')
    for i in range(3):
        nt.links.new(root, cc.inputs[i])
    col = mix_rgb(nt, 1.0, col, cc.outputs[0], 'MULTIPLY')
    nt.links.new(col, b.inputs['Base Color'])
    set_in(b, rough=0.55, sss=0.15, sss_scale=0.0003, sheen=0.5)
    return m


def make(key, finish):
    """The Cycles material of a part key for a finish. finish.factor_colours {key: colour} overrides the base colour
    of an untextured part (beads, the spinner's body, hooks) for a colourway."""
    m = _make(key, finish or {})
    fc = (finish or {}).get("factor_colours", {}).get(key)
    if fc is not None:
        b = next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
        if not b.inputs['Base Color'].is_linked:
            b.inputs['Base Color'].default_value = (*fc[:3], 1.0)
    return m


def _make(key, finish):
    f = finish
    if key in ("body_paint", "lead_body"):
        # lead_body: a cast-lead body (tail-spinner) painted like a wobbler
        return hard_paint(f, key) if key != "body_paint" else hard_paint(f)
    if key == "spoon_paint":
        return plate_paint(f)
    if key == "lead_plate":
        # the lead belly of a blade bait: painted with the plate (same planar UV)
        return plate_paint(f, key)
    if key == "spoon_metal":
        return plate_metal(key, f.get("back_metal", (0.9, 0.9, 0.92)), 0.07, f.get("back_hammered", False))
    if key == "blade_face":
        if f.get("blade_paint"):
            # a painted / printed blade face: plate_paint with the blade's own pattern over its metal
            bf = dict(f["blade_paint"])
            if "main" not in bf:      # dots over the bare metal; with a main colour over that paint
                bf.setdefault("face_metal", f.get("blade_metal", (0.92, 0.92, 0.94)))
            bf.setdefault("face_hammered", f.get("blade_hammered", False))
            bf.setdefault("plate_mm", f.get("blade_mm", (19.0, 26.0)))
            return plate_paint(bf, key)
        return plate_metal(key, f.get("blade_metal", (0.92, 0.92, 0.94)), 0.06, f.get("blade_hammered", False))
    if key == "blade_back":
        return plate_metal(key, f.get("blade_metal_back", f.get("blade_metal", (0.92, 0.92, 0.94))), 0.1, False)
    if key == "soft_plastic":
        return soft_plastic(f)
    if key == "soft_hollow":
        # a hollow frog's thin skin: the soft plastic without the deep subsurface glow
        hf = dict(f)
        hf["sss"] = f.get("sss_hollow", 0.15)
        return soft_plastic(hf, key)
    if key == "soft_tail":
        tf = dict(f)
        tf["soft_colour"] = f.get("tail_colour", f.get("flank", (0.6, 0.55, 0.4)))
        tf["glitter"] = f.get("tail_glitter", 0.04)
        tf["soft_back"] = f.get("tail_back")
        tf["sss"] = f.get("tail_sss", 0.35)
        tf["pearl"] = f.get("tail_pearl", 0.15)
        return soft_plastic(tf, "soft_tail")
    if key == "skirt":
        return skirt_mat(f)
    if key == "tail_hair":
        return hair_mat(f)
    if key == "lead_paint":
        return lead_paint(f)
    if key == "lead_eye":
        m, nt, b = new(key)
        set_in(b, base=f.get("head_eye", (0.95, 0.8, 0.1)), rough=0.25, coat=0.6, coat_rough=0.08)
        return m
    if key == "lip_clear":
        return clear(key, (0.94, 0.96, 0.97), 1.585, 0.02, 0.0)
    if key == "eye_dome":
        return clear(key, (1, 1, 1), 1.5, 0.0)
    if key == "eye_iris":
        return eye_iris(f)
    if key == "eye_pupil":
        m, nt, b = new(key)
        set_in(b, base=(0.006, 0.006, 0.007), rough=0.2)
        return m
    if key == "hook_black_nickel":
        return metal(key, (0.1, 0.1, 0.105), 0.2, 0.25, 3000.0)
    if key == "hook_bronze":
        return metal(key, (0.42, 0.27, 0.12), 0.3, 0.2, 3000.0)
    if key == "hook_red":
        m, nt, b = new(key)
        set_in(b, base=(0.55, 0.03, 0.02), metal=0.3, rough=0.25, coat=0.8, coat_rough=0.05)
        return m
    if key == "steel_ring":
        return metal(key, (0.78, 0.78, 0.8), 0.16, 0.3, 2500.0)
    if key == "steel_wire":
        return metal(key, (0.8, 0.8, 0.82), 0.12, 0.2, 2500.0)
    if key == "brass_polished":
        return metal(key, (0.95, 0.73, 0.38), 0.1, 0.0, None)
    if key == "brass_swivel":
        return metal(key, (0.8, 0.62, 0.3), 0.22, 0.0, None)
    if key == "nickel_polished":
        return metal(key, (0.92, 0.92, 0.94), 0.06, 0.0, None)
    if key == "leader_coated":
        # nylon-coated 7x7 wire: a dark glossy coat over the strands' helix (object space: the leader hangs along
        # the node's -Y on x = z = 0, Blender's Y = -glTF Z, so the wire's axis is Blender Z)
        m, nt, b = new(key)
        set_in(b, base=f.get("leader_colour", (0.06, 0.055, 0.05)), metal=0.25, rough=0.22, coat=0.8,
               coat_rough=0.05)
        oc = obj_coord(nt)
        sep = nt.nodes.new('ShaderNodeSeparateXYZ')
        nt.links.new(oc, sep.inputs[0])
        ang = math_node(nt, 'ARCTAN2', sep.outputs['Y'], sep.outputs['X'])
        lay = math_node(nt, 'MULTIPLY_ADD', sep.outputs['Z'], 2 * 3.14159 / 0.0021, math_node(nt, 'MULTIPLY', ang, 7.0))
        bump(nt, b, math_node(nt, 'SINE', lay), 0.18, 0.000015)
        return m
    if key == "crimp_black":
        return metal(key, (0.07, 0.07, 0.075), 0.32, 0.0, 2500.0)
    if key == "bead_red":
        m, nt, b = new(key)
        set_in(b, base=(0.7, 0.02, 0.015), rough=0.08, trans=0.3, ior=1.5)
        return m
    m, nt, b = new(key)
    return m

"""Front-drag spinning reel generator (architecture 'reel_front' of REEL_GENERATOR_SPEC.md).

Frame (mm): the spool's axis is +Y (forward, towards the rod tip), +Z is up (towards the rod), the crank is on -X
(the angler's left). Origin = the rotor's pivot on the spool axis. Hierarchy (every moving part is its own object,
parented at its pivot so the game can turn it about one local axis):

    Reel (ReelRoot)
      Body           static: gearbox, side covers, stem, foot, collar, screws, hub boss, cap, print
      Rotor          turns about local Y              (RotorPivot)
        Bail         turns about local X (open/close) (BailPivot)
          Roller     turns about its own local Y      (line roller)
      Spool          slides along local Y (oscillation) (SpoolPivot)
        Line         the winding (scales with fill)
        DragKnob     turns about local Y              (DragPivot)
      Crank          turns about local X              (HandlePivot)
        Knob         turns about local X              (knob spin)
      empties: ReelFoot, LineExitPoint

Dimensions come from the spec. All are estimates or the generator's own choices, never a product's data.
"""
import math

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector

from . import geo
from .geo import MM, TAU


# ---------------------------------------------------------------- small parts library (reused by other reels)

def screw_head(name, coll, mat, r=1.7, h=1.0, socket='hex', axis='X', sign=1.0):
    """Pan head screw with a hexagon socket (a real recess, not a painted dot). Built along +axis*sign."""
    prof = [(0.0, 0.0), (r, 0.0), (r, h * 0.35), (r * 0.82, h * 0.9), (r * 0.55, h), (0.0, h)]
    prof = geo.fillet(prof, [0, 0, 0.25, 0.3, 0.2, 0], 4)
    bm = geo.lathe(prof, 32, 'X')
    ob = geo.to_object(name, bm, coll, mat, smooth=40)
    # hex socket
    s = r * 0.42
    hexo = [(s * math.cos(TAU * i / 6), s * math.sin(TAU * i / 6)) for i in range(6)]
    cut = geo.to_object(name + "_sock", geo.prism(hexo, h - 0.7, h + 0.5, 'YZ'), coll, None, None)
    geo.boolean(ob, cut)
    geo.set_smooth(ob, 40)
    if axis == 'X' and sign < 0:
        ob.data.transform(Matrix.Rotation(math.pi, 4, 'Z'))
    return ob


def offset_outline(pts, d):
    """Offsets a closed 2D outline inwards by d (mm) along vertex normals (convex-ish outlines)."""
    n = len(pts)
    area = sum(pts[i][0] * pts[(i + 1) % n][1] - pts[(i + 1) % n][0] * pts[i][1] for i in range(n))
    sgn = 1.0 if area > 0 else -1.0
    out = []
    for i in range(n):
        a = Vector(pts[i - 1])
        b = Vector(pts[(i + 1) % n])
        t = (b - a).normalized()
        nrm = Vector((-t.y, t.x)) * sgn  # inward for CCW outlines
        out.append((pts[i][0] + nrm.x * d, pts[i][1] + nrm.y * d))
    return out


def text_mesh(name, body, size, coll, mat, depth=0.03, align='CENTER'):
    cu = bpy.data.curves.new(name, 'FONT')
    cu.body = body
    cu.size = size * MM
    cu.extrude = depth * MM * 0.5
    cu.align_x = align
    cu.align_y = 'CENTER'
    cu.resolution_u = 6
    ob = bpy.data.objects.new(name, cu)
    coll.objects.link(ob)
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg), depsgraph=dg)
    bpy.data.objects.remove(ob)
    bpy.data.curves.remove(cu)
    mo = bpy.data.objects.new(name, me)
    coll.objects.link(mo)
    me.materials.append(mat)
    return mo


# ---------------------------------------------------------------- the reel

class SpinningReel:
    def __init__(self, spec, mats, coll):
        self.s = spec
        self.m = mats
        self.c = coll
        self.parts = {}

    # ------------------------------------------------------------ body
    def body_outline(self):
        """Side view of the gearbox in (y, z). Crank axis inside, collar on the top front."""
        o = [(-6.0, 10.5), (-16.0, 13.0), (-30.0, 12.6), (-42.0, 8.2), (-49.5, -2.0), (-50.5, -16.0),
             (-46.5, -29.0), (-37.0, -38.0), (-24.0, -41.0), (-13.0, -37.5), (-7.0, -28.0), (-5.0, -16.0),
             (-4.6, -4.0)]
        return geo.resample(geo.spline_closed(o, 24), 0.7, closed=True)

    def build_body(self):
        s, m, c = self.s, self.m, self.c
        b = s['body']
        w = b['width']
        outline = self.body_outline()
        box = geo.to_object("gearbox", geo.prism(outline, -w / 2, w / 2, 'YZ'), c, None, None)
        geo.bevel_modifier(box, b['bevel'], 10, 35.0, 0.62)
        geo.apply_modifiers(box)

        # collar: the round shoulder the rotor turns on, and the nose inside the rotor
        cr = b['collar_radius']
        prof = [(0.0, -22.0), (cr + 0.5, -22.0), (cr + 0.5, -12.0), (cr, -4.4), (cr - 2.6, -2.6), (8.6, -2.2),
                (8.6, 3.2), (0.0, 3.2)]
        prof = geo.fillet(prof, [0, 0, 0, 3.0, 1.2, 0.6, 0.4, 0], 6)
        collar = geo.to_object("collar", geo.lathe(prof, 128, 'Y'), c, None, None)

        # stem: from the gearbox's top up to the foot, leaning slightly forward, a flattened lens section
        st = s['stem']  # noqa
        fy = st['foot_y']
        path = [Vector((0.0, -24.0, 2.0)), Vector((0.0, -23.0, 20.0)), Vector((0.0, -20.5, 42.0)),
                Vector((0.0, -17.5, 62.0)), Vector((0.0, fy - 0.5, st['height'] + 0.8))]
        path = [p for p in _catmull(path, 12)]

        def sec(i, t):
            a = 12.5 + (6.2 - 12.5) * min(1.0, t * 1.25)          # fore-aft half size
            bb = 7.2 + (4.0 - 7.2) * min(1.0, t * 1.2)            # side half size
            flare = max(0.0, (t - 0.9) / 0.1) ** 2                # fillet into the foot
            a += 5.0 * flare
            bb += 2.2 * flare
            base = max(0.0, (0.12 - t) / 0.12) ** 2               # fillet into the gearbox
            a += 8.0 * base
            bb += 4.0 * base
            return geo.superellipse(a, bb, 2.5, 40)
        stem = geo.to_object("stem", geo.sweep(path, sec, True, (0, 1, 0)), c, None, None)

        # rear boss for the anti-reverse switch
        boss = geo.to_object("arboss", geo.lathe(geo.fillet(
            [(0.0, -2.0), (4.2, -2.0), (4.2, 2.0), (0.0, 2.0)], [0, 1.0, 1.0, 0], 4), 48, 'Z',
            centre=(0.0, -41.0, -38.5 - 1.0)), c, None, None)

        foot = self.build_foot()
        body = geo.join([box, collar, stem, boss] + foot, "BodyShell")
        # one watertight shell with moulded fillets where the parts meet
        rm = body.modifiers.new("Remesh", 'REMESH')
        rm.mode = 'VOXEL'
        rm.voxel_size = 0.16 * MM
        rm.adaptivity = 0.0
        sm = body.modifiers.new("Smooth", 'LAPLACIANSMOOTH')
        sm.iterations = 6
        sm.lambda_factor = 0.6
        sm.use_volume_preserve = True
        geo.apply_modifiers(body)
        dec = body.modifiers.new("Decimate", 'DECIMATE')
        dec.ratio = 0.35
        geo.apply_modifiers(body)
        body.data.materials.clear()
        body.data.materials.append(m['body'])
        geo.set_smooth(body, 50)

        parts = [body]
        parts += self.build_side_covers(outline)
        parts += self.build_accents()
        return parts

    def build_foot(self):
        st, m, c = self.s['stem'], self.m, self.c
        L, W, T = st['foot_length'], st['foot_width'], st['foot_thickness']
        y0 = st['foot_y'] - L / 2
        z0 = st['height']
        n = 64
        path = [Vector((0.0, y0 + L * i / n, z0)) for i in range(n + 1)]
        k = 1.0 / 44.0  # the reel seat's curvature (a 22 mm radius handle)

        def sec(i, t):
            prof = math.sin(math.pi * t) ** 0.55
            w = 7.0 + (W - 7.0) * prof
            th = 1.2 + (T - 1.2) * prof
            pts = []
            half = w / 2
            steps = 14
            for j in range(steps + 1):          # bottom, left to right
                x = -half + w * j / steps
                pts.append((k * x * x, x))
            for j in range(steps + 1):          # top, right to left
                x = half - w * j / steps
                pts.append((k * x * x + th, x))
            return pts
        # section points are (u, v) = (height along N = +Z, across along B = +X)
        foot = geo.to_object("foot", geo.sweep(path, sec, True, (0, 0, 1)), c, m['body'], 35)
        return [foot]

    def build_side_covers(self, outline):
        b, m, c = self.s['body'], self.m, self.c
        w = b['width'] / 2
        inner = offset_outline(outline, b['bevel'] + 1.6)
        parts = []
        for side in (-1.0, 1.0):
            x0 = side * (w - 0.2)
            x1 = side * (w + 0.9)
            cov = geo.to_object("cover_%s" % ('L' if side < 0 else 'R'),
                                geo.prism(inner, min(x0, x1), max(x0, x1), 'YZ'), c, None, None)
            geo.bevel_modifier(cov, 0.7, 4, 35.0)
            geo.apply_modifiers(cov)
            cov.data.materials.append(m['body'])
            geo.set_smooth(cov, 35)
            parts.append(cov)
            # three screws hold each cover: on a ring 3.2 mm inside its edge, front-top, rear-top, bottom
            ring = offset_outline(outline, b['bevel'] + 4.8)
            for k, frac in enumerate((0.04, 0.33, 0.66)):
                p = ring[int(frac * len(ring)) % len(ring)]
                sc = screw_head("screw_%s%d" % ('L' if side < 0 else 'R', k), c, m['screw'], 1.55, 0.85,
                                'hex', 'X', side)
                sc.location = Vector((side * (w + 0.85), p[0], p[1])) * MM
                geo.bake_transform(sc)
                parts.append(sc)
        return parts

    def build_accents(self):
        s, m, c = self.s, self.m, self.c
        b = s['body']
        cy, cz = b['crank_axis']
        w = b['width'] / 2
        parts = []
        # decorative anodized ring where the collar meets the rotor
        cr = b['collar_radius']
        ring = geo.lathe(geo.fillet([(cr - 1.9, -4.3), (cr + 0.15, -4.3), (cr + 0.15, -3.0), (cr - 1.9, -3.0)],
                                    0.3, 3, closed=True), 128, 'Y', closed=True)
        parts.append(geo.to_object("collar_ring", ring, c, m['accent'], 40))
        # crank-side hub boss (left) and the screw-in cap on the right
        hub = geo.fillet([(0.0, 0.0), (9.6, 0.0), (9.6, 1.6), (8.6, 2.6), (0.0, 2.6)], [0, 0, 0.6, 0.5, 0], 5)
        hb = geo.to_object("hub_boss", geo.lathe([(r, -a) for r, a in hub], 96, 'X', centre=(-(w + 0.8), cy, cz)),
                           c, m['body'], 40)
        parts.append(hb)
        ribs = 24

        def knurl(th, a, r):
            if r < 6.0 or a < 0.4 or a > 2.4:
                return r
            u = (th * ribs / TAU) % 1.0
            return r - 0.35 * (1.0 - min(1.0, abs(u - 0.5) * 4.0))
        cap = geo.fillet([(0.0, 0.0), (7.6, 0.0), (7.6, 2.6), (6.4, 3.4), (0.0, 3.6)], [0, 0, 0.5, 0.6, 0], 4)
        cap = geo.resample(cap, 0.2)
        cp = geo.to_object("handle_cap", geo.lathe(cap, ribs * 8, 'X', rmod=knurl, centre=(w + 0.8, cy, cz)),
                           c, m['accent_x'], 40)
        parts.append(cp)
        # anti-reverse switch: a small paddle under the rear boss
        sw = geo.to_object("ar_switch", geo.sweep(
            [Vector((0.0, -41.0, -40.5)), Vector((0.0, -43.0, -44.5)), Vector((0.0, -46.0, -46.5))],
            lambda i, t: geo.rounded_rect(1.6, 6.0 - 1.5 * t, 0.6, 3), True, (0, 1, 0)), c, m['screw'], 35)
        parts.append(sw)
        # print: brand and model on the right cover (flat face, +X)
        t1 = text_mesh("print_brand", self.s['display']['brand'], 3.4, c, m['print'])
        t1.rotation_euler = Euler((math.radians(90), 0, math.radians(90)))
        t1.location = Vector((w + 0.92, -28.0, -2.0)) * MM
        geo.bake_transform(t1)
        t2 = text_mesh("print_model", "%s %s" % (self.s['display']['model'], self.s['display']['size_label']),
                       2.2, c, m['print_gold'])
        t2.rotation_euler = Euler((math.radians(90), 0, math.radians(90)))
        t2.location = Vector((w + 0.92, -28.0, -6.4)) * MM
        geo.bake_transform(t2)
        parts += [t1, t2]
        return parts

    # ------------------------------------------------------------ rotor and bail
    def build_rotor(self):
        s, m, c = self.s, self.m, self.c
        r = s['rotor']
        R, L, wall = r['cup_radius'], r['cup_length'], r['wall']
        prof = [(9.2, -1.4), (R - 2.6, -1.4), (R, 1.6), (R, L - 1.8), (R - 0.6, L), (R - wall, L),
                (R - wall, 4.2), (12.2, 3.6), (10.6, 5.0), (9.2, 5.0)]
        prof = geo.fillet(prof, [0.3, 2.4, 2.0, 0.8, 0.5, 0.4, 2.0, 1.2, 0.4, 0.3], 6, closed=True)
        cup = geo.to_object("rotor_cup", geo.lathe(prof, 160, 'Y', closed=True), c, None, None)
        # lightening windows between the arms
        for k in range(r['windows']):
            ang = math.pi / 2 + k * math.pi
            win = geo.rounded_rect(L - 9.0, 2.0 * R * math.sin(math.radians(26)), 3.0, 6)
            cut = geo.to_object("win", geo.prism(win, R - 4.0, R + 4.0, 'YZ'), c, None, None)
            # prism is along X; turn it to the window's radial direction and centre it on the wall
            cut.data.transform(Matrix.Rotation(ang, 4, 'Y'))
            cut.location = Vector((0.0, 4.2 + (L - 4.2) / 2 - 0.4, 0.0)) * MM
            geo.bake_transform(cut)
            geo.boolean(cup, cut)
        geo.set_material(cup, m['rotor'])
        geo.set_smooth(cup, 35)
        parts = [cup]

        # two arms out to the bail pivots (at +X and -X). They leave the cup behind the spool skirt's rearmost
        # edge and run forward outside it (the skirt slides inside them as the spool oscillates).
        pr, py = r['arm_radius'], r['pivot_y']
        for side in (1.0, -1.0):
            pts = [(R - 1.5, 1.0), (R + 1.0, -0.2), (pr - 1.0, 1.0), (pr, 5.0), (pr, 12.0), (pr, py - 1.0)]
            path = [Vector((side * a, b, 0.0)) for a, b in _catmull2(pts, 10)]

            def sec(i, t):
                wdt = 12.0 - 4.5 * t
                th = 3.4 - 0.6 * t
                return geo.rounded_rect(wdt, th, 1.2, 4)
            arm = geo.to_object("rotor_arm_%s" % ('R' if side > 0 else 'L'),
                                geo.sweep(path, sec, True, (0, 0, 1)), c, m['rotor'], 40)
            parts.append(arm)
            # pivot pad: a round boss on the arm's end, axis along X
            pad = geo.fillet([(0.0, 0.0), (4.6, 0.0), (4.6, 2.6), (0.0, 2.6)], [0, 0.6, 0.6, 0], 4)
            pd = geo.to_object("pivot_pad", geo.lathe([(q, side * (a - 1.3) + side * (pr - 0.4)) for q, a in pad],
                                                      64, 'X', centre=(0.0, py, 0.0)), c, m['rotor'], 40)
            parts.append(pd)
        # spool shaft nut at the rotor's centre (inside the spool skirt, seen with the spool off)
        nut = [(4.6 * math.cos(TAU * i / 6 + 0.5), 4.6 * math.sin(TAU * i / 6 + 0.5)) for i in range(6)]
        nb = geo.prism(nut, 5.0, 8.2, 'XZ')
        no = geo.to_object("shaft_nut", nb, c, m['steel'], 30)
        parts.append(no)
        return parts

    def bail_curve(self, phi):
        r, b = self.s['rotor'], self.s['bail']
        pr, py = r['arm_radius'], r['pivot_y']
        x = (pr + 0.4) * math.cos(phi)
        y = py + (b['apex_y'] - py) * math.sin(phi)
        z = -b['apex_radius'] * math.sin(phi)
        return Vector((x, y, z))

    def bail_tangent(self, phi):
        return (self.bail_curve(phi + 1e-3) - self.bail_curve(phi - 1e-3)).normalized()

    def build_bail(self):
        """Wire, line roller and the two bail arms. The roller sits on the wire's own line next to the roller-side
        pivot, so the line slides down the wire straight into the roller's groove."""
        s, m, c = self.s, self.m, self.c
        b, ro = s['bail'], s['roller']
        pr, py = s['rotor']['arm_radius'], s['rotor']['pivot_y']
        rw = b['wire_diameter'] / 2
        L, rr, gd = ro['length'], ro['radius'], ro['groove_depth']
        parts = []
        speed = (self.bail_curve(0.25) - self.bail_curve(0.24)).length / 0.01   # mm per radian near the roller
        half = L / 2 + 1.0                                                       # roller + its flanges
        phi_r = (half + 3.2) / speed                                             # clear of the pivot boss
        mid = self.bail_curve(phi_r)
        ax = self.bail_tangent(phi_r)
        a0 = phi_r + (half + 1.4) / speed                                        # the wire starts past the cap
        a1 = math.pi - 3.0 / speed
        n = 240
        path = [mid + ax * (half + 0.2)] + [self.bail_curve(a0 + (a1 - a0) * i / n) for i in range(n + 1)]
        endp = self.bail_curve(math.pi)
        path.append(endp + Vector((-1.2, 0.0, -0.4)))
        wire = geo.to_object("bail_wire", geo.tube(path, rw, 20, True, (0, 1, 0)), c, m['wire'], 50)
        parts.append(wire)
        # line roller (its own part: it spins about its axis)
        prof = [(0.0, -L / 2), (rr, -L / 2), (rr, -L / 2 + 0.6), (rr - gd, 0.0), (rr, L / 2 - 0.6), (rr, L / 2),
                (0.0, L / 2)]
        prof = geo.fillet(prof, [0, 0.4, 0.5, 2.0, 0.5, 0.4, 0], 6)
        roller = geo.to_object("Roller", geo.lathe(prof, 64, 'Y'), c, m['steel'], 40)
        rot = Vector((0, 1, 0)).rotation_difference(ax).to_matrix().to_4x4()
        self.parts['roller'] = roller
        self.parts['roller_frame'] = Matrix.Translation(mid * MM) @ rot
        self.parts['roller_axis'] = ax
        self.parts['line_exit'] = mid + (mid - Vector((0.0, mid.y, 0.0))).normalized() * (rr - gd)
        # housing flanges either side of the roller: the bail arm's end (rear) and the wire's end (front)
        for sgn in (-1.0, 1.0):
            cap = [(0.0, 0.0), (rr + 1.3, 0.0), (rr + 1.3, 1.1), (rr + 0.6, 1.6), (0.0, 1.6)]
            cap = geo.fillet(cap, [0, 0.3, 0.5, 0.6, 0], 4)
            prof2 = [(q, sgn * (L / 2 + 0.1 + a)) for q, a in cap]
            hb = geo.to_object("roller_flange", geo.lathe(prof2, 64, 'Y'), c, m['wire'] if sgn > 0 else m['steel'], 40)
            hb.data.transform(Matrix.Translation(mid * MM) @ rot)
            parts.append(hb)
        # bail arm (roller side): a pressed plate from the pivot boss to the roller housing's rear flange
        piv = Vector((pr + 1.2, py, 0.0))
        start = mid - ax * (L / 2 + 1.2)
        bend = piv.lerp(start, 0.5) + Vector((1.2, 0.0, 0.0))
        arm = geo.to_object("bail_arm", geo.sweep(_catmull([piv, bend, start], 8),
                                                  lambda i, t: geo.rounded_rect(1.8, 7.5 - 2.5 * t, 0.7, 4),
                                                  True, (1, 0, 0)), c, m['steel'], 40)
        parts.append(arm)
        # pivot bosses on both arms' ends (the bail turns on them) and the far-side holder the wire ends in
        for side in (1.0, -1.0):
            boss = geo.fillet([(0.0, 0.0), (4.4, 0.0), (4.4, 2.2), (3.6, 2.8), (0.0, 2.8)], [0, 0.4, 0.5, 0.5, 0], 4)
            bp = geo.to_object("bail_boss", geo.lathe([(q, side * (pr + 0.9 + a)) for q, a in boss], 64, 'X',
                                                      centre=(0.0, py, 0.0)), c, m['steel'], 40)
            parts.append(bp)
            sc = screw_head("bail_screw", c, m['screw'], 1.6, 0.8, 'hex', 'X', side)
            sc.location = Vector((side * (pr + 3.6), py, 0.0)) * MM
            geo.bake_transform(sc)
            parts.append(sc)
        return parts

    # ------------------------------------------------------------ spool, line, drag
    def spool_profile(self):
        sp = self.s['spool']
        lr, ar, ll = sp['lip_radius'], sp['arbor_radius'], sp['line_length']
        sr, sl = sp['skirt_radius'], sp['skirt_length']
        y_rear = 26.4            # the line area's rear flange
        y_front = y_rear + ll + 0.6
        ys = y_rear - sl         # skirt's rear edge
        yh = y_rear - 1.4        # the hollow inside the skirt ends here (the rotor cup slides into it)
        wall = 1.3
        lt = sp['lip_thickness']
        prof = [(sr - wall, ys + 0.3), (sr - 0.5, ys), (sr, ys + 0.5), (sr, y_rear - 0.8), (sr - 0.8, y_rear),
                (ar + 0.9, y_rear + 0.25), (ar, y_rear + 1.0), (ar + sp['lip_taper'], y_front - 0.8),
                (lr - 1.6, y_front - 0.2), (lr, y_front + 0.4), (lr, y_front + lt - 0.2),
                (lr - 1.1, y_front + lt + 0.5), (15.2, y_front + 2.4), (14.4, y_front + 1.5),
                (4.2, y_front + 1.5), (4.2, yh - 2.5), (7.2, yh), (sr - wall, yh)]
        rad = [0.2, 0.3, 0.3, 0.6, 0.4, 0.8, 0.9, 0.0, 1.2, 0.6, 0.5, 0.8, 0.6, 0.3, 0.3, 1.5, 1.0, 0.8]
        return geo.fillet(prof, rad, 6, closed=True), y_rear, y_front, ys

    def build_spool(self):
        s, m, c = self.s, self.m, self.c
        sp = s['spool']
        prof, y_rear, y_front, ys = self.spool_profile()
        spool = geo.to_object("spool_body", geo.lathe(prof, 192, 'Y', closed=True), c, None, None)
        # skirt holes (machined through) and front-face pockets
        for k in range(sp['skirt_holes']):
            ang = TAU * k / sp['skirt_holes']
            cut = geo.to_object("hole", geo.lathe([(0.0, -4.0), (sp['skirt_hole_radius'], -4.0),
                                                   (sp['skirt_hole_radius'], 4.0), (0.0, 4.0)], 24, 'X',
                                                  centre=(sp['skirt_radius'], (ys + y_rear) / 2 + 1.2, 0.0)),
                                c, None, None)
            cut.data.transform(Matrix.Rotation(ang, 4, 'Y'))
            geo.boolean(spool, cut)
        for k in range(sp['front_face_holes']):
            ang = TAU * k / sp['front_face_holes']
            rr = 19.2
            cut = geo.to_object("pocket", geo.lathe([(0.0, -1.2), (2.1, -1.2), (2.1, 1.2), (0.0, 1.2)], 32, 'Y',
                                                    centre=(rr, y_front + 2.4, 0.0)), c, None, None)
            cut.data.transform(Matrix.Rotation(ang, 4, 'Y'))
            geo.boolean(spool, cut)
        geo.set_material(spool, m['spool'], m['lip'])
        # polished lip: faces at the lip's outer rim
        for p in spool.data.polygons:
            cen = p.center / MM
            rad = math.hypot(cen.x, cen.z)
            if rad > sp['lip_radius'] - 1.3 and cen.y > y_front - 0.4:
                p.material_index = 1
        geo.set_smooth(spool, 35)
        parts = [spool]
        parts += self.build_line(y_rear, y_front)
        drag = self.build_drag(y_front)
        ring = text_mesh("print_size", "%s" % s['display']['size_label'], 2.6, c, m['print'])
        ring.rotation_euler = Euler((math.radians(90), 0, math.radians(180)))   # reads from the front (+Y)
        ring.location = Vector((0.0, y_front + 2.45, -18.6)) * MM
        geo.bake_transform(ring)
        parts.append(ring)
        return parts, drag

    def build_line(self, y_rear, y_front):
        s, m, c = self.s, self.m, self.c
        sp, ln = s['spool'], s['line']
        d = ln['diameter']
        ar = sp['arbor_radius']
        top = ar + ln['fill'] * (sp['lip_radius'] - 0.9 - ar)
        y0, y1 = y_rear + 1.2, y_front - 1.0
        core = [(0.0, y0), (top - 0.12, y0 + 0.6), (top - 0.12, y1 - 0.4), (0.0, y1)]
        core = [(ar + 0.05, y0 - 0.3), (top - 0.2, y0 + 0.5), (top - 0.2, y1 - 0.3), (ar + 0.05, y1)]
        bm = geo.lathe(core, 192, 'Y', closed=True)
        body = geo.to_object("line_core", bm, c, m['line'], 30)
        parts = [body]
        # the outer layers: helices crossing each other (a cross-wound lay), each strand a real tube
        pitch = ln['pitch']
        length = (y1 - 0.3) - (y0 + 0.5)
        k = max(4, int(round(pitch / (d * 1.05))))
        turns = length / pitch
        seg_turn = 120
        nseg = int(turns * seg_turn)
        bms = bmesh.new()
        for direction, rr in (() if getattr(self, "game", False) else ((1.0, top), (-1.0, top + d * 0.82))):
            for j in range(k):
                ph = TAU * j / k + (0.37 if direction < 0 else 0.0)
                pts = []
                for i in range(nseg + 1):
                    t = i / nseg
                    th = ph + direction * TAU * turns * t
                    y = (y0 + 0.5) + length * t
                    pts.append(Vector((rr * math.cos(th), y, rr * math.sin(th))))
                tb = geo.tube(pts, d / 2, 5, False, (0, 1, 0))
                me = bpy.data.meshes.new("tmp")
                tb.to_mesh(me)
                tb.free()
                bms.from_mesh(me)
                bpy.data.meshes.remove(me)
        if not getattr(self, 'game', False):
            lay = geo.to_object("line_lay", bms, c, m['line'], 60)
            parts.append(lay)
        else:
            bms.free()
        self.parts['line_top'] = top
        return parts

    def build_drag(self, y_front):
        s, m, c = self.s, self.m, self.c
        dk = s['drag_knob']
        R, H, ribs, depth = dk['radius'], dk['height'], dk['ribs'], dk['rib_depth']
        y0 = y_front + 1.2

        def rib(th, a, r):
            if r < R - 1.5 or a < y0 + 1.6 or a > y0 + H - 3.2:
                return r
            u = (th * ribs / TAU) % 1.0
            g = max(0.0, 1.0 - abs(u - 0.5) / 0.2)
            return r - depth * min(1.0, g * 1.6)
        prof = [(0.0, y0), (R - 0.6, y0), (R, y0 + 1.2), (R, y0 + H - 2.6), (R - 1.4, y0 + H - 0.6),
                (8.4, y0 + H), (0.0, y0 + H)]
        prof = geo.resample(geo.fillet(prof, [0, 0.4, 0.6, 1.4, 1.0, 0.5, 0], 6), 0.25)
        knob = geo.to_object("DragKnob", geo.lathe(prof, ribs * 14, 'Y', rmod=rib), c, m['drag'], 35)
        cap = geo.fillet([(0.0, y0 + H - 0.4), (7.6, y0 + H - 0.4), (7.6, y0 + H + 0.5), (0.0, y0 + H + 0.7)],
                         [0, 0.3, 0.4, 0], 4)
        cp = geo.to_object("drag_cap", geo.lathe(cap, 96, 'Y'), c, m['cap'], 40)
        mark = text_mesh("print_drag", "-  DRAG  +", 1.5, c, m['print'])
        mark.rotation_euler = Euler((math.radians(90), 0, math.radians(180)))
        mark.location = Vector((0.0, y0 + H + 0.72, 0.0)) * MM
        geo.bake_transform(mark)
        return [knob, cp, mark], y0 + H

    # ------------------------------------------------------------ crank
    def build_crank(self):
        s, m, c = self.s, self.m, self.c
        b, ck = s['body'], s['crank']
        cy, cz = b['crank_axis']
        w = b['width'] / 2
        x0 = -(w + 3.4)
        L = ck['arm_length']
        parts = []
        # the crank's nut and folding block at the hub (turns with the crank)
        hub = geo.fillet([(0.0, 0.0), (7.4, 0.0), (7.4, 3.2), (6.0, 4.6), (0.0, 4.6)], [0, 0, 0.6, 0.8, 0], 5)
        hb = geo.to_object("crank_hub", geo.lathe([(r, -a) for r, a in hub], 96, 'X', centre=(x0 + 1.0, 0, 0)),
                           c, m['accent_x'], 40)
        parts.append(hb)
        # arm: radial in the crank's plane (local +Y at angle 0), stepping out to -X
        n = 40
        path = []
        for i in range(n + 1):
            t = i / n
            path.append(Vector((x0 - 2.8 - 2.6 * t * t, L * t, 0.0)))

        def sec(i, t):
            return geo.rounded_rect(4.4 - 0.9 * t, 10.0 - 3.6 * t, 1.4, 5)
        arm = geo.to_object("crank_arm", geo.sweep(path, sec, True, (1, 0, 0)), c, m['crank'], 35)
        parts.append(arm)
        # knob pin boss
        end = path[-1]
        boss = geo.fillet([(0.0, 0.0), (4.6, 0.0), (4.6, 2.2), (0.0, 2.6)], [0, 0.5, 0.6, 0], 4)
        bs = geo.to_object("knob_boss", geo.lathe([(r, -a) for r, a in boss], 64, 'X',
                                                  centre=(end.x - 2.0, end.y, end.z)), c, m['crank'], 40)
        parts.append(bs)
        # I-knob in EVA, flattened across the arm (its broad faces to the fingertips)
        KL = ck['knob_length']
        prof = [(0.0, 0.0), (3.4, 0.0), (3.4, 1.8), (6.2, 3.4), (8.8, 9.5), (8.2, 17.0), (9.4, 24.5),
                (8.2, KL - 0.6), (0.0, KL)]
        prof = geo.fillet(prof, [0, 0.3, 0.6, 1.5, 3.0, 5.0, 3.5, 2.6, 0], 6)
        flat = 0.64

        def oval(th, a, r):
            return r * flat / math.sqrt((flat * math.cos(th)) ** 2 + math.sin(th) ** 2)
        kx = end.x - 4.3
        knob = geo.to_object("knob_grip", geo.lathe([(r, -a) for r, a in prof], 96, 'X', rmod=oval,
                                               centre=(kx, end.y, end.z)), c, m['knob'], 40)
        endcap = geo.fillet([(0.0, KL - 0.8), (5.2, KL - 0.8), (5.2, KL + 0.2), (0.0, KL + 0.5)], [0, 0.3, 0.4, 0], 4)
        ec = geo.to_object("knob_cap", geo.lathe([(r, -a) for r, a in endcap], 64, 'X', centre=(kx, end.y, end.z)),
                           c, m['accent_x'], 40)
        return parts, [knob, ec], Vector((kx, end.y, end.z))

    # ------------------------------------------------------------ assembly
    def build(self):
        """The part tree with the mount-point standard's names (UNITY_INTEGRATION.md): every *Pivot node sits on its
        part's axis and carries the part's mesh (named after the part) in its own frame, so the game turns the pivot."""
        s, c = self.s, self.c
        root = geo.empty("ReelRoot", (0, 0, 0), None, c, 0.02)
        body = geo.join(self.build_body(), "Body")
        body.parent = root

        rotor = geo.empty("RotorPivot", (0, 0, 0), root, c)
        geo.join(self.build_rotor(), "Rotor").parent = rotor
        py = s['rotor']['pivot_y']
        bail = geo.empty("BailPivot", (0, py, 0), rotor, c)
        bail_mesh = geo.join(self.build_bail(), "Bail")
        bail_mesh.data.transform(Matrix.Translation(Vector((0, -py, 0)) * MM))
        bail_mesh.parent = bail
        roller = self.parts['roller']
        roller.parent = bail
        roller.matrix_basis = Matrix.Translation(Vector((0, -py, 0)) * MM) @ self.parts['roller_frame']
        ex = self.parts['line_exit']
        exit_pt = geo.empty("LineExitPoint", (ex.x, ex.y - py, ex.z), bail, c)

        spool = geo.empty("SpoolPivot", (0, 0, 0), root, c)
        spool_parts, (drag_parts, drag_top) = self.build_spool()
        line_parts = [p for p in spool_parts if p.name.startswith("line")]
        shell = [p for p in spool_parts if not p.name.startswith("line")]
        geo.join(shell, "Spool").parent = spool
        geo.join(line_parts, "Line").parent = spool
        dpiv = geo.empty("DragPivot", (0, 0, 0), spool, c)
        drag = geo.join(drag_parts, "DragKnob")
        drag.parent = dpiv

        cy, cz = s['body']['crank_axis']
        crank = geo.empty("HandlePivot", (0, cy, cz), root, c)
        arm_parts, knob_parts, knob_at = self.build_crank()
        arm = geo.join(arm_parts, "Crank")
        arm.data.transform(Matrix.Translation(Vector((0, -cy, -cz)) * MM))
        arm.parent = crank
        kl = knob_at - Vector((0, cy, cz))
        knob = geo.empty("KnobPivot", (kl.x, kl.y, kl.z), crank, c)
        kj = geo.join(knob_parts, "Knob")
        kj.data.transform(Matrix.Translation(-knob_at * MM))
        kj.parent = knob
        foot = geo.empty("ReelFoot", (0, s['stem']['foot_y'], s['stem']['height'] + s['stem']['foot_thickness']),
                         root, c)
        self.objects = dict(root=root, body=body, rotor=rotor, bail=bail, roller=roller, spool=spool, drag=drag,
                            drag_pivot=dpiv, crank=crank, knob=knob, foot=foot, line_exit=exit_pt)
        self.axes = {
            "RotorPivot": [0, 1, 0], "SpoolPivot": [0, 1, 0], "DragPivot": [0, 1, 0], "HandlePivot": [1, 0, 0],
            "KnobPivot": [1, 0, 0], "BailPivot": [1, 0, 0],
            "Roller": [round(v, 5) for v in self.parts['roller_axis']],
        }
        return root

    def pose(self, bail_open=0.0, crank_deg=0.0, spool_t=0.5):
        s = self.s
        o = self.objects
        o['bail'].rotation_euler = (math.radians(s['bail']['open_angle_deg']) * bail_open, 0.0, 0.0)
        o['crank'].rotation_euler = (math.radians(crank_deg), 0.0, 0.0)
        o['rotor'].rotation_euler = (0.0, math.radians(-crank_deg * s['gear']['ratio']), 0.0)
        stroke = s['gear']['oscillation_stroke']
        o['spool'].location = (0.0, (spool_t - 0.5) * stroke * MM, 0.0)


def _catmull(pts, per):
    out = []
    P = [pts[0]] + list(pts) + [pts[-1]]
    for i in range(1, len(P) - 2):
        p0, p1, p2, p3 = P[i - 1], P[i], P[i + 1], P[i + 2]
        for k in range(per):
            t = k / per
            t2, t3 = t * t, t * t * t
            out.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t2
                              + (-p0 + 3 * p1 - 3 * p2 + p3) * t3))
    out.append(pts[-1])
    return out


def _catmull2(pts, per):
    return [(p.x, p.y) for p in _catmull([Vector(p) for p in pts], per)]

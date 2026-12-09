"""Geometry helpers for the equipment factory (run inside Blender).

All builders take millimetres and write metres (MM). Everything is deterministic: no random calls without a seeded
generator. Lathes revolve about a chosen axis; sweeps use parallel-transport frames; 2D outlines are filleted
analytically (arcs of a given radius), never by noise.
"""
import math

import bmesh
import bpy
from mathutils import Matrix, Vector

MM = 0.001
TAU = 2.0 * math.pi


# ---------------------------------------------------------------- objects

def collection(name):
    c = bpy.data.collections.get(name)
    if c is None:
        c = bpy.data.collections.new(name)
        bpy.context.scene.collection.children.link(c)
    return c


def to_object(name, bm, coll=None, mat=None, smooth=30.0, parent=None):
    me = bpy.data.meshes.new(name)
    bm.normal_update()
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    (coll or bpy.context.scene.collection).objects.link(ob)
    if mat is not None:
        me.materials.append(mat)
    if smooth is not None:
        set_smooth(ob, smooth)
    if parent is not None:
        ob.parent = parent
    return ob


def set_smooth(ob, angle_deg=30.0):
    """Smooth shading with sharp edges where faces meet at more than angle_deg."""
    me = ob.data
    bm = bmesh.new()
    bm.from_mesh(me)
    lim = math.radians(angle_deg)
    for f in bm.faces:
        f.smooth = True
    for e in bm.edges:
        if len(e.link_faces) != 2:
            e.smooth = True
            continue
        e.smooth = e.calc_face_angle(0.0) <= lim
    bm.to_mesh(me)
    bm.free()


def empty(name, loc_mm=(0, 0, 0), parent=None, coll=None, size=0.004):
    ob = bpy.data.objects.new(name, None)
    ob.empty_display_type = 'ARROWS'
    ob.empty_display_size = size
    ob.location = Vector(loc_mm) * MM
    (coll or bpy.context.scene.collection).objects.link(ob)
    if parent is not None:
        ob.parent = parent
    return ob


def apply_modifiers(ob):
    dg = bpy.context.evaluated_depsgraph_get()
    ev = ob.evaluated_get(dg)
    me = bpy.data.meshes.new_from_object(ev, preserve_all_data_layers=True, depsgraph=dg)
    old = ob.data
    ob.modifiers.clear()
    ob.data = me
    bpy.data.meshes.remove(old)


def join(objs, name):
    """Joins meshes into the first (world transforms baked)."""
    bm = bmesh.new()
    mats = []
    for o in objs:
        me = o.data.copy()
        me.transform(o.matrix_world)
        start = len(mats)
        for m in o.data.materials:
            mats.append(m)
        tmp = bmesh.new()
        tmp.from_mesh(me)
        for f in tmp.faces:
            f.material_index += start
        tmp.to_mesh(me)
        tmp.free()
        bm.from_mesh(me)
        bpy.data.meshes.remove(me)
    coll = objs[0].users_collection[0]
    for o in objs:
        bpy.data.objects.remove(o)
    ob = to_object(name, bm, coll, smooth=None)
    for m in mats:
        ob.data.materials.append(m)
    return ob


# ---------------------------------------------------------------- 2D

def _v2(p):
    return Vector((p[0], p[1]))


def fillet(poly, radii, steps=8, closed=False):
    """Rounds the corners of a polyline with true circular arcs. radii: scalar or list per vertex (0 = sharp)."""
    n = len(poly)
    out = []
    for i in range(n):
        p = _v2(poly[i])
        r = radii[i] if isinstance(radii, (list, tuple)) else radii
        if (not closed and (i == 0 or i == n - 1)) or r <= 0:
            out.append((p.x, p.y))
            continue
        a = _v2(poly[i - 1])
        b = _v2(poly[(i + 1) % n])
        v1 = a - p
        v2 = b - p
        l1, l2 = v1.length, v2.length
        if l1 < 1e-9 or l2 < 1e-9:
            out.append((p.x, p.y))
            continue
        v1 /= l1
        v2 /= l2
        ang = math.acos(max(-1.0, min(1.0, v1.dot(v2))))
        if ang < 1e-3 or ang > math.pi - 1e-3:
            out.append((p.x, p.y))
            continue
        t = r / math.tan(ang / 2.0)
        t = min(t, 0.49 * l1, 0.49 * l2)
        re = t * math.tan(ang / 2.0)
        p1 = p + v1 * t
        p2 = p + v2 * t
        bis = (v1 + v2).normalized()
        c = p + bis * (re / math.sin(ang / 2.0))
        a1 = math.atan2(p1.y - c.y, p1.x - c.x)
        a2 = math.atan2(p2.y - c.y, p2.x - c.x)
        da = (a2 - a1 + math.pi) % TAU - math.pi
        for k in range(steps + 1):
            t2 = a1 + da * k / steps
            out.append((c.x + re * math.cos(t2), c.y + re * math.sin(t2)))
    return out


def rounded_rect(w, h, r, steps=6):
    r = min(r, 0.5 * w - 1e-4, 0.5 * h - 1e-4)
    pts = [(-w / 2, -h / 2), (w / 2, -h / 2), (w / 2, h / 2), (-w / 2, h / 2)]
    return fillet(pts, r, steps, closed=True)


def ellipse(a, b, n=24, phase=0.0):
    return [(a * math.cos(phase + TAU * i / n), b * math.sin(phase + TAU * i / n)) for i in range(n)]


def superellipse(a, b, e=2.6, n=32):
    out = []
    for i in range(n):
        t = TAU * i / n
        c, s = math.cos(t), math.sin(t)
        out.append((a * math.copysign(abs(c) ** (2 / e), c), b * math.copysign(abs(s) ** (2 / e), s)))
    return out


def resample(poly, step, closed=False):
    """Even spacing along a polyline (keeps the shape, evens the facets)."""
    pts = [Vector((p[0], p[1])) for p in poly]
    if closed:
        pts.append(pts[0])
    seg = [(pts[i + 1] - pts[i]).length for i in range(len(pts) - 1)]
    total = sum(seg)
    n = max(2, int(round(total / step)))
    out = []
    i, acc = 0, 0.0
    for k in range(n + (0 if closed else 1)):
        d = total * k / n
        while i < len(seg) - 1 and acc + seg[i] < d:
            acc += seg[i]
            i += 1
        t = 0.0 if seg[i] < 1e-12 else (d - acc) / seg[i]
        p = pts[i].lerp(pts[i + 1], max(0.0, min(1.0, t)))
        out.append((p.x, p.y))
    return out


# ---------------------------------------------------------------- lathes

def _axis_point(axis, r, a, th):
    c, s = math.cos(th), math.sin(th)
    if axis == 'Y':
        return Vector((r * c, a, r * s))
    if axis == 'X':
        return Vector((a, r * c, r * s))
    return Vector((r * c, r * s, a))


def lathe(profile, seg=128, axis='Y', closed=False, rmod=None, centre=(0, 0, 0), theta0=0.0):
    """Revolves a (radius, axial) profile in mm. Points with radius 0 close onto the axis.
    closed=True joins the profile's last point to its first (a ring section such as a tube wall).
    rmod(theta, axial, radius) -> radius lets a lathe carry knurls, ribs or flats (deterministic patterns only)."""
    bm = bmesh.new()
    cv = Vector(centre)
    rings = []
    on_axis = [abs(r) < 1e-9 for r, _ in profile]
    axis_verts = {}
    for i in range(seg):
        th = theta0 + TAU * i / seg
        ring = []
        for j, (r, a) in enumerate(profile):
            if on_axis[j]:
                v = axis_verts.get(j)
                if v is None:
                    v = bm.verts.new((_axis_point(axis, 0.0, a, 0.0) + cv) * MM)
                    axis_verts[j] = v
                ring.append(v)
                continue
            rr = rmod(th, a, r) if rmod else r
            ring.append(bm.verts.new((_axis_point(axis, rr, a, th) + cv) * MM))
        rings.append(ring)
    n = len(profile)
    last = n if closed else n - 1
    for i in range(seg):
        A, B = rings[i], rings[(i + 1) % seg]
        for j in range(last):
            j2 = (j + 1) % n
            quad = [A[j], A[j2], B[j2], B[j]]
            uniq = []
            for v in quad:
                if v not in uniq:
                    uniq.append(v)
            if len(uniq) >= 3:
                try:
                    bm.faces.new(uniq)
                except ValueError:
                    pass
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm


# ---------------------------------------------------------------- sweeps

def frames(path, up=(0, 0, 1)):
    """Parallel-transport frames (T, N, B) along a polyline of Vectors."""
    pts = [Vector(p) for p in path]
    T = []
    for i in range(len(pts)):
        if i == 0:
            t = pts[1] - pts[0]
        elif i == len(pts) - 1:
            t = pts[-1] - pts[-2]
        else:
            t = pts[i + 1] - pts[i - 1]
        T.append(t.normalized())
    upv = Vector(up)
    n = (upv - T[0] * upv.dot(T[0]))
    if n.length < 1e-6:
        n = Vector((1, 0, 0)) - T[0] * T[0].x
    n.normalize()
    N = [n]
    for i in range(1, len(pts)):
        q = T[i - 1].rotation_difference(T[i])
        n = (q @ N[-1])
        n = (n - T[i] * n.dot(T[i])).normalized()
        N.append(n)
    B = [T[i].cross(N[i]) for i in range(len(pts))]
    return pts, T, N, B


def sweep(path, section, caps=True, up=(0, 0, 1), twist=None):
    """Sweeps closed 2D sections along a path (mm). section(i, t) -> list of (u, v): u along the frame's N, v along B.
    All sections must have the same number of points. twist(t) -> radians about the tangent."""
    pts, T, N, B = frames(path, up)
    bm = bmesh.new()
    rings = []
    m = len(pts)
    for i in range(m):
        t = i / (m - 1)
        sec = section(i, t)
        tw = twist(t) if twist else 0.0
        c, s = math.cos(tw), math.sin(tw)
        n2 = N[i] * c + B[i] * s
        b2 = B[i] * c - N[i] * s
        ring = [bm.verts.new((pts[i] + n2 * u + b2 * v) * MM) for u, v in sec]
        rings.append(ring)
    k = len(rings[0])
    for i in range(m - 1):
        A, Bn = rings[i], rings[i + 1]
        for j in range(k):
            bm.faces.new((A[j], A[(j + 1) % k], Bn[(j + 1) % k], Bn[j]))
    if caps:
        bm.faces.new(list(reversed(rings[0])))
        bm.faces.new(rings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm


def tube(path, radius, sides=12, caps=True, up=(0, 0, 1)):
    sec = [(radius * math.cos(TAU * i / sides), radius * math.sin(TAU * i / sides)) for i in range(sides)]
    return sweep(path, lambda i, t: sec, caps, up)


def prism(outline, z0, z1, plane='YZ'):
    """Extrudes a closed 2D outline between z0 and z1 (mm). plane 'YZ': outline in (y, z), extruded along X."""
    bm = bmesh.new()

    def P(p, d):
        if plane == 'YZ':
            return Vector((d, p[0], p[1])) * MM
        if plane == 'XY':
            return Vector((p[0], p[1], d)) * MM
        return Vector((p[0], d, p[1])) * MM  # 'XZ'

    a = [bm.verts.new(P(p, z0)) for p in outline]
    b = [bm.verts.new(P(p, z1)) for p in outline]
    n = len(outline)
    for i in range(n):
        bm.faces.new((a[i], a[(i + 1) % n], b[(i + 1) % n], b[i]))
    bm.faces.new(list(reversed(a)))
    bm.faces.new(b)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm


def bevel_modifier(ob, width_mm, segments=6, angle=30.0, profile=0.5):
    m = ob.modifiers.new("Bevel", 'BEVEL')
    m.width = width_mm * MM
    m.segments = segments
    m.limit_method = 'ANGLE'
    m.angle_limit = math.radians(angle)
    m.profile = profile
    m.harden_normals = False
    m.use_clamp_overlap = True
    return m


def boolean(ob, cutter, op='DIFFERENCE', solver='EXACT'):
    m = ob.modifiers.new("Bool", 'BOOLEAN')
    m.operation = op
    m.object = cutter
    m.solver = solver
    apply_modifiers(ob)
    bpy.data.objects.remove(cutter)


def set_material(ob, *mats):
    """Replaces the object's material slots with mats and puts every face on the first one (booleans leave empty
    slots behind for the cutters)."""
    ob.data.materials.clear()
    for m in mats:
        ob.data.materials.append(m)
    for p in ob.data.polygons:
        p.material_index = 0


def spline_closed(pts, per=16, tension=0.5):
    """Closed Catmull-Rom curve through 2D points (a smooth outline, no corners)."""
    P = [Vector((p[0], p[1])) for p in pts]
    n = len(P)
    out = []
    for i in range(n):
        p0, p1, p2, p3 = P[i - 1], P[i], P[(i + 1) % n], P[(i + 2) % n]
        m1 = (p2 - p0) * tension
        m2 = (p3 - p1) * tension
        for k in range(per):
            t = k / per
            h00 = 2 * t ** 3 - 3 * t ** 2 + 1
            h10 = t ** 3 - 2 * t ** 2 + t
            h01 = -2 * t ** 3 + 3 * t ** 2
            h11 = t ** 3 - t ** 2
            q = p1 * h00 + m1 * h10 + p2 * h01 + m2 * h11
            out.append((q.x, q.y))
    return out


def transform(ob, loc_mm=(0, 0, 0), rot_deg=(0, 0, 0)):
    ob.location = Vector(loc_mm) * MM
    ob.rotation_euler = [math.radians(a) for a in rot_deg]


def bake_transform(ob):
    ob.data.transform(ob.matrix_basis)
    ob.matrix_basis = Matrix.Identity(4)


def stats(objs):
    tris = 0
    for o in objs:
        if o.type != 'MESH':
            continue
        for p in o.data.polygons:
            tris += len(p.vertices) - 2
    return tris

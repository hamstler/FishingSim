"""Lure families: each builder turns a spec (JSON) into an Assembly of pivot nodes with meshes, points and joints.

Root node "Lure" (origin = the tow point: where the line, snap or split ring pulls; +Z forward, +Y up). Under it
"Model" holds the parts in the body's own coordinates. Moving parts are their own nodes on their pivots:
  BladeSpin (spins about local Z = the shaft), Blade (flare hinge about local X)
  Ring*/Treble* (ball joints: hang from the parent's hang point, rest pose from spec pose.hook_trail_deg)
  Seg1, Seg2 (jointed swimbait: yaw about local Y at the link)
  soft tails: bones in the manifest (Blender skins them; the GLB carries the armature)
Points ("pt_*" empty nodes): LineTie, HookPoint*, CentreOfBody, EyeL/R, BladeHole...
"""
import math

import numpy as np

from cad.lure_mesh import TESS, Mesh, merge, tube, sweep, arc_points, rot, basis_from, circle2d
from cad import lure_hardware as hw
from cad import lure_bodies as lb

DENSITY = {  # g/cm3 (= mg/mm3), for the mass check against the game's WeightG
    "brass": 8.5, "steel": 7.85, "lead": 11.34, "abs": 1.05, "plastisol": 1.0, "polycarbonate": 1.2,
    "epoxy": 1.15, "tungsten": 19.0,
}
MAT_DENSITY = {
    "hook_black_nickel": "steel", "hook_bronze": "steel", "hook_red": "steel", "steel_ring": "steel",
    "steel_wire": "steel", "brass_polished": "brass", "brass_swivel": "brass", "nickel_polished": "brass",
    "spoon_paint": "brass", "spoon_metal": "brass", "blade_face": "brass", "blade_back": "brass",
    "lip_clear": "polycarbonate", "soft_plastic": "plastisol", "lead_paint": "lead", "lead_eye": "lead",
    "bead_red": "abs", "eye_iris": "epoxy", "eye_pupil": "epoxy", "eye_dome": "epoxy",
    "leader_coated": "steel", "crimp_black": "brass",
}


class Assembly:
    def __init__(self, spec):
        self.spec = spec
        self.nodes = []
        self.points = {}
        self.joints = []
        self.bones = []
        self.notes = []
        self.mass_parts = []
        self.frame = None       # the node whose frame body coordinates are given in (add_body)

    def node(self, name, parent=None, t=(0, 0, 0), R=None, meshes=(), extras=None):
        nd = {"name": name, "parent": parent, "t": np.asarray(t, float), "R": np.eye(3) if R is None else np.asarray(R),
              "meshes": [m for m in meshes if m is not None], "extras": extras or {}}
        self.nodes.append(nd)
        return len(self.nodes) - 1

    def world(self, i):
        R, t = np.eye(3), np.zeros(3)
        chain = []
        while i is not None:
            chain.append(i)
            i = self.nodes[i]["parent"]
        for j in reversed(chain):
            nd = self.nodes[j]
            t = t + R @ nd["t"]
            R = R @ nd["R"]
        return R, t

    def local(self, parent, R_w, p_w):
        Rp, tp = self.world(parent)
        return Rp.T @ R_w, Rp.T @ (np.asarray(p_w, float) - tp)

    def add_world(self, name, parent, R_w, p_w, meshes=(), extras=None):
        R, t = self.local(parent, R_w, p_w)
        return self.node(name, parent, t, R, meshes, extras)

    def add_body(self, name, parent, R_b, p_b, meshes=(), extras=None):
        """Like add_world, with the pose given in the body frame (self.frame: the Model node, offset by -tow)."""
        Rm, tm = self.world(self.frame)
        return self.add_world(name, parent, Rm @ np.asarray(R_b, float), tm + Rm @ np.asarray(p_b, float), meshes,
                              extras)

    def attach_body_mesh(self, node, mesh):
        """Adds a mesh given in the body frame to a node (converted into the node's frame)."""
        Rn, tn = self.world(node)
        Rm, tm = self.world(self.frame)
        m = mesh.copy()
        m.V = (tm + mesh.V @ Rm.T - tn) @ Rn
        self.nodes[node]["meshes"].append(m)

    def point(self, name, parent, p_local, extras=None):
        i = self.node("pt_" + name, parent, p_local, None, (), extras)
        self.points[name] = i
        return i

    def chain(self, parent, hang_local, normal_local, down_world, parts, label):
        """Hangs parts one under another from the parent's hang point (in the parent's frame), each a ball joint."""
        idx = []
        Rp, tp = self.world(parent)
        hang_w = tp + Rp @ np.asarray(hang_local, float)
        n_w = Rp @ np.asarray(normal_local, float)
        cur = parent
        for k, part in enumerate(parts):
            R_w, p_w = hw.hang_frame(np.eye(3), hang_w, np.zeros(3), n_w, down_world)
            name = "%s%s" % (part.name, label if k == len(parts) - 1 or part.name != parts[-1].name else label)
            name = "%s_%s" % (label, part.name)
            i = self.add_world(name, cur, R_w, p_w, part.meshes,
                               {"joint": "ball", "pivot": "origin", "hang_dir_rest": list(map(float, down_world)),
                                **{"part_" + k2: v for k2, v in part.info.items()}})
            self.joints.append({"node": name, "type": "ball", "parent": self.nodes[cur]["name"]})
            idx.append(i)
            if part.hang_point is not None:
                hang_w = p_w + R_w @ part.hang_point
                n_w = R_w @ np.array([1.0, 0, 0])
            cur = i
        return idx

    def triangles(self):
        return sum(m.tris for nd in self.nodes for m in nd["meshes"])

    def mass(self, hollow_mats=()):
        """Mass from closed volumes x density (g). A node's meshes of one density are summed together first (a
        blank's painted face and bare back are open halves of one closed solid); materials in hollow_mats are left
        out (hollow moulded bodies)."""
        tot = 0.0
        rows = {}
        for nd in self.nodes:
            groups = {}
            for m in nd["meshes"]:
                if m.mat in hollow_mats or m.mat not in MAT_DENSITY:
                    continue
                groups.setdefault(MAT_DENSITY[m.mat], []).append(m)
            for dens, ms in groups.items():
                v = abs(merge(ms).volume()) if len(ms) > 1 else abs(ms[0].volume())
                g = v * DENSITY[dens] / 1000.0
                key = ms[0].mat if len(ms) == 1 else "+".join(sorted({m.mat for m in ms}))
                rows[key] = rows.get(key, 0.0) + g
                tot += g
        return tot, rows


def down_vec(trail_deg, back=(0, 0, -1), down=(0, -1, 0)):
    a = math.radians(trail_deg)
    v = math.cos(a) * np.asarray(down, float) + math.sin(a) * np.asarray(back, float)
    return v / np.linalg.norm(v)


def pose(spec):
    return spec.get("pose", {})


# ------------------------------------------------------------------ eyes (3D stick-on eyes under an epoxy dome)

def eye_parts(diameter, pupil=0.46, dome=0.34):
    """An eye in its own frame (normal +Z): holographic iris disc, black pupil, clear dome over both."""
    r = diameter / 2
    iris = tube(np.array([[0, 0, 0.0], [0, 0, 0.06]]), r, 64, caps=("flat", "flat"))
    iris.mat = "eye_iris"
    pup = tube(np.array([[0, 0, 0.06], [0, 0, 0.09]]), r * pupil, 48, caps=("flat", "flat"))
    pup.mat = "eye_pupil"
    # dome: a spherical cap of height dome*r over the disc
    h = dome * r
    Rs = (r * r + h * h) / (2 * h)
    prof = []
    for k in range(25):
        a = math.asin(r / Rs) * (1 - k / 24)
        prof.append((Rs * math.sin(a), 0.05 + Rs * math.cos(a) - (Rs - h)))
    prof = [(r, 0.0)] + prof
    G = np.array([[[p[0] * math.cos(t), p[0] * math.sin(t), p[1]] for t in np.linspace(0, 2 * math.pi, 64,
                                                                                         endpoint=False)]
                  for p in prof])
    from cad.lure_mesh import grid
    dm = grid(G[::-1], True, True, False)
    base = tube(np.array([[0, 0, -0.001], [0, 0, 0.0]]), r, 64, caps=("flat", None))
    dome_m = merge([dm], "eye_dome", "Dome")
    if dome_m.volume() < 0:
        dome_m.F = dome_m.F[:, ::-1]
    return [iris, pup, dome_m]


def place_eyes(asm, parent, body, t, h, diameter, sink=0.2):
    for side, sgn in (("L", 1.0), ("R", -1.0)):
        phi = body.phi_at_height(t, h)
        if sgn < 0:
            phi = 2 * math.pi - phi
        p = body.point(t, phi)
        n = body.normal(t, phi)
        R = basis_from(np.cross(n, np.array([0, 0, 1.0])) if abs(n[2]) < 0.95 else np.array([0, 1.0, 0]), (0, 0, 1))
        # frame with +Z = n
        z = n
        x = np.array([0, 0, 1.0]) - z * z[2]
        x /= np.linalg.norm(x)
        y = np.cross(z, x)
        R = np.stack([x, y, z], 1)
        meshes = eye_parts(diameter)
        asm.add_body("Eye" + side, parent, R, p - n * sink, meshes)
        asm.point("Eye" + side, parent, p)


# ------------------------------------------------------------------ wobblers (minnow, popper, crank, ...)

def hard_body_from(spec):
    b = spec["body"]
    body = lb.HardBody(b["length"], b["stations"], b.get("nose_round", 0.06), b.get("tail_round", 0.02),
                       cup=b.get("cup"))
    body.gill = b.get("gill")
    return body


def boss(body, t, phi, wire_d, name="Boss"):
    """The moulded boss round a wire eye where it leaves the body: a low rounded collar, sunk into the surface,
    painted like the body there (UV = the body's at that point)."""
    p = body.point(t, phi)
    n = body.normal(t, phi)
    r0, r1, h = wire_d * 0.55, wire_d * 1.9, 0.38
    # from the hole's wall (going down into the body) over a rounded top out to the foot, which sinks in
    prof = [(r0, -0.6), (r0, h * 0.7)]
    for a in np.linspace(0.0, math.pi / 2, 9):
        prof.append((r0 + 0.25 * (r1 - r0) + 0.75 * (r1 - r0) * math.sin(a), h * math.cos(a)))
    prof.append((r1 + 0.15, -0.6))
    m = lb.revolve_mesh(prof, 40, "body_paint", name, closed_ends=False)
    z = n
    x = np.cross(np.array([0, 0, 1.0]), z) if abs(z[2]) < 0.9 else np.array([1.0, 0, 0])
    x /= np.linalg.norm(x)
    y = np.cross(z, x)
    M = np.eye(4)
    M[:3, :3] = np.stack([x, y, z], 1)
    M[:3, 3] = p - n * 0.1
    m = m.transformed(M)
    m.mat, m.name = "body_paint", name
    m.UV = np.tile([[t, phi / (2 * math.pi)]], (len(m.V), 1))
    return m


def lip_mesh(lip):
    """A clear polycarbonate lip (B-rep blank) in its plate frame: root at y = +insert, protruding to -length."""
    L, W0, W1, ins, th = lip["length"], lip["root_width"], lip["width"], lip["insert"], lip["thickness"]
    tip_r = lip.get("tip_round", 0.5) * W1 / 2
    pts = []
    n = 40
    for i in range(n + 1):               # right side from the root down
        y = ins - (ins + L - tip_r) * i / n
        u = max(0.0, (-y) / max(L - tip_r, 1e-6))
        w = W0 / 2 + (W1 - W0) / 2 * math.sin(min(u, 1.0) * math.pi / 2) ** 1.2 if y < 0 else W0 / 2
        pts.append((w, y))
    yc = -(L - tip_r)
    for i in range(1, 40):
        a = -math.pi / 2 * (i / 40) * 2
        # elliptical tip from the right edge round to the left edge
        ang = math.pi * i / 40
        pts.append((W1 / 2 * math.cos(ang), yc - tip_r * math.sin(ang)))
    for i in range(n, -1, -1):
        x, y = pts[i]
        pts.append((-x, y))
    # drop the duplicate last point
    pts = pts[:-1]
    m, solid = lb.blank(pts, th, (), edge_r=th * 0.42)
    m.V[:, 2] -= th / 2
    m.mat = "lip_clear"
    m.name = "Lip"
    return m


def lip_pose(body, lip, raise_default):
    """The lip's plate frame (columns: across, into the body, plate normal) and root point, in the body frame."""
    if not lip:
        return None
    a = math.radians(lip["angle_deg"])
    dvec = np.array([0, -math.sin(a), math.cos(a)])
    R = np.stack([np.array([1.0, 0, 0]), -dvec, np.cross([1.0, 0, 0], -dvec)], 1)
    root_p = body.point(lip["t"], math.pi) + np.array([0, lip.get("raise", raise_default), 0])
    return R, root_p


def lip_slot(body, lip, R, root_p):
    """The lip's moulded pocket in the chin: a rounded slot ~0.2 mm wider and ~0.35 mm thicker than the plate's root,
    0.7 mm deep at its mouth (the plate goes on inside the body; S: a pocket for a glued-in lip). The mesh rows are
    ~0.3 mm apart, so the slot's walls are soft (0.28 mm): sharper walls tore the surface into a saw edge."""
    if lip.get("pocket", True) is False:
        return
    body.add_slot(root_p, R[:, 0], R[:, 2], R[:, 1], lip["root_width"] / 2 + 0.2, lip["thickness"] / 2 + 0.18,
                  lip.get("pocket_depth", 0.7), reach=lip["insert"] + 2.5, soft=0.28)


def wobbler(spec):
    asm = Assembly(spec)
    body = hard_body_from(spec)
    L = body.L
    e = spec["eye"]
    phi_eye = body.phi_at_height(e["t"], e["h"])
    for sgn in (1, -1):
        body.add_dimple(e["t"], phi_eye if sgn > 0 else 2 * math.pi - phi_eye, e["diameter"] * 0.62,
                        e.get("dimple", 0.22))
    root = asm.node("Lure")
    tie = spec["line_tie"]
    lip_frame = lip_pose(body, spec.get("lip"), 1.2)
    if tie["at"] == "lip":
        # deep divers: the line tie is a wire eye moulded into the lip's upper face, s mm out from the chin (the
        # tow point moves forwards and down, which tips the nose down and sends it deep)
        R_l, root_l = lip_frame
        th = spec["lip"]["thickness"]
        tie_p = root_l - R_l[:, 1] * tie["s"] + R_l[:, 2] * (th * 0.5)
        tie_n = R_l[:, 2].copy()
    elif tie["at"] == "back":
        # lipless vibrators: the eye stands on the back behind the head (the body hangs head down from it)
        tie_p = body.point(tie["t"], 0.0)
        tie_n = body.normal(tie["t"], 0.0) * 0.8 + np.array([0, 0, 1.0]) * tie.get("lean", 0.2)
        tie_n /= np.linalg.norm(tie_n)
    elif tie["at"] == "nose":
        tie_p = body.point(tie.get("t", 0.012), math.pi * tie.get("phi", 1.0))
        tie_n = body.normal(tie.get("t", 0.012), math.pi * tie.get("phi", 1.0))
        tie_n = tie_n * 0.4 + np.array([0, 0, 1.0]) * 0.6
        tie_n /= np.linalg.norm(tie_n)
    elif tie["at"] == "cup":
        d = spec["body"]["cup"]["depth"] * L
        tie_p = np.array([0, tie.get("y", -2.0), -d * (1 - (abs(tie.get("y", -2.0)) / (body.sizes(np.array([0.0]))[0][0])) ** 2)])
        tie_n = np.array([0, 0, 1.0])
    else:
        raise ValueError(tie["at"])
    eye_part = hw.wire_eye(tie["inner_d"], tie["wire_d"], stem=tie.get("stem", 3.0), name="LineTieEye")
    # the tie eye: stem (local +Y) into the body = -tie_n, loop plane vertical (normal X)
    R_tie = basis_from(-tie_n, (1, 0, 0))
    tow_w = tie_p + R_tie @ eye_part.hang_point
    model = asm.node("Model", root, -tow_w)
    asm.frame = model
    if lip_frame:
        lip_slot(body, spec["lip"], *lip_frame)
    nb = asm.node("Body", model, (0, 0, 0), None, [body.mesh(spec.get("mesh", {}).get("nu", 260),
                                                             spec.get("mesh", {}).get("nv", 120))])
    asm.mass_parts.append(("body", "hollow ABS: not counted"))
    ti = asm.add_body("LineTie", model, R_tie, tie_p, eye_part.meshes, {"joint": "fixed"})
    if tie["at"] == "nose":
        asm.attach_body_mesh(nb, boss(body, tie.get("t", 0.012), math.pi * tie.get("phi", 1.0), tie["wire_d"],
                                      "BossTie"))
    elif tie["at"] == "back":
        asm.attach_body_mesh(nb, boss(body, tie["t"], 0.0, tie["wire_d"], "BossTie"))
    asm.point("LineTie", ti, eye_part.hang_point)
    place_eyes(asm, model, body, e["t"], e["h"], e["diameter"], sink=e.get("sink", 0.18))
    # lip
    if lip_frame:
        asm.add_body("Lip", model, lip_frame[0], lip_frame[1], [lip_mesh(spec["lip"])])
    # hook hangers and chains
    trail = pose(spec).get("hook_trail_deg", 10.0)
    for k, h in enumerate(spec["hooks"], 1):
        ep = hw.wire_eye(h["eye_inner_d"], h["eye_wire_d"], stem=h.get("stem", 3.0), name="Hanger%d" % k)
        if h["at"] == "belly":
            p = body.point(h["t"], math.pi)
            R = np.eye(3)
        else:  # tail
            p = body.point(0.999, 0.0)
            p = np.array([0, 0.5 * (body.sizes(np.array([1.0]))[0][0] + body.sizes(np.array([1.0]))[1][0]),
                          body.nose_z - L])
            R = np.stack([[1.0, 0, 0], [0, 0, 1.0], [0, -1.0, 0]], 1)
        hi = asm.add_body("Hanger%d" % k, model, R, p, ep.meshes, {"joint": "fixed"})
        if h["at"] == "belly":
            asm.attach_body_mesh(nb, boss(body, h["t"], math.pi, h["eye_wire_d"], "Boss%d" % k))
        parts = []
        if h.get("ring"):
            parts.append(hw.split_ring(h["ring"]))
        tp = hw.treble(h["treble"], h.get("mat", "hook_black_nickel"), phase_deg=h.get("phase", 0.0))
        parts.append(tp)
        dv = down_vec(trail if h["at"] == "belly" else pose(spec).get("tail_trail_deg", trail))
        idx = asm.chain(hi, ep.hang_point, (1, 0, 0), dv, parts, "Hook%d" % k)
        asm.point("Hook%d" % k, idx[-1], (0, 0, 0))
    # a split ring on the line tie (pulled forwards)
    if tie.get("ring"):
        asm.chain(ti, eye_part.hang_point, (1, 0, 0), np.array([0, 0, 1.0]), [hw.split_ring(tie["ring"])], "Line")
    c = body.point(0.42, math.pi / 2)
    asm.point("CentreOfBody", model, (0, 0.5 * (body.point(0.42, 0)[1] + body.point(0.42, math.pi)[1]), c[2]))
    asm.notes.append("wobbler body length %.1f mm, max height %.1f mm, max width %.1f mm" % (
        L, max(body.sizes(np.linspace(0, 1, 200))[0] - body.sizes(np.linspace(0, 1, 200))[1]),
        2 * max(body.sizes(np.linspace(0, 1, 200))[2])))
    return asm


# ------------------------------------------------------------------ jointed swimbait

def swimbait(spec):
    asm = Assembly(spec)
    body = hard_body_from(spec)
    L = body.L
    e = spec["eye"]
    phi_eye = body.phi_at_height(e["t"], e["h"])
    for sgn in (1, -1):
        body.add_dimple(e["t"], phi_eye if sgn > 0 else 2 * math.pi - phi_eye, e["diameter"] * 0.62,
                        e.get("dimple", 0.25))
    root = asm.node("Lure")
    tie = spec["line_tie"]
    tie_p = body.point(tie.get("t", 0.012), math.pi * tie.get("phi", 1.0))
    tie_n = body.normal(tie.get("t", 0.012), math.pi * tie.get("phi", 1.0)) * 0.4 + np.array([0, 0, 0.6])
    tie_n /= np.linalg.norm(tie_n)
    eye_part = hw.wire_eye(tie["inner_d"], tie["wire_d"], stem=3.5, name="LineTieEye")
    R_tie = basis_from(-tie_n, (1, 0, 0))
    tow_w = tie_p + R_tie @ eye_part.hang_point
    model = asm.node("Model", root, -tow_w)
    asm.frame = model
    segs = spec["segments"]
    g = spec.get("joint_gap", 2.0)                       # mm, radial gap between the faces
    kR = spec.get("joint_radius", 1.15)                  # face radius as a share of the local half width
    edge_r = spec.get("joint_edge_r", 0.7)
    parent = model
    seg_nodes = []
    link = spec.get("link", {"inner_d": 1.3, "wire_d": 0.7})
    # ball-and-socket joints: the rear segment's nose is a vertical cylinder of radius R about the hinge axis, the
    # front segment's socket one of R + g about the same axis, so the gap stays g whichever way the joint yaws
    lip_frame = lip_pose(body, spec.get("lip"), 1.5)
    if lip_frame:
        lip_slot(body, spec["lip"], *lip_frame)
    joints = []
    for k in range(1, len(segs)):
        tj = segs[k][0]
        zj = body.nose_z - tj * L
        top, bot, hwj, _ = body.sizes(np.array([tj]))
        R = kR * hwj[0]
        zh = zj - g / 2 - R
        joints.append({"zh": zh, "R": R, "yc": 0.5 * (top[0] + bot[0]), "zj": zj})
    for k, (t0, t1) in enumerate(segs):
        cut0 = None
        if k:
            # the link's pocket: a horizontal slot in the rear segment's nose where the front eye's stem swings
            # (+-limit about the hinge axis), down to just past the eye on the axis
            jt = joints[k - 1]
            lim = math.radians(spec.get("joint_limit_deg", 32))
            ri_l = link["inner_d"] / 2 + link["wire_d"] / 2
            cut0 = dict(zh=jt["zh"], R=jt["R"],
                        slot=dict(h=link["wire_d"] + spec.get("link_slot_clearance", 0.9),
                                  xw=(jt["R"] + g) * math.sin(lim) + link["wire_d"],
                                  depth=jt["R"] - ri_l * 1.2, soft=0.2))
        cut1 = dict(zh=joints[k]["zh"], R=joints[k]["R"] + g) if k < len(segs) - 1 else None
        m = body.segment_mesh(t0, t1, cut0, cut1, 220, 120, edge_r=edge_r, name="Seg%d" % k)
        if k == 0:
            ni = asm.node("Seg0", parent, (0, 0, 0), None, [m])
        else:
            jt = joints[k - 1]
            pj = np.array([0, jt["yc"], jt["zh"]])        # the hinge axis (vertical, through the faces' centre)
            ni = asm.add_body("Seg%d" % k, seg_nodes[-1], np.eye(3), pj, [m.moved(-pj)],
                              {"joint": "hinge", "axis": [0, 1, 0], "limit_deg": spec.get("joint_limit_deg", 32),
                               "face_radius_mm": round(jt["R"], 3), "gap_mm": g})
            asm.joints.append({"node": "Seg%d" % k, "type": "hinge", "axis": [0, 1, 0],
                               "parent": "Seg%d" % (k - 1)})
            asm.point("Hinge%d" % k, ni, (0, 0, 0))
            # interlocked wire eyes on the hinge axis inside the rear segment's nose: the rear one stands (normal X)
            # round the axis, the front one lies flat (normal Y) through it and runs forwards across the gap into
            # the front segment (only the wire crossing the gap shows, as on the real joints)
            ri = link["inner_d"] / 2 + link["wire_d"] / 2
            front = arc_points((0, 0, ri * 0.55), (0, 0, -1), (1, 0, 0), ri, 0, 2 * math.pi, 48)
            rear = arc_points((0, 0, 0.0), (0, 0, 1), (0, 1, 0), ri, 0, 2 * math.pi, 48)
            stem_f = np.array([[0, 0, jt["R"] + g + 4.0], [0, 0, ri * 1.55]])
            stem_r = np.array([[0, 0, -ri], [0, 0, -ri - 5.0]])
            Rf, tf = asm.world(seg_nodes[-1])
            Rm, tm = asm.world(model)
            pj_front_local = Rf.T @ (tm + Rm @ pj - tf)
            mf = merge([tube(front, link["wire_d"] / 2, 10, caps=(None, None)),
                        tube(stem_f, link["wire_d"] / 2, 10, caps=("flat", "flat"))], "steel_wire", "LinkA")
            asm.node("LinkFront%d" % k, seg_nodes[-1], pj_front_local, None, [mf])
            mr = merge([tube(rear, link["wire_d"] / 2, 10, caps=(None, None)),
                        tube(stem_r, link["wire_d"] / 2, 10, caps=("flat", "flat"))], "steel_wire", "LinkB")
            asm.nodes[ni]["meshes"].append(mr)
        seg_nodes.append(ni)
    asm.add_body("LineTie", model, R_tie, tie_p, eye_part.meshes, {"joint": "fixed"})
    asm.attach_body_mesh(seg_nodes[0], boss(body, tie.get("t", 0.012), math.pi * tie.get("phi", 1.0), tie["wire_d"],
                                            "BossTie"))
    asm.point("LineTie", model, tow_w)
    if tie.get("ring"):
        asm.chain(len(asm.nodes) - 2, eye_part.hang_point, (1, 0, 0), np.array([0, 0, 1.0]),
                  [hw.split_ring(tie["ring"])], "Line")
    place_eyes(asm, seg_nodes[0], body, e["t"], e["h"], e["diameter"], sink=e.get("sink", 0.2))
    if lip_frame:
        asm.add_body("Lip", seg_nodes[0], lip_frame[0], lip_frame[1], [lip_mesh(spec["lip"])])
    trail = pose(spec).get("hook_trail_deg", 10.0)
    for k, h in enumerate(spec["hooks"], 1):
        si = seg_nodes[h["segment"]]
        p = body.point(h["t"], math.pi)
        ep = hw.wire_eye(h["eye_inner_d"], h["eye_wire_d"], stem=3.0, name="Hanger%d" % k)
        hi = asm.add_body("Hanger%d" % k, si, np.eye(3), p, ep.meshes, {"joint": "fixed"})
        asm.attach_body_mesh(si, boss(body, h["t"], math.pi, h["eye_wire_d"], "Boss%d" % k))
        parts = [hw.split_ring(h["ring"]), hw.treble(h["treble"], h.get("mat", "hook_black_nickel"),
                                                     phase_deg=h.get("phase", 0.0))]
        idx = asm.chain(hi, ep.hang_point, (1, 0, 0), down_vec(trail), parts, "Hook%d" % k)
        asm.point("Hook%d" % k, idx[-1], (0, 0, 0))
    # soft paddle tail on the last segment, skinned
    st = spec["soft_tail"]
    last = seg_nodes[-1]
    t_end = segs[-1][1]
    top, bot, hw_, _ = body.sizes(np.array([t_end - 0.02]))
    yc = 0.5 * (top[0] + bot[0])
    z0 = body.nose_z - (t_end - 0.03) * L
    tail_body = lb.SoftBody(st["length"], st["stations"], nose_round=0.0, tail_round=0.0)
    tail_body.nose_z = z0
    if LOD_REBUILD:
        # LOD2-3: rebuilt at a low resolution (a collapse of the skinned tail tore it into lumps)
        tnu, tnv, pnv, pnr = soft_lod_size(st["length"])
        tm = tail_body.mesh(tnu, tnv, mat="soft_tail", name="SoftTail")
    else:
        pnv, pnr = 72, 20
        tm = tail_body.mesh(120, 64, mat="soft_tail", name="SoftTail")
    tm.V[:, 1] += yc
    pd = st["paddle"]
    pc = np.array([0, yc + pd.get("dy", 0.0), z0 - st["length"] - pd["thick"] * 0.3])
    pm = lb.paddle(pc, pd["width"], pd["height"], pd["thick"], pd.get("tilt_deg", 0.0), nv=pnv, nr=pnr,
                   mat="soft_tail")
    Rl, tl = asm.world(last)
    Rm, tmw = asm.world(model)
    tail_mesh = merge([tm, pm], "soft_tail", "SoftTail")
    tail_mesh.V = (tmw + tail_mesh.V @ Rm.T - tl) @ Rl  # model frame -> the last segment's frame
    ti = asm.node("SoftTail", last, (0, 0, 0), None, [tail_mesh], {"skinned": True, "lod_rebuild": True,
                                                                    "lod_normal_from_master": True})
    zs = np.linspace(z0 + 2.0, pc[2] - pd["thick"] * 0.5, st.get("bones", 4) + 1)
    for b in range(len(zs) - 1):
        h0 = Rl.T @ (tmw + Rm @ np.array([0, yc, zs[b]]) - tl)
        h1 = Rl.T @ (tmw + Rm @ np.array([0, yc, zs[b + 1]]) - tl)
        asm.bones.append({"name": "Tail%d" % b, "parent": "Tail%d" % (b - 1) if b else None, "node": "SoftTail",
                          "head": h0.tolist(), "tail": h1.tolist()})
    asm.point("CentreOfBody", model, body.point(0.4, math.pi / 2) * np.array([0, 1, 1]))
    return asm


# ------------------------------------------------------------------ spoons

# game LOD2-3 (LURE_TESS <= 0.1): plates and turned heads are rebuilt at a low resolution instead of collapsed
# (a collapse tore a blade's outline and left flat facets in its mirror); efactory/lure_game.py re-bakes them
LOD_REBUILD = TESS <= 0.1


def plate_lod_size():
    """Points round the outline and rings (the edge strip included) of a game-LOD plate (lb.blank_lod) at this tessellation."""
    return max(16, int(round(115 * TESS ** 0.5))), max(3, int(round(14 * TESS ** 0.5)))


def soft_lod_size(length):
    """Rows along and points round a game-LOD soft body of this length (mm) at this tessellation (ripper 88 mm:
    36 x 14 at LOD2, 14 x 8 at LOD3), and the paddle's points round and rows through."""
    nv = max(8, int(round(170 * TESS)))
    nu = max(6, int(round(5600 * TESS * TESS * length / 88.0)))
    # paddle: at least three rows through the thickness (two cones met at a sharp rim the master rounds, and the
    # normal map baked from the master leaned dark round it)
    return nu, nv, max(8, int(round(170 * TESS))), max(3, int(round(50 * TESS)))


def turned_lod(prof, segments):
    """A turned part's profile and sides at this tessellation (LOD2-3): the profile by arc length, fewer sides."""
    if not LOD_REBUILD:
        return prof, segments
    n = max(5, int(round(110 * TESS)))
    return lb.resample_profile(prof, min(n, len(prof))), max(8, int(round(segments * TESS ** 0.75)))


def spoon(spec):
    asm = Assembly(spec)
    s = spec["plate"]
    Lp, W = s["length"], s["width"]
    outline = lb.outline_spoon(Lp, W, s["outline"])
    # thickness from the game's weight (brass/steel), unless given
    area = abs(0.5 * np.sum(outline[:, 0] * np.roll(outline[:, 1], -1) - np.roll(outline[:, 0], -1) * outline[:, 1]))
    hole_d = s["hole_d"]
    holes = [(0, -s["hole_front"], hole_d), (0, -(Lp - s["hole_rear"]), hole_d)]
    if s.get("thickness"):
        th = s["thickness"]
        th_status = "given"
    else:
        hw_g = spec.get("hardware_mass_g", 0.5)
        v = (spec["weight_g"] - hw_g) * 1000.0 / DENSITY[s["metal"]]
        th = v / (area - len(holes) * math.pi * hole_d ** 2 / 4)
        th_status = "P: from weight %.1f g, %s %.2f g/cm3, outline area %.0f mm2" % (spec["weight_g"], s["metal"],
                                                                                      DENSITY[s["metal"]], area)
    if LOD_REBUILD:
        m = lb.blank_lod(outline, th, *plate_lod_size())
    else:
        m, solid = lb.blank(outline, th, holes, edge_r=th * s.get("edge_round", 0.3))
    m = lb.planar_uv(m, Lp, W)
    Rc, Rl = s["cross_radius"], s["long_radius"]
    ymid = -Lp * s.get("deepest", 0.55)
    twist = math.radians(s.get("twist_deg", 0.0))

    def dish(x, y):
        h = x * x / (2 * Rc) + (y - ymid) ** 2 / (2 * Rl)
        return h + np.tan(twist) * x * (y - ymid) / Lp
    h0 = dish(np.array([0.0]), np.array([ymid]))[0]
    paint_side = s.get("paint", "convex")
    # the convex side of a bowl opening to +Z is the bottom face (z = 0)
    face_top, rest = lb.split_faces(m, th, "spoon_paint", "spoon_metal")
    if paint_side == "convex":
        # paint the bottom instead: classify by the other face
        c = m.V[m.F].mean(axis=1)
        fn = np.cross(m.V[m.F[:, 1]] - m.V[m.F[:, 0]], m.V[m.F[:, 2]] - m.V[m.F[:, 0]])
        fn /= np.maximum(np.linalg.norm(fn, axis=1), 1e-12)[:, None]
        bot = (fn[:, 2] < -0.9) & (c[:, 2] < th * 0.25)
        face_top = Mesh(m.V, m.F[bot], m.UV, "spoon_paint", "face")
        rest = Mesh(m.V, m.F[~bot], m.UV, "spoon_metal", "back")
    pressed = lb.press(Mesh(m.V, m.F, m.UV), dish, th)
    face_top.V = pressed.V
    rest.V = pressed.V
    if s.get("hammered"):
        pass
    # plate frame -> lure frame: local Y (front) -> +Z, local Z (concave side) -> -Y (painted convex side up)
    Rpl = np.stack([[1.0, 0, 0], [0, 0, 1.0], [0, -1.0, 0]], 1)
    front_hole = np.array([0, -s["hole_front"], dish(np.array([0.0]), np.array([-s["hole_front"]]))[0]])
    root = asm.node("Lure")
    # the tow point: the front ring's far end; build the model with the front hole at the origin first
    model = asm.node("Model", root, (0, 0, 0))
    plate = asm.add_world("Plate", model, Rpl, -Rpl @ front_hole, [face_top, rest],
                          {"wobble_axis": [0, 0, 1], "thickness_mm": th, "thickness_status": th_status,
                           "lod_rebuild": True})
    trail = pose(spec).get("hook_trail_deg", 75.0)
    # hole frames: a ring passes through a hole with its plane containing the plate normal (plate "plane" normal Y)
    rings = []
    for name, (hx, hy, hd), down in (("Line", holes[0], np.array([0, 0, 1.0])), ("Hook1", holes[1], down_vec(trail))):
        edge_dir = 1.0 if name == "Line" else -1.0          # the hole's inner edge towards the plate's end
        hp = np.array([hx, hy + edge_dir * hd / 2, dish(np.array([hx]), np.array([hy]))[0]])
        parts = [hw.split_ring(spec["rings"][name])]
        if name == "Hook1":
            parts.append(hw.treble(spec["hook"]["treble"], spec["hook"].get("mat", "hook_black_nickel"),
                                   phase_deg=spec["hook"].get("phase", 0.0)))
        idx = asm.chain(plate, hp, (0, 0, 1.0), down, parts, name)
        rings.append(idx)
    # tow point = the far end of the line ring
    Rr, tr = asm.world(rings[0][0])
    ring = hw.split_ring(spec["rings"]["Line"])
    tow = tr + Rr @ ring.hang_point
    asm.nodes[model]["t"] = -tow
    asm.point("LineTie", model, tow)
    asm.point("Hook1", rings[1][-1], (0, 0, 0))
    asm.notes.append("plate %.1f x %.1f mm, thickness %.2f mm (%s), dish depth %.2f mm" % (
        Lp, W, th, th_status, float(max(dish(outline[:, 0], outline[:, 1])) - h0)))
    return asm


# ------------------------------------------------------------------ spinners

def spinner(spec):
    asm = Assembly(spec)
    sh = spec["shaft"]
    wd = sh["wire_d"]
    root = asm.node("Lure")
    shaft_m, far_f, far_r = hw.spinner_shaft(sh["length"], wd, sh["front_eye_id"], sh["rear_eye_id"],
                                             sh.get("wraps", 2.5))
    model = asm.node("Model", root, -far_f)
    asm.node("Shaft", model, (0, 0, 0), None, [shaft_m])
    asm.point("LineTie", model, far_f)
    # parts threaded on the shaft (z from the front loop's wraps backwards)
    z = -sh.get("front_wrap_len", 2.0 * wd * 1.2 + 0.6)
    cl = spec["clevis"]
    blade = spec["blade"]
    z -= cl["span"] / 2 + 0.25
    zc = z
    spin = asm.node("BladeSpin", model, (0, 0, zc), None, [],
                    {"joint": "spin", "axis": [0, 0, 1], "note": "rotates about the shaft while retrieved"})
    asm.joints.append({"node": "BladeSpin", "type": "spin", "axis": [0, 0, 1], "parent": "Model"})
    cm, hole_at = hw.clevis(wd, cl["width"], cl["thick"], cl["reach"], cl["span"])
    asm.node("Clevis", spin, (0, 0, 0), None, [cm])
    # blade: B-rep blank pressed into a cup, convex face out, hanging back at the flare angle
    Lb, Wb, th = blade["length"], blade["width"], blade["thickness"]
    out = lb.outline_spoon(Lb, Wb, blade["outline"])
    if LOD_REBUILD:
        bm = lb.blank_lod(out, th, *plate_lod_size())
    else:
        bm, _ = lb.blank(out, th, [(0, -blade["hole_from_front"], blade["hole_d"])], edge_r=th * 0.3)
    bm = lb.planar_uv(bm, Lb, Wb)
    Rc = blade["cup_radius"]
    ym = -Lb * blade.get("deepest", 0.5)
    rib = blade.get("rib", 0.0)

    def dish(x, y):
        return (x * x + (y - ym) ** 2 * 0.55) / (2 * Rc) - rib * np.exp(-(x / (0.12 * Wb)) ** 2)
    face, back = lb.split_faces(bm, th, "blade_back", "blade_face")      # top = concave (inner) side
    pressed = lb.press(Mesh(bm.V, bm.F, bm.UV), dish, th)
    face.V = pressed.V
    back.V = pressed.V
    hole = np.array([0, -blade["hole_from_front"], dish(np.array([0.0]), np.array([-blade["hole_from_front"]]))[0]])
    f = math.radians(pose(spec).get("blade_flare_deg", 28.0))
    sdir = np.array([0, math.sin(f), -math.cos(f)])          # local -Y (the blade's length) -> back and out
    nin = np.array([0, -math.cos(f), -math.sin(f)])          # local +Z (the concave side) -> towards the shaft
    Rb = np.stack([np.cross(-sdir, nin), -sdir, nin], 1)
    hinge = hole_at + np.array([0, 0.25, 0])
    bnode = asm.node("Blade", spin, hinge, Rb, [face.moved(-hole), back.moved(-hole)],
                     {"joint": "hinge", "axis": [1, 0, 0], "flare_rest_deg": math.degrees(f), "lod_rebuild": True})
    asm.joints.append({"node": "Blade", "type": "hinge", "axis": [1, 0, 0], "parent": "BladeSpin"})
    asm.point("BladeHole", bnode, (0, 0, 0))
    z -= cl["span"] / 2 + 0.2
    # beads and the body (turned brass), threaded on the shaft
    for part in spec["stack"]:
        if part["kind"] == "bead":
            d = part["d"]
            prof = [(0.0001 if False else wd / 2 + 0.05, 0)]
            prof = lb.smooth_profile([(wd / 2 + 0.06, z), (d * 0.36, z - d * 0.06), (d / 2, z - d / 2),
                                      (d * 0.36, z - d * 0.94), (wd / 2 + 0.06, z - d)], 16)
            prof, nseg = turned_lod(prof, 64)
            m = lb.revolve_mesh(prof, nseg, part.get("mat", "brass_polished"), "Bead")
            m = _close_tube(m, prof, wd / 2 + 0.06, part.get("mat", "brass_polished"))
            asm.node("Bead%.0f" % -z, model, (0, 0, 0), None, [m])
            z -= d + part.get("gap", 0.15)
        elif part["kind"] == "body":
            Lbd = part["length"]
            pts = [(r, z - u * Lbd) for (r, u) in part["profile"]]
            prof = lb.smooth_profile(pts, 14)
            prof = [(max(r, wd / 2 + 0.06), zz) for r, zz in prof]
            prof, nseg = turned_lod(prof, 96)
            m = lb.revolve_mesh(prof, nseg, part.get("mat", "brass_polished"), "Body")
            m = _close_tube(m, prof, wd / 2 + 0.06, part.get("mat", "brass_polished"))
            # turned decoration grooves (not on LOD2-3: under a pixel there, and the coarse rows alias them)
            for g in ([] if LOD_REBUILD else part.get("grooves", [])):
                zg = z - g * Lbd
                rr = np.hypot(m.V[:, 0], m.V[:, 1])
                w = np.exp(-((m.V[:, 2] - zg) / 0.22) ** 2) * (rr > wd / 2 + 0.2)
                k = 1 - 0.18 * w / np.maximum(rr, 1e-6)
                m.V[:, 0] *= k
                m.V[:, 1] *= k
            asm.node("Body", model, (0, 0, 0), None, [m])
            z -= Lbd + part.get("gap", 0.15)
    # the treble on the rear loop (hangs along the shaft)
    trail = pose(spec).get("hook_trail_deg", 90.0)
    rear = asm.node("RearLoop", model, far_r, np.stack([[1.0, 0, 0], [0, 0, 1.0], [0, -1.0, 0]], 1), [])
    # the rear loop lies in the YZ plane: its frame here has local -Y = -Z (back), hole normal = local X
    parts = [hw.treble(spec["hook"]["treble"], spec["hook"].get("mat", "hook_black_nickel"),
                       phase_deg=spec["hook"].get("phase", 0.0))]
    idx = asm.chain(rear, (0, 0, 0), (1, 0, 0), down_vec(trail), parts, "Hook1")
    asm.point("Hook1", idx[-1], (0, 0, 0))
    asm.notes.append("shaft %.1f mm, wire %.2f mm, blade %.1f x %.1f x %.2f mm" % (sh["length"], wd, Lb, Wb, th))
    return asm


def _close_tube(m, prof, rh, mat):
    """Closes a revolved part's hole: a thin tube along the bore (the shaft hides it)."""
    z0, z1 = prof[0][1], prof[-1][1]
    bore = lb.revolve_mesh([(rh, z0), (rh, z1)], 8 if LOD_REBUILD else 32, mat, "bore")
    bore.F = bore.F[:, ::-1]
    return merge([m, bore], mat, m.name)


# ------------------------------------------------------------------ soft bait on a jig head

def softbait_jig(spec):
    asm = Assembly(spec)
    jh = spec["jig_head"]
    # head size from the weight (lead ball), unless given
    if jh.get("diameter"):
        D = jh["diameter"]
        d_status = "given"
    else:
        v = (jh["weight_g"] - jh.get("hook_mass_g", 0.6)) * 1000.0 / DENSITY["lead"]
        v_collar = math.pi * jh["collar_r"] ** 2 * jh["collar_len"]
        D = (6 * (v - v_collar) / math.pi) ** (1 / 3)
        d_status = "P: from %.0f g of lead" % jh["weight_g"]
    R = D / 2
    root = asm.node("Lure")
    hook, hp = hw.jig_hook(jh["hook"], 90.0, jh.get("hook_mat", "hook_black_nickel"))
    # shift the hook so its eye stands out of the ball's top
    rise_needed = R + 0.15 - (hp["eye_centre"][1] - (hp["eye"][1] - hp["eye_centre"][1]))
    hook_off = np.array([0, rise_needed, 0])
    eye_top = np.array(hp["eye"]) + hook_off
    model = asm.node("Model", root, -eye_top)
    asm.frame = model
    asm.point("LineTie", model, eye_top)
    hook_mesh = hook.meshes[0].moved(hook_off)
    hook_mesh.V[:, 1] -= np.where(hook_mesh.V[:, 2] < 0.5, hook_off[1], 0) * 0  # (kept straight)
    # the hook's shank is at y = 0 in the head; only the eye was raised: rebuild with the raised eye
    hook2, hp2 = hw.jig_hook(jh["hook"], 90.0, jh.get("hook_mat", "hook_black_nickel"))
    hm = hook2.meshes[0]
    up = (hm.V[:, 1] > 0.6) & (hm.V[:, 2] > -1.0)
    hm.V[up, 1] += rise_needed
    asm.node("JigHook", model, (0, 0, 0), None, [hm])
    eye_top = np.array(hp2["eye"]) + np.array([0, rise_needed, 0])
    asm.nodes[model]["t"] = -eye_top
    asm.nodes[asm.points["LineTie"]]["t"] = eye_top
    asm.point("HookPoint", model, np.array(hp2["point_tip"]))
    # the lead head: a ball with a neck behind it, a collar and its barb ring (revolved, smooth)
    cr, cl = jh["collar_r"], jh["collar_len"]
    zb = -R * 0.78
    prof = [(0.0, R), ]
    for a in np.linspace(0, math.pi * 0.78, 40)[1:]:
        prof.append((R * math.sin(a), R * math.cos(a)))
    prof += lb.smooth_profile([(R * math.sin(math.pi * 0.78), R * math.cos(math.pi * 0.78)), (cr + 0.6, zb - 0.6),
                               (cr, zb - 1.2), (cr, zb - cl + 1.6), (cr + 0.55, zb - cl + 0.9),
                               (cr - 0.3, zb - cl + 0.2), (cr * 0.55, zb - cl), (0.0, zb - cl)], 10)[1:]
    if LOD_REBUILD:
        # LOD2-3: 16 / 12 sides, the profile by arc length (a collapse made the ball an octahedron)
        prof = lb.resample_profile(prof, max(8, int(round(48 * TESS ** 0.6))))
        head = lb.revolve_mesh(prof, max(12, int(round(96 * TESS ** 0.7))), jh.get("mat", "lead_paint"), "JigHead")
    else:
        head = lb.revolve_mesh(prof, 96, jh.get("mat", "lead_paint"), "JigHead")
    asm.node("JigHead", model, (0, 0, 0), None, [head], {"diameter_mm": D, "diameter_status": d_status,
                                                          "lod_rebuild": True})
    # painted eyes on the ball: discs on the surface
    for side, sgn in (("L", 1), ("R", -1)):
        a = math.radians(jh.get("eye_angle", 62))
        el = math.radians(jh.get("eye_elev", 18))
        n = np.array([sgn * math.sin(a) * math.cos(el), math.sin(el), math.cos(a) * math.cos(el)])
        p = n * (R + 0.02)
        z = n
        x = np.cross(np.array([0, 1.0, 0]), z)
        x /= np.linalg.norm(x)
        y = np.cross(z, x)
        Re = np.stack([x, y, z], 1)
        er = jh.get("eye_d", 4.0) / 2
        outer = _cap_disc(er, R, 0.0, "lead_eye")
        pupil = _cap_disc(er * 0.5, R, 0.035, "eye_pupil")
        asm.add_body("HeadEye" + side, model, Re, p - n * 0.03, [outer, pupil])
    # the soft body
    sb = spec["soft_body"]
    # LOD2-3: rebuilt at a low resolution without the moulded rings (rows that coarse alias them into lumps); the
    # rings come back in the normal map baked from the master
    tail = sb.get("tail") or dict(sb["paddle"], kind="paddle")
    kind = tail["kind"]
    body = lb.SoftBody(sb["length"], sb["stations"], rings=None if LOD_REBUILD else sb.get("rings"),
                       nose_round=sb.get("nose_round", 0.03),
                       tail_round=sb.get("tail_round", 0.03) if kind == "none" else 0.0)
    body.nose_z = zb - 0.4
    if LOD_REBUILD:
        bnu, bnv, pnv, pnr = soft_lod_size(sb["length"])
        bm = body.mesh(bnu, bnv, mat="soft_plastic", name="SoftBody")
    else:
        pnv, pnr = 72, 20
        bm = body.mesh(320, 96, mat="soft_plastic", name="SoftBody")
    zt = body.nose_z - body.L
    top, bot, _, _ = body.sizes(np.array([1.0]))
    ends = [body.nose_z - t * body.L for t in sb.get("bone_t", [0.3, 0.5, 0.66, 0.8, 0.92])]
    pts = [np.array([0, 0, z]) for z in ends]
    parts = [bm]
    if kind == "paddle":
        # a paddle (kopyto): a thick disc facing backwards on a thin wrist
        pc = np.array([0, 0.5 * (top[0] + bot[0]) + tail.get("dy", 0.0), zt - tail["thick"] * 0.25])
        parts.append(lb.paddle(pc, tail["width"], tail["height"], tail["thick"], tail.get("tilt_deg", 0.0),
                               nv=pnv, nr=pnr, mat="soft_plastic"))
        pts.append(np.array([0, 0, pc[2] - tail["thick"]]))
    elif kind == "curl":
        # a twister's sickle tail curling down and forwards from the body's end; the bones follow the curl
        if LOD_REBUILD:
            # along the curl the chords cut its inside (LOD2 28 rows); across, the lens needs few points
            cnu, cnv = (28, 8) if TESS >= 0.06 else (20, 6)
        else:
            cnu, cnv = 120, 40
        start = np.array([0, 0.5 * (top[0] + bot[0]), zt + 1.0])
        cm, C = lb.curl_tail(start, tail["width"], tail["length"], tail.get("turn_deg", 210.0),
                             tail.get("thick_root", 1.6), tail.get("thick_tip", 0.5), nu=cnu, nv=cnv,
                             power=tail.get("power", 1.5))
        parts.append(cm)
        n = len(C) - 1
        pts += [C[int(round(f * n))] for f in tail.get("bone_s", (0.3, 0.6, 1.0))]
    else:
        # no tail: the body tapers to its own rounded end (a straight-tail worm)
        pts.append(np.array([0, 0, zt]))
    soft = asm.node("SoftBody", model, (0, 0, 0), None, [merge(parts, "soft_plastic", "SoftBody")],
                    {"skinned": True, "lod_rebuild": True, "lod_normal_from_master": True})
    for k in range(len(pts) - 1):
        asm.bones.append({"name": "Tail%d" % k, "parent": "Tail%d" % (k - 1) if k else None, "node": "SoftBody",
                          "head": [float(v) for v in pts[k]], "tail": [float(v) for v in pts[k + 1]]})
    asm.point("CentreOfBody", model, (0, 0, body.nose_z - 0.35 * body.L))
    asm.notes.append("jig head ball %.2f mm (%s); soft body %.1f mm + %s tail" % (D, d_status, body.L, kind))
    return asm


def softbait_texas(spec):
    """A soft bait Texas-rigged on an offset worm hook behind a sliding bullet sinker (weedless): the hook's eye and
    Z-bend sit in the bait's nose, the shank lies along the belly, the bend goes up through the body and the point
    rests just under the back's skin. The bullet slides on the line in front of the nose. Root origin = the bullet's
    nose (where the line enters it); LineTie = the hook's eye (where the line is tied)."""
    asm = Assembly(spec)
    bu = spec["bullet"]
    # bullet size from its lead mass (a cone with a rounded nose and a flat back, a 1.2 mm bore): V ~ 0.62 D^3 at
    # length 1.75 D
    v = bu["weight_g"] * 1000.0 / DENSITY["lead"]
    D = bu.get("diameter") or (v / bu.get("shape_k", 0.62)) ** (1 / 3)
    Lb = D * bu.get("length_ratio", 1.75)
    sb = spec["soft_body"]
    top, bot, hw_, _ = lb.SoftBody(sb["length"], sb["stations"]).sizes(np.array([0.3]))
    R_body = 0.5 * (top[0] - bot[0])
    hook, hp = hw.offset_hook(spec["hook"]["size"], drop=R_body + 0.5 * hw.OFFSET_HOOKS[spec["hook"]["size"]][2],
                              mat=spec["hook"].get("mat", "hook_black_nickel"))
    root = asm.node("Lure")
    eye = np.array(hp["eye"])
    nose_z = eye[2] + 0.6                       # the eye pulled 0.6 mm into the nose
    z_back = nose_z + bu.get("gap", 0.3)        # the bullet's flat back against the nose
    z_tip = z_back + Lb
    model = asm.node("Model", root, (0, 0, -z_tip))
    asm.frame = model
    asm.point("LineEntry", model, (0, 0, z_tip))
    asm.node("OffsetHook", model, (0, 0, 0), None, hook.meshes, {"size": spec["hook"]["size"], "status": "S"})
    asm.point("LineTie", model, eye)
    asm.point("HookPoint", model, np.array(hp["point_tip"]))
    # the bullet: revolved, bore through it (the line), nose rounded
    rb, bore = D / 2, bu.get("bore", 1.2) / 2
    prof = [(bore, z_back), (rb * 0.97, z_back), (rb, z_back + 0.35)]
    for q in np.linspace(0.0, 1.0, 24)[1:]:
        zz = z_back + 0.35 + q * (Lb - 0.35)
        rr = rb * (1 - q) ** 0.72 * (1 - 0.08 * q) + bore * 1.6 * q
        prof.append((max(rr, bore * 1.6), zz))
    prof.append((bore, z_tip))
    prof = lb.smooth_profile(prof, 40)
    segs = 96
    if LOD_REBUILD:
        prof = lb.resample_profile(prof, max(8, int(round(110 * TESS))))
        segs = max(10, int(round(96 * TESS ** 0.75)))
    bm = lb.revolve_mesh(prof, segs, bu.get("mat", "lead_paint"), "Bullet")
    bm = _close_tube(bm, prof, bore, bu.get("mat", "lead_paint"))
    asm.node("Bullet", model, (0, 0, 0), None, [bm],
             {"joint": "slide", "axis": [0, 0, 1], "diameter_mm": D, "length_mm": Lb,
              "status": "P: from %.0f g of lead" % bu["weight_g"], "lod_rebuild": True})
    asm.joints.append({"node": "Bullet", "type": "slide", "axis": [0, 0, 1], "parent": "Model"})
    # the soft body
    body = lb.SoftBody(sb["length"], sb["stations"], rings=None if LOD_REBUILD else sb.get("rings"),
                       nose_round=sb.get("nose_round", 0.04), tail_round=sb.get("tail_round", 0.04))
    body.nose_z = nose_z
    if LOD_REBUILD:
        bnu, bnv, _, _ = soft_lod_size(sb["length"])
        smesh = body.mesh(bnu, bnv, mat="soft_plastic", name="SoftBody")
    else:
        smesh = body.mesh(320, 96, mat="soft_plastic", name="SoftBody")
    asm.node("SoftBody", model, (0, 0, 0), None, [smesh],
             {"skinned": True, "lod_rebuild": True, "lod_normal_from_master": True})
    zs = [nose_z - t * body.L for t in sb.get("bone_t", [0.42, 0.6, 0.75, 0.88])] + [nose_z - body.L]
    for k in range(len(zs) - 1):
        asm.bones.append({"name": "Tail%d" % k, "parent": "Tail%d" % (k - 1) if k else None, "node": "SoftBody",
                          "head": [0.0, 0.0, float(zs[k])], "tail": [0.0, 0.0, float(zs[k + 1])]})
    asm.point("CentreOfBody", model, (0, 0, nose_z - 0.4 * body.L))
    asm.notes.append("bullet %.2f x %.2f mm (P: %g g of lead); offset hook %s, drop %.1f mm; soft body %.1f mm, "
                     "point %.2f mm under the back" % (D, Lb, bu["weight_g"], spec["hook"]["size"], R_body,
                                                       body.L, float(body.point(
                                                           (nose_z - hp["point_tip"][2]) / body.L, 0.0)[1]
                                                           - hp["point_tip"][1])))
    return asm


def _cap_disc(r, R, lift, mat):
    """A painted disc lying on a ball of radius R (its own frame: +Z = the ball's normal at the centre)."""
    n, na = 24, 48
    if LOD_REBUILD:
        n, na = (2 if TESS >= 0.06 else 1), max(8, int(round(200 * TESS)))   # LOD2: 16 round, 2 rings; LOD3: a fan of 10
    rows = []
    for k in range(n + 1):
        rr = r * k / n
        zz = math.sqrt(max(R * R - rr * rr, 0)) - R + 0.03 + lift
        rows.append([[rr * math.cos(a), rr * math.sin(a), zz] for a in np.linspace(0, 2 * math.pi, na,
                                                                                    endpoint=False)])
    from cad.lure_mesh import grid
    m = grid(np.array(rows), True, True, False)
    m.mat = mat
    # make it face +Z
    fn = np.cross(m.V[m.F[:, 1]] - m.V[m.F[:, 0]], m.V[m.F[:, 2]] - m.V[m.F[:, 0]])
    if fn[:, 2].sum() < 0:
        m.F = m.F[:, ::-1]
    return m


BUILDERS = {"wobbler": wobbler, "popper": wobbler, "swimbait": swimbait, "spoon": spoon, "spinner": spinner,
            "softbait_jig": softbait_jig, "softbait_texas": softbait_texas}


# ------------------------------------------------------------------ hardware catalogue (control sheet)

def hardware_sheet(spec):
    """Every hardware size from the spec laid out in a row (x), hanging along -Y: trebles, split rings, snap swivels,
    jig hooks. Not a lure: a control sheet for the parts library."""
    asm = Assembly(spec)
    root = asm.node("Lure")
    x = 0.0
    for item in spec["items"]:
        kind, size = item["kind"], item["size"]
        if kind == "treble":
            p = hw.treble(size, item.get("mat", "hook_black_nickel"))
        elif kind == "split_ring":
            p = hw.split_ring(size)
        elif kind == "snap_swivel":
            p = hw.snap_swivel(size)
        elif kind == "bearing_swivel":
            p = hw.bearing_swivel(size)
        elif kind == "jig_hook":
            p, _ = hw.jig_hook(size)
        else:
            continue
        lo = np.min([m.V.min(0) for m in p.meshes], 0)
        hi = np.max([m.V.max(0) for m in p.meshes], 0)
        R = np.eye(3) if kind != "split_ring" else rot((0, 1, 0), item.get("turn", 35))
        x += -lo[0] + item.get("gap", 4.0)
        asm.node("%s_%s" % (kind, size.replace("/", "_").replace("#", "n")), root, (x, 0, 0), R, p.meshes,
                 {"part_" + k: v for k, v in p.info.items()})
        x += hi[0]
    return asm


BUILDERS["hardware_sheet"] = hardware_sheet


def leader(spec):
    """A steel spinning leader as its own item: Swivel (the ball-bearing swivel: spins about the line), Wire (wire and
    crimps, rest pose straight down), Snap (hinged in the wire's bottom loop). Origin = the swivel ring's inner top
    (pt_LineTie, where the main line is tied); pt_LureClip = the snap's bend, where the lure's line tie hangs."""
    asm = Assembly(spec)
    root = asm.node("Lure")
    lp = spec["leader"]
    p = hw.steel_leader(lp["length"], lp["strength"], lp.get("swivel", "#3"), lp.get("snap", "#2"))
    by = {m.name: m for m in p.meshes}
    sw = asm.node("Swivel", root, (0, 0, 0), None, [by["Housing"], by["Rings"]],
                  {"joint": "spin", "axis": [0, 1, 0]})
    asm.joints.append({"node": "Swivel", "type": "spin", "axis": [0, 1, 0], "parent": "Lure"})
    asm.node("Wire", root, (0, 0, 0), None, [by["Wire"], by["Crimps"]], {"joint": "fixed",
                                                                          "note": "rest pose; the game bends it"})
    asm.node("Snap", root, (0, 0, 0), None, [by["Snap"]], {"joint": "ball"})
    asm.joints.append({"node": "Snap", "type": "ball", "parent": "Wire"})
    asm.point("LineTie", root, (0, 0, 0))
    asm.point("LureClip", root, p.hang_point)
    asm.mass_parts.append(("leader", "wire %.2f mm, %s" % (p.info["wire_mm"], p.info["strength"])))
    return asm


BUILDERS["leader"] = leader

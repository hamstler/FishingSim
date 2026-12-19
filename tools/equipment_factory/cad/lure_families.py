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

from cad.lure_mesh import TESS, Mesh, merge, tube, sweep, arc_points, rot, basis_from, circle2d, grid, join, smooth_joins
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
    "lead_body": "lead", "lead_plate": "lead", "skirt": "plastisol", "tail_hair": "plastisol",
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
                                **{"part_" + k2: v for k2, v in part.info.items()},
                                # the game export's flags as they are (a blade hung on a ring: lod_rebuild; with
                                # only part_lod_rebuild it was decimated from the master on LOD2-3)
                                **{k2: v for k2, v in part.info.items() if k2.startswith("lod_")}})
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


# longest edge of a stamped plate's blank before it is pressed into its cup, as a share of the plate's width (65 x 23
# mm spoon: 1.15 mm, the chord's sag under its 26 mm cross radius 6 um)
PRESS_EDGE = 0.05


def plate_lod_size():
    """Points round the outline and rings (the edge strip included) of a game-LOD plate (lb.blank_lod) at this tessellation."""
    return max(16, int(round(115 * TESS ** 0.5))), max(3, int(round(14 * TESS ** 0.5)))


def soft_lod_size(length):
    """Rows along and points round a game-LOD soft body of this length (mm) at this tessellation (ripper 88 mm:
    36 x 14 at LOD2, 14 x 12 at LOD3), and the paddle's points round and rows through."""
    # (rings: the share of the 88 mm reference clamped to 0.75..1: a LOD is picked by the lure's size on screen, so
    # a 140 mm ripper needs no more rings than an 88 mm one; LOD3 12 round, 6-8 read as an angular stick)
    nv = max(12, int(round(170 * TESS)))
    nu = max(6, int(round(5600 * TESS * TESS * min(max(length / 88.0, 0.75), 1.0))))
    # paddle: at least three rows through the thickness (two cones met at a sharp rim the master rounds, and the
    # normal map baked from the master leaned dark round it)
    return nu, nv, max(8, int(round(170 * TESS))), max(3, int(round(50 * TESS)))


def turned_lod(prof, segments, n_max=None):
    """A turned part's profile and sides at this tessellation (LOD2-3): the profile by arc length, fewer sides.
    n_max: at most so many profile points (a 3 mm bead on LOD3 is 2-4 px)."""
    if not LOD_REBUILD:
        return prof, segments
    n = max(5, int(round(110 * TESS)))
    if n_max:
        n = min(n, n_max)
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
        m, solid = lb.blank(outline, th, holes, edge_r=th * s.get("edge_round", 0.3), max_edge=PRESS_EDGE * W)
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
    # a lead head moulded on the shaft in front of the blade (spinner_headed)
    for part in spec.get("front_stack", []):
        if part["kind"] == "lead_head":
            z = _spinner_lead_head(asm, model, spec, part, z, wd)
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
        bm, _ = lb.blank(out, th, [(0, -blade["hole_from_front"], blade["hole_d"])], edge_r=th * 0.3,
                         max_edge=PRESS_EDGE * Wb)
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
            prof, nseg = turned_lod(prof, 64, 4 if TESS < 0.06 else None)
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
    if spec.get("tail"):
        _dressed_treble(asm, idx[-1], spec)
    asm.notes.append("shaft %.1f mm, wire %.2f mm, blade %.1f x %.1f x %.2f mm" % (sh["length"], wd, Lb, Wb, th))
    return asm


def _spinner_lead_head(asm, model, spec, part, z, wd):
    """A lead head moulded on the spinner's shaft behind the front loop (the blade spins behind it): a bullet
    turned from part["profile"] [(r, u)] over part["length"], its radii scaled so the lead weighs the spinner's
    weight_g less hardware_mass_g (P), painted (lead_paint) with two painted eyes. Returns z behind it."""
    Lh = part["length"]
    pts = [(r, z - u * Lh) for (r, u) in part["profile"]]
    prof = lb.smooth_profile(pts, 14)
    zz = np.array([q[1] for q in prof])
    rr = np.array([q[0] for q in prof])
    vol0 = float(abs(np.trapezoid(math.pi * rr ** 2, zz)))
    hole = math.pi * (wd / 2 + 0.06) ** 2 * Lh
    lead_g = spec["weight_g"] - spec.get("hardware_mass_g", 2.0)
    target = lead_g * 1000.0 / DENSITY["lead"] + hole
    k = math.sqrt(target / max(vol0, 1e-6))
    prof = [(max(r * k, wd / 2 + 0.06), q) for r, q in prof]
    rmax = max(r for r, _ in prof)
    prof, nseg = turned_lod(prof, 96)
    m = lb.revolve_mesh(prof, nseg, "lead_paint", "LeadHead")
    m = _close_tube(m, prof, wd / 2 + 0.06, "lead_paint")
    asm.node("LeadHead", model, (0, 0, 0), None, [m],
             {"diameter_mm": round(2 * rmax, 2), "length_mm": Lh, "lod_rebuild": True,
              "status": "P: radii scaled to %.1f g of lead (%g g less %.1f g of hardware)" % (
                  lead_g, spec["weight_g"], spec.get("hardware_mass_g", 2.0))})
    e = part.get("eye")
    if e:
        ze = z - e["t"] * Lh
        rp = np.array([q[0] for q in prof])
        zp = np.array([q[1] for q in prof])
        o = np.argsort(zp)
        re = float(np.interp(ze, zp[o], rp[o]))
        slope = float(np.interp(ze, zp[o], np.gradient(rp[o], zp[o])))
        a = math.radians(e.get("angle", 70.0))
        for side, sgn in (("L", 1), ("R", -1)):
            radial = np.array([sgn * math.sin(a), math.cos(a), 0.0])
            n = radial - np.array([0, 0, slope])
            n /= np.linalg.norm(n)
            x = np.cross(np.array([0, 0, 1.0]), n)
            x /= np.linalg.norm(x)
            Rm = np.stack([x, np.cross(n, x), n], 1)
            p = radial * re + np.array([0, 0, ze])
            d = e["d"]
            asm.add_body("HeadEye" + side, model, Rm, p - n * 0.03,
                         [_cap_disc(d / 2, re, 0.0, "lead_eye"), _cap_disc(d / 4, re, 0.035, "eye_pupil")])
    asm.notes.append("lead head %.1f x %.1f mm (P: %.1f g of lead)" % (2 * rmax, Lh, lead_g))
    return z - Lh - part.get("gap", 0.3)


def _dressed_treble(asm, treble_node, spec):
    """A dressed treble: a tuft of hair (bucktail) tied with thread on the shank under the eye, flowing down past
    the bends (hw.skirt with fine strands, material tail_hair: tail_colours by strand). The treble's frame: pivot
    at the eye's inner top, shank along -Y."""
    tl = spec["tail"]
    L, gap, d, eye_id = hw.TREBLES[spec["hook"]["treble"]]
    r = d / 2
    collar = 2 * r / math.sqrt(3) + r
    y_tie = -(eye_id + r) - 0.2
    length = tl.get("length_rel", 1.45) * L
    sp = hw.skirt(collar, length, tl.get("strands", 64), tl.get("width", 0.2), tl.get("thick", 0.08),
                  tl.get("flare_deg", 6.0), 0.0, tl.get("band", min(2.2, 0.3 * L)), seed=spec.get("seed", 1) + 7,
                  mat="tail_hair", name="Tail", ribbon_tess=0.3, rows_scale=0.75, min_rows=3)
    Rt = np.stack([[1.0, 0, 0], [0, 0, -1.0], [0, 1.0, 0]], 1)      # the skirt's -Z (backwards) -> the shank's -Y
    asm.node("Tail", treble_node, (0, y_tie, 0), Rt, sp.meshes,
             {"skinned_hint": "hair sways: a cloth or bone chain in the engine", "lod_rebuild": True,
              "material": "bucktail (hair), tied with thread", **sp.info})
    asm.notes.append("dressed treble: %d hairs %.0f mm" % (sp.info["strands"], length))


# ------------------------------------------------------------------ a blade hung on a ring (tail-spinner, spinnerbait)

def blade_part(blade, name="Blade"):
    """A spinner blade as a hanging part: the B-rep blank pressed into a cup, the hole at the origin, the blade's
    length along local -Y, its concave side towards +Z (the ring through the hole lies in the YZ plane)."""
    Lb, Wb, th = blade["length"], blade["width"], blade["thickness"]
    out = lb.outline_spoon(Lb, Wb, blade["outline"])
    if LOD_REBUILD:
        bm = lb.blank_lod(out, th, *plate_lod_size())
    else:
        bm, _ = lb.blank(out, th, [(0, -blade["hole_from_front"], blade["hole_d"])], edge_r=th * 0.3,
                         max_edge=PRESS_EDGE * Wb)
    bm = lb.planar_uv(bm, Lb, Wb)
    Rc = blade["cup_radius"]
    ym = -Lb * blade.get("deepest", 0.5)
    rib = blade.get("rib", 0.0)

    def dish(x, y):
        return (x * x + (y - ym) ** 2 * 0.55) / (2 * Rc) - rib * np.exp(-(x / (0.12 * Wb)) ** 2)
    face, back = lb.split_faces(bm, th, "blade_back", "blade_face")
    pressed = lb.press(Mesh(bm.V, bm.F, bm.UV), dish, th)
    face.V = pressed.V
    back.V = pressed.V
    # the hole's top edge (where the ring bears) at the origin
    hole = np.array([0, -blade["hole_from_front"] + blade["hole_d"] / 2,
                     dish(np.array([0.0]), np.array([-blade["hole_from_front"]]))[0]])
    return hw.Part(name, [face.moved(-hole), back.moved(-hole)],
                   info={"kind": "blade", "outline": blade["outline"], "length_mm": Lb, "width_mm": Wb,
                         "thickness_mm": th, "status": "S", "lod_rebuild": True})


# ------------------------------------------------------------------ tail-spinner (lead body, blade on the tail)

def tailspinner(spec):
    """A tail-spinner: a deep, flat-sided cast-lead body (painted, 3D eyes), the line tie on its back behind the
    head, a treble on a split ring under the belly and a blade on a split ring at the tail (it spins behind the body
    as it is retrieved). Root origin = the line tie's tow point."""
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
    tie_p = body.point(tie["t"], 0.0)
    tie_n = body.normal(tie["t"], 0.0) * 0.8 + np.array([0, 0, 1.0]) * tie.get("lean", 0.35)
    tie_n /= np.linalg.norm(tie_n)
    eye_part = hw.wire_eye(tie["inner_d"], tie["wire_d"], stem=tie.get("stem", 3.0), name="LineTieEye")
    R_tie = basis_from(-tie_n, (1, 0, 0))
    tow_w = tie_p + R_tie @ eye_part.hang_point
    model = asm.node("Model", root, -tow_w)
    asm.frame = model
    nb = asm.node("Body", model, (0, 0, 0), None, [body.mesh(spec.get("mesh", {}).get("nu", 220),
                                                             spec.get("mesh", {}).get("nv", 112),
                                                             mat="lead_body")])
    ti = asm.add_body("LineTie", model, R_tie, tie_p, eye_part.meshes, {"joint": "fixed"})
    bt = boss(body, tie["t"], 0.0, tie["wire_d"], "BossTie")
    bt.mat = "lead_body"
    asm.attach_body_mesh(nb, bt)
    asm.point("LineTie", ti, eye_part.hang_point)
    place_eyes(asm, model, body, e["t"], e["h"], e["diameter"], sink=e.get("sink", 0.18))
    # the belly treble
    h = spec["hook"]
    ep = hw.wire_eye(h["eye_inner_d"], h["eye_wire_d"], stem=2.5, name="Hanger1")
    hi = asm.add_body("Hanger1", model, np.eye(3), body.point(h["t"], math.pi), ep.meshes, {"joint": "fixed"})
    b1 = boss(body, h["t"], math.pi, h["eye_wire_d"], "Boss1")
    b1.mat = "lead_body"
    asm.attach_body_mesh(nb, b1)
    parts = [hw.split_ring(h["ring"]), hw.treble(h["treble"], h.get("mat", "hook_black_nickel"),
                                                 phase_deg=h.get("phase", 0.0))]
    idx = asm.chain(hi, ep.hang_point, (1, 0, 0), down_vec(pose(spec).get("hook_trail_deg", 15.0)), parts, "Hook1")
    asm.point("Hook1", idx[-1], (0, 0, 0))
    # the tail: a wire eye out of the tail, a split ring and the blade trailing back
    tl = spec["tail"]
    top1, bot1, _, _ = body.sizes(np.array([1.0]))
    tp = np.array([0, 0.5 * (top1[0] + bot1[0]), body.nose_z - L])
    te = hw.wire_eye(tl["eye_inner_d"], tl["eye_wire_d"], stem=2.5, name="TailEye")
    Rt = np.stack([[1.0, 0, 0], [0, 0, 1.0], [0, -1.0, 0]], 1)
    tli = asm.add_body("TailEye", model, Rt, tp, te.meshes, {"joint": "fixed"})
    bparts = [hw.split_ring(tl["ring"]), blade_part(spec["blade"])]
    bidx = asm.chain(tli, te.hang_point, (1, 0, 0), down_vec(pose(spec).get("blade_trail_deg", 82.0)), bparts,
                     "Blade")
    asm.nodes[bidx[-1]]["extras"].update({"joint": "ball", "spin_axis": "the ring's axis: spins while retrieved"})
    asm.point("BladeHole", bidx[-1], (0, 0, 0))
    asm.point("CentreOfBody", model, (0, 0.5 * (body.point(0.42, 0)[1] + body.point(0.42, math.pi)[1]),
                                      body.nose_z - 0.42 * L))
    asm.notes.append("lead body %.1f mm, max height %.1f mm, max width %.1f mm; blade %s %.1f x %.1f mm" % (
        L, max(body.sizes(np.linspace(0, 1, 200))[0] - body.sizes(np.linspace(0, 1, 200))[1]),
        2 * max(body.sizes(np.linspace(0, 1, 200))[2]), spec["blade"]["outline"], spec["blade"]["length"],
        spec["blade"]["width"]))
    return asm


# ------------------------------------------------------------------ blade bait (cykada): a steel plate, a lead belly

def bladebait(spec):
    """A metal blade bait (cykada): a thin steel plate cut to a fish's side outline, standing upright, painted on both
    sides; a cast-lead belly wrapped round the plate's lower front edge (its size from the weight left after the
    plate and the hardware); line holes along the back (a split ring in one of them = the tow point; the others
    change the action); trebles on split rings in a hole behind the lead and in the tail. Root origin = the ring's
    tow point."""
    asm = Assembly(spec)
    pl = spec["plate"]
    L, H, th = pl["length"], pl["height"], pl["thickness"]
    n = 140
    u = 0.5 - 0.5 * np.cos(np.linspace(0, math.pi, n))

    def top(uu):
        return H * pl.get("back_share", 0.56) * np.sin(math.pi * np.clip(uu, 0, 1) ** pl.get("back_a", 0.72)) ** \
            pl.get("back_b", 0.62) + pl.get("tail_h", 0.06) * H * np.asarray(uu) ** 6

    def bot(uu):
        return -H * (1 - pl.get("back_share", 0.56)) * np.sin(
            math.pi * np.clip(uu, 0, 1) ** pl.get("belly_a", 0.62)) ** pl.get("belly_b", 0.75) - \
            pl.get("tail_h", 0.06) * H * np.asarray(uu) ** 6
    xt, xb = top(u), bot(u)
    c = 0.5 * (xt.max() + xb.min())
    W = xt.max() - xb.min()
    y = -u * L
    # the tail ends in a round cap (a square cut left corners the edge fillet could not round)
    rt = 0.5 * (xt[-1] - xb[-1])
    ca = np.linspace(0, math.pi, 14)[1:-1]
    cap = np.stack([0.5 * (xt[-1] + xb[-1]) - c + rt * np.cos(ca), -L - rt * np.sin(ca)], 1)
    outline = np.concatenate([np.stack([xt - c, y], 1), cap, np.stack([(xb - c)[::-1], y[::-1]], 1)[:-1]], 0)
    # resampled evenly by arc length (the cosine spacing bunched points at the steep nose, and the joined splines
    # through them twisted the edge fillet)
    Pc = np.concatenate([outline, outline[:1]], 0)
    sl = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(Pc, axis=0), axis=1))])
    q = np.linspace(0, sl[-1], 192, endpoint=False)
    outline = np.stack([np.interp(q, sl, Pc[:, 0]), np.interp(q, sl, Pc[:, 1])], 1)
    hd = pl["hole_d"]
    line_u = pl.get("line_holes", [0.2, 0.28, 0.36])
    holes = [(float(top(np.array([q]))[0] - c - 1.5 * hd), -q * L, hd) for q in line_u]
    hu = spec["hook"]["belly_u"]
    belly_hole = (float(bot(np.array([hu]))[0] - c + 1.5 * hd), -hu * L, hd)
    tail_u = spec["hook"].get("tail_u", 0.9)
    tail_hole = (float(0.5 * (top(np.array([tail_u])) + bot(np.array([tail_u])))[0] - c), -tail_u * L, hd)
    holes += [belly_hole, tail_hole]
    if LOD_REBUILD:
        m = lb.blank_lod(outline, th, *plate_lod_size())
    else:
        m, _ = lb.blank(outline, th, holes, edge_r=th * 0.3)
    m = lb.planar_uv(m, L, W)
    face, back = lb.split_faces(m, th, "spoon_paint", "spoon_paint")
    # the lead belly: a loft wrapped round the lower edge from lead_u0 to lead_u1, its section scaled to the weight
    ld = spec["lead"]
    u0, u1 = ld["u0"], ld["u1"]

    def lead_mesh(k, nu, nv):
        s = np.linspace(0, 1, nu)
        uu = u0 + (u1 - u0) * s
        env = np.sin(math.pi * s)
        hl = ld["height"] * H * k * env ** 0.55
        wl = ld["half_width"] * k * env ** 0.5 + 1e-4
        b = bot(uu) - c
        xc = b + 0.5 * hl - 0.25 * env
        ax = 0.5 * hl + 0.25 * env + 1e-4
        phi = np.linspace(0, 2 * math.pi, nv, endpoint=False)
        cs, sn = np.cos(phi), np.sin(phi)
        e = ld.get("exponent", 2.4)
        X = xc[:, None] + ax[:, None] * np.sign(cs) * np.abs(cs) ** (2 / e)
        Z = th / 2 + wl[:, None] * np.sign(sn) * np.abs(sn) ** (2 / e)
        Y = np.broadcast_to((-uu * L)[:, None], X.shape)
        P = np.stack([X, Y, Z], -1)
        uv = np.stack([X / W + 0.5, -Y / L], -1)
        uv = np.concatenate([uv, uv[:, :1]], 1)
        lm = grid(P, True, True, True, uv)
        if lm.volume() < 0:
            lm.F = lm.F[:, ::-1]
        lm.mat, lm.name = "lead_plate", "Lead"
        return lm
    # the plate's volume from its outline (the same at every LOD: the lead's scale must not change)
    area = abs(0.5 * np.sum(outline[:, 0] * np.roll(outline[:, 1], -1) - np.roll(outline[:, 0], -1) * outline[:, 1]))
    plate_v = (area - len(holes) * math.pi * hd ** 2 / 4) * th
    hw_g = spec.get("hardware_mass_g", 1.0)
    target = (spec["weight_g"] - hw_g - plate_v * DENSITY["steel"] / 1000.0) * 1000.0 / DENSITY["lead"]
    v1 = lead_mesh(1.0, 60, 40).volume()
    k = math.sqrt(max(target, 1.0) / v1)
    nu_l, nv_l = (96, 64) if not LOD_REBUILD else (max(10, int(64 * TESS)), max(8, int(48 * TESS ** 0.7)))
    lead = lead_mesh(k, nu_l, nv_l)
    Rpl = np.stack([[0, 1.0, 0], [0, 0, 1.0], [1.0, 0, 0]], 1)
    root = asm.node("Lure")
    model = asm.node("Model", root, (0, 0, 0))
    plate = asm.add_world("Plate", model, Rpl, np.zeros(3), [face, back, lead],
                          {"thickness_mm": th, "lead_scale": k, "lod_rebuild": True,
                           "lead_status": "P: lead section scaled to %.1f g total" % spec["weight_g"]})
    # the tow ring in the chosen line hole (pulled forwards and up), the trebles behind
    li = spec.get("line_hole", 1)
    hx, hy, _ = holes[li]
    ring_idx = asm.chain(plate, (hx + hd / 2, hy, th / 2), (0, 0, 1.0), np.array([0, 0.45, 1.0]) / math.hypot(0.45, 1),
                         [hw.split_ring(spec["rings"]["Line"])], "Line")
    for name, (hx_, hy_, _), trail in (("Hook1", belly_hole, pose(spec).get("hook_trail_deg", 20.0)),
                                       ("Hook2", tail_hole, pose(spec).get("tail_trail_deg", 70.0))):
        parts = [hw.split_ring(spec["rings"][name]),
                 hw.treble(spec["hook"]["treble"], spec["hook"].get("mat", "hook_black_nickel"),
                           phase_deg=spec["hook"].get("phase", 0.0))]
        edge = -hd / 2 if name == "Hook1" else 0.0
        idx = asm.chain(plate, (hx_ + edge, hy_ - (hd / 2 if name == "Hook2" else 0.0), th / 2), (0, 0, 1.0),
                        down_vec(trail), parts, name)
        asm.point(name, idx[-1], (0, 0, 0))
    Rr, tr = asm.world(ring_idx[0])
    tow = tr + Rr @ hw.split_ring(spec["rings"]["Line"]).hang_point
    asm.nodes[model]["t"] = -tow
    asm.point("LineTie", model, tow)
    for q, (hx_, hy_, _) in enumerate(holes[:len(line_u)]):
        asm.point("LineHole%d" % (q + 1), plate, (hx_, hy_, th / 2))
    asm.point("CentreOfBody", plate, (0.0, -0.45 * L, th / 2))
    asm.notes.append("plate %.1f x %.1f x %.2f mm (S), lead belly scale %.2f (P: %.2f cm3 for %g g), line hole %d of %d"
                     % (L, W, th, k, target / 1000.0, spec["weight_g"], li + 1, len(line_u)))
    return asm


# ------------------------------------------------------------------ spinnerbait

def _lead_head(R, kz, collar_r, collar_len, mat, name="Head"):
    """A spinnerbait / jig head of lead about the Z axis: an ellipsoid (radius R, half length kz R) centred on the
    origin, a collar behind it with a barb ring (the skirt sits on it)."""
    zb = -kz * R * 0.82
    prof = [(R * math.sin(a), kz * R * math.cos(a)) for a in np.linspace(0, math.pi * 0.82, 44)]
    prof[0] = (0.0, prof[0][1])
    prof += lb.smooth_profile([prof[-1], (collar_r + 0.5, zb - 0.6), (collar_r, zb - 1.1),
                               (collar_r, zb - collar_len + 1.4), (collar_r + 0.5, zb - collar_len + 0.8),
                               (collar_r - 0.25, zb - collar_len + 0.2), (collar_r * 0.5, zb - collar_len),
                               (0.0, zb - collar_len)], 10)[1:]
    segs = 96
    if LOD_REBUILD:
        prof = lb.resample_profile(prof, max(8, int(round(48 * TESS ** 0.6))))
        segs = max(12, int(round(96 * TESS ** 0.7)))
    return lb.revolve_mesh(prof, segs, mat, name), zb - collar_len


def _head_eyes(asm, parent, centre, R, kz, angle, elev, d):
    for side, sgn in (("L", 1), ("R", -1)):
        a, el = math.radians(angle), math.radians(elev)
        dirn = np.array([sgn * math.sin(a) * math.cos(el), math.sin(el), math.cos(a) * math.cos(el)])
        s = 1.0 / math.sqrt((dirn[0] ** 2 + dirn[1] ** 2) / R ** 2 + dirn[2] ** 2 / (kz * R) ** 2)
        p = dirn * s
        n = np.array([p[0] / R ** 2, p[1] / R ** 2, p[2] / (kz * R) ** 2])
        n /= np.linalg.norm(n)
        x = np.cross(np.array([0, 1.0, 0]), n)
        x /= np.linalg.norm(x)
        Rm = np.stack([x, np.cross(n, x), n], 1)
        asm.add_body("HeadEye" + side, parent, Rm, np.asarray(centre) + p - n * 0.03,
                     [_cap_disc(d / 2, R, 0.0, "lead_eye"), _cap_disc(d / 4, R, 0.035, "eye_pupil")])


def spinnerbait(spec):
    """A spinnerbait: one stainless wire bent into a V with a twisted R-bend at its apex (the line tie). The lower
    arm runs back and down into a lead head moulded on a jig hook (point up) with a silicone skirt on its collar; the
    upper arm runs back and up over the hook and carries a Colorado blade on a clevis (between brass beads) and, at
    its end, a willow blade on a split ring. Root origin = the R-bend's tow point."""
    asm = Assembly(spec)
    w = spec["wire"]
    wd = w["d"]
    r = wd / 2
    a_lo, a_up = math.radians(w["lower_deg"]), math.radians(w["upper_deg"])
    E = np.array([0, -w["lower"] * math.sin(a_lo), -w["lower"] * math.cos(a_lo)])     # hook eye centre
    U = np.array([0, w["upper"] * math.sin(a_up), -w["upper"] * math.cos(a_up)])      # upper arm's end
    hd = spec["head"]
    hook, hp = hw.jig_hook(spec["hook"]["size"], 90.0, spec["hook"].get("mat", "hook_black_nickel"))
    hook_o = E - np.array(hp["eye_centre"])          # the hook's origin = the head's centre
    # the wire: the hook eye -> the apex -> the R loop round the apex -> back over the top to the upper arm's end
    Re = w.get("loop_id", 2.0) / 2 + r
    lc = np.array([0, 0, Re])
    # the loop: from its back-bottom forwards under, up the front, back over the top (angle from the apex, down)
    loop = arc_points(lc, (0, 0, -1), (0, 1, 0), Re, math.radians(-25), math.radians(-335), 70)
    lower = np.array([E + (loop[0] - E) * q for q in np.linspace(0, 1, 30)])
    upper = np.array([loop[-1] + (U - loop[-1]) * q for q in np.linspace(0, 1, 40)])
    dU = U / np.linalg.norm(U)
    eye_c = U + dU * (Re + 0.2)
    ring_end = arc_points(eye_c, -dU, np.cross(np.array([1.0, 0, 0]), dU), Re, math.radians(15),
                          2 * math.pi - math.radians(30), 50)
    path, joints = join(lower, loop, upper, ring_end)
    path = smooth_joins(path, joints, wd * 1.2, step=wd / 4)
    wire = tube(path, r, 12, caps=("round", "round"))
    wire.mat, wire.name = "steel_wire", "Wire"
    root = asm.node("Lure")
    model = asm.node("Model", root, (0, 0, 0))
    asm.frame = model
    asm.node("Wire", model, (0, 0, 0), None, [wire], {"wire_mm": wd, "status": "S"})
    tow = lc + np.array([0, 0, Re - r])
    asm.nodes[model]["t"] = -tow
    asm.point("LineTie", model, tow)
    # head: lead from the weight left over
    kz = hd.get("kz", 1.25)
    v = (spec["weight_g"] - spec.get("hardware_mass_g", 3.0)) * 1000.0 / DENSITY["lead"]
    R = (3 * v / (4 * math.pi * kz)) ** (1 / 3)
    head, z_end = _lead_head(R, kz, hd.get("collar_r", 0.3 * R), hd.get("collar_len", 6.0), "lead_paint")
    asm.node("Head", model, hook_o, None, [head],
             {"diameter_mm": 2 * R, "length_mm": 2 * kz * R, "status": "P: from %g g less %.1f g of hardware" % (
                 spec["weight_g"], spec.get("hardware_mass_g", 3.0)), "lod_rebuild": True})
    asm.node("JigHook", model, hook_o, None, hook.meshes, {"size": spec["hook"]["size"], "status": "S"})
    asm.point("HookPoint", model, hook_o + np.array(hp["point_tip"]))
    _head_eyes(asm, model, hook_o, R, kz, hd.get("eye_angle", 50), hd.get("eye_elev", 12), hd.get("eye_d", 0.5 * R))
    # skirt on the collar
    sk = spec["skirt"]
    zc = -kz * R * 0.82 - 1.0
    sp = hw.skirt(hd.get("collar_r", 0.3 * R), sk["length"], sk.get("strands", 56), sk.get("width", 0.9),
                  sk.get("thick", 0.3), sk.get("flare_deg", 12.0), sk.get("sag", 0.1), sk.get("band", 2.6),
                  seed=spec.get("seed", 1))
    asm.node("Skirt", model, hook_o + np.array([0, 0, zc]), None, sp.meshes,
             {"skinned_hint": "strands sway: a cloth or bone chain in the engine", "lod_rebuild": True, **sp.info})
    # the Colorado blade on its clevis, a brass bead in front and behind, on the upper arm
    b2 = spec["blade2"]
    s_at = b2.get("at", 0.62)
    P = U * s_at
    fwd = -dU                                              # local +Z = towards the apex
    Rs = np.stack([np.array([1.0, 0, 0]), np.cross(fwd, np.array([1.0, 0, 0])), fwd], 1)
    cl = spec["clevis"]
    spin = asm.add_body("BladeSpin", model, Rs, P, [], {"joint": "spin", "axis": [0, 0, 1],
                                                      "note": "rotates about the arm while retrieved"})
    asm.joints.append({"node": "BladeSpin", "type": "spin", "axis": [0, 0, 1], "parent": "Model"})
    cm, hole_at = hw.clevis(wd, cl["width"], cl["thick"], cl["reach"], cl["span"])
    asm.node("Clevis", spin, (0, 0, 0), None, [cm])
    f = math.radians(pose(spec).get("blade_flare_deg", 30.0))
    sdir = np.array([0, math.sin(f), -math.cos(f)])
    nin = np.array([0, -math.cos(f), -math.sin(f)])
    Rb = np.stack([np.cross(-sdir, nin), -sdir, nin], 1)
    bp2 = blade_part(b2, "Blade2")
    bn = asm.node("Blade2", spin, hole_at + np.array([0, 0.25, 0]), Rb, bp2.meshes,
                  {"joint": "hinge", "axis": [1, 0, 0], "flare_rest_deg": math.degrees(f), "lod_rebuild": True})
    asm.joints.append({"node": "Blade2", "type": "hinge", "axis": [1, 0, 0], "parent": "BladeSpin"})
    asm.point("Blade2Hole", bn, (0, 0, 0))
    bd = spec.get("bead_d", 3.2)
    for nm, dz in (("BeadFront", cl["span"] / 2 + 0.3 + bd / 2), ("BeadBack", -cl["span"] / 2 - 0.3 - bd / 2)):
        prof = lb.smooth_profile([(r + 0.05, dz + bd / 2), (bd * 0.36, dz + bd * 0.44), (bd / 2, dz),
                                  (bd * 0.36, dz - bd * 0.44), (r + 0.05, dz - bd / 2)], 16)
        prof, nseg = turned_lod(prof, 48)
        asm.node(nm, spin, (0, 0, 0), None, [lb.revolve_mesh(prof, nseg, "brass_polished", nm)])
    # the willow blade on a split ring at the upper arm's end
    far = eye_c + dU * (Re - r)
    end = asm.node("ArmEnd", model, far, None, [])
    parts = [hw.split_ring(spec["ring"]), blade_part(spec["blade"])]
    idx = asm.chain(end, (0, 0, 0), (1, 0, 0), down_vec(pose(spec).get("blade_trail_deg", 84.0)), parts, "Blade")
    asm.point("BladeHole", idx[-1], (0, 0, 0))
    asm.point("CentreOfBody", model, hook_o)
    asm.notes.append("wire %.2f mm, arms %.0f / %.0f mm; head %.2f x %.2f mm (P); hook %s; skirt %d strands %.0f mm; "
                     "blades %s %.0f + %s %.0f mm" % (wd, w["lower"], w["upper"], 2 * R, 2 * kz * R,
                                                      spec["hook"]["size"], sp.info["strands"], sk["length"],
                                                      spec["blade"]["outline"], spec["blade"]["length"],
                                                      b2["outline"], b2["length"]))
    return asm


# ------------------------------------------------------------------ hollow-body frog

def frog(spec):
    """A hollow-body frog (weedless topwater): a thin-walled soft body (hollow: its mass is the shell's, given in the
    spec), a double hook whose shank runs inside along the belly from the line eye at the nose, whose bends leave
    the body at its rear and whose points curve forwards lying on the back either side, 3D eyes, and two bunches of
    silicone strands as the legs. Root origin = the line eye's tow point."""
    asm = Assembly(spec)
    sb = spec["body"]
    body = lb.SoftBody(sb["length"], sb["stations"], nose_round=sb.get("nose_round", 0.08),
                       tail_round=sb.get("tail_round", 0.1))
    L = body.L
    root = asm.node("Lure")
    hk = spec["hook"]
    d = hk["wire_d"]
    r = d / 2
    # the line eye out of the nose (a ring in the YZ plane)
    top0, bot0, _, _ = body.sizes(np.array([0.03]))
    y_eye = 0.5 * (top0[0] + bot0[0])
    Re = hk.get("eye_id", 2.4) / 2 + r
    ec = np.array([0, y_eye, body.nose_z + Re + 0.6])
    tow = ec + np.array([0, 0, Re - r])
    model = asm.node("Model", root, -tow)
    asm.frame = model
    asm.point("LineTie", model, tow)
    nu, nv = (260, 96) if not LOD_REBUILD else soft_lod_size(L)[:2]
    asm.node("Body", model, (0, 0, 0), None, [body.mesh(nu, nv, mat="soft_hollow", name="Body")],
             {"hollow": True, "wall_mm": sb.get("wall", 0.9), "lod_rebuild": True, "lod_normal_from_master": True})
    asm.mass_parts.append(("body", "hollow soft shell: %.1f g (S, not computed)" % sb.get("shell_mass_g", 6.0)))
    # the double hook, one path per side mirrored in X
    t_bend = hk.get("bend_t", 0.92)
    zb = body.nose_z - t_bend * L
    tb_, bb_, hwb, _ = body.sizes(np.array([t_bend]))
    y_sh = bb_[0] * 0.45
    paths = []
    for sgn in (1.0, -1.0):
        # angle 0 = the ring's bottom, 90 deg its front: round from the back-bottom over the front to the back-top
        eye = arc_points(ec, (0, -1, 0), (0, 0, 1), Re, math.radians(-75), math.radians(255), 50)
        xo = sgn * hk.get("split", 1.2)
        shank = np.array([[0, y_eye, body.nose_z + 0.2], [0, y_sh, body.nose_z - 0.18 * L],
                          [xo, y_sh, zb + 3.0], [xo, y_sh, zb]])
        rho = hk["gap"] / 2
        # the bend out of the rear and up behind the body, then forward over the back's side
        a = np.linspace(0, math.pi, 30)
        xs = sgn * (hk.get("split", 1.2) + (hk["spread"] - hk.get("split", 1.2)) * (1 - np.cos(a)) / 2)
        bend = np.stack([xs, y_sh + (1 - np.cos(a)) * rho * 1.15, zb - rho * np.sin(a) * 1.4], 1)
        # the point leg: lies on the back at phi ~ +-0.5 rad, from the bend forwards to point_t
        ts = np.linspace(t_bend - 0.02, hk.get("point_t", 0.58), 14)
        leg = []
        for tt in ts:
            ph = hk.get("phi", 0.55) if sgn > 0 else 2 * math.pi - hk.get("phi", 0.55)
            pp = body.point(tt, ph)
            nn = body.normal(tt, ph)
            leg.append(pp + nn * (r + 0.15))
        leg = np.array(leg)
        path, joints = join(eye, shank, bend, leg) if sgn > 0 else join(shank, bend, leg)
        path = smooth_joins(path, joints, d * 1.6, step=d / 4)
        # taper to a needle point over the last 2.6 wire diameters
        sarc = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))])
        lp = 2.6 * d
        rr = np.where(sarc > sarc[-1] - lp, r * np.clip((sarc[-1] - sarc) / lp, 0.02, 1) ** 0.75, r)
        paths.append(tube(path, rr, 12, caps=("flat", "point")))
        asm.point("HookPoint" + ("L" if sgn > 0 else "R"), model, path[-1])
    hm = merge(paths, hk.get("mat", "hook_black_nickel"), "DoubleHook")
    asm.node("DoubleHook", model, (0, 0, 0), None, [hm], {"size": hk.get("size", "3/0"), "status": "S"})
    e = spec["eye"]
    if e.get("mound"):
        # a frog's eyes sit on raised mounds of the moulded skin: a flattened ellipsoid of the body's plastic
        # under each eye, half sunk into the head
        mr = e["diameter"] * e["mound"] / 2
        for sgn in (1.0, -1.0):
            phi = body.phi_at_height(e["t"], e["h"])
            phi = phi if sgn > 0 else 2 * math.pi - phi
            pe, ne = body.point(e["t"], phi), body.normal(e["t"], phi)
            z = ne
            x = np.array([0, 0, 1.0]) - z * z[2]
            x /= np.linalg.norm(x)
            Rm = np.stack([x, np.cross(z, x), z], 1)
            prof = [(mr * math.sin(q), mr * 0.62 * math.cos(q))
                    for q in np.linspace(0, math.pi, 24 if not LOD_REBUILD else 7)]
            prof[0] = (0.0, prof[0][1])
            prof[-1] = (0.0, prof[-1][1])
            mm = lb.revolve_mesh(prof, 48 if not LOD_REBUILD else 12, "soft_hollow", "EyeMound")
            mm.V = mm.V @ Rm.T + (pe - ne * mr * 0.2)
            asm.node("EyeMound" + ("L" if sgn > 0 else "R"), model, (0, 0, 0), None, [mm],
                     {"lod_rebuild": True, "lod_normal_from_master": True})
    # on a mound the eye stands out of the mound's top (its top is 0.42 mr over the skin)
    place_eyes(asm, model, body, e["t"], e["h"], e["diameter"],
               sink=e.get("sink", 0.3) - (0.42 * mr if e.get("mound") else 0.0))
    # legs: two bunches of silicone strands from the rear corners, splayed outwards (each its own node, pivot at the
    # body: sway or kick in the engine)
    lg = spec["legs"]
    tl, bl, hl, _ = body.sizes(np.array([0.9]))
    a_sp = math.radians(lg.get("splay_deg", 22.0))
    for sgn, side in ((1.0, "L"), (-1.0, "R")):
        sp = hw.skirt(lg.get("collar_r", 1.3), lg["length"], max(6, lg.get("strands", 24) // 2), lg.get("width", 1.0),
                      lg.get("thick", 0.35), lg.get("flare_deg", 9.0), lg.get("sag", 0.03), lg.get("band", 1.5),
                      seed=spec.get("seed", 1) + (0 if sgn > 0 else 7), name="Leg" + side)
        zax = np.array([-sgn * math.sin(a_sp), 0.0, math.cos(a_sp)])
        yax = np.array([0.0, 1.0, 0.0])
        xax = np.cross(yax, zax)
        Rl = np.stack([xax, yax, zax], 1)
        pos = (sgn * hl[0] * lg.get("corner", 0.55), 0.5 * (tl[0] + bl[0]) + lg.get("dy", 0.0) * L,
               body.nose_z - lg.get("root_t", 0.9) * L)
        asm.node("Leg" + side, model, pos, Rl, sp.meshes,
                 {"skinned_hint": "strands sway: a cloth or bone chain in the engine", "joint": "hinge",
                  "lod_rebuild": True, **sp.info})
    asm.point("CentreOfBody", model, (0, 0, body.nose_z - 0.45 * L))
    asm.notes.append("frog body %.1f mm (hollow, wall %.1f mm, shell %.1f g S); double hook %s, wire %.2f mm; legs %d "
                     "strands %.0f mm" % (L, sb.get("wall", 0.9), sb.get("shell_mass_g", 6.0), hk.get("size", "3/0"), d,
                                         2 * sp.info["strands"], lg["length"]))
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
    body, kind = _soft_body(asm, model, spec["soft_body"], zb - 0.4)
    asm.point("CentreOfBody", model, (0, 0, body.nose_z - 0.35 * body.L))
    asm.notes.append("jig head ball %.2f mm (%s); soft body %.1f mm + %s tail" % (D, d_status, body.L, kind))
    return asm


def _soft_body(asm, model, sb, nose_z):
    """The soft bait of a jig or an offset-head rig: body (nose at nose_z, running along -Z), its tail (paddle,
    curl, craw appendages or none) and the tail bones. Returns (SoftBody, tail kind)."""
    # LOD2-3: rebuilt at a low resolution without the moulded rings (rows that coarse alias them into lumps); the
    # rings come back in the normal map baked from the master
    tail = sb.get("tail") or dict(sb["paddle"], kind="paddle")
    kind = tail["kind"]
    body = lb.SoftBody(sb["length"], sb["stations"], rings=None if LOD_REBUILD else sb.get("rings"),
                       nose_round=sb.get("nose_round", 0.03),
                       tail_round=sb.get("tail_round", 0.03) if kind == "none" else 0.0)
    body.nose_z = nose_z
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
        # no tail: the body tapers to its own rounded end (a straight-tail worm; a craw's head, claws added below)
        pts.append(np.array([0, 0, zt]))
    soft = asm.node("SoftBody", model, (0, 0, 0), None, [merge(parts, "soft_plastic", "SoftBody")],
                    {"skinned": True, "lod_rebuild": True, "lod_normal_from_master": True})
    if kind == "craw":
        craw_parts(asm, model, body, tail)
    for k in range(len(pts) - 1):
        asm.bones.append({"name": "Tail%d" % k, "parent": "Tail%d" % (k - 1) if k else None, "node": "SoftBody",
                          "head": [float(v) for v in pts[k]], "tail": [float(v) for v in pts[k + 1]]})
    asm.point("Nose", model, (0, 0, nose_z))
    return body, kind


def craw_parts(asm, model, body, cw):
    """A soft craw's appendages at the body's rear end (rigged on a jig the craw trails tail first): two claws on
    thin arms (each its own node pivoting at the shoulder), three pairs of walking legs under the thorax and two long
    antennae (each a node pivoting at its root). Sizes in the craw spec (mm)."""
    L = body.L
    z_end = body.nose_z - L
    top, bot, hw_, _ = body.sizes(np.array([cw.get("shoulder_t", 0.9)]))
    yc = 0.5 * (top[0] + bot[0])
    zs = body.nose_z - cw.get("shoulder_t", 0.9) * L
    lo = LOD_REBUILD
    nu, nv = (max(10, int(60 * TESS)), max(8, int(40 * TESS ** 0.6))) if lo else (90, 48)
    for side, sgn in (("L", 1.0), ("R", -1.0)):
        sh = np.array([sgn * hw_[0] * 0.55, yc, zs])
        spread = math.radians(cw.get("spread_deg", 24.0))
        d = np.array([sgn * math.sin(spread), -0.05, -math.cos(spread)])
        d /= np.linalg.norm(d)
        # frame: local -Z along the arm, local Y up
        zl = -d
        xl = np.cross(np.array([0, 1.0, 0]), zl)
        xl /= np.linalg.norm(xl)
        Rm = np.stack([xl, np.cross(zl, xl), zl], 1)
        al, ar = cw["arm_len"], cw["arm_r"]
        arm = tube(np.array([[0, 0, 1.0], [0, 0, -al * 0.5], [0, 0, -al]]), np.array([ar, ar * 0.85, ar * 0.95]),
                   12, caps=("round", None))
        # the claw: a flat lobe (the palm) splitting into two tapered fingers
        Lc, Wc, Tc = cw["claw_len"], cw["claw_w"], cw["claw_thick"]
        palm = lb.SoftBody(Lc * 0.62, [[0.0, 0.55, -0.55, 0.5, 2.2], [0.25, 0.9, -0.9, 1.0, 2.4],
                                       [0.7, 0.8, -0.8, 1.0, 2.6], [1.0, 0.55, -0.55, 0.85, 2.4]],
                           nose_round=0.12, tail_round=0.0)
        # stations are in units of the length: rescale the half width / height to the claw's own
        palm.top *= (Tc / 2) / (Lc * 0.62)
        palm.bot *= (Tc / 2) / (Lc * 0.62)
        palm.hw *= (Wc / 2) / (Lc * 0.62)
        palm.nose_z = -al + 0.6
        pm = palm.mesh(nu, nv, mat="soft_plastic", name="Claw")
        fingers = []
        zf = palm.nose_z - palm.L + 0.5
        for fs, ins in ((1, 0.55), (-1, 0.45)):
            fl = Lc * (0.42 if fs > 0 else 0.36)
            xs = fs * Wc * 0.22
            P = np.array([[xs + fs * 0.15 * Wc * math.sin(math.pi * q * 0.8) - fs * 0.18 * Wc * q ** 2, 0,
                           zf - fl * q] for q in np.linspace(0, 1, 14)])
            rr = np.array([Wc * 0.2 * (1 - 0.8 * q ** 1.2) + 0.15 for q in np.linspace(0, 1, 14)])
            f = tube(P, rr, 12, caps=(None, "round"))
            f.V[:, 1] *= Tc / (2 * rr.max())
            fingers.append(f)
        claw = merge([arm, pm] + fingers, "soft_plastic", "Claw" + side)
        asm.add_body("Claw" + side, model, Rm, sh, [claw],
                     {"joint": "flex", "pivot": "shoulder", "note": "soft plastic: sways in the flow",
                      "lod_rebuild": False})
        # walking legs: three pairs under the thorax, splayed out and down
        for k in range(3):
            tl = cw.get("legs_t", [0.62, 0.7, 0.78])[k]
            tp_, bt_, hwl, _ = body.sizes(np.array([tl]))
            root = np.array([sgn * hwl[0] * 0.6, 0.5 * (tp_[0] + bt_[0]) - 0.4 * (tp_[0] - bt_[0]) * 0.5,
                             body.nose_z - tl * L])
            ll = cw["leg_len"] * (1 - 0.12 * k)
            P = np.array([root + np.array([sgn * ll * q, -ll * 0.35 * math.sin(math.pi * q * 0.9), -ll * 0.4 * q])
                          for q in np.linspace(0, 1, 10)])
            lm = tube(P, np.linspace(cw["leg_r"], cw["leg_r"] * 0.45, 10), 8, caps=(None, "round"))
            lm.mat, lm.name = "soft_plastic", "Leg"
            asm.node("Leg%s%d" % (side, k + 1), model, (0, 0, 0), None, [lm], {"pivot": "root", "joint": "flex"})
        # antenna
        ant_l = cw["antenna_len"]
        root = np.array([sgn * hw_[0] * 0.25, yc + 0.3 * (top[0] - yc), z_end + 1.0])
        P = np.array([root + np.array([sgn * ant_l * (0.25 * q + 0.08 * math.sin(math.pi * q * 2)),
                                       ant_l * 0.08 * math.sin(math.pi * q), -ant_l * q]) for q in
                      np.linspace(0, 1, 24)])
        am = tube(P, np.linspace(cw["antenna_r"], cw["antenna_r"] * 0.35, 24), 8, caps=(None, "round"))
        am.mat, am.name = "soft_plastic", "Antenna"
        asm.node("Antenna" + side, model, (0, 0, 0), None, [am], {"pivot": "root", "joint": "flex"})
    asm.notes.append("craw: claws %.0f mm on %.0f mm arms, legs %.0f mm, antennae %.0f mm" % (
        cw["claw_len"], cw["arm_len"], cw["leg_len"], cw["antenna_len"]))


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


# ------------------------------------------------------------------ offset jig head (sold on its own)

def _head_size(h):
    """An offset head's lead: (radius, length / diameter) from its weight and shape."""
    kz = {"round": 1.0, "football": 1.4, "egg": 1.2}[h["head"].get("shape", "round")]
    v = (h["weight_g"] - h["hook"].get("hook_mass_g", 0.5)) * 1000.0 / DENSITY["lead"]
    return (3 * v / (4 * math.pi * kz)) ** (1 / 3), kz


def _offset_head_parts(asm, model, h, size, drop):
    """Hook, lead head, painted eyes and keeper of an offset jig head in the model frame (the hook's eye at the
    origin, line along +Z). h = {weight_g, head, hook, keeper}. Returns (hook points, head radius, kz, head centre z,
    keeper front z, keeper rear z, neck)."""
    hd = h["head"]
    Ls, gap, d, eye_in, _ = hw.OFFSET_HOOKS[size]
    R, kz = _head_size(h)
    kp = h.get("keeper", {"length": 5.0, "turns": 2.5, "wire_d": 0.45, "radius": 1.7})
    neck = 2 * kz * R + kp["length"] + 1.5
    hook, hp = hw.offset_hook(size, drop=drop, mat=h["hook"].get("mat", "hook_black_nickel"), neck=neck)
    eye = np.array(hp["eye"])
    asm.point("LineTie", model, eye)
    asm.node("OffsetHook", model, (0, 0, 0), None, hook.meshes, {"size": size, "drop_mm": drop, "status": "S"})
    asm.point("HookPoint", model, np.array(hp["point_tip"]))
    # the head: an ellipsoid of revolution about the neck (z), its nose just behind the eye ring's middle
    r_w = d / 2
    Re = eye_in / 2 + r_w
    zc_eye = -r_w
    z_nose = zc_eye - Re * 0.55
    zc = z_nose - kz * R
    n_prof = 48
    prof = [(R * math.sin(a), zc + kz * R * math.cos(a)) for a in np.linspace(0, math.pi, n_prof)]
    prof[0] = (0.0, prof[0][1])
    prof[-1] = (0.0, prof[-1][1])
    segs = 96
    if LOD_REBUILD:
        prof = lb.resample_profile(prof, max(8, int(round(48 * TESS ** 0.6))))
        segs = max(12, int(round(96 * TESS ** 0.7)))
    head = lb.revolve_mesh(prof, segs, hd.get("mat", "lead_paint"), "Head")
    asm.node("Head", model, (0, 0, 0), None, [head], {"diameter_mm": 2 * R, "length_mm": 2 * kz * R,
                                                       "status": "P: from %g g of lead" % h["weight_g"],
                                                       "lod_rebuild": True})
    # painted eyes (round and egg heads): discs on the surface, the local radius of curvature ~ R
    if hd.get("eyes", True):
        for side, sgn in (("L", 1), ("R", -1)):
            a = math.radians(hd.get("eye_angle", 55))
            el = math.radians(hd.get("eye_elev", 20))
            dirn = np.array([sgn * math.sin(a) * math.cos(el), math.sin(el), math.cos(a) * math.cos(el)])
            # the ray from the centre to the ellipsoid along dirn, the surface normal there
            s = 1.0 / math.sqrt((dirn[0] ** 2 + dirn[1] ** 2) / R ** 2 + dirn[2] ** 2 / (kz * R) ** 2)
            p = np.array([0, 0, zc]) + dirn * s
            n = np.array([(p[0]) / R ** 2, p[1] / R ** 2, (p[2] - zc) / (kz * R) ** 2])
            n /= np.linalg.norm(n)
            x = np.cross(np.array([0, 1.0, 0]), n)
            x /= np.linalg.norm(x)
            Rm = np.stack([x, np.cross(n, x), n], 1)
            er = hd.get("eye_d", 0.42 * R) / 2
            asm.add_body("HeadEye" + side, model, Rm, p - n * 0.03,
                         [_cap_disc(er, R, 0.0, "lead_eye"), _cap_disc(er * 0.5, R, 0.035, "eye_pupil")])
    # the keeper: a wire corkscrew round the neck behind the head
    z0k = zc - kz * R - 0.3
    turns, kr, kw = kp["turns"], kp.get("radius", 1.7), kp.get("wire_d", 0.45)
    n = max(24, int((96 if not LOD_REBUILD else 40) * turns / 2.5))
    if TESS < 1.0:      # tube() keeps TESS of the points: at least 8 a turn must survive (with 3 the corkscrew
        n = max(n, int(math.ceil(8 * turns / TESS)))     # folded into a flat zigzag on LOD2-3)
    ang = np.linspace(0, 2 * math.pi * turns, n)
    hel = np.stack([kr * np.cos(ang), kr * np.sin(ang), z0k - kp["length"] * ang / ang[-1]], 1)
    # its front end runs into the lead
    hel = np.vstack([[0.0, kr * 0.4, z0k + 1.2], hel])
    km = tube(hel, kw / 2, 8 if LOD_REBUILD else 12, caps=("flat", "round"))
    km.mat = "steel_wire"
    km.name = "Keeper"
    asm.node("Keeper", model, (0, 0, 0), None, [km], {"turns": turns, "status": "S"})
    asm.point("Keeper", model, (0, 0, z0k - kp["length"]))
    return hp, R, kz, zc, z0k, z0k - kp["length"], neck


def offset_head(spec):
    """An offset jig head as sold on its own (for weedless soft baits): a lead head (round or football) cast on the
    neck of an offset (EWG) hook, the eye standing out of the head's nose, a wire corkscrew keeper behind the head
    (the soft bait is screwed onto it), then the hook's Z-bend, shank, bend and point. Root origin = the eye's front
    (pt_LineTie); pt_Keeper = the keeper's rear end (where the bait's nose sits), pt_HookPoint. A soft bait rigged
    on it: family softbait_offset."""
    asm = Assembly(spec)
    size = spec["hook"]["size"]
    drop = spec["hook"].get("drop", 0.45 * hw.OFFSET_HOOKS[size][1])
    _, hp0 = hw.offset_hook(size, drop=drop, neck=1.0)
    root = asm.node("Lure")
    model = asm.node("Model", root, -np.array(hp0["eye"]))
    asm.frame = model
    hp, R, kz, zc, z0k, zk1, neck = _offset_head_parts(asm, model, spec, size, drop)
    asm.point("CentreOfBody", model, (0, 0, zc))
    asm.notes.append("%s head %.2f x %.2f mm (P: %g g of lead); offset hook %s, neck %.1f mm, drop %.1f mm; keeper "
                     "%.1f turns" % (spec["head"].get("shape", "round"), 2 * R, 2 * kz * R, spec["weight_g"], size,
                                     neck, drop, spec.get("keeper", {}).get("turns", 2.5)))
    return asm


OFFSET_ORDER = ("#4", "#2", "#1", "1/0", "2/0", "3/0", "4/0")


def softbait_offset(spec):
    """A soft bait rigged weedless on an offset jig head (główka offsetowa): the bait's nose is screwed onto the
    head's keeper against the lead, the hook's Z-bend sits in the nose, the shank runs along the inside of the belly,
    the bend turns up through the body and the point lies just under the back's skin (skin-hooked: weedless). When
    the bait is thinner than the hook's gap the point comes out through the back and lies on it (Texposed); the note
    says which. The hook size: spec offset_head/hook/size, or "auto" = the largest offset hook whose bend stays within
    bend_share (0.9) of the body's length (hook bigger = better hook-up, but its bend must stay in the body). Any
    soft body of softbait_jig (paddle, curl, craw, none). Root origin = the hook's eye (pt_LineTie); pt_Keeper (the
    keeper's rear end) and pt_Nose (the bait's nose) give the joint of the two products."""
    asm = Assembly(spec)
    h = spec["offset_head"]
    sb = spec["soft_body"]
    R, kz = _head_size(h)
    probe = lb.SoftBody(sb["length"], sb["stations"])
    L = probe.L

    def layout(size, drop):
        Ls, gap, d, eye_in, _ = hw.OFFSET_HOOKS[size]
        kp = h.get("keeper", {"length": 5.0})
        neck = 2 * kz * R + kp["length"] + 1.5
        _, hp = hw.offset_hook(size, drop=drop, neck=neck)
        r_w = d / 2
        Re = eye_in / 2 + r_w
        nose_z = -r_w - Re * 0.55 - 2 * kz * R - 0.2      # against the head's back
        return hp, nose_z

    def span(nose_z, z0, z1, n=24):
        """top and belly (y) of the body between z0 and z1 (model frame)"""
        tt = np.clip((nose_z - np.linspace(z0, z1, n)) / L, 0.0, 1.0)
        top_, bot_, _, _ = probe.sizes(tt)
        return top_, bot_

    def fits(size):
        """(bend's place as a share of the body, the hook's gap + wire over the body's least depth along the point
        leg (tip to bend))"""
        Ls, gap, d, _, _ = hw.OFFSET_HOOKS[size]
        hp, nose_z = layout(size, 0.4 * gap)
        top_, bot_ = span(nose_z, hp["point_tip"][2], hp["bend_back"][2])
        return (nose_z - hp["bend_back"][2]) / L, (gap + d) / max(float(np.min(top_ - bot_)), 1e-3)

    share = h.get("bend_share", 0.9)
    size = h["hook"]["size"]
    if size == "auto":
        # the largest hook whose bend stays in the body and whose gap is at most the body's depth + 20 % along the
        # point leg (the point then pokes out at most a little: Texposed); else the smallest that fits the length
        fl = [(s,) + fits(s) for s in OFFSET_ORDER]
        ok = [s for s, b_, g_ in fl if b_ <= share and g_ <= h.get("gap_share", 1.2)]
        ok_len = [s for s, b_, g_ in fl if b_ <= share]
        size = ok[-1] if ok else (ok_len[0] if ok_len else OFFSET_ORDER[0])
    Ls, gap, d, _, _ = hw.OFFSET_HOOKS[size]
    # the drop: the point leg under the back (0.5 mm of plastic over the tip, the leg lying under the back's lowest
    # place), the shank inside the belly all the way to the bend
    hp, nose_z = layout(size, 0.4 * gap)
    k = hp["point_tip"][1] + 0.4 * gap               # point height above the shank
    top_l, _ = span(nose_z, hp["point_tip"][2], hp["bend_back"][2])
    _, bot_s = span(nose_z, nose_z - 0.5 * (nose_z - hp["bend_back"][2]), hp["bend_back"][2] - 0.4 * gap)
    drop = k - (float(np.min(top_l)) - 0.5)
    drop_max = -float(np.max(bot_s)) - d / 2 - 0.25
    drop = max(1.0, min(drop, drop_max))
    root = asm.node("Lure")
    hp, nose_z = layout(size, drop)
    model = asm.node("Model", root, -np.array(hp["eye"]))
    asm.frame = model
    hp, Rh, kz, zc, z0k, zk1, neck = _offset_head_parts(asm, model, h, size, drop)
    body, kind = _soft_body(asm, model, sb, nose_z)
    t_tip = (nose_z - hp["point_tip"][2]) / body.L
    top_tip = float(body.sizes(np.array([t_tip]))[0][0])
    out = hp["point_tip"][1] - top_tip
    rig = "Texposed: the point %.1f mm out of the back" % out if out > 0 else \
        "skin-hooked: the point %.1f mm under the back" % -out
    asm.point("CentreOfBody", model, (0, 0, nose_z - 0.35 * body.L))
    asm.notes.append("offset head %.2f mm (P: %g g of lead), hook %s (%s), drop %.1f mm, bend at %.0f %% of the "
                     "body; soft body %.1f mm + %s tail; %s" % (2 * Rh, h["weight_g"], size,
                                                               "auto" if h["hook"]["size"] == "auto" else "given",
                                                               drop, 100 * (nose_z - hp["bend_back"][2]) / body.L,
                                                               body.L, kind, rig))
    spec["offset_head"]["hook_used"] = size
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
            "softbait_jig": softbait_jig, "softbait_texas": softbait_texas, "softbait_offset": softbait_offset}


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
BUILDERS["offset_head"] = offset_head
BUILDERS["tailspinner"] = tailspinner
BUILDERS["bladebait"] = bladebait
BUILDERS["spinnerbait"] = spinnerbait
BUILDERS["frog"] = frog

"""Project Precision, the angler V0.5: the core of the fishing animations (numpy + scipy, no Blender).

The skeleton is the angler's own (V0.1/V0.2 GLB: the game's 65 bones), read with tools/assets/rig_qa.py's Model.
Everything here is in the angler GLB's world frame (glTF: +Y up, the figure faces +Z, its left is +X), metres.

Pieces:
  Rig         the skeleton: rest locals, forward kinematics, a pose = local rotations + the pelvis translation,
              skinning of any vertex subset (glTF LBS, as Unity does)
  two-bone IK arms and legs: hinge = the lower bone's local X (measured from the game's 23 animations: elbow, knee and
              finger flexion all turn about +X), a pole point for the elbow/knee, swing-twist split of the hand's twist
              between forearm and wrist
  Surface     triangle mesh distance: nearest triangles from a KD-tree of centroids, exact point-triangle distance,
              signed by the nearest triangle's outward normal (closed B-rep tessellations of the factory rod and reel)
  Equipment   the factory rod (rod_spin_270_bench, Seg0..Seg9 bend joints, ReelMount) and the factory reel
              (reel_spin_3000: Body, Spool + DragKnob, Rotor, Bail on the rotor, Crank + free-turning knob) posed by
              the reel's own gear: rotor = -ratio x crank (clockwise seen from the front), spool stroke
              (s - 0.5) x stroke with s = (1 - cos theta)/2, bail open x open_angle about BailPivot's X.
              theta > 0 = the crank turning FORWARDS (the knob's top moves towards the rod tip).
  fingers     curl to contact: each phalanx closes (bisection on its flexion) until the finger's skin is CONTACT_MM
              off the obstacles (or a joint limit), proximal first
"""
import json
import os
import sys

import numpy as np
from scipy.spatial import cKDTree
from scipy.spatial.transform import Rotation

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.environ.get("ANIM_ROOT") or os.path.normpath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools", "assets"))
import quaternius as qt  # noqa: E402
import rig_qa as rq  # noqa: E402

FINGERS = ("thumb", "index", "middle", "ring", "pinky")
SKIP_MESHES = ("Eyes", "Brows", "Lashes", "Hair", "Teeth", "Tongue")


# ------------------------------------------------------------------ small geometry
def unit(v):
    v = np.asarray(v, np.float64)
    n = np.linalg.norm(v, axis=-1, keepdims=True)
    return v / np.maximum(n, 1e-12)


def rot(axis, ang):
    return Rotation.from_rotvec(unit(axis) * ang).as_matrix()


def frame(y, x_hint):
    """Rotation whose columns are x, y, z with y exactly along `y` and x as close to `x_hint` as allowed."""
    y = unit(y)
    x = np.asarray(x_hint, np.float64) - np.dot(x_hint, y) * y
    if np.linalg.norm(x) < 1e-9:
        x = np.cross(y, [0.0, 0.0, 1.0]) if abs(y[2]) < 0.9 else np.cross(y, [1.0, 0.0, 0.0])
    x = unit(x)
    return np.column_stack([x, y, np.cross(x, y)])


def slerp_m(A, B, t):
    """Rotation-matrix slerp."""
    d = Rotation.from_matrix(A.T @ B).as_rotvec()
    return A @ Rotation.from_rotvec(d * t).as_matrix()


def twist_about(Rm, axis):
    """Twist angle of rotation Rm about `axis` (swing-twist decomposition)."""
    q = Rotation.from_matrix(Rm).as_quat()      # x y z w
    p = np.dot(q[:3], axis)
    return 2.0 * np.arctan2(p, q[3])


def smooth(t):
    t = np.clip(t, 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def smoother(t):
    t = np.clip(t, 0.0, 1.0)
    return t * t * t * (t * (6.0 * t - 15.0) + 10.0)


def M4(R=None, t=None):
    m = np.eye(4)
    if R is not None:
        m[:3, :3] = R
    if t is not None:
        m[:3, 3] = t
    return m


# ------------------------------------------------------------------ the skeleton
SIGNED_CHUNK = 40_000       # points per signed-distance call on the CPU (as anim_gpu.CHUNK on the card)


class Rig:
    def __init__(self, glb):
        self.path = glb
        self.model = rq.Model(glb)
        m = self.model
        self.nodes = m.nodes
        self.n = len(m.nodes)
        self.parent = np.array([m.parent.get(i, -1) for i in range(self.n)])
        self.index = {nd.get("name"): i for i, nd in enumerate(m.nodes)}
        self.rest = [x.copy() for x in m.rest_local]
        # an order where parents come first
        order, seen = [], set()

        def visit(i):
            if i in seen:
                return
            if self.parent[i] >= 0:
                visit(self.parent[i])
            seen.add(i)
            order.append(i)
        for i in range(self.n):
            visit(i)
        self.order = order
        self.joints = m.joints
        self.jnames = m.names
        self.pelvis = self.index["pelvis"]
        self.ibm = m.ibm
        self.meshes = [x for x in m.meshes]
        self.info = m.info
        W = self.world(self.rest)
        self.rest_world = W
        # bone lengths (to the child joint) used by the IK
        self.len = {}
        for side in "lr":
            for a, b in (("upperarm", "lowerarm"), ("lowerarm", "hand"), ("thigh", "calf"), ("calf", "foot")):
                self.len[f"{a}_{side}"] = float(np.linalg.norm(W[self.index[f"{b}_{side}"]][:3, 3] -
                                                               W[self.index[f"{a}_{side}"]][:3, 3]))

    # a pose is a list of 4x4 local matrices (a copy of rest with rotations/translation replaced)
    def pose(self, base=None):
        return [x.copy() for x in (base if base is not None else self.rest)]

    def world(self, local):
        out = [None] * self.n
        for i in self.order:
            p = self.parent[i]
            out[i] = local[i] if p < 0 else out[p] @ local[i]
        return out

    def set_world_rot(self, local, W, name, Rw):
        """Set bone `name`'s local rotation so its world rotation becomes Rw (W = current world list, updated for it
        and NOT for its children: call world() again after a chain of changes)."""
        i = self.index[name]
        Pw = W[self.parent[i]][:3, :3]
        local[i][:3, :3] = Pw.T @ Rw
        W[i] = W[self.parent[i]] @ local[i]

    def skin(self, W, mesh, sub=None):
        """LBS positions (and normals) of a mesh (or the vertex subset `sub`) for world matrices W."""
        mats = np.array([W[ni] @ self.ibm[k] for k, ni in enumerate(self.joints)])
        if sub is not None:
            mesh = {k: mesh[k][sub] for k in ("P", "N", "J", "W")}
        return self.model.posed(mats, mesh)

    def mesh(self, name):
        return next(x for x in self.meshes if x["name"] == name)

    def bone_vertices(self, mesh, bones, share=0.5):
        """Vertices whose summed weight on `bones` is >= share."""
        ids = [self.jnames.index(b) for b in bones if b in self.jnames]
        Wn = mesh["W"] / np.maximum(mesh["W"].sum(1, keepdims=True), 1e-9)
        s = sum(Wn[:, c] * np.isin(mesh["J"][:, c], ids) for c in range(4))
        return np.where(s >= share)[0]


# ------------------------------------------------------------------ IK
def two_bone(rig, local, W, upper, lower, end, target, pole, R_end=None, twist_share=0.5, reach=0.999, twist_ref=None):
    """Place `end`'s joint at `target` (world) bending `lower` about its local X towards the side of `pole`;
    then (R_end given) the end bone's world rotation, `twist_share` of its twist about the forearm taken by `lower`.
    Returns dict(reach=|target-root|/(L1+L2), elbow=world point, clamped=bool)."""
    iu, il, ie = rig.index[upper], rig.index[lower], rig.index[end]
    S = W[iu][:3, 3]
    L1, L2 = rig.len[upper], rig.len[lower]
    d = target - S
    D = np.linalg.norm(d)
    clamped = D > reach * (L1 + L2)
    Dc = min(max(D, abs(L1 - L2) + 1e-4), reach * (L1 + L2))
    u = d / max(D, 1e-9)
    # the elbow on the circle round S->target, towards the pole
    a = (L1 * L1 - L2 * L2 + Dc * Dc) / (2.0 * Dc)
    h = np.sqrt(max(L1 * L1 - a * a, 0.0))
    pv = (pole - S) - np.dot(pole - S, u) * u
    if np.linalg.norm(pv) < 1e-6:
        pv = np.cross(u, [1.0, 0.0, 0.0])
    pv = unit(pv)
    E = S + a * u + h * pv
    T = S + Dc * u
    y_u = unit(E - S)
    f = unit(T - E)
    z_u = f - np.dot(f, y_u) * y_u
    if np.linalg.norm(z_u) < 1e-6:
        # straight arm: keep the bend plane of the pole
        z_u = pv - np.dot(pv, y_u) * y_u
    z_u = unit(z_u)
    x_u = np.cross(y_u, z_u)
    Ru = np.column_stack([x_u, y_u, z_u])
    rig.set_world_rot(local, W, upper, Ru)
    W[il] = W[iu] @ local[il]
    Rl = np.column_stack([x_u, f, np.cross(x_u, f)])
    rig.set_world_rot(local, W, lower, Rl)
    if R_end is not None:
        tw = twist_about(Rl.T @ R_end, np.array([0.0, 1.0, 0.0]))
        if twist_ref is not None:
            # the turn nearest the last frame's (past +-180 deg the share would flip the forearm by half a turn)
            tw = tw + 2.0 * np.pi * np.round((twist_ref - tw) / (2.0 * np.pi))
        Rl2 = Rl @ rot([0.0, 1.0, 0.0], twist_share * tw)
        rig.set_world_rot(local, W, lower, Rl2)
        W[ie] = W[il] @ local[ie]
        rig.set_world_rot(local, W, end, R_end)
    else:
        tw = None
        W[ie] = W[il] @ local[ie]
    return dict(reach=float(D / (L1 + L2)), elbow=E, clamped=bool(clamped), twist=tw)


# ------------------------------------------------------------------ surfaces
def point_triangle(P, A, B, C):
    """Closest points on triangles ABC to points P (all (n,3)); Ericson's region test, vectorised."""
    ab, ac, ap = B - A, C - A, P - A
    d1 = np.einsum("ij,ij->i", ab, ap)
    d2 = np.einsum("ij,ij->i", ac, ap)
    bp = P - B
    d3 = np.einsum("ij,ij->i", ab, bp)
    d4 = np.einsum("ij,ij->i", ac, bp)
    cp = P - C
    d5 = np.einsum("ij,ij->i", ab, cp)
    d6 = np.einsum("ij,ij->i", ac, cp)
    vc = d1 * d4 - d3 * d2
    vb = d5 * d2 - d1 * d6
    va = d3 * d6 - d5 * d4
    denom = np.where(np.abs(va + vb + vc) < 1e-30, 1e-30, va + vb + vc)
    v = vb / denom
    w = vc / denom
    Q = A + ab * v[:, None] + ac * w[:, None]
    # edges and vertices
    m = (d1 <= 0) & (d2 <= 0)
    Q[m] = A[m]
    m2 = (d3 >= 0) & (d4 <= d3)
    Q[m2] = B[m2]
    m3 = (d6 >= 0) & (d5 <= d6)
    Q[m3] = C[m3]
    mab = (vc <= 0) & (d1 >= 0) & (d3 <= 0) & ~m & ~m2
    t = d1 / np.where(np.abs(d1 - d3) < 1e-30, 1e-30, d1 - d3)
    Q[mab] = (A + ab * t[:, None])[mab]
    mac = (vb <= 0) & (d2 >= 0) & (d6 <= 0) & ~m & ~m3
    t = d2 / np.where(np.abs(d2 - d6) < 1e-30, 1e-30, d2 - d6)
    Q[mac] = (A + ac * t[:, None])[mac]
    mbc = (va <= 0) & ((d4 - d3) >= 0) & ((d5 - d6) >= 0) & ~m2 & ~m3
    t = (d4 - d3) / np.where(np.abs((d4 - d3) + (d5 - d6)) < 1e-30, 1e-30, (d4 - d3) + (d5 - d6))
    Q[mbc] = (B + (C - B) * t[:, None])[mbc]
    return Q


def split_long(V, F, max_edge=0.004):
    """Split triangles along their longest edge until no edge is longer than max_edge (T-junctions are fine: the
    surface only answers distance queries). Long thin triangles (a lathe's 0.5 m strips) defeat the centroid search."""
    V = [np.asarray(V, np.float64)]
    F = np.asarray(F, np.int64)
    n = len(V[0])
    for _ in range(40):
        Vc = np.concatenate(V)
        A, B, C = Vc[F[:, 0]], Vc[F[:, 1]], Vc[F[:, 2]]
        e = np.stack([np.linalg.norm(B - A, axis=1), np.linalg.norm(C - B, axis=1), np.linalg.norm(A - C, axis=1)], 1)
        k = e.argmax(1)
        long = e.max(1) > max_edge
        if not long.any():
            break
        Fl = F[long]
        kl = k[long]
        # rotate each long triangle so its longest edge is (0, 1)
        cols = (np.arange(3)[None, :] + kl[:, None]) % 3
        rolled = np.take_along_axis(Fl, cols, 1)
        mid = 0.5 * (Vc[rolled[:, 0]] + Vc[rolled[:, 1]])
        ids = np.arange(n, n + len(mid))
        n += len(mid)
        V.append(mid)
        new = np.concatenate([np.stack([rolled[:, 0], ids, rolled[:, 2]], 1), np.stack([ids, rolled[:, 1], rolled[:, 2]], 1)])
        F = np.concatenate([F[~long], new])
    return np.concatenate(V), F


class Surface:
    """A triangle mesh (in its own frame) for signed distances. Sign: + outside (the nearest triangle's outward
    normal), - inside. K nearest triangles by centroid are tested exactly; within `reach` of the surface only."""

    def __init__(self, V, F, name="", max_edge=0.006):
        self.V, self.F = split_long(V, F, max_edge)
        self.name = name
        A, B, C = self.V[self.F[:, 0]], self.V[self.F[:, 1]], self.V[self.F[:, 2]]
        self.cent = (A + B + C) / 3.0
        n = np.cross(B - A, C - A)
        self.area = 0.5 * np.linalg.norm(n, axis=1)
        self.n = unit(n)
        self.rad = np.max(np.stack([np.linalg.norm(X - self.cent, axis=1) for X in (A, B, C)], 1), 1)
        self.maxrad = float(self.rad.max()) if len(self.rad) else 0.0
        self.tree = cKDTree(self.cent)
        self.lo, self.hi = self.V.min(0), self.V.max(0)

    def _query(self, Pn, kk):
        dist, tri = self.tree.query(Pn, kk)
        if kk == 1:
            tri = tri[:, None]
            dist = dist[:, None]
        n = len(Pn)
        T = tri.reshape(-1)
        Pr = np.repeat(Pn, kk, axis=0)
        Q = point_triangle(Pr, self.V[self.F[T, 0]], self.V[self.F[T, 1]], self.V[self.F[T, 2]])
        e = np.linalg.norm(Pr - Q, axis=1).reshape(n, kk)
        j = e.argmin(1)
        rows = np.arange(n)
        best = e[rows, j]
        Q = Q.reshape(n, kk, 3)
        bestQ = Q[rows, j]
        # sign: the summed normals of every candidate triangle whose closest point is the same point (an edge or a
        # corner is shared by several), so the sign is right on the inside of a sharp edge too
        # (and, away from the surface, every candidate within 2 % of the best distance: at a rim the nearest
        # triangle's own normal can be nearly perpendicular to the way out)
        on = (np.linalg.norm(Q - bestQ[:, None, :], axis=2) < 1e-7) | (e < (best * 1.02 + 1e-6)[:, None])
        u = Pn - bestQ
        un = u / np.maximum(np.linalg.norm(u, axis=1, keepdims=True), 1e-12)
        w = (self.area[tri] * on)
        nn = (self.n[tri] * w[:, :, None]).sum(1)
        sgn = np.sign(np.einsum("ij,ij->i", un, nn))
        sgn[sgn == 0] = 1.0
        return best, bestQ, sgn, dist[:, -1]

    def signed(self, P, reach=0.05, k=10):
        """Signed distance of points P (n,3; same frame) and the closest points; points farther than `reach` from
        the bounding box get +inf. Asked in parts of SIGNED_CHUNK points: the batched clearance search sends up to
        2.2 M at once, and the (n, 80, 3) readings of one call took a CPU bake worker past 6 GB in 30 s (v06 round 33,
        land_hand), as they had the card's memory in round 32."""
        P = np.asarray(P, np.float64)
        if len(P) > SIGNED_CHUNK:
            parts = [self.signed(P[i:i + SIGNED_CHUNK], reach, k) for i in range(0, len(P), SIGNED_CHUNK)]
            return np.concatenate([q[0] for q in parts]), np.concatenate([q[1] for q in parts])
        d = np.full(len(P), np.inf)
        Qout = np.zeros_like(P)
        near = np.all((P > self.lo - reach) & (P < self.hi + reach), axis=1)
        if not near.any():
            return d, Qout
        idx = np.where(near)[0]
        kk = min(k, len(self.F))
        todo = np.arange(len(idx))
        while len(todo):
            best, bestQ, sgn, last = self._query(P[idx[todo]], kk)
            d[idx[todo]] = best * sgn
            Qout[idx[todo]] = bestQ
            # the k nearest centroids may all lie beyond the true nearest triangle (long thin triangles, far points):
            # those whose k-th centroid is nearer than best + the largest triangle radius are asked again with more
            # (near the surface the small split triangles make k = 10 enough; an inside reading past 2 mm gets one
            # wider pass of 80, then the winding check below)
            if kk >= min(80, len(self.F)):
                break
            todo = todo[(best > 0.002) & (sgn < 0) & (last < best + self.maxrad)]
            kk = min(80, len(self.F))
        # deep readings (> 3 mm inside) are checked by the winding number: an open mesh's bore or rim can give the
        # nearest triangle's sign the wrong way for a point well outside
        deep = np.where(d < -0.003)[0]
        if len(deep):
            wn = self.winding(P[deep])
            flip = deep[wn < 0.3]
            d[flip] = -d[flip]
        return d, Qout

    def winding(self, P):
        """Generalised winding numbers of points P (1 inside a closed mesh, 0 outside)."""
        A0, B0, C0 = self.V[self.F[:, 0]], self.V[self.F[:, 1]], self.V[self.F[:, 2]]
        out = np.zeros(len(P))
        for i, p in enumerate(P):
            a, b, c = A0 - p, B0 - p, C0 - p
            la, lb, lc = (np.linalg.norm(x, axis=1) for x in (a, b, c))
            num = np.einsum("ij,ij->i", a, np.cross(b, c))
            den = la * lb * lc + np.einsum("ij,ij->i", a, b) * lc + np.einsum("ij,ij->i", b, c) * la + \
                np.einsum("ij,ij->i", c, a) * lb
            out[i] = np.arctan2(num, den).sum() / (2.0 * np.pi)
        return out


class Envelope:
    """The rod handle's solid envelope: per slice along the blank (+Y, 2 mm) and per 15 deg round it, the largest
    radius of any handle part (gaps between rings filled along the blank and round it). The handle's meshes are open
    shells with bores and the reel seat's hood has a hollow under it (where the reel's foot goes): the plain signed
    distance reads a point in such a hollow as outside, so a thumb could sink 10 mm into the handle unseen. Signed
    distance = r - r_env (radial, < 0 inside the envelope), +inf beyond the handle's ends or 3 mm past its radius
    plus `reach` (then the parts' own meshes answer)."""

    def __init__(self, parts, dy=0.002, bins=24, name="Handle_env"):
        # the surfaces sampled densely (long cylinders have vertices only at their rings)
        V = np.concatenate([split_long(Vp, Fp, 0.0012)[0] for Vp, Fp in parts])
        self.name = name
        self.dy = dy
        self.bins = bins
        self.y0, self.y1 = float(V[:, 1].min()), float(V[:, 1].max())
        ny = int(np.ceil((self.y1 - self.y0) / dy)) + 1
        r = np.hypot(V[:, 0], V[:, 2])
        a = np.mod(np.arctan2(V[:, 2], V[:, 0]), 2 * np.pi)
        iy = np.clip(((V[:, 1] - self.y0) / dy).astype(int), 0, ny - 1)
        ia = np.clip((a / (2 * np.pi) * bins).astype(int), 0, bins - 1)
        env = np.full((ny, bins), -1.0)
        np.maximum.at(env, (iy, ia), r)
        # fill: round the blank first (empty angle bins take the slice's neighbours), then along it
        for i in range(ny):
            row = env[i]
            if (row > 0).any() and (row <= 0).any():
                ok = np.where(row > 0)[0]
                xs = np.arange(bins)
                env[i] = np.interp(xs, np.r_[ok - bins, ok, ok + bins], np.r_[row[ok], row[ok], row[ok]])
        filled = np.where((env > 0).all(1))[0]
        for j in range(bins):
            env[:, j] = np.interp(np.arange(ny), filled, env[filled, j])
        self.env = env
        self.rmax = float(env.max())
        self.lo = np.array([-self.rmax, self.y0, -self.rmax])
        self.hi = np.array([self.rmax, self.y1, self.rmax])

    def radius(self, y, a):
        fy = np.clip((y - self.y0) / self.dy, 0, len(self.env) - 1.000001)
        iy = fy.astype(int)
        ty = fy - iy
        fa = np.mod(a, 2 * np.pi) / (2 * np.pi) * self.bins
        ia = fa.astype(int) % self.bins
        ta = fa - np.floor(fa)
        ib = (ia + 1) % self.bins
        e = self.env
        r0 = e[iy, ia] * (1 - ta) + e[iy, ib] * ta
        r1 = e[iy + 1, ia] * (1 - ta) + e[iy + 1, ib] * ta
        return r0 * (1 - ty) + r1 * ty

    def signed(self, P, reach=0.05, k=None):
        P = np.asarray(P, np.float64)
        d = np.full(len(P), np.inf)
        Q = np.zeros_like(P)
        r = np.hypot(P[:, 0], P[:, 2])
        ins = (P[:, 1] > self.y0) & (P[:, 1] < self.y1) & (r < self.rmax + 0.003 + reach)
        if ins.any():
            a = np.arctan2(P[ins, 2], P[ins, 0])
            re = self.radius(P[ins, 1], a)
            dd = r[ins] - re
            # outside the envelope the meshes measure better: only report insides (and a thin skin just outside)
            dd[dd > 0.003] = np.inf
            d[ins] = dd
            Q[ins] = np.column_stack([re * np.cos(a), P[ins, 1], re * np.sin(a)])
        return d, Q


class Obstacles:
    """Several Surfaces, each with a 4x4 placement into the world; signed distance = the minimum."""

    def __init__(self):
        self.items = []         # (name, Surface, M4 world_from_surface)

    def add(self, name, surf, M):
        self.items.append((name, surf, M))

    def signed(self, P, reach=0.05, names=None):
        best = np.full(len(P), np.inf)
        who = np.full(len(P), "", dtype=object)
        for name, s, M in self.items:
            if names is not None and name not in names:
                continue
            Pl = (P - M[:3, 3]) @ M[:3, :3]
            d, _ = s.signed(Pl, reach)
            m = d < best
            best[m] = d[m]
            who[m] = name
        return best, who


# ------------------------------------------------------------------ equipment
def load_glb_meshes(path):
    """Every mesh node of a GLB with its world matrix (glTF frame), positions and triangle indices."""
    g = qt.Gltf(path)
    nodes = g.j["nodes"]
    parent = {}
    for i, n in enumerate(nodes):
        for c in n.get("children", []):
            parent[c] = i
    local = [rq.trs(n) for n in nodes]

    def world(i):
        return local[i] if i not in parent else world(parent[i]) @ local[i]
    out = {}
    for i, n in enumerate(nodes):
        if "mesh" not in n:
            continue
        Vs, Fs, off = [], [], 0
        for p in g.j["meshes"][n["mesh"]]["primitives"]:
            V = g.read(p["attributes"]["POSITION"]).astype(np.float64)
            F = g.read(p["indices"]).astype(np.int64).reshape(-1, 3)
            Vs.append(V)
            Fs.append(F + off)
            off += len(V)
        out[n["name"]] = dict(V=np.concatenate(Vs), F=np.concatenate(Fs), world=world(i),
                              parent=nodes[parent[i]]["name"] if i in parent else None)
    named = {n.get("name"): world(i) for i, n in enumerate(nodes)}
    return out, named


class Rod:
    """The factory rod (rod_v04_bench). Frame: blank along +Y, reel and guides at -Z, metres; seat centre y = 0.1.
    Bending: Seg<k> joints turn about the rod's X by bend[k] (the tip goes towards -Z for positive angles)."""

    def __init__(self, glb, info_json=None):
        self.path = glb
        meshes, named = load_glb_meshes(glb)
        self.info = json.load(open(info_json)) if info_json and os.path.exists(info_json) else {}
        self.parts = {}         # name -> (V in the segment's frame, F, segment index or -1)
        self.seg_origin = []
        for k in range(10):
            self.seg_origin.append(named[f"Seg{k}"][:3, 3].copy())
        for name, m in meshes.items():
            seg = -1
            if name.startswith("Seg"):
                seg = int(name[3:].split("_")[0])
                o = self.seg_origin[seg]
                V = m["V"] @ m["world"][:3, :3].T + m["world"][:3, 3] - o
            else:
                V = m["V"] @ m["world"][:3, :3].T + m["world"][:3, 3]
            self.parts[name] = (V, m["F"], seg)
        self.points = {k: v[:3, 3].copy() for k, v in named.items() if k.startswith(("LineGuidePoint", "RodTip",
                                                                                     "RodRoot", "ReelMount", "GripPoint",
                                                                                     "RearGripPoint"))}
        # the rod catalogue's json (mounts_m) is the source where it gives a point (the handles differ by style)
        for k, v in self.info.get("mounts_m", {}).items():
            if k in ("ReelMount", "GripPoint", "RearGripPoint", "RodRoot", "RodTip") and len(v) == 3:
                self.points[k] = np.array(v, np.float64)
        # the handle's diameters (m): at GripPoint (the right hand on the seat) and at RearGripPoint (the left hand
        # on the rear grip); None where the json has none (the bench rod: the grips' spec gives them)
        g = self.info.get("grip", {})
        self.grip_radius = 0.0005 * g["diameter_mm_at_grip"] if "diameter_mm_at_grip" in g else None
        self.rear_radius = 0.0005 * g["diameter_mm_rear"] if "diameter_mm_rear" in g else None
        self.guide_seg = {}
        for k in range(8):
            for s in range(10):
                if f"LineGuidePoint{k}" in named:
                    pass
        # guide points live under segments: find their segment by the node hierarchy
        g = qt.Gltf(glb)
        par = {}
        for i, n in enumerate(g.j["nodes"]):
            for c in n.get("children", []):
                par[c] = i
        self.point_seg = {}
        for i, n in enumerate(g.j["nodes"]):
            nm = n.get("name", "")
            if nm.startswith(("LineGuidePoint", "RodTip")) and i in par:
                pn = g.j["nodes"][par[i]]["name"]
                if pn.startswith("Seg"):
                    s = int(pn[3:])
                    self.point_seg[nm] = (s, named[nm][:3, 3] - self.seg_origin[s])
        self.handle_surface = None
        self.envelope = Envelope([(V, F) for n, (V, F, s) in self.parts.items() if s < 0])

    def radius_at(self, y):
        """The rod's radius at y along the blank (m): within the handle the envelope's median round the axis (the
        handle's meshes are shells with vertices only at their rings: their vertices near y read the bore), beyond it
        the first section's blank (its vertices within 3 mm of y)."""
        if self.envelope.y0 <= y <= self.envelope.y1:
            return float(np.median(self.envelope.radius(np.full(24, y), np.linspace(0.0, 2 * np.pi, 24, False))))
        V = self.parts["Seg0_blank"][0] + self.seg_origin[0]
        m = np.abs(V[:, 1] - y) < 0.003
        return float(np.percentile(np.hypot(V[m, 0], V[m, 2]), 95)) if m.any() else 0.006

    def seg_frames(self, bend):
        """Each segment's 4x4 in the rod frame for joint angles bend[0..9] (rad, about X, cumulative)."""
        out = []
        acc = np.eye(4)
        prev = np.zeros(3)
        for k in range(10):
            o = self.seg_origin[k]
            step = M4(t=o - prev)
            acc = acc @ step @ M4(R=rot([1.0, 0.0, 0.0], -bend[k]))
            out.append(acc.copy())
            prev = o
        return out

    def posed(self, bend=None):
        """name -> V in the rod frame."""
        bend = np.zeros(10) if bend is None else bend
        fr = self.seg_frames(bend)
        out = {}
        for name, (V, F, seg) in self.parts.items():
            if seg < 0:
                out[name] = V
            else:
                M = fr[seg]
                out[name] = V @ M[:3, :3].T + M[:3, 3]
        return out

    def point(self, name, bend=None):
        if name in self.point_seg:
            s, p = self.point_seg[name]
            M = self.seg_frames(np.zeros(10) if bend is None else bend)[s]
            return M[:3, :3] @ p + M[:3, 3]
        return self.points[name]

    def guide_points(self, bend=None):
        names = sorted([n for n in self.point_seg if n.startswith("LineGuidePoint")], key=lambda s: int(s[14:]))
        return np.array([self.point(n, bend) for n in names] + [self.point("RodTip", bend)])


def bend_profile(load, action_exp=0.85):
    """Joint angles (rad) of a rod under a load (0 = straight, 1 = a fish pulling hard): the tip bends most (a Fast
    action: angles grow towards the tip as (k/9)^(1/exp)); the total bend at 1 is 75 deg. Illustration for renders and
    QA; the game bends the rod with its own RodBendModel."""
    k = np.arange(10) / 9.0
    w = (0.15 + k) ** (2.2 / action_exp)
    w /= w.sum()
    return np.radians(75.0) * load * w


class Reel:
    """The factory reel (assets/models/factory/reel_spin_3000.glb + .json). Frame: +Y spool axis forwards, +Z towards
    the foot (the rod), crank at -X (the angler's left), metres. Placed on the rod with the foot at ReelMount."""

    def __init__(self, glb, level="L1"):
        self.path = glb
        self.info = json.load(open(glb[:-4] + ".json"))
        if "points" in self.info and "pivots" not in self.info:
            self._family(glb, level)
            return
        meshes, named = load_glb_meshes(glb)
        self.piv = {k: np.array(v, np.float64) for k, v in self.info["pivots"].items()}
        self.parts = {}          # name -> (V in its pivot frame, F, group)
        for name, m in meshes.items():
            if not name.endswith("_" + level):
                continue
            grp = name.split("_")[0]
            fin = name.split("_")[1]
            V = m["V"] @ m["world"][:3, :3].T + m["world"][:3, 3] - self.piv[grp]
            part = grp
            if grp == "Spool" and fin == "gunmetal":
                part = "DragKnob"
            if grp == "Crank" and fin == "rubber":
                part = "Knob"
            key = part if part not in self.parts else part + "_" + fin
            self.parts[key] = (V, m["F"], grp)
        self.ratio = float(self.info["gear_ratio"])
        self.stroke = float(self.info["oscillation_stroke"])
        self.open_deg = 130.0
        self.bail_sign = float(self.info.get("bail_open_sign", -1.0))
        self.knob = np.array(self.info["knob"], np.float64)
        # the knob's centre and axis (its own mesh): it turns freely on the crank arm
        kv = self.parts["Knob"][0]
        self.knob_centre = kv.mean(0)                       # in the crank pivot frame
        u, s, vt = np.linalg.svd(kv - kv.mean(0))
        ax = vt[0] if abs(vt[0][0]) > 0.7 else np.array([1.0, 0.0, 0.0])
        self.knob_axis = ax * np.sign(ax[0])
        r = kv - self.knob_centre
        rr = np.linalg.norm(r - np.outer(r @ self.knob_axis, self.knob_axis), axis=1)
        self.knob_radius = float(np.percentile(rr, 95))
        span = r @ self.knob_axis
        self.knob_length = float(span.max() - span.min())
        self.arm = float(np.linalg.norm((self.knob_centre)[1:]))
        dk = self.parts["DragKnob"][0]
        self.drag_centre = dk.mean(0)
        self.drag_front = float(dk[:, 1].max())
        rr = np.linalg.norm(dk[:, [0, 2]] - self.drag_centre[[0, 2]], axis=1)
        self.drag_radius = float(np.percentile(rr, 98))
        # foot point (top of the foot) and placement on the rod: rod = reel + offset, no rotation
        self.foot = np.array(self.info["foot"], np.float64)
        self.bail_axis = np.array([1.0, 0.0, 0.0])
        self.line_exit_pt = np.array(self.info["line_exit"], np.float64)
        self.wound_diameter = None

    def _family(self, glb, level):
        """A reel of the equipment factory's family (family/game/reel_*.json: groups with pivots, points, real):
        the same frame as reel_spin_3000 (+Y spool axis forwards, +Z towards the foot, crank at -X). Its meshes are
        named <group>_<finish>_<colour>_<level>; the drag knob is the Spool group's part in front of DragPivot, the
        knob the Crank group's part round KnobPivot (the parts are found by place, not by name)."""
        info = self.info
        pts = {k: np.array(v, np.float64) if isinstance(v, list) else v for k, v in info["points"].items()}
        self.points = pts
        meshes, named = load_glb_meshes(glb)
        self.piv = {g: np.array(v["pivot"], np.float64) for g, v in info["groups"].items()}
        self.parts = {}
        self.finish = {}         # part key -> its material name (<finish>_<rgb hex>), for the renders
        lv = "_L" + level.lstrip("L")
        for name, m in meshes.items():
            if not name.endswith(lv):
                continue
            grp = name.split("_")[0]
            fin = name[len(grp) + 1:-len(lv)]
            V = m["V"] @ m["world"][:3, :3].T + m["world"][:3, 3] - self.piv[grp]
            Vr = V + self.piv[grp]
            part = grp
            if grp == "Spool" and Vr[:, 1].min() >= pts["DragPivot"][1] - 0.002:
                part = "DragKnob"
            if grp == "Crank" and np.linalg.norm(Vr.mean(0) - pts["KnobGrip"]) < np.linalg.norm(
                    Vr.mean(0) - pts["HandlePivot"]):
                part = "Knob"
            key = part if part not in self.parts else part + "_" + fin
            self.parts[key] = (V, m["F"], grp)
            self.finish[key] = fin
        assert "Knob" in self.parts and "DragKnob" in self.parts, f"{glb}: no knob or drag knob found"
        real = info.get("real", {})
        self.ratio = float(real.get("gear_ratio", 5.2))
        self.stroke = 0.001 * float(real.get("stroke_mm", 15.0))
        self.open_deg = float(pts.get("BailOpenDeg", 130.0))
        self.bail_sign = float(pts.get("BailOpenSign", -1.0))
        ax = np.array(pts.get("BailAxis", [1.0, 0.0, 0.0]), np.float64)
        self.bail_axis = ax / np.linalg.norm(ax)
        self.knob = pts["KnobPivot"]
        kv = self.parts["Knob"][0]
        self.knob_centre = kv.mean(0)
        u, s_, vt = np.linalg.svd(kv - kv.mean(0))
        a_ = vt[0] if abs(vt[0][0]) > 0.7 else np.array([1.0, 0.0, 0.0])
        self.knob_axis = a_ * np.sign(a_[0])
        r = kv - self.knob_centre
        rr = np.linalg.norm(r - np.outer(r @ self.knob_axis, self.knob_axis), axis=1)
        self.knob_radius = float(np.percentile(rr, 95))
        span = r @ self.knob_axis
        self.knob_length = float(span.max() - span.min())
        self.arm = float(np.linalg.norm((self.knob_centre)[1:]))
        dk = self.parts["DragKnob"][0]
        self.drag_centre = dk.mean(0)
        self.drag_front = float(dk[:, 1].max())
        rr = np.linalg.norm(dk[:, [0, 2]] - self.drag_centre[[0, 2]], axis=1)
        self.drag_radius = float(np.percentile(rr, 98))
        self.foot = pts["ReelFoot"]
        self.line_exit_pt = pts["LineExitPoint"]
        w = info.get("winding", {})
        self.wound_diameter = 0.002 * float(w["MaxWindingRadius"]) if "MaxWindingRadius" in w else None

    def place_on(self, reel_mount):
        return M4(t=np.asarray(reel_mount) - self.foot)

    def part_frames(self, theta=0.0, bail=0.0, drag=0.0, slip=0.0):
        """4x4 of each group in the reel frame. theta: crank angle (rad, > 0 forwards); bail 0 closed .. 1 open;
        drag: the drag knob's turn (rad, > 0 tightening = clockwise seen from the front)."""
        th = theta
        crank = M4(R=rot([1.0, 0.0, 0.0], -th), t=self.piv["Crank"])
        rotor = M4(R=rot([0.0, 1.0, 0.0], -self.ratio * th), t=self.piv["Rotor"])
        bail_l = M4(R=rot(self.bail_axis, self.bail_sign * np.radians(self.open_deg) * bail),
                    t=self.piv["Bail"] - self.piv["Rotor"])
        s = 0.5 * (1.0 - np.cos(th))
        # slip: the spool turning backwards on its drag (rad, > 0 = giving line: anticlockwise seen from the front)
        spool = M4(t=self.piv["Spool"] + np.array([0.0, (s - 0.5) * self.stroke, 0.0])) @ M4(R=rot([0.0, 1.0, 0.0], slip))
        dk = spool @ M4(t=self.drag_centre) @ M4(R=rot([0.0, 1.0, 0.0], -drag)) @ M4(t=-self.drag_centre)
        # the knob: carried round by the arm, turned back about its own axis so it keeps its attitude in the hand
        kc = self.knob_centre
        knob = crank @ M4(t=kc) @ M4(R=rot([1.0, 0.0, 0.0], th)) @ M4(t=-kc)
        return {"Body": M4(t=self.piv["Body"]), "Spool": spool, "DragKnob": dk, "Rotor": rotor, "Bail": rotor @ bail_l,
                "Crank": crank, "Knob": knob}

    def knob_frame(self, theta):
        """The knob's frame in the reel frame: origin at its centre, X its axis (outwards, -X of the reel is +... the
        knob's own axis as measured), constant attitude (the knob turns freely)."""
        fr = self.part_frames(theta)["Knob"]
        c = fr[:3, :3] @ self.knob_centre + fr[:3, 3]
        return M4(R=np.eye(3), t=c)

    def posed(self, theta=0.0, bail=0.0, drag=0.0):
        fr = self.part_frames(theta, bail, drag)
        out = {}
        for key, (V, F, grp) in self.parts.items():
            k = key.split("_")[0]
            M = fr[k] if k in fr else fr[grp]
            out[key] = V @ M[:3, :3].T + M[:3, 3]
        return out

    def line_exit(self, theta, bail=0.0):
        """The line roller's top (where the line leaves the reel) in the reel frame for a crank angle."""
        p = np.asarray(self.line_exit_pt, np.float64)
        fr = self.part_frames(theta, bail)
        # the json point is at the export pose (theta 0, rotor 0)
        return fr["Rotor"][:3, :3] @ (p - self.piv["Rotor"]) + fr["Rotor"][:3, 3]


def wrist_angles(rig, local, side):
    """Hand against forearm (deg): flexion (+) / extension (-), radial (+) / ulnar (-) deviation (the hand's +Y in
    its rest frame under the forearm; the palm normal -X on the right hand, +X on the left; the thumb side +Z)."""
    i = rig.index[f"hand_{side}"]
    R = rig.rest[i][:3, :3].T @ local[i][:3, :3]
    y = R @ np.array([0.0, 1.0, 0.0])
    pn = np.array([-1.0, 0.0, 0.0]) if side == "r" else np.array([1.0, 0.0, 0.0])
    flex = np.degrees(np.arctan2(y @ pn, y[1]))
    dev = np.degrees(np.arctan2(y[2], y[1]))
    return float(flex), float(dev)


def wrist_clamped(rig, local, side, lim, share=1.0):
    """The hand's local rotation with its wrist bend brought into `lim` = [flex, ext, radial, ulnar] deg (the least
    rotation of the hand's axis, `share` 0..1 of the way): for a hand in motion between grips."""
    i = rig.index[f"hand_{side}"]
    Rr = rig.rest[i][:3, :3]
    A = Rr.T @ local[i][:3, :3]
    y = A @ np.array([0.0, 1.0, 0.0])
    sgn = -1.0 if side == "r" else 1.0
    fl = np.arctan2(sgn * y[0], y[1])
    dv = np.arctan2(y[2], y[1])
    fl2 = np.clip(fl, -np.radians(lim[1]), np.radians(lim[0]))
    dv2 = np.clip(dv, -np.radians(lim[3]), np.radians(lim[2]))
    if abs(fl2 - fl) < 1e-9 and abs(dv2 - dv) < 1e-9:
        return local[i][:3, :3].copy()
    fl3, dv3 = fl + share * (fl2 - fl), dv + share * (dv2 - dv)
    y2 = unit(np.array([sgn * np.tan(fl3), 1.0, np.tan(dv3)]))
    yn = unit(y)
    ax = np.cross(yn, y2)
    s_ = np.linalg.norm(ax)
    if s_ < 1e-9:
        return local[i][:3, :3].copy()
    Q = rot(ax / s_, np.arctan2(s_, float(yn @ y2)))
    return Rr @ Q @ A


# ------------------------------------------------------------------ fingers
CHAIN = {f: [f"{f}_01", f"{f}_02", f"{f}_03"] for f in FINGERS}
LIMITS_DEG = {"thumb": (-10, 55, 80), "index": (95, 105, 80), "middle": (95, 105, 80), "ring": (95, 105, 80),
              "pinky": (95, 105, 80)}


class Hand:
    """One hand's skin (Body mesh vertices of the hand and fingers) and its finger chains."""

    def __init__(self, rig, side):
        self.rig = rig
        self.side = side
        body = rig.mesh("Body")
        self.body = body
        hb = [f"hand_{side}"] + [f"{f}_0{k}_{side}" for f in FINGERS for k in (1, 2, 3)]
        self.verts = rig.bone_vertices(body, hb, 0.5)
        self.seg_verts = {}
        Wn = body["W"] / np.maximum(body["W"].sum(1, keepdims=True), 1e-9)
        for f in FINGERS:
            for k in (1, 2, 3):
                b = f"{f}_0{k}_{side}"
                bones = [f"{f}_0{j}_{side}" for j in range(k, 4)]
                self.seg_verts[b] = rig.bone_vertices(body, bones, 0.5)
        # the palm: hand-bone vertices facing the palm side in the rest (T-pose, palms down: -Y)
        mats = np.array([rig.rest_world[ni] @ rig.ibm[k] for k, ni in enumerate(rig.joints)])
        P, N = rig.model.posed(mats, {k: body[k][self.verts] for k in ("P", "N", "J", "W")})
        self.rest_P = dict(zip(self.verts, P))
        jh = rig.jnames.index(f"hand_{side}")
        dom = body["J"][self.verts, np.argmax(Wn[self.verts], 1)] == jh
        Wh = rig.rest_world[rig.index[f"hand_{side}"]]
        palm = dom & (N[:, 1] < -0.7)
        # in the hand bone's frame
        loc = (P - Wh[:3, 3]) @ Wh[:3, :3]
        y = loc[:, 1]
        mid = palm & (y > np.percentile(y[dom], 25)) & (y < np.percentile(y[dom], 92))
        self.palm_ids = self.verts[mid]
        self.palm_local = loc[mid].mean(0)
        self.palm_normal_local = Wh[:3, :3].T @ np.array([0.0, -1.0, 0.0])

    def pads(self, W, finger):
        """World points of the finger's distal pad (the 03 segment's vertices on its palm side) - mean."""
        b = f"{finger}_03_{self.side}"
        ids = self.seg_verts[b]
        P, N = self.rig.skin(W, self.body, ids)
        return P, N


def curl_to_contact(rig, local, hand, obst, fingers=("index", "middle", "ring", "pinky"), contact=0.0008,
                    start=None, limits=None, reach=0.06, splay=None):
    """Close each finger segment (flexion about its local X, proximal first) until its skin (that segment and the ones
    beyond it) comes within `contact` m of the obstacles, or the joint limit. `start` = initial flexion (deg) per
    segment; returns the angles (deg) per finger and the closest distances."""
    side = hand.side
    out = {}
    W = rig.world(local)
    for f in fingers:
        lim = (limits or LIMITS_DEG)[f]
        st = (start or {}).get(f, (0.0, 0.0, 0.0))
        bones = [f"{f}_0{k}_{side}" for k in (1, 2, 3)]
        base = [local[rig.index[b]][:3, :3].copy() for b in bones]
        ang = list(st)

        def apply():
            for k, b in enumerate(bones):
                local[rig.index[b]][:3, :3] = base[k] @ rot([1.0, 0.0, 0.0], np.radians(ang[k]))

        def gap(k):
            apply()
            Wl = rig.world(local)
            ids = hand.seg_verts[bones[k]]
            P, _ = rig.skin(Wl, hand.body, ids)
            d, _ = obst.signed(P, reach)
            return float(d.min())
        for k in range(3):
            lo, hi = ang[k], lim[k]
            ang[k] = hi
            if gap(k) >= contact:
                continue            # closes fully without touching
            ang[k] = lo
            if gap(k) < contact:
                continue            # already touching at the start angle
            for _ in range(14):
                mid = 0.5 * (lo + hi)
                ang[k] = mid
                if gap(k) >= contact:
                    lo = mid
                else:
                    hi = mid
            ang[k] = lo
        apply()
        out[f] = [round(a, 2) for a in ang]
    return out


def thumb_to(rig, local, hand, target, obst=None, contact=0.0008, pad_bone_frac=0.6):
    """Turn the thumb (01: two axes, 02/03 flexion) so its distal pad reaches `target` (world), then let the last two
    segments close to contact."""
    from scipy.optimize import least_squares
    side = hand.side
    b1, b2, b3 = (rig.index[f"thumb_0{k}_{side}"] for k in (1, 2, 3))
    base = [local[b][:3, :3].copy() for b in (b1, b2, b3)]
    ids = hand.seg_verts[f"thumb_03_{side}"]

    def apply(x):
        local[b1][:3, :3] = base[0] @ Rotation.from_rotvec(x[:3]).as_matrix()
        local[b2][:3, :3] = base[1] @ rot([1.0, 0.0, 0.0], x[3])
        local[b3][:3, :3] = base[2] @ rot([1.0, 0.0, 0.0], x[4])

    def res(x):
        apply(x)
        W = rig.world(local)
        P, _ = rig.skin(W, hand.body, ids)
        c = P.mean(0)
        r = list((c - target) * 100.0) + list(x[:3] * 0.05) + [0.02 * x[3], 0.02 * x[4]]
        if obst is not None:
            d, _ = obst.signed(P, 0.03)
            pen = np.clip(contact - d, 0, None)
            r += [float(np.sqrt((pen ** 2).sum())) * 300.0]
        return r
    x0 = np.zeros(5)
    sol = least_squares(res, x0, bounds=([-1.2, -1.2, -1.2, -0.3, -0.3], [1.2, 1.2, 1.2, 1.2, 1.3]), max_nfev=200)
    apply(sol.x)
    W = rig.world(local)
    P, _ = rig.skin(W, hand.body, ids)
    return dict(x=[round(float(v), 4) for v in sol.x], pad=P.mean(0), err_mm=float(np.linalg.norm(P.mean(0) - target) * 1000))


def memory_guard(limit_gb=None, what="process"):
    """Stop this process with an error once the physical memory it uses (its working set) passes limit_gb
    (ANIM_MEM_LIMIT_GB, default 6; 0 = off), or its committed private memory passes ANIM_COMMIT_LIMIT_GB (12):
    v06 round 32's bake workers grew to 21-23 GB each (GPU intermediates spilled into the host's RAM) and the PC
    (32 GB) stopped responding. (torch with CUDA commits ~4.5 GB a process it mostly never touches, so the working
    set is the measure of what a process takes from the PC.) A daemon thread checks twice a second; the peaks are
    printed at exit."""
    import os, sys, threading, time
    if limit_gb is None:
        limit_gb = float(os.environ.get("ANIM_MEM_LIMIT_GB", "6"))
    commit_gb = float(os.environ.get("ANIM_COMMIT_LIMIT_GB", "12"))
    if limit_gb <= 0:
        return
    try:
        import psutil
    except ImportError:
        print("[mem] psutil missing: no memory limit", file=sys.stderr)
        return
    pr = psutil.Process()
    peak = [0, 0]

    def used():
        m = pr.memory_info()
        return m.rss, (getattr(m, "private", 0) or m.vms)

    def watch():
        while True:
            ws, pv = used()
            peak[0], peak[1] = max(peak[0], ws), max(peak[1], pv)
            if ws > limit_gb * 2 ** 30 or pv > commit_gb * 2 ** 30:
                sys.stderr.write(f"[mem] {what}: working set {ws / 2 ** 30:.1f} GB (limit {limit_gb:g}), private "
                                 f"{pv / 2 ** 30:.1f} GB (limit {commit_gb:g}): stopped (ANIM_MEM_LIMIT_GB, "
                                 f"ANIM_COMMIT_LIMIT_GB)\n")
                sys.stderr.flush()
                os._exit(3)
            time.sleep(0.5)
    threading.Thread(target=watch, daemon=True).start()
    import atexit
    atexit.register(lambda: print(f"[mem] {what}: peak working set {peak[0] / 2 ** 30:.2f} GB, private "
                                  f"{peak[1] / 2 ** 30:.2f} GB", file=sys.stderr))


def free_ram_gb():
    """Available physical memory (GB), None without psutil."""
    try:
        import psutil
        return psutil.virtual_memory().available / 2 ** 30
    except ImportError:
        return None


def free_gpu_gb():
    """Free memory of the first NVIDIA card (GB, from nvidia-smi), None without it."""
    import subprocess
    try:
        out = subprocess.run(["nvidia-smi", "--query-gpu=memory.free", "--format=csv,noheader,nounits"],
                             capture_output=True, text=True, timeout=10).stdout
        return float(out.split()[0]) / 1024.0
    except Exception:
        return None

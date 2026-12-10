"""Project Precision, the angler V0.3: folds from a cloth simulation, baked into normal maps and ambient occlusion.

    python -I tools/angler_factory/folds.py SPEC BUILD_DIR [--size 2048] [--blender EXE] [--only Shirt,Vest]

BUILD_DIR is an outfit.py build: its cloth_input.npz holds every mesh in the modelled pose (whole garments, also the
faces hidden under other layers, and the whole body), its <id>.glb the skeleton.

1. (numpy) per garment of SPEC (specs/folds_v03.json): the pin weights (where the garment hangs from: shoulders,
   collar, waistband) from the skeleton's joints, and the colliders (the body and the layers under it), into
   BUILD_DIR/folds/job_<id>.npz;
2. (Blender, headless) the garment welded at its seams, subdivided (Catmull-Clark, UVs kept), dropped as cloth under
   gravity onto the colliders for a number of frames (a little more cloth than the fitted shape, so it lies in folds as
   worn cloth does), into sim_<id>.npz (the subdivided surface before and after);
3. (numpy) the folds: the simulated displacement with its broad part taken away (smoothed over the surface: the cloth's
   sag and slide are not folds), along the surface's normal, rasterized into the garment's own UVs as a height map;
   from it a tangent-space normal map (OpenGL convention, +Y = +v, like the pictures in use) and a cavity AO.
   Writes folds/<id>_fold_n.png, <id>_fold_ao.png, <id>_fold_h.npy, preview_<id>.png and folds_report.json.

outfit.py --folds BUILD_DIR/folds lays them over the garments' own pictures (MakeHuman's normal maps keep only their
fine detail: seams, stitching, pocket edges; their sculpted generic folds are replaced by these).

Run it through the heavy queue (Blender): bash /x/Gra/heavy-queue/run.sh "who: what" python -I tools/angler_factory/folds.py ...
"""
import json
import os
import subprocess
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
BLENDER = "C:/Program Files/Blender Foundation/Blender 5.3/blender.exe"


def to_blender(P):
    """glTF Y-up -> Blender Z-up."""
    return np.c_[P[:, 0], -P[:, 2], P[:, 1]]


def from_blender(P):
    return np.c_[P[:, 0], P[:, 2], -P[:, 1]]


# ------------------------------------------------------------------ Blender side
def blender_main(job_path, out_path):
    import bmesh
    import bpy

    d = np.load(job_path, allow_pickle=True)
    opt = json.loads(str(d["options"]))
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    frames = int(opt.get("frames", 60))
    sc.frame_start, sc.frame_end = 1, frames
    sc.render.fps = 24

    def make(name, P, n, f, uv=None, fuv=None):
        me = bpy.data.meshes.new(name)
        polys, k = [], 0
        for c in n:
            polys.append(tuple(int(x) for x in f[k:k + c]))
            k += c
        me.from_pydata([tuple(p) for p in P], [], polys)
        if uv is not None:
            lay = me.uv_layers.new(name="UV")
            lay.data.foreach_set("uv", uv[fuv].astype(np.float32).ravel())
        ob = bpy.data.objects.new(name, me)
        sc.collection.objects.link(ob)
        return ob

    for cname in opt["colliders"]:
        ob = make(cname, d[cname + "/P"], d[cname + "/n"], d[cname + "/f"])
        ob.modifiers.new("collision", "COLLISION")
        ob.collision.thickness_outer = opt.get("collider_thickness", 0.002)
        ob.collision.thickness_inner = 0.004
        ob.collision.cloth_friction = opt.get("friction", 5.0)
        ob.collision.damping = 0.5

    gid = opt["garment"]
    ob = make(gid, d["P"], d["n"], d["f"], d["VT"], d["fuv"])
    vg = ob.vertex_groups.new(name="pin")
    pin = d["pin"]
    for i in np.where(pin > 0)[0]:
        vg.add([int(i)], float(pin[i]), "REPLACE")
    # weld the garment's seams (its pieces would fall apart), keep the UVs and the pins
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    loose = [v for v in bm.verts if not v.link_faces]
    if loose:
        bmesh.ops.delete(bm, geom=loose, context="VERTS")
    bm.to_mesh(ob.data)
    bm.free()
    sub = ob.modifiers.new("subdiv", "SUBSURF")
    sub.levels = sub.render_levels = int(opt.get("subdiv", 2))
    sub.uv_smooth = "PRESERVE_CORNERS"
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg)
    ob.modifiers.remove(sub)
    ob.data = me
    me.update()

    rng = np.random.default_rng(int(opt.get("seed", 1)))
    if opt.get("random_diagonals", True):
        # every quad split along a diagonal picked at random: the subdivided grid's rows and columns otherwise steer
        # the buckling into evenly spaced pleats along the coarse mesh's edge loops
        bm = bmesh.new()
        bm.from_mesh(me)
        quads = [f for f in bm.faces if len(f.verts) == 4]
        pick = rng.random(len(quads)) < 0.5
        bmesh.ops.triangulate(bm, faces=[f for f, k in zip(quads, pick) if k], quad_method="FIXED")
        bmesh.ops.triangulate(bm, faces=[f for f, k in zip(quads, pick) if not k], quad_method="ALTERNATE")
        bm.to_mesh(me)
        bm.free()
        me.update()
    nv = len(me.vertices)
    P0 = np.empty(nv * 3, np.float32)
    me.vertices.foreach_get("co", P0)
    jit = float(opt.get("jitter_mm", 0.5)) / 1000
    if jit > 0:
        # and a little noise in where it starts (smoothed away again with the solver's ripple)
        me.vertices.foreach_set("co", (P0.reshape(-1, 3) + rng.normal(0, jit, (nv, 3))).astype(np.float32).ravel())
        me.update()
    cl = ob.modifiers.new("cloth", "CLOTH")
    s = cl.settings
    c = opt["cloth"]
    s.quality = int(c.get("quality", 8))
    s.mass = c.get("mass", 0.3)
    s.air_damping = c.get("air_damping", 1.0)
    s.tension_stiffness = s.compression_stiffness = c.get("stiffness", 15.0)
    s.shear_stiffness = c.get("shear", c.get("stiffness", 15.0))
    s.bending_stiffness = c.get("bending", 0.5)
    s.tension_damping = s.compression_damping = s.shear_damping = c.get("damping", 5.0)
    s.bending_damping = c.get("bending_damping", 0.5)
    s.shrink_min = c.get("shrink", 0.0)
    s.vertex_group_mass = "pin"
    s.pin_stiffness = c.get("pin_stiffness", 1.0)
    cs = cl.collision_settings
    cs.use_collision = True
    cs.collision_quality = int(c.get("collision_quality", 4))
    cs.distance_min = c.get("distance", 0.002)
    cs.use_self_collision = bool(c.get("self_collision", True))
    cs.self_distance_min = c.get("self_distance", 0.0015)
    cs.self_friction = c.get("self_friction", 5.0)
    cl.point_cache.frame_start, cl.point_cache.frame_end = 1, frames
    snaps = {}
    keep_at = set(int(x) for x in opt.get("snapshots", []))
    for fr in range(1, frames + 1):
        sc.frame_set(fr)
        if fr in keep_at or fr == frames:
            dg = bpy.context.evaluated_depsgraph_get()
            em = ob.evaluated_get(dg).to_mesh()
            P1 = np.empty(len(em.vertices) * 3, np.float32)
            em.vertices.foreach_get("co", P1)
            snaps[fr] = P1.reshape(-1, 3)
            ob.evaluated_get(dg).to_mesh_clear()
    nl = len(me.loops)
    lv = np.empty(nl, np.int32)
    me.loops.foreach_get("vertex_index", lv)
    luv = np.empty(nl * 2, np.float32)
    me.uv_layers["UV"].data.foreach_get("uv", luv)
    ps = np.empty(len(me.polygons), np.int32)
    me.polygons.foreach_get("loop_total", ps)
    pw = np.zeros(nv, np.float32)
    gi = ob.vertex_groups["pin"].index
    for v in me.vertices:
        for g in v.groups:
            if g.group == gi:
                pw[v.index] = g.weight
    np.savez_compressed(out_path, P0=P0.reshape(-1, 3), P1=snaps[frames], loop_v=lv, loop_uv=luv.reshape(-1, 2),
                        poly_n=ps, pin=pw, **{f"snap_{k}": v for k, v in snaps.items() if k != frames})


# ------------------------------------------------------------------ numpy side
def mesh_of(cin, name):
    return cin[name + "/P"], cin[name + "/n"], cin[name + "/f"], cin[name + "/fuv"], cin[name + "/VT"]


def pins(P, rules, joints, used):
    """Pin weight per vertex (1 = held where it hangs from), from rules over the modelled pose's joints:
    top_band: within so many metres below the garment's highest point; shoulders: above the joint's height + dy and
    within the shoulder joints' half width + dx; soft: the pin fades out over this distance."""
    w = np.zeros(len(P))
    ymax = P[used, 1].max()
    soft = rules.get("soft", 0.01)
    if "top_band" in rules:
        w = np.maximum(w, np.clip((P[:, 1] - (ymax - rules["top_band"])) / soft + 1, 0, 1))
    if "shoulders" in rules:
        sh = rules["shoulders"]
        jl, jr = joints[sh.get("joint", "upperarm_l")], joints[sh.get("joint", "upperarm_l").replace("_l", "_r")]
        y = min(jl[1], jr[1]) + sh.get("dy", 0.0)
        half = 0.5 * abs(jl[0] - jr[0]) + sh.get("dx", 0.0)
        cx = 0.5 * (jl[0] + jr[0])
        wy = np.clip((P[:, 1] - y) / soft + 1, 0, 1)
        wx = np.clip((half - np.abs(P[:, 0] - cx)) / soft + 1, 0, 1)
        w = np.maximum(w, wy * wx)
    w[~used] = 0
    return w


def prepare(spec, build, only=None):
    cin = np.load(os.path.join(build, "cloth_input.npz"))
    sys.path.insert(0, os.path.join(HERE, "..", "assets"))
    import rig_qa as rq
    model = rq.Model(os.path.join(build, spec["model"]))
    Wm = model.world(model.bind_local())
    joints = {nm: Wm[j][:3, 3] for nm, j in zip(model.names, model.joints)}
    out = os.path.join(build, "folds")
    os.makedirs(out, exist_ok=True)
    jobs = []
    for gid, g in spec["garments"].items():
        if only and gid not in only:
            continue
        P, n, f, fuv, VT = mesh_of(cin, gid)
        used = np.zeros(len(P), bool)
        used[f] = True
        pin = pins(P, g.get("pin", {}), joints, used)
        job = {"P": to_blender(P), "n": n, "f": f, "fuv": fuv, "VT": VT, "pin": pin.astype(np.float32)}
        cols = []
        for cname in g.get("colliders", ["Body"]):
            cP, cn, cf, _, _ = mesh_of(cin, cname)
            # set in a little: the layers were settled 1.5 mm under one another, which a cloth starts in collision with
            # (it was thrown off: the vest slid 28 cm down)
            ins = spec.get("collider_inset", 0.004)
            inset = ins.get(cname, ins.get("*", 0.0)) if isinstance(ins, dict) else ins
            if inset > 0:
                tri = np.array([t for t in fan_polys(cn, cf)], np.int64)
                cN = vertex_normals(cP.astype(np.float64), tri)
                axis = cP.mean(0)
                out_ = np.einsum("ij,ij->i", cN, (cP - axis) * np.array([1.0, 0.0, 1.0]))
                if np.mean(out_ > 0) < 0.5:
                    cN = -cN
                cP = cP - cN * inset
            job[cname + "/P"] = to_blender(cP)
            job[cname + "/n"] = cn
            job[cname + "/f"] = cf
            cols.append(cname)
        opt = dict(garment=gid, colliders=cols, frames=g.get("frames", spec.get("frames", 60)),
                   subdiv=g.get("subdiv", spec.get("subdiv", 2)), cloth=g.get("cloth", {}),
                   collider_thickness=spec.get("collider_thickness", 0.002), snapshots=g.get("snapshots", []),
                   jitter_mm=g.get("jitter_mm", spec.get("jitter_mm", 0.5)),
                   random_diagonals=g.get("random_diagonals", spec.get("random_diagonals", True)),
                   seed=spec.get("seed", 1))
        job["options"] = json.dumps(opt)
        path = os.path.join(out, f"job_{gid}.npz")
        np.savez_compressed(path, **job)
        jobs.append((gid, path, os.path.join(out, f"sim_{gid}.npz"), int(pin.sum()), int(used.sum())))
    return jobs


def fan_polys(n, f):
    """Triangles (vertex indices) of polygons given as sizes and flat indices."""
    k = 0
    for c in n:
        for a in range(1, c - 1):
            yield (f[k], f[k + a], f[k + a + 1])
        k += c


def fan(sizes):
    """Triangles over polygon corners (loop indices) from polygon sizes."""
    tri = []
    k = 0
    for c in sizes:
        for a in range(1, c - 1):
            tri.append((k, k + a, k + a + 1))
        k += c
    return np.array(tri, np.int64)


def vertex_normals(P, T):
    n = np.cross(P[T[:, 1]] - P[T[:, 0]], P[T[:, 2]] - P[T[:, 0]])
    N = np.zeros_like(P)
    for k in range(3):
        np.add.at(N, T[:, k], n)
    return N / np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-12)


def smooth_over(P_or_X, T, nv, sigma, edge):
    """Gaussian-like smoothing of per-vertex values over the surface (Jacobi averaging of neighbours)."""
    from scipy.sparse import coo_matrix
    a = np.r_[T[:, 0], T[:, 1], T[:, 2], T[:, 1], T[:, 2], T[:, 0]]
    b = np.r_[T[:, 1], T[:, 2], T[:, 0], T[:, 0], T[:, 1], T[:, 2]]
    A = coo_matrix((np.ones(len(a)), (a, b)), shape=(nv, nv)).tocsr()
    A.data[:] = 1.0
    deg = np.asarray(A.sum(1)).ravel()
    X = P_or_X.copy()
    it = int(np.ceil(2 * (sigma / max(edge, 1e-6)) ** 2))
    for _ in range(it):
        X = 0.5 * X + 0.5 * (A @ X) / np.maximum(deg, 1)[:, None]
    return X, it


def uv_raster(size, UVt, A):
    """UVt: (t, 3, 2) corner UVs (OBJ: v up), A: (t, 3, k) corner attributes. Returns (size, size, k), mask."""
    from see_qa import raster
    T = np.zeros((len(UVt), 3, 3))
    T[:, :, 0] = UVt[:, :, 0] * size - 0.5
    T[:, :, 1] = (1 - UVt[:, :, 1]) * size - 0.5
    z, idx = raster(T, size, size)
    mask = idx >= 0
    out = np.zeros((size * size, A.shape[2]), np.float32)
    pix = np.where(mask)[0]
    t = idx[pix]
    px, py = (pix % size).astype(np.float64), (pix // size).astype(np.float64)
    p0, p1, p2 = T[t, 0, :2], T[t, 1, :2], T[t, 2, :2]
    d = (p1[:, 1] - p2[:, 1]) * (p0[:, 0] - p2[:, 0]) + (p2[:, 0] - p1[:, 0]) * (p0[:, 1] - p2[:, 1])
    d = np.where(np.abs(d) < 1e-12, 1e-12, d)
    l0 = ((p1[:, 1] - p2[:, 1]) * (px - p2[:, 0]) + (p2[:, 0] - p1[:, 0]) * (py - p2[:, 1])) / d
    l1 = ((p2[:, 1] - p0[:, 1]) * (px - p2[:, 0]) + (p0[:, 0] - p2[:, 0]) * (py - p2[:, 1])) / d
    l2 = 1 - l0 - l1
    out[pix] = l0[:, None] * A[t, 0] + l1[:, None] * A[t, 1] + l2[:, None] * A[t, 2]
    return out.reshape(size, size, -1), mask.reshape(size, size)


def fill(img, mask, steps=48):
    """Push the values out of the islands (so differences across an island's border read its own values)."""
    from scipy.ndimage import distance_transform_edt
    _, (iy, ix) = distance_transform_edt(~mask, return_indices=True)
    return img[iy, ix]


def bake(spec, build, gid, sim_path, size):
    g = spec["garments"][gid]
    s = np.load(sim_path)
    P0, P1 = from_blender(s["P0"].astype(np.float64)), from_blender(s["P1"].astype(np.float64))
    lv, luv, pn = s["loop_v"], s["loop_uv"].astype(np.float64), s["poly_n"]
    Tl = fan(pn)                      # loop triangles
    Tv = lv[Tl]                       # vertex triangles
    nv = len(P0)
    N0 = vertex_normals(P0, Tv)
    # outward: away from the body (the garments' winding is not trusted)
    cin = np.load(os.path.join(build, "cloth_input.npz"))
    from scipy.spatial import cKDTree
    bP = cin["Body/P"]
    _, j = cKDTree(bP).query(P0)
    if np.mean(np.einsum("ij,ij->i", N0, P0 - bP[j])) < 0:
        N0 = -N0
    edge = float(np.mean(np.linalg.norm(P0[Tv[:, 1]] - P0[Tv[:, 0]], axis=1)))
    D = P1 - P0
    Dl, it = smooth_over(D, Tv, nv, g.get("broad_m", spec.get("broad_m", 0.04)), edge)
    h = np.einsum("ij,ij->i", D - Dl, N0)
    # and what is finer than a fold (the solver's ripple at the subdivided mesh's own spacing) goes too
    h, _ = smooth_over(h[:, None], Tv, nv, g.get("fine_m", spec.get("fine_m", 0.006)), edge)
    h = h[:, 0] - np.median(h)
    stats = {"vertices": int(nv), "edge_mm": round(edge * 1000, 2), "smooth_iterations": it,
             "sag_mm_p95": round(float(np.percentile(np.linalg.norm(Dl, axis=1), 95) * 1000), 1),
             "fold_height_mm_p5_p95": [round(float(np.percentile(h, 5) * 1000), 2), round(float(np.percentile(h, 95) * 1000), 2)]}
    # per-corner attributes: height, and the surface's metres per UV unit along u and v (per triangle)
    UVt = luv[Tl]
    Pt = P0[Tv]
    e1, e2 = Pt[:, 1] - Pt[:, 0], Pt[:, 2] - Pt[:, 0]
    t1, t2 = UVt[:, 1] - UVt[:, 0], UVt[:, 2] - UVt[:, 0]
    det = t1[:, 0] * t2[:, 1] - t1[:, 1] * t2[:, 0]
    det = np.where(np.abs(det) < 1e-12, 1e-12, det)
    dPdu = (e1 * t2[:, 1:2] - e2 * t1[:, 1:2]) / det[:, None]
    dPdv = (e2 * t1[:, 0:1] - e1 * t2[:, 0:1]) / det[:, None]
    su, sv = np.linalg.norm(dPdu, axis=1), np.linalg.norm(dPdv, axis=1)
    A = np.zeros((len(Tl), 3, 3))
    A[:, :, 0] = h[Tv]
    A[:, :, 1] = su[:, None]
    A[:, :, 2] = sv[:, None]
    img, mask = uv_raster(size, UVt, A)
    img = fill(img, mask)
    H, SU, SV = img[..., 0], np.maximum(img[..., 1], 1e-6), np.maximum(img[..., 2], 1e-6)
    from scipy.ndimage import gaussian_filter
    H = gaussian_filter(H, g.get("blur_px", 1.0))
    dHdu = (np.roll(H, -1, 1) - np.roll(H, 1, 1)) * 0.5 * size
    dHdv = -(np.roll(H, -1, 0) - np.roll(H, 1, 0)) * 0.5 * size
    k = g.get("strength", spec.get("strength", 1.0))
    sx, sy = k * dHdu / SU, k * dHdv / SV
    nrm = np.dstack([-sx, -sy, np.ones_like(sx)])
    nrm /= np.linalg.norm(nrm, axis=2, keepdims=True)
    nimg = np.clip((nrm * 0.5 + 0.5) * 255 + 0.5, 0, 255).astype(np.uint8)
    # cavity: how far a texel lies under its surroundings (~1.5 cm), as occlusion
    mpp = float(np.median(SU[mask])) / size
    r_px = g.get("ao_radius_m", spec.get("ao_radius_m", 0.015)) / mpp
    cav = gaussian_filter(H, r_px) - H
    ao = np.clip(1 - g.get("ao_strength", spec.get("ao_strength", 1.0)) * np.clip(cav, 0, None)
                 / g.get("ao_depth_m", spec.get("ao_depth_m", 0.006)), g.get("ao_min", spec.get("ao_min", 0.55)), 1)
    # outside the islands (8 px beyond them, for the mip levels) flat and unoccluded: the values filled out there for
    # the differences above are no picture
    from scipy.ndimage import binary_dilation
    near = binary_dilation(mask, iterations=8)
    nimg[~near] = (128, 128, 255)
    ao[~near] = 1.0
    out = os.path.join(build, "folds")
    from PIL import Image
    Image.fromarray(nimg).save(os.path.join(out, f"{gid}_fold_n.png"))
    Image.fromarray(np.clip(ao * 255 + 0.5, 0, 255).astype(np.uint8)).save(os.path.join(out, f"{gid}_fold_ao.png"))
    np.save(os.path.join(out, f"{gid}_fold_h.npy"), H.astype(np.float32))
    stats["m_per_px_mm"] = round(mpp * 1000, 3)
    preview(gid, P0, P1, Tv, N0, h, os.path.join(out, f"preview_{gid}.png"))
    return stats


def preview(gid, P0, P1, Tv, N0, h, path):
    """The subdivided garment before and after the simulation, and the folds alone (the before shape with the fold
    heights), shaded, from the front and the back."""
    from PIL import Image, ImageDraw
    from see_qa import raster
    views = []
    c = P0.mean(0)
    span = float(np.max(P0.max(0) - P0.min(0)))
    px = span / 380
    for title, P in (("fitted", P0), ("simulated", P1), ("folds only", P0 + N0 * h[:, None] * 3)):
        for yaw in (0, 180):
            yr = np.radians(yaw)
            cdir = np.array([np.sin(yr), 0.0, np.cos(yr)])
            r = np.cross([0.0, 1.0, 0.0], cdir)
            u = np.array([0.0, 1.0, 0.0])
            Q = P[Tv] - c
            TT = np.stack([(Q @ r) / px + 200, 200 - (Q @ u) / px, -(Q @ cdir)], axis=-1)
            z, i = raster(TT, 400, 400)
            n = np.cross(P[Tv[:, 1]] - P[Tv[:, 0]], P[Tv[:, 2]] - P[Tv[:, 0]])
            n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
            L = np.array([0.4, 0.6, 0.7]) @ np.array([r, u, cdir])
            L /= np.linalg.norm(L)
            sh = 0.25 + 0.75 * np.abs(n @ L)
            img = np.full(400 * 400, 255, np.float64)
            m = i >= 0
            img[m] = 255 * sh[i[m]]
            im = Image.fromarray(img.reshape(400, 400).astype(np.uint8)).convert("RGB")
            ImageDraw.Draw(im).text((4, 4), f"{gid} {title} {'front' if yaw == 0 else 'back'}", fill=(200, 0, 0))
            views.append(im)
    sheet = Image.new("RGB", (400 * 6, 400), "white")
    for k, im in enumerate(views):
        sheet.paste(im, (400 * k, 0))
    sheet.save(path)


def main():
    if "--" in sys.argv:            # inside Blender
        args = sys.argv[sys.argv.index("--") + 1:]
        blender_main(args[0], args[1])
        return
    import argparse
    sys.path.insert(0, HERE)
    ap = argparse.ArgumentParser()
    ap.add_argument("spec")
    ap.add_argument("build")
    ap.add_argument("--size", type=int, default=2048)
    ap.add_argument("--blender", default=BLENDER)
    ap.add_argument("--only", default=None)
    ap.add_argument("--bake-only", action="store_true", help="reuse the sim_*.npz already in BUILD_DIR/folds")
    a = ap.parse_args()
    spec = json.load(open(a.spec, encoding="utf-8"))
    only = a.only.split(",") if a.only else None
    jobs = prepare(spec, a.build, only)
    report = {"spec": os.path.basename(a.spec), "garments": {}}
    import time
    for gid, job, sim, npin, nused in jobs:
        t0 = time.time()
        if not a.bake_only:
            subprocess.run([a.blender, "-b", "--factory-startup", "--python", os.path.abspath(__file__), "--", job, sim],
                           check=True)
        t1 = time.time()
        st = bake(spec, a.build, gid, sim, a.size)
        st.update(pinned_vertices=npin, garment_vertices=nused, sim_seconds=round(t1 - t0, 1),
                  bake_seconds=round(time.time() - t1, 1))
        report["garments"][gid] = st
        print(gid, json.dumps(st), flush=True)
    path = os.path.join(a.build, "folds", "folds_report.json")
    old = json.load(open(path)) if os.path.exists(path) and only else {"garments": {}}
    old["garments"].update(report["garments"])
    old["spec"] = report["spec"]
    json.dump(old, open(path, "w"), indent=1)


if __name__ == "__main__":
    main()

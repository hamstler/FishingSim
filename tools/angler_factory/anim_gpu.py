"""Project Precision, the angler's clip factory on the GPU (PyTorch, CUDA): the same solver, its hot spots batched.

    python -I tools/angler_factory/anim_build.py SPEC OUT --device cuda [...]      (the factory with this module)
    python -I tools/angler_factory/anim_gpu.py SPEC OUT --selftest CLIP [--frames N]  (CPU vs GPU on a clip's frames)

anim_build.py stays the reference and the default (--device cpu). With --device cuda its Builder is subclassed here
and three things are replaced; everything else (the clips, the Nelder-Mead pose solver, the grips, the bake's
contacts, the glb) runs as on the CPU. Where the time went (cProfile): in the solve 80 % in Builder.best_pole's cost
(hold_idle --solve-only, 126 s: 195 k scalar calls of ~0.5 ms: the elbow's swivel, 41 sequential evaluations per arm
per frame: a grid, then a 16-step ternary search) and, in the clips that hold the butt, Builder.butt_roll (39
best_pole calls per frame); in the bake of clips whose left hand moves (drag_tighten 260 s) the hand's clearance from
the rod and reel surfaces (Obstacles.signed -> Surface.signed: KD-tree k=10, a k=80 retry, winding numbers).

  best_pole        the same grid of swivel angles (the window round the last frame's / the solver's guide, or the
                   full circle) evaluated as one batch, then anim_build's 16-step ternary search with the same
                   numbers: ternary_round evaluates every angle the next steps could visit (up to TREE_POINTS per
                   batch, 8 steps for one frame) in one batch and then follows the comparisons, so 16 sequential
                   steps become 2 batches (the last one also holds the final middle's cost). One search is one CUDA
                   graph replay with one host-to-device copy. The cost is the CPU's term for term (wrist
                   flexion/deviation against the ranges, the steep excess, the chest cylinder, the elbow out, the
                   forearm inside the torso, the rod inside the forearm, the steadiness), in float64; the KD-tree
                   queries are a float32 matrix product (centred points) for two candidates, the nearer in float64.
  butt_roll        the roll grid (10 deg steps) as one batch of hand frames, each with its own swivel search, then
                   anim_build's 10-step ternary search over the roll, ROLL_DEPTH steps per batch (ternary_round).
  world_obstacles  the Surface items wrapped in GpuObstacles: every surface's triangles in one TriStore; the k
                   nearest centroids per point (float32 product, then topk), the exact point-triangle distance and
                   the CPU's sign rules in float64, the k=80 retry and the winding-number flip on the same points
                   as the CPU: the same signed distance to 1e-14 m and the same nearest item.

The answers are the CPU's to rounding (selftest: swivel 0.0000 deg, cost 1e-13, roll 0.000 deg; the pose solver's
results equal to the stored digits), so the pose cache is shared with the CPU's. ANIM_GPU_EXACT=0 swaps the ternary
searches for dense samples (DENSE, then a parabola's vertex; the roll ROLL_DENSE then ROLL_FINE): fewer sequential
steps, but near-tied swivels and rolls then come out differently and Nelder-Mead may end in another basin (v06:
fight_hold and land_hand took another pose, four QA measures past their limits by 0.2-1.7); its answers are cached
under "+gpu1".
With Triton (triton-windows on Windows, matching the PyTorch version) the exact search runs as anim_triton's fused
kernels: the grid, each round of the tree (FUSED_TREE angles per batch: 8 + 8 steps for one frame, 4 x 4 for the
butt roll's batches) and its selection are five to nine kernels per search instead of ~900; without Triton the PyTorch
kernels below run.
Switches: ANIM_GPU_EXACT=0 (above), ANIM_GPU_FUSED=0 (the PyTorch kernels even with Triton), ANIM_GPU_GRAPHS=0 (no
CUDA graphs), ANIM_GPU_SURFACES=0 (the surfaces on the CPU).

These mirror anim_build.Builder.best_pole / butt_roll and anim_core.Obstacles.signed / Surface.signed as of 34240c4
(spec v06): when those change, change these too and run --selftest (it compares the swivel, the cost and the roll
frame by frame against the CPU).
"""
import argparse
import json
import os
import sys
import time
import warnings

import numpy as np
from scipy.spatial.transform import Rotation

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import anim_core as ac  # noqa: E402

# EXACT (default): the CPU's own ternary searches (resolved TREE_POINTS / ROLL_DEPTH at a time), so the answers match
# the CPU's to rounding and the pose solver takes the same path; ANIM_GPU_EXACT=0: the sampled searches (DENSE ...)
TREE_POINTS = int(os.environ.get("ANIM_GPU_TREE", 512))         # swivel angles per batch (frames x tree points)
ROLL_DEPTH = int(os.environ.get("ANIM_GPU_ROLL_DEPTH", 5))      # roll steps per batch (2^6 - 2 = 62 rolls)
DENSE = 65              # sampled: swivel samples across the ternary search's interval (then a parabola's vertex)
ROLL_DENSE = 41         # sampled: butt roll samples across +-10 deg (0.5 deg apart), then
ROLL_FINE = 41          # across +-0.5 deg round the best (0.025 deg apart)
INNER_DENSE = 33        # sampled: swivel samples inside the roll search (only its cost is used there)
CHUNK = 4096            # nearest-point queries per matrix product (memory: CHUNK x points x 4 bytes)
KNN_BYTES = 64 << 20    # the surfaces' k-nearest-centroid and winding passes in chunks of about this size
EXACT = os.environ.get("ANIM_GPU_EXACT", "1") != "0"
FUSED = os.environ.get("ANIM_GPU_FUSED", "1") != "0"        # the exact search as fused Triton kernels (anim_triton)
FUSED_TREE = int(os.environ.get("ANIM_GPU_FUSED_TREE", 2048))  # their angles per batch (frames x tree points)


def triton_ok():
    """anim_triton when Triton (triton-windows on Windows) imports, else None."""
    try:
        import anim_triton
        return anim_triton
    except Exception:       # noqa: BLE001  (ImportError, or a Triton without a working backend)
        return None


def cuda_ok():
    try:
        import torch
    except ImportError:
        return False, "PyTorch is not installed"
    if not torch.cuda.is_available():
        return False, "torch.cuda.is_available() is False"
    return True, torch.cuda.get_device_name(0)


def ternary_round(cost, lo, hi, d, xp, final=False):
    """d steps of anim_build's ternary search (m1 = lo + (hi - lo)/3, m2 = hi - (hi - lo)/3; cost(m1) < cost(m2)
    keeps [lo, m2], else [m1, hi]) for intervals lo, hi (B, 1), resolved from one batch: every point the d steps
    could visit (2^(d+1) - 2 per interval, each computed from its parent interval exactly as the sequential search
    computes it, so the same numbers) goes to cost (B, n) -> (B, n) at once, then the comparisons pick the path.
    xp: torch or numpy. Returns the final (lo, hi), with final=True also the cost at their middle (every leaf's
    middle 0.5 (lo + hi) in the same batch: the search's last evaluation)."""
    B = lo.shape[0]
    L, H, pts = lo, hi, []
    for _ in range(d):
        m1, m2 = L + (H - L) / 3, H - (H - L) / 3
        pts += [m1, m2]
        # children of interval i: 2i = [L, m2] (cost(m1) < cost(m2)), 2i + 1 = [m1, H]
        L = xp.stack([L, m1], -1).reshape(B, -1)
        H = xp.stack([m2, H], -1).reshape(B, -1)
    if final:
        pts.append(0.5 * (L + H))
    c = cost(xp.concatenate(pts, 1) if xp is np else xp.cat(pts, 1))
    if xp is np:
        idx = np.zeros((B, 1), np.int64)
        take = np.take_along_axis
    else:
        idx = xp.zeros((B, 1), dtype=xp.long, device=lo.device)

        def take(a, i, axis):
            return a.gather(axis, i)
    o = 0
    for k in range(d):
        w = 2 ** k
        c1, c2 = take(c[:, o:o + w], idx, 1), take(c[:, o + w:o + 2 * w], idx, 1)
        o += 2 * w
        idx = 2 * idx + (~(c1 < c2)).astype(np.int64) if xp is np else 2 * idx + (~(c1 < c2)).long()
    if final:
        return take(L, idx, 1), take(H, idx, 1), take(c[:, o:], idx, 1)
    return take(L, idx, 1), take(H, idx, 1)


def builder_class(Builder, device="cuda", log=print):
    """The factory's Builder with best_pole, butt_roll and the surfaces on `device`; the plain Builder (and a warning) when CUDA
    is not there."""
    if device == "cuda":
        ok, why = cuda_ok()
        if not ok:
            warnings.warn(f"[gpu] CUDA unavailable ({why}): the CPU solver runs instead")
            log(f"[gpu] CUDA unavailable ({why}): falling back to the CPU solver")
            return Builder
        log(f"[gpu] solver on {why}")
        # the caching allocator kept up to 5 GB of the card reserved a worker, and on Windows that counted as the
        # process's committed memory (a bake worker 8.8 GB, seven at once more than the PC's 32 GB): capped at
        # ANIM_GPU_MEM_GB (2.5) a process; at the cap it frees its cache and retries before it fails
        import torch
        cap = float(os.environ.get("ANIM_GPU_MEM_GB", "2.5"))
        if cap > 0:
            tot = torch.cuda.get_device_properties(0).total_memory / 2 ** 30
            torch.cuda.set_per_process_memory_fraction(min(1.0, cap / tot), 0)
    fused = triton_ok() if (FUSED and EXACT and device == "cuda") else None
    if FUSED and EXACT and device == "cuda":
        log("[gpu] swivel search: fused Triton kernels" if fused else
            "[gpu] Triton not available: the swivel search as PyTorch kernels")
    import torch
    torch.backends.cuda.matmul.allow_tf32 = False       # the nearest-point search's products in full float32
    dev = torch.device(device)
    f64 = torch.float64

    def T(x):
        return torch.as_tensor(np.asarray(x, np.float64), dtype=f64, device=dev)

    def unit(v):
        return v / torch.clamp(torch.linalg.norm(v, dim=-1, keepdim=True), min=1e-12)

    def dot(a, b):
        return (a * b).sum(-1)

    def nearest(X, st):
        """Index of the nearest point of the set st (see _static_points) and its distance (float64) for X (q,3):
        the search as one float32 matrix product per chunk (|x-p|^2 - |x-c|^2 = |p-c|^2 - 2 (x-c).(p-c), the
        coordinates taken from the set's centre c, TF32 off), the distance of the point found in float64."""
        P, Pa, c = st[0], st[2], st[3]
        Xc = (X - c).float()
        idx = torch.empty((len(X), 2), dtype=torch.long, device=dev)
        for i in range(0, len(X), CHUNK):
            sq = torch.addmm(Pa[:, 3], Xc[i:i + CHUNK], Pa[:, :3].T)
            j1 = sq.argmin(1, keepdim=True)
            sq.scatter_(1, j1, float("inf"))
            idx[i:i + CHUNK] = torch.cat([j1, sq.argmin(1, keepdim=True)], 1)
        # the two float32 candidates, the nearer in float64 (the KD-tree's answer but for a three-way float32 tie)
        d = torch.linalg.norm(X[:, None, :] - P[idx], dim=-1)
        dm, j = d.min(1)
        return idx.gather(1, j[:, None])[:, 0], dm

    def twist_y(M):
        """twist_about(M, +Y) for a batch of rotation matrices (..., 3, 3): scipy's from_matrix (Markley: the
        largest of the diagonal and the trace picks the formula), then 2 atan2(q_y, q_w)."""
        m00, m11, m22 = M[..., 0, 0], M[..., 1, 1], M[..., 2, 2]
        tr = m00 + m11 + m22
        choice = torch.stack([m00, m11, m22, tr], -1).argmax(-1)
        qy = torch.stack([M[..., 1, 0] + M[..., 0, 1], 1.0 - tr + 2.0 * m11, M[..., 2, 1] + M[..., 1, 2],
                          M[..., 0, 2] - M[..., 2, 0]], -1)
        qw = torch.stack([M[..., 2, 1] - M[..., 1, 2], M[..., 0, 2] - M[..., 2, 0], M[..., 1, 0] - M[..., 0, 1],
                          1.0 + tr], -1)
        c = choice.unsqueeze(-1)
        return 2.0 * torch.atan2(qy.gather(-1, c).squeeze(-1), qw.gather(-1, c).squeeze(-1))

    def point_triangle(P, A, B, C):
        """anim_core.point_triangle on the device (the same regions, overridden in the same order)."""
        ab, ac_, ap = B - A, C - A, P - A
        d1, d2 = dot(ab, ap), dot(ac_, ap)
        bp = P - B
        d3, d4 = dot(ab, bp), dot(ac_, bp)
        cp = P - C
        d5, d6 = dot(ab, cp), dot(ac_, cp)
        vc = d1 * d4 - d3 * d2
        vb = d5 * d2 - d1 * d6
        va = d3 * d6 - d5 * d4

        def safe(x):
            return torch.where(x.abs() < 1e-30, torch.full_like(x, 1e-30), x)
        s_ = safe(va + vb + vc)
        Q = A + ab * (vb / s_)[..., None] + ac_ * (vc / s_)[..., None]
        m = (d1 <= 0) & (d2 <= 0)
        Q = torch.where(m[..., None], A, Q)
        m2 = (d3 >= 0) & (d4 <= d3)
        Q = torch.where(m2[..., None], B, Q)
        m3 = (d6 >= 0) & (d5 <= d6)
        Q = torch.where(m3[..., None], C, Q)
        mab = (vc <= 0) & (d1 >= 0) & (d3 <= 0) & ~m & ~m2
        Q = torch.where(mab[..., None], A + ab * (d1 / safe(d1 - d3))[..., None], Q)
        mac = (vb <= 0) & (d2 >= 0) & (d6 <= 0) & ~m & ~m3
        Q = torch.where(mac[..., None], A + ac_ * (d2 / safe(d2 - d6))[..., None], Q)
        mbc = (va <= 0) & ((d4 - d3) >= 0) & ((d5 - d6) >= 0) & ~m2 & ~m3
        Q = torch.where(mbc[..., None], B + (C - B) * ((d4 - d3) / safe((d4 - d3) + (d5 - d6)))[..., None], Q)
        return Q

    class TriStore:
        """Every Surface of the rod and reel on the device, concatenated: triangles (float64), areas, normals and
        centroids (float32, from each surface's own centre, for the k-nearest search)."""

        def __init__(self, surfaces):
            self.index, self.off, self.n, self.maxrad = {}, [], [], []
            A, B, C, ar, nr, cc, c0 = [], [], [], [], [], [], []
            o = 0
            for k, s_ in enumerate(surfaces):
                self.index[id(s_)] = k
                F = s_.F
                A.append(s_.V[F[:, 0]])
                B.append(s_.V[F[:, 1]])
                C.append(s_.V[F[:, 2]])
                ar.append(s_.area)
                nr.append(s_.n)
                c = s_.cent.mean(0)
                c0.append(c)
                cc.append(s_.cent - c)
                self.off.append(o)
                self.n.append(len(F))
                self.maxrad.append(s_.maxrad)
                o += len(F)
            self.A, self.B, self.C = T(np.concatenate(A)), T(np.concatenate(B)), T(np.concatenate(C))
            self.area, self.nrm = T(np.concatenate(ar)), T(np.concatenate(nr))
            ccat = np.concatenate(cc)
            self.cent = T(ccat).float()
            self.ccn = T((ccat * ccat).sum(1)).float()
            self.c0 = T(np.array(c0))
            self.surfaces = surfaces

        def query(self, X, sid, kk):
            """Surface._query for points X (N,3, each in its surface's frame; numpy) of surfaces sid (N,; sorted
            runs): best, bestQ, sign, k-th centroid distance (numpy)."""
            N = len(X)
            Xt = T(X)
            sid_t = torch.as_tensor(sid, device=dev)
            Xc = (Xt - self.c0[sid_t]).float()
            tri = torch.empty((N, kk), dtype=torch.long, device=dev)
            dk = torch.empty(N, dtype=torch.float32, device=dev)
            starts = np.r_[0, np.nonzero(np.diff(sid))[0] + 1, N]
            for a_, b_ in zip(starts[:-1], starts[1:]):
                k = int(sid[a_])
                o, n = self.off[k], self.n[k]
                cent, ccn = self.cent[o:o + n], self.ccn[o:o + n]
                rows = max(1, int(KNN_BYTES // (4 * n)))
                for i in range(a_, b_, rows):
                    j_ = min(b_, i + rows)
                    d2 = torch.addmm(ccn, Xc[i:j_], cent.T, alpha=-2.0)
                    v, j = torch.topk(d2, kk, dim=1, largest=False, sorted=True)
                    tri[i:j_] = j + o
                    dk[i:j_] = v[:, -1]
            last = torch.sqrt(torch.clamp(dk + (Xc * Xc).sum(1), min=0.0)).double()
            Xr = Xt[:, None, :].expand(N, kk, 3)
            Q = point_triangle(Xr, self.A[tri], self.B[tri], self.C[tri])
            e = torch.linalg.norm(Xr - Q, dim=-1)
            j = e.argmin(1, keepdim=True)
            best = e.gather(1, j)
            bestQ = Q.gather(1, j[..., None].expand(N, 1, 3))
            on = (torch.linalg.norm(Q - bestQ, dim=-1) < 1e-7) | (e < best * 1.02 + 1e-6)
            un = unit(Xt - bestQ[:, 0])
            w = self.area[tri] * on
            nn = (self.nrm[tri] * w[..., None]).sum(1)
            sgn = torch.sign(dot(un, nn))
            sgn = torch.where(sgn == 0, torch.ones_like(sgn), sgn)
            out = torch.cat([best, bestQ[:, 0], sgn[:, None], last[:, None]], 1).cpu().numpy()
            return out[:, 0], out[:, 1:4], out[:, 4], out[:, 5]

        def winding(self, X, sid):
            """Surface.winding for points X of surfaces sid (numpy)."""
            out = np.zeros(len(X))
            Xt = T(X)
            for k in np.unique(sid):
                ii = np.nonzero(sid == k)[0]
                o, n = self.off[int(k)], self.n[int(k)]
                A, B, C = self.A[o:o + n], self.B[o:o + n], self.C[o:o + n]
                rows = max(1, int(KNN_BYTES // (8 * 3 * 4 * n)))
                res = []
                for i in range(0, len(ii), rows):
                    x = Xt[ii[i:i + rows]][:, None, :]
                    a, b, c = A - x, B - x, C - x
                    la, lb, lc = (torch.linalg.norm(v, dim=-1) for v in (a, b, c))
                    num = dot(a, torch.linalg.cross(b, c))
                    den = la * lb * lc + dot(a, b) * lc + dot(b, c) * la + dot(c, a) * lb
                    res.append(torch.atan2(num, den).sum(1) / (2.0 * np.pi))
                out[ii] = torch.cat(res).cpu().numpy()
            return out

    class GpuObstacles(ac.Obstacles):
        """anim_core.Obstacles whose Surfaces are answered together on the device: Surface.signed's passes (k = 10
        nearest centroids, the wider pass of 80 for the doubtful insides, the winding check of readings over 3 mm
        deep) run once per call for every surface at once instead of surface by surface; anything else (the
        handle's Envelope) as on the CPU. The same numbers as the CPU's (the k nearest centroids found by a float32
        product; distances and signs in float64)."""

        def __init__(self, store, items):
            super().__init__()
            self.store = store
            self.items = list(items)

        # points answered per pass (v06 round 32: a clearance search sent 2.2 M points at once; the (N, 10..80, 3)
        # float64 intermediates outgrew the card's 10 GB and the driver spilled them into the host's RAM, 21-23 GB a
        # process, and the PC stopped)
        CHUNK = 40_000

        def signed(self, P, reach=0.05, names=None):
            P = np.asarray(P, np.float64)
            if len(P) > self.CHUNK:
                parts = [self._signed(P[i:i + self.CHUNK], reach, names) for i in range(0, len(P), self.CHUNK)]
                return np.concatenate([q[0] for q in parts]), np.concatenate([q[1] for q in parts])
            return self._signed(P, reach, names)

        def _signed(self, P, reach=0.05, names=None):
            st = self.store
            items = [it for it in self.items if names is None or it[0] in names]
            res = [None] * len(items)
            X, sid, where = [], [], []
            for i, (name, s_, M) in enumerate(items):
                Pl = (P - M[:3, 3]) @ M[:3, :3]
                k = st.index.get(id(s_))
                if k is None:
                    res[i] = s_.signed(Pl, reach)[0]
                    continue
                res[i] = np.full(len(P), np.inf)
                near = np.all((Pl > s_.lo - reach) & (Pl < s_.hi + reach), axis=1)
                idx = np.nonzero(near)[0]
                if len(idx):
                    X.append(Pl[idx])
                    sid.append(np.full(len(idx), k))
                    where.append((i, idx))
            if X:
                X, sid = np.concatenate(X), np.concatenate(sid)
                best, _, sgn, last = st.query(X, sid, 10)
                d = best * sgn
                # the wider pass (80) for insides past 2 mm whose 10th centroid lies within reach of a nearer triangle
                mr = np.asarray(st.maxrad)[sid]
                todo = np.nonzero((best > 0.002) & (sgn < 0) & (last < best + mr))[0]
                if len(todo):
                    b2, _, s2, _ = st.query(X[todo], sid[todo], 80)
                    d[todo] = b2 * s2
                deep = np.nonzero(d < -0.003)[0]
                if len(deep):
                    wn = st.winding(X[deep], sid[deep])
                    flip = deep[wn < 0.3]
                    d[flip] = -d[flip]
                o = 0
                for i, idx in where:
                    res[i][idx] = d[o:o + len(idx)]
                    o += len(idx)
            best = np.full(len(P), np.inf)
            who = np.full(len(P), "", dtype=object)
            for (name, _, _), d in zip(items, res):
                m = d < best
                best[m] = d[m]
                who[m] = name
            return best, who

    class GpuBuilder(Builder):
        device = dev

        def __init__(self, *a, **k):
            self._consts, self._statics, self._owner, self._graphs = {}, {}, {}, {}
            self._use_graphs = dev.type == "cuda" and os.environ.get("ANIM_GPU_GRAPHS", "1") != "0"
            self.gpu_calls = 0
            super().__init__(*a, **k)
            self._tri = None
            if os.environ.get("ANIM_GPU_SURFACES", "1") != "0":
                # the rod's and reel's surfaces (the left hand's clearance in the bake) answered on the device
                self._tri = TriStore(list(self.surf_rod.values()) + list(self.surf_reel.values()))

        def world_obstacles(self, *a, **k):
            ob = super().world_obstacles(*a, **k)
            return ob if self._tri is None else GpuObstacles(self._tri, ob.items)

        def load_solved(self, clip=None):
            # the exact searches give the CPU's answers (shared cache); the sampled ones are cached apart
            super().load_solved(clip)
            if not EXACT:
                self._solver_key += "+gpu1"

        # ---------------- device constants and the per-frame point sets (the torso, the rod's handle)
        def _const(self, key, val):
            c = self._consts.get(key)
            if c is None:
                c = self._consts[key] = T(val)
            return c

        def _static_points(self, name, owner, P, N=None):
            """The static device buffer `name` (one per kind, every graph reads it) holding P (and N); refilled only
            when the owner (the torso's arrays, the rod's KD-tree) changes."""
            st = self._statics.get(name)
            if st is None or st[0].shape[0] != len(P):
                st = [torch.empty((len(P), 3), dtype=f64, device=dev), None,
                      torch.empty((len(P), 4), dtype=torch.float32, device=dev), torch.empty(3, dtype=f64, device=dev)]
                if N is not None:
                    st[1] = torch.empty((len(P), 3), dtype=f64, device=dev)
                self._statics[name] = st
                self._owner[name] = None
                self._graphs.clear()            # graphs captured with the old buffer
            if self._owner.get(name) is not owner:
                st[0].copy_(torch.from_numpy(np.ascontiguousarray(P, np.float64)))
                st[3].copy_(st[0].mean(0))
                pc = st[0] - st[3]
                st[2].copy_(torch.cat([-2.0 * pc, (pc * pc).sum(1, keepdim=True)], 1))
                if N is not None:
                    st[1].copy_(torch.from_numpy(np.ascontiguousarray(N, np.float64)))
                self._owner[name] = owner
            return st

        # ---------------- the swivel's cost for a batch of hand frames x angles
        def _setup(self, side, S, Hs, hint):
            """best_pole's preamble for hand frames Hs (B,4,4): the elbow circle (a, h, u, Tc) and its basis e1, e2."""
            rig = self.rig
            L1, L2 = rig.len[f"upperarm_{side}"], rig.len[f"lowerarm_{side}"]
            Tp = Hs[:, :3, 3]
            d = Tp - S
            D = np.linalg.norm(d, axis=1)
            u = d / np.maximum(D, 1e-9)[:, None]
            Dc = np.minimum(np.maximum(D, abs(L1 - L2) + 1e-4), 0.999 * (L1 + L2))
            a = (L1 * L1 - L2 * L2 + Dc * Dc) / (2.0 * Dc)
            h = np.sqrt(np.maximum(L1 * L1 - a * a, 0.0))
            Tc = S + Dc[:, None] * u
            hs = hint - S
            e1 = hs[None, :] - (u @ hs)[:, None] * u
            n1 = np.linalg.norm(e1, axis=1)
            alt = np.cross(u, [1.0, 0.0, 0.0])
            e1 = np.where((n1 > 1e-6)[:, None], e1, alt)
            e1 = ac.unit(e1)
            e2 = np.cross(u, e1)
            return dict(S=S, T=Tp, u=u, a=a, h=h, Tc=Tc, e1=e1, e2=e2, H=Hs[:, :3, :3])

        def _cost_dev(self, cf, pk, ph, sc):
            """Cost (B, n) of swivel angles ph (B, n) (device tensors): anim_build's best_pole.cost, term for term.
            pk (B, 35) = u, e1, e2, Tc, T, a, h, H (9), S, lat, chest per frame; sc = [st, wlo, whi, prev, tw_ref];
            cf the configuration (side, which terms, the swivel's numbers)."""
            side, wl = cf["side"], cf["wl"]
            B = pk.shape[0]
            u, e1, e2, Tc, Tp = (pk[:, None, 3 * i:3 * i + 3] for i in range(5))
            a, h = pk[:, None, 15:16], pk[:, None, 16:17]
            H = pk[:, 17:26].reshape(B, 1, 3, 3)
            S = pk[0, 26:29]
            lat_t = pk[0, 29:32]
            chest_t = pk[0, 32:35]
            cph, sph = torch.cos(ph)[..., None], torch.sin(ph)[..., None]
            pv = cph * e1 + sph * e2                                # (B, n, 3)
            E = S + a * u + h * pv
            f = unit(Tc - E)
            y_u = unit(E - S)
            z_u = f - dot(f, y_u)[..., None] * y_u
            alt = pv - dot(pv, y_u)[..., None] * y_u
            z_u = unit(torch.where((torch.linalg.norm(z_u, dim=-1) > 1e-6)[..., None], z_u, alt))
            x_u = torch.linalg.cross(y_u, z_u)
            Rl = torch.stack([x_u, f, torch.linalg.cross(x_u, f)], -1)          # columns
            M = (Rl[..., :, :, None] * H[..., :, None, :]).sum(-3)               # Rl^T H (no 3x3 GEMMs)
            tw = twist_y(M)
            if cf["tw"]:
                tw = tw + 2.0 * np.pi * torch.round((sc[4] - tw) / (2.0 * np.pi))
            ang = self.spec["forearm_twist"] * tw
            ca, sa = torch.cos(ang), torch.sin(ang)
            # y = Rh_rest^T Rl2^T H e_y with Rl2 = Rl rot(+Y, ang)
            v = M[..., :, 1]                                                    # Rl^T H e_y
            w = torch.stack([ca * v[..., 0] - sa * v[..., 2], v[..., 1], sa * v[..., 0] + ca * v[..., 2]], -1)
            y = (w[..., :, None] * self._const(("rest", side),
                                               self.rig.rest[self.rig.index[f"hand_{side}"]][:3, :3])).sum(-2)
            pn = -1.0 if side == "r" else 1.0
            flex = torch.rad2deg(torch.atan2(pn * y[..., 0], y[..., 1]))
            dev_ = torch.rad2deg(torch.atan2(y[..., 2], y[..., 1]))
            r1 = torch.where(flex > 0, flex / wl["flex"], flex / wl["ext"])
            r2 = torch.where(dev_ > 0, dev_ / wl["radial"], dev_ / wl["ulnar"])
            c = r1 * r1 + r2 * r2
            ex = wl.get("excess_from", 9.0)
            c = c + wl.get("excess_weight", 0.0) * (torch.clamp(r1.abs() - ex, min=0.0) ** 2 +
                                                     torch.clamp(r2.abs() - ex, min=0.0) ** 2)
            r = torch.hypot(E[..., 0] - chest_t[0], E[..., 2] - chest_t[2])
            c = c + torch.clamp((wl["chest_r"] - r) / 0.03, min=0.0) ** 2
            if cf["eo"]:
                eo = wl[f"elbow_out_{side}"]
                out = dot(E - S, lat_t) * (1.0 if side == "r" else -1.0)
                c = c + torch.clamp((eo[0] - out) / eo[1], min=0.0) ** 2
            if cf.get("el"):
                # the elbow under the shoulder (anim_build's swivel.elbow_low_<side>, added after this port's base)
                el = wl[f"elbow_low_{side}"]
                c = c + torch.clamp((el[0] - (S[1] - E[..., 1])) / el[1], min=0.0) ** 2
            if cf.get("eln"):
                # the anatomy rules' C1 (anim_build's swivel.elbow_line_<side>): pv never pointing in, never up with
                # the wrist under the shoulder; only where the elbow stands off the line (h >= 3 cm)
                eln = wl[f"elbow_line_{side}"]
                if len(eln) > 2:
                    on = torch.clamp(torch.clamp(h[..., 0] / 0.03, min=float(eln[2])), max=1.0)
                else:
                    on = (h[..., 0] >= 0.03).to(pv.dtype)
                inward = -dot(pv, lat_t) * (1.0 if side == "r" else -1.0)
                lo = (Tp[..., 1] < S[1]).to(pv.dtype)
                c = c + on * (torch.clamp((inward - eln[0]) / eln[1], min=0.0) ** 2 +
                              lo * torch.clamp((pv[..., 1] - eln[0]) / eln[1], min=0.0) ** 2)
            if cf.get("rot"):
                # the anatomy rules' A for the shoulder (anim_build's swivel.shoulder_rot): the humerus's rotation
                shr = wl["shoulder_rot"]
                up_t, fw_t = sc[5:8], sc[8:11]
                uh = unit(E - S)
                fo = unit(Tp - E)
                flexd = torch.rad2deg(torch.acos(torch.clamp(dot(uh, fo), -1.0, 1.0)))
                c_ = dot(uh, -up_t)
                ax_ = torch.linalg.cross((-up_t).expand_as(uh), uh)
                fwb = fw_t.expand_as(uh)
                axf = torch.linalg.cross(ax_, fwb)
                nref = fwb + axf + torch.linalg.cross(ax_, axf) / torch.clamp(1.0 + c_, min=1e-3)[..., None]
                nrp = nref - dot(nref, uh)[..., None] * uh
                fp = fo - dot(fo, uh)[..., None] * uh
                rr = torch.rad2deg(torch.atan2(dot(torch.linalg.cross(nrp, fp), uh), dot(nrp, fp))) *                     (1.0 if side == "r" else -1.0)
                on = ((flexd >= shr[3]) & (c_ > -0.999)).to(pv.dtype)
                c = c + on * (torch.clamp((-rr - shr[0]) / shr[2], min=0.0) ** 2 +
                              torch.clamp((rr - shr[1]) / shr[2], min=0.0) ** 2)
            if cf.get("arm"):
                # rule I (anim_build's swivel arm_rule, from pose_solver.rules): the upper arm from the vertical, the
                # elbow off the torso's side
                ar = wl["arm_rule"]
                v_ = E - S
                ang_ = torch.rad2deg(torch.acos(torch.clamp(-v_[..., 1] / torch.clamp(torch.linalg.norm(v_, dim=-1),
                                                                                        min=1e-9), -1.0, 1.0)))
                lx, lz = lat_t[0], lat_t[2]
                ln = torch.clamp(torch.sqrt(lx * lx + lz * lz), min=1e-9)
                lx, lz = lx / ln, lz / ln
                out_ = (v_[..., 0] * lx + v_[..., 2] * lz) * (1.0 if side == "r" else -1.0)
                ah = (v_[..., 0] * lz - v_[..., 2] * lx).abs()
                dd = torch.hypot(torch.clamp(out_, min=0.0), torch.clamp(ah - ar[2], min=0.0))
                c = c + ar[5] * ((torch.clamp(ang_ - ar[0], min=0.0) / ar[3]) ** 2 +
                                 (torch.clamp(dd - ar[1], min=0.0) / ar[4]) ** 2)
            n = ph.shape[1]
            if cf["torso"]:
                tst = self._statics["torso"]
                Pt, Nt = tst[0], tst[1]
                ts = self._const("ts", [0.0, 0.33, 0.66, 0.9])
                X = (E[..., None, :] + ts[:, None] * (Tp - E)[..., None, :]).reshape(-1, 3)   # (B n 4, 3)
                fr_ = wl["forearm_radius"]
                rad = fr_[0] + ts * (fr_[1] - fr_[0])
                jq, dq = nearest(X, tst)
                dep = (-dot(X - Pt[jq], Nt[jq])).reshape(B, n, 4) + rad
                dep = torch.where(dq.reshape(B, n, 4) > 0.12, torch.zeros_like(dep), dep)
                c = c + ((torch.clamp(dep, min=0.0) / 0.01) ** 2).sum(-1)
            if cf["rod"]:
                along = wl.get("rod_along", 0.8)
                ts2 = self._const(("ts2", along), np.linspace(0.0, along, 6))
                X2 = (E[..., None, :] + ts2[:, None] * (Tp - E)[..., None, :]).reshape(-1, 3)
                rr = wl["rod_radius"]
                rad2 = rr[0] + ts2 * (rr[1] - rr[0])
                _, dq2 = nearest(X2, self._statics["rod"])
                c = c + ((torch.clamp(rad2 - dq2.reshape(B, n, 6), min=0.0) / 0.01) ** 2).sum(-1)
            if cf["prev"]:
                c = c + wl["steady"] * (1.0 - torch.cos(ph - sc[3]))
            return c

        def _search_dev(self, cf, pk, grid, sc):
            """The whole search on the device: the grid's costs, the best grid angle's interval (+-st, within the
            window), DENSE samples of it, their least cost. Returns (B, 2): the angle and its cost."""
            if cf.get("exact") and fused is not None and not cf.get("el") and not cf.get("eln") and not cf.get("rot") \
                    and not cf.get("arm"):
                # (the fused kernels have no elbow_low or elbow_line term: such a search runs on the exact PyTorch path)
                return self._search_fused(cf, pk, grid, sc)
            c1 = self._cost_dev(cf, pk, grid, sc)
            k = c1.argmin(1, keepdim=True)
            p0 = grid.gather(1, k)
            lo, hi = p0 - sc[0], p0 + sc[0]
            if cf["win"]:
                lo, hi = torch.maximum(lo, sc[1]), torch.minimum(hi, sc[2])
            if cf.get("exact"):
                # anim_build's 16-step ternary search, a few steps per batch (ternary_round)
                B = pk.shape[0]
                d = 1
                while d < 16 and B * (2 ** (d + 2) - 2) <= TREE_POINTS:
                    d += 1
                left = 16
                while True:
                    k_ = min(d, left)
                    left -= k_
                    r_ = ternary_round(lambda P: self._cost_dev(cf, pk, P, sc), lo, hi, k_, torch, final=not left)
                    if not left:
                        return torch.cat([0.5 * (r_[0] + r_[1]), r_[2]], 1)
                    lo, hi = r_
            fr = self._const(("fr", cf["dense"]), np.linspace(0.0, 1.0, cf["dense"]))
            P2 = lo + (hi - lo) * fr
            c2 = self._cost_dev(cf, pk, P2, sc)
            v, j = c2.min(1, keepdim=True)
            # the parabola through the least sample and its neighbours: its vertex (within them) where it is lower
            # (the ternary search ends on the continuous minimum; a sample can sit beside it on a steep wrist cost)
            n = c2.shape[1]
            jm, jp = torch.clamp(j - 1, min=0), torch.clamp(j + 1, max=n - 1)
            cm, cp = c2.gather(1, jm), c2.gather(1, jp)
            pj, pm, pp = P2.gather(1, j), P2.gather(1, jm), P2.gather(1, jp)
            den = cm - 2.0 * v + cp
            step = 0.5 * (pp - pm) / 2.0
            off = torch.where(den > 1e-15, -step * (cp - cm) / torch.where(den > 1e-15, den, torch.ones_like(den)),
                              torch.zeros_like(den))
            pv = torch.minimum(torch.maximum(pj + off, torch.minimum(pm, pp)), torch.maximum(pm, pp))
            cv = self._cost_dev(cf, pk, pv, sc)
            better = cv < v
            return torch.cat([torch.where(better, pv, pj), torch.where(better, cv, v)], 1)

        def _search_fused(self, cf, pk, grid, sc):
            """_search_dev's exact search in anim_triton's kernels (five launches instead of ~900)."""
            side, wl = cf["side"], cf["wl"]
            prm = self._const(("prm", json.dumps([side, cf["eo"], wl], sort_keys=True, default=str)),
                              fused.params(wl, side, self.spec["forearm_twist"],
                                           self.rig.rest[self.rig.index[f"hand_{side}"]][:3, :3], cf["eo"]))

            def geo(name):
                st = self._statics[name]
                return st[0], st[1], st[2], st[3], st[0].shape[0]
            return fused.search(pk, grid, sc, prm, geo("torso") if cf["torso"] else None,
                                geo("rod") if cf["rod"] else None, cf, FUSED_TREE)

        def _run(self, cf, row, grid, sc):
            """_search_dev through a CUDA graph per configuration (captured on first use; ~150 small kernels become
            one launch), eagerly where graphs are off (ANIM_GPU_GRAPHS=0) or failed."""
            B, ng = grid.shape
            key = json.dumps([cf["side"], B, ng, cf["dense"], cf.get("exact"), cf["tw"], cf["eo"], cf["torso"], cf["rod"],
                              cf["prev"], cf["win"], cf["wl"], cf.get("rot"), len(sc)], sort_keys=True, default=str)
            gr = self._graphs.get(key)
            if gr is None:
                n_in = B * 35 + B * ng + len(sc)
                host = torch.empty(n_in, dtype=f64, pin_memory=dev.type == "cuda")
                buf = torch.empty(n_in, dtype=f64, device=dev)
                pk, gd, s5 = buf[:B * 35].view(B, 35), buf[B * 35:B * 35 + B * ng].view(B, ng), buf[B * 35 + B * ng:]
                gr = dict(host=host, buf=buf, fn=lambda: self._search_dev(cf, pk, gd, s5), graph=None, out=None)
                self._graphs[key] = gr
                fill = True
            else:
                fill = False
            hn = gr["host"].numpy()
            o = 0
            hn[o:o + row.size] = row.ravel()
            o += row.size
            hn[o:o + grid.size] = grid.ravel()
            o += grid.size
            hn[o:] = sc
            gr["buf"].copy_(gr["host"], non_blocking=True)
            self.gpu_calls += 1
            if fill and self._use_graphs:
                try:
                    side = torch.cuda.Stream()
                    side.wait_stream(torch.cuda.current_stream())
                    with torch.cuda.stream(side):
                        for _ in range(2):
                            gr["fn"]()
                    torch.cuda.current_stream().wait_stream(side)
                    g = torch.cuda.CUDAGraph()
                    with torch.cuda.graph(g):
                        gr["out"] = gr["fn"]()
                    gr["graph"] = g
                except Exception as e:      # noqa: BLE001
                    self.log(f"[gpu] CUDA graph capture failed ({e}); running eagerly")
                    self._use_graphs = False
                    gr["graph"] = None
            if gr["graph"] is not None:
                gr["graph"].replay()
                return gr["out"].cpu().numpy()
            return gr["fn"]().cpu().numpy()

        def _search(self, side, S, Hs, hint, chest, dense=DENSE):
            """The swivel with the least cost for each hand frame of Hs (B,4,4): (phi (B,), cost (B,), setup)."""
            wl = self.swivel_settings()
            prev = self._phi.get(side)
            tw_ref = self._phi.get(f"tw_{side}")
            g = self._setup(side, S, Hs, hint)
            B = len(Hs)
            # (anim_build.carried_prev: the bake's last elbow direction on this axis, one hand frame only)
            ms_rule = None
            if B == 1:
                prev, ms_rule = self.carried_prev(side, prev, g["u"][0], g["e1"][0], g["e2"][0], g["T"][0], float(g["h"][0]))
            phis, st, prev_w = self._window(side, wl, prev, ms_rule)
            torso = self._torso is not None and bool(wl.get("forearm_radius"))
            rod = self._rodtree is not None and bool(wl.get("rod_radius"))
            if torso:
                _, P, N = self._torso
                self._static_points("torso", P, P, N)
            if rod:
                self._static_points("rod", self._rodtree, self._rodtree.data)
            cf = dict(side=side, wl=wl, dense=dense, exact=EXACT, tw=tw_ref is not None,
                      eo=bool(wl.get(f"elbow_out_{side}")) and self._lat is not None, torso=torso, rod=rod,
                      el=bool(wl.get(f"elbow_low_{side}")),
                      eln=bool(wl.get(f"elbow_line_{side}")) and self._lat is not None,
                      rot=bool(wl.get("shoulder_rot")) and self._thor is not None,
                      arm=bool(wl.get("arm_rule")) and self._lat is not None,
                      prev=prev is not None, win=prev_w is not None)
            lat = self._lat if self._lat is not None else np.zeros(3)
            row = np.concatenate([g["u"], g["e1"], g["e2"], g["Tc"], g["T"], g["a"][:, None], g["h"][:, None],
                                  g["H"].reshape(B, 9), np.broadcast_to(np.r_[S, lat, chest], (B, 9))], 1)
            wlo = whi = 0.0
            if prev_w is not None:
                wlo, whi = prev_w[0] - np.radians(prev_w[1]), prev_w[0] + np.radians(prev_w[1])
            thor = self._thor if self._thor is not None else (np.zeros(3), np.zeros(3))
            sc = np.r_[st, wlo, whi, prev or 0.0, tw_ref or 0.0, thor[0], thor[1]]
            res = self._run(cf, row, np.ascontiguousarray(np.broadcast_to(phis, (B, len(phis)))), sc)
            return res[:, 0], res[:, 1], g

        def _window(self, side, wl, prev, ms_rule=None):
            """best_pole's search window: the grid of angles, the ternary step and the clamp (as anim_build)."""
            ms = wl.get("max_step_deg")
            if ms:
                ms = min(180.0, ms * self._step_scale)
            guide = getattr(self, "_guide", {}).get(side)
            if guide is not None and ms and self._step_scale == 1.0:
                ms = float(getattr(self, "_guide_step", None) or ms)
                if ms_rule is not None:
                    ms = min(ms, ms_rule)
                gg = float(guide)
                if prev is None:
                    mid = gg
                else:
                    dg = (gg - prev + np.pi) % (2.0 * np.pi) - np.pi
                    mid = prev + float(np.clip(dg, -np.radians(ms), np.radians(ms)))
                phis = mid + np.radians(np.linspace(-0.5 * ms, 0.5 * ms, 9))
                st = np.radians(ms / 16.0)
                prev_w = (mid, 0.5 * ms)
            elif prev is not None and ms:
                if ms_rule is not None:
                    ms = min(ms, ms_rule)
                prev_w = (prev, ms)
                phis = prev + np.radians(np.linspace(-ms, ms, 9))
                st = np.radians(ms / 8.0)
            else:
                prev_w = None
                phis = np.radians(np.arange(-180, 180, 7.5))
                st = np.radians(7.5)
            return phis, st, prev_w

        def best_pole(self, side, S, H, hint, chest, commit=True):
            if getattr(self, "_rec_grid", None) is not None and commit:
                # the bake's first pass records the cost grid with the CPU's cost (anim_build.record_grid)
                Builder.best_pole(self, side, S, H, hint, chest, commit=True, grid_only=True)
            if getattr(self, "_force", None) and getattr(self, "_frame", None) is not None:
                # the bake's second pass (anim_build.forced_phi): the smoothed elbow direction, no search
                g = self._setup(side, S, H[None], hint)
                fph = self.forced_phi(side, g["u"][0], g["e1"][0], g["e2"][0], self._phi.get(side))
                if fph is not None:
                    self.last_cost = 0.0
                    if commit:
                        self._phi[side] = fph
                    return S + g["a"][0] * g["u"][0] + 0.3 * (np.cos(fph) * g["e1"][0] + np.sin(fph) * g["e2"][0])
            phi, cost, g = self._search(side, S, H[None], hint, chest)
            phi = float(phi[0])
            self.last_cost = float(cost[0])
            if commit:
                self._phi[side] = phi
                self.note_elbow(side, phi, g["e1"][0], g["e2"][0], g["T"][0])
            return S + g["a"][0] * g["u"][0] + 0.3 * (np.cos(phi) * g["e1"][0] + np.sin(phi) * g["e2"][0])

        def butt_roll(self, Mrod, W, hint):
            rig = self.rig
            sh = W[rig.index["upperarm_l"]][:3, 3]
            chest = W[rig.index["spine_03"]][:3, 3]
            self._lat = ac.unit(W[rig.index["clavicle_r"]][:3, 3] - W[rig.index["clavicle_l"]][:3, 3])
            G = self.grips["left_butt"]["G"]
            rl = self.spec["butt_roll"]
            prev = self._roll

            def costs(rs):
                Mr = np.tile(np.eye(4), (len(rs), 1, 1))
                Mr[:, :3, :3] = Rotation.from_rotvec(np.outer(rs, [0.0, 1.0, 0.0])).as_matrix()
                Hs = Mrod @ Mr @ G
                _, c, _ = self._search("l", sh, Hs, sh + hint, chest, INNER_DENSE)
                return c + rl["steady"] * (1.0 - np.cos(rs - prev)) + rl["home"] * (1.0 - np.cos(rs))
            self._roll_costs = costs
            rs = np.radians(np.arange(-rl["range_deg"], rl["range_deg"] + 1e-6, 10.0))
            r = rs[int(np.argmin(costs(rs)))]
            if EXACT:
                # anim_build's 10-step ternary search over the roll, ROLL_DEPTH steps per batch
                lo, hi = np.array([[r - np.radians(10)]]), np.array([[r + np.radians(10)]])
                left = 10
                while left:
                    k_ = min(ROLL_DEPTH, left)
                    lo, hi = ternary_round(lambda P: costs(P.ravel())[None, :], lo, hi, k_, np)
                    left -= k_
                self._roll = float(0.5 * (lo[0, 0] + hi[0, 0]))
                return self._roll
            rs2 = r + np.radians(np.linspace(-10.0, 10.0, ROLL_DENSE))
            r2 = rs2[int(np.argmin(costs(rs2)))]
            # (within the ternary search's interval, r +- 10 deg)
            rs3 = np.clip(r2 + np.radians(np.linspace(-0.5, 0.5, ROLL_FINE)), rs2[0], rs2[-1])
            self._roll = float(rs3[int(np.argmin(costs(rs3)))])
            return self._roll

    GpuBuilder.__name__ = "GpuBuilder"
    return GpuBuilder


# ------------------------------------------------------------------ self-test: CPU vs GPU, frame by frame
def selftest(spec_path, out, clip, frames=40, log=print):
    """Bakes `frames` frames of the clip on the CPU Builder; at each frame, before the frame is evaluated, the same
    state is handed to the GPU's best_pole (both arms) and butt_roll and to the CPU's: prints the largest differences
    of the swivel (deg), the cost and the roll (deg)."""
    import anim_build as ab
    spec = json.load(open(ab.resolve(spec_path)))
    G = builder_class(ab.Builder, "cuda", log)
    b = G(spec, out)
    tr, meta = b.clip(clip)
    L = meta["length"]
    ts = np.linspace(0.0, L, frames)
    worst = dict(phi=0.0, cost=0.0, cost_rel=0.0, roll=0.0)
    t_cpu = t_gpu = 0.0
    orig_bp = ab.Builder.best_pole
    orig_br = ab.Builder.butt_roll
    gpu_bp, gpu_br = G.best_pole, G.butt_roll
    inside = []

    def bp(self, side, S, H, hint, chest, commit=True):
        nonlocal t_cpu, t_gpu
        if inside:                   # the CPU's butt_roll asking its own best_pole
            return orig_bp(self, side, S, H, hint, chest, commit)
        keep = dict(self._phi)
        t0 = time.perf_counter()
        pc = orig_bp(self, side, S, H, hint, chest, commit=False)
        t1 = time.perf_counter()
        c_cpu, ph_cpu = self.last_cost, self._phi.get(side)
        self._phi = dict(keep)
        pg = gpu_bp(self, side, S, H, hint, chest, commit=commit)
        t2 = time.perf_counter()
        t_cpu += t1 - t0
        t_gpu += t2 - t1
        # the swivel itself: the angle between the two pole points round the shoulder-wrist axis
        u = ac.unit(H[:3, 3] - S)
        a_ = ac.unit((pc - S) - np.dot(pc - S, u) * u)
        b_ = ac.unit((pg - S) - np.dot(pg - S, u) * u)
        dphi = np.degrees(np.arccos(np.clip(a_ @ b_, -1, 1)))
        worst["phi"] = max(worst["phi"], dphi)
        worst["cost"] = max(worst["cost"], abs(self.last_cost - c_cpu))
        worst["cost_rel"] = max(worst["cost_rel"], abs(self.last_cost - c_cpu) / max(abs(c_cpu), 1e-9))
        if dphi > 0.05 or abs(self.last_cost - c_cpu) > 1e-3 * max(1.0, abs(c_cpu)):
            log(f"[selftest] {side} cpu cost {c_cpu:.6f} gpu {self.last_cost:.6f} swivel diff {dphi:.4f} deg")
        return pg

    def br(self, Mrod, W, hint):
        nonlocal t_cpu, t_gpu
        keep_phi, keep_roll = dict(self._phi), self._roll
        t0 = time.perf_counter()
        inside.append(1)
        rc = orig_br(self, Mrod, W, hint)
        inside.pop()
        t1 = time.perf_counter()
        self._phi, self._roll = keep_phi, keep_roll
        rg = gpu_br(self, Mrod, W, hint)
        t2 = time.perf_counter()
        t_cpu += t1 - t0
        t_gpu += t2 - t1
        worst["roll"] = max(worst["roll"], abs(np.degrees(rg - rc)))
        if abs(np.degrees(rg - rc)) > 0.3:
            keep2 = dict(self._phi)
            self._phi = dict(keep_phi)
            cc = self._roll_costs(np.array([rc, rg]))
            self._phi = keep2
            log(f"[selftest] roll cpu {np.degrees(rc):.3f} gpu {np.degrees(rg):.3f} deg, their costs (gpu measure) "
                f"{cc[0]:.6f} {cc[1]:.6f}")
        return rg
    G.best_pole = bp
    G.butt_roll = br
    b._phi, b._roll = {}, 0.0
    cyc, loop = meta.get("base_cycles", 0), meta.get("loop", False)
    for t in ts:
        b.evaluate(tr, t, (t / L) * cyc * b.idle_len if (loop and cyc) else t)
    log(f"[selftest] {clip}: {frames} frames, worst swivel {worst['phi']:.4f} deg, cost {worst['cost']:.2e} "
        f"(rel {worst['cost_rel']:.2e}), roll {worst['roll']:.3f} deg; best_pole+butt_roll cpu {t_cpu:.1f} s, "
        f"gpu {t_gpu:.1f} s")
    return worst


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("spec")
    ap.add_argument("out")
    ap.add_argument("--selftest", required=True, help="clip name")
    ap.add_argument("--frames", type=int, default=40)
    a = ap.parse_args()
    selftest(a.spec, a.out, a.selftest, a.frames)


if __name__ == "__main__":
    main()

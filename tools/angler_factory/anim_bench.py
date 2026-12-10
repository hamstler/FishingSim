"""Project Precision: timing of the angler clip factory per clip, CPU against GPU (anim_gpu.py).

    python -I tools/angler_factory/anim_bench.py SPEC OUT --device cpu|cuda [--par 5] [--clips a,b]
    python -I tools/angler_factory/anim_bench.py --compare CPU_OUT CUDA_OUT [--md REPORT.md]

Run: every clip in its own process (at most --par at once, OMP_NUM_THREADS=1), each solving its poses (OUT/pose_solve,
solved afresh when OUT has none) and baking its frames (anim_build.py --part: OUT/bake_parts/<clip>.*); the process's
wall time, CPU time and the solver's share go to OUT/timing/<clip>.json. Then the parts are joined into
OUT/frames.npz and clips.json as anim_build.py --jobs does (no glb) and anim_qa.py checks them (OUT/anim_qa.json).

Compare: per clip the CPU and GPU times and the largest differences of the baked frames: joint rotations (deg, every
joint's local rotation), the rod's placement (mm, deg) and the QA's measures (mm, deg, against each other).
"""
import argparse
import json
import os
import subprocess
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)


def one(spec, out, clip, device):
    """Child: solve and bake one clip, timed."""
    import anim_build as ab
    solve = [0.0]
    orig = ab.Builder.solve_track

    def timed(self, *a, **k):
        t0 = time.perf_counter()
        try:
            return orig(self, *a, **k)
        finally:
            solve[0] += time.perf_counter() - t0
    ab.Builder.solve_track = timed
    w0, c0 = time.perf_counter(), time.process_time()
    sys.argv = ["anim_build.py", spec, out, "--clips", clip, "--part", "--device", device]
    ab.main()
    rec = dict(clip=clip, device=device, wall_s=round(time.perf_counter() - w0, 2),
               cpu_s=round(time.process_time() - c0, 2), solve_wall_s=round(solve[0], 2))
    os.makedirs(os.path.join(out, "timing"), exist_ok=True)
    json.dump(rec, open(os.path.join(out, "timing", clip + ".json"), "w"), indent=1)
    print(f"[bench] {rec}")


def run(a):
    import anim_build as ab
    spec = json.load(open(ab.resolve(a.spec)))
    names = a.clips.split(",") if a.clips else list(spec["clips"].keys())
    env = dict(os.environ, OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1")
    logs = os.path.join(a.out, "bench_logs")
    os.makedirs(logs, exist_ok=True)
    t0 = time.perf_counter()
    todo, running, failed = list(names), [], []
    while todo or running:
        while todo and len(running) < a.par:
            n = todo.pop(0)
            f = open(os.path.join(logs, n + ".log"), "w", encoding="utf-8")
            p = subprocess.Popen([sys.executable, "-I", "-u", "-W", "ignore", os.path.abspath(__file__), a.spec, a.out,
                                  "--one", n, "--device", a.device], stdout=f, stderr=subprocess.STDOUT, env=env)
            running.append((n, p, f))
        for it in list(running):
            n, p, f = it
            if p.poll() is not None:
                running.remove(it)
                f.close()
                if p.returncode:
                    failed.append(n)
                print(f"[bench] {n} done ({p.returncode}) at {time.perf_counter() - t0:.0f} s", flush=True)
        time.sleep(0.5)
    if failed:
        raise SystemExit(f"[bench] failed: {failed}")
    wall = time.perf_counter() - t0
    # join the parts like anim_build --jobs (its bake_parallel skipped: the parts are there)
    ab.bake_parallel = lambda *x, **k: None
    sys.argv = ["anim_build.py", a.spec, a.out, "--jobs", "2", "--no-glb", "--clips", ",".join(names)]
    ab.main()
    json.dump(dict(device=a.device, par=a.par, wall_all_s=round(wall, 1), clips=names),
              open(os.path.join(a.out, "timing", "_run.json"), "w"), indent=1)
    print(f"[bench] {a.device}: {len(names)} clips in {wall:.0f} s (par {a.par}); QA next", flush=True)
    r = subprocess.run([sys.executable, "-I", os.path.join(HERE, "anim_qa.py"), a.spec, a.out, "--jobs", str(a.par)],
                       env=env)
    print(f"[bench] QA exit {r.returncode}")


def rot_deg(A, B):
    """Angles (deg) between rotation matrices A and B (..., 3, 3)."""
    c = (np.einsum("...ij,...ij->...", A, B) - 1.0) / 2.0
    return np.degrees(np.arccos(np.clip(c, -1.0, 1.0)))


def compare(a):
    cpu, gpu = a.compare
    dc, dg = np.load(os.path.join(cpu, "frames.npz")), np.load(os.path.join(gpu, "frames.npz"))
    qc = json.load(open(os.path.join(cpu, "anim_qa.json")))
    qg = json.load(open(os.path.join(gpu, "anim_qa.json")))
    names = json.load(open(os.path.join(cpu, "clips.json")))["clips"].keys()
    rows = []
    for n in names:
        tc = json.load(open(os.path.join(cpu, "timing", n + ".json"))) if os.path.exists(
            os.path.join(cpu, "timing", n + ".json")) else {}
        tg = json.load(open(os.path.join(gpu, "timing", n + ".json")))
        Lc, Lg = dc[f"{n}|local"].astype(np.float64), dg[f"{n}|local"].astype(np.float64)
        ang = float(rot_deg(Lc[..., :3, :3], Lg[..., :3, :3]).max())
        Mc, Mg = dc[f"{n}|Mrod"], dg[f"{n}|Mrod"]
        rod_mm = float(np.linalg.norm(Mc[:, :3, 3] - Mg[:, :3, 3], axis=1).max() * 1000)
        rod_deg = float(rot_deg(Mc[:, :3, :3], Mg[:, :3, :3]).max())
        rows.append(dict(clip=n, cpu_s=tc.get("wall_s"), cpu_cpu_s=tc.get("cpu_s"), cuda_s=tg["wall_s"],
                         cuda_cpu_s=tg["cpu_s"], solve_cpu=tc.get("solve_wall_s"), solve_cuda=tg["solve_wall_s"],
                         joint_deg=ang, rod_mm=rod_mm, rod_deg=rod_deg,
                         qa=qa_diff(qc.get("clips", qc).get(n, {}), qg.get("clips", qg).get(n, {}))))
    lines = ["| clip | CPU s (cpu time) | CUDA s (cpu time) | x | max joint dev deg | rod mm / deg | QA largest change |",
             "|---|---|---|---|---|---|---|"]
    tot_c = tot_g = 0.0
    for r in rows:
        tot_c += r["cpu_s"] or 0.0
        tot_g += r["cuda_s"]
        x = (r["cpu_s"] / r["cuda_s"]) if r["cpu_s"] else float("nan")
        q = r["qa"]
        qs = ", ".join(f"{k} {v:+.2f}" for k, v in q[:3]) if q else "-"
        lines.append(f"| {r['clip']} | {r['cpu_s']:.0f} ({r['cpu_cpu_s']:.0f}) | {r['cuda_s']:.0f} ({r['cuda_cpu_s']:.0f}) "
                     f"| {x:.1f} | {r['joint_deg']:.2f} | {r['rod_mm']:.1f} / {r['rod_deg']:.2f} | {qs} |")
    lines.append(f"| **total** | {tot_c:.0f} | {tot_g:.0f} | {tot_c / max(tot_g, 1e-9):.1f} | | | |")
    txt = "\n".join(lines)
    print(txt)
    if a.md:
        open(a.md, "w", encoding="utf-8").write(txt + "\n")
    json.dump(rows, open(os.path.join(gpu, "compare.json"), "w"), indent=1, default=float)


def flat(d, pre=""):
    out = {}
    if isinstance(d, dict):
        for k, v in d.items():
            out.update(flat(v, f"{pre}{k}."))
    elif isinstance(d, (int, float)) and not isinstance(d, bool):
        out[pre[:-1]] = float(d)
    return out


def qa_diff(c, g):
    """The QA's numbers that changed most between the two builds (name, GPU - CPU), largest first."""
    fc, fg = flat(c), flat(g)
    ds = [(k, fg[k] - fc[k]) for k in fc if k in fg and np.isfinite(fc[k]) and np.isfinite(fg[k])]
    return sorted(ds, key=lambda x: -abs(x[1]))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("spec", nargs="?")
    ap.add_argument("out", nargs="?")
    ap.add_argument("--device", default="cpu")
    ap.add_argument("--par", type=int, default=5)
    ap.add_argument("--clips", default="")
    ap.add_argument("--one", default="", help=argparse.SUPPRESS)
    ap.add_argument("--compare", nargs=2)
    ap.add_argument("--md", default="")
    a = ap.parse_args()
    if a.compare:
        compare(a)
    elif a.one:
        one(a.spec, a.out, a.one, a.device)
    else:
        run(a)


if __name__ == "__main__":
    main()

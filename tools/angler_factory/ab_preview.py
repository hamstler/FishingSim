"""A/B of animation-spec variants in minutes: every variant built at the same time in preview (anim_build --preview,
default 10 fps), only the clips the change touches, then anim_qa and anim_posture on each, and one table.

    python -I tools/angler_factory/ab_preview.py VARIANT.json [VARIANT.json ...] --clips hold_idle,reel_loop
        --seed X:/Gra/angler-factory-builds/v06r40 --root X:/Gra/angler-factory-builds/ab [--fps 10] [--gpu 2]

- The variants run in parallel: at most --gpu of them on the card (one card worker each: the card stays at 2
  processes), the rest on the CPU (--cpu-jobs workers each); a variant starts only while the free RAM covers its
  workers (ANIM_WORKER_GB, 3, each) plus ANIM_RAM_RESERVE_GB (4). Each build has anim_core's memory guard.
- Each variant's build folder starts from --seed's grips.npz and pose_solve (the solver's cache: keys a change does
  not touch are not solved again).
- The preview's frames read the poses as the full build does (angles, heights, grips, contacts); rates (the jerk
  rules D, the swivel's speed C) are coarser at 10 fps: judge those on the chosen variant's full build only
  (--full NAME builds that one at the spec's fps afterwards).
- Writes ROOT/ab_preview.md and .json: per variant the build's and the QA's seconds, the FAIL count by rule, rule
  I's angles and heights per clip, and anim_posture's FAIL codes.
"""
import argparse
import collections
import json
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import anim_core as ac  # noqa: E402


def name_of(p):
    return os.path.splitext(os.path.basename(p))[0]


def seed(b, src):
    os.makedirs(b, exist_ok=True)
    if src:
        if not os.path.isdir(os.path.join(b, "pose_solve")) and os.path.isdir(os.path.join(src, "pose_solve")):
            import shutil
            shutil.copytree(os.path.join(src, "pose_solve"), os.path.join(b, "pose_solve"))
        if not os.path.exists(os.path.join(b, "grips.npz")) and os.path.exists(os.path.join(src, "grips.npz")):
            import shutil
            shutil.copy(os.path.join(src, "grips.npz"), os.path.join(b, "grips.npz"))


def summary(b, clips):
    out = dict(fails={}, rule_i={}, posture={})
    try:
        q = json.load(open(os.path.join(b, "anim_qa.json"), encoding="utf-8"))
        out["fails"] = dict(collections.Counter(f.split(":")[0] for f in q.get("fails", [])))
        out["fail_text"] = q.get("fails", [])
        for k, v in q.get("clips", {}).items():
            h = v.get("height") if isinstance(v, dict) else None
            if h:
                out["rule_i"][k] = dict(arm_deg=h.get("upperarm_vertical_deg"), side_cm=h.get("elbow_side_cm"),
                                        reel_cm=h.get("reel_above_pelvis_cm"))
    except (OSError, ValueError) as e:
        out["qa_error"] = str(e)
    try:
        p = open(os.path.join(b, "posture", "anim_posture.md"), encoding="utf-8").read()
        codes = collections.Counter()
        for line in p.splitlines():
            if "**FAIL**" in line:
                codes[line.split("**FAIL**")[1].split()[0]] += 1
        out["posture"] = dict(codes)
    except OSError:
        pass
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("variants", nargs="+")
    ap.add_argument("--clips", required=True)
    ap.add_argument("--root", required=True)
    ap.add_argument("--seed", default="")
    ap.add_argument("--fps", type=float, default=10.0)
    ap.add_argument("--gpu", type=int, default=2, help="variants on the card at once (one card worker each)")
    ap.add_argument("--cpu-jobs", type=int, default=2, help="CPU workers of a variant off the card")
    ap.add_argument("--gpu-jobs", type=int, default=3, help="parallel bake workers of a variant on the card")
    ap.add_argument("--qa-jobs", type=int, default=4)
    ap.add_argument("--full", default="", help="afterwards build this variant at its spec's fps (the candidate)")
    a = ap.parse_args()
    py = sys.executable
    os.makedirs(a.root, exist_ok=True)
    env = dict(os.environ, OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1")
    wgb = float(os.environ.get("ANIM_WORKER_GB", "3"))
    reserve = float(os.environ.get("ANIM_RAM_RESERVE_GB", "4"))
    todo = [(name_of(v), os.path.abspath(v)) for v in a.variants]
    res = {n: dict(spec=s) for n, s in todo}
    running = []                                    # (name, popen, log, device, started, stage)
    t0 = time.time()

    def start_qa(n):
        b = os.path.join(a.root, n)
        sp = os.path.join(b, "preview_spec.json")
        log = open(os.path.join(b, "qa_ab.log"), "w", encoding="utf-8")
        cmd = (f'"{py}" -I "{HERE}/anim_qa.py" "{sp}" "{b}" --every 1 --clips {a.clips} --jobs {a.qa_jobs} & '
               f'"{py}" -I "{HERE}/anim_posture.py" "{sp}" "{b}" --clips {a.clips} --out "{os.path.join(b, "posture")}"')
        return subprocess.Popen(cmd, shell=True, stdout=log, stderr=subprocess.STDOUT, env=env), log

    while todo or running:
        while todo:
            ngpu = sum(1 for r in running if r[3] == "cuda" and r[5] == "build")
            dev = "cuda" if ngpu < a.gpu else "cpu"
            # a variant on the card bakes its clips in parallel too (--jobs > 1: the build's scheduler keeps up to
            # ANIM_GPU_HEAVY of them on the card and the rest on CPU workers); 2026-12-12: one card worker per
            # variant baked its clips one after another with the PC ~94 % idle
            workers = max(1, a.gpu_jobs) if dev == "cuda" else a.cpu_jobs
            fr = ac.free_ram_gb()
            if fr is not None and fr < wgb * workers + reserve:
                # never below the reserve, not even for the first variant (2026-12-12: the PC fell to 0.3 GB free
                # with A/Bs beside a bake and the game): wait for room
                if not running:
                    time.sleep(5.0)
                    continue
                break
            n, s = todo.pop(0)
            b = os.path.join(a.root, n)
            seed(b, a.seed)
            log = open(os.path.join(b, "build_ab.log"), "w", encoding="utf-8")
            cmd = [py, "-I", "-u", os.path.join(HERE, "anim_build.py"), s, b, "--no-glb", "--clips", a.clips,
                   "--device", dev, "--jobs", str(workers), "--preview", str(a.fps)]
            pr = subprocess.Popen(cmd, stdout=log, stderr=subprocess.STDOUT, env=env)
            running.append((n, pr, log, dev, time.time(), "build"))
            print(f"[ab] {n}: build on {dev} ({time.time() - t0:.0f} s)", flush=True)
            time.sleep(2.0)
        for r in list(running):
            n, pr, log, dev, st, stage = r
            if pr.poll() is None:
                continue
            running.remove(r)
            log.close()
            sec = round(time.time() - st)
            res[n][stage + "_s"] = sec
            res[n][stage + "_rc"] = pr.returncode
            print(f"[ab] {n}: {stage} rc={pr.returncode} in {sec} s", flush=True)
            if stage == "build" and pr.returncode == 0:
                p2, l2 = start_qa(n)
                running.append((n, p2, l2, "cpu", time.time(), "qa"))
        if running:
            time.sleep(1.0)
    for n in res:
        res[n].update(summary(os.path.join(a.root, n), a.clips))
    res["_wall_s"] = round(time.time() - t0)
    json.dump(res, open(os.path.join(a.root, "ab_preview.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    L = [f"# A/B preview ({a.fps:g} fps): {a.clips}", "", f"wall {res['_wall_s']} s", ""]
    for n, r in res.items():
        if n.startswith("_"):
            continue
        L.append(f"## {n}: build {r.get('build_s')} s (rc {r.get('build_rc')}), QA {r.get('qa_s')} s; "
                 f"anim_qa FAIL {sum(r.get('fails', {}).values())} {r.get('fails', {})}; posture {r.get('posture', {})}")
        for c, v in r.get("rule_i", {}).items():
            L.append(f"- {c}: arm L/R {v['arm_deg']} deg, elbow from the side {v['side_cm']} cm, reel {v['reel_cm']} cm")
        L.append("")
    open(os.path.join(a.root, "ab_preview.md"), "w", encoding="utf-8").write("\n".join(L))
    print("\n".join(L))
    if a.full:
        s = res[a.full]["spec"]
        b = os.path.join(a.root, a.full + "_full")
        seed(b, a.seed)          # not the preview's cache: its swivels were solved at the preview's frame steps
        print(f"[ab] full build of {a.full} -> {b}", flush=True)
        subprocess.call([py, "-I", "-u", os.path.join(HERE, "anim_build.py"), s, b, "--no-glb", "--clips", a.clips,
                         "--device", "cuda", "--jobs", str(max(1, a.gpu))], env=env)


if __name__ == "__main__":
    main()

"""Builds catalogue rods (specs/catalog/<id>.json) with rod_build.py, a few at a time, each into OUT/<id>/
(game GLB + LODs + <id>.json, no per-part masters). Skips a rod whose GLB is newer than its spec.

    python -I cad/rod_catalog_build.py OUT [--jobs 4] [--force] [--textures DIR] id [id ...]
        (ids without .json; "all" = every spec; textures: the shared texture folder, default OUT/textures if it
        exists (cad/rod_textures.py), else plain PBR factors)

Run it under the heavy queue in groups (cad/rod_catalog_build.sh does): each rod takes ~1-6 min of one core and
~1-2 GB of memory."""
import glob
import os
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
FACTORY = os.path.dirname(HERE)
SPECS = os.path.join(FACTORY, "specs", "catalog")
TIMEOUT = 1500          # s; the slowest rods (14 guides) take ~750 s with 8 builds running


def build(rid, out, force, textures=None):
    spec = os.path.join(SPECS, rid + ".json")
    dst = os.path.join(out, rid)
    glb = os.path.join(dst, rid + ".glb")
    if not force and os.path.exists(glb) and os.path.getmtime(glb) > os.path.getmtime(spec):
        return rid, "skip", 0.0
    os.makedirs(dst, exist_ok=True)
    t0 = time.time()
    # OCC is not deterministic here: the same boolean or loft now and then fails, crashes natively (0xC0000005)
    # or spins for ever in one build and works in the next. A build gets TIMEOUT s and one more try.
    rc = None
    for attempt in range(2):
        with open(os.path.join(dst, "build.log"), "w", encoding="utf-8") as log:
            try:
                rc = subprocess.run([sys.executable, "-I", os.path.join(HERE, "rod_build.py"), spec, dst,
                                     "--no-master"] + (["--textures", textures] if textures else []),
                                    stdout=log, stderr=subprocess.STDOUT, cwd=FACTORY,
                                    timeout=TIMEOUT).returncode
            except subprocess.TimeoutExpired:
                rc = "timeout"
        if rc == 0:
            break
    st = "ok" if rc == 0 else "FAIL %s" % (rc if rc == "timeout" else "rc=%d" % rc)
    return rid, st + (" (2nd try)" if attempt else ""), time.time() - t0


def main():
    out = sys.argv[1]
    jobs = int(sys.argv[sys.argv.index("--jobs") + 1]) if "--jobs" in sys.argv else 4
    force = "--force" in sys.argv
    skip = {sys.argv[sys.argv.index(k) + 1] for k in ("--jobs", "--textures") if k in sys.argv}
    textures = sys.argv[sys.argv.index("--textures") + 1] if "--textures" in sys.argv else os.path.join(out, "textures")
    textures = textures if os.path.isdir(textures) else None
    ids = [a for a in sys.argv[2:] if not a.startswith("--") and a not in skip]
    if ids == ["all"]:
        ids = sorted(os.path.splitext(os.path.basename(p))[0] for p in glob.glob(os.path.join(SPECS, "*.json")))
    with ThreadPoolExecutor(jobs) as ex:
        for rid, st, dt in ex.map(lambda r: build(r, out, force, textures), ids):
            print("[catalog-build] %-28s %s %.0f s" % (rid, st, dt), flush=True)


if __name__ == "__main__":
    main()

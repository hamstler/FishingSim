#!/bin/bash
# rod_catalog_build.sh OUT [GROUP=12] [JOBS=4]: builds every catalogue rod through the heavy queue, GROUP rods per
# queued job (each job stays well under the queue's 50 min stale-lock limit), JOBS at a time inside a job.
OUT=$1; GROUP=${2:-12}; JOBS=${3:-4}
HERE="$(cd "$(dirname "$0")" && pwd)"
PY=X:/Gra/FishingSim/build/venv/Scripts/python.exe
ids=($(ls "$HERE/../specs/catalog" | sed 's/\.json$//' | sort))
n=${#ids[@]}
for ((i = 0; i < n; i += GROUP)); do
  part=("${ids[@]:i:GROUP}")
  bash /x/Gra/heavy-queue/run.sh "rod-factory: catalog build $((i + 1))-$((i + ${#part[@]}))/$n" \
    "$PY" -I "$HERE/rod_catalog_build.py" "$OUT" --jobs "$JOBS" "${part[@]}"
done
grep -l "Traceback" "$OUT"/*/build.log 2>/dev/null | head
echo "[catalog-build] all groups done"

#!/bin/bash
# rod_catalog_build.sh OUT [GROUP=12] [JOBS=4] [STREAMS=1]: builds catalogue rods through the heavy queue, GROUP rods
# per queued job (each job stays well under the queue's 50 min stale-lock limit), JOBS at a time inside a job, STREAMS
# queued jobs at once (the queue has 3 slots since 2026-12-09).
# IDS_FILE=list.txt builds only the ids listed there (one per line); FORCE=1 rebuilds rods whose GLB is up to date.
OUT=$1; GROUP=${2:-12}; JOBS=${3:-4}; STREAMS=${4:-1}
HERE="$(cd "$(dirname "$0")" && pwd)"
PY=X:/Gra/FishingSim/build/venv/Scripts/python.exe
if [ -n "$IDS_FILE" ]; then
  ids=($(tr -d '\r' < "$IDS_FILE" | grep -v '^$' | sort))
else
  ids=($(ls "$HERE/../specs/catalog" | sed 's/\.json$//' | sort))
fi
force=(); [ "$FORCE" = "1" ] && force=(--force)
n=${#ids[@]}
stream() {
  local s=$1
  for ((i = s * GROUP; i < n; i += GROUP * STREAMS)); do
    local part=("${ids[@]:i:GROUP}")
    bash /x/Gra/heavy-queue/run.sh "rod-factory: catalog build $((i + 1))-$((i + ${#part[@]}))/$n" \
      "$PY" -I "$HERE/rod_catalog_build.py" "$OUT" --jobs "$JOBS" "${force[@]}" "${part[@]}"
  done
}
for ((s = 0; s < STREAMS; s++)); do
  stream "$s" &
  sleep 20          # let the queue see the previous job's memory before the next one asks for a slot
done
wait
grep -l "Traceback" "$OUT"/*/build.log 2>/dev/null | head
echo "[catalog-build] all groups done"

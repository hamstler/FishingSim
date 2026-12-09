#!/bin/bash
# Second build session (spincast, underspin, ice reels): build -> game GLB with LODs -> QA with thresholds, per spec.
#   bash tools/equipment_factory/cad/closed_run.sh [OUT] [IDS...]
# IDS are spec ids (reel_r078_...); default: every spec spec_closed_ice.py writes. Python CAD only (no Blender), a few
# models at a time (JOBS, default 4). Each model: OUT/<id>/ (parts, qa.json), OUT/game/<id>.glb + .json, logs.
OUT=${1:-X:/Gra/equipment-factory-builds/family_b}; shift
HERE="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(cd "$HERE/../../.." && pwd)"
P=${PY:-X:/Gra/FishingSim/build/venv/Scripts/python.exe}
S="$ROOT/tools/equipment_factory/specs"
IDS="$*"
[ -z "$IDS" ] && IDS=$("$P" -I "$HERE/spec_closed_ice.py" | awk '/^reel_/ {print $1}')
mkdir -p "$OUT/game"
one() {
  id=$1
  "$P" -I "$HERE/closed_build.py" "$S/$id.json" "$OUT/$id" > "$OUT/$id.log" 2>&1 || { echo "$id BUILD FAILED"; return; }
  "$P" -I "$HERE/closed_game.py" "$OUT/$id" "$OUT/game/$id.glb" --spec "$S/$id.json" > "$OUT/$id.game.log" 2>&1 \
    || { echo "$id GAME FAILED"; return; }
  "$P" -I "$HERE/closed_qa.py" "$OUT/$id" "$OUT/$id/qa.json" --spec "$S/$id.json" --game "$OUT/game/$id.json" \
    > "$OUT/$id.qa.log" 2>&1 || { echo "$id QA CRASHED"; return; }
  tail -n 1 "$OUT/$id.qa.log"
}
N=${JOBS:-4}
for id in $IDS; do
  while [ "$(jobs -rp | wc -l)" -ge "$N" ]; do sleep 2; done
  one "$id" &
done
wait
"$P" -I "$HERE/closed_summary.py" "$OUT" $IDS

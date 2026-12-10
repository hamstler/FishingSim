#!/bin/bash
# Second build session (spincast, underspin, ice reels): build -> game GLB with LODs -> QA with thresholds, per spec.
#   bash tools/equipment_factory/cad/closed_run.sh [OUT] [IDS...]
# IDS are spec ids (reel_r078_...); default: every spec spec_closed_ice.py writes. Python CAD only (no Blender), a few
# models at a time (JOBS, default 3; the heavy queue decides what runs). Each model: OUT/<id>/ (parts, qa.json), OUT/game/<id>.glb + .json, logs.
OUT=${1:-X:/Gra/equipment-factory-builds/family_b}; shift
HERE="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(cd "$HERE/../../.." && pwd)"
P=${PY:-X:/Gra/FishingSim/build/venv/Scripts/python.exe}
S="$ROOT/tools/equipment_factory/specs"
IDS="$*"
[ -z "$IDS" ] && IDS=$("$P" -I "$HERE/spec_closed_ice.py" | awk '/^reel_/ {print $1}')
mkdir -p "$OUT/game"
# Every step is its own heavy-queue job (the queue frees a slot after 50 minutes, so build and QA are never one job;
# QA of a 15-part spinning reel takes ~30 min). A crashed step is run again (OCC segfaults and null booleans came
# and went under load on 2026-12-09/10 with the same input).
Q() { bash /x/Gra/heavy-queue/run.sh "reel-build-2: $1" "${@:2}"; }
retry() { for t in 1 2 3; do "$@" && return 0; done; return 1; }
one() {
  id=$1
  retry Q "build $id" "$P" -I "$HERE/closed_build.py" "$S/$id.json" "$OUT/$id" > "$OUT/$id.log" 2>&1     || { echo "$id BUILD FAILED"; return; }
  retry Q "game $id" "$P" -I "$HERE/closed_game.py" "$OUT/$id" "$OUT/game/$id.glb" --spec "$S/$id.json"     > "$OUT/$id.game.log" 2>&1 || { echo "$id GAME FAILED"; return; }
  # QA of a spinning reel (15 parts, ~45-57 min with dense samples) runs in 3 parts, each its own job; the join only
  # reads the parts' json and judges the gates
  n=1; grep -q '"generator": "reel_spin_family"' "$S/$id.json" && n=${QA_PARTS:-3}
  QA=("$P" -I "$HERE/closed_qa.py" "$OUT/$id" "$OUT/$id/qa.json" --spec "$S/$id.json" --game "$OUT/game/$id.json")
  if [ "$n" -eq 1 ]; then
    retry Q "qa $id" "${QA[@]}" > "$OUT/$id.qa.log" 2>&1 || { echo "$id QA CRASHED"; return; }
  else
    for k in $(seq 1 "$n"); do
      retry Q "qa $id $k/$n" "${QA[@]}" --part "$k/$n" > "$OUT/$id.qa$k.log" 2>&1 || { echo "$id QA $k/$n CRASHED"; return; }
    done
    "${QA[@]}" --join "$n" > "$OUT/$id.qa.log" 2>&1 || { echo "$id QA JOIN FAILED"; return; }
  fi
  grep "^\[cqa\] $id " "$OUT/$id.qa.log"
}
N=${JOBS:-3}
for id in $IDS; do
  while [ "$(jobs -rp | wc -l)" -ge "$N" ]; do sleep 2; done
  one "$id" &
done
wait
"$P" -I "$HERE/closed_summary.py" "$OUT" $IDS

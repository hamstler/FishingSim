#!/bin/bash
# Hook-bait factory: builds the hooks (B-rep) and the benchmark baits, renders and exports, one Blender job at a time
# through the heavy queue.
#   bash tools/equipment_factory/cad/bait_run.sh OUT [RENDER_SETS] [RES] [SAMPLES] [ids...]
#     RENDER_SETS: clay,mat,scale,wire (default) or none;  ids: bait spec ids (bait_corn_2 ...) or hook:<hook id>
OUT=${1:-X:/Gra/equipment-factory-builds/bait}; SETS=${2:-clay,mat,scale,wire}; RES=${3:-1400x1050}; SPP=${4:-96}
shift 4 2>/dev/null
HERE="$(cd "$(dirname "$0")/.." && pwd)"
PY=X:/Gra/FishingSim/build/venv/Scripts/python.exe
B="C:/Program Files/Blender Foundation/Blender 5.3/blender.exe"
[ -z "$SKIP_HOOKS" ] && "$PY" -I "$HERE/cad/bait_hook.py" "$HERE/specs/bait_hooks.json" "$OUT/hooks"
IDS=("$@")
[ ${#IDS[@]} -eq 0 ] && IDS=(bait_rosowka_threaded bait_maggots_3 bait_corn_2 bait_boilie_hair bait_bread_flake bait_livebait_ukleja)
for id in "${IDS[@]}"; do
  if [[ $id == hook:* ]]; then SPEC=$id; DIR="$OUT/${id#hook:}"; else SPEC="$HERE/specs/$id.json"; DIR="$OUT/$id"; fi
  EXP=--export; [[ $id == hook:* ]] && EXP=
  bash /x/Gra/heavy-queue/run.sh "bait-factory: $id" "$B" -b --factory-startup --python "$HERE/efactory/bait_build.py" -- \
    "$SPEC" "$DIR" --hooks "$OUT/hooks" --render "$SETS" --res "$RES" --samples "$SPP" $EXP 2>&1 \
    | grep -E "\[bait\]|\[export\]|Error|Traceback|line [0-9]+|heavy-queue"
done

#!/bin/bash
# rod_render.sh BUILD OUT [SHOTS] [SAMPLES] [extra rod_clay.py args] -> clay renders through the heavy queue + sheets
BUILD=$1; OUT=$2; SHOTS=${3:-}; SPP=${4:-96}; shift 4 2>/dev/null
HERE="$(cd "$(dirname "$0")" && pwd)"
B="C:/Program Files/Blender Foundation/Blender 5.3/blender.exe"
mkdir -p "$OUT"
bash /x/Gra/heavy-queue/run.sh "rod-factory: clay ${SHOTS:-all}" "$B" -b --factory-startup --python "$HERE/rod_clay.py" -- \
  "$BUILD" "$OUT" --shots "$SHOTS" --samples "$SPP" "$@" 2>&1 | grep -E "\[rod_clay\]|\[studio\] wrote|Error|Traceback|heavy-queue"

#!/bin/bash
# lure_render.sh ID MODE VIEWS [RES] [SAMPLES] [extra lure_blender.py args...]
#   builds nothing: renders BUILD/ID.glb (from cad/lure_build.py) through the heavy queue into BUILD/renders/ID/
#   MODE clay|mat. Env: LURE_BUILD (default X:/Gra/equipment-factory-builds/lures), PREFIX (default MODE_)
ID=$1; MODE=$2; VIEWS=$3; RES=${4:-1600x1000}; SPP=${5:-128}; shift 5 2>/dev/null
HERE="$(cd "$(dirname "$0")/.." && pwd)"
BUILD=${LURE_BUILD:-X:/Gra/equipment-factory-builds/lures}
# a series size (cad/lure_series.py) has its expanded spec in BUILD/specs/
SPEC="$HERE/specs/$ID.json"; [ -f "$SPEC" ] || SPEC="$BUILD/specs/$ID.json"
B="C:/Program Files/Blender Foundation/Blender 5.3/blender.exe"
BUILD=${LURE_BUILD:-X:/Gra/equipment-factory-builds/lures}
OUT="$BUILD/renders/$ID"
mkdir -p "$OUT"
bash /x/Gra/heavy-queue/run.sh "lure-factory: $MODE $ID" "$B" -b --factory-startup --python "$HERE/efactory/lure_blender.py" -- \
  "$BUILD" "$ID" "$OUT" --mode "$MODE" --spec "$SPEC" --views "$VIEWS" --res "$RES" --samples "$SPP" \
  --prefix "${PREFIX:-${MODE}_}" "$@" 2>&1 | grep -E "\[lure\]|Error|Traceback|line [0-9]+|wrote" | sed 's/.*wrote //'

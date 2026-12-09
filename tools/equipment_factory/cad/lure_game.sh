#!/bin/bash
# lure_game.sh ID [extra lure_game.py args...]
#   builds the lower-tessellation variants (wire parts of LOD1-3: LURE_TESS 0.15/0.08/0.05, BUILD/tess/tNNN/), then
#   bakes and exports the game GLBs (hero + LOD1-3) of BUILD/ID.glb through the heavy queue into BUILD/game/
#   Env: LURE_BUILD (default X:/Gra/equipment-factory-builds/lures)
ID=$1; shift
HERE="$(cd "$(dirname "$0")/.." && pwd)"
B="C:/Program Files/Blender Foundation/Blender 5.3/blender.exe"
PY=X:/Gra/FishingSim/build/venv/Scripts/python.exe
BUILD=${LURE_BUILD:-X:/Gra/equipment-factory-builds/lures}
OUT="$BUILD/game"
mkdir -p "$OUT"
for t in 015 008 005; do
  LURE_TESS=0.${t#0} "$PY" -I "$HERE/cad/lure_build.py" "$HERE/specs/$ID.json" --out "$BUILD/tess/t$t" | grep -v "^\[lure\] lure" 
done
bash /x/Gra/heavy-queue/run.sh "lure-factory: game $ID" "$B" -b --factory-startup --python "$HERE/efactory/lure_game.py" -- \
  "$BUILD" "$ID" "$OUT" --spec "$HERE/specs/$ID.json" "$@" 2>&1 | grep -E "\[game\]|Error|Traceback|line [0-9]+|rror"

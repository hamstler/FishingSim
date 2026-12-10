#!/bin/bash
# clay_run.sh TAG OUTDIR PARTS VIEWS [RES] [SAMPLES] [extra clay.py args...] -> renders through the heavy queue + sheet
TAG=$1; OUT=$2; PARTS=$3; VIEWS=$4; RES=${5:-800x600}; SPP=${6:-48}; shift 6 2>/dev/null
HERE="$(cd "$(dirname "$0")" && pwd)"
B="C:/Program Files/Blender Foundation/Blender 5.3/blender.exe"
SRC=${CLAY_SRC:-X:/Gra/equipment-factory-builds/v02/parts}
bash /x/Gra/heavy-queue/run.sh "model-catalog: clay $TAG" "$B" -b --factory-startup --python "$HERE/clay.py" -- \
  "$SRC" "$OUT" --parts "$PARTS" --views "$VIEWS" --res "$RES" --samples "$SPP" --prefix "${TAG}_" "$@" 2>&1 \
  | grep -E "\[clay\]|Error|Traceback" 
FILES=()
IFS=',' read -ra VS <<< "$VIEWS"
for v in "${VS[@]}"; do n=${v#macro:}; n=${n%%:*}; FILES+=("$OUT/${TAG}_$n.png"); done
python "$HERE/sheet.py" "$OUT/${TAG}_sheet.jpg" 2 "${FILES[@]}"
echo "$OUT/${TAG}_sheet.jpg"

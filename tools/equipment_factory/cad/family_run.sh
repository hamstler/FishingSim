#!/bin/bash
# family_run.sh TAG PARTS_DIR OUT_DIR VIEWS [RES] [SAMPLES] [family_render.py args...]
# Renders a catalogue reel through the heavy queue (headless Blender) and joins the views into OUT/TAG_sheet.jpg.
TAG=$1; SRC=$2; OUT=$3; VIEWS=$4; RES=${5:-1200x900}; SPP=${6:-64}; shift 6 2>/dev/null
HERE="$(cd "$(dirname "$0")" && pwd)"
B="C:/Program Files/Blender Foundation/Blender 5.3/blender.exe"
mkdir -p "$OUT"
bash /x/Gra/heavy-queue/run.sh "reel-references: render $TAG" "$B" -b --factory-startup --python "$HERE/family_render.py" -- \
  "$SRC" "$OUT" --views "$VIEWS" --res "$RES" --samples "$SPP" --prefix "${TAG}_" "$@" 2>&1 | grep -E "\[render\]|Error|Traceback"
FILES=()
IFS=',' read -ra VS <<< "$VIEWS"
for v in "${VS[@]}"; do n=${v#macro:}; n=${n%%:*}; FILES+=("$OUT/${TAG}_$n.png"); done
python "$HERE/sheet.py" "$OUT/${TAG}_sheet.jpg" ${COLS:-3} "${FILES[@]}"
echo "$OUT/${TAG}_sheet.jpg"

#!/bin/bash
# Renders of the second build session's reels (spincast, underspin, ice): PBR and clay sheets per model and an
# overview, the same studio and materials as the first session's stage 1 (cad/family_render.py, unchanged).
#   bash tools/equipment_factory/cad/closed_render.sh [BUILDS] [OUT] [RES] [SPP] [IDS...]
# Every Blender run goes through the heavy queue (headless); models run in parallel (the queue has three slots).
F=${1:-X:/Gra/equipment-factory-builds/family_b}; OUT=${2:-$F/renders}; RES=${3:-1200x900}; SPP=${4:-64}
shift 4 2>/dev/null
HERE="$(cd "$(dirname "$0")" && pwd)"
BL="C:/Program Files/Blender Foundation/Blender 5.3/blender.exe"
P=${PY:-X:/Gra/FishingSim/build/venv/Scripts/python.exe}
IDS="$*"
[ -z "$IDS" ] && IDS=$(ls -d "$F"/reel_*/ | xargs -n1 basename)
mkdir -p "$OUT"
render() {   # TAG SRC VIEWS UP LOOK
  bash /x/Gra/heavy-queue/run.sh "reel-build-2: render $1" "$BL" -b --factory-startup --python "$HERE/family_render.py" -- \
    "$2" "$OUT" --views "$3" --res "$RES" --samples "$SPP" --prefix "${1}_" --look "$5" --zoom ${ZOOM:-1.3} --up "$4" 2>&1 \
    | grep -E "\[render\]|Error|Traceback"
  FILES=()
  IFS=',' read -ra VS <<< "$3"
  for v in "${VS[@]}"; do FILES+=("$OUT/${1}_$v.png"); done
  "$P" "$HERE/sheet.py" "$OUT/${1}_sheet.jpg" 3 "${FILES[@]}"
}
one() {
  id=$1
  gen=$(grep -o '"generator": "[a-z_]*"' "$F/$id/parts.json" | head -n 1)
  under=$(grep -o '"mount": "under"' "$HERE/../specs/$id.json")
  if [[ $gen == *reel_spincast* && -z $under ]]; then
    V=q34_l,side_l,front,q34,q34_back,back; UP=-z             # spincast: the foot down, the button seen from behind
  elif [[ $gen == *reel_spincast* || $gen == *reel_spin_family* ]]; then
    V=q34_l,side_l,front,q34,q34_back,side_r; UP=-z           # underspin, ice spinning: under the rod
  else
    V=q34_l,side_l,front,q34,q34_back,side_r; UP=-z           # inline and straight ice reels: under the rod
  fi
  render "${id}_pbr" "$F/$id" "$V" "$UP" pbr > /dev/null
  render "${id}_clay" "$F/$id" "q34_l,side_l,q34" "$UP" clay > /dev/null
  echo "$id rendered"
}
for id in $IDS; do one "$id" & done
wait
FILES=()
for id in $IDS; do FILES+=("$OUT/${id}_pbr_q34_l.png"); done
"$P" "$HERE/sheet.py" "$OUT/overview.jpg" 5 "${FILES[@]}"
echo "$OUT/overview.jpg"

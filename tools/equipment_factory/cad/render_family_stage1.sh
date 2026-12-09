#!/bin/bash
# Stage 1 of the catalogue reels: PBR and clay sheets of every built model, then an overview of all models side by side.
#   bash tools/equipment_factory/cad/render_family_stage1.sh [BUILDS] [OUT] [RES] [SPP]
# BUILDS holds build_family.py outputs (one folder per model, named below). Every Blender run goes through the heavy
# queue (family_run.sh); the models run in parallel (the queue has three slots).
F=${1:-X:/Gra/equipment-factory-builds/family}; OUT=${2:-$F/renders}; RES=${3:-1200x900}; SPP=${4:-64}
HERE="$(cd "$(dirname "$0")" && pwd)"
MODELS=${MODELS:-"r001_c2500s r001_4000 r018_2500 r018_4000 r054_5000c r034_200 r031_200 r031_100 r083_1002 r083_463"}
mkdir -p "$OUT"
one() {
  m=$1
  case $m in
    r083*) V=side_l,q34_l,front,side_r,q34_back,top; Z=1.2;;   # centrepin: the handle face is -X; a flat disc: wider frame
    r034*|r031*) V=q34_l,side_l,front,q34,top,back; Z=1.6;;   # baitcasters: crank side first
    *) V=side_r,q34,q34_back,side_l,front,back; Z=1.6;;
  esac
  COLS=3 bash "$HERE/family_run.sh" "${m}_pbr" "$F/$m" "$OUT" "$V" "$RES" "$SPP" --look pbr --zoom $Z >/dev/null
  COLS=2 bash "$HERE/family_run.sh" "${m}_clay" "$F/$m" "$OUT" "${V%%,front*}" "$RES" "$SPP" --look clay --zoom $Z >/dev/null
  echo "$m done"
}
for m in $MODELS; do one "$m" & done
wait
# overview: the q34 picture of every model (the crank-side one for baitcasters and centrepins)
FILES=()
for m in $MODELS; do
  case $m in r083*|r034*|r031*) FILES+=("$OUT/${m}_pbr_q34_l.png");; *) FILES+=("$OUT/${m}_pbr_q34.png");; esac
done
python "$HERE/sheet.py" "$OUT/stage1_overview.jpg" 5 "${FILES[@]}"
echo "$OUT/stage1_overview.jpg"

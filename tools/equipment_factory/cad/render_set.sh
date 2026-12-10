#!/bin/bash
# The V0.2 control render set (clay only): views, macros, exploded, wireframe, empty spool and winding fills.
#   bash tools/equipment_factory/cad/render_set.sh OUT [RES] [SAMPLES]
OUT=${1:-X:/Gra/equipment-factory-builds/v02/clay/final}; RES=${2:-1600x1200}; SPP=${3:-128}
HERE="$(cd "$(dirname "$0")" && pwd)"
ALL=Body,CoverL,CoverR,Spool,DragKnob,Rotor,Bail,Roller,Crank,Knob
R="bash $HERE/clay_run.sh"
[ -z "$ONLY_MACROS" ] && $R v02 "$OUT" $ALL side_r,side_l,front,back,top,q34,q34_back,q34_low "$RES" "$SPP"
$R macro "$OUT" $ALL "macro:body:0/-20/0:0.8/-0.25/-0.45:38,macro:rotor:0/14/0:0.75/0.35/-0.5:36,macro:spool:0/32/0:0.85/0.3/-0.35:30" "$RES" "$SPP"
[ -z "$ONLY_MACROS" ] && $R exploded "$OUT" $ALL q34,side_r "$RES" "$SPP" --explode 30
[ -z "$ONLY_MACROS" ] && $R wire "$OUT" $ALL q34,side_r "$RES" 32 --wire
for f in 000 025 050 075 100; do
  P=Spool,DragKnob,Rotor; [ "$f" != "000" ] && P=$P,Line_$f
  $R fill$f "$OUT" $P "macro:side:0/30/0:1/0.12/-0.25:32" 1000x750 64
done
python "$HERE/sheet.py" "$OUT/fill_sheet.jpg" 5 "$OUT"/fill000_side.png "$OUT"/fill025_side.png "$OUT"/fill050_side.png "$OUT"/fill075_side.png "$OUT"/fill100_side.png
echo done

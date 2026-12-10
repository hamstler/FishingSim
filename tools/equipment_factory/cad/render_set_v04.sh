#!/bin/bash
# The V0.4 render set: the G2 housing against V0.3 from identical cameras (clay), zebra on both (the test of the
# surface), glossy, final PBR, body macros and the foot. Every Blender run goes through the heavy queue (clay_run.sh).
#   bash tools/equipment_factory/cad/render_set_v04.sh [OUT] [RES] [SPP]     (ONLY=compare,zebra,... picks steps)
OUT=${1:-X:/Gra/equipment-factory-builds/v04/final}; RES=${2:-1600x1200}; SPP=${3:-96}
HERE="$(cd "$(dirname "$0")" && pwd)"
V4=X:/Gra/equipment-factory-builds/v04/parts
V3=X:/Gra/equipment-factory-builds/v03/parts
ALL=Body,SidePlate,RearProtector,Screws,Spool,LineClip,DragKnob,Rotor,BailArm,Roller,BailWire,BailHolder,BailScrews,Crank,Knob
FRAME=-14/5/29/90
VIEWS=side_r,side_l,front,back,top,q34,q34_back,q34_low
R="bash $HERE/clay_run.sh"
MACROS="macro:body:0/-20/0:0.8/-0.25/-0.45:38,macro:bodyl:0/-20/0:-0.8/-0.25/-0.45:38,macro:foot:0/2/62:0.85/-0.2/0.45:44,macro:crank:-40/-17/30:-0.8/0.4/-0.3:34"
mkdir -p "$OUT"
step() { case ",${ONLY:-all}," in *",all,"*|*",$1,"*) return 0;; *) return 1;; esac; }

if step compare; then
  # V0.3's clay set from render_set_v03.sh (same frame and resolution) is reused when it exists
  V3F=X:/Gra/equipment-factory-builds/v03/final
  if [ -f "$V3F/v03_q34.png" ]; then cp "$V3F"/v03_*.png "$OUT"/; else CLAY_SRC=$V3 $R v03 "$OUT" $ALL $VIEWS "$RES" "$SPP" --frame $FRAME; fi
  CLAY_SRC=$V4 $R v04 "$OUT" $ALL $VIEWS "$RES" "$SPP" --frame $FRAME
  for v in side_r side_l q34 q34_back front q34_low; do
    python "$HERE/sheet.py" "$OUT/compare_$v.jpg" 2 "$OUT/v03_$v.png" "$OUT/v04_$v.png"
  done
fi
if step zebra; then
  CLAY_SRC=$V3 $R zebra3 "$OUT" $ALL q34,side_r,q34_back,side_l "$RES" 64 --look zebra --frame $FRAME
  CLAY_SRC=$V4 $R zebra4 "$OUT" $ALL q34,side_r,q34_back,side_l "$RES" 64 --look zebra --frame $FRAME
  for v in q34 side_r q34_back side_l; do
    python "$HERE/sheet.py" "$OUT/zebra_compare_$v.jpg" 2 "$OUT/zebra3_$v.png" "$OUT/zebra4_$v.png"
  done
fi
step glossy && CLAY_SRC=$V4 $R glossy "$OUT" $ALL q34,side_r,q34_back,q34_low "$RES" "$SPP" --look glossy --frame $FRAME
step pbr && CLAY_SRC=$V4 $R pbr "$OUT" $ALL,Line_075 q34,q34_back,side_r,side_l,q34_low "$RES" "$SPP" --look pbr --frame $FRAME
step macro && CLAY_SRC=$V4 $R macro "$OUT" $ALL "$MACROS" "$RES" "$SPP"
step macropbr && CLAY_SRC=$V4 $R macropbr "$OUT" $ALL,Line_075 "$MACROS" "$RES" "$SPP" --look pbr
echo done

#!/bin/bash
# The V0.3 render set: clay / glossy inspection / zebra / final PBR, V0.2 vs V0.3 from identical cameras, macros
# (body, rotor, empty spool, bail, crank, winding), exploded view, wireframe and winding fills 0-100 %.
# Every Blender run goes through the heavy queue (clay_run.sh).
#   bash tools/equipment_factory/cad/render_set_v03.sh [OUT] [RES] [SPP]
OUT=${1:-X:/Gra/equipment-factory-builds/v03/final}; RES=${2:-1600x1200}; SPP=${3:-96}
HERE="$(cd "$(dirname "$0")" && pwd)"
V3=X:/Gra/equipment-factory-builds/v03/parts
V2=X:/Gra/equipment-factory-builds/v02/parts_frozen
ALL3=Body,SidePlate,RearProtector,Screws,Spool,LineClip,DragKnob,Rotor,BailArm,Roller,BailWire,BailHolder,BailScrews,Crank,Knob
ALL2=Body,CoverL,CoverR,Spool,DragKnob,Rotor,Bail,Roller,Crank,Knob
# one framing for both versions (centre x/y/z and radius, mm): identical cameras
FRAME=-14/5/29/90
VIEWS=side_r,side_l,front,back,top,q34,q34_back,q34_low
R="bash $HERE/clay_run.sh"
MACROS="macro:body:0/-20/0:0.8/-0.25/-0.45:38,macro:rotor:0/14/0:0.75/0.35/-0.5:36,macro:bail:25/32/3:0.9/0.35/-0.3:17,macro:crank:-40/-17/30:-0.8/0.4/-0.3:34"
mkdir -p "$OUT"
step() { case ",${ONLY:-all}," in *",all,"*|*",$1,"*) return 0;; *) return 1;; esac; }

if step compare; then
  CLAY_SRC=$V2 $R v02 "$OUT" $ALL2 $VIEWS "$RES" "$SPP" --frame $FRAME --normals weld
  CLAY_SRC=$V3 $R v03 "$OUT" $ALL3 $VIEWS "$RES" "$SPP" --frame $FRAME
  for v in side_r q34 q34_back front q34_low; do
    python "$HERE/sheet.py" "$OUT/compare_$v.jpg" 2 "$OUT/v02_$v.png" "$OUT/v03_$v.png"
  done
fi
step glossy && CLAY_SRC=$V3 $R glossy "$OUT" $ALL3 q34,side_r,q34_back,q34_low "$RES" "$SPP" --look glossy --frame $FRAME
step zebra && CLAY_SRC=$V3 $R zebra "$OUT" $ALL3 q34,side_r,q34_back "$RES" 64 --look zebra --frame $FRAME
step pbr && CLAY_SRC=$V3 $R pbr "$OUT" $ALL3,Line_075 q34,q34_back,side_r,q34_low "$RES" "$SPP" --look pbr --frame $FRAME
step macro && CLAY_SRC=$V3 $R macro "$OUT" $ALL3 "$MACROS" "$RES" "$SPP"
step macropbr && CLAY_SRC=$V3 $R macropbr "$OUT" $ALL3,Line_075 "$MACROS,macro:winding:0/32/0:1/0.12/-0.25:30" "$RES" "$SPP" --look pbr
step spool && CLAY_SRC=$V3 $R spool "$OUT" Spool,LineClip,DragKnob,Rotor "macro:empty:0/30/0:0.85/0.3/-0.45:32,macro:emptyfront:0/40/0:0.35/1/-0.3:30" "$RES" "$SPP"
step exploded && CLAY_SRC=$V3 $R exploded "$OUT" $ALL3 q34,side_r "$RES" "$SPP" --explode 30
step wire && CLAY_SRC=$V3 $R wire "$OUT" $ALL3 q34,side_r "$RES" 32 --wire
if step fill; then
  for f in 000 025 050 075 100; do
    P=Spool,LineClip,DragKnob,Rotor; [ "$f" != "000" ] && P=$P,Line_$f
    CLAY_SRC=$V3 $R fill$f "$OUT" $P "macro:side:0/30/0:1/0.12/-0.25:32" 1000x750 64 --look pbr
  done
  python "$HERE/sheet.py" "$OUT/fill_sheet.jpg" 5 "$OUT"/fill000_side.png "$OUT"/fill025_side.png "$OUT"/fill050_side.png "$OUT"/fill075_side.png "$OUT"/fill100_side.png
fi
echo done

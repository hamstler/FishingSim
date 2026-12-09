#!/bin/bash
# The rod's control render set (clay): every view and close-up from the parts, wireframes, and the game GLB straight
# and bent (4 degrees per joint), then contact sheets.   bash tools/equipment_factory/cad/rod_render_set.sh BUILD OUT [SPP]
BUILD=$1; OUT=$2; SPP=${3:-96}
HERE="$(cd "$(dirname "$0")" && pwd)"
R="bash $HERE/rod_render.sh $BUILD $OUT"
$R "" $SPP
$R handle_q34_below,seat_q34,stripper,guide_whip,tip_top 48 --wire --prefix wire_
$R full_side,handle_q34_below 48 --game --prefix glb_
$R bent_side 64 --game --bend -4 --prefix glb_
for L in 1 2 3; do $R handle_q34_below 32 --game --lod $L --prefix lod${L}_; done
S="python $HERE/rod_sheet.py"
$S "$OUT/sheet_full.jpg" 1800 "$OUT/full_side.png" + "$OUT/full_q34.png" + "$OUT/glb_full_side.png" + "$OUT/glb_bent_side.png"
$S "$OUT/sheet_views.jpg" 1800 "$OUT/handle_side.png" + "$OUT/handle_q34_below.png" + "$OUT/seat_q34.png" "$OUT/seat_top.png"
$S "$OUT/sheet_details.jpg" 1800 "$OUT/nut_thread.png" "$OUT/hood_mouth.png" "$OUT/butt_cap.png" + "$OUT/stripper.png" "$OUT/stripper_front.png" "$OUT/guide_whip.png" + "$OUT/guide_small_side.png" "$OUT/tip_top.png" "$OUT/ferrule.png"
$S "$OUT/sheet_wire.jpg" 1800 "$OUT/wire_handle_q34_below.png" + "$OUT/wire_seat_q34.png" "$OUT/wire_stripper.png" "$OUT/wire_guide_whip.png" + "$OUT/wire_tip_top.png" "$OUT/hook_keeper.png" "$OUT/glb_handle_q34_below.png"
$S "$OUT/sheet_lods.jpg" 1800 "$OUT/glb_handle_q34_below.png" "$OUT/lod1_handle_q34_below.png" + "$OUT/lod2_handle_q34_below.png" "$OUT/lod3_handle_q34_below.png"
echo done

#!/bin/bash
# Project Precision: build a character with outfit.py and run every QA on it (the shared villager animations and the
# game's own fishing clips). Usage (run through /x/Gra/heavy-queue/run.sh):
#   bash tools/angler_factory/build_qa.sh SPEC OUT_DIR ID REFERENCE GAME_CLIPS_GLB
#   e.g. specs/angler_v03.json X:/Gra/angler-factory-builds/final_v12 angler_v03 mh_male_worker \
#        X:/Gra/angler-factory-builds/game_clips/angler_anim_v05_1213.glb
# Writes OUT_DIR/qa_summary.txt (one line per check, PASS/FAIL).
set -u
PY=${PY:-X:/Gra/FishingSim/build/venv/Scripts/python.exe}
T=$(cd "$(dirname "$0")" && pwd)
SPEC=$1; B=$2; ID=$3; REF=$4; CLIPS=$5
# QA_ONLY=1: only the checks, on what OUT_DIR holds
if [ "${QA_ONLY:-0}" != 1 ]; then
  $PY -I $T/outfit.py $SPEC $B --size 2048 --folds X:/Gra/angler-factory-builds/v03g/folds > $B.build.log 2>&1 || { echo "build FAIL"; exit 1; }
fi
M=$B/$ID.glb
$PY -I $T/see_qa.py $M > $B/see_qa.log 2>&1; s1=$?
$PY -I $T/cloth_qa.py $M --frames 12 --out $B/cloth_qa > $B/cloth_qa.log 2>&1; s2=$?
$PY -I $T/cloth_qa.py $M --frames 12 --anims $CLIPS --out $B/cloth_qa_game > $B/cloth_qa_game.log 2>&1; s3=$?
$PY -I $T/qa.py $M --fit-pelvis --reference $REF --out $B/qa > $B/qa.log 2>&1; s4=$?
$PY -I $T/qa.py $M --anims $CLIPS --out $B/qa_game > $B/qa_game.log 2>&1; s5=$?
r() { [ $1 -eq 0 ] && echo PASS || echo FAIL; }
{ echo "see_qa $(r $s1)"; echo "cloth_qa (villager animations) $(r $s2)"; echo "cloth_qa (game clips) $(r $s3)";
  echo "qa (villager animations) $(r $s4): $(tail -1 $B/qa/qa.md)"; echo "qa (game clips) $(r $s5): $(tail -1 $B/qa_game/qa.md)"; } > $B/qa_summary.txt
cat $B/qa_summary.txt

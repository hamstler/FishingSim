#!/bin/bash
# A catalogue batch after stage 1 (spinning, free-spool, feeder and big-pit reels from family_specs.py):
#   bash tools/equipment_factory/cad/family_batch.sh BATCH BUILDS SPEC.json...
# For every spec, one heavy-queue job builds the model (build_family.py -> BUILDS/<id>), exports the game GLB
# (family_game.py -> BUILDS/game/<id>.glb) and runs the mechanical QA (family_qa.py --batch), then one Blender job
# renders it (PBR, q34 + side_r, 800x600, 32 samples -> BUILDS/renders/<BATCH>/). At most JOBS reels at a time
# (default 3; the queue itself starts a job only on a free slot with 7 GB of RAM free). Finally
# family_batch_report.py checks the thresholds and writes BUILDS/renders/<BATCH>/report.md + a sheet per series.
BATCH=$1; F=$2; shift 2
HERE="$(cd "$(dirname "$0")" && pwd)"
P="X:/Gra/FishingSim/build/venv/Scripts/python.exe"
B="C:/Program Files/Blender Foundation/Blender 5.3/blender.exe"
OUT="$F/renders/$BATCH"
mkdir -p "$OUT" "$F/game" "$F/logs"
JOBS=${JOBS:-3}

one() {
  spec=$1; id=$(basename "$spec" .json); d="$F/${id#reel_}"; L="$F/logs/${id#reel_}"
  if [ ! -f "$d/qa.json" ] || [ "$spec" -nt "$d/qa.json" ]; then
    bash /x/Gra/heavy-queue/run.sh "reel-references: $BATCH build $id" bash -c "
      '$P' -I -u '$HERE/build_family.py' '$spec' '$d' > '$L.log' 2>&1 &&
      { '$P' -I -u '$HERE/family_game.py' '$d' '$F/game/$id.glb' --spec '$spec' > '$L.game.log' 2>&1 &
        '$P' -I -u '$HERE/family_qa.py' '$d' '$d/qa.json' --spec '$spec' --batch > '$L.qa.log' 2>&1; wait; }" \
      > /dev/null
  fi
  if [ -f "$d/parts.json" ] && [ ! -f "$OUT/${id#reel_}_q34.png" ]; then
    bash /x/Gra/heavy-queue/run.sh "reel-references: $BATCH render $id" "$B" -b --factory-startup \
      --python "$HERE/family_render.py" -- "$d" "$OUT" --views q34,side_r --res 800x600 --samples 32 \
      --prefix "${id#reel_}_" --look pbr --zoom 1.6 > "$L.render.log" 2>&1
  fi
  echo "[batch] $id $( [ -f "$d/qa.json" ] && echo built || echo FAILED ) $(date +%H:%M)"
}

n=0
for spec in "$@"; do
  one "$spec" &
  n=$((n + 1))
  if [ $((n % JOBS)) -eq 0 ]; then wait -n 2>/dev/null || wait; n=$((n - 1)); fi
done
wait
"$P" -I "$HERE/family_batch_report.py" "$BATCH" "$F" "$@"

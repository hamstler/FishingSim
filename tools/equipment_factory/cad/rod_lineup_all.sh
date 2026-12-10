#!/bin/bash
# rod_lineup_all.sh BUILDS OUT [SAMPLES=48]: one lineup sheet per group of families (the middle length of every
# series), each render through the heavy queue, then the captions.
BUILDS=$1; OUT=$2; SPP=${3:-48}
HERE="$(cd "$(dirname "$0")" && pwd)"
PY=X:/Gra/FishingSim/build/venv/Scripts/python.exe
B="C:/Program Files/Blender Foundation/Blender 5.3/blender.exe"
"$PY" -I - "$HERE/../catalog/rod_catalog.json" <<'PYEOF' | tr -d '\r' > "$OUT.sheets.txt"
import json, sys
items = json.load(open(sys.argv[1], encoding="utf-8"))["items"]
groups = [("spinning_light", {"spin_ul", "trout_area", "spin_finesse", "spin_light"}), ("spinning", {"spin"}),
          ("spinning_heavy", {"spin_heavy", "jerk", "bigbait", "sea_spin", "boat"}),
          ("feeder", {"feeder", "picker"}), ("carp", {"carp", "spod", "specimen"}), ("bottom", {"bottom", "catfish"}),
          ("float", {"match", "float_wood", "bolo", "tele_float"}), ("surf", set())]
series = {}
for it in items:
    series.setdefault(it["series"], []).append(it)
used = set()
out = {}
for name, fams in groups:
    for sid, rods in series.items():
        if sid in used or (fams and rods[0]["family"] not in fams):
            continue
        used.add(sid)
        out.setdefault(name, []).append(rods[len(rods) // 2])
for name, rods in out.items():
    rods.sort(key=lambda r: r["length_m"])
    n = -(-len(rods) // 12)                 # sheets of at most 12, evened out
    size = -(-len(rods) // n)
    for k in range(0, len(rods), size):
        print("%s_%d %s" % (name, k // size + 1, ",".join(r["id"] for r in rods[k:k + size])))
PYEOF
cat "$OUT.sheets.txt"
mkdir -p "$OUT"
while read -r sheet ids; do
  bash /x/Gra/heavy-queue/run.sh "rod-factory: lineup $sheet" "$B" -b --factory-startup --python "$HERE/rod_lineup.py" -- \
    "$BUILDS" "$OUT" "$sheet" "$ids" --samples "$SPP" 2>&1 | grep -E "\[rod_lineup\]|Traceback|Error:|heavy-queue"
  "$PY" -I "$HERE/rod_lineup_label.py" "$OUT" "$sheet"
done < "$OUT.sheets.txt"

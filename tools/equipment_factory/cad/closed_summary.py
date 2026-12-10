"""Summary of a closed_run.sh batch: one row per model (size, parts, triangles per level, capacity, gates) into
OUT/summary.md, printed too.

    python -I cad/closed_summary.py OUT [IDS...]"""
import json
import os
import sys


def main():
    out = sys.argv[1]
    ids = sys.argv[2:] or sorted(d for d in os.listdir(out) if os.path.isfile(os.path.join(out, d, "qa.json")))
    rows = ["| Model | Generator | Size mm (X × Y × Z) | Parts | Triangles L0 / L1 / L2 | Capacity model / catalogue | "
            "Min clearance in motion | QA |", "|---|---|---|---|---|---|---|---|"]
    npass = 0
    for i in ids:
        try:
            meta = json.load(open(os.path.join(out, i, "parts.json"), encoding="utf-8"))
            qa = json.load(open(os.path.join(out, i, "qa.json"), encoding="utf-8"))
            game = json.load(open(os.path.join(out, "game", i + ".json"), encoding="utf-8"))
        except (OSError, ValueError) as e:
            rows.append("| %s | | | | | | | missing (%s) |" % (i, type(e).__name__))
            continue
        g = qa["gates"]
        tri = " / ".join("%d" % l["triangles"] for l in game["levels"])
        cap = g["G5_capacity"]
        capt = ("%.0f %%" % (100 * cap["model_vs_catalogue"])) if "model_vs_catalogue" in cap else "-"
        failed = [k for k, v in g.items() if not v["pass"]]
        npass += not failed
        rows.append("| %s | %s | %s | %d | %s | %s | %s | %s |" % (
            i, meta["_meta"]["generator"], " × ".join("%.1f" % v for v in meta["_meta"]["overall_mm"]),
            sum(1 for k in meta if not k.startswith("_")), tri, capt, g["G4_clearance"]["min_mm"],
            "PASS" if not failed else "FAIL " + ", ".join(failed)))
    rows.append("")
    rows.append("%d of %d pass every gate." % (npass, len(ids)))
    txt = "\n".join(rows)
    open(os.path.join(out, "summary.md"), "w", encoding="utf-8").write(txt + "\n")
    print(txt)


if __name__ == "__main__":
    main()

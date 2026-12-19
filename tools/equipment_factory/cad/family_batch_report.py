"""Thresholds of a catalogue batch (family_batch.sh): which models pass and may go on without waiting for a verdict.

    python -I family_batch_report.py BATCH BUILDS SPEC.json...

A model passes when:
  - it was built (parts.json) and the game GLB exists;
  - motion: no collision (family_qa: crank turn, spool stroke, rotor at both stroke ends, bail opening, free-spool
    knob/lever), i.e. motion_collisions == 0;
  - rest: no collision between parts of different moving groups (same-group joins are by design: stage 1);
  - running clearance: the dense clearance (family_qa: 0.02 mm tessellation where two parts meet) between parts of
    different moving groups, at rest and in every motion, at least CLEAR_MIN (0.1 mm, the gate the ice-reel session
    uses): a 0.005 mm rub of the rotor on the housing passed the sampled clearance and the boolean;
  - LOD: L0/L1/L2 within the spec's budgets (hero / lod1 / lod2);
  - grip points (reel_grip.py, written by family_game.py): the json's grip.qa passed (axis points within 0.5 mm of
    the part's turning axis, contact points on its surface, GLB nodes = json points);
  - a render exists.
Reported, not gating: the line capacity of the geometry against the first published one (more than 15 % short is
marked: V0.4.1's drag chamber limits the core, see CHANGELOG), the tessellation coarsened to meet a budget, the
overall size. Writes BUILDS/renders/BATCH/report.md + report.json and one sheet per series (the q34 renders)."""
import collections
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
CLEAR_MIN = 0.1


def published(spec):
    m = re.search(r"(\d+(?:[.,]\d+)?)\s*(lb)?\s*-\s*(\d+)", spec.get("real", {}).get("line") or "")
    if not m or m.group(2):
        return None
    return float(m.group(1).replace(",", ".")), float(m.group(3))


def main():
    batch, F, specs = sys.argv[1], sys.argv[2], sys.argv[3:]
    out = os.path.join(F, "renders", batch)
    os.makedirs(out, exist_ok=True)
    rows, series = [], collections.OrderedDict()
    for sp in specs:
        spec = json.load(open(sp, encoding="utf-8"))
        sid = spec["id"]
        short = sid[len("reel_"):]
        d = os.path.join(F, short)
        if not os.path.isdir(d):  # stage 1 built into <catalogue>_<size> (r031_100), before the full ids
            d = os.path.join(F, ("%s_%s" % (spec["catalogue"]["id"], spec["display"]["size_label"])).lower())
        r = {"id": sid, "catalogue": spec["catalogue"]["id"], "size": spec["display"]["size_label"],
             "name": "%s %s %s" % (spec["display"]["brand"].title(), spec["display"]["model"].title(),
                                   spec["display"]["size_label"]), "fails": [], "notes": []}
        try:
            parts = json.load(open(os.path.join(d, "parts.json"), encoding="utf-8"))
        except OSError:
            r["fails"].append("not built")
            rows.append(r)
            continue
        meta = parts.get("_meta", {})
        r["overall_mm"] = meta.get("overall_mm")
        try:
            qa = json.load(open(os.path.join(d, "qa.json"), encoding="utf-8"))
            r["motion_collisions"] = qa.get("motion_collisions")
            bad = [x for x in qa.get("rest", []) if x["kind"] == "collision" and not x["same_group"]]
            r["rest_collisions"] = len(bad)
            if qa.get("motion_collisions"):
                worst = max((m.get("worst_overlap_mm3", 0) for m in qa.get("motion", [])), default=0)
                r["fails"].append("motion collisions %d (worst %.1f mm3)" % (qa["motion_collisions"], worst))
            if bad:
                r["fails"].append("rest: " + ", ".join("%s-%s %.1f mm3" % (x["a"], x["b"], x["overlap_mm3"]) for x in bad))
            r["qa_seconds"] = qa.get("seconds")
            fine = [(m["fine_clearance_mm"], m["motion"], m.get("fine_pair")) for m in qa.get("motion", [])
                    if m.get("fine_clearance_mm") is not None]
            rf = qa.get("rest_fine_clearance_mm")
            if rf:
                fine.append((rf[0], "rest", rf[1:]))
            if "min_fine_clearance_mm" not in qa:
                r["fails"].append("QA without the dense clearance (old family_qa)")
            elif fine:
                c, where, pair = min(fine, key=lambda f: f[0])
                r["clearance_mm"] = c
                r["clearance_at"] = "%s %s" % ("-".join(pair or []), where)
                if c < CLEAR_MIN:
                    r["fails"].append("clearance %.3f mm < %.1f (%s, %s)" % (c, CLEAR_MIN, "-".join(pair or []), where))
        except OSError:
            r["fails"].append("no QA")
        try:
            g = json.load(open(os.path.join(F, "game", sid + ".json"), encoding="utf-8"))
            r["triangles"] = g.get("triangles")
            for i, lv in enumerate(g.get("levels", [])):
                if not lv.get("within_budget"):
                    r["fails"].append("L%d %d > %d" % (i, lv["triangles"], lv["budget"]))
                if lv.get("coarsened"):
                    r["notes"].append("L%d coarsened x%d" % (i, lv["coarsened"]))
            gq = (g.get("grip") or {}).get("qa")
            if not gq:
                r["fails"].append("no grip points (reel_grip.py)")
            elif not gq.get("passed"):
                r["fails"].append("grip points QA failed (max %.3f mm)" % gq.get("max_dev_mm", -1))
            w = g.get("winding", {}).get("LineCapacity_m", {})
            pub = published(spec)
            if pub and w:
                k = min(w, key=lambda t: abs(float(t) - pub[0]))
                if abs(float(k) - pub[0]) < 0.005:
                    ratio = w[k] / pub[1]
                    r["capacity"] = "%.0f / %.0f m x %.2f" % (w[k], pub[1], pub[0])
                    if ratio < 0.85:
                        r["notes"].append("capacity %d %% of the published" % round(100 * ratio))
        except OSError:
            r["fails"].append("no game GLB")
        png = os.path.join(out, short + "_q34.png")
        if not os.path.exists(png):
            r["fails"].append("no render")
        else:
            series.setdefault(spec["catalogue"]["id"], []).append(png)
        rows.append(r)
    for cid, files in series.items():
        subprocess.run([sys.executable, "-I", os.path.join(HERE, "sheet.py"), os.path.join(out, "series_%s.jpg" % cid.lower()),
                        str(min(4, len(files)))] + files, check=False)
    ok = [r for r in rows if not r["fails"]]
    lines = ["# Partia %s" % batch, "",
             "Progi: zbudowany, GLB, 0 kolizji w ruchu, 0 kolizji w spoczynku między grupami, luz między grupami "
             ">= %.1f mm (gęsty pomiar), L0/L1/L2 w budżecie, render. Przeszło %d z %d." % (CLEAR_MIN, len(ok), len(rows)),
             "",
             "| model | katalog | wymiary mm | trójkąty L0/L1/L2 | najmniejszy luz mm | pojemność (geometria / producent) "
             "| wynik | uwagi |",
             "|---|---|---|---|---|---|---|---|"]
    for r in rows:
        t = r.get("triangles") or {}
        lines.append("| %s | %s %s | %s | %s | %s | %s | %s | %s |" % (
            r["name"], r["catalogue"], r["size"], " × ".join("%g" % v for v in (r.get("overall_mm") or [])),
            "/".join(str(t.get(k, "")) for k in ("L0", "L1", "L2")),
            "%.3f (%s)" % (r["clearance_mm"], r["clearance_at"]) if "clearance_mm" in r else "", r.get("capacity", ""),
            "**nie**: " + "; ".join(r["fails"]) if r["fails"] else "tak", "; ".join(r["notes"])))
    open(os.path.join(out, "report.md"), "w", encoding="utf-8").write("\n".join(lines) + "\n")
    json.dump(rows, open(os.path.join(out, "report.json"), "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    sys.exit(main())

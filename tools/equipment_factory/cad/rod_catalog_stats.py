"""Statistics of a catalogue build (rod_catalog_build.py's OUT): triangles of the game GLB and its LODs, GLB sizes,
build times, failures, guide moves; per family and overall. Prints a Markdown table.

    python -I cad/rod_catalog_stats.py OUT"""
import glob
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
CAT = os.path.join(os.path.dirname(HERE), "catalog", "rod_catalog.json")


def main():
    out = sys.argv[1]
    items = json.load(open(CAT, encoding="utf-8"))["items"]
    rows, missing = [], []
    for it in items:
        d = os.path.join(out, it["id"])
        log = os.path.join(d, "build.log")
        if not os.path.exists(os.path.join(d, it["id"] + ".glb")):
            missing.append(it["id"])
            continue
        text = open(log, encoding="utf-8", errors="replace").read()
        t = re.search(r"done in ([\d.]+) s", text)
        info = json.load(open(os.path.join(d, it["id"] + ".json"), encoding="utf-8"))
        lods = info.get("triangles_game_lods") or {}
        tris = [info.get("triangles_game", 0)] + [lods.get("lod%d" % k, 0) for k in (1, 2, 3)]
        rows.append(dict(id=it["id"], family=it["family"], tris=tris, secs=float(t.group(1)) if t else 0.0,
                         mb=os.path.getsize(os.path.join(d, it["id"] + ".glb")) / 1e6,
                         moves=len(info.get("guide_moves") or []), fit=info.get("budget_fit") or {}))
    fams = sorted({r["family"] for r in rows})
    print("| Rodzina | Wędek | Hero (tr.) min–maks | LOD1 | LOD2 | LOD3 | GLB hero (MB) | Czas budowy (s) |")
    print("|---|---|---|---|---|---|---|---|")
    for f in fams + ["**razem**"]:
        rs = rows if f == "**razem**" else [r for r in rows if r["family"] == f]
        col = lambda i: "%d–%d" % (min(r["tris"][i] for r in rs), max(r["tris"][i] for r in rs))  # noqa: E731
        print("| %s | %d | %s | %s | %s | %s | %.1f–%.1f | %.0f–%.0f |" % (
            f, len(rs), col(0), col(1), col(2), col(3), min(r["mb"] for r in rs), max(r["mb"] for r in rs),
            min(r["secs"] for r in rs), max(r["secs"] for r in rs)))
    print()
    print("zbudowane %d / %d, brak: %s; przelotki przesunięte z łączeń: %d wędek" % (
        len(rows), len(items), (", ".join(missing) or "—") if len(missing) <= 20 else "%d wędek" % len(missing), sum(1 for r in rows if r["moves"])))
    budgets = (json.load(open(os.path.join(os.path.dirname(HERE), "specs", "catalog", rows[0]["id"] + ".json"),
                              encoding="utf-8")).get("budgets") or {}) if rows else {}
    keys = ("hero", "lod1", "lod2", "lod3")
    over = {k: sum(1 for r in rows if isinstance(budgets.get(k), int) and r["tris"][i] > budgets[k])
            for i, k in enumerate(keys)}
    fitted = {k: sum(1 for r in rows if (r["fit"].get(k) or {}).get("m")) for k in keys}
    left = sum(1 for r in rows if any((r["fit"].get(k) or {}).get("left_out") for k in keys))
    print("ponad budżetem (%s): %s; dopasowane zgrubieniem przelotek: %s; z pominiętymi częściami: %d wędek" % (
        ", ".join("%s %s" % (k, budgets.get(k)) for k in keys), ", ".join("%s %d" % (k, over[k]) for k in keys),
        ", ".join("%s %d" % (k, fitted[k]) for k in keys), left))
    print("łącznie GLB hero %.0f MB, suma czasu %.1f h CPU" % (sum(r["mb"] for r in rows),
                                                               sum(r["secs"] for r in rows) / 3600))


if __name__ == "__main__":
    main()

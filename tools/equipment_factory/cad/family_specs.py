"""Catalogue rows -> reel_spin_family specs: front-drag spinning, feeder/match, free-spool and big-pit reels.

    X:/Gra/FishingSim/build/venv/Scripts/python.exe -I tools/equipment_factory/cad/family_specs.py
        [--types SPIN_FD,FEEDER_MATCH,...] [--ids R002,R003] [--out tools/equipment_factory/specs/reels] [--list]

Each row of docs/katalog_modeli/kolowrotki_100.csv (a cell listing variants, "5.1 / 5.8", gives its first value) becomes
one spec in the stage-1 format (specs/reel_r001_hokuto_szczyt_4000.json is the model). Every value carries its status:
P published (the maker's figure), D derived from published figures, S estimated, W the generator's own design.

  spool diameter  srednica_szpuli_mm (P); else the winding diameter from the retrieve per turn and the ratio
                  (srednica_nawoju_szac_mm: S), unless a spinning/free-spool size is > 12 % off its size class (a
                  series with one retrieve for every size); else the size class (SIZE_D: S)
  stroke          skok_lub_szerokosc_mm (P); else STROKE_K[kind] x the diameter (S)
  core radius     holds the first published capacity (packing 0.85 as winding.py: D); mono in lb converted by LB_MM (S);
                  no capacity: the base's core (S). Never below CORE_MIN (base mm): V0.4.1's drag chamber limits it
  palette         SERIES[id]: the fictional brand's own colours (W)

Rear-drag rows (SPIN_RD, FREESPOOL_RD) have no generator yet and are listed as skipped. Specs that already exist
in specs/ (stage 1, tuned by hand) are not regenerated."""
import argparse
import copy
import csv
import json
import math
import os
import re
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROOT = os.path.dirname(os.path.dirname(HERE))
CSV = os.path.join(ROOT, "docs", "katalog_modeli", "kolowrotki_100.csv")
BASE = "specs/reel_spin_3000_v041.json"
PACKING = 0.85
CORE_MIN = 16.6

KIND = {"SPIN_FD": "spinning_front_drag", "SPIN_FD_UL": "spinning_front_drag", "SPIN_HD": "spinning_front_drag",
        "FEEDER_MATCH": "feeder_front_drag", "FEEDER_DIST": "feeder_front_drag",
        "FREESPOOL_FD": "freespool_front_drag", "SPIN_FREE": "freespool_front_drag",
        "BIGPIT": "bigpit", "BIGPIT_FS": "freespool_bigpit"}
SKIP = {"SPIN_RD": "rear drag: no generator yet", "FREESPOOL_RD": "rear drag: no generator yet"}
STROKE_K = {"spinning_front_drag": 0.33, "feeder_front_drag": 0.40, "freespool_front_drag": 0.36, "bigpit": 0.6,
            "freespool_bigpit": 0.6}
SIZE_D = [(500, 38.0), (1000, 42.0), (2000, 45.0), (2500, 47.0), (3000, 49.0), (4000, 52.0), (5000, 55.0),
          (6000, 58.0), (8000, 62.0), (10000, 66.0), (12000, 68.0), (14000, 72.0)]
LB_MM = {2: 0.13, 4: 0.18, 6: 0.23, 8: 0.26, 10: 0.28, 12: 0.31, 15: 0.35, 16: 0.36, 20: 0.40, 25: 0.45, 30: 0.50}
FREESPOOL = {"knob_radius": 9.5, "knob_length": 10.5, "knob_ribs": 16, "lever_pivot_y": -33.0, "lever_width": 5.2,
             "paddle_width": 9.0, "lever_reach": 0.7, "lever_clear": 1.6, "lug_width": 11.0}

# palettes: body, spool, accent (drag knob, rear knob), crank finish; colours linear RGB
GRAPHITE, BLACK, GUN, SILVER, GOLD, BRONZE = ((0.032, 0.034, 0.038), (0.03, 0.032, 0.034), (0.09, 0.095, 0.1),
                                              (0.55, 0.56, 0.58), (0.62, 0.5, 0.3), (0.42, 0.3, 0.18))
NAVY, GREEN, TEAL, RED, BLUE, OLIVE, WINE, COPPER = ((0.035, 0.05, 0.09), (0.02, 0.11, 0.07), (0.02, 0.12, 0.13),
                                                     (0.25, 0.03, 0.025), (0.03, 0.08, 0.22), (0.11, 0.12, 0.06),
                                                     (0.16, 0.03, 0.05), (0.5, 0.22, 0.12))
SERIES = {
    "R001": (NAVY, GOLD, (0.05, 0.055, 0.07), ("brushed", SILVER)),
    "R002": ((0.07, 0.075, 0.08), SILVER, BLACK, ("brushed", SILVER)),
    "R003": (BLACK, SILVER, RED, ("anodized", BLACK)),
    "R004": ((0.05, 0.05, 0.055), COPPER, BLACK, ("brushed", SILVER)),
    "R005": (OLIVE, (0.2, 0.21, 0.2), OLIVE, ("anodized", BLACK)),
    "R006": (GUN, (0.12, 0.13, 0.14), TEAL, ("anodized", GUN)),
    "R007": (BLACK, (0.1, 0.1, 0.11), (0.3, 0.3, 0.32), ("anodized", BLACK)),
    "R008": ((0.04, 0.06, 0.05), GREEN, BLACK, ("anodized", BLACK)),
    "R009": ((0.02, 0.1, 0.12), SILVER, TEAL, ("brushed", SILVER)),
    "R028": (BLUE, SILVER, BLUE, ("brushed", SILVER)),
    "R029": (BLACK, BLUE, BLUE, ("anodized", BLACK)),
    "R030": (GUN, (0.2, 0.2, 0.21), NAVY, ("anodized", GUN)),
    "R040": ((0.6, 0.6, 0.61), GOLD, (0.6, 0.6, 0.61), ("brushed", SILVER)),
    "R041": (WINE, SILVER, WINE, ("brushed", SILVER)),
    "R042": (BLACK, (0.3, 0.04, 0.03), (0.3, 0.04, 0.03), ("anodized", BLACK)),
    "R043": (BLACK, (0.12, 0.12, 0.13), (0.32, 0.12, 0.04), ("anodized", BLACK)),
    "R044": ((0.06, 0.06, 0.065), BLACK, (0.5, 0.4, 0.1), ("anodized", BLACK)),
    "R051": (BLACK, (0.3, 0.3, 0.31), (0.25, 0.03, 0.03), ("anodized", BLACK)),
    "R052": ((0.12, 0.02, 0.03), SILVER, (0.12, 0.02, 0.03), ("brushed", SILVER)),
    "R053": (GUN, (0.15, 0.04, 0.03), GUN, ("anodized", GUN)),
    "R055": (GUN, BRONZE, (0.07, 0.075, 0.08), ("brushed", SILVER)),
    "R056": (BLACK, GREEN, GREEN, ("anodized", BLACK)),
    "R057": ((0.05, 0.07, 0.04), (0.3, 0.3, 0.31), BLACK, ("anodized", BLACK)),
    "R058": (BLACK, (0.5, 0.06, 0.04), (0.5, 0.06, 0.04), ("anodized", BLACK)),
    "R059": (NAVY, (0.4, 0.42, 0.45), NAVY, ("brushed", SILVER)),
    "R060": (BLACK, (0.2, 0.2, 0.21), (0.4, 0.05, 0.04), ("anodized", BLACK)),
    "R061": (GUN, (0.5, 0.06, 0.04), GUN, ("brushed", SILVER)),
    "R062": ((0.03, 0.05, 0.03), GOLD, BLACK, ("brushed", SILVER)),
    "R069": (BLACK, (0.04, 0.1, 0.2), BLACK, ("anodized", BLACK)),
    "R070": (GUN, (0.35, 0.35, 0.36), BLACK, ("anodized", GUN)),
    "R071": ((0.05, 0.12, 0.08), SILVER, (0.05, 0.12, 0.08), ("brushed", SILVER)),
    "R072": (BLACK, (0.25, 0.2, 0.05), BLACK, ("anodized", BLACK)),
    "R073": (OLIVE, (0.2, 0.21, 0.2), BLACK, ("anodized", BLACK)),
    "R074": (BLACK, SILVER, (0.4, 0.05, 0.04), ("brushed", SILVER)),
    "R081": (BLACK, (0.45, 0.05, 0.04), (0.45, 0.05, 0.04), ("anodized", BLACK)),
    "R082": ((0.06, 0.06, 0.065), (0.45, 0.05, 0.04), BLACK, ("anodized", BLACK)),
    "R087": (BLACK, (0.3, 0.3, 0.31), (0.03, 0.06, 0.15), ("anodized", BLACK)),
    "R089": ((0.55, 0.56, 0.58), (0.03, 0.06, 0.15), (0.55, 0.56, 0.58), ("brushed", SILVER)),
    "R094": (BLACK, (0.2, 0.2, 0.21), (0.5, 0.3, 0.05), ("anodized", BLACK)),
    "R095": ((0.03, 0.05, 0.1), SILVER, BLACK, ("anodized", BLACK)),
    "R096": (BLACK, (0.4, 0.04, 0.04), BLACK, ("anodized", BLACK)),
    "R014": (GUN, GOLD, BLACK, ("brushed", SILVER)),
    "R015": (BLACK, (0.3, 0.3, 0.31), GOLD, ("anodized", BLACK)),
    "R016": ((0.05, 0.08, 0.05), SILVER, BLACK, ("anodized", BLACK)),
    "R017": ((0.04, 0.05, 0.1), SILVER, BLUE, ("brushed", SILVER)),
    "R018": (BLACK, GREEN, (0.03, 0.16, 0.09), ("anodized", (0.06, 0.065, 0.07))),
    "R019": (BLACK, (0.2, 0.2, 0.21), (0.03, 0.16, 0.09), ("anodized", BLACK)),
    "R022": ((0.12, 0.12, 0.125), (0.5, 0.06, 0.04), BLACK, ("brushed", SILVER)),
    "R023": (BLACK, SILVER, BLACK, ("brushed", SILVER)),
    "R024": (GUN, (0.04, 0.1, 0.2), GUN, ("anodized", GUN)),
    "R025": ((0.1, 0.1, 0.105), BRONZE, BLACK, ("brushed", SILVER)),
    "R026": (BLACK, (0.3, 0.3, 0.31), (0.3, 0.3, 0.31), ("anodized", BLACK)),
    "R027": (BLACK, (0.2, 0.2, 0.21), BLACK, ("anodized", BLACK)),
    "R054": (GUN, BRONZE, (0.07, 0.075, 0.08), ("brushed", SILVER)),
}
BRAND_UP = {"Hokuto": "HOKUTO", "Kaminari": "KAMINARI", "Borealis": "BOREALIS", "Ostoja": "OSTOJA",
            "Fjordline": "FJORDLINE", "Ironwood": "IRONWOOD"}


def first_num(cell):
    m = re.search(r"\d+(?:[.,]\d+)?", cell or "")
    return float(m.group(0).replace(",", ".")) if m else None


def slug(s):
    s = s.lower()
    for a, b in zip("ąćęłńóśźż", "acelnoszz"):
        s = s.replace(a, b)
    return re.sub(r"[^a-z0-9]+", "_", s).strip("_")


def size_token(size):
    return re.split(r"\s*/\s*|\s+\(", size.strip())[0].strip()


def capacity(cell):
    """The first published capacity: (line mm, metres, status)."""
    m = re.search(r"(\d+(?:[.,]\d+)?)\s*(lb)?\s*-\s*(\d+)", cell or "")
    if not m:
        return None
    a, b = float(m.group(1).replace(",", ".")), float(m.group(3))
    if m.group(2):
        lb = int(round(a))
        d = LB_MM.get(lb) or LB_MM[min(LB_MM, key=lambda k: abs(k - lb))]
        return d, b, "S (%d lb mono taken as %.2f mm)" % (lb, d)
    return a, b, "P"


def line_list(cell):
    out = []
    for m in re.finditer(r"(\d+(?:[.,]\d+)?)\s*(lb)?\s*-\s*\d+", cell or ""):
        a = float(m.group(1).replace(",", "."))
        d = LB_MM.get(int(round(a)), 0.3) if m.group(2) else a
        if d not in out:
            out.append(d)
    return out[:3]


def size_class_d(size):
    n = first_num(re.sub(r"^[A-Za-z]+", "", size_token(size)).replace("-", " "))
    if n is None:
        return None
    if n < 100:                      # Penn/Pflueger style 10/20/30..., Okuma "40F"
        n *= 100
    elif n < 500:                    # Lew's 100/200/300
        n *= 10
    return min(SIZE_D, key=lambda t: abs(t[0] - n))[1]


def finish(series):
    body, spool, accent, (ckind, ccol) = SERIES[series]
    f = lambda kind, col, rough, axis, turned: {"kind": kind, "colour": list(col), "rough": rough, "axis": axis,
                                                 "turned": turned}
    return {"Body": f("anodized", body, 0.34, "X", False), "SidePlate": f("anodized", body, 0.28, "X", True),
            "RearProtector": f("satin_plastic", (0.03, 0.031, 0.034), 0.55, "Y", True),
            "Screws": f("polished", (0.8, 0.8, 0.82), 0.12, "Y", True), "Rotor": f("graphite", GRAPHITE, 0.3, "Y", True),
            "Spool": f("anodized", spool, 0.26, "Y", True), "DragKnob": f("anodized", accent, 0.3, "Y", True),
            "BailArm": f("anodized", body, 0.3, "X", False), "BailHolder": f("anodized", body, 0.3, "X", False),
            "BailWire": f("polished", (0.82, 0.82, 0.84), 0.08, "Y", True),
            "BailScrews": f("polished", (0.8, 0.8, 0.82), 0.12, "Y", True),
            "Roller": f("polished", (0.86, 0.86, 0.88), 0.06, "Y", True),
            "Crank": f(ckind, ccol, 0.22 if ckind == "brushed" else 0.32, "X", True),
            "Knob": f("eva", (0.04, 0.04, 0.043), 0.3, "Y", True),
            "LineClip": f("rubber", (0.05, 0.05, 0.055), 0.3, "Y", True),
            "RearKnob": f("anodized", accent, 0.3, "Y", True),
            "FreeSpoolLever": f("satin_plastic", (0.035, 0.036, 0.04), 0.45, "Y", True)}


def core_for(base, scale, ww, taper, d, metres):
    """Core radius (base mm) whose winding holds `metres` of `d` mm line (as winding.capacity_m)."""
    R = (base["spool"]["lip_radius"] - base["spool"]["front_lip_clearance"]) * scale
    W = (ww - 2.6) * scale
    r2 = R * R - metres * 1000.0 * d * d / (4.0 * W * PACKING)
    if r2 <= 0:
        return None
    return (math.sqrt(r2) + taper * scale / 2) / scale


def make(row, idx, base):
    rid, typ = row["id"], row["typ"]
    kind = KIND[typ]
    name = row["nazwa_w_grze"].strip()
    tok = size_token(row["rozmiar"])
    if name.endswith(tok):
        name = name[: -len(tok)].strip()
    brand = name.split()[0]
    model = name[len(brand):].strip()
    sid = "reel_%s_%s_%s" % (rid.lower(), slug(name), slug(tok))
    status = []
    ratio = first_num(row["przelozenie"])
    retrieve = first_num(row["nawoj_cm_na_obrot"])
    D = first_num(row["srednica_szpuli_mm"])
    if D:
        status.append("P: spool diameter %g" % D)
        dstat = None
    else:
        D = first_num(row["srednica_nawoju_szac_mm"])
        Dc = size_class_d(row["rozmiar"])
        if D and Dc and kind in ("spinning_front_drag", "freespool_front_drag") and abs(D - Dc) > 0.12 * Dc:
            dstat = ("S: spool diameter from the size class: the winding diameter from line per turn (%g) is %d %% off "
                     "it (one retrieve given for the whole series?)" % (D, round(100 * abs(D - Dc) / Dc)))
            D = Dc
        elif D:
            dstat = "S: winding diameter estimated from line per turn / (pi x ratio)"
        else:
            D = size_class_d(row["rozmiar"])
            dstat = "S: spool diameter from the size class (no retrieve or spool size published)"
        status.append(dstat + " = %g" % D)
    stroke = first_num(row["skok_lub_szerokosc_mm"])
    if stroke:
        status.append("P: stroke %g" % stroke)
    else:
        stroke = round(STROKE_K[kind] * D, 1)
        status.append("S: stroke %g = %.2f x the spool diameter" % (stroke, STROKE_K[kind]))
    scale = D / (2.0 * base["spool"]["lip_radius"])
    ww = (stroke + 2.0) / scale
    taper = {"bigpit": 1.0, "freespool_bigpit": 1.0, "feeder_front_drag": 0.7}.get(kind, base["spool"]["winding_taper"])
    overrides = {"gear": {"ratio": ratio}, "spool": {}}
    cap = capacity(row["zylka_mm_m"])
    if cap:
        d, metres, cst = cap
        core = core_for(base, scale, ww, taper, d, metres)
        if core is None or core < CORE_MIN:
            status.append("D: core radius at its least %.1f (base): the published %g m x %.2f mm does not fit V0.4.1's "
                          "drag chamber" % (CORE_MIN, metres, d))
            core = CORE_MIN
        else:
            status.append("D: spool core from %g m x %.2f mm (packing 0.85; capacity %s)" % (metres, d, cst))
        overrides["spool"]["core_radius"] = round(core, 2)
    else:
        status.append("S: no published capacity: the base's core")
    if taper != base["spool"]["winding_taper"]:
        overrides["spool"]["winding_taper"] = taper
    if kind in ("bigpit", "freespool_bigpit"):
        overrides["spool"]["rear_lip_radius"] = 25.3
        overrides["drag_knob"] = {"radius": 15.6, "height": 12.5}
        overrides["crank"] = {"arm_length": 50.0, "knob_length": 32.0}
        status.append("S: long-cast taper 1.0 and rear lip 25.3 (base units) assumed")
    elif kind == "freespool_front_drag":
        overrides["crank"] = {"arm_length": 54.0}
    status.append("S: every other size = the V0.4.1 benchmark's proportions scaled by %g/48; W: palette, "
                  "free-spool knob and lever, crank and bail fitted by the generator" % D)
    real = {"spool_diameter_mm": D, "stroke_mm": stroke, "gear_ratio": ratio, "retrieve_cm": retrieve,
            "mass_g": first_num(row["masa_g"]), "drag_kg": first_num(row["hamulec_max_kg"]),
            "bearings": row["lozyska"], "line": row["zylka_mm_m"]}
    if dstat:
        real["spool_diameter_status"] = dstat
    spec = {
        "id": sid,
        "catalogue": {"id": rid, "row": row["rozmiar"], "type": typ, "pattern": row["wzorzec"],
                      "source": row["zrodlo"], "source_dimensions": row["zrodlo_wymiarow"] or None,
                      "read": row["data_odczytu"]},
        "generator": "reel_spin_family", "generator_version": "1.1.0", "type": "reel", "category": kind,
        "display": {"brand": BRAND_UP.get(brand, brand.upper()), "model": model.upper(), "size_label": tok,
                    "markings": "none on the model (no size print)"},
        "seed": 4000 + idx, "base_spec": BASE, "real": real, "derive": {"stroke_mm": stroke},
        "overrides": overrides, "line_check_mm": line_list(row["zylka_mm_m"]) or [0.25],
        "finish": finish(rid),
        "budgets": {"master": "unlimited", "hero": 180000, "lod1": 70000, "lod2": 20000},
        "animation": {"crank": "forward (top of the knob towards the rod tip)", "rotor_per_crank": ratio,
                      "oscillation": "crank synchronous"},
        "dimension_status": "; ".join(status),
        "references": "docs/katalog_modeli/kolowrotki_100.md (free-licence photos in build/reel_refs/<id>); "
                      "proportions only, original design",
    }
    if kind.startswith("freespool"):
        spec["freespool"] = copy.deepcopy(FREESPOOL)
    if not overrides["spool"]:
        del overrides["spool"]
    return spec


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--types", default=",".join(KIND))
    ap.add_argument("--ids")
    ap.add_argument("--out", default=os.path.join(HERE, "specs", "reels"))
    ap.add_argument("--list", action="store_true")
    a = ap.parse_args()
    base = json.load(open(os.path.join(HERE, BASE), encoding="utf-8"))
    rows = list(csv.DictReader(open(CSV, encoding="utf-8"), delimiter=";"))
    types = set(a.types.split(","))
    ids = set(a.ids.split(",")) if a.ids else None
    os.makedirs(a.out, exist_ok=True)
    made, skipped = [], []
    for i, r in enumerate(rows):
        if ids and r["id"] not in ids:
            continue
        if r["typ"] in SKIP and (not ids or r["id"] in ids):
            skipped.append("%s %s: %s" % (r["id"], r["rozmiar"], SKIP[r["typ"]]))
            continue
        if r["typ"] not in types:
            continue
        spec = make(r, i, base)
        if os.path.exists(os.path.join(HERE, "specs", spec["id"] + ".json")):
            skipped.append("%s: stage-1 spec kept" % spec["id"])
            continue
        made.append(spec["id"])
        if not a.list:
            json.dump(spec, open(os.path.join(a.out, spec["id"] + ".json"), "w", encoding="utf-8"), indent=1,
                      ensure_ascii=False)
        print("%-48s %-22s D %5.1f stroke %4.1f core %s" % (spec["id"], spec["category"],
                                                             spec["real"]["spool_diameter_mm"], spec["real"]["stroke_mm"],
                                                             spec["overrides"].get("spool", {}).get("core_radius")))
    print("%d specs%s, %d skipped" % (len(made), "" if a.list else " written to " + a.out, len(skipped)))
    for s in skipped:
        print("  skipped", s)


if __name__ == "__main__":
    sys.exit(main())

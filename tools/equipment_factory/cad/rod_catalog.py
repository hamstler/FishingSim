"""Project Precision rod catalogue V1: from catalog/rod_series.py (70 series) to one spec per rod and length
(specs/catalog/<id>.json, built by rod_build.py exactly like the benchmark), the bend of each blank (rod_bend), the
game's RodData figures, an index (catalog/rod_catalog.json), bend charts and docs/FishingEquipmentFactory/
ROD_CATALOG.md.

    python -I tools/equipment_factory/cad/rod_catalog.py [--charts DIR]

Every rod is the benchmark spec (specs/rod_spin_270_bench.json: seat, guide and whipping design, tessellation)
with its own length, blank (diameters from the bend solver), joints, handle, guide train, colours and markings.
"""
import ast
import copy
import json
import math
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
FACTORY = os.path.dirname(HERE)
sys.path.insert(0, FACTORY)

from cad import rod_bend as RB  # noqa: E402
from catalog.rod_series import EXISTING, KIND, NEW  # noqa: E402

REPO = os.path.dirname(os.path.dirname(FACTORY))
BENCH = os.path.join(FACTORY, "specs", "rod_spin_270_bench.json")
TACKLE = os.path.join(REPO, "tools", "tackle", "generate_tackle.py")
SPECS = os.path.join(FACTORY, "specs", "catalog")
INDEX = os.path.join(FACTORY, "catalog", "rod_catalog.json")
DOC = os.path.join(REPO, "docs", "FishingEquipmentFactory", "ROD_CATALOG.md")
OZ = 28.3495

# ------------------------------------------------------------------ families (P)
# cw_exp: casting weight ~ (L / middle length)^exp within a series (feeders rise steeply with length, spinning
# little); dt: tip diameter limits (mm); tc_per_oz: the model's test curve (80 degrees, lb) per ounce of the upper
# casting weight, or tc_scale x the nominal test curve (carp, specimen, spod). Calibrated so that the benchmark's
# family (spinning) keeps its own figures and the long rods land on butts the game's handle can take (the blank
# must pass the seat's 17.4 mm thread core 352 mm from the butt), see ROD_CATALOG.md "Gięcie".
FAMILY = {
    "trout_area":   dict(cw_exp=0.3, dt=(0.7, 1.2), tc_per_oz=0.85),
    "spin_ul":      dict(cw_exp=0.3, dt=(0.8, 1.6), tc_per_oz=0.85),
    "spin_finesse": dict(cw_exp=0.3, dt=(0.8, 1.6), tc_per_oz=0.85),
    "spin_light":   dict(cw_exp=0.3, dt=(0.9, 1.8), tc_per_oz=0.85),
    "spin":         dict(cw_exp=0.4, dt=(0.9, 2.6), tc_per_oz=0.85),
    "spin_heavy":   dict(cw_exp=0.4, dt=(1.4, 3.2), tc_per_oz=0.8),
    "jerk":         dict(cw_exp=0.3, dt=(1.8, 4.0), tc_per_oz=0.7),
    "sea_spin":     dict(cw_exp=0.4, dt=(1.4, 3.2), tc_per_oz=0.7),
    "boat":         dict(cw_exp=0.3, dt=(2.0, 4.5), tc_per_oz=0.4),
    "catfish":      dict(cw_exp=0.3, dt=(2.2, 4.5), tc_per_oz=0.25, tc_scale=0.55),
    "picker":       dict(cw_exp=0.8, dt=(1.2, 2.2), tc_per_oz=0.45, quiver=(380, 0.9)),
    "feeder":       dict(cw_exp=1.2, dt=(1.4, 2.8), tc_per_oz=0.38, quiver=(520, 1.1)),
    "bottom":       dict(cw_exp=0.5, dt=(1.6, 3.2), tc_per_oz=0.45),
    "specimen":     dict(cw_exp=0.0, dt=(1.8, 3.0), tc_scale=0.55),
    "carp":         dict(cw_exp=0.0, dt=(1.8, 3.4), tc_scale=0.55),
    "spod":         dict(cw_exp=0.0, dt=(2.2, 3.8), tc_scale=0.45),
    "match":        dict(cw_exp=0.5, dt=(0.9, 1.7), tc_per_oz=0.5),
    "bolo":         dict(cw_exp=0.3, dt=(0.9, 1.8), tc_per_oz=0.5),
    "tele_float":   dict(cw_exp=0.3, dt=(1.1, 2.4), tc_per_oz=0.5),
    "float_wood":   dict(cw_exp=0.3, dt=(2.6, 4.5), tc_per_oz=0.5),
    "surf":         dict(cw_exp=0.3, dt=(1.8, 3.6), tc_per_oz=0.3),
}
DB_MAX = 22.0          # the blank must still pass the seat's thread core: rod_bend.solve_blank limits it further

# ------------------------------------------------------------------ handles (P), frame mm (butt -330 .. blank 250)
# grips: (y0, y1, [[t, d]...], material); a grip's diameters are raised to the blank under it + 3.5 mm
_SPLIT = dict(rear=(-312, -178, [[0, 24.0], [0.12, 25.2], [0.3, 25.6], [0.65, 23.6], [1, 20.8]]),
              lower=(-60, 22, [[0, 19.6], [0.25, 21.8], [0.6, 22.6], [1, 21.4]]),
              fore=(148, 242, [[0, 21.4], [0.12, 22.2], [0.35, 21.0], [0.75, 17.2], [1, 15.2]]),
              trims=[(-178, -174, 16.4), (-64, -60, 16.0)])
HANDLES = {
    "split_cork": dict(_SPLIT, mat="cork"),
    "split_eva": dict(_SPLIT, mat="eva"),
    "full_cork": dict(rear=(-312, 22, [[0, 24.0], [0.1, 25.2], [0.45, 24.6], [1, 21.6]]), lower=None,
                      fore=_SPLIT["fore"], trims=[], mat="cork"),
    "full_eva": dict(rear=(-312, 22, [[0, 24.6], [0.1, 25.8], [0.45, 25.0], [1, 22.0]]), lower=None,
                     fore=(148, 242, [[0, 22.0], [0.15, 22.6], [0.4, 21.4], [0.8, 18.0], [1, 16.4]]), trims=[],
                     mat="eva"),
    "trout": dict(rear=(-312, -200, [[0, 20.4], [0.2, 21.6], [0.6, 20.4], [1, 18.0]]),
                  lower=(-56, 22, [[0, 17.6], [0.4, 19.4], [1, 18.8]]),
                  fore=(148, 206, [[0, 18.8], [0.3, 18.4], [1, 14.4]]),
                  trims=[(-200, -197, 14.2), (-59, -56, 14.0)], mat="cork"),
    "jerk": dict(rear=(-312, 22, [[0, 27.0], [0.1, 28.4], [0.5, 27.0], [1, 23.6]]), lower=None,
                 fore=(148, 242, [[0, 24.0], [0.25, 24.6], [0.7, 21.0], [1, 18.6]]), trims=[], mat="eva"),
    "feeder_eva": dict(rear=(-312, 22, [[0, 24.4], [0.12, 25.4], [0.6, 24.0], [1, 21.6]]), lower=None,
                       fore=(148, 202, [[0, 21.6], [0.3, 21.2], [1, 17.2]]), trims=[], mat="eva"),
    "feeder_cork": dict(rear=(-312, 22, [[0, 23.6], [0.12, 24.6], [0.6, 23.4], [1, 21.0]]), lower=None,
                        fore=(148, 202, [[0, 21.0], [0.3, 20.6], [1, 16.8]]), trims=[], mat="cork"),
    "carp_abbrev": dict(rear=(-312, -236, [[0, 26.0], [0.3, 27.0], [1, 24.2]]),
                        lower=(-82, 22, [[0, 22.6], [0.5, 24.0], [1, 22.6]]),
                        fore=(148, 196, [[0, 23.0], [0.4, 22.4], [1, 19.0]]),
                        trims=[(-236, -232, 18.4), (-86, -82, 18.0)], mat="eva"),
    "carp_shrink": dict(rear=(-312, 22, [[0, 25.6], [0.1, 26.6], [0.5, 25.6], [1, 23.0]]), lower=None,
                        fore=(148, 242, [[0, 23.0], [0.3, 22.6], [1, 18.6]]), trims=[], mat="shrink"),
    "carp_cork": dict(rear=(-312, 22, [[0, 25.0], [0.1, 26.0], [0.5, 25.0], [1, 22.6]]), lower=None,
                      fore=(148, 242, [[0, 22.6], [0.3, 22.2], [1, 18.2]]), trims=[], mat="cork"),
    "match_cork": dict(rear=(-312, 22, [[0, 22.4], [0.1, 23.4], [0.5, 22.4], [1, 20.0]]), lower=None,
                       fore=(148, 230, [[0, 20.0], [0.4, 19.0], [1, 15.6]]), trims=[], mat="cork"),
    "tele": dict(rear=(-312, -60, [[0, 24.0], [0.15, 25.0], [1, 22.0]]), lower=None, fore=None,
                 trims=[(-60, -56, 18.0)], mat="eva"),
    "surf": dict(rear=(-312, 22, [[0, 27.0], [0.1, 28.0], [0.5, 27.0], [1, 24.0]]), lower=None,
                 fore=(148, 242, [[0, 25.0], [0.3, 24.0], [1, 20.0]]), trims=[], mat="shrink"),
}

# ------------------------------------------------------------------ guide trains (S ranges, P layout)
# (stripper size, running size, count(L m), height factor, all two-legged, stripper distance from the seat in L,
#  first gap from the tip mm at 2.7 m)
RINGS = [5.5, 6, 7, 8, 10, 12, 16, 20, 25, 30, 40, 50]
GUIDES = {
    "trout":        (12, 6, lambda L: 5 + 1.6 * L, 1.0, False, 0.24, 95),
    "spin_light":   (16, 6, lambda L: 4.6 + 1.45 * L, 1.0, False, 0.26, 105),
    "spin":         (25, 7, lambda L: 4.2 + 1.45 * L, 1.0, False, 0.26, 110),
    "spin_heavy":   (30, 10, lambda L: 3.8 + 1.45 * L, 1.0, False, 0.26, 115),
    "jerk":         (25, 10, lambda L: 3.6 + 1.45 * L, 1.0, True, 0.26, 115),
    "sea":          (30, 8, lambda L: 3.8 + 1.45 * L, 1.0, False, 0.26, 115),
    "sea_heavy":    (30, 10, lambda L: 3.6 + 1.45 * L, 1.0, True, 0.26, 120),
    "boat":         (25, 12, lambda L: 3.5 + 1.4 * L, 1.0, True, 0.24, 120),
    "picker":       (20, 7, lambda L: 5.0 + 1.6 * L, 1.0, False, 0.24, 90),
    "feeder":       (25, 8, lambda L: 5.5 + 1.4 * L, 1.0, False, 0.24, 95),
    "feeder_heavy": (30, 10, lambda L: 5.5 + 1.4 * L, 1.0, False, 0.24, 100),
    "specimen":     (30, 12, lambda L: 3.5 + 1.0 * L, 1.0, False, 0.26, 120),
    "carp":         (50, 12, lambda L: 6 if L >= 3.4 else 5, 0.92, False, 0.26, 130),
    "spod":         (50, 16, lambda L: 6, 0.92, True, 0.26, 130),
    "match":        (20, 6, lambda L: 4 + 2.3 * L, 1.35, False, 0.2, 90),
    "bolo":         (16, 6, lambda L: 1 + 1.15 * L, 1.6, False, 0.17, 150),
    "tele":         (16, 6, lambda L: 1.5 + 1.1 * L, 1.3, False, 0.2, 130),
    "float":        (16, 6, lambda L: 3 + 1.6 * L, 1.1, False, 0.24, 100),
    "surf":         (50, 10, lambda L: 2 + 1.3 * L, 0.92, False, 0.26, 130),
}

FINISH_ROUGH = {0: 0.18, 1: 0.55, 2: 0.24, 3: 0.4, 4: 0.3, 5: 0.32, 6: 0.22}
GAME_KIND_NAME = {0: "Float", 1: "Spinning", 2: "Bottom", 3: "Carp"}


def lin(c):
    """sRGB -> linear (glTF baseColorFactor)."""
    return [round(((v + 0.055) / 1.055) ** 2.4 if v > 0.04045 else v / 12.92, 4) for v in c]


def read_tackle():
    """The game's series (ROD_SERIES + EXTRA_ROD_SERIES) and NATURAL from generate_tackle.py, by AST (no run)."""
    tree = ast.parse(open(TACKLE, encoding="utf-8").read())
    got = {}
    for node in tree.body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
            n = node.targets[0].id
            if n in ("ROD_SERIES", "EXTRA_ROD_SERIES", "NATURAL") and n not in got:
                try:
                    got[n] = ast.literal_eval(node.value)
                except ValueError:
                    pass
    return got


def all_series():
    t = read_tackle()
    nat = t["NATURAL"]
    out = []
    for row in t["ROD_SERIES"] + t["EXTRA_ROD_SERIES"]:
        sid, name, kind, _model, lengths = row[:5]
        foam, category, desc = row[13], row[14], row[15]
        ex = EXISTING[sid]
        blank, finish, whip, tip, _action, words = nat[sid]
        brand, model = name.split(" ", 1)
        s = dict(ex, id=sid, brand=brand, model=model, kind=kind, lengths=tuple(lengths), blank=blank,
                 finish=finish, whip=whip, tip_colour=tip, category=category, desc=desc, finish_words=words,
                 existing=True, foam_grip=foam)
        out.append(s)
    for s in NEW:
        s = dict(s)
        s["kind"] = KIND[s["kind"]]
        s["existing"] = False
        out.append(s)
    return out


def nice(v):
    if v < 2:
        return round(v * 2) / 2
    if v < 20:
        return float(round(v))
    return float(5 * round(v / 5))


def ratings(se, L):
    """Casting weight (g) and the model's and the nominal test curve (lb) at length L (m)."""
    fam = FAMILY[se["family"]]
    ls = se["lengths"]
    mid = ls[len(ls) // 2] if len(ls) % 2 else 0.5 * (ls[len(ls) // 2 - 1] + ls[len(ls) // 2])
    if "tc" in se:
        nominal = se["tc"]
        model = nominal * fam["tc_scale"]
        cw = None
    else:
        k = (L / mid) ** fam["cw_exp"]
        cw = [nice(se["cw"][0] * k), nice(se["cw"][1] * k)]
        nominal = cw[1] / OZ * 0.85            # the market's rule: 1 lb of test curve per ~1.2 oz at most
        model = cw[1] / OZ * fam["tc_per_oz"]
    # glass, wood and composite blanks are rated as generously as carbon but bend more under the same load (the
    # market's glass rods are soft and slow): the model's stiffness target is lowered by the fibre (P)
    model *= {"glass": 0.6, "ash": 0.6, "composite": 0.8}.get(se["fibre"], 1.0)
    return cw, round(nominal, 2), model


def guide_train(preset, L):
    S0, Sr, nfun, hk, all_two, sfs_k, gap = GUIDES[preset]
    n = max(4, int(round(nfun(L / 1000.0))))
    m = min(n - 1, max(3, int(round(n * 0.6))))
    sizes = []
    for i in range(n):
        if i < m:
            v = S0 * (Sr / S0) ** (i / (m - 1)) if m > 1 else S0
        else:
            v = Sr
        sizes.append(min(RINGS, key=lambda r: abs(r - v)))
    for i in range(1, n):                                    # never grows towards the tip
        sizes[i] = min(sizes[i], sizes[i - 1])
    heights = []
    for sz in sizes:
        h = sz * (1.0 + 0.45 * float(np.clip((sz - 7) / 18.0, 0, 1))) * hk
        if sz > 30:
            h *= 0.9
        heights.append(round(h, 1))
    frames = ["two_leg" if (all_two or sz >= 14) else "one_leg" for sz in sizes]
    return dict(sizes=sizes, heights=heights, frames=frames,
                stripper_from_seat=round(sfs_k * L + 3 * S0, 1),
                first_gap=round(gap * (L / 2700.0) ** 0.5, 1),
                tip_top=max(6, Sr if Sr <= 10 else 8))


def joints(se, L, rb):
    """The pieces' joints: put-over ferrules at equal shares of the length, or telescopic mouths."""
    pc = se["pieces"]
    out = []
    if pc == "tele":
        n = max(3, int(round(L / 1150.0)))
        for j in range(1, n):
            s = max(720.0, j * L / n)
            d = 2 * float(rb(s))
            out.append(dict(type="put_in", joint_s=round(s, 1),
                            overlap=round(float(np.clip(4 * d + 40, 50, 110)), 1),
                            wall=round(float(np.clip(0.08 * d, 0.35, 0.9)), 2), lip_run=22.0, clearance=0.03,
                            mouth_round=0.35, band_width=3.0, band_thickness=0.12))
        return out, n
    for j in range(1, pc):
        s = max(760.0, j * L / pc)
        d = 2 * float(rb(s))
        ov = float(np.clip(13 * d, 45, 140))
        out.append(dict(type="put_over", female_s=round(s - ov / 2, 1), overlap=round(ov, 1),
                        wall=round(float(np.clip(0.075 * d, 0.35, 1.1)), 2),
                        flare_run=round(float(np.clip(9 * d, 40, 110)), 1), mouth_round=0.35, clearance=0.03,
                        whip_width=round(float(np.clip(2.2 * d, 10, 30)), 1), whip_thickness=0.22))
    return out, pc


# cork grade by the blank's class (P: dearer blanks get the better cork): flor = premium select, standard = grade A
# with filler, agglo = agglomerated cork; the rear grip of carp handles is rubberised cork (a hard-wearing butt on
# the rest), of trout handles burl cork (the classic accent). rod_uv maps the grips' triangles to these.
CORK_GRADE = {"carbon_hm": "flor", "carbon_im8": "flor", "carbon_im7": "standard", "carbon": "standard",
              "ash": "standard", "composite": "agglo", "glass": "agglo"}
CORK_REAR = {"carp_cork": "rubber", "trout": "burl"}


def cork_look(se):
    g = CORK_GRADE[se["fibre"]]
    return dict(rear=CORK_REAR.get(se["handle"], g), lower=g, fore=g)


def handle_for(name, rb, butt):
    hd = HANDLES[name]
    mat = hd["mat"]

    def grip(t):
        if not t:
            return None
        y0, y1, prof = t
        prof = [[a, max(d, 2 * float(rb(y0 + a * (y1 - y0) - butt)) + 3.5)] for a, d in prof]
        return dict(material=mat, y0=float(y0), y1=float(y1), profile=prof, end_round=1.2)
    rear, lower, fore = grip(hd["rear"]), grip(hd.get("lower")), grip(hd.get("fore"))
    trims = [dict(y0=float(a), y1=float(b), diameter=round(max(d, 2 * float(rb(a - butt)) + 1.6), 2), round=0.6)
             for a, b, d in hd["trims"]]
    wc0 = fore["y1"] if fore else 150.0
    d1 = round(2 * float(rb(wc0 + 8 - butt)) + 1.4, 2)
    d0 = round(max(d1 + 2.6, fore["profile"][-1][1] - 0.2 if fore else d1 + 3.0), 2)
    cap_d = rear["profile"][0][1] + 1.6 if rear else 25.6
    return dict(
        butt_cap=dict(y0=-330.0, y1=-312.0, diameter=round(cap_d, 2), end_round=4.2, logo_pocket_d=14.0,
                      logo_pocket_depth=0.8, logo_disc_t=0.6),
        rear_grip=rear, lower_grip=lower, fore_grip=fore, trims=trims,
        winding_check=dict(y0=wc0, y1=wc0 + 8.0, d0=d0, d1=d1, round=0.5),
        hook_keeper=dict(y=round(max(wc0 + 20.0, 262.0 if wc0 > 230 else wc0 + 20.0), 1), foot_length=7.0,
                         loop_diameter=5.0, wire=0.8))


def make_rod(se, L_m, bench):
    L = round(L_m * 1000.0, 1)
    fam = FAMILY[se["family"]]
    cw, tc_nominal, tc_model = ratings(se, L_m)
    quiver = fam.get("quiver") if se["tip"] == "quiver" else None
    if quiver:
        quiver = (quiver[0] * (L / 3600.0) ** 0.3, quiver[1])
    b = RB.solve_blank(L, tc_model * RB.LB, se["action"], se["fibre"], fam["dt"], DB_MAX, se["tip"], quiver)
    if quiver:
        quiver = b.quiver
    rep = RB.bend_report(b, tc_model * RB.LB)
    rep["test_curve_nominal_lb"] = tc_nominal
    butt = -330.0
    rb = lambda s: 0.5 * b.diameter(np.asarray(s, float))  # noqa: E731
    cm = int(round(L / 10.0))
    rid = "rod_%s_%d" % (se["id"], cm)
    spec = copy.deepcopy(bench)
    spec["id"] = rid
    spec["generator_version"] = "0.4.0"
    spec["category"] = se["family"]
    pc_label = se["pieces"]
    fe, npieces = joints(se, L, rb)
    power_txt = ("%g-%g g" % tuple(cw)) if cw else ("%g lb" % se["tc"])
    pieces_txt = ("TELE %d" % npieces) if pc_label == "tele" else ("%d pc" % npieces if npieces == 1 else
                                                                   "%d pcs" % npieces)
    label = "%s %d %s" % (se["model"].upper(), cm, se["power"])
    spec["display"] = dict(brand=se["brand"].upper(), model=se["model"].upper(), label=label,
                           markings=["%.2f m" % L_m, power_txt, se["action"].upper(), pieces_txt,
                                     "LINE %g-%g lb" % tuple(se["line"])])
    spec["dimension_status"] = ("(S) typical of the category (ROD_MARKET_STUDY.md), no maker's drawing; (W) blank "
                                "diameters from the bend solver (rod_bend); (P) the generator's own choice")
    spec["rod"] = dict(length=L, pieces=npieces, casting_weight_g=cw, test_curve_lb=se.get("tc"),
                       line_lb=list(se["line"]), action=se["action"], power=se["power"])
    bl = spec["blank"]
    bl.pop("action_exponent", None)
    bl.pop("ferrule", None)
    bl["butt_diameter"] = rep["butt_diameter"]
    bl["tip_diameter"] = rep["tip_diameter"]
    bl["profile"] = b.profile(61)
    bl["ferrules"] = fe
    if se["tip"] == "quiver" and se.get("tip_colour"):
        bl["tip_paint"] = dict(length=round(min(0.7 * quiver[0], 380.0), 1), material="blank_tip")
    elif se["family"] == "surf" and se.get("tip_colour"):
        bl["tip_paint"] = dict(length=250.0, material="blank_tip")
    spec["handle"] = handle_for(se["handle"], rb, butt)
    gt = guide_train(se["guides"], L)
    g = spec["guides"]
    g["sizes"], g["heights"], g["frames"] = gt["sizes"], gt["heights"], gt["frames"]
    g["stripper_from_seat"], g["first_gap"] = gt["stripper_from_seat"], gt["first_gap"]
    g["tip_top"]["size"] = gt["tip_top"]
    # LODs: the bench's drop lists, with this train's small guides' frames dropped on LOD2
    small = ["Guide%d_Frame" % i for i, sz in enumerate(gt["sizes"]) if sz <= 8]
    for lv in spec["lods"]:
        lv["drop"] = [d for d in lv["drop"] if not (d.startswith("Guide") and d.endswith("_Frame") and d != "Guide*_Frame")]
        if lv["suffix"] == "_lod2":
            lv["drop"] += small
    # colours
    whip = lin(se["whip"]) + [1]
    mats = {"blank": {"baseColorFactor": lin(se["blank"]) + [1], "roughnessFactor": FINISH_ROUGH[se["finish"]],
                      "metallicFactor": 0.3 if se["finish"] == 2 else 0.0},
            "thread": {"baseColorFactor": whip}}
    if se.get("tip_colour"):
        mats["blank_tip"] = {"baseColorFactor": lin(se["tip_colour"]) + [1]}
    spec["materials"] = mats
    spec["look"] = dict(blank=list(se["blank"]), finish=se["finish"], whip=list(se["whip"]),
                        tip=list(se["tip_colour"]) if se.get("tip_colour") else None, grip=HANDLES[se["handle"]]["mat"])
    if HANDLES[se["handle"]]["mat"] == "cork":
        spec["look"]["cork"] = cork_look(se)
    # the game's RodData
    action01 = float(np.clip((0.80 - rep["top_third_share"]) / (0.80 - 0.42), 0.0, 1.0))
    soft = se["fibre"] in ("glass", "composite", "ash")
    game = dict(Kind=se["kind"], KindName=GAME_KIND_NAME[se["kind"]], Length=round(L_m, 2),
                MaxLoad=round(1.1 * se["line"][1] * 0.45359, 2), Action=round(action01, 3),
                ShockAbsorb=round(float(np.clip(0.06 + 0.32 * action01 + (0.06 if soft else 0.0), 0.05, 0.45)), 3),
                CastMult=round(float(np.clip((L_m / 2.7) ** 0.55 * (1.08 - 0.12 * action01), 0.75, 1.6)), 3),
                BlankColor=list(se["blank"]), BlankFinish=se["finish"], WhipColor=list(se["whip"]),
                TipColor=(list(se["tip_colour"]) + [1.0]) if se.get("tip_colour") else [0, 0, 0, 0],
                FoamGrip=HANDLES[se["handle"]]["mat"] in ("eva", "shrink"),
                JointStiffness=rep["joint_stiffness_Nm_per_rad"])
    spec["game"] = game
    spec["bend"] = rep
    spec["catalog"] = dict(series=se["id"], existing_in_game=se["existing"], family=se["family"],
                           category=se["category"], description=se["desc"], length_m=L_m, fibre=se["fibre"],
                           tip=se["tip"], handle=se["handle"], guides=se["guides"])
    spec["references"] = ("No product data copied. Category ranges (S): ROD_MARKET_STUDY.md. Own brand %s (P)."
                          % se["brand"].upper())
    return spec


# ------------------------------------------------------------------ charts (PIL)

def chart(series_rods, path):
    """One panel per series: the blank's shape at 25/50/100 % of its test curve for every length."""
    from PIL import Image, ImageDraw, ImageFont
    cols, pw, ph = 5, 420, 300
    rows = int(math.ceil(len(series_rods) / cols))
    im = Image.new("RGB", (cols * pw, rows * ph), (22, 25, 28))
    dr = ImageDraw.Draw(im)
    try:
        font = ImageFont.truetype("arial.ttf", 13)
        small = ImageFont.truetype("arial.ttf", 11)
    except OSError:
        font = small = ImageFont.load_default()
    pal = [(110, 200, 255), (255, 190, 90), (150, 230, 140), (240, 120, 160)]
    for k, (se, rods) in enumerate(series_rods):
        ox, oy = (k % cols) * pw, (k // cols) * ph
        dr.rectangle([ox + 2, oy + 2, ox + pw - 3, oy + ph - 3], outline=(60, 66, 72))
        dr.text((ox + 10, oy + 8), "%s %s" % (se["brand"], se["model"]), fill=(235, 235, 235), font=font)
        Lmax = max(r["bend"]["curves_m"]["25"][-1][0] for r in rods) + 0.0
        span = max(r["rod"]["length"] for r in rods) / 1000.0 - 0.58
        sc = (pw - 40) / max(span, 0.5)
        x0, y0 = ox + 20, oy + 70
        dr.line([x0, y0, x0 + span * sc, y0], fill=(70, 76, 82))
        for i, r in enumerate(rods):
            c = pal[i % 4]
            for frac, wdt in (("25", 1), ("50", 1), ("100", 2)):
                pts = [(x0 + x * sc, y0 - y * sc) for x, y in r["bend"]["curves_m"][frac]]
                dr.line(pts, fill=c if frac == "100" else tuple(int(v * 0.6) for v in c), width=wdt)
            b = r["bend"]
            dr.text((ox + 10, oy + ph - 22 - 15 * (len(rods) - 1 - i)),
                    "%.2f m  TC %.2f lb  %s  szczyt %.0f%%  %.1f/%.1f mm  %d g" % (
                        r["rod"]["length"] / 1000, b["test_curve_nominal_lb"], b["action_measured"],
                        100 * b["top_third_share"], b["butt_diameter"], b["tip_diameter"], b["blank_mass_g"]),
                    fill=c, font=small)
        _ = Lmax
        dr.text((ox + 10, oy + 26), "%s, %s, %s" % (se["category"], se["action"], se["fibre"]), fill=(160, 166, 172),
                font=small)
    im.save(path)


BEGIN, END = "<!-- rod_catalog.py: tabela (generowana) -->", "<!-- koniec tabeli -->"


def write_table(by_series):
    """The generated part of ROD_CATALOG.md (between BEGIN and END; the rest of the file is written by hand)."""
    L = [BEGIN, "", "| Seria | Kategoria | Długości (m) | Cz. | Ciężar wyrzutu / TC | Żyłka (lb) | Akcja (zmierzona) "
         "| Moc | Włókno | Średnica dolnik/szczyt (mm) | Masa blanku (g) | Przelotki | W grze |",
         "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for se, rods in by_series:
        r0, r1 = rods[0], rods[-1]
        b0, b1 = r0["bend"], r1["bend"]
        cw = r0["rod"]["casting_weight_g"]
        rating = ("%g–%g g" % tuple(cw)) if cw else ("%.2f lb" % b0["test_curve_nominal_lb"])
        if b0.get("quiver_rating_oz"):
            rating += ", szczytówka %.1f oz" % b0["quiver_rating_oz"]
        acts = sorted({r["bend"]["action_measured"] for r in rods})
        L.append("| %s %s (`%s`) | %s | %s | %s | %s | %d–%d | %s (%s) | %s | %s | %.1f/%.2f … %.1f/%.2f | %.0f … %.0f "
                 "| %d … %d | %s |" % (
                     se["brand"], se["model"], se["id"], se["category"],
                     ", ".join("%g" % r["catalog"]["length_m"] for r in rods),
                     "tele" if se["pieces"] == "tele" else str(r0["rod"]["pieces"]), rating,
                     se["line"][0], se["line"][1], se["action"], "/".join(acts), se["power"], se["fibre"],
                     b0["butt_diameter"], b0["tip_diameter"], b1["butt_diameter"], b1["tip_diameter"],
                     b0["blank_mass_g"], b1["blank_mass_g"], len(r0["guides"]["sizes"]), len(r1["guides"]["sizes"]),
                     "tak" if se["existing"] else "nowa"))
    L += ["", END]
    nl = chr(10)
    text = open(DOC, encoding="utf-8").read() if os.path.exists(DOC) else nl.join(["# Katalog", "", BEGIN, END, ""])
    a, b = text.index(BEGIN), text.index(END) + len(END)
    open(DOC, "w", encoding="utf-8", newline=nl).write(text[:a] + nl.join(L) + text[b:])
    print("[catalog] table ->", DOC)


def main():
    bench = json.load(open(BENCH, encoding="utf-8"))
    os.makedirs(SPECS, exist_ok=True)
    charts = sys.argv[sys.argv.index("--charts") + 1] if "--charts" in sys.argv else None
    index, by_series = [], []
    from multiprocessing import Pool
    series = all_series()
    jobs = [(se, L_m, bench) for se in series for L_m in se["lengths"]]
    with Pool(max(1, (os.cpu_count() or 4) - 4)) as pool:
        made = pool.starmap(make_rod, jobs)
    made = {(sp["catalog"]["series"], sp["catalog"]["length_m"]): sp for sp in made}
    for se in series:
        rods = []
        for L_m in se["lengths"]:
            spec = made[(se["id"], L_m)]
            sp = os.path.join(SPECS, spec["id"] + ".json")
            text = json.dumps(spec, indent=1, ensure_ascii=False)
            if not os.path.exists(sp) or open(sp, encoding="utf-8").read() != text:   # unchanged: keep the mtime
                open(sp, "w", encoding="utf-8").write(text)                         # (rod_catalog_build skips it)
            rods.append(spec)
            b = spec["bend"]
            index.append(dict(id=spec["id"], series=se["id"], brand=se["brand"], model=se["model"],
                              family=se["family"], category=se["category"], existing_in_game=se["existing"],
                              length_m=L_m, pieces=spec["rod"]["pieces"], telescopic=se["pieces"] == "tele",
                              casting_weight_g=spec["rod"]["casting_weight_g"],
                              test_curve_nominal_lb=b["test_curve_nominal_lb"], line_lb=list(se["line"]),
                              action=se["action"], action_measured=b["action_measured"], power=se["power"],
                              top_third_share=b["top_third_share"], butt_mm=b["butt_diameter"],
                              tip_mm=b["tip_diameter"], wall_butt_mm=b["wall_butt"], blank_mass_g=b["blank_mass_g"],
                              quiver_oz=b["quiver_rating_oz"], test_curve_reached=b["test_curve_reached"], guides=len(spec["guides"]["sizes"]),
                              stripper_mm=spec["guides"]["sizes"][0], game=spec["game"]))
            print("%-26s %5.2f m  %-12s TC %5.2f lb  top %.2f %-12s  d %5.2f/%4.2f  wall %4.2f  q %.2f  %5.0f g  %2d "
                  "guides  reach %.2f" % (spec["id"], L_m, se["action"], b["test_curve_nominal_lb"],
                                          b["top_third_share"], b["action_measured"], b["butt_diameter"],
                                          b["tip_diameter"], b["wall_butt"], b["taper_exponent"], b["blank_mass_g"],
                                          len(spec["guides"]["sizes"]), b["test_curve_reached"]), flush=True)
        by_series.append((se, rods))
    json.dump(dict(version="1.0", series=len(by_series), rods=len(index), items=index),
              open(INDEX, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    print("[catalog] %d series, %d rods -> %s" % (len(by_series), len(index), INDEX))
    write_table(by_series)
    if charts:
        os.makedirs(charts, exist_ok=True)
        for p in range(0, len(by_series), 15):
            chart(by_series[p:p + 15], os.path.join(charts, "rod_catalog_bend_%02d.png" % (p // 15 + 1)))
        print("[catalog] charts ->", charts)


if __name__ == "__main__":
    main()

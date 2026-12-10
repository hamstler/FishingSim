"""Writes the specs of the catalogue's closed-face and ice reels (docs/katalog_modeli/kolowrotki_100.csv):
SPINCAST (R050, R077, R078, R079, R098), UNDERSPIN (R080), ICE_INLINE (R085, R086), ICE_STRAIGHT (R091) and ICE_SPIN
(R097, on the spinning family generator). One spec per catalogue size row.

    python -I tools/equipment_factory/cad/spec_closed_ice.py [--print]

What is derived and how (every spec's dimension_status says it per number):
  * winding diameter (P/D): the catalogue's srednica_nawoju_szac_mm (retrieve per turn / ratio / pi); where the
    catalogue has none, (S) from the size's mass beside its catalogue siblings
  * spincast spool: flange radius = winding diameter / 2 + 1 mm (the full spool's line lies 1 mm under the lip);
    the core radius and the spool's width from the published capacity (D: packing 0.85; US line classes converted with
    the mono diameters below (S)): the width is chosen for a core of 0.6 of the winding radius, rounded to 0.1 mm,
    then the core is solved exactly for that width
  * inline ice spool: the diameter is (W) (no photographs, no published size); width (W); the core from the mean of
    the published capacity rows (D)
  * straight ice reel: 76 x 19 mm published (P: reel diameter and width); core (W)
  * ice spinning: spool diameter (S) by the size class (500 / 800 / 1500); the core from the capacity (D), in the
    V0.4.1 base's units as reel_spin_family wants it
"""
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SPECS = os.path.join(HERE, "specs")
PACK = 0.85
LB_MM = {2: 0.13, 4: 0.18, 6: 0.23, 8: 0.25, 10: 0.28, 12: 0.30, 15: 0.33, 20: 0.38}   # mono, (S)
READ = "2026-12-09"
ASCII = str.maketrans("ąćęłńóśźżĄĆĘŁŃÓŚŹŻ", "acelnoszzACELNOSZZ")


def vol(rows):
    """Line volume (mm^3, before packing) of capacity rows [(diameter mm, metres)]."""
    return [m * 1000.0 * math.pi * d * d / 4.0 / PACK for d, m in rows]


def slug(*parts):
    return "_".join(p.translate(ASCII).lower().replace(" ", "_").replace("-", "").replace(".", "")
                    for p in parts)


def fin(kind, colour, rough=0.3, axis="Y", turned=True):
    return {"kind": kind, "colour": list(colour), "rough": rough, "axis": axis, "turned": turned}


# ---------------------------------------------------------------- palettes (W)
BLACK = (0.025, 0.026, 0.028)
GRAPHITE = (0.06, 0.062, 0.066)
SILVER = (0.7, 0.71, 0.73)
GOLD = (0.78, 0.56, 0.24)
GUNMETAL = (0.22, 0.23, 0.25)
CHAMPAGNE = (0.72, 0.62, 0.45)
RED = (0.55, 0.06, 0.04)
CREAM = (0.78, 0.74, 0.64)
ICE_BLUE = (0.42, 0.62, 0.78)
WHITE = (0.82, 0.83, 0.84)


def spincast_palette(cover, body, accent, knob=BLACK, crank=SILVER, under=False, drag="star"):
    p = {"Body": fin("satin_plastic", body, 0.42), "Cover": cover, "LineRing": fin("polished", (0.86, 0.86, 0.88), 0.06),
         "Spool": fin("satin_plastic", GRAPHITE, 0.5), "Rotor": fin("brushed", SILVER, 0.25, "Y"),
         "Crank": fin("polished", crank, 0.12, "X"), "Knob": fin("satin_plastic", knob, 0.4)}
    p["Trigger" if under else "Button"] = fin("satin_plastic", accent, 0.35)
    p["StarDrag" if drag == "star" else "DragDial"] = fin("satin_plastic", accent if drag == "dial" else BLACK, 0.4,
                                                          "X")
    return p


# ---------------------------------------------------------------- spincast and underspin rows (from the catalogue)
# (cat, row, source, brand, model, size, winding_d or None, ratio, retrieve_cm, mass_g, capacity rows, note)
SPINCAST = [
    ("R050", "80", "https://www.daiwa.com/scandinavia/product/25voccn", "Ostoja", "Puszka", "80", 34.1, 4.3, 46, 260,
     [(0.28, 70)], "0.28-70"),
    ("R050", "100", "https://www.daiwa.com/scandinavia/product/25voccn", "Ostoja", "Puszka", "100", 46.6, 4.3, 63,
     270, [(0.28, 90)], "0.28-90"),
    ("R050", "120", "https://www.daiwa.com/scandinavia/product/25voccn", "Ostoja", "Puszka", "120", 48.9, 4.3, 66,
     330, [(0.30, 110)], "0.30-110"),
    ("R077", "202 (rozm. 30)", "https://www.zebco.com/en/shop/reels/spincast-8ae78137/202bkreel", "Ostoja", "Bączek",
     "202", 43.2, 2.8, 38, 176, [(LB_MM[10], 101)], "10 lb-101 m"),
    ("R077", "404 (rozm. 40)", "https://www.zebco.com/en/shop/reels/spincast-8ae78137/404bkreel", "Ostoja", "Bączek",
     "404", 48.9, 2.8, 43, 255, [(LB_MM[15], 82)], "15 lb-82 m"),
    ("R077", "606 (rozm. 60)", "https://www.zebco.com/en/shop/reels/spincast-8ae78137/606bkreel", "Ostoja", "Bączek",
     "606", 50.9, 3.0, 48, 303, [(LB_MM[20], 101)], "20 lb-101 m"),
    ("R077", "808 (rozm. 80)", "https://www.zebco.com/en/shop/reels/spincast-8ae78137/808sfreel", "Ostoja", "Bączek",
     "808", 58.8, 2.6, 48, 544, [(LB_MM[20], 133)], "20 lb-133 m"),
    ("R078", "33 Gold (rozm. 30)", "https://www.zebco.com/en/shop/reels/spincast-8ae78137/33greel", "Borealis",
     "Bączek", "33", 45.0, 4.1, 58, 272, [(LB_MM[10], 110)], "10 lb-110 m"),
    ("R078", "33 Max (rozm. 60)", "https://www.zebco.com/en/shop/reels/spincast-8ae78137/33mxreel", "Borealis",
     "Bączek", "33 Max", 50.2, 2.6, 41, 352, [(LB_MM[20], 91)], "20 lb-91 m"),
    ("R079", "30", "https://www.zebco.com/en/shop/reels/spincast-8ae78137/bullmgreel", "Kaminari", "Pocisk", "30",
     47.4, 5.1, 76, 309, [(LB_MM[10], 82)], "10 lb-82 m"),
    ("R080", "10", "https://www.zebco.com/en/shop/reels/trigger-19d063c7/33mtreel", "Ostoja", "Spust", "10", 30.4,
     4.3, 41, 170, [(LB_MM[4], 82)], "4 lb-82 m"),
    ("R098", "6", "https://www.fishusa.com/Pflueger-Trion-Spincasting-Reel/", "Ostoja", "Kapsel", "6", None, 3.4,
     None, 210, [(LB_MM[4], 133), (LB_MM[6], 82), (LB_MM[8], 64)], "4 lb-133 m, 6 lb-82 m, 8 lb-64 m"),
    ("R098", "10", "https://www.fishusa.com/Pflueger-Trion-Spincasting-Reel/", "Ostoja", "Kapsel", "10", None, 3.8,
     None, 289, [(LB_MM[8], 82), (LB_MM[10], 69), (LB_MM[12], 59)], "8 lb-82 m, 10 lb-69 m, 12 lb-59 m"),
]
# (S) winding diameters where the catalogue has none: by mass beside the Zebco 202 (176 g, 43.2) and 33 (272 g, 45.0)
EST_WD = {("R098", "6"): 44.0, ("R098", "10"): 48.0}

# per model (W): look and the generator's free choices
LOOK = {
    "R050": dict(drag="dial", cover=fin("brushed", SILVER, 0.22, "Y"), body=BLACK, accent=RED,
                 geo=dict(cover_grooves=[0.35, 0.62], nose_out=0.26, dome_n=2.4)),
    "R077": dict(drag="star", cover=fin("satin_plastic", BLACK, 0.3), body=GRAPHITE, accent=(0.12, 0.13, 0.15),
                 geo=dict(cover_grooves=[0.5], nose_out=0.3, dome_n=2.2, body_length=0.9)),
    "R078": dict(drag="dial", cover=fin("polished", GOLD, 0.1), body=(0.05, 0.04, 0.035), accent=BLACK, knob=CREAM,
                 geo=dict(cover_grooves=[0.3, 0.55, 0.8], nose_out=0.28, dome_n=2.6)),
    "R079": dict(drag="dial", cover=fin("anodized", BLACK, 0.25, "Y"), body=GRAPHITE, accent=RED,
                 geo=dict(cover_grooves=[], nose_out=0.42, dome_n=2.0, body_length=1.05, cover_cyl=0.4)),
    "R080": dict(drag="dial", cover=fin("brushed", SILVER, 0.22, "Y"), body=BLACK, accent=GRAPHITE, under=True,
                 geo=dict(cover_grooves=[0.5], nose_out=0.32, dome_n=2.4, body_radius=0.84)),
    "R098": dict(drag="star", cover=fin("anodized", CHAMPAGNE, 0.24, "Y"), body=GUNMETAL, accent=BLACK,
                 geo=dict(cover_grooves=[0.4], nose_out=0.3, dome_n=2.5)),
}


def spincast_specs():
    out = []
    for cat, row, src, brand, model, size, wd, ratio, rcm, mass, cap, captxt in SPINCAST:
        est = wd is None
        if est:
            wd = EST_WD[(cat, row)]
        Rs = round(wd / 2 + 1.0, 2)
        R = Rs - 1.0                                   # winding's outer radius (MaxWindingRadius)
        V = sum(vol(cap)) / len(cap)
        ww = V / (math.pi * R * R * (1 - 0.36))       # width for a core of 0.6 R
        ft = 1.4
        Wsp = round(ww + 2 * (ft + 1.3), 1)
        ww = Wsp - 2 * (ft + 1.3)
        r = math.sqrt(R * R - V / (math.pi * ww))
        look = LOOK[cat]
        under = look.get("under", False)
        geo = dict(spool_width=Wsp, core_radius=round(r, 3), flange_thickness=ft, mount="under" if under else "over",
                   drag=look["drag"], crank_arm=round(1.6 * Rs, 1), knob_length=round(min(22.0, 0.55 * Rs + 8), 1),
                   star_radius=0.5, button_radius=0.42, nose_hole=round(2.6 + 0.04 * Rs, 2))
        if under:
            geo.update(stem_height=0.95, trigger_length=round(1.5 * Rs + 8, 1), trigger_rise=6.0, trigger_z=0.5,
                       trigger_y=0.0, crank_rest_deg=200.0)
        geo.update(look["geo"])
        sid = "reel_%s_%s" % (cat.lower(), slug(brand, model, size))
        fins = spincast_palette(look["cover"], look["body"], look["accent"], look.get("knob", BLACK),
                                under=under, drag=look["drag"])
        real = {"spool_diameter_mm": round(2 * Rs, 2), "winding_diameter_mm": wd, "gear_ratio": ratio,
                "retrieve_cm": rcm, "mass_g": mass, "line": captxt,
                "capacity_rows_mm_m": [[d, m] for d, m in cap]}
        status = ("%s; D: spool flange = winding diameter %s / 2 + 1 mm, core %.2f and width %.1f from the capacity "
                  "(packing 0.85, the width chosen for a core of 0.6 R, the core solved for it; US line classes as "
                  "mono %s (S)); S: head, cover, body, stem, foot and crank proportioned to the spool from the free-"
                  "licence photos build/reel_refs/R078 and R080; W: profiles, grooves, drag %s, button / trigger, "
                  "palette" % ("P: gear ratio %s, retrieve %s cm, mass %s g, capacity %s" % (ratio, rcm, mass, captxt)
                               if not est else "P: gear ratio %s, mass %s g, capacity %s; S: winding diameter %s mm "
                               "from the mass beside the catalogue's siblings" % (ratio, mass, captxt, wd),
                               wd, r, Wsp, ", ".join("%s lb = %s mm" % (k, v) for k, v in LB_MM.items()),
                               look["drag"]))
        out.append({
            "id": sid,
            "catalogue": {"id": cat, "row": row, "source": src, "read": READ},
            "generator": "reel_spincast", "generator_version": "1.0.0", "type": "reel",
            "category": "underspin" if under else "spincast",
            "display": {"brand": brand.upper(), "model": model.upper(), "size_label": size,
                        "markings": "none on the model (no size print)"},
            "seed": 5000 + len(out), "real": real, "geometry": geo,
            "line_check_mm": sorted({d for d, _ in cap}), "finish": fins,
            "budgets": {"master": "unlimited", "hero": 150000, "lod1": 60000, "lod2": 18000},
            "animation": {"crank": "forward (the knob over the top towards the rod tip)", "rotor_per_crank": ratio,
                          "spool": "fixed while reeling; turns about Y only when the drag slips",
                          "release": "trigger pulled up-back about X before the cast" if under else
                                     "thumb button pressed forwards (ButtonTravel) and held through the cast"},
            "dimension_status": status,
            "references": "docs/katalog_modeli/kolowrotki_100.md; build/reel_refs/R078 (CC0), R080 (CC BY-SA 4.0); "
                          "proportions only, original design"})
    return out


# ---------------------------------------------------------------- ice reels
def inline_specs():
    out = []
    rows = [
        ("R085", "Ghost 2.5", "https://www.fishusa.com/13-Fishing-FreeFall-Ghost-Inline-Reel/", "Kaminari",
         "Przerębel", "Ghost", 2.5, 187, 3.0, [(LB_MM[2], 320), (LB_MM[4], 114), (LB_MM[8], 73)],
         "2 lb-320 m, 4 lb-114 m, 8 lb-73 m", 50.0, True,
         dict(Frame=fin("satin_plastic", (0.62, 0.66, 0.7), 0.38, "X"), Spool=fin("satin_plastic", WHITE, 0.32, "X"),
              StarDrag=fin("satin_plastic", BLACK, 0.4, "X"), Crank=fin("anodized", BLACK, 0.3, "X"),
              Knob=fin("eva", BLACK, 0.5), Trigger=fin("satin_plastic", ICE_BLUE, 0.35, "X"))),
        ("R085", "Carbon 2.5", "https://www.fishusa.com/13-Fishing-FreeFall-Carbon-Inline-Reel/", "Kaminari",
         "Przerębel", "Carbon", 2.5, 172, 3.0, [(LB_MM[2], 320), (LB_MM[4], 114), (LB_MM[8], 73)],
         "2 lb-320 m, 4 lb-114 m, 8 lb-73 m", 50.0, True,
         dict(Frame=fin("graphite", GRAPHITE, 0.4, "X"), Spool=fin("anodized", GUNMETAL, 0.28, "X"),
              StarDrag=fin("satin_plastic", BLACK, 0.4, "X"), Crank=fin("anodized", BLACK, 0.3, "X"),
              Knob=fin("eva", BLACK, 0.5), Trigger=fin("anodized", RED, 0.3, "X"))),
        ("R086", "2.7", "https://www.fishusa.com/13-Fishing-Descent-Aluminum-Inline-Reel/", "Ironwood", "Przerębel",
         "2.7", 2.7, 201, 2.0, [(LB_MM[2], 320), (LB_MM[4], 192), (LB_MM[6], 137)],
         "2 lb-320 m, 4 lb-192 m, 6 lb-137 m", 54.0, False,
         dict(Frame=fin("anodized", (0.06, 0.07, 0.09), 0.3, "X"), Spool=fin("anodized", SILVER, 0.22, "X"),
              StarDrag=fin("anodized", SILVER, 0.25, "X"), Crank=fin("anodized", (0.06, 0.07, 0.09), 0.3, "X"),
              Knob=fin("eva", BLACK, 0.5))),
    ]
    for cat, row, src, brand, model, size, ratio, mass, drag, cap, captxt, D, trig, fins in rows:
        R = D / 2 - 1.0
        V = vol(cap)
        Vm = sum(V) / len(V)
        ww = 10.0
        ff = 1.6
        W = ww + 2 * (ff + 1.5)
        r = math.sqrt(R * R - Vm / (math.pi * ww))
        geo = dict(spool_width=round(W, 2), core_radius=round(r, 3), flange_thickness=ff, ports=6, port_radius=0.36,
                   crank_axis=[-0.18, -0.22], crank_arm=round(0.62 * D / 2 + 14, 1), crank_rest_deg=250.0,
                   star_radius=round(0.22 * D, 1), trigger=trig, plate_ports=0 if trig else 5,
                   guard_span=[205.0, 345.0] if trig else [200.0, 350.0])
        sid = "reel_%s_%s" % (cat.lower(), slug(brand, model, size))
        out.append({
            "id": sid, "catalogue": {"id": cat, "row": row, "source": src, "read": READ},
            "generator": "reel_ice_inline", "generator_version": "1.0.0", "type": "reel", "category": "ice_inline",
            "display": {"brand": brand.upper(), "model": model.upper(), "size_label": size,
                        "markings": "none on the model (no size print)"},
            "seed": 5100 + len(out),
            "real": {"spool_diameter_mm": D, "gear_ratio": ratio, "mass_g": mass, "drag_kg": drag, "line": captxt,
                     "capacity_rows_mm_m": [[d, m] for d, m in cap]},
            "geometry": geo, "line_check_mm": sorted({d for d, _ in cap}), "finish": fins,
            "budgets": {"master": "unlimited", "hero": 120000, "lod1": 50000, "lod2": 15000},
            "animation": {"crank": "forward (the knob over the top towards the rod tip)",
                          "spool_per_crank": ratio, "spool": "about X; runs free while the trigger is pressed" if trig
                          else "about X"},
            "dimension_status": "P: gear ratio %s (the model's code, as the catalogue reads it), mass %s g, drag %s kg, "
                                "capacity %s; D: core %.2f from the mean of the capacity rows (packing 0.85; the rows "
                                "disagree by up to %.0f %%; US line classes as mono, S); W: spool diameter %s and "
                                "winding width %s (no free photographs of ice reels and no published size), every "
                                "frame, guard, eye, crank and %sproportion" % (
                                    ratio, mass, drag, captxt, r, 100 * (max(V) - min(V)) / Vm, D, ww,
                                    "trigger " if trig else ""),
            "references": "docs/katalog_modeli/kolowrotki_100.md; no photographs (none under a free licence): an "
                          "original design from the catalogue's numbers"})
    return out


def jigger_specs():
    geo = dict(core_radius=round(0.5 * 37.0, 2), flange_thickness=2.2, ports=5, port_radius=0.42, handle_radius=0.8,
               handle_length=20.0, handle_knob_radius=5.5, foot_gap=8.0)
    fins = {"Bracket": fin("satin_plastic", BLACK, 0.45, "X"), "Spool": fin("satin_plastic", (0.62, 0.07, 0.05), 0.35, "X"),
            "Handle": fin("satin_plastic", CREAM, 0.4, "X"), "TensionNut": fin("satin_plastic", BLACK, 0.4, "X")}
    return [{
        "id": "reel_r091_ostoja_bebenek_r10b",
        "catalogue": {"id": "R091", "row": "R-10B", "source": "https://www.fishusa.com/HT-Enterprises-Little-Jigger-Ice-Reel/",
                      "read": READ},
        "generator": "reel_ice_jigger", "generator_version": "1.0.0", "type": "reel", "category": "ice_straight",
        "display": {"brand": "OSTOJA", "model": "BĘBENEK", "size_label": "R-10B",
                    "markings": "none on the model (no size print)"},
        "seed": 5200,
        "real": {"spool_diameter_mm": 74.0, "spool_width_mm": 19.0, "reel_diameter_mm": 76.0, "gear_ratio": 1.0},
        "geometry": geo, "line_check_mm": [0.2], "finish": fins,
        "budgets": {"master": "unlimited", "hero": 80000, "lod1": 30000, "lod2": 10000},
        "animation": {"spool": "about X, 1:1 with the handle (direct drive)", "tension": "the wing nut sets friction"},
        "dimension_status": "P: reel diameter 76 and width 19 (the seller's page as the catalogue read it), no gearing; "
                            "S: spool flange 74 (1 mm under the reel's 76 on each side); W: core 0.5 R, bracket, foot, "
                            "ports, handle, wing nut and line keeper (no free photographs of ice reels)",
        "references": "docs/katalog_modeli/kolowrotki_100.md; no photographs: an original design"}]


def ice_spin_specs():
    """ICE_SPIN: the spinning family generator (V0.4.1 scaled). Spool diameters (S) by size class; the core from the
    capacity (D) in the base's units: Rmax = (24 - 1) s, W = (17 - 2.6) s, core_base = r / s + taper / 2."""
    out = []
    rows = [("S5", 5.1, 35.0, (LB_MM[4], 64), "4 lb-64 m"), ("S8", 5.1, 40.0, (LB_MM[6], 110), "6 lb-110 m"),
            ("S15", 6.2, 44.0, (LB_MM[10], 119), "10 lb-119 m")]
    for size, ratio, D, (d, m), captxt in rows:
        s = D / 48.0
        Rmax, W = 23.0 * s, 14.4 * s
        V = vol([(d, m)])[0]
        r = math.sqrt(Rmax * Rmax - V / (math.pi * W))
        core_base = r / s + 0.175
        out.append({
            "id": "reel_r097_borealis_szron_%s" % size.lower(),
            "catalogue": {"id": "R097", "row": size, "source": "https://www.fishusa.com/Eagle-Claw-CRYO-Series-Spinning-Reel/",
                          "read": READ},
            "generator": "reel_spin_family", "generator_version": "1.0.0", "type": "reel", "category": "ice_spinning",
            "display": {"brand": "BOREALIS", "model": "SZRON", "size_label": size,
                        "markings": "none on the model (no size print)"},
            "seed": 5300 + len(out), "base_spec": "specs/reel_spin_3000_v041.json",
            "real": {"spool_diameter_mm": D, "gear_ratio": ratio, "bearings": "6/1", "line": captxt},
            "overrides": {"gear": {"ratio": ratio}, "spool": {"core_radius": round(core_base, 2)}},
            "line_check_mm": [d],
            "finish": {"Body": fin("graphite", (0.05, 0.06, 0.08), 0.4), "SidePlate": fin("graphite", (0.05, 0.06, 0.08), 0.4),
                       "RearProtector": fin("satin_plastic", BLACK, 0.4), "Screws": fin("polished", SILVER, 0.15),
                       "Rotor": fin("graphite", (0.05, 0.06, 0.08), 0.4), "Spool": fin("anodized", ICE_BLUE, 0.25, "Y"),
                       "DragKnob": fin("satin_plastic", BLACK, 0.4), "BailArm": fin("polished", SILVER, 0.12),
                       "BailHolder": fin("polished", SILVER, 0.12), "BailWire": fin("polished", SILVER, 0.1),
                       "BailScrews": fin("polished", SILVER, 0.15), "Roller": fin("polished", SILVER, 0.1),
                       "Crank": fin("anodized", BLACK, 0.3, "X"), "Knob": fin("eva", BLACK, 0.5),
                       "LineClip": fin("polished", SILVER, 0.15)},
            "budgets": {"master": "unlimited", "hero": 150000, "lod1": 60000, "lod2": 18000},
            "animation": {"crank": "forward (top of the knob towards the rod tip)", "rotor_per_crank": ratio,
                          "oscillation": "crank synchronous"},
            "dimension_status": "P: gear ratio %s, bearings 6/1, capacity %s; S: spool diameter %s mm for the %s size "
                                "class (an ice mini spinning reel; the catalogue: 'an ordinary SPIN_FD at size 500'), "
                                "every other size = the V0.4.1 benchmark scaled by %s/48; D: core from the capacity "
                                "(packing 0.85; %s lb = %s mm mono, S)" % (
                                    ratio, captxt, D, {"S5": "500", "S8": "800", "S15": "1500"}[size], D,
                                    {0.18: 4, 0.23: 6, 0.28: 10}[d], d),
            "references": "docs/katalog_modeli/kolowrotki_100.md; proportions only, original design"})
    return out


def main():
    specs = spincast_specs() + inline_specs() + jigger_specs() + ice_spin_specs()
    for sp in specs:
        path = os.path.join(SPECS, sp["id"] + ".json")
        json.dump(sp, open(path, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
        g = sp.get("geometry", sp.get("overrides"))
        print("%-46s %-16s D %-6s %s" % (sp["id"], sp["generator"], sp["real"]["spool_diameter_mm"],
                                         {k: g[k] for k in ("spool_width", "core_radius") if k in g} or g))
    print("%d specs" % len(specs))


if __name__ == "__main__":
    main()

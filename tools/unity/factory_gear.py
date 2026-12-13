#!/usr/bin/env python3
"""Project Precision gear into the game: the factory's rods and reels as shop items.

    python -I tools/unity/factory_gear.py [--models] [--items] [--dry]

--models  copies the factory's game models into unity/Assets/StreamingAssets/Models/factory (gitignored: the models
          stay out of the repository's history; this script is how a checkout gets them):
            rods   X:/Gra/equipment-factory-builds/rod_catalog/<rod>/<rod>.glb + .json (the hero GLB; the rods' shared
                   pictures ../textures/*.png go to Models/textures),
            reels  the fixed-spool reels the game can assemble (Rotor, Bail, Spool, Crank), from REEL_SOURCES.
--items   writes the shop items as Godot resources (data/tackle, the source the build's tres_to_json reads) and their
          JSON (unity/Assets/StreamingAssets/data/tackle):
            rods   the 81 series rods already sold (s_<series>_<cm>) keep their id and game numbers and take the factory
                   model of the same name (rod_<series>_<cm>); the catalogue's other rods come in as new s_ items with
                   the catalogue's game numbers (RodData from the factory's bend model), price and level from the sold
                   rods nearest in kind, strength and length;
            reels  fr_<model id> items with the factory reel's real numbers (drag, retrieve per crank turn, capacity of
                   0.25 mm line from its catalogue rows), price and level from the retired reels nearest in drag and
                   capacity; and unity/Assets/Scripts/Game/RetiredGear.cs: every retired reel id (the Meshy reels) ->
                   the factory reel that replaces it in a save (Profile.Upgrade).
Names are the game's invented brands (docs/katalog_modeli: nazwa_w_grze); no product names.
"""
import csv, glob, json, math, os, re, shutil, sys

sys.stdout.reconfigure(encoding="utf-8")
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
EQUIP = "X:/Gra/equipment-factory-builds"
ROD_DIR = os.path.join(EQUIP, "rod_catalog")
# the reels' final builds: the fixed-spool family with stem 1.3 (2026-12-13), then family B's ice spinning reels
REEL_SOURCES = [os.path.join(EQUIP, "family_stem13", "game"), os.path.join(EQUIP, "family_b_stem13", "game")]
REEL_PARTS = ("Rotor", "Bail", "Spool", "Crank")
MODELS = os.path.join(ROOT, "unity", "Assets", "StreamingAssets", "Models")
DATA = os.path.join(ROOT, "data", "tackle")
JSON_DATA = os.path.join(ROOT, "unity", "Assets", "StreamingAssets", "data", "tackle")
REEL_CSV = os.path.join(ROOT, "docs", "katalog_modeli", "kolowrotki_100.csv")
ROD_INDEX = os.path.join(ROOT, "tools", "equipment_factory", "catalog", "rod_catalog.json")
DRY = "--dry" in sys.argv

# price and level by brand (the game's invented makers): budget .. premium
BRAND = {"Ostoja": 0.75, "Borealis": 0.9, "Fjordline": 1.0, "Ironwood": 1.05, "Kaminari": 1.15, "Hokuto": 1.25}
BRAND_LEVEL = {"Ostoja": -1, "Hokuto": 1}
# the starter reel (Profile.Reel / Owned): the cheapest small reel, at mlynek1000's price and level
STARTER_REEL = "fr_r070_ostoja_jesion_500"
STARTER_PRICE, STARTER_LEVEL = 35, 1
KEEP_REELS = {"r_kaminari_raiden_3000"}        # a factory reel already sold (factory/reel_spin_3000)
CATEGORY = {
    "spinning_front_drag": "spinningowy z przednim hamulcem", "feeder_front_drag": "feederowy z przednim hamulcem",
    "freespool_front_drag": "z wolnym biegiem szpuli", "freespool_bigpit": "big pit z wolnym biegiem",
    "bigpit": "big pit, długi rzut", "ice_spinning": "mały spinningowy (podlodowy)",
}
SIZES = (500, 1000, 2500, 4000, 6000, 8000, 10000, 14000)


# ------------------------------------------------------------------------------------------------ Godot resources
def tres(script, fields):
    out = [f'[gd_resource type="Resource" script_class="{script}" load_steps=2 format=3]', "",
           f'[ext_resource type="Script" path="res://src/Data/{script}.cs" id="1"]', "", "[resource]",
           'script = ExtResource("1")']
    for k, v in fields.items():
        if isinstance(v, bool):
            s = "true" if v else "false"
        elif isinstance(v, str):
            s = '"' + v.replace('"', '\\"') + '"'
        elif isinstance(v, tuple):
            c = list(v) + [1.0] * (4 - len(v))
            s = "Color(%s)" % ", ".join(f"{float(x):g}" for x in c[:4])
        elif isinstance(v, float):
            s = f"{v:.1f}" if v == int(v) else f"{v:g}"
        else:
            s = str(v)
        out.append(f"{k} = {s}")
    return "\n".join(out) + "\n"


def to_json(path, folder, item_id):
    sys.path.insert(0, os.path.join(ROOT, "tools", "unity"))
    import tres_to_json
    with open(os.path.join(JSON_DATA, folder, item_id + ".json"), "w", encoding="utf-8") as fh:
        json.dump(tres_to_json.convert(path), fh, ensure_ascii=False, indent=1)


def write(script, folder, item_id, fields):
    path = os.path.join(DATA, folder, item_id + ".tres")
    if DRY:
        return
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(tres(script, fields))
    to_json(path, folder, item_id)


def set_model(folder, item_id, model):
    """An existing item takes a factory model: only its Model line changes (resource and JSON)."""
    path = os.path.join(DATA, folder, item_id + ".tres")
    text = open(path, encoding="utf-8").read()
    if re.search(r'^Model = ".*"$', text, flags=re.M):
        text = re.sub(r'^Model = ".*"$', f'Model = "{model}"', text, flags=re.M)
    else:
        text = text.rstrip("\n") + f'\nModel = "{model}"\n'
    if DRY:
        return
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)
    to_json(path, folder, item_id)


def nearest(target, pool, key, k=3):
    """The median price and level of the k items of pool nearest target by key (a distance)."""
    best = sorted(pool, key=lambda p: key(target, p))[:k]
    prices = sorted(p["Price"] for p in best)
    levels = sorted(p["RequiredLevel"] for p in best)
    return prices[len(prices) // 2], levels[len(levels) // 2]


def round_price(p):
    step = 5 if p < 300 else 10 if p < 1000 else 25
    return int(max(step, round(p / step) * step))


# ------------------------------------------------------------------------------------------------ reels
def reel_models():
    """Model id -> (glb, json, data) of every reel the game can assemble, the first source holding it."""
    found = {}
    for src in REEL_SOURCES:
        for js in sorted(glob.glob(os.path.join(src, "reel_*.json"))):
            mid = os.path.basename(js)[:-5]
            if mid in found:
                continue
            d = json.load(open(js, encoding="utf-8"))
            if all(p in d.get("groups", {}) for p in REEL_PARTS):
                found[mid] = (js[:-5] + ".glb", js, d)
    return found


def lb_to_mm(lb):
    """A mono line's diameter (mm) for its breaking strain in lb (the usual chart: 4 lb 0.18, 10 lb 0.28, 20 lb 0.40)."""
    return 0.09 * math.sqrt(lb)


def capacity_025(real):
    """Metres of 0.25 mm line from the catalogue's rows (mm-m or lb-m pairs), scaled by the cross-section."""
    rows = [tuple(r) for r in real.get("capacity_rows_mm_m") or []]
    if not rows:
        for part in str(real.get("line", "")).split(","):
            m = re.match(r"\s*([\d.]+)\s*(lb)?\s*-\s*([\d.]+)", part)
            if m:
                d = float(m.group(1))
                rows.append((lb_to_mm(d) if m.group(2) else d, float(m.group(3))))
    if not rows:
        return None
    d, metres = min(rows, key=lambda r: abs(r[0] - 0.25))
    return metres * (d / 0.25) ** 2


def flat(text):
    return re.sub(r"[^a-z0-9ąćęłńóśźż]+", "_", text.lower()).strip("_")


def game_name(rid, rows):
    """The catalogue's game name of this model: the row whose size ends the model id (the longest such), else the row
    whose name ends like the id, else the id in words."""
    words = rid.split("_")[1:]
    tail = words[-1].lower()
    sized = [r for r in rows if flat(r["rozmiar"]) and "_".join(words).lower().endswith(flat(r["rozmiar"]))]
    if sized:
        return max(sized, key=lambda r: len(flat(r["rozmiar"])))["nazwa_w_grze"].strip()
    for r in rows:
        name = r["nazwa_w_grze"].strip()
        flat_name = flat(name)
        if flat_name.endswith("_" + tail) or flat_name == "_".join(words).lower():
            return name
    for r in rows:
        name = r["nazwa_w_grze"].strip()
        if tail in re.sub(r"[^a-z0-9]+", "", name.lower()):
            return name
    return " ".join(w.upper() if any(ch.isdigit() for ch in w) else w.capitalize() for w in words)


def solve3(a, b):
    """Solves the 3x3 system a x = b (Cramer)."""
    def det(m):
        return (m[0][0] * (m[1][1] * m[2][2] - m[1][2] * m[2][1]) - m[0][1] * (m[1][0] * m[2][2] - m[1][2] * m[2][0])
                + m[0][2] * (m[1][0] * m[2][1] - m[1][1] * m[2][0]))
    d = det(a)
    out = []
    for i in range(3):
        m = [row[:] for row in a]
        for r in range(3):
            m[r][i] = b[r]
        out.append(det(m) / d)
    return out


def price_model(old_reels):
    """log price = a + b log drag + c log capacity, fitted on the retired reels (least squares); level from price
    the same way (level = p + q log price)."""
    xs = [(1.0, math.log(o["DragMax"]), math.log(o["LineCapacity"])) for o in old_reels]
    ys = [math.log(o["Price"]) for o in old_reels]
    ata = [[sum(x[i] * x[j] for x in xs) for j in range(3)] for i in range(3)]
    aty = [sum(x[i] * y for x, y in zip(xs, ys)) for i in range(3)]
    a, b, c = solve3(ata, aty)
    lp = [math.log(o["Price"]) for o in old_reels]
    lv = [o["RequiredLevel"] for o in old_reels]
    n, mx, my = len(lp), sum(lp) / len(lp), sum(lv) / len(lv)
    q = sum((x - mx) * (y - my) for x, y in zip(lp, lv)) / sum((x - mx) ** 2 for x in lp)
    p = my - q * mx
    return (lambda drag, cap: math.exp(a + b * math.log(drag) + c * math.log(cap))), (lambda price: p + q * math.log(price))


def reel_items(old_reels):
    rows = {}
    for r in csv.DictReader(open(REEL_CSV, encoding="utf-8"), delimiter=";"):
        rows.setdefault(r["id"].strip().lower(), []).append(r)
    price_of, level_of = price_model(old_reels)
    models = sorted(reel_models().items())
    # a reel whose catalogue row has no line capacity takes that of the reel nearest in spool diameter
    known = [(float(d["real"]["spool_diameter_mm"]), capacity_025(d["real"])) for _, (_, _, d) in models
             if d.get("real", {}).get("spool_diameter_mm") and capacity_025(d["real"])]
    items = []
    for mid, (glb, js, d) in models:
        rid = mid[len("reel_"):]
        real = d.get("real", {})
        brand = rid.split("_")[1].capitalize()
        name = game_name(rid, rows.get(rid.split("_")[0], []))
        ratio = real.get("gear_ratio")
        ratio = float(str(ratio).split("/")[0]) if ratio not in (None, "") else None
        retrieve = real.get("retrieve_cm")
        if retrieve in (None, ""):
            retrieve = math.pi * float(real.get("spool_diameter_mm") or 45) * (ratio or 5) / 10
        retrieve = float(str(retrieve).split("/")[0])
        cap = capacity_025(real)
        if cap is None:
            dia = float(real.get("spool_diameter_mm") or 45)
            cap = min(known, key=lambda k: abs(k[0] - dia))[1] if known else 100.0
        drag = real.get("drag_kg")
        drag = float(str(drag).split("-")[0]) if drag not in (None, "") else round(1.0 + 0.016 * cap, 1)
        category = CATEGORY.get(d.get("category", ""), "stałoszpulowy")
        label = f"{name} · {category}"
        if not re.search(r"(?<!\d)\d{3,5}(?!\d)", name):
            # the shop's size filter and the line smoke read the size from the name: the nearest classic size
            size = min(SIZES, key=lambda s: abs(math.log(s / max(cap * 28, 1))))
            label += f", rozmiar {size}"
        item = {"id": "fr_" + rid, "model": "factory/" + mid, "brand": brand, "name": name, "DisplayName": label,
                "DragMax": round(drag, 1), "ReelSpeed": round(retrieve / 24, 3), "LineCapacity": float(max(5, round(cap / 5) * 5)),
                "category": d.get("category", "")}
        price = price_of(item["DragMax"], item["LineCapacity"])
        item["Price"] = round_price(price * BRAND.get(brand, 1.0))
        item["RequiredLevel"] = int(min(10, max(1, round(level_of(price)) + BRAND_LEVEL.get(brand, 0))))
        if item["id"] == STARTER_REEL:
            item["Price"], item["RequiredLevel"] = STARTER_PRICE, STARTER_LEVEL
        ratio_s = (f"przełożenie {ratio:g}:1, ".replace(".", ",")) if ratio else ""
        drag_s = f"{item['DragMax']:g}".replace(".", ",")
        item["Description"] = (f"{name} (Project Precision), {category}: {ratio_s}{retrieve:.0f} cm żyłki na obrót korbki, "
                               f"hamulec do {drag_s} kg, {item['LineCapacity']:.0f} m żyłki 0,25 mm.")
        items.append(item)
    return items


def retire_map(old, new):
    """Each retired reel -> the factory reel nearest in drag and capacity (a free-spool reel to a free-spool one)."""
    out = {}
    for o in old:
        free = "wolny" in o["DisplayName"].lower() or "freespool" in o["id"] or "frispole" in o["id"]
        best = min(new, key=lambda n: abs(math.log(o["DragMax"] / n["DragMax"]))
                   + 0.7 * abs(math.log(o["LineCapacity"] / n["LineCapacity"]))
                   + (0.3 if free != n["category"].startswith("freespool") else 0.0))
        out[o["id"]] = best["id"]
    out["mlynek1000"] = STARTER_REEL
    return out


# ------------------------------------------------------------------------------------------------ rods
ACTION = {"Fast": "szybką: pracuje górna część blanku", "Moderate": "średnią: blank ugina się do połowy",
          "Slow": "paraboliczną: ugina się cały blank", "Extra Fast": "bardzo szybką: pracuje sama szczytówka",
          "Moderate Fast": "średnio szybką: pracuje górne dwie trzecie blanku"}


def rod_items(old_rods):
    index = {r["id"]: r for r in json.load(open(ROD_INDEX, encoding="utf-8"))["items"]}
    by_series = {}
    for rid, it in index.items():
        by_series.setdefault(it["series"], []).append(it["length_m"])
    kept, new = [], []
    for rid in sorted(index):
        if not os.path.exists(os.path.join(ROD_DIR, rid, rid + ".glb")):
            continue
        sid = "s_" + rid[len("rod_"):]
        if index[rid].get("existing_in_game") and sid in old_rods:
            kept.append((sid, "factory/" + rid))
            continue
        it, g = index[rid], index[rid]["game"]
        lengths = sorted(by_series[it["series"]])
        pos = ["krótka", "średnia", "długa"][lengths.index(it["length_m"])] if len(lengths) == 3 else None
        metres = f"{it['length_m']:g}".replace(".", ",")
        label = f"{it['brand']} {it['model']} {metres} m · {it.get('category', '')}" + (f" ({pos})" if pos else "")
        desc = json.load(open(os.path.join(ROD_DIR, rid, rid + ".json"), encoding="utf-8"))["catalog"].get("description", "")
        action = ACTION.get(it.get("action_measured") or it.get("action"))
        cw = it.get("casting_weight_g")
        extra = (f" Ciężar wyrzutu {cw[0]:g}–{cw[1]:g} g.".replace(".", ",").rstrip(",") + ".") if cw else ""
        extra = extra.replace("g,.", "g.")
        target = {"MaxLoad": g["MaxLoad"], "Length": g["Length"]}
        pool = [o for o in old_rods.values() if o["Kind"] == g["Kind"]] or list(old_rods.values())
        price, level = nearest(target, pool, lambda a, b: abs(math.log(a["MaxLoad"] / b["MaxLoad"]))
                               + 0.8 * abs(math.log(a["Length"] / b["Length"])))
        new.append((sid, {
            "DisplayName": label, "Kind": g["Kind"], "CastMult": g["CastMult"], "MaxLoad": g["MaxLoad"],
            "ShockAbsorb": g["ShockAbsorb"], "Action": g["Action"],
            "Price": round_price(price * BRAND.get(it["brand"], 1.0)),
            "RequiredLevel": int(min(10, max(1, level + BRAND_LEVEL.get(it["brand"], 0)))),
            "Description": (desc + (f" Wędka ma akcję {action}." if action else "") + extra).strip(),
            "BlankColor": tuple(g["BlankColor"]), "BlankFinish": g["BlankFinish"], "WhipColor": tuple(g["WhipColor"]),
            "FoamGrip": bool(g["FoamGrip"]), "Length": g["Length"], "Model": "factory/" + rid}))
    return kept, new


# ------------------------------------------------------------------------------------------------ models
def copy(src, dst):
    if not DRY:
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        if not os.path.exists(dst) or os.path.getsize(dst) != os.path.getsize(src) or os.path.getmtime(dst) < os.path.getmtime(src):
            shutil.copy2(src, dst)
    return os.path.getsize(src)


def glb_json(path):
    with open(path, "rb") as fh:
        head = fh.read(20)
        n = int.from_bytes(head[12:16], "little")
        return json.loads(fh.read(n))


# the angler's pair (AnglerMotion.FactoryRodId/FactoryReelId): the clips were solved on these very files, so a newer
# build of the same model (rod_catalog V0.6.2, reel stem 1.3) never replaces them here; their shop items show them as
# they are in the game
CLIP_PAIR = {"rod_raiden_270", "reel_r001_hokuto_szczyt_c2500s"}


def copy_unless_clip(src, dst):
    if os.path.basename(dst).rsplit(".", 1)[0] in CLIP_PAIR and os.path.exists(dst):
        return 0
    return copy(src, dst)


def sync_models():
    total, rods, pictures = 0, 0, set()
    for d in sorted(glob.glob(os.path.join(ROD_DIR, "rod_*"))):
        rid = os.path.basename(d)
        glb = os.path.join(d, rid + ".glb")
        if not os.path.exists(glb):
            continue
        rods += 1
        for path in (glb, glb[:-4] + ".json"):
            total += copy_unless_clip(path, os.path.join(MODELS, "factory", os.path.basename(path)))
        for image in glb_json(glb).get("images", []):
            if image.get("uri"):
                pictures.add(os.path.normpath(os.path.join(d, image["uri"])))
    for src in sorted(pictures):
        total += copy(src, os.path.join(MODELS, "textures", os.path.basename(src)))
    reels = reel_models()
    for mid, (glb, js, _) in reels.items():
        for path in (glb, js):
            total += copy_unless_clip(path, os.path.join(MODELS, "factory", os.path.basename(path)))
    print(f"models: {rods} rods, {len(reels)} reels, {len(pictures)} pictures, {total / 1e6:.0f} MB -> {MODELS}")


# ------------------------------------------------------------------------------------------------ main
def main():
    if "--models" in sys.argv:
        sync_models()
    if "--items" not in sys.argv:
        return
    # the rods sold before (the catalogue's existing_in_game series): they keep their numbers and price the new ones
    sold = {"s_" + r["id"][len("rod_"):] for r in json.load(open(ROD_INDEX, encoding="utf-8"))["items"] if r.get("existing_in_game")}
    old_rods = {}
    for p in glob.glob(os.path.join(JSON_DATA, "rods", "s_*.json")):
        rid = os.path.basename(p)[:-5]
        if rid in sold:
            d = json.load(open(p, encoding="utf-8"))
            d["id"] = rid
            old_rods[rid] = d
    old_reels = []
    for p in glob.glob(os.path.join(JSON_DATA, "reels", "*.json")):
        rid = os.path.basename(p)[:-5]
        if rid.startswith("fr_") or rid in KEEP_REELS:
            continue
        d = json.load(open(p, encoding="utf-8"))
        d["id"] = rid
        old_reels.append(d)
    if not old_rods or not old_reels:
        raise SystemExit("run on the items before the factory ones (the old rods and reels price the new)")
    kept, new = rod_items(old_rods)
    for sid, model in kept:
        set_model("rods", sid, model)
    for sid, fields in new:
        write("RodData", "rods", sid, fields)
        print(f"  {sid:30s} {fields['DisplayName'][:58]:58s} load {fields['MaxLoad']:5.1f} {fields['Price']:5d} zł L{fields['RequiredLevel']}")
    print(f"rods: {len(kept)} sold ids on factory models, {len(new)} new")
    reels = reel_items(old_reels)
    for r in reels:
        write("ReelData", "reels", r["id"], {
            "DisplayName": r["DisplayName"], "DragMax": r["DragMax"], "ReelSpeed": r["ReelSpeed"],
            "LineCapacity": r["LineCapacity"], "Price": r["Price"], "RequiredLevel": r["RequiredLevel"],
            "Description": r["Description"], "BodyColor": (0.16, 0.165, 0.18, 1.0), "TrimColor": (0.56, 0.56, 0.6, 1.0),
            "Model": r["model"], "ModelScale": 1.0})
        print(f"  {r['id']:42s} {r['DisplayName'][:58]:58s} drag {r['DragMax']:5.1f} speed {r['ReelSpeed']:4.2f} "
              f"cap {r['LineCapacity']:4.0f} {r['Price']:5d} zł L{r['RequiredLevel']}")
    retired = retire_map(old_reels, reels)
    lines = ["// Generated by tools/unity/factory_gear.py --items: do not edit by hand.",
             "// The retired reels (the Meshy models' items: Project Precision replaces them, the user's decision of",
             "// 2026-12-09) and the factory reel each one becomes in a save (Profile.Upgrade).",
             "using System.Collections.Generic;", "", "public static class RetiredGear", "{",
             f"    public const string StarterReel = \"{STARTER_REEL}\";", "",
             "    public static readonly Dictionary<string, string> Reels = new()", "    {"]
    lines += [f"        [\"{k}\"] = \"{retired[k]}\"," for k in sorted(retired)]
    lines += ["    };", "}", ""]
    cs = os.path.join(ROOT, "unity", "Assets", "Scripts", "Game", "RetiredGear.cs")
    if not DRY:
        with open(cs, "w", encoding="utf-8", newline="\n") as fh:
            fh.write("\n".join(lines))
    print(f"reels: {len(reels)} factory items, {len(retired)} retired ids mapped -> {cs}")


if __name__ == "__main__":
    main()

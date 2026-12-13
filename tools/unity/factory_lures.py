#!/usr/bin/env python3
"""Project Precision lures into the game: the lure factory's models on the shop's lure items.

    python -I tools/unity/factory_lures.py [--models] [--items] [--dry]

The lure factory (tools/equipment_factory cad/lure_series.py) expands each series into one spec per size; every
colourway of a size may name the game's lure item it dresses (spec colourways[].game_item, the generated
data/tackle/baits/l_*.tres of tools/tackle/generate_tackle.py). The game export (efactory/lure_game.py) wrote per size
<id>.glb (hero) + <id>_lod1..3.glb, <id>_game.json (baked parts, levels) and <id>_colourways.json (the pictures folder
of each colourway, null for the colours baked into the GLBs, and the small parts' factors).

--models  copies, for every size that dresses at least one game item, the four GLBs into
          unity/Assets/StreamingAssets/Models/factory (gitignored), the pictures of the colourways the game uses into
          Models/factory/lure_textures/<id>/<key>/, and writes Models/factory/<id>.json (FactoryLure reads it).
--items   writes Model = "factory/<id>" and Colourway = "<key>" into each dressed item (data/tackle/baits/*.tres and its
          JSON in unity/Assets/StreamingAssets/data/tackle/baits); the item's game numbers stay as they are.
"""
import glob, json, os, re, shutil, sys

sys.stdout.reconfigure(encoding="utf-8")
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
LURES = "X:/Gra/equipment-factory-builds/lures"
GAME = os.path.join(LURES, "game")
SPECS = os.path.join(LURES, "specs")
SERIES = os.path.join(ROOT, "tools", "equipment_factory", "specs", "series")
MODELS = os.path.join(ROOT, "unity", "Assets", "StreamingAssets", "Models")
DATA = os.path.join(ROOT, "data", "tackle", "baits")
JSON_DATA = os.path.join(ROOT, "unity", "Assets", "StreamingAssets", "data", "tackle", "baits")
LEVELS = ("", "_lod1", "_lod2", "_lod3")
# Which level each LOD slot of the game shows (FactoryLure.MapOf; the slots are drawn down to 0.06 / 0.02 / 0.006 /
# 0.0008 of the screen's height, ~86 / 29 / 9 / 1 px at 1440p). A level outside the factory's LOD check (colour <= 4 %,
# outline <= 8 %; cad/lure_lodcheck.py, VISUAL_QA v0.8.1) at the sizes its slot is drawn at (LOD1: 80 and 40 px, LOD2
# and LOD3: 40 px, the smallest measured) is replaced by the last finer level that passes, or the hero. The levels no
# slot shows are not copied. Every other size: its own four levels.
LOD_MAP = {
    "lure_spoon_jig_40": (0, 0, 0, 0),      # LOD1 7.3 / 8.2 % colour at 80 / 40 px, LOD2-3 worse: the hero throughout
    "lure_spinner_long_3": (0, 0, 2, 2),    # LOD1 4.1 % at 80 px; LOD2 3.5 % / 7.7 at 40 px; LOD3 7.7 / 10.6
    "lure_spoon_narrow_14": (0, 1, 1, 1),   # LOD1 3.9 / 3.5 %; LOD2 5.4 % and LOD3 6.4 % at 40 px
    "lure_spinnerbait_14": (0, 0, 1, 1),    # LOD1 4.1 % at 80 px but 2.0 / 3.9 at 40; LOD2-3 outline 10-11 %
}
DRY = "--dry" in sys.argv


def load(path):
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def dressed():
    """game item -> (size id, colourway key), from the expanded specs."""
    out = {}
    for path in sorted(glob.glob(os.path.join(SPECS, "*.json"))):
        spec = load(path)
        for cw in spec.get("colourways", []):
            item = cw.get("game_item")
            if item and os.path.exists(os.path.join(DATA, item + ".tres")):
                out[item] = (spec["id"], cw["key"])
    return out


def length_mm(spec_id):
    spec = load(os.path.join(SPECS, spec_id + ".json"))
    series = os.path.join(SERIES, (spec.get("series") or "") + ".json")
    if os.path.exists(series):
        for size in load(series).get("sizes", []):
            if str(size.get("key")) == str(spec.get("size")) and size.get("length"):
                return float(size["length"])
    return 0.0


def copy(src, dst):
    if not DRY:
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        if not os.path.exists(dst) or os.path.getsize(dst) != os.path.getsize(src) or os.path.getmtime(dst) < os.path.getmtime(src):
            shutil.copy2(src, dst)
    return os.path.getsize(src)


def sync_models(items):
    by_size, items_of = {}, {}
    for item, (sid, key) in items.items():
        by_size.setdefault(sid, set()).add(key)
        items_of.setdefault((sid, key), []).append(item)
    total, missing, pictures = 0, [], 0
    for sid, keys in sorted(by_size.items()):
        lod_map = LOD_MAP.get(sid, (0, 1, 2, 3))
        used = sorted(set(lod_map))
        files = [os.path.join(GAME, sid + LEVELS[k] + ".glb") for k in used]
        if not all(os.path.exists(f) for f in files):
            missing.append(sid)
            continue
        for f in files:
            total += copy(f, os.path.join(MODELS, "factory", os.path.basename(f)))
        for k in range(4):
            stale = os.path.join(MODELS, "factory", sid + LEVELS[k] + ".glb")
            if k not in used and os.path.exists(stale) and not DRY:
                os.remove(stale)
                if os.path.exists(stale + ".meta"):
                    os.remove(stale + ".meta")
        game = load(os.path.join(GAME, sid + "_game.json"))
        cws = load(os.path.join(GAME, sid + "_colourways.json"))["colourways"]
        listed = []
        for cw in cws:
            if cw["key"] not in keys and not cw.get("default"):
                continue
            textures = None
            if cw.get("textures"):
                src = os.path.join(GAME, cw["textures"])
                textures = f"factory/lure_textures/{sid}/{cw['key']}"
                for png in sorted(glob.glob(os.path.join(src, "*.png"))):
                    total += copy(png, os.path.join(MODELS, textures, os.path.basename(png)))
                    pictures += 1
            listed.append({"key": cw["key"], "name": cw.get("name", cw["key"]), "textures": textures,
                           "factors": cw.get("factors") or {}, "items": sorted(items_of.get((sid, cw["key"]), []))})
        info = {"id": sid, "length_mm": length_mm(sid), "baked_parts": game.get("baked_parts", []), "lod_map": list(lod_map),
                "levels": [{"file": l["file"], "triangles": l["triangles"]} for l in game.get("levels", [])],
                "colourways": listed}
        if not DRY:
            with open(os.path.join(MODELS, "factory", sid + ".json"), "w", encoding="utf-8", newline="\n") as fh:
                json.dump(info, fh, ensure_ascii=False, indent=1)
    print(f"models: {len(by_size) - len(missing)} lure sizes, {pictures} colourway pictures, {total / 1e6:.0f} MB -> {MODELS}")
    if missing:
        print(f"  without a game export ({len(missing)}): {', '.join(missing)}")
    return set(missing)


def set_fields(item, fields):
    sys.path.insert(0, os.path.join(ROOT, "tools", "unity"))
    import tres_to_json
    path = os.path.join(DATA, item + ".tres")
    text = open(path, encoding="utf-8").read()
    for k, v in fields.items():
        line = f'{k} = "{v}"'
        if re.search(rf'^{k} = ".*"$', text, flags=re.M):
            text = re.sub(rf'^{k} = ".*"$', line, text, flags=re.M)
        else:
            text = text.rstrip("\n") + "\n" + line + "\n"
    if DRY:
        return
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)
    with open(os.path.join(JSON_DATA, item + ".json"), "w", encoding="utf-8") as fh:
        json.dump(tres_to_json.convert(path), fh, ensure_ascii=False, indent=1)


def main():
    items = dressed()
    missing = set()
    if "--models" in sys.argv:
        missing = sync_models(items)
    if "--items" in sys.argv:
        n = 0
        for item, (sid, key) in sorted(items.items()):
            if sid in missing or not os.path.exists(os.path.join(GAME, sid + ".glb")):
                continue
            set_fields(item, {"Model": "factory/" + sid, "Colourway": key})
            n += 1
        undressed = sorted(os.path.basename(p)[:-5] for p in glob.glob(os.path.join(DATA, "l_*.tres"))
                           if os.path.basename(p)[:-5] not in items)
        print(f"items: {n} lures on factory models; without a factory model ({len(undressed)}): {', '.join(undressed)}")


if __name__ == "__main__":
    main()

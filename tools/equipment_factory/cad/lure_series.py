"""Lure series (PROJECT PRECISION, generator 0.7): sizes and colourways of one lure model, expanded deterministically.

A series file (specs/series/<series>.json) names a base spec (one of specs/lure_*.json), its sizes and its
colourways:

    {"series": "wobbler_minnow", "base_spec": "lure_minnow_90_perch", "id": "lure_minnow_{size}",
     "length_key": "body/length", "game": "l_wobbler_minnow_{game_size}_{game_colour}",
     "sizes": [{"key": "50", "length": 50, "weight_g": 4, "label": "50 F", "game_size": "5",
                "set": {"hooks/*/treble": "#12", "hooks/*/ring": "#1"}}, ...],
     "colourways": [{"key": "okon", "base": true}, {"key": "ploc"}, ...]}

Every size is one geometry (its own master, LOD builds and game GLBs) with every colourway: the colourways differ only
in the finish (shaders; baked into their own albedo/ORM on the same atlas by efactory/lure_game.py).

A size scales the base spec: every mm value on the SCALE list is multiplied by s^e (s = the size's length / the base
length; e < 1 for things that do not grow with the lure: wire, eyes, plate thickness), then the size's "set" values
are written (hardware by its own table: trebles, split rings, jig hooks; weights; anything else by path, * = every
list item), weight_g replaced. Texture size: 2048 above 100 mm, else 1024.

A colourway is the base spec's finish (base: true) or a palette entry (specs/series/palettes.json, group by the
spec's finish kind, or the series' "palette") merged over it: keys set to null are dropped, "#rrggbb" strings are
sRGB and become linear colours (Blender's base colour), pitch_rel gives a wobbler's dot pitch as a share of its
length, dot_rel / pitch_rel a spoon's or blade's dots as shares of the plate's width. A colourway's "finish" in the series file overrides the palette's.
game_item: the game's id (data/tackle/baits/<id>.tres) when such an item exists, else null.

    python -I cad/lure_series.py specs/series/<series>.json [--out BUILD/specs] [--list]
    python -I cad/lure_series.py --all [--out DIR]
writes BUILD/specs/<id>.json for every size (the expanded spec with "series", "size", "colourway" (the default) and
"colourways": [{key, name, game_item, finish}]) and prints the ids; cad/lure_build.py, lure_game.sh and
lure_render.sh read the spec from there when specs/<id>.json does not exist.
"""
import copy
import fnmatch
import glob
import json
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROOT = os.path.dirname(os.path.dirname(HERE))
SPECS = os.path.join(HERE, "specs")
SERIES = os.path.join(SPECS, "series")
GAME_BAITS = os.path.join(ROOT, "data", "tackle", "baits")
BUILD = os.environ.get("LURE_BUILD", "X:/Gra/equipment-factory-builds/lures")

# mm values that follow the lure's size: path pattern -> exponent of s
SCALE = {
    # hard bodies
    "body/length": 1, "eye/diameter": 0.8, "eye/dimple": 0,
    "lip/length": 1, "lip/root_width": 1, "lip/width": 1, "lip/insert": 1, "lip/raise": 1, "lip/thickness": 0.7,
    "line_tie/stem": 0.6, "line_tie/s": 1, "line_tie/y": 1, "line_tie/inner_d": 0.5, "line_tie/wire_d": 0.5,
    "hooks/*/eye_inner_d": 0.5, "hooks/*/eye_wire_d": 0.5, "hooks/*/stem": 0.6,
    "joint_gap": 0.7, "link/inner_d": 0.5, "link/wire_d": 0.5,
    "soft_tail/length": 1, "soft_tail/paddle/width": 1, "soft_tail/paddle/height": 1, "soft_tail/paddle/thick": 1,
    "soft_tail/paddle/dy": 1,
    # paint measured in mm
    "finish/length_mm": 1, "finish/girth_mm": 1, "finish/dot_pitch_mm": 1, "finish/scale_mm": 0.6,
    "finish/flake_mm": 0.3, "finish/blade_mm": 1, "finish/plate_mm": 1,
    # soft baits
    "soft_body/length": 1, "soft_body/paddle/width": 1, "soft_body/paddle/height": 1, "soft_body/paddle/thick": 1,
    "soft_body/paddle/dy": 1, "soft_body/tail/width": 1, "soft_body/tail/length": 1, "soft_body/tail/thick_root": 1,
    "soft_body/tail/thick_tip": 1,
    "soft_body/tail/arm_len": 1, "soft_body/tail/arm_r": 0.8, "soft_body/tail/claw_len": 1, "soft_body/tail/claw_w": 1,
    "soft_body/tail/claw_thick": 0.8, "soft_body/tail/leg_len": 1, "soft_body/tail/leg_r": 0.7,
    "soft_body/tail/antenna_len": 1, "soft_body/tail/antenna_r": 0.6,
    "jig_head/collar_r": 0.7, "jig_head/collar_len": 0.7, "jig_head/eye_d": 0.7,
    "bullet/gap": 0.7,
    # spoons, blades, spinners
    "plate/length": 1, "plate/width": 1, "plate/cross_radius": 1, "plate/long_radius": 1, "plate/hole_d": 0.6,
    "plate/hole_front": 0.6, "plate/hole_rear": 0.6,
    "blade/length": 1, "blade/width": 1, "blade/cup_radius": 1, "blade/thickness": 0.5, "blade/hole_d": 0.6,
    "blade/hole_from_front": 0.6,
    "shaft/length": 1, "shaft/wire_d": 0.5, "shaft/front_eye_id": 0.5, "shaft/rear_eye_id": 0.5,
    "clevis/width": 0.5, "clevis/thick": 0.5, "clevis/reach": 0.6, "clevis/span": 0.6,
    "stack/*/d": 1, "stack/*/length": 1,
    "front_stack/*/length": 1, "front_stack/*/eye/d": 0.8,
}
# a soft bait rigged on a weedless offset head (series "rigs": [{"key": "offset", "family": "softbait_offset",
# "sizes": {size key: {"weight_g": g, "set": {...}}}}]): the head's parts by its weight (S, like the offset_head
# series), the hook "auto" (the largest that fits the body: cad/lure_families.py softbait_offset)
OFFSET_RIG_HEAD = {"head": {"shape": "round", "mat": "lead_paint", "eyes": True, "eye_angle": 55, "eye_elev": 20},
                   "hook": {"size": "auto", "mat": "hook_black_nickel"}, "bend_share": 0.9}
OFFSET_RIG_BUDGET_ADD = {"lod2": 250, "lod3": 100}
OFFSET_RIG_ROWS = [  # weight g, hook mass g, keeper length, radius, wire
    (3, 0.3, 3.5, 1.3, 0.4), (5, 0.4, 4.5, 1.6, 0.45), (7, 0.55, 5.0, 1.8, 0.45), (10, 0.7, 5.5, 2.0, 0.5)]
LENGTH_KEYS = ("body/length", "soft_body/length", "plate/length", "blade/length")


def srgb_to_linear(c):
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def colour(v):
    """'#rrggbb' (sRGB) -> linear [r, g, b]; anything else unchanged (recursively)."""
    if isinstance(v, str) and v.startswith("#") and len(v) == 7:
        return [round(srgb_to_linear(int(v[i:i + 2], 16) / 255.0), 4) for i in (1, 3, 5)]
    if isinstance(v, dict):
        return {k: colour(x) for k, x in v.items()}
    if isinstance(v, list):
        # nested too: skirt_colours [["#rrggbb", share], ...]
        return [colour(x) for x in v]
    return v


def paths(o, prefix=""):
    """(path, container, key) of every leaf; list items get their index as the path step."""
    if isinstance(o, dict):
        items = o.items()
    elif isinstance(o, list):
        items = enumerate(o)
    else:
        return
    for k, v in items:
        p = "%s/%s" % (prefix, k) if prefix else str(k)
        if isinstance(v, (dict, list)) and not (isinstance(v, list) and v and all(
                isinstance(x, (int, float)) for x in v)):
            yield from paths(v, p)
        else:
            yield p, o, k


def match(path, pattern):
    return fnmatch.fnmatchcase(path, pattern.replace("*", "[0-9]*")) if "*" in pattern else path == pattern


def scale_spec(spec, s):
    for p, c, k in list(paths(spec)):
        for pat, e in SCALE.items():
            if match(p, pat):
                v = c[k]
                if isinstance(v, bool):
                    break
                if isinstance(v, (int, float)):
                    c[k] = round(v * s ** e, 4)
                elif isinstance(v, list) and all(isinstance(x, (int, float)) for x in v):
                    c[k] = [round(x * s ** e, 4) for x in v]
                break
    # turned spinner bodies: profile = [(radius mm, share of the length)]
    for part in spec.get("stack", []):
        if "profile" in part:
            part["profile"] = [[round(r * s, 4), t] for r, t in part["profile"]]


def set_path(spec, pattern, value):
    hit = 0
    for p, c, k in list(paths(spec)):
        if match(p, pattern):
            c[k] = copy.deepcopy(value)
            hit += 1
    if not hit:
        # a new key on a dict path without wildcards
        parts = pattern.split("/")
        o = spec
        for q in parts[:-1]:
            o = o[int(q)] if isinstance(o, list) else o.setdefault(q, {})
        o[parts[-1]] = copy.deepcopy(value)


def get_path(spec, path):
    o = spec
    for q in path.split("/"):
        o = o[int(q)] if isinstance(o, list) else o[q]
    return o


def merge(base, over):
    out = copy.deepcopy(base)
    for k, v in over.items():
        if v is None:
            out.pop(k, None)
        elif isinstance(v, dict) and isinstance(out.get(k), dict) and k not in ("sticker", "blade_paint"):
            out[k] = merge(out[k], v)
        else:
            out[k] = copy.deepcopy(v)
    return out


def palettes():
    return json.load(open(os.path.join(SERIES, "palettes.json"), encoding="utf-8"))


def finish_for(spec, entry, pal, length_mm, plate_w):
    """The colourway's finish: base finish + palette entry + the series' own overrides, colours linear, relative dot
    sizes resolved."""
    over = {}
    if not entry.get("base"):
        group = entry.get("palette") or pal["groups"][spec["finish"].get("kind", "hard_paint")]
        pe = pal[group].get(entry["key"])
        if pe is None:
            raise KeyError("palette %s has no colourway %s" % (group, entry["key"]))
        over = copy.deepcopy(pe["finish"])
    over = merge(over, entry.get("finish", {}))
    fin = merge(spec["finish"], colour(over))
    # hard paint: the dot pitch as a share of the length (dot_mm is the shader's dot radius per pitch, not mm)
    if "pitch_rel" in fin and fin.get("kind") == "hard_paint":
        fin["dot_pitch_mm"] = round(fin.pop("pitch_rel") * length_mm, 3)
    if spec["finish"].get("kind") == "plate_paint" and plate_w:
        fin.setdefault("plate_mm", [plate_w, spec["plate"]["length"]])
    return fin


def name_of(entry, pal, spec):
    if entry.get("name"):
        return entry["name"]
    if entry.get("base"):
        return spec.get("display", {}).get("colour")
    group = entry.get("palette") or pal["groups"][spec["finish"].get("kind", "hard_paint")]
    return pal[group][entry["key"]]["name"]


def game_colour(entry, pal, spec):
    if "game_colour" in entry:
        return entry["game_colour"]
    if entry.get("base"):
        return entry["key"]
    group = entry.get("palette") or pal["groups"][spec["finish"].get("kind", "hard_paint")]
    return pal[group][entry["key"]].get("game", entry["key"])


def expand(series_path):
    sr = json.load(open(series_path, encoding="utf-8"))
    pal = palettes()
    base = json.load(open(os.path.join(SPECS, sr["base_spec"] + ".json"), encoding="utf-8"))
    # a series without lengths (hardware by table, e.g. offset heads): no scaling
    L0 = get_path(base, sr["length_key"]) if sr.get("length_key") else None
    out = []
    for sz in sr["sizes"]:
        spec = copy.deepcopy(base)
        s = sz["length"] / L0 if L0 else 1.0
        scale_spec(spec, s)
        for pat, v in sz.get("set", {}).items():
            set_path(spec, pat, v)
        if "weight_g" in sz:
            spec["weight_g"] = sz["weight_g"]
        ident = sr["id"].format(size=sz["key"])
        spec["id"] = ident
        spec["series"] = sr["series"]
        spec["size"] = sz["key"]
        spec["display"] = dict(spec.get("display", {}), size_label=sz.get("label", sz["key"]))
        if sr.get("display"):
            spec["display"].update(sr["display"])
        if sz.get("length", 0) > 100:
            spec["textures"] = {"bake": 2048, "game": 2048}
        spec["dimension_status"] = ("series %s, size %s: the base spec %s scaled by %.3f (mm values on "
                                    "cad/lure_series.py SCALE), hardware and weight from the size table (S). " %
                                    (sr["series"], sz["key"], sr["base_spec"], s)) + base.get("dimension_status", "")
        spec["game_item"] = None
        length_mm = spec["finish"].get("length_mm", sz.get("length", 0))
        plate_w = spec.get("plate", {}).get("width")
        if spec["finish"].get("kind") == "metal" and "blade" in spec:
            spec["finish"]["blade_mm"] = [spec["blade"]["width"], spec["blade"]["length"]]
        cws = []
        for e in sr["colourways"]:
            fin = finish_for(spec, e, pal, length_mm, plate_w)
            gi = None
            if sr.get("game") and sz.get("game_size"):  # noqa
                cand = sr["game"].format(game_size=sz["game_size"], game_colour=game_colour(e, pal, spec))
                if os.path.exists(os.path.join(GAME_BAITS, cand + ".tres")):
                    gi = cand
            cws.append({"key": e["key"], "name": name_of(e, pal, spec), "game_item": gi, "finish": fin})
        spec["colourway"] = cws[0]["key"]
        spec["finish"] = cws[0]["finish"]
        spec["game_item"] = cws[0]["game_item"]
        spec["colourways"] = cws
        out.append(spec)
    for rig in sr.get("rigs", []):
        for spec in list(out):
            rs = rig["sizes"].get(spec["size"])
            if rs is None or spec.get("rig"):
                continue
            r = copy.deepcopy(spec)
            for k in rig.get("drop", ("jig_head", "bullet", "hook")):
                r.pop(k, None)
            r["family"] = rig["family"]
            r["rig"] = rig["key"]
            r["id"] = "%s_%s" % (spec["id"], rig["key"])
            w = rs["weight_g"]
            row = min(OFFSET_RIG_ROWS, key=lambda q: abs(q[0] - w))
            r["offset_head"] = merge(OFFSET_RIG_HEAD, {"weight_g": w, "hook": {"hook_mass_g": row[1]},
                                                       "keeper": {"length": row[2], "turns": 2.5, "radius": row[3],
                                                                  "wire_d": row[4]}})
            r["weight_g"] = w
            # the head, its keeper and the offset hook come on top of the soft body's LOD2-3 budgets (v0.7.1 check:
            # the craw rigs 3-6 % over the bait's own)
            r["budgets"] = dict(r.get("budgets", {}))
            for lvl, add in OFFSET_RIG_BUDGET_ADD.items():
                if isinstance(r["budgets"].get(lvl), (int, float)):
                    r["budgets"][lvl] += add
            if "tail" not in r["soft_body"] and "paddle" not in r["soft_body"]:
                r["soft_body"]["tail"] = {"kind": "none"}
            for pat, v in rig.get("set", {}).items():
                set_path(r, pat, v)
            for pat, v in rs.get("set", {}).items():
                set_path(r, pat, v)
            r["display"] = dict(r["display"], size_label="%s · %s %g g" % (spec["display"]["size_label"],
                                                                           rig.get("label", rig["key"]), w))
            r["mass_note"] = "the WeightG here is the offset head's; the soft body adds its own mass"
            r["dimension_status"] = ("rig %s: the soft body of %s on a weedless offset head of %g g (head, keeper "
                                     "and hook class S by cad/lure_series.py OFFSET_RIG_ROWS, hook size chosen to fit "
                                     "the body). " % (rig["key"], spec["id"], w)) + spec["dimension_status"]
            for c in r["colourways"]:
                c["game_item"] = None
            r["game_item"] = None
            out.append(r)
    return sr, out


def main():
    a = sys.argv[1:]
    dest = os.path.join(BUILD, "specs")
    if "--out" in a:
        dest = a[a.index("--out") + 1]
        del a[a.index("--out"):a.index("--out") + 2]
    files = sorted(glob.glob(os.path.join(SERIES, "*.json"))) if "--all" in a else [x for x in a if x.endswith(".json")]
    files = [f for f in files if os.path.basename(f) != "palettes.json"]
    os.makedirs(dest, exist_ok=True)
    for f in files:
        sr, specs = expand(f)
        for sp in specs:
            if "--list" not in a:
                json.dump(sp, open(os.path.join(dest, sp["id"] + ".json"), "w", encoding="utf-8"), indent=1,
                          ensure_ascii=False)
            games = sum(1 for c in sp["colourways"] if c["game_item"])
            print("%s %s %d colourways (%d game items)" % (sr["series"], sp["id"], len(sp["colourways"]), games))


if __name__ == "__main__":
    main()

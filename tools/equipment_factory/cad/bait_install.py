"""Copies the bait factory's game models into the game: assets/models/baits/<game bait id>.glb (+ .json meta).

CI's convert step (tools/unity/convert_glb.py assets/models -> StreamingAssets/Models) carries them to Unity, where
FloatRig loads "baits/<bait id>" through ModelLibrary and falls back to its built shapes without one.

    python -I tools/equipment_factory/cad/bait_install.py BUILD_DIR [--dry]

BUILD_DIR holds one folder per bait spec (bait_build --export). One model per game bait id: INSTALL below.
"""
import argparse
import json
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
DEST = os.path.join(REPO, "assets", "models", "baits")

# game bait id -> the spec whose export stands for it
INSTALL = {
    "worm": "bait_dendrobena_head_twice",
    "rosowka": "bait_rosowka_threaded",
    "maggot": "bait_maggots_3",
    "ochotka": "bait_ochotka",
    "corn": "bait_corn_2",
    "groch": "bait_groch",
    "konopie": "bait_konopie",
    "kasza": "bait_kasza_3",
    "bread": "bait_bread_flake",
    "ciasto": "bait_ciasto",
    "boilie": "bait_boilie_hair",
    "kulka_czosnkowa": "bait_kulka_czosnkowa",
    "kulka_plywajaca": "bait_kulka_plywajaca",
    "pedrak": "bait_pedrak",
    "jetka": "bait_jetka",
    "chrabaszcz": "bait_chrabaszcz",
    "insect": "bait_konik",
    "livebait": "bait_livebait_ukleja",
    "martwa_rybka": "bait_martwa_rybka",
}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("build")
    ap.add_argument("--dry", action="store_true")
    a = ap.parse_args()
    os.makedirs(DEST, exist_ok=True)
    total = 0
    missing = []
    for game_id, spec_id in INSTALL.items():
        src = os.path.join(a.build, spec_id, spec_id + ".glb")
        meta = os.path.join(a.build, spec_id, spec_id + ".json")
        if not (os.path.exists(src) and os.path.exists(meta)):
            missing.append(spec_id)
            continue
        m = json.load(open(meta, encoding="utf-8"))
        m["installed_as"] = game_id
        size = os.path.getsize(src)
        total += size
        print("%-16s <- %-28s %6.2f MB  %s, bait %d tris" % (game_id, spec_id, size / 1e6, m.get("hook_label"),
                                                           m.get("triangles_bait", 0)))
        if not a.dry:
            shutil.copyfile(src, os.path.join(DEST, game_id + ".glb"))
            with open(os.path.join(DEST, game_id + ".json"), "w", encoding="utf-8") as f:
                json.dump(m, f, indent=1, ensure_ascii=False)
    print("%d models, %.1f MB%s" % (len(INSTALL) - len(missing), total / 1e6,
                                     ("; missing: " + ", ".join(missing)) if missing else ""))
    return 1 if missing else 0


if __name__ == "__main__":
    sys.exit(main())

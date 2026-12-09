# Rejestr assetów fabryki

| id | Rodzaj | Generator | Wersja | Spec | Stan | Master (tr.) | Hero (tr.) | Wyjście (poza repo) | W grze |
|---|---|---|---|---|---|---|---|---|---|
| reel_spin_3000_bench | kołowrotek, przedni hamulec, 3000, 5,2:1 | reel_spinning | 0.1.0 | `tools/equipment_factory/specs/reel_spin_3000_bench.json` | prototyp: geometria i rendery, brak bake'a i LOD1–3 | 909 250 | 179 993 | `X:\Gra\equipment-factory-builds\reel_spin_3000_bench\` | nie |
| reel_spin_3000_bench (V0.2) | kołowrotek, przedni hamulec, 3000, 5,2:1 | reel_front_cad | 0.2.0 | `tools/equipment_factory/specs/reel_spin_3000_v02.json` | geometria B-rep + clay; niezaakceptowana; bez materiałów, LOD i eksportu do gry | ~0,6 mln (teselacja clay) | — | `X:\Gra\equipment-factory-builds\v02\` | nie |
| rod_spin_270_bench | wędka spinningowa 270 cm, 10–30 g, Fast, 2 sekcje | rod (brak) | — | — | tylko specyfikacja | — | — | — | nie |

Marki i modele są wymyślone (KAMINARI RAIDEN), wszystkie wymiary to (S)/(P). Wyjścia buildów nie są w repozytorium: odtwarza je `build.py` ze specu.

## Przynęty spinningowe (generator lure_factory 0.1.0)

| id | Rodzaj | Spec | Stan | Master (tr.) | Wyjście (poza repo) | W grze |
|---|---|---|---|---|---|---|
| lure_minnow_90_perch | wobler minnow 90 mm, okoń | `tools/equipment_factory/specs/lure_minnow_90_perch.json` | benchmark: geometria, rendery clay i materiałowe; niezaakceptowany; bez wypalonych tekstur i LOD | 266 402 | `X:\Gra\equipment-factory-builds\lures\` | nie |
| lure_spoon_classic_18_perch | wahadłówka classic 18 g, okoń | `tools/equipment_factory/specs/lure_spoon_classic_18_perch.json` | benchmark: geometria, rendery clay i materiałowe; niezaakceptowany; bez wypalonych tekstur i LOD | 204 272 | `X:\Gra\equipment-factory-builds\lures\` | nie |
| lure_spinner_round_3_silver | obrotówka round nr 3, srebrna | `tools/equipment_factory/specs/lure_spinner_round_3_silver.json` | benchmark: geometria, rendery clay i materiałowe; niezaakceptowany; bez wypalonych tekstur i LOD | 205 328 | `X:\Gra\equipment-factory-builds\lures\` | nie |
| lure_ripper_100_pearl | ripper 10 cm na główce 15 g, perłowy | `tools/equipment_factory/specs/lure_ripper_100_pearl.json` | benchmark: geometria, rendery clay i materiałowe; niezaakceptowany; bez wypalonych tekstur i LOD | 105 964 | `X:\Gra\equipment-factory-builds\lures\` | nie |
| lure_swimbait_160_trout | swimbait łamany 160 mm, pstrąg | `tools/equipment_factory/specs/lure_swimbait_160_trout.json` | benchmark: geometria, rendery clay i materiałowe; niezaakceptowany; bez wypalonych tekstur i LOD | 343 382 | `X:\Gra\equipment-factory-builds\lures\` | nie |
| lure_popper_60_white_red | popper 60 mm, biały z czerwoną głową | `tools/equipment_factory/specs/lure_popper_60_white_red.json` | benchmark: geometria, rendery clay i materiałowe; niezaakceptowany; bez wypalonych tekstur i LOD | 213 350 | `X:\Gra\equipment-factory-builds\lures\` | nie |
| lure_hardware_sheet | arkusz kontrolny osprzętu (kotwice, kółka, agrafka, hak jigowy) | `tools/equipment_factory/specs/lure_hardware_sheet.json` | benchmark: geometria, rendery clay i materiałowe; niezaakceptowany; bez wypalonych tekstur i LOD | 223 756 | `X:\Gra\equipment-factory-builds\lures\` | nie |

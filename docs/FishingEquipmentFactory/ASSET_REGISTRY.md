# Rejestr assetów fabryki

| id | Rodzaj | Generator | Wersja | Spec | Stan | Master (tr.) | Hero (tr.) | Wyjście (poza repo) | W grze |
|---|---|---|---|---|---|---|---|---|---|
| reel_spin_3000_bench | kołowrotek, przedni hamulec, 3000, 5,2:1 | reel_spinning | 0.1.0 | `tools/equipment_factory/specs/reel_spin_3000_bench.json` | prototyp: geometria i rendery, brak bake'a i LOD1–3 | 909 250 | 179 993 | `X:\Gra\equipment-factory-builds\reel_spin_3000_bench\` | nie |
| reel_spin_3000_bench (V0.2) | kołowrotek, przedni hamulec, 3000, 5,2:1 | reel_front_cad | 0.2.0 | `tools/equipment_factory/specs/reel_spin_3000_v02.json` | geometria B-rep + clay; niezaakceptowana; bez materiałów, LOD i eksportu do gry | ~0,6 mln (teselacja clay) | — | `X:\Gra\equipment-factory-builds\v02\` | nie |
| rod_spin_270_bench | wędka spinningowa 270 cm, 10–30 g, Fast, 2 sekcje | rod (brak) | — | — | tylko specyfikacja | — | — | — | nie |

Marki i modele są wymyślone (KAMINARI RAIDEN), wszystkie wymiary to (S)/(P). Wyjścia buildów nie są w repozytorium: odtwarza je `build.py` ze specu.

## Przynęty spinningowe (generator lure_factory 0.5.0)

Stan wszystkich: benchmark v0.5, niezaakceptowany. Master z renderami Cycles, GLB do gry hero + LOD1–3 z wypalonymi teksturami. Wyjście poza repo: `X:\Gra\equipment-factory-builds\lures\` (master), `...\lures\game\` (gra). W grze: nie.

| id | Rodzaj | Spec | Master (tr.) | Hero / LOD1 / LOD2 / LOD3 (tr.) | Tekstury |
|---|---|---|---|---|---|
| lure_minnow_90_perch | wobler minnow 90 mm, okoń | `tools/equipment_factory/specs/lure_minnow_90_perch.json` | 268 162 | 59 986 / 11 995 / 4 511 / 2 417 | 1024 |
| lure_spoon_classic_18_perch | wahadłówka classic 18 g, okoń | `tools/equipment_factory/specs/lure_spoon_classic_18_perch.json` | 204 272 | 29 994 / 6 000 / 1 792 / 984 | 1024 |
| lure_spinner_round_3_silver | obrotówka round nr 3, srebrna | `tools/equipment_factory/specs/lure_spinner_round_3_silver.json` | 205 328 | 39 994 / 7 993 / 2 432 / 1 372 | 1024 |
| lure_ripper_100_pearl | ripper 10 cm na główce 15 g, perłowy | `tools/equipment_factory/specs/lure_ripper_100_pearl.json` | 105 964 | 39 993 / 7 996 / 2 022 / 908 | 1024 |
| lure_swimbait_160_trout | swimbait łamany 160 mm, pstrąg | `tools/equipment_factory/specs/lure_swimbait_160_trout.json` | 396 806 | 79 987 / 16 079 / 6 044 / 3 024 | 2048 |
| lure_popper_60_white_red | popper 60 mm, biały z czerwoną głową | `tools/equipment_factory/specs/lure_popper_60_white_red.json` | 214 230 | 39 993 / 8 011 / 4 017 / 2 228 | 1024 |
| lure_spoon_classic_18_holo | wahadłówka classic 18 g, srebrna z naklejką holo | `tools/equipment_factory/specs/lure_spoon_classic_18_holo.json` | 204 272 | 29 994 / 6 000 / 1 792 / 984 | 1024 |
| lure_leader_steel_20_12kg | przypon stalowy 20 cm 12 kg z krętlikiem łożyskowym i agrafką | `tools/equipment_factory/specs/lure_leader_steel_20_12kg.json` | 77 040 | — (tylko rendery) | — |
| lure_hardware_sheet | arkusz kontrolny osprzętu (kotwice, kółka, agrafka z krętlikiem, krętliki łożyskowe, hak jigowy) | `tools/equipment_factory/specs/lure_hardware_sheet.json` | 276 372 | — (tylko rendery) | — |

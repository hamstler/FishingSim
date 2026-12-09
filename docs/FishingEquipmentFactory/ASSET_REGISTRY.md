# Rejestr assetów fabryki

| id | Rodzaj | Generator | Wersja | Spec | Stan | Master (tr.) | Hero (tr.) | Wyjście (poza repo) | W grze |
|---|---|---|---|---|---|---|---|---|---|
| reel_spin_3000_bench | kołowrotek, przedni hamulec, 3000, 5,2:1 | reel_spinning | 0.1.0 | `tools/equipment_factory/specs/reel_spin_3000_bench.json` | prototyp: geometria i rendery, brak bake'a i LOD1–3 | 909 250 | 179 993 | `X:\Gra\equipment-factory-builds\reel_spin_3000_bench\` | nie |
| reel_spin_3000_bench (V0.2) | kołowrotek, przedni hamulec, 3000, 5,2:1 | reel_front_cad | 0.2.0 | `tools/equipment_factory/specs/reel_spin_3000_v02.json` | geometria B-rep + clay; niezaakceptowana; bez materiałów, LOD i eksportu do gry | ~0,6 mln (teselacja clay) | — | `X:\Gra\equipment-factory-builds\v02\` | nie |
| rod_spin_270_bench | wędka spinningowa 270 cm, 10–30 g, Fast, 2 sekcje | rod (brak) | — | — | tylko specyfikacja | — | — | — | nie |

Marki i modele są wymyślone (KAMINARI RAIDEN), wszystkie wymiary to (S)/(P). Wyjścia buildów nie są w repozytorium: odtwarza je `build.py` ze specu.

## Przynęty spinningowe (generator lure_factory 0.6.0)

Stan wszystkich: benchmark v0.6, niezaakceptowany. Master z renderami Cycles, GLB do gry hero + LOD1–3 z wypalonymi teksturami. Wyjście poza repo: `X:\Gra\equipment-factory-builds\lures\` (master), `...\lures\game\` (gra). W grze: nie.

| id | Rodzaj | Spec | Master (tr.) | Hero / LOD1 / LOD2 / LOD3 (tr.) | Tekstury |
|---|---|---|---|---|---|
| lure_minnow_90_perch | wobler minnow 90 mm, okoń | `tools/equipment_factory/specs/lure_minnow_90_perch.json` | 268 162 | 59 986 / 11 995 / 4 511 / 2 417 | 1024 |
| lure_spoon_classic_18_perch | wahadłówka classic 18 g, okoń | `tools/equipment_factory/specs/lure_spoon_classic_18_perch.json` | 204 272 | 29 994 / 6 000 / 1 792 / 984 | 1024 |
| lure_spinner_round_3_silver | obrotówka round nr 3, srebrna | `tools/equipment_factory/specs/lure_spinner_round_3_silver.json` | 205 328 | 39 994 / 7 993 / 2 432 / 1 372 | 1024 |
| lure_ripper_100_pearl | ripper 10 cm na główce 15 g, perłowy | `tools/equipment_factory/specs/lure_ripper_100_pearl.json` | 105 964 | 39 993 / 7 996 / 2 022 / 908 | 1024 |
| lure_swimbait_160_trout | swimbait łamany 160 mm, pstrąg | `tools/equipment_factory/specs/lure_swimbait_160_trout.json` | 396 806 | 79 987 / 16 079 / 6 044 / 3 024 | 2048 |
| lure_popper_60_white_red | popper 60 mm, biały z czerwoną głową | `tools/equipment_factory/specs/lure_popper_60_white_red.json` | 214 230 | 39 993 / 8 011 / 4 017 / 2 228 | 1024 |
| lure_spoon_classic_18_holo | wahadłówka classic 18 g, srebrna z naklejką holo | `tools/equipment_factory/specs/lure_spoon_classic_18_holo.json` | 204 272 | 29 994 / 6 000 / 1 792 / 984 | 1024 |
| lure_crank_70_firetiger | wobler crank 70 mm, firetiger | `tools/equipment_factory/specs/lure_crank_70_firetiger.json` | 258 754 | 59 994 / 11 994 / 4 511 / 2 415 | 1024 |
| lure_jerk_100_perch | wobler jerk 100 mm, okoń | `tools/equipment_factory/specs/lure_jerk_100_perch.json` | 233 708 | 59 987 / 11 996 / 4 509 / 2 416 | 1024 |
| lure_vib_70_silver | wobler vib 70 mm, srebrny | `tools/equipment_factory/specs/lure_vib_70_silver.json` | 217 832 | 39 990 / 8 014 / 4 018 / 2 226 | 1024 |
| lure_pencil_90_roach | wobler pencil 90 mm, płoć | `tools/equipment_factory/specs/lure_pencil_90_roach.json` | 218 908 | 39 993 / 8 016 / 4 018 / 2 228 | 1024 |
| lure_shad_80_trout | wobler shad 80 mm, pstrąg | `tools/equipment_factory/specs/lure_shad_80_trout.json` | 265 964 | 59 990 / 11 997 / 4 513 / 2 416 | 1024 |
| lure_twister_60_yellow | twister 60 mm na główce jigowej, żółty | `tools/equipment_factory/specs/lure_twister_60_yellow.json` | 112 428 | 39 992 / 7 996 / 1 718 / 970 | 1024 |
| lure_worm_80_red | worm 80 mm na główce jigowej, czerwony | `tools/equipment_factory/specs/lure_worm_80_red.json` | 102 852 | 39 994 / 7 996 / 1 784 / 836 | 1024 |
| lure_stick_100_motor_oil | stick 100 mm na zestawie Texas (ołów 5 g, hak offsetowy 2/0), motor oil | `tools/equipment_factory/specs/lure_stick_100_motor_oil.json` | 275 520 | 39 996 / 7 998 / 1 880 / 928 | 1024 |
| lure_leader_steel_20_12kg | przypon stalowy 20 cm 12 kg z krętlikiem łożyskowym i agrafką | `tools/equipment_factory/specs/lure_leader_steel_20_12kg.json` | 77 040 | — (tylko rendery) | — |
| lure_hardware_sheet | arkusz kontrolny osprzętu (kotwice, kółka, agrafka z krętlikiem, krętliki łożyskowe, hak jigowy) | `tools/equipment_factory/specs/lure_hardware_sheet.json` | 276 372 | — (tylko rendery) | — |

## Przynęty spinningowe: serie 0.7.0 (generator lure_factory 0.7.0)

Stan: niezaakceptowane. 20 serii, 92 geometrie: 74 rozmiary i 18 gum na główce offsetowej (id z końcówką `_offset`). Specy rozmiarów rozwija `cad/lure_series.py` ze `specs/series/<seria>.json` do `X:/Gra/equipment-factory-builds/lures/specs/`. GLB gry (hero + LOD1–3) i tekstury kolorystyk leżą w `X:/Gra/equipment-factory-builds/lures/game/` (`<id>_textures/<kolorystyka>/`, manifest `<id>_colourways.json`). Kolumna „Kolorystyki (gra)” podaje liczbę kolorystyk, a w nawiasie te, które mają przedmiot w grze.

Masa zbudowana (S) to suma części ze specu. Woblery są puste, więc ich masy builder nie liczy. Żaba liczy hak i nogi, a powłoka i obciążenie są tylko zapisane. Kolumna „Uwagi” to automatyczna kontrola budżetu trójkątów: poziom ponad budżet o więcej niż 3 %.

| Seria | id rozmiaru | Masa zbud. / gra (g) | Master (tr.) | Hero / LOD1 / LOD2 / LOD3 (tr.) | Kolorystyki (gra) | Uwagi |
|---|---|---|---|---|---|---|
| bladebait | lure_bladebait_10 | 9.83 / 10 | 344 668 | 39 994 / 8 000 / 2 800 / 1 592 | 10 (0) | LOD2 +12 % LOD3 +14 % |
| bladebait | lure_bladebait_14 | 13.90 / 14 | 344 472 | 39 996 / 8 000 / 2 800 / 1 592 | 10 (0) | LOD2 +12 % LOD3 +14 % |
| bladebait | lure_bladebait_21 | 20.78 / 21 | 346 746 | 39 994 / 8 000 / 2 800 / 1 592 | 10 (0) | LOD2 +12 % LOD3 +14 % |
| bladebait | lure_bladebait_7 | 6.75 / 7 | 341 618 | 39 994 / 8 000 / 2 800 / 1 592 | 10 (0) | LOD2 +12 % LOD3 +14 % |
| frog | lure_frog_5 | 1.20 / 10 | 90 112 | 39 990 / 7 992 / 3 044 / 2 312 | 8 (0) | LOD2 +22 % LOD3 +93 % |
| frog | lure_frog_6 | 1.69 / 14 | 92 872 | 39 990 / 7 990 / 3 156 / 2 340 | 8 (3) | LOD2 +26 % LOD3 +95 % |
| frog | lure_frog_7 | 2.37 / 18 | 96 040 | 39 992 / 7 992 / 3 320 / 2 432 | 8 (0) | LOD2 +33 % LOD3 +103 % |
| offset_head | lure_offset_head_10 | 9.96 / 10 | 37 148 | 15 996 / 3 996 / 1 116 / 820 | 10 (0) |  |
| offset_head | lure_offset_head_3 | 3.04 / 3 | 35 948 | 15 994 / 3 998 / 1 092 / 796 | 10 (0) |  |
| offset_head | lure_offset_head_5 | 5.02 / 5 | 36 504 | 15 996 / 3 996 / 1 108 / 812 | 10 (0) |  |
| offset_head | lure_offset_head_7 | 6.97 / 7 | 36 984 | 15 994 / 3 996 / 1 116 / 820 | 10 (0) |  |
| softbait_craw | lure_craw_10 | 23.44 / 14 | 124 660 | 39 990 / 8 040 / 2 162 / 1 066 | 10 (0) | LOD2 +8 % LOD3 +18 % |
| softbait_craw | lure_craw_10_offset | 19.79 / 10 | 119 536 | 39 982 / 8 035 / 2 306 / 1 210 | 10 (0) | LOD2 +15 % LOD3 +34 % |
| softbait_craw | lure_craw_5 | 6.08 / 5 | 124 376 | 39 989 / 8 043 / 2 008 / 1 006 | 10 (0) | LOD3 +12 % |
| softbait_craw | lure_craw_5_offset | 4.05 / 3 | 118 612 | 39 983 / 8 039 / 2 010 / 1 126 | 10 (0) | LOD3 +25 % |
| softbait_craw | lure_craw_6 | 10.00 / 8 | 124 380 | 39 990 / 8 043 / 2 008 / 1 004 | 10 (2) | LOD3 +12 % |
| softbait_craw | lure_craw_6_offset | 7.01 / 5 | 118 840 | 39 986 / 8 036 / 2 002 / 1 132 | 10 (0) | LOD3 +26 % |
| softbait_craw | lure_craw_8 | 14.70 / 10 | 124 376 | 39 990 / 8 043 / 2 006 / 1 036 | 10 (0) | LOD3 +15 % |
| softbait_craw | lure_craw_8_offset | 11.85 / 7 | 119 088 | 39 978 / 8 032 / 2 130 / 1 172 | 10 (0) | LOD2 +6 % LOD3 +30 % |
| softbait_ripper | lure_ripper_10 | 23.35 / 15 | 105 964 | 39 993 / 7 996 / 2 022 / 908 | 10 (5) |  |
| softbait_ripper | lure_ripper_10_offset | 15.89 / 7 | 100 616 | 39 995 / 7 999 / 2 158 / 1 044 | 10 (0) | LOD2 +8 % LOD3 +16 % |
| softbait_ripper | lure_ripper_14 | 48.27 / 25 | 106 188 | 39 998 / 7 997 / 2 422 / 1 012 | 10 (1) | LOD2 +21 % LOD3 +12 % |
| softbait_ripper | lure_ripper_14_offset | 33.98 / 10 | 100 532 | 39 992 / 7 997 / 2 550 / 1 140 | 10 (0) | LOD2 +27 % LOD3 +27 % |
| softbait_ripper | lure_ripper_5 | 6.04 / 5 | 105 680 | 39 999 / 7 997 / 1 518 / 796 | 10 (5) |  |
| softbait_ripper | lure_ripper_5_offset | 3.92 / 3 | 99 888 | 39 993 / 7 998 / 1 638 / 916 | 10 (0) |  |
| softbait_ripper | lure_ripper_7 | 12.82 / 10 | 105 680 | 39 999 / 7 997 / 1 714 / 844 | 10 (5) |  |
| softbait_ripper | lure_ripper_7_offset | 7.87 / 5 | 100 196 | 39 992 / 7 994 / 1 842 / 972 | 10 (0) | LOD3 +8 % |
| softbait_stick | lure_stick_10 | 14.48 / 5 | 275 520 | 39 996 / 7 998 / 1 880 / 928 | 8 (3) |  |
| softbait_stick | lure_stick_10_offset | 13.82 / 5 | 97 788 | 39 994 / 7 996 / 2 200 / 1 036 | 8 (0) | LOD2 +10 % LOD3 +4 % |
| softbait_stick | lure_stick_13 | 26.96 / 7 | 276 168 | 39 998 / 7 998 / 2 232 / 1 024 | 8 (3) | LOD2 +12 % |
| softbait_stick | lure_stick_13_offset | 26.22 / 7 | 97 980 | 39 994 / 7 996 / 2 544 / 1 124 | 8 (0) | LOD2 +27 % LOD3 +12 % |
| softbait_stick | lure_stick_7 | 7.86 / 3.5 | 274 880 | 39 996 / 7 998 / 1 592 / 856 | 8 (0) |  |
| softbait_stick | lure_stick_7_offset | 6.72 / 3 | 96 640 | 39 996 / 7 996 / 1 896 / 948 | 8 (0) |  |
| softbait_twister | lure_twister_10 | 20.86 / 14 | 112 708 | 39 994 / 7 997 / 1 970 / 1 002 | 10 (0) |  |
| softbait_twister | lure_twister_10_offset | 14.11 / 7 | 107 276 | 39 994 / 7 996 / 2 106 / 1 138 | 10 (0) | LOD2 +5 % LOD3 +14 % |
| softbait_twister | lure_twister_4 | 3.43 / 3 | 112 456 | 39 994 / 7 995 / 1 606 / 970 | 10 (4) |  |
| softbait_twister | lure_twister_6 | 8.40 / 7 | 112 428 | 39 992 / 7 996 / 1 718 / 970 | 10 (4) |  |
| softbait_twister | lure_twister_6_offset | 4.39 / 3 | 106 688 | 39 996 / 7 994 / 1 838 / 1 090 | 10 (0) | LOD3 +9 % |
| softbait_twister | lure_twister_8 | 13.44 / 10 | 112 424 | 39 992 / 7 995 / 1 830 / 986 | 10 (0) |  |
| softbait_twister | lure_twister_8_offset | 8.58 / 5 | 106 912 | 39 996 / 7 995 / 1 958 / 1 114 | 10 (0) | LOD3 +11 % |
| softbait_worm | lure_worm_10 | 10.50 / 7 | 102 848 | 39 994 / 7 996 / 2 008 / 884 | 8 (0) |  |
| softbait_worm | lure_worm_10_offset | 10.40 / 7 | 97 644 | 39 994 / 7 994 / 2 144 / 1 020 | 8 (0) | LOD2 +7 % LOD3 +13 % |
| softbait_worm | lure_worm_12 | 16.03 / 10 | 103 132 | 39 996 / 7 996 / 2 204 / 932 | 8 (0) | LOD2 +10 % LOD3 +4 % |
| softbait_worm | lure_worm_12_offset | 16.11 / 10 | 97 924 | 39 996 / 7 996 / 2 348 / 1 076 | 8 (0) | LOD2 +17 % LOD3 +20 % |
| softbait_worm | lure_worm_6 | 4.21 / 3.5 | 102 848 | 39 994 / 7 996 / 1 560 / 788 | 8 (0) |  |
| softbait_worm | lure_worm_6_offset | 3.62 / 3 | 96 944 | 39 996 / 7 996 / 1 680 / 908 | 8 (0) |  |
| softbait_worm | lure_worm_8 | 6.75 / 5 | 102 852 | 39 994 / 7 996 / 1 784 / 836 | 8 (2) |  |
| softbait_worm | lure_worm_8_offset | 6.69 / 5 | 97 256 | 39 996 / 7 996 / 1 912 / 964 | 8 (0) | LOD3 +7 % |
| spinner_round | lure_spinner_round_1 | 2.60 / 3 | 191 122 | 39 992 / 7 997 / 2 416 / 1 372 | 10 (6) |  |
| spinner_round | lure_spinner_round_2 | 4.57 / 5 | 200 446 | 39 992 / 7 996 / 2 416 / 1 372 | 10 (6) |  |
| spinner_round | lure_spinner_round_3 | 7.35 / 8 | 205 328 | 39 994 / 7 993 / 2 432 / 1 372 | 10 (6) |  |
| spinner_round | lure_spinner_round_4 | 12.16 / 12 | 207 622 | 39 994 / 7 994 / 2 448 / 1 372 | 10 (0) |  |
| spinnerbait | lure_spinnerbait_10 | 10.13 / 10 | 401 936 | 59 989 / 11 993 / 4 498 / 2 402 | 10 (0) |  |
| spinnerbait | lure_spinnerbait_14 | 14.35 / 14 | 438 002 | 59 988 / 11 994 / 4 498 / 2 406 | 10 (2) |  |
| spinnerbait | lure_spinnerbait_21 | 21.88 / 21 | 398 026 | 59 990 / 11 992 / 4 498 / 2 406 | 10 (0) |  |
| spinnerbait | lure_spinnerbait_7 | 7.03 / 7 | 385 992 | 59 988 / 11 990 / 4 498 / 2 402 | 10 (0) |  |
| spoon_classic | lure_spoon_classic_10 | 9.33 / 10 | 195 546 | 29 996 / 6 000 / 1 792 / 984 | 10 (5) |  |
| spoon_classic | lure_spoon_classic_18 | 17.12 / 18 | 204 272 | 29 994 / 6 000 / 1 792 / 984 | 10 (5) |  |
| spoon_classic | lure_spoon_classic_25 | 24.06 / 25 | 192 750 | 29 996 / 6 000 / 1 816 / 984 | 10 (5) |  |
| spoon_classic | lure_spoon_classic_35 | 33.73 / 35 | 198 054 | 29 996 / 6 000 / 1 816 / 1 008 | 10 (0) |  |
| tailspinner | lure_tailspinner_10 | 10.01 / 10 | 269 112 | 39 990 / 8 017 / 2 524 / 1 482 | 10 (3) | LOD3 +6 % |
| tailspinner | lure_tailspinner_14 | 14.18 / 14 | 279 908 | 39 994 / 8 019 / 2 525 / 1 484 | 10 (0) | LOD3 +6 % |
| tailspinner | lure_tailspinner_20 | 20.22 / 20 | 278 010 | 39 990 / 8 020 / 2 525 / 1 482 | 10 (3) | LOD3 +6 % |
| tailspinner | lure_tailspinner_7 | 6.90 / 7 | 261 538 | 39 990 / 8 017 / 2 522 / 1 480 | 10 (0) | LOD3 +6 % |
| wobbler_crank | lure_crank_50 | 0.72 / 8 | 254 524 | 59 987 / 11 995 / 4 510 / 2 418 | 10 (4) |  |
| wobbler_crank | lure_crank_70 | 1.54 / 14 | 258 754 | 59 994 / 11 994 / 4 511 / 2 415 | 10 (4) |  |
| wobbler_crank | lure_crank_90 | 2.71 / 22 | 259 608 | 59 985 / 11 994 / 4 512 / 2 417 | 10 (0) |  |
| wobbler_jerk | lure_jerk_100 | 1.53 / 22 | 233 708 | 59 987 / 11 996 / 4 509 / 2 416 | 10 (3) |  |
| wobbler_jerk | lure_jerk_120 | 2.38 / 35 | 234 688 | 59 990 / 11 995 / 4 512 / 2 417 | 10 (0) |  |
| wobbler_jerk | lure_jerk_80 | 0.99 / 14 | 234 128 | 59 992 / 11 998 / 4 509 / 2 417 | 10 (0) |  |
| wobbler_minnow | lure_minnow_110 | 1.84 / 16 | 269 662 | 59 992 / 11 994 / 4 510 / 2 418 | 10 (1) |  |
| wobbler_minnow | lure_minnow_50 | 0.37 / 4 | 264 498 | 59 990 / 11 993 / 4 512 / 2 417 | 10 (5) |  |
| wobbler_minnow | lure_minnow_70 | 0.61 / 7 | 266 432 | 59 990 / 11 997 / 4 512 / 2 416 | 10 (5) |  |
| wobbler_minnow | lure_minnow_90 | 1.14 / 11 | 268 162 | 59 986 / 11 995 / 4 511 / 2 417 | 10 (5) |  |
| wobbler_pencil | lure_pencil_110 | 1.52 / 18 | 218 460 | 39 989 / 8 018 / 4 018 / 2 230 | 10 (0) |  |
| wobbler_pencil | lure_pencil_130 | 2.16 / 28 | 219 496 | 39 990 / 8 019 / 4 019 / 2 229 | 10 (0) |  |
| wobbler_pencil | lure_pencil_70 | 0.65 / 7 | 218 404 | 39 991 / 8 013 / 4 017 / 2 228 | 10 (0) |  |
| wobbler_pencil | lure_pencil_90 | 0.95 / 11 | 218 908 | 39 993 / 8 016 / 4 018 / 2 228 | 10 (3) |  |
| wobbler_popper | lure_popper_100 | 1.64 / 24 | 214 308 | 39 986 / 8 018 / 4 019 / 2 235 | 8 (0) |  |
| wobbler_popper | lure_popper_45 | 0.44 / 5 | 214 604 | 39 984 / 8 011 / 4 016 / 2 228 | 8 (0) |  |
| wobbler_popper | lure_popper_60 | 0.69 / 9 | 214 230 | 39 993 / 8 011 / 4 017 / 2 228 | 8 (3) |  |
| wobbler_popper | lure_popper_80 | 1.06 / 15 | 214 730 | 39 989 / 8 013 / 4 016 / 2 228 | 8 (0) |  |
| wobbler_shad | lure_shad_100 | 2.02 / 18 | 267 074 | 59 989 / 11 997 / 4 513 / 2 419 | 10 (0) |  |
| wobbler_shad | lure_shad_120 | 2.99 / 25 | 270 036 | 59 983 / 11 995 / 4 514 / 2 418 | 10 (3) |  |
| wobbler_shad | lure_shad_60 | 0.62 / 6 | 262 588 | 59 989 / 11 998 / 4 511 / 2 419 | 10 (0) |  |
| wobbler_shad | lure_shad_80 | 1.23 / 12 | 265 964 | 59 990 / 11 997 / 4 513 / 2 416 | 10 (3) |  |
| wobbler_swimbait | lure_swimbait_120 | 1.62 / 20 | 395 334 | 79 976 / 16 081 / 6 042 / 3 025 | 6 (0) |  |
| wobbler_swimbait | lure_swimbait_160 | 2.65 / 45 | 396 806 | 79 987 / 16 079 / 6 044 / 3 024 | 6 (3) |  |
| wobbler_swimbait | lure_swimbait_200 | 4.85 / 85 | 399 302 | 79 982 / 16 115 / 6 047 / 3 012 | 6 (0) |  |
| wobbler_vib | lure_vib_50 | 0.49 / 9 | 217 412 | 39 990 / 8 014 / 4 018 / 2 228 | 10 (3) |  |
| wobbler_vib | lure_vib_70 | 0.96 / 18 | 217 832 | 39 990 / 8 014 / 4 018 / 2 226 | 10 (3) |  |
| wobbler_vib | lure_vib_90 | 1.54 / 28 | 217 384 | 39 987 / 8 017 / 4 019 / 2 229 | 10 (0) |  |

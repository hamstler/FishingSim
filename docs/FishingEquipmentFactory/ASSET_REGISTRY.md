# Rejestr assetów fabryki

| id | Rodzaj | Generator | Wersja | Spec | Stan | Master (tr.) | Hero (tr.) | Wyjście (poza repo) | W grze |
|---|---|---|---|---|---|---|---|---|---|
| reel_spin_3000_bench | kołowrotek, przedni hamulec, 3000, 5,2:1 | reel_spinning | 0.1.0 | `tools/equipment_factory/specs/reel_spin_3000_bench.json` | prototyp: geometria i rendery, brak bake'a i LOD1–3 | 909 250 | 179 993 | `X:\Gra\equipment-factory-builds\reel_spin_3000_bench\` | nie |
| reel_spin_3000_bench (V0.2) | kołowrotek, przedni hamulec, 3000, 5,2:1 | reel_front_cad | 0.2.0 | `tools/equipment_factory/specs/reel_spin_3000_v02.json` | geometria B-rep + clay; niezaakceptowana; bez materiałów, LOD i eksportu do gry | ~0,6 mln (teselacja clay) | — | `X:\Gra\equipment-factory-builds\v02\` | nie |
| reel_spin_3000_bench (V0.5, w grze) | kołowrotek, przedni hamulec, 3000, 5,2:1 | reel_front_cad + cad/game_reel.py | 0.5.0 | `tools/equipment_factory/specs/reel_spin_3000_v041.json` | geometria V0.4.1; LOD z B-rep, skala 1:1, rotor/korbka/kabłąk/oscylacja w grze; bez bake'a AO, bez miniatury sklepu | L0 246 126 / L1 69 788 / L2 30 932 | — | `assets/models/factory/reel_spin_3000.glb` (+ `.json`) | pozycja sklepu `r_kaminari_raiden_3000` |
| reel_spin_3000_bench (V0.4.1) | kołowrotek, przedni hamulec, 3000, 5,2:1 | reel_front_cad | 0.4.1 | `tools/equipment_factory/specs/reel_spin_3000_v041.json` | jak V0.4 + zaokrąglony ogon i wypukłe boki; kolizje 0/1810; **zaakceptowana 2026-12-09** (geometria); bez LOD i bake'a | ~1,07 mln (teselacja renderu) | — | `X:\Gra\equipment-factory-builds\v041\` | tylko podgląd testowy (`FISHSIM_FACTORY_REEL`) |
| reel_spin_3000_bench (V0.4) | kołowrotek, przedni hamulec, 3000, 5,2:1 | reel_front_cad | 0.4.0 | `tools/equipment_factory/specs/reel_spin_3000_v04.json` | 15 brył B-rep (ważne), skrzynia jako jeden loft (zebra ciągła), kolizje 0/1810, korbka po lewej w grze; niezaakceptowana; bez LOD i bake'a | ~1,07 mln (teselacja renderu) | — | `X:\Gra\equipment-factory-builds\v04\` | tylko podgląd testowy (`FISHSIM_FACTORY_REEL`) |
| reel_spin_3000_bench (V0.3) | kołowrotek, przedni hamulec, 3000, 5,2:1 | reel_front_cad | 0.3.0 | `tools/equipment_factory/specs/reel_spin_3000_v03.json` | 15 brył B-rep (ważne), kolizje sprawdzone w ruchu, rendery clay/glossy/zebra/PBR; niezaakceptowana; bez LOD i bake'a | ~1,07 mln (teselacja renderu) | — | `X:\Gra\equipment-factory-builds\v03\` | tylko podgląd testowy (`FISHSIM_FACTORY_REEL`) |
| reel_r001_hokuto_szczyt_c2500s | kołowrotek, przedni hamulec, C2500S, 5,1:1 | reel_spin_family (V0.4.1) | 1.0.0 | `tools/equipment_factory/specs/reel_r001_hokuto_szczyt_c2500s.json` | etap 1 rodzin z katalogu: B-rep (ważne), GLB L0/L1/L2 w budżecie, kolizje: VISUAL_QA; czeka na ocenę użytkownika; bez bake'a i UV | 1 182 634 (teselacja) | 158 851 | `X:\Gra\equipment-factory-builds\family\` (+ `game\reel_r001_hokuto_szczyt_c2500s.glb`) | nie |
| reel_r001_hokuto_szczyt_4000 | kołowrotek, przedni hamulec, 4000, 5,3:1 | reel_spin_family (V0.4.1) | 1.0.0 | `tools/equipment_factory/specs/reel_r001_hokuto_szczyt_4000.json` | etap 1 rodzin z katalogu: B-rep (ważne), GLB L0/L1/L2 w budżecie, kolizje: VISUAL_QA; czeka na ocenę użytkownika; bez bake'a i UV | 1 258 227 (teselacja) | 178 358 | `X:\Gra\equipment-factory-builds\family\` (+ `game\reel_r001_hokuto_szczyt_4000.glb`) | nie |
| reel_r018_borealis_luz_fb_2500 | kołowrotek z wolnym biegiem, 2500, 4,8:1 | reel_spin_family (V0.4.1) | 1.0.0 | `tools/equipment_factory/specs/reel_r018_borealis_luz_fb_2500.json` | etap 1 rodzin z katalogu: B-rep (ważne), GLB L0/L1/L2 w budżecie, kolizje: VISUAL_QA; czeka na ocenę użytkownika; bez bake'a i UV | 1 288 584 (teselacja) | 117 788 | `X:\Gra\equipment-factory-builds\family\` (+ `game\reel_r018_borealis_luz_fb_2500.glb`) | nie |
| reel_r018_borealis_luz_fb_4000 | kołowrotek z wolnym biegiem, 4000, 4,8:1 | reel_spin_family (V0.4.1) | 1.0.0 | `tools/equipment_factory/specs/reel_r018_borealis_luz_fb_4000.json` | etap 1 rodzin z katalogu: B-rep (ważne), GLB L0/L1/L2 w budżecie, kolizje: VISUAL_QA; czeka na ocenę użytkownika; bez bake'a i UV | 1 199 971 (teselacja) | 125 954 | `X:\Gra\equipment-factory-builds\family\` (+ `game\reel_r018_borealis_luz_fb_4000.glb`) | nie |
| reel_r054_borealis_rozlewisko_5000c | kołowrotek big pit, 5000C, 4,9:1 | reel_spin_family (V0.4.1) | 1.0.0 | `tools/equipment_factory/specs/reel_r054_borealis_rozlewisko_5000c.json` | etap 1 rodzin z katalogu: B-rep (ważne), GLB L0/L1/L2 w budżecie, kolizje: VISUAL_QA; czeka na ocenę użytkownika; bez bake'a i UV | 1 031 693 (teselacja) | 138 600 | `X:\Gra\equipment-factory-builds\family\` (+ `game\reel_r054_borealis_rozlewisko_5000c.glb`) | nie |
| reel_r034_kaminari_iskra_dc_200 | multiplikator niskoprofilowy, 201 (lewa korbka) | reel_bc_lowprofile | 1.0.0 | `tools/equipment_factory/specs/reel_r034_kaminari_iskra_dc_200.json` | etap 1 rodzin z katalogu: B-rep (ważne), GLB L0/L1/L2 w budżecie, kolizje: VISUAL_QA; czeka na ocenę użytkownika; bez bake'a i UV | 636 043 (teselacja) | 145 939 | `X:\Gra\equipment-factory-builds\family\` (+ `game\reel_r034_kaminari_iskra_dc_200.glb`) | nie |
| reel_r031_hokuto_beben_200 | multiplikator okrągły, 201 | reel_bc_round | 1.0.0 | `tools/equipment_factory/specs/reel_r031_hokuto_beben_200.json` | etap 1 rodzin z katalogu: B-rep (ważne), GLB L0/L1/L2 w budżecie, kolizje: VISUAL_QA; czeka na ocenę użytkownika; bez bake'a i UV | 643 449 (teselacja) | 133 781 | `X:\Gra\equipment-factory-builds\family\` (+ `game\reel_r031_hokuto_beben_200.glb`) | nie |
| reel_r031_hokuto_beben_100 | multiplikator okrągły, 101 | reel_bc_round | 1.0.0 | `tools/equipment_factory/specs/reel_r031_hokuto_beben_100.json` | etap 1 rodzin z katalogu: B-rep (ważne), GLB L0/L1/L2 w budżecie, kolizje: VISUAL_QA; czeka na ocenę użytkownika; bez bake'a i UV | 659 027 (teselacja) | 131 724 | `X:\Gra\equipment-factory-builds\family\` (+ `game\reel_r031_hokuto_beben_100.glb`) | nie |
| reel_r083_fjordline_kolowrot_1002 | centerpin, 1002 (bęben 114 mm) | reel_centerpin | 1.0.0 | `tools/equipment_factory/specs/reel_r083_fjordline_kolowrot_1002.json` | etap 1 rodzin z katalogu: B-rep (ważne), GLB L0/L1/L2 w budżecie, kolizje: VISUAL_QA; czeka na ocenę użytkownika; bez bake'a i UV | 790 688 (teselacja) | 142 812 | `X:\Gra\equipment-factory-builds\family\` (+ `game\reel_r083_fjordline_kolowrot_1002.glb`) | nie |
| reel_r083_fjordline_kolowrot_463 | centerpin mooching, 463 (bęben 116 mm) | reel_centerpin | 1.0.0 | `tools/equipment_factory/specs/reel_r083_fjordline_kolowrot_463.json` | etap 1 rodzin z katalogu: B-rep (ważne), GLB L0/L1/L2 w budżecie, kolizje: VISUAL_QA; czeka na ocenę użytkownika; bez bake'a i UV | 774 442 (teselacja) | 149 316 | `X:\Gra\equipment-factory-builds\family\` (+ `game\reel_r083_fjordline_kolowrot_463.glb`) | nie |
| rod_spin_270_bench | wędka spinningowa 270 cm, 10–30 g, Fast, 2 sekcje | rod (brak) | — | — | tylko specyfikacja | — | — | — | nie |
| rod_spin_270_bench | wędka spinningowa 270 cm, 10–30 g, Fast, 2 sekcje (BOREALIS GLIMT 270 S) | rod_spin (`cad/rod_spin.py`) | 0.3.0 | `tools/equipment_factory/specs/rod_spin_270_bench.json` | geometria B-rep + clay + GLB gry (Handle, Seg0..9, punkty) + LOD1–3 (18,0 / 5,8 / 1,3 tys.), normalne z B-rep (hero), uśrednione (LOD); geometria V0.3 zaakceptowana 2026-12-09; bez materiałów | 4 684 770 | 77 293 | `X:\Gra\equipment-factory-builds\rod_v02\` | nie |
| rod_<seria>_<cm> (198 wędek, 70 serii) | wędki katalogowe: spinning, feeder, picker, grunt, karp, spod, match, bolonka, teleskop, surf | rod_spin (`cad/rod_spin.py` + `cad/rod_catalog.py`) | 0.4.0 | `tools/equipment_factory/specs/catalog/*.json`, indeks `tools/equipment_factory/catalog/rod_catalog.json` | GLB gry + LOD1–3 + raport gięcia; bez materiałów (kolory serii jako współczynniki), czeka na ocenę | — (`--no-master`) | patrz PERFORMANCE_REPORT.md (V0.4) | `X:\Gra\equipment-factory-builds\rod_catalog\` | nie |

Marki i modele są wymyślone (KAMINARI RAIDEN, BOREALIS GLIMT), wszystkie wymiary to (S)/(P). Wyjścia buildów nie są w repozytorium: odtwarza je `build.py` ze specu.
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

Masa zbudowana (S) to suma części ze specu. Woblery są puste, więc ich masy builder nie liczy. Żaba liczy hak i nogi, a powłoka i obciążenie są tylko zapisane. Kolumna „Uwagi” to automatyczna kontrola budżetu trójkątów: poziom ponad budżet o więcej niż 3 %. Stan po 0.7.1: wszystkie poziomy w budżecie (w 0.7.0 52 poziomy LOD2/LOD3 były ponad).

| Seria | id rozmiaru | Masa zbud. / gra (g) | Master (tr.) | Hero / LOD1 / LOD2 / LOD3 (tr.) | Kolorystyki (gra) | Uwagi |
|---|---|---|---|---|---|---|
| bladebait | lure_bladebait_10 | 9.83 / 10 | 344 668 | 39 994 / 8 000 / 1 936 / 1 352 | 10 (0) |  |
| bladebait | lure_bladebait_14 | 13.90 / 14 | 344 472 | 39 996 / 8 000 / 1 936 / 1 352 | 10 (0) |  |
| bladebait | lure_bladebait_21 | 20.78 / 21 | 346 746 | 39 994 / 8 000 / 1 936 / 1 352 | 10 (0) |  |
| bladebait | lure_bladebait_7 | 6.75 / 7 | 341 618 | 39 994 / 8 000 / 1 936 / 1 352 | 10 (0) |  |
| frog | lure_frog_5 | 1.20 / 10 | 90 112 | 39 990 / 7 994 / 3 000 / 1 900 | 8 (0) |  |
| frog | lure_frog_6 | 1.69 / 14 | 92 872 | 39 990 / 7 996 / 3 000 / 1 900 | 8 (3) |  |
| frog | lure_frog_7 | 2.37 / 18 | 96 040 | 39 992 / 7 994 / 3 000 / 1 900 | 8 (0) |  |
| offset_head | lure_offset_head_10 | 9.96 / 10 | 37 148 | 15 996 / 3 998 / 896 / 464 | 10 (0) |  |
| offset_head | lure_offset_head_3 | 3.04 / 3 | 35 948 | 15 994 / 3 998 / 872 / 440 | 10 (0) |  |
| offset_head | lure_offset_head_5 | 5.02 / 5 | 36 504 | 15 996 / 3 996 / 888 / 448 | 10 (0) |  |
| offset_head | lure_offset_head_7 | 6.97 / 7 | 36 984 | 15 994 / 3 996 / 896 / 456 | 10 (0) |  |
| softbait_craw | lure_craw_10 | 23.44 / 14 | 124 660 | 39 990 / 8 040 / 2 004 / 912 | 10 (0) |  |
| softbait_craw | lure_craw_10_offset | 19.79 / 10 | 119 536 | 39 982 / 8 036 / 2 258 / 1 012 | 10 (0) |  |
| softbait_craw | lure_craw_5 | 6.08 / 5 | 124 376 | 39 989 / 8 038 / 2 002 / 914 | 10 (0) |  |
| softbait_craw | lure_craw_5_offset | 4.05 / 3 | 118 612 | 39 983 / 8 035 / 2 258 / 1 010 | 10 (0) |  |
| softbait_craw | lure_craw_6 | 10.00 / 8 | 124 380 | 39 990 / 8 041 / 2 010 / 910 | 10 (2) |  |
| softbait_craw | lure_craw_6_offset | 7.01 / 5 | 118 840 | 39 986 / 8 039 / 2 256 / 1 014 | 10 (0) |  |
| softbait_craw | lure_craw_8 | 14.70 / 10 | 124 376 | 39 990 / 8 037 / 2 010 / 912 | 10 (0) |  |
| softbait_craw | lure_craw_8_offset | 11.85 / 7 | 119 088 | 39 978 / 8 033 / 2 256 / 1 012 | 10 (0) |  |
| softbait_ripper | lure_ripper_10 | 23.35 / 15 | 105 964 | 39 993 / 7 998 / 1 802 / 692 | 10 (5) |  |
| softbait_ripper | lure_ripper_10_offset | 15.89 / 7 | 100 616 | 39 995 / 7 996 / 1 938 / 788 | 10 (0) |  |
| softbait_ripper | lure_ripper_14 | 48.27 / 25 | 106 188 | 39 998 / 7 994 / 1 810 / 692 | 10 (1) |  |
| softbait_ripper | lure_ripper_14_offset | 33.98 / 10 | 100 532 | 39 992 / 7 996 / 1 938 / 788 | 10 (0) |  |
| softbait_ripper | lure_ripper_5 | 6.04 / 5 | 105 680 | 39 999 / 7 994 / 1 550 / 588 | 10 (5) |  |
| softbait_ripper | lure_ripper_5_offset | 3.92 / 3 | 99 888 | 39 993 / 7 997 / 1 670 / 684 | 10 (0) |  |
| softbait_ripper | lure_ripper_7 | 12.82 / 10 | 105 680 | 39 999 / 7 995 / 1 550 / 588 | 10 (5) |  |
| softbait_ripper | lure_ripper_7_offset | 7.87 / 5 | 100 196 | 39 992 / 7 994 / 1 678 / 684 | 10 (0) |  |
| softbait_stick | lure_stick_10 | 14.48 / 5 | 275 520 | 39 996 / 7 998 / 1 520 / 652 | 8 (3) |  |
| softbait_stick | lure_stick_10_offset | 13.82 / 5 | 97 788 | 39 994 / 7 994 / 1 840 / 744 | 8 (0) |  |
| softbait_stick | lure_stick_13 | 26.96 / 7 | 276 168 | 39 998 / 7 998 / 1 536 / 660 | 8 (3) |  |
| softbait_stick | lure_stick_13_offset | 26.22 / 7 | 97 980 | 39 994 / 7 994 / 1 848 / 744 | 8 (0) |  |
| softbait_stick | lure_stick_7 | 7.86 / 3.5 | 274 880 | 39 996 / 7 998 / 1 372 / 596 | 8 (0) |  |
| softbait_stick | lure_stick_7_offset | 6.72 / 3 | 96 640 | 39 996 / 7 994 / 1 676 / 680 | 8 (0) |  |
| softbait_twister | lure_twister_10 | 20.86 / 14 | 112 708 | 39 994 / 7 999 / 1 890 / 786 | 10 (0) |  |
| softbait_twister | lure_twister_10_offset | 14.11 / 7 | 107 276 | 39 994 / 7 995 / 2 026 / 882 | 10 (0) |  |
| softbait_twister | lure_twister_4 | 3.43 / 3 | 112 456 | 39 994 / 7 997 / 1 890 / 778 | 10 (4) |  |
| softbait_twister | lure_twister_6 | 8.40 / 7 | 112 428 | 39 992 / 7 996 / 1 890 / 778 | 10 (4) |  |
| softbait_twister | lure_twister_6_offset | 4.39 / 3 | 106 688 | 39 996 / 7 996 / 2 010 / 874 | 10 (0) |  |
| softbait_twister | lure_twister_8 | 13.44 / 10 | 112 424 | 39 992 / 7 996 / 1 890 / 778 | 10 (0) |  |
| softbait_twister | lure_twister_8_offset | 8.58 / 5 | 106 912 | 39 996 / 7 996 / 2 018 / 874 | 10 (0) |  |
| softbait_worm | lure_worm_10 | 10.50 / 7 | 102 848 | 39 994 / 7 998 / 1 704 / 640 | 8 (0) |  |
| softbait_worm | lure_worm_10_offset | 10.40 / 7 | 97 644 | 39 994 / 7 998 / 1 840 / 744 | 8 (0) |  |
| softbait_worm | lure_worm_12 | 16.03 / 10 | 103 132 | 39 996 / 7 996 / 1 704 / 648 | 8 (0) |  |
| softbait_worm | lure_worm_12_offset | 16.11 / 10 | 97 924 | 39 996 / 7 994 / 1 848 / 744 | 8 (0) |  |
| softbait_worm | lure_worm_6 | 4.21 / 3.5 | 102 848 | 39 994 / 7 998 / 1 452 / 544 | 8 (0) |  |
| softbait_worm | lure_worm_6_offset | 3.62 / 3 | 96 944 | 39 996 / 7 996 / 1 572 / 632 | 8 (0) |  |
| softbait_worm | lure_worm_8 | 6.75 / 5 | 102 852 | 39 994 / 7 998 / 1 564 / 592 | 8 (2) |  |
| softbait_worm | lure_worm_8_offset | 6.69 / 5 | 97 256 | 39 996 / 7 996 / 1 692 / 688 | 8 (0) |  |
| spinner_round | lure_spinner_round_1 | 2.60 / 3 | 191 122 | 39 992 / 7 997 / 2 416 / 1 412 | 10 (6) |  |
| spinner_round | lure_spinner_round_2 | 4.57 / 5 | 200 446 | 39 992 / 7 996 / 2 416 / 1 412 | 10 (6) |  |
| spinner_round | lure_spinner_round_3 | 7.35 / 8 | 205 328 | 39 994 / 7 993 / 2 432 / 1 412 | 10 (6) |  |
| spinner_round | lure_spinner_round_4 | 12.16 / 12 | 207 622 | 39 994 / 7 994 / 2 448 / 1 412 | 10 (0) |  |
| spinnerbait | lure_spinnerbait_10 | 10.13 / 10 | 401 936 | 59 989 / 11 990 / 4 800 / 2 700 | 10 (0) |  |
| spinnerbait | lure_spinnerbait_14 | 14.35 / 14 | 438 002 | 59 988 / 11 995 / 4 800 / 2 700 | 10 (2) |  |
| spinnerbait | lure_spinnerbait_21 | 21.88 / 21 | 398 026 | 59 990 / 11 993 / 4 800 / 2 700 | 10 (0) |  |
| spinnerbait | lure_spinnerbait_7 | 7.03 / 7 | 385 992 | 59 988 / 11 996 / 4 800 / 2 700 | 10 (0) |  |
| spoon_classic | lure_spoon_classic_10 | 9.33 / 10 | 195 546 | 29 996 / 6 000 / 1 216 / 816 | 10 (5) |  |
| spoon_classic | lure_spoon_classic_18 | 17.12 / 18 | 204 272 | 29 994 / 6 000 / 1 744 / 816 | 10 (5) |  |
| spoon_classic | lure_spoon_classic_25 | 24.06 / 25 | 192 750 | 29 996 / 6 000 / 1 240 / 816 | 10 (5) |  |
| spoon_classic | lure_spoon_classic_35 | 33.73 / 35 | 198 054 | 29 996 / 6 000 / 1 240 / 840 | 10 (0) |  |
| tailspinner | lure_tailspinner_10 | 10.01 / 10 | 269 112 | 39 990 / 8 017 / 2 522 / 1 534 | 10 (3) |  |
| tailspinner | lure_tailspinner_14 | 14.18 / 14 | 279 908 | 39 994 / 8 019 / 2 524 / 1 536 | 10 (0) |  |
| tailspinner | lure_tailspinner_20 | 20.22 / 20 | 278 010 | 39 990 / 8 020 / 2 522 / 1 536 | 10 (3) |  |
| tailspinner | lure_tailspinner_7 | 6.90 / 7 | 261 538 | 39 990 / 8 017 / 2 521 / 1 532 | 10 (0) |  |
| wobbler_crank | lure_crank_50 | 0.72 / 8 | 254 524 | 59 987 / 11 995 / 4 532 / 2 412 | 10 (4) |  |
| wobbler_crank | lure_crank_70 | 1.54 / 14 | 258 754 | 59 994 / 11 994 / 4 531 / 2 410 | 10 (4) |  |
| wobbler_crank | lure_crank_90 | 2.71 / 22 | 259 608 | 59 985 / 11 994 / 4 530 / 2 411 | 10 (0) |  |
| wobbler_jerk | lure_jerk_100 | 1.53 / 22 | 233 708 | 59 987 / 11 996 / 4 522 / 2 408 | 10 (3) |  |
| wobbler_jerk | lure_jerk_120 | 2.38 / 35 | 234 688 | 59 990 / 11 995 / 4 525 / 2 410 | 10 (0) |  |
| wobbler_jerk | lure_jerk_80 | 0.99 / 14 | 234 128 | 59 992 / 11 998 / 4 525 / 2 410 | 10 (0) |  |
| wobbler_minnow | lure_minnow_110 | 1.84 / 16 | 269 662 | 59 992 / 11 994 / 4 534 / 2 412 | 10 (1) |  |
| wobbler_minnow | lure_minnow_50 | 0.37 / 4 | 264 498 | 59 990 / 11 993 / 4 530 / 2 411 | 10 (5) |  |
| wobbler_minnow | lure_minnow_70 | 0.61 / 7 | 266 432 | 59 990 / 11 997 / 4 533 / 2 411 | 10 (5) |  |
| wobbler_minnow | lure_minnow_90 | 1.14 / 11 | 268 162 | 59 986 / 11 995 / 4 534 / 2 410 | 10 (5) |  |
| wobbler_pencil | lure_pencil_110 | 1.52 / 18 | 218 460 | 39 989 / 8 018 / 4 029 / 2 215 | 10 (0) |  |
| wobbler_pencil | lure_pencil_130 | 2.16 / 28 | 219 496 | 39 990 / 8 019 / 4 031 / 2 216 | 10 (0) |  |
| wobbler_pencil | lure_pencil_70 | 0.65 / 7 | 218 404 | 39 991 / 8 013 / 4 027 / 2 214 | 10 (0) |  |
| wobbler_pencil | lure_pencil_90 | 0.95 / 11 | 218 908 | 39 993 / 8 016 / 4 029 / 2 215 | 10 (3) |  |
| wobbler_popper | lure_popper_100 | 1.64 / 24 | 214 308 | 39 986 / 8 018 / 4 031 / 2 216 | 8 (0) |  |
| wobbler_popper | lure_popper_45 | 0.44 / 5 | 214 604 | 39 984 / 8 011 / 4 025 / 2 214 | 8 (0) |  |
| wobbler_popper | lure_popper_60 | 0.69 / 9 | 214 230 | 39 993 / 8 011 / 4 024 / 2 214 | 8 (3) |  |
| wobbler_popper | lure_popper_80 | 1.06 / 15 | 214 730 | 39 989 / 8 013 / 4 023 / 2 214 | 8 (0) |  |
| wobbler_shad | lure_shad_100 | 2.02 / 18 | 267 074 | 59 989 / 11 997 / 4 534 / 2 410 | 10 (0) |  |
| wobbler_shad | lure_shad_120 | 2.99 / 25 | 270 036 | 59 983 / 11 995 / 4 535 / 2 410 | 10 (3) |  |
| wobbler_shad | lure_shad_60 | 0.62 / 6 | 262 588 | 59 989 / 11 998 / 4 531 / 2 411 | 10 (0) |  |
| wobbler_shad | lure_shad_80 | 1.23 / 12 | 265 964 | 59 990 / 11 997 / 4 532 / 2 408 | 10 (3) |  |
| wobbler_swimbait | lure_swimbait_120 | 1.62 / 20 | 395 334 | 79 976 / 16 081 / 6 033 / 3 023 | 6 (0) |  |
| wobbler_swimbait | lure_swimbait_160 | 2.65 / 45 | 396 806 | 79 987 / 16 079 / 6 035 / 3 022 | 6 (3) |  |
| wobbler_swimbait | lure_swimbait_200 | 4.85 / 85 | 399 302 | 79 982 / 16 115 / 6 042 / 3 010 | 6 (0) |  |
| wobbler_vib | lure_vib_50 | 0.49 / 9 | 217 412 | 39 990 / 8 014 / 4 026 / 2 213 | 10 (3) |  |
| wobbler_vib | lure_vib_70 | 0.96 / 18 | 217 832 | 39 990 / 8 014 / 4 025 / 2 214 | 10 (3) |  |
| wobbler_vib | lure_vib_90 | 1.54 / 28 | 217 384 | 39 987 / 8 017 / 4 029 / 2 215 | 10 (0) |  |
## Haczyki gry (hook_series 0.4.0, 2026-12-09)

176 modeli, po jednym na przedmiot z `data/tackle/hooks`: `assets/models/hooks/<id>.glb` + `.json` (7,9 MB). Od 0.4.0 każdy ma blend shape „open” (zużyty haczyk, ostrze odchylone o 41–59°).
- Wyjście fabryki: `X:/Gra/equipment-factory-builds/hooks_v03/` (GLB, JSON, rendery).
- Miniatury serii: `assets/icons/hooks/<seria>.png` (26) i atlas `unity/Assets/StreamingAssets/Inventory/gear.png`.
- Wszystkie bryły są poprawne (`valid`), modele mają 746–1406 trójkątów.
- Masa modelu do `WeightG` w grze: 0,81–1,21, mediana 0,96.
- W grze **nie uruchomione** (kod skompilowany Roslynem).

## Przynęty na haczyk (generator bait v0.2.0, 2026-12-09)

Etap 1 (v0.1) zaakceptowany przez użytkownika; v0.2 czeka na ocenę. Specyfikacje: `tools/equipment_factory/specs/bait_*.json`, wyjścia: `X:\Gra\equipment-factory-builds\bait\<id>\` (GLB LOD0 i LOD1, tekstury, rendery). Do gry instaluje `cad/bait_install.py`: jeden model na id przynęty, 18 plików, 17,4 MB. W grze **nie uruchomione** (kod FloatRig skompilowany Roslynem).

| id | Haczyk | Przynęta LOD0 (tr.) | LOD1 (tr.) | Haczyk LOD0 (tr.) | GLB MB | W repozytorium gry |
|---|---|---|---|---|---|---|
| hook_* (8 szt.) | #16, #12, #10 ×2, #6, #4, #2, 1/0 | — | — | 454–758 (master 39–66 tys.) | — | w GLB przynęt |
| bait_rosowka_threaded | #4 | 4000 | 800 | 738 | 0.64 | `assets/models/baits/rosowka.glb` |
| bait_maggots_3 | #16 | 3000 | 796 | 454 | 0.68 | `assets/models/baits/maggot.glb` |
| bait_corn_2 | #10 | 3000 | 800 | 694 | 0.40 | `assets/models/baits/corn.glb` |
| bait_boilie_hair | #6 | 3499 | 798 | 662 | 0.64 | `assets/models/baits/boilie.glb` |
| bait_bread_flake | #10 | 3500 | 800 | 470 | 0.77 | `assets/models/baits/bread.glb` |
| bait_livebait_ukleja | #2 | 30000 | – | 758 | 2.69 | `assets/models/baits/livebait.glb` |
| bait_dendrobena_head_twice | #4 | 4000 | 800 | 738 | 1.00 | `assets/models/baits/worm.glb` |
| bait_dendrobena_bunch | 1/0 | 8000 | 800 | 742 | 1.22 | nie (wariant) |
| bait_ochotka | #16 | 2600 | 800 | 454 | 0.78 | `assets/models/baits/ochotka.glb` |
| bait_pinkie_2 | #16 | 2200 | 800 | 454 | 0.47 | nie (wariant) |
| bait_konopie | #16 | 1500 | 800 | 454 | 0.37 | `assets/models/baits/konopie.glb` |
| bait_groch | #10 | 1500 | 800 | 694 | 0.27 | `assets/models/baits/groch.glb` |
| bait_kasza_3 | #12 | 1800 | 800 | 454 | 0.44 | `assets/models/baits/kasza.glb` |
| bait_pellet_8 | #6 | 1500 | 800 | 662 | 0.42 | nie (wariant) |
| bait_ciasto | #10 | 2500 | 800 | 694 | 0.46 | `assets/models/baits/ciasto.glb` |
| bait_skorka_chleba | #10 | 3000 | 800 | 694 | 2.34 | nie (wariant) |
| bait_pedrak | #4 | 5000 | 1500 | 738 | 1.47 | `assets/models/baits/pedrak.glb` |
| bait_jetka | #12 | 5000 | 1500 | 454 | 1.40 | `assets/models/baits/jetka.glb` |
| bait_chrabaszcz | #6 | 6000 | 1500 | 662 | 1.61 | `assets/models/baits/chrabaszcz.glb` |
| bait_konik | #10 | 6000 | 1500 | 694 | 1.60 | `assets/models/baits/insect.glb` |
| bait_kulka_czosnkowa | #6 | 3500 | 800 | 662 | 0.71 | `assets/models/baits/kulka_czosnkowa.glb` |
| bait_kulka_plywajaca | #6 | 3500 | 800 | 662 | 0.68 | `assets/models/baits/kulka_plywajaca.glb` |
| bait_livebait_ukleja_dorsal | #2 | 30000 | – | 758 | 2.69 | nie (wariant) |
| bait_martwa_rybka | 1/0 | 30000 | – | 742 | 2.87 | `assets/models/baits/martwa_rybka.glb` |


# Rejestr assetów fabryki

| id | Rodzaj | Generator | Wersja | Spec | Stan | Master (tr.) | Hero (tr.) | Wyjście (poza repo) | W grze |
|---|---|---|---|---|---|---|---|---|---|
| reel_spin_3000_bench | kołowrotek, przedni hamulec, 3000, 5,2:1 | reel_spinning | 0.1.0 | `tools/equipment_factory/specs/reel_spin_3000_bench.json` | prototyp: geometria i rendery, brak bake'a i LOD1–3 | 909 250 | 179 993 | `X:\Gra\equipment-factory-builds\reel_spin_3000_bench\` | nie |
| reel_spin_3000_bench (V0.2) | kołowrotek, przedni hamulec, 3000, 5,2:1 | reel_front_cad | 0.2.0 | `tools/equipment_factory/specs/reel_spin_3000_v02.json` | geometria B-rep + clay; niezaakceptowana; bez materiałów, LOD i eksportu do gry | ~0,6 mln (teselacja clay) | — | `X:\Gra\equipment-factory-builds\v02\` | nie |
| rod_spin_270_bench | wędka spinningowa 270 cm, 10–30 g, Fast, 2 sekcje (BOREALIS GLIMT 270 S) | rod_spin (`cad/rod_spin.py`) | 0.3.0 | `tools/equipment_factory/specs/rod_spin_270_bench.json` | geometria B-rep + clay + GLB gry (Handle, Seg0..9, punkty) + LOD1–3 (18,0 / 5,8 / 1,3 tys.), normalne z B-rep (hero), uśrednione (LOD); geometria V0.3 zaakceptowana 2026-12-09; bez materiałów | 4 684 770 | 77 293 | `X:\Gra\equipment-factory-builds\rod_v02\` | nie |
| rod_<seria>_<cm> (198 wędek, 70 serii) | wędki katalogowe: spinning, feeder, picker, grunt, karp, spod, match, bolonka, teleskop, surf | rod_spin (`cad/rod_spin.py` + `cad/rod_catalog.py`) | 0.4.0 | `tools/equipment_factory/specs/catalog/*.json`, indeks `tools/equipment_factory/catalog/rod_catalog.json` | GLB gry + LOD1–3 + raport gięcia; bez materiałów (kolory serii jako współczynniki), czeka na ocenę | — (`--no-master`) | patrz PERFORMANCE_REPORT.md (V0.4) | `X:\Gra\equipment-factory-builds\rod_catalog\` | nie |

Marki i modele są wymyślone (KAMINARI RAIDEN, BOREALIS GLIMT), wszystkie wymiary to (S)/(P). Wyjścia buildów nie są w repozytorium: odtwarza je `build.py` ze specu.

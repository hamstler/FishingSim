# Rejestr assetów fabryki

| id | Rodzaj | Generator | Wersja | Spec | Stan | Master (tr.) | Hero (tr.) | Wyjście (poza repo) | W grze |
|---|---|---|---|---|---|---|---|---|---|
| reel_spin_3000_bench | kołowrotek, przedni hamulec, 3000, 5,2:1 | reel_spinning | 0.1.0 | `tools/equipment_factory/specs/reel_spin_3000_bench.json` | prototyp: geometria i rendery, brak bake'a i LOD1–3 | 909 250 | 179 993 | `X:\Gra\equipment-factory-builds\reel_spin_3000_bench\` | nie |
| reel_spin_3000_bench (V0.2) | kołowrotek, przedni hamulec, 3000, 5,2:1 | reel_front_cad | 0.2.0 | `tools/equipment_factory/specs/reel_spin_3000_v02.json` | geometria B-rep + clay; niezaakceptowana; bez materiałów, LOD i eksportu do gry | ~0,6 mln (teselacja clay) | — | `X:\Gra\equipment-factory-builds\v02\` | nie |
| reel_spin_3000_bench (V0.4.1) | kołowrotek, przedni hamulec, 3000, 5,2:1 | reel_front_cad | 0.4.1 | `tools/equipment_factory/specs/reel_spin_3000_v041.json` | jak V0.4 + zaokrąglony ogon i wypukłe boki; kolizje 0/1810; **zaakceptowana 2026-12-09** (geometria); bez LOD i bake'a | ~1,07 mln (teselacja renderu) | — | `X:\Gra\equipment-factory-builds\v041\` | tylko podgląd testowy (`FISHSIM_FACTORY_REEL`) |
| reel_spin_3000_bench (V0.4) | kołowrotek, przedni hamulec, 3000, 5,2:1 | reel_front_cad | 0.4.0 | `tools/equipment_factory/specs/reel_spin_3000_v04.json` | 15 brył B-rep (ważne), skrzynia jako jeden loft (zebra ciągła), kolizje 0/1810, korbka po lewej w grze; niezaakceptowana; bez LOD i bake'a | ~1,07 mln (teselacja renderu) | — | `X:\Gra\equipment-factory-builds\v04\` | tylko podgląd testowy (`FISHSIM_FACTORY_REEL`) |
| reel_spin_3000_bench (V0.3) | kołowrotek, przedni hamulec, 3000, 5,2:1 | reel_front_cad | 0.3.0 | `tools/equipment_factory/specs/reel_spin_3000_v03.json` | 15 brył B-rep (ważne), kolizje sprawdzone w ruchu, rendery clay/glossy/zebra/PBR; niezaakceptowana; bez LOD i bake'a | ~1,07 mln (teselacja renderu) | — | `X:\Gra\equipment-factory-builds\v03\` | tylko podgląd testowy (`FISHSIM_FACTORY_REEL`) |
| rod_spin_270_bench | wędka spinningowa 270 cm, 10–30 g, Fast, 2 sekcje | rod (brak) | — | — | tylko specyfikacja | — | — | — | nie |

Marki i modele są wymyślone (KAMINARI RAIDEN), wszystkie wymiary to (S)/(P). Wyjścia buildów nie są w repozytorium: odtwarza je `build.py` ze specu.

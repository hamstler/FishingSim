# Rejestr assetów fabryki

| id | Rodzaj | Generator | Wersja | Spec | Stan | Master (tr.) | Hero (tr.) | Wyjście (poza repo) | W grze |
|---|---|---|---|---|---|---|---|---|---|
| reel_spin_3000_bench | kołowrotek, przedni hamulec, 3000, 5,2:1 | reel_spinning | 0.1.0 | `tools/equipment_factory/specs/reel_spin_3000_bench.json` | prototyp: geometria i rendery, brak bake'a i LOD1–3 | 909 250 | 179 993 | `X:\Gra\equipment-factory-builds\reel_spin_3000_bench\` | nie |
| reel_spin_3000_bench (V0.2) | kołowrotek, przedni hamulec, 3000, 5,2:1 | reel_front_cad | 0.2.0 | `tools/equipment_factory/specs/reel_spin_3000_v02.json` | geometria B-rep + clay; niezaakceptowana; bez materiałów, LOD i eksportu do gry | ~0,6 mln (teselacja clay) | — | `X:\Gra\equipment-factory-builds\v02\` | nie |
| rod_spin_270_bench | wędka spinningowa 270 cm, 10–30 g, Fast, 2 sekcje | rod (brak) | — | — | tylko specyfikacja | — | — | — | nie |

Marki i modele są wymyślone (KAMINARI RAIDEN), wszystkie wymiary to (S)/(P). Wyjścia buildów nie są w repozytorium: odtwarza je `build.py` ze specu.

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
| bait_bread_flake | #10 | 3500 | 800 | 470 | 0.98 | `assets/models/baits/bread.glb` |
| bait_livebait_ukleja | #2 | 30000 | – | 758 | 2.69 | `assets/models/baits/livebait.glb` |
| bait_dendrobena_head_twice | #4 | 4000 | 800 | 738 | 1.00 | `assets/models/baits/worm.glb` |
| bait_dendrobena_bunch | 1/0 | 8000 | 800 | 742 | 1.24 | nie (wariant) |
| bait_ochotka | #16 | 1500 | 800 | 454 | 0.31 | `assets/models/baits/ochotka.glb` |
| bait_pinkie_2 | #16 | 2200 | 800 | 454 | 0.47 | nie (wariant) |
| bait_konopie | #16 | 1500 | 800 | 454 | 0.37 | `assets/models/baits/konopie.glb` |
| bait_groch | #10 | 1500 | 800 | 694 | 0.27 | `assets/models/baits/groch.glb` |
| bait_kasza_3 | #12 | 1800 | 800 | 454 | 0.44 | `assets/models/baits/kasza.glb` |
| bait_pellet_8 | #6 | 1500 | 800 | 662 | 0.42 | nie (wariant) |
| bait_ciasto | #10 | 2500 | 800 | 694 | 0.46 | `assets/models/baits/ciasto.glb` |
| bait_skorka_chleba | #10 | 3000 | 800 | 694 | 1.71 | nie (wariant) |
| bait_pedrak | #4 | 5000 | 1500 | 738 | 1.47 | `assets/models/baits/pedrak.glb` |
| bait_jetka | #12 | 5000 | 1500 | 454 | 1.25 | `assets/models/baits/jetka.glb` |
| bait_chrabaszcz | #6 | 6000 | 1500 | 662 | 1.55 | `assets/models/baits/chrabaszcz.glb` |
| bait_konik | #10 | 6000 | 1500 | 694 | 1.60 | `assets/models/baits/insect.glb` |
| bait_kulka_czosnkowa | #6 | 3500 | 800 | 662 | 0.71 | `assets/models/baits/kulka_czosnkowa.glb` |
| bait_kulka_plywajaca | #6 | 3500 | 800 | 662 | 0.68 | `assets/models/baits/kulka_plywajaca.glb` |
| bait_livebait_ukleja_dorsal | #2 | 30000 | – | 758 | 2.69 | nie (wariant) |
| bait_martwa_rybka | 1/0 | 30000 | – | 742 | 2.87 | `assets/models/baits/martwa_rybka.glb` |


# Rejestr assetów fabryki

| id | Rodzaj | Generator | Wersja | Spec | Stan | Master (tr.) | Hero (tr.) | Wyjście (poza repo) | W grze |
|---|---|---|---|---|---|---|---|---|---|
| reel_spin_3000_bench | kołowrotek, przedni hamulec, 3000, 5,2:1 | reel_spinning | 0.1.0 | `tools/equipment_factory/specs/reel_spin_3000_bench.json` | prototyp: geometria i rendery, brak bake'a i LOD1–3 | 909 250 | 179 993 | `X:\Gra\equipment-factory-builds\reel_spin_3000_bench\` | nie |
| reel_spin_3000_bench (V0.2) | kołowrotek, przedni hamulec, 3000, 5,2:1 | reel_front_cad | 0.2.0 | `tools/equipment_factory/specs/reel_spin_3000_v02.json` | geometria B-rep + clay; niezaakceptowana; bez materiałów, LOD i eksportu do gry | ~0,6 mln (teselacja clay) | — | `X:\Gra\equipment-factory-builds\v02\` | nie |
| rod_spin_270_bench | wędka spinningowa 270 cm, 10–30 g, Fast, 2 sekcje | rod (brak) | — | — | tylko specyfikacja | — | — | — | nie |

Marki i modele są wymyślone (KAMINARI RAIDEN), wszystkie wymiary to (S)/(P). Wyjścia buildów nie są w repozytorium: odtwarza je `build.py` ze specu.

## Przynęty na haczyk (generator bait v0.1.0, 2026-12-09)

Wszystko to prototypy: rendery i GLB LOD0 są zrobione, użytkownik ich jeszcze nie ocenił, a w grze nic nie jest podpięte. Specyfikacje leżą w `tools/equipment_factory/specs/`, a wyjścia w `X:\Gra\equipment-factory-builds\bait\<id>\`.

| id | Rodzaj | Haczyk | Spec | Przynęta LOD0 (tr.) | Haczyk LOD0 (tr.) | W grze |
|---|---|---|---|---|---|---|
| hook_* (8 szt.) | haczyki #16, #12, #10 ×2, #6, #4, #2, 1/0 (B-rep) | — | `bait_hooks.json` | — | 3,3–5,7 tys. (master 39–66 tys.) | nie |
| bait_rosowka_threaded | rosówka nawleczona | baitholder #4 | `bait_rosowka_threaded.json` | 4 000 | 4 012 | nie |
| bait_maggots_3 | 3 czerwie | sode #16 | `bait_maggots_3.json` | 3 316 | 3 302 | nie |
| bait_corn_2 | 2 ziarna kukurydzy | chinu #10 | `bait_corn_2.json` | 3 000 | 3 572 | nie |
| bait_boilie_hair | kulka 15 mm na włosie | iseama #6 | `bait_boilie_hair.json` | 3 497 | 3 276 | nie |
| bait_bread_flake | płatek chleba | chinu spade #10 | `bait_bread_flake.json` | 3 500 | 5 668 | nie |
| bait_livebait_ukleja | ukleja 90 mm przez wargę | livebait #2 | `bait_livebait_ukleja.json` | 30 000 (model ukleji z gry) | 4 660 | nie |

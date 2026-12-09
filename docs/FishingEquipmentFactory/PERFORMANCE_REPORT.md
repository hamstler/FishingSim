# Wydajność i budżety

Pomiary z `stats.json` i `<id>.json` buildu z 2026-12-09. Czasy: Blender 5.3 bez okna, RTX 3080.

## Rodziny z katalogu, etap 1 (2026-12-09)

Budowa B-rep: `cad/build_family.py`, python 3.12 + build123d 0.14, CPU dzielone z innymi sesjami. GLB do gry: `cad/family_game.py`, L0/L1/L2 teselowane z B-rep. Budżety ze specu: hero 180 000, lod1 70 000, lod2 20 000. Gdy poziom nie mieści się w budżecie, tolerancja cięciwy rośnie (×1,6 na krok, kąt ×1,25), a liczba kroków jest zapisana w `<id>.json` (`levels[].coarsened`).

| Model | Części | Wymiary (mm) | Skala bazy | Budowa (s) | Teselacja master (tr.) | L0 | L1 | L2 | Cięciwa L0 (mm) | GLB (MB) |
|---|---|---|---|---|---|---|---|---|---|---|
| R001 C2500S | 15 | 99,3 × 93,8 × 98,4 | 0,917 | 327 | 1 190 262 | 162 191 | 69 834 | 18 224 | 0,08 | 6,9 |
| R001 4000 | 15 | 116,6 × 116,8 × 116,2 | 1,083 | 335 | 1 278 939 | 116 340 | 49 634 | 18 946 | 0,128 | 5,2 |
| R018 2500 | 17 | 103,4 × 107,9 × 100,8 | 0,940 | 438 | 1 308 564 | 118 906 | 52 432 | 18 426 | 0,128 | 5,5 |
| R018 4000 | 17 | 115,0 × 122,0 × 111,1 | 1,035 | 439 | 1 224 009 | 126 858 | 54 242 | 19 048 | 0,128 | 5,7 |
| R054 5000C | 15 | 162,8 × 185,6 × 151,1 | 1,408 | 330 | 1 094 564 | 141 801 | 60 365 | 17 945 | 0,128 | 6,1 |
| R034 200 | 12 | 96,5 × 102,4 × 58,0 | 1 | 18 | 629 487 | 141 507 | 39 475 | 17 427 | 0,05 | 5,4 |
| R031 200 | 12 | 78,2 × 89,6 × 61,2 | 1 | 28 | 636 531 | 128 949 | 42 357 | 16 871 | 0,05 | 5,2 |
| R031 100 | 12 | 74,8 × 81,5 × 56,2 | 1 | 20 | 649 069 | 127 516 | 42 585 | 16 519 | 0,05 | 5,1 |
| R083 1002 | 7 | 48,3 × 122,0 × 126,8 | 1 | 52 | 790 688 | 142 812 | 36 126 | 13 124 | 0,05 | 4,9 |
| R083 463 | 7 | 55,2 × 124,0 × 128,8 | 1 | 49 | 774 442 | 149 316 | 33 318 | 11 572 | 0,05 | 4,9 |

- Wszystkie poziomy mieszczą się w budżetach.
- Kołowrotki z generatora V0.4.1 (spinning, wolny bieg, big pit) przy 0,05 mm dają 200–300 tys. trójkątów w L0, więc tolerancja rośnie automatycznie do 0,08–0,128 mm. To ten sam powód, dla którego benchmark V0.5 ma L0 246 tys.: gęste radełko pokrętła hamulca i żebra.
  - Lepszy podział: wagi według widoczności, czyli gałka, rolka i krawędź szpuli dokładniej niż spód korpusu (jak w uwagach do benchmarku).
- Wymiary (X × Y × Z) są w ramce generatora. Spinning: X w poprzek z korbką, Y wzdłuż osi szpuli, Z w pionie od kabłąka do stopki. Multiplikatory i centerpin: X wzdłuż osi szpuli, Y do przodu, Z ku stopce.
- GLB bez tekstur (kolory z palety specu jako materiały, kind/colour/roughness w json). Nie ma bake'a AO ani UV.
- W grze nic nie było mierzone, bo modele nie są podpięte.
- Spinningi są szersze niż w pierwszym przebiegu (X o 6–35 mm), bo ramię korbki jest odgięte na zewnątrz, a pałąk kabłąka szerszy (CHANGELOG, etap 1).
- Kontrola kolizji (`family_qa.py`, pełna, CPU dzielone z budową wędek innej sesji): spinning 8–12 min, multiplikator do 19 min. Partie po etapie 1 biegną z `--batch` (bez par z tej samej grupy ruchomej), ok. połowy tego czasu.

## reel_spin_3000_bench

| Część | Master (trójkąty) | Hero GLB (trójkąty) |
|---|---|---|
| Body | 508 228 | 72 000 |
| Line | 205 936 (rdzeń + pasma plecionki) | 1 536 (rdzeń; pasma idą do normal mapy) |
| DragKnob | 74 632 | 40 728 |
| Spool | 49 574 | 27 053 |
| Rotor | 29 684 | 16 198 |
| Bail | 20 288 | 11 070 |
| Knob | 10 688 | 5 832 |
| Crank | 5 740 | 3 132 |
| Roller | 4 480 | 2 444 |
| **Razem** | **909 250** | **179 993** (budżet hero 180 000) |

- Budowa mastera: 8,9 s. Rendery 14 ujęć: ok. 30 s. Eksport GLB: ok. 12 s. GLB: 4,1 MB (bez tekstur).
- Podział budżetu hero jest dziś prosty: korpus dostaje do 40 %, reszta proporcjonalnie, a części poniżej 3000 trójkątów zostają całe. Pokrętło hamulca (40,7 tys.) jest przeważone. Następny krok: wagi według widoczności z pierwszej osoby (gałka, rolka, krawędź szpuli i kabłąk ważniejsze niż spód korpusu).
- LOD1–3 (70k / 20k / 4k) jeszcze nie powstają.
- W grze nie było jeszcze pomiaru (model niepodpięty). Dla porównania: dzisiejsze kołowrotki Meshy mają 0,54–0,8 mln trójkątów, więc hero 180 tys. to 3–4× mniej.

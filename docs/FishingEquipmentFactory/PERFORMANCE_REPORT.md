# Wydajność i budżety

Pomiary z `stats.json` i `<id>.json` buildu z 2026-12-09. Czasy: Blender 5.3 bez okna, RTX 3080.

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

## rod_spin_270_bench V0.3 (wędka)

Build ok. 205 s (przelotki z omotką i żywicą ok. 160 s). Pełny zestaw renderów clay ok. 5 min.

| Węzeł GLB hero | Trójkąty |
|---|---|
| Handle | 34 064 |
| Seg0 | 1 951 |
| Seg1 | 168 |
| Seg2 | 5 654 |
| Seg3 | 1 054 |
| Seg4 | 5 923 |
| Seg5 | 4 457 |
| Seg6 | 4 674 |
| Seg7 | 4 164 |
| Seg8 | 8 275 |
| Seg9 | 6 909 |
| **Razem hero** | **77 293** (budżet 80 000) |

| Poziom | Trójkąty | Budżet | Plik |
|---|---|---|---|
| hero | 77 293 | 80 000 | 2,3 MB |
| LOD1 | 17 996 | 20 000 | 0,67 MB |
| LOD2 | 5 821 | 6 000 | 0,23 MB |
| LOD3 | 1 332 | 1 500 | 0,06 MB |

- Master: 4 684 770 trójkątów. Pliki są bez tekstur, ale teraz z normalnymi.
- Normalne: hero i części mają normalne z powierzchni B-rep. Teselowane bryły LOD1–3 dostają normalne uśrednione po zespawaniu (kąt załamania 40°). Długie, cienkie trójkąty grubej siatki OCC cieniowały się z normalnymi powierzchni w smugi (dolna rękojeść i uchwyt na LOD1).
- LOD2–3 mieszczą się w budżecie dzięki rękojeściom z profilu toczenia (12 i 10 segmentów).
- Pułapka: `BRepMesh_IncrementalMesh` trzeba wołać z ugięciem względnym (`True`), jak robi build123d. Z bezwzględnym hero miał 173 tys. trójkątów.
- W grze nadal nie było pomiaru.

## rod_spin_270_bench V0.2 (wędka)

Build ~110–170 s (przelotki z pasa ~40–50 s). Rendery clay: pełny zestaw z arkuszem LOD ok. 4 min.

| Węzeł GLB hero | Trójkąty |
|---|---|
| Handle | 34 064 |
| Seg0 | 2 240 |
| Seg1 | 168 |
| Seg2 | 5 186 |
| Seg3 | 1 054 |
| Seg4 | 5 644 |
| Seg5 | 4 053 |
| Seg6 | 4 373 |
| Seg7 | 4 078 |
| Seg8 | 8 049 |
| Seg9 | 7 191 |
| **Razem hero** | **75 926** (budżet 80 000) |

| Poziom | Trójkąty | Budżet | Plik | Co pominięte |
|---|---|---|---|---|
| hero | 75 926 | 80 000 | 2,4 MB | nic |
| LOD1 | 18 149 | 20 000 | 0,68 MB | gwint, logo, paski omotek, klin żywicy, zaczep; korpus uchwytu i nakrętka uproszczone |
| LOD2 | 7 855 | 6 000 (**+31 %**) | 0,29 MB | jak wyżej + wkłady, ozdobne pierścienie, omotki, ramy przelotek 4–7 |
| LOD3 | 3 058 | 2 500 (**+22 %**) | 0,11 MB | jak wyżej + wszystkie przelotki, szczytowa, nakrętka, kaptury |

- Master: 4 534 890 trójkątów. Rozmiary plików bez tekstur.
- LOD2 i LOD3 przekraczają budżet przez rękojeści. Przy grubszej tolerancji OCC tnie stożkowe płaty skośnie i powstają zagniecenia, więc rękojeści dostały drobniejsze nadpisania. Naprawa w V0.3: rękojeści LOD2–3 budowane z profilu.
- W grze nadal nie było pomiaru.

## rod_spin_270_bench V0.1 (wędka)

Build B-rep ~80 s (venv, build123d/OCCT). Rendery clay: pełny zestaw ok. 3 min (Blender 5.3 bez okna, 96 spp).

| Węzeł GLB gry | Trójkąty |
|---|---|
| Handle (rękojeść, uchwyt, zaślepka) | 39 694 |
| Seg0 (przelotka 0, zaczep, blank) | 3 770 |
| Seg1 | 168 |
| Seg2 | 7 132 |
| Seg3 | 1 364 |
| Seg4 | 7 810 |
| Seg5 | 6 610 |
| Seg6 (nasuwka) | 4 590 |
| Seg7 | 5 449 |
| Seg8 | 10 118 |
| Seg9 (szczytowa) | 9 081 |
| **Razem** | **95 668** (budżet hero 80 000: **+20 %**) |

- Master: 4 324 721 trójkątów. GLB gry: 3,1 MB bez tekstur.
- Największe części: SeatThread 8 232 (w większości ukryty pod nakrętką), SeatBody 6 370, ramy przelotek 2,6–4,2 tys. każda, Nut 4 084, kaptury 3,7–4,1 tys.
- Odchudzenie w V0.2: gwint tylko w widocznym odcinku, grubsza teselacja ram małych przelotek. LOD1–3 (20k / 6k / 1,5k) jeszcze nie powstają.
- W grze nie było pomiaru (model niepodpięty). Dla porównania: wędki Meshy w grze mają 58–120 tys. trójkątów.

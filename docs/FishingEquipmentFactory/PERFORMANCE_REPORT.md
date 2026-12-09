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

## Katalog wędek V0.4 (198 wędek, 2026-12-09)

Budowa `rod_catalog_build.py … --no-master`: GLB gry + LOD1–3, bez brył części. Kolejka ciężkich zadań, 13 grup po 16 wędek, 8 równolegle, ok. 4 h zegarowo. Wyniki w `X:\Gra\equipment-factory-builds\rod_catalog\` (712 MB z częściami pośrednimi).

| Rodzina | Wędek | Hero (tr.) min–maks | LOD1 | LOD2 | LOD3 | GLB hero (MB) | Czas budowy (s) |
|---|---|---|---|---|---|---|---|
| boat | 3 | 64989–69223 | 16049–17336 | 7269–7805 | 1090–1192 | 1.9–2.1 | 216–262 |
| bolo | 12 | 61097–89632 | 12417–18775 | 4161–5211 | 954–1480 | 1.8–2.6 | 172–1172 |
| bottom | 3 | 74428–78016 | 16654–17673 | 5521–5591 | 1100–1172 | 2.2–2.3 | 275–302 |
| carp | 30 | 58218–67629 | 12374–14947 | 6205–7383 | 1090–1302 | 1.7–2.0 | 164–300 |
| catfish | 9 | 70780–82675 | 17607–21661 | 7789–8985 | 1090–1182 | 2.1–2.5 | 283–723 |
| feeder | 23 | 78904–95353 | 19006–24486 | 6147–9513 | 1112–1372 | 2.4–2.8 | 299–592 |
| float_wood | 3 | 70099–80531 | 14327–16786 | 4399–4933 | 1110–1172 | 2.1–2.4 | 291–707 |
| jerk | 5 | 67050–71788 | 15965–17785 | 7085–7835 | 984–1162 | 2.0–2.1 | 303–508 |
| match | 18 | 94073–106230 | 21244–24488 | 5571–6277 | 1178–1330 | 2.8–3.1 | 314–1112 |
| picker | 6 | 75424–81017 | 17792–19003 | 5455–5575 | 1108–1128 | 2.2–2.4 | 348–444 |
| sea_spin | 5 | 73157–79825 | 16963–20463 | 5893–8797 | 1090–1172 | 2.2–2.4 | 329–508 |
| specimen | 8 | 65421–69775 | 14577–16317 | 6603–7223 | 1120–1152 | 2.0–2.1 | 196–649 |
| spin | 23 | 67780–78451 | 15211–17823 | 4773–5739 | 988–1342 | 2.0–2.3 | 192–631 |
| spin_finesse | 6 | 70316–77400 | 14783–16451 | 4787–5197 | 1264–1346 | 2.1–2.3 | 268–341 |
| spin_heavy | 8 | 71144–79641 | 16369–18146 | 7039–7695 | 1090–1332 | 2.1–2.4 | 202–494 |
| spin_light | 6 | 70502–75664 | 14741–16238 | 4731–5169 | 1268–1336 | 2.1–2.2 | 185–344 |
| spin_ul | 9 | 69431–74972 | 14546–16264 | 4603–5149 | 1228–1314 | 2.1–2.2 | 154–666 |
| spod | 7 | 68073–69805 | 16820–17378 | 7549–7707 | 1090–1162 | 2.0–2.1 | 238–283 |
| surf | 5 | 71644–78523 | 16414–18577 | 7513–8197 | 1208–1352 | 2.1–2.3 | 191–440 |
| tele_float | 6 | 58842–69919 | 11771–14062 | 4141–4409 | 964–1210 | 1.8–2.1 | 324–440 |
| trout_area | 3 | 73401–74936 | 15815–16031 | 4505–4575 | 1234–1306 | 2.2–2.2 | 159–257 |
| **razem** | 198 | 58218–106230 | 11771–24488 | 4141–9513 | 954–1480 | 1.7–3.1 | 154–1172 |

zbudowane 198 / 198, brak: —; przelotki przesunięte z łączeń: 42 wędek
łącznie GLB hero 443 MB, suma czasu 20.2 h CPU

Budżety (ROD_GENERATOR_SPEC.md: hero 80 tys., LOD1 20 tys., LOD2 6 tys., LOD3 2,5 tys.):
- **Hero.** Spinningi, karpiówki, teleskopy, spody i surfy mieszczą się w budżecie (58–80 tys.). Ponad budżetem są:
  - odległościówki (match) z 13–14 przelotkami: 94–106 tys.;
  - feedery: do 95 tys. (szczytówka i 10–11 przelotek);
  - długie bolonki: do 90 tys.
- **LOD1** do 24,5 tys. (match, feeder). **LOD2** do 9,5 tys. (feeder, sum). **LOD3** zawsze ≤ 1,5 tys.
- Koszt rośnie z liczbą przelotek: każda ma ramę, wkładkę, dwie omotki i klin żywicy. Następny krok dla długich wędek: w hero drobne przelotki szczytowe z grubszą tolerancją, w LOD1 omotki bez żywicy.

**Regresja benchmarku** (`rod_spin_270_bench` z generatorem V0.4):
- punkty montażowe i pozycje przelotek identyczne z V0.3 (różnica 0,0000 mm);
- trójkąty: hero 77 053 (V0.3: 77 293), LOD1 17 786 (17 996), LOD2 5 657 (5 821), LOD3 1 332 (1 332);
- różnice wynikają z teselacji: początek zaokrąglenia tulejki przelotki szczytowej przesunięty o 0,04 mm, plus nowy kod omotek łączeń.

**Niestabilność OCC:**
- Ten sam loft albo ta sama operacja logiczna raz się udaje, a raz nie. Zdarza się błąd, zawieszenie (40 min) albo awaria natywna 0xC0000005.
- Przypadki w budowie wsadowej:
  - przelotka szczytowa rozmiaru 10: zawieszenie albo pusty kształt. Usunięte geometrycznie, bo dwie ścianki leżały w jednej płaszczyźnie;
  - omotka zaczepu: zaczep przesuwa się o kilka mm i próbuje znowu;
  - awaria natywna przy teselacji (waggler 4,20 m, harbour 3,30 m): ponowiona budowa przeszła.
- `rod_catalog_build.py` daje każdej budowie 1500 s i drugą próbę. Na koniec wszystkie 198 wędek zbudowane, jedna (surf 4,20 m) za drugim razem.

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

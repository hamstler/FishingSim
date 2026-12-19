# Wydajność i budżety

Pomiary z `stats.json` i `<id>.json` buildu z 2026-12-09. Czasy: Blender 5.3 bez okna, RTX 3080.

## Rodziny z katalogu, partia 3 (2026-12-10)

Dwanaście nowych rozmiarów (`family_batch.sh partia_3`, 2 zadania w kolejce naraz, pierwszy model gotowy 08:59, ostatni 11:54, przy pracy innych sesji). Zestawienie: `renders/partia_3/report.md` w katalogu buildów. Wszystkie przechodzą progi, żaden krok nie wymagał powtórki.

| Model | Rodzina | Części | L0 | L1 | L2 | GLB (MB) | Kontrola (min) |
|---|---|---|---|---|---|---|---|
| R009 C2000S | spinning | 15 | 171 132 | 68 490 | 18 258 | 7,1 | 18,6 |
| R081 1000 | spinning | 15 | 164 756 | 68 070 | 18 336 | 6,9 | 21,1 |
| R081 8000 | spinning | 15 | 128 166 | 56 442 | 17 500 | 5,6 | 23,8 |
| R058 2508QD | feeder | 15 | 169 498 | 47 986 | 18 464 | 6,5 | 18,7 |
| R072 55F | feeder | 15 | 119 992 | 50 750 | 19 430 | 5,3 | 21,7 |
| R024 Spod | big pit | 15 | 155 355 | 67 491 | 18 957 | 6,6 | 11,7 |
| R053 45 SCW | big pit | 15 | 141 845 | 60 393 | 17 967 | 6,1 | 10,7 |
| R074 60 | big pit | 15 | 147 295 | 64 239 | 18 603 | 6,3 | 11,2 |
| R094 ABF-500 | wolny bieg | 17 | 170 072 | 48 130 | 18 152 | 6,7 | 23,8 |
| R094 ABF-8000 | wolny bieg | 17 | 143 312 | 63 916 | 18 382 | 6,4 | 26,1 |
| R015 12000 | wolny bieg | 17 | 151 510 | 66 354 | 18 914 | 6,7 | 22,2 |
| R051 LT2500 | wolny bieg | 17 | 123 034 | 52 106 | 18 896 | 5,6 | 23,4 |

- Wszystkie poziomy w budżetach (180 000 / 70 000 / 20 000). Najbliżej L0 jest R009 C2000S (171 tys.), L1 też R009 (68,5 tys.).
- Kontrola: big pity 11–12 min, spinning i feeder 19–24 min, wolny bieg 22–26 min. Punkty chwytu dochodzą do eksportu GLB w kilka sekund.

## Rodziny z katalogu, partia 2 (2026-12-10)

Dziesięć nowych rozmiarów (partie 2, 2b, 2c) i przebudowa pięciu modeli etapu 1. Zestawienie wszystkich 20: `renders/etap2/report.md` w katalogu buildów (`family_batch_report.py etap2`). Wszystkie przechodzą progi.

| Model | Części | Skala bazy | L0 | L1 | L2 | Cięciwa L0/L1/L2 (mm) | GLB (MB) | Kontrola (min) |
|---|---|---|---|---|---|---|---|---|
| R001 1000 | 15 | 0,831 | 158 082 | 63 506 | 17 982 | 0,08 / 0,2 / 1,28 | 6,6 | 20,7 |
| R006 500 | 15 | 0,823 | 151 637 | 66 568 | 18 066 | 0,08 / 0,2 / 1,28 | 6,6 | 22,9 |
| R070 500 | 15 | 0,756 | 146 695 | 62 508 | 17 120 | 0,08 / 0,2 / 1,28 | 6,3 | 20,9 |
| R028 4000 | 15 | 1,058 | 174 172 | 49 302 | 18 988 | 0,08 / 0,32 / 1,28 | 6,7 | 23,2 |
| R044 8000-H | 15 | 1,279 | 131 580 | 55 972 | 17 310 | 0,128 / 0,32 / 2,05 | 5,7 | 23,9 |
| R061 25QD | 15 | 1,354 | 137 030 | 58 396 | 17 846 | 0,128 / 0,32 / 2,05 | 5,9 | 19,0 |
| R022 14000 | 15 | 1,588 | 143 427 | 65 057 | 18 731 | 0,128 / 0,32 / 2,05 | 6,3 | 14,2 |
| R014 Big | 17 | 1,585 | 166 588 | 48 589 | 19 423 | 0,128 / 0,51 / 3,28 | 6,6 | 21,0 |
| R057 14000 | 17 | 1,440 | 162 133 | 67 380 | 18 936 | 0,128 / 0,32 / 3,28 | 6,9 | 29,3 |
| R073 10000 | 17 | 1,375 | 149 966 | 66 578 | 18 660 | 0,128 / 0,32 / 3,28 | 6,6 | 42,3 |

- Wszystkie poziomy mieszczą się w budżetach. Najbliżej L0 jest R028 4000 (174 tys. ze 180 tys.), a L1 R001 C2500S (69,5 tys. z 70 tys.).
- L2 dużych kołowrotków potrzebuje cięciwy 2–3,3 mm, więc z bliska jest kanciasty. Przy odległości, z której gra pokazuje L2, to wystarcza, ale w grze tego nie sprawdzałem.
- **Czas kontroli** (`family_qa.py --batch`, do 3 zadań w kolejce naraz):
  - spinning 14–29 min, a wolny bieg R073 42 min;
  - multiplikator 15–39 min, centerpin 16–25 min.
  - Najdłużej trwa boolean przy obrocie rotora: w R006 34 sprawdzenia trwały 824 s z 1372 s całej kontroli.
  - Gęsty pomiar po poprawce wyboru trójkątów trwa 1–8 s na ruch u spinningu i do 370 s przy obrocie szpuli multiplikatora.
  - Czasy rosną, gdy na maszynie biegną zadania innych sesji, i są o 30–60 % dłuższe niż w etapie 1.
- **Budowa**: 3–7 min na spinning (17 części z wolnym biegiem). Losowe awarie (segfault OCC, cichy zgon eksportu GLB) wymagały powtórki w czterech modelach partii 2: R014 i R070 (budowa lub kontrola), R006 (kontrola, segfault) i R057 (GLB). Każda powtórka przeszła bez zmian w kodzie.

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

## Katalog wędek V0.5: materiały (2026-12-10)

- **Trójkąty bez zmian** (UV nie dodaje trójkątów). Po przebudowie 23 wędek z poprawką LOD2: 0 ponad budżetem na każdym poziomie, maks. hero 79 951, LOD2 ≤ 6 000.
- **Wierzchołki i rozmiar GLB.** UV (2 float) + tangent (4 float) na wierzchołek oraz wierzchołki dzielone na szwach i zmianach rzutu: GLB hero razem 423 → 705 MB (+67 %). W grze to dane wierzchołków GPU, ok. 1,4–3,6 MB na wędkę hero.
- **Tekstury.** 15 rodzajów, 45 plików PNG, 43 MB na dysku, wspólne dla całego katalogu. W pamięci GPU po kompresji BC7/BC5 z mipmapami (S): korek 16,8 MB (2048²), pozostałe 1–4,2 MB, razem 66 MB; jedna wędka korzysta z 5–8 rodzajów (np. korek + blank + nić + uchwyt + aluminium + rama + guma ≈ 35 MB, wspólne z innymi wędkami).
- **Czas.** Malowanie wszystkich tekstur ok. 75 s (numpy, 1 rdzeń). `rod_uv.py` i QA działają na gotowych GLB bez OCC (bez przebudowy brył).
- **QA materiałów.** 792 GLB, 0 błędów. Rozciągnięcie tekseli p99 na GLB: mediana 1,77. Najgorszy przypadek: jedna omotka (`rod_method_360`, Seg6) z p99 15 na 0,12 % swojej powierzchni (drzazgi na końcu omotki), szczyty długich wędek do 3,6 (zwężenie w obrębie jednej sekcji).
- **Fps.** Nie mierzone (wędki nie są podpięte w Unity).
- **V0.5.1, gatunki korka.** 4 nowe rodzaje: flor i burl po 2048 px (21 i 23 MB PNG, po ok. 16,8 MB w GPU), aglomerat i gumokorek po 1024 px (po ok. 5,5 MB PNG, 4,2 MB w GPU). Wszystkie tekstury razem 96 MB PNG, ok. 108 MB w GPU, gdyby wczytać wszystkie naraz. Jedna wędka używa najwyżej dwóch rodzajów korka. Trójkąty bez zmian (podział siatki korka nie dodaje trójkątów, tylko jeden prymityw na drugi gatunek).

## Katalog wędek V0.4.1: budżety (2026-12-09)

Po V0.4 budżet przekraczały 122 wędki. `rod_build.fit_budgets` dopasowuje teraz każdy poziom, który go przekracza: zgrubia tylko tor przelotek, a rękojeść, uchwyt i blank zostają bez zmian (opis w ROD_GENERATOR_SPEC.md, V0.4.1). Przebudowane zostały te 122 wędki: 3 strumienie kolejki, po 5 budów w każdym, ok. 2 h zegarowo. Wszystkie budowy przeszły, żadna nie potrzebowała drugiej próby. Pozostałe 76 wędek było w budżecie, więc ich siatki są identyczne jak w V0.4.

| Rodzina | Wędek | Hero (tr.) min–maks | LOD1 | LOD2 | LOD3 | GLB hero (MB) | Czas budowy (s) |
|---|---|---|---|---|---|---|---|
| boat | 3 | 63903–69049 | 15837–17138 | 5851–5993 | 1090–1192 | 1.9–2.1 | 429–497 |
| bolo | 12 | 61097–75436 | 12417–18553 | 4161–5091 | 954–1480 | 1.8–2.2 | 172–1340 |
| bottom | 3 | 74428–78016 | 16654–17673 | 5521–5591 | 1100–1172 | 2.2–2.3 | 275–302 |
| carp | 30 | 57598–66713 | 12162–14669 | 5789–5997 | 1090–1302 | 1.7–2.0 | 456–639 |
| catfish | 9 | 69946–77967 | 17393–19931 | 5801–5953 | 1090–1182 | 2.1–2.3 | 309–901 |
| feeder | 23 | 71603–78904 | 18275–19842 | 5663–5995 | 1112–1372 | 2.2–2.4 | 490–1117 |
| float_wood | 3 | 70099–79901 | 14327–16632 | 4399–4923 | 1110–1172 | 2.1–2.3 | 470–707 |
| jerk | 5 | 67050–72902 | 15965–18013 | 5663–5873 | 984–1162 | 2.0–2.2 | 274–636 |
| match | 18 | 76564–79951 | 18839–19965 | 5571–5981 | 1178–1330 | 2.3–2.4 | 586–1442 |
| picker | 6 | 73901–79497 | 17792–18717 | 5401–5575 | 1108–1128 | 2.2–2.4 | 348–775 |
| sea_spin | 5 | 73157–79575 | 16963–19810 | 5893–5984 | 1090–1172 | 2.2–2.4 | 334–782 |
| specimen | 8 | 65421–69263 | 14577–16099 | 5717–5979 | 1120–1152 | 2.0–2.1 | 277–711 |
| spin | 23 | 67780–78451 | 15211–17823 | 4773–5739 | 988–1342 | 2.0–2.3 | 192–631 |
| spin_finesse | 6 | 70316–77400 | 14783–16451 | 4787–5197 | 1264–1346 | 2.1–2.3 | 268–341 |
| spin_heavy | 8 | 70960–79641 | 16209–18146 | 5761–5985 | 1090–1332 | 2.1–2.4 | 404–842 |
| spin_light | 6 | 70502–75664 | 14741–16238 | 4731–5169 | 1268–1336 | 2.1–2.2 | 185–344 |
| spin_ul | 9 | 69431–74972 | 14546–16264 | 4603–5149 | 1228–1314 | 2.1–2.2 | 154–666 |
| spod | 7 | 67103–69079 | 16588–17180 | 5797–5997 | 1090–1162 | 2.0–2.1 | 472–697 |
| surf | 5 | 71644–77560 | 16414–18417 | 5783–5993 | 1208–1352 | 2.1–2.3 | 551–815 |
| tele_float | 6 | 58842–69919 | 11771–14062 | 4141–4409 | 964–1210 | 1.8–2.1 | 324–440 |
| trout_area | 3 | 73401–74936 | 15815–16031 | 4505–4575 | 1234–1306 | 2.2–2.2 | 159–257 |
| **razem** | 198 | 57598–79951 | 11771–19965 | 4141–5997 | 954–1480 | 1.7–2.4 | 154–1442 |

zbudowane 198 / 198, brak: —; przelotki przesunięte z łączeń: 42 wędek
ponad budżetem (hero 80000, lod1 20000, lod2 6000, lod3 1500): hero 0, lod1 0, lod2 0, lod3 0; dopasowane zgrubieniem przelotek: hero 44, lod1 36, lod2 109, lod3 0; z pominiętymi częściami: 23 wędek
łącznie GLB hero 423 MB, suma czasu 30.7 h CPU

**Wynik:**
- Żaden poziom nie przekracza budżetu. Hero ma najwyżej 79 951 trójkątów, LOD1 19 965, LOD2 5 997, LOD3 1 480.
- Zgrubienie przelotek objęło: hero w 44 wędkach, LOD1 w 36, LOD2 w 109.
- Części pominięte tylko na LOD2: 35 ram w 23 wędkach, najczęściej rama przelotki szczytowej, w kilku wędkach też 1–4 najdalsze ramy (mocne feedery rzeczne, pilkery, big bait, sumowe). Na LOD2 przelotka ma kilka pikseli, ale brak szczytówki na końcu wędki to świadome uproszczenie (P). Lepsza kolejność, czyli najpierw ramy pośrednie, a szczytówka na końcu, jest w następnych krokach.
- GLB hero łącznie: 423 MB (było 443 MB).

Koszt budowy: dopasowanie teseluje części toru przelotek przy kolejnych krokach m. Wynik każdego kroku trafia do pamięci podręcznej, a budowa używa tych samych siatek. Na wędkę wychodzi ok. 40 s więcej (pomiar na 3 wędkach przy jednakowym obciążeniu). Większe czasy w tabeli wynikają głównie z 15 budów naraz.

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

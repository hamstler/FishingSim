# Project Precision: stan projektu

## Pauza partii 4 (2026-12-10, około 12:25)

Decyzja użytkownika (przez sesję „Dostęp”): kolejka idzie najpierw do wędkarza, partia 4 stoi do sygnału.
- Pętla `family_batch.sh partia_4` zatrzymana, oczekujące zadanie (budowa R025) anulowane; dokończona tylko kontrola R017, która już trwała.
- Gotowe w całości: R023 14000 (B-rep, GLB z punktami chwytu, kontrola, render). R017 FB 4000: B-rep, GLB i kontrola, bez renderu.
- Nie zaczęte: R025, R026, R027 (big pity 14000), R052 5000C, R055 5000LD, R019 FB 2500, R016 OC 6000, R056 LT 2500, R029 C3000, R059 4000C.

Wznowienie: to samo polecenie co przy starcie partii. Skrypt pomija gotowe kroki (`parts.json`, `qa.json`, GLB, render `*_q34.png`), więc dobuduje tylko brakujące i na końcu napisze raport całej partii:

```
cd tools/equipment_factory; S=specs/reels
JOBS=2 bash cad/family_batch.sh partia_4 X:/Gra/equipment-factory-builds/family   $S/reel_r017_fjordline_bieg_fb_4000.json $S/reel_r023_kaminari_dal_14000.json $S/reel_r025_ironwood_dal_14000.json   $S/reel_r026_ostoja_dal_14000.json $S/reel_r027_ostoja_dal_lite_14000.json $S/reel_r052_hokuto_rozlewisko_45_5000c.json   $S/reel_r055_borealis_rozlewisko_35_35_5000ld.json $S/reel_r019_ostoja_luz_fb_2500.json $S/reel_r016_ostoja_karp_oc_6000.json   $S/reel_r056_borealis_bieg_lt_2500.json $S/reel_r029_fjordline_nurt_c3000.json $S/reel_r059_fjordline_koszyk_4000_c.json   > X:/Gra/equipment-factory-builds/family/logs/partia_4.log 2>&1
```

Uwaga: wyniki R017 i R023 sprawdzi dopiero raport po wznowieniu (`family_batch_report.py`).

## Stan na 2026-12-10, rodziny kołowrotków z katalogu, partia 3

Zrobione:
- 12 nowych rozmiarów: spinning R009 C2000S, R081 1000 i 8000; feeder R058 2508QD, R072 55F; big pit R024 Spod, R053 45 SCW, R074 60; wolny bieg R094 ABF-500 i ABF-8000, R015 12000, R051 LT2500. Razem 32 modele tej sesji (22 nowe rozmiary i 10 z etapu 1).
- Wszystkie 12 przechodzą progi, w tym nową bramkę punktów chwytu (`cad/reel_grip.py`, 0,5 mm). Zestawienie: `renders/partia_3/report.md`; luzy w VISUAL_QA (partia 3).
- Punkty chwytu ma każdy GLB tej sesji (28 z etapu 1 i 2 oraz 12 z partii 3). Sesja reel-build-2 przyjęła ten format (`cad/closed_grip.py`).
- Gałąź scalona z graphics-overhaul (35b2ecf).

Uczciwie, słabe punkty:
- Pojemność bębna dużych rozmiarów za mała: R081 8000 ok. 57 %, R094 ABF-8000 ok. 80 % (przeliczone z funtów; raport porównuje tylko pojemność w mm).
- Rozmiary jednej serii mają te same proporcje korpusu.
- Reszta jak w partii 2.

Dalej:
- reszta spinningów, feederów, wolnego biegu i big pitów partiami (175 specyfikacji);
- potem generator tylnego hamulca.

## Stan na 2026-12-10, rodziny kołowrotków z katalogu, partia 2

Zrobione:
- 10 nowych rozmiarów z 197 specyfikacji:
  - spinning R001 1000, R006 500, R070 500, R028 4000, R044 8000-H;
  - feeder R061 25QD;
  - big pit R022 14000;
  - wolny bieg R014 Big, R057 14000, R073 10000.
- Przebudowane spinningi z etapu 1.
- Wszystkie 20 modeli przechodzi automatyczne progi: 0 kolizji w ruchu i w spoczynku między grupami ruchomymi, gęsty luz ≥ 0,1 mm, LOD w budżecie, render. Zestawienie: `renders/etap2/report.md` w katalogu buildów; luzy w VISUAL_QA (partia 2).
- **Korekta etapu 1**: „0 kolizji w ruchu” było niepełne, bo `family_qa.py` przez błąd pętli nie porównywał części par. Po naprawie i nowym gęstym pomiarze wyszły:
  - otarcie rotora o korpus (wada V0.4.1);
  - dźwignia wolnego biegu 0,02 mm od korpusu;
  - koniec drutu kabłąka big pita;
  - nakrętka centerpina 0,09 mm od bębna.
  Wszystkie są poprawione w plikach rodzin; moduły V0.4.1 bez zmian.
- `family_batch.sh`: budowa i GLB z kontrolą to osobne zadania w kolejce, z jedną powtórką kroku, który padnie.

Uczciwie, słabe punkty (dochodzą do tych z etapu 1):
- Najciaśniejsze miejsca leżą tuż nad progiem: R031 100 0,101 mm (z B-rep 0,235) i R070 500 0,109 mm.
- Pojemność bębna jest za mała: R044 84 %, R057 77 % i R073 59 % podanej (stała komora hamulca V0.4.1).
- Zaokrąglenie końca dźwigni wolnego biegu zawsze odrzucone przez OCC.
- Losowe awarie OCC i eksportu przy obciążeniu: przyczyna nieznana; partia powtarza krok.
- Korpus spinningu wciąż jeden dla wszystkich serii.
- Nic nie jest podpięte w grze.

Dalej:
- reszta spinningów, feederów, wolnego biegu i big pitów partiami (187 specyfikacji z 197);
- potem generator tylnego hamulca.

## Stan na 2026-12-09, rodziny kołowrotków z katalogu, etap 1

Zadanie (przez sesję „Dostęp”): budować kołowrotki z [katalogu 100](../katalog_modeli/kolowrotki_100.md) według zasad Project Precision. Etap 1 to sześć wzorców w 1–2 rozmiarach.

Nowe zasady od użytkownika („3+4+5 rób”):
- Partia, która przejdzie automatyczne QA z progami (kolizje, budżet trójkątów, LOD, rendery), idzie dalej bez czekania na ocenę. Rendery idą do użytkownika zbiorczo, a poprawiam to, co odrzuci.
- Podział rodzin: sesja reel-build-2 robi spincasty i kołowrotki podlodowe, a po przyjęciu etapu 1 także resztę multiplikatorów i centerpiny. Ta sesja zostaje przy spinningach, karpiowych (wolny bieg, big pit) i feederowych. Opis rodzin: [REEL_FAMILIES_SPEC.md](REEL_FAMILIES_SPEC.md); zmiany: CHANGELOG (etap 1); liczby: PERFORMANCE_REPORT; kolizje i rendery: VISUAL_QA (etap 1).

Zrobione:
- 10 modeli B-rep w rzeczywistej skali katalogowej:
  - spinning R001 C2500S i 4000;
  - wolny bieg R018 2500 i 4000;
  - big pit R054 5000C;
  - multiplikator niskoprofilowy R034 200;
  - okrągły R031 200 i 100;
  - centerpin R083 1002 i 463.
- GLB do gry z grupami ruchomymi i trzema LOD w budżecie (L0 ≤ 180 tys., L1 ≤ 70 tys., L2 ≤ 20 tys.), rendery PBR i clay, kontrola kolizji w spoczynku i w ruchu.
- V0.4.1 i moduły wspólne bez zmian.
  - Spinningi to specyfikacje na generatorze V0.4.1 (`reel_spin_family.py` tylko go nadpisuje i skaluje).
  - Nowe architektury są w nowych plikach `reel_bc_lowprofile.py`, `reel_bc_round.py` i `reel_centerpin.py`.
- Marki fikcyjne (Hokuto, Borealis, Kaminari, Fjordline), bez nadruku rozmiaru. Korbka kręci się do przodu (zapisane w `animation` specu).

Uczciwie, słabe punkty:
- **Dwie wady V0.4.1 poprawione tylko w rodzinie**: ramię korbki przechodziło przez rotor przy obrocie (413 mm³ w benchmarku), a kabłąk przy otwieraniu wchodził w rotor i w szpulę wysuniętą do przodu. Rodzina odgina ramię korbki i dopasowuje pałąk z ogranicznikiem we własnym pliku (CHANGELOG, punkty 6 i 8). Benchmark V0.4.1 i gra (`reel_spin_3000`) nadal mają obie wady, bo modułu wspólnego nie ruszałem.
- **Pałąk kabłąka w big picie jest duży** (promień 48 mm w jednostkach bazy zamiast 29, pochylenie 31° zamiast 14°). Wynika to z długiego skoku: pokrętło hamulca wysuwa się 45 mm do przodu, a oś kabłąka leży daleko za rolką. Prawdziwe big pity mają długi, wysunięty pałąk, ale ten pewnie wygląda przesadnie. Lepsza poprawka to oś kabłąka bliżej rolki (generator V0.4).
- **Korpus spinningu jest jeden dla wszystkich serii**: różnią się paletą i skalą, nie kształtem. Big pit ma przez to proporcje 3000.
- **Multiplikatory**: brak mechanizmu w środku; pokrywy to gładkie kopuły bez linii charakteru; DC i pokrętło hamulca są tylko symbolem.
- **Centerpin**: zapadka jako suwak; hamulec dźwigniowy modelu 463 nie jest modelowany.
- Szpule w renderach są puste. Nawój rysuje gra z danych `winding`.
- Część wymiarów ma status S lub W (oszacowane z proporcji zdjęć), a nie P lub D. Spis przy każdym wymiarze w specu.
- Pominięte zaokrąglenia tam, gdzie OCC odmawiał (spis w VISUAL_QA).
- Luzy w kontroli kolizji liczone z siatki (ograniczenie z góry). Dokładnie z B-rep tylko dla najbliższej pary każdego ruchu.
- Nic nie jest podpięte w grze. GLB leżą poza repozytorium (5–7 MB każdy), do decyzji, które trafią do `assets/models/factory/`.

Wynik kontroli etapu 1 (VISUAL_QA, etap 1):
- Wszystkie 10 modeli mają 0 kolizji w ruchu.
- W spoczynku nie ma kolizji między grupami ruchomymi. Zostają tylko połączenia w obrębie grupy (wkręty, osie, koniec drutu w uchwycie), takie same jak w V0.4.1.
- Wszystkie LOD mieszczą się w budżecie.

Po etapie 1 (nowa zasada: partia po QA idzie dalej):
- `cad/family_specs.py` zrobił 197 specyfikacji w `specs/reels/` z wierszy katalogu: spinningi z przednim hamulcem, feedery i match, wolny bieg, big pity.
- Pominięte: 24 rozmiary z tylnym hamulcem (brak generatora) i 5 rozmiarów etapu 1.
- `cad/family_batch.sh` buduje partię przez kolejkę i sprawdza progi (`family_batch_report.py`). Najpierw partia próbna: 10 skrajnych rozmiarów (500–14000, feeder 25QD, big pity, wolny bieg 10000/14000).

## Stan na 2026-12-09, V0.5 (kołowrotek w grze: LOD, skala, ruch)

Użytkownik po akceptacji V0.4.1: etapy „1. LOD i bake”, „2. stałe podpięcie w Unity”; „3. kolejne rodziny” dopiero na jego polecenie (nie zaczęte).

Zrobione (szczegóły w CHANGELOG 0.5.0 i UNITY_INTEGRATION V0.5):
- **LOD z B-rep**: `cad/game_reel.py` teseluje każdą bryłę od nowa w trzech dokładnościach: L0 0,05 mm / 0,3 rad (246 tys. trójkątów), L1 0,2 mm / 0,6 rad (70 tys.), L2 0,5 mm / 1,0 rad bez części poniżej 4,5 mm (31 tys.). Wcześniej podgląd miał 1,2 mln trójkątów. Plik `assets/models/factory/reel_spin_3000.glb` (9,3 MB) + `.json` (punkty obrotu, stopka, nawój, skok oscylacji).
- **W grze na stałe**: nowa pozycja w sklepie `r_kaminari_raiden_3000` („Kaminari Raiden 3000”, Model `factory/reel_spin_3000`, ModelScale 1). `FactoryReel.cs` składa model w punkty obrotu, które `Fishing` napędza tak jak kołowrotki Meshy: rotor 5,2 obrotu na obrót korbki, korbka, kabłąk otwierany (F, rzut), szpula ±7,5 mm z korbką, nawój żyłki maleje z wypełnieniem, lewa dłoń na gałce.
- **Skala**: 1:1 (ok. 9 × 12 × 11 cm w ręce). Podgląd V0.3–V0.4.1 dziedziczył skalę założonego kołowrotka (Hokuto Sora 1000, 0,794), stąd 7–9 cm.
- Smoke `FISHSIM_SMOKE_FACTORY_ITEM=r_kaminari_raiden_3000`: model pokazany, LOD 246126/69788/30932, skala 1,000, korbka LEFT, oscylacja ±7,5 mm, dłonie 0 mm od uchwytu i gałki. Ujęcia: `renders/reel_spin_3000_v0.5_game_*.jpg`.

Uczciwie, czego nie ma:
- **Bake AO nie zrobiony.** Kołowrotek nie ma UV ani tekstur, a shadery gry (FS/Lit, FS/TackleTex) nie czytają koloru wierzchołków, więc bake do wierzchołków wymagałby zmiany wspólnego shadera. Zacienienie daje dziś SSAO z HDRP. Do decyzji, czy ruszać shader.
- Kołowrotek nie rzuca cienia (jak modele Meshy w ręce, Fishing wyłącza cienie).
- Brak miniatury w sklepie (atlas `gear.txt` nie ma wpisu `factory/reel_spin_3000`).
- Statystyki pozycji (hamulec 6,2 kg, prędkość 3,36, 165 m żyłki 0,25) to wartości gry dla klasy 3000. 165 m policzone z objętości nawoju generatora (404 m przy 0,16 mm). HUD pokazuje „na szpuli 565 m” z tabeli gry `SpoolCapacity` dla rozmiaru 3000, a nie z geometrii. Rozbieżność do ujednolicenia.
- Nawój w grze to walec gry (`Fishing.WoundLine`), a nie stożkowy `LineWindingMesh` z V0.3.

## Stan na 2026-12-09, V0.4.1 (ogon i boki), **ZAAKCEPTOWANE** przez użytkownika (2026-12-09)

Geometria benchmarku (skrzynia, szyjka, stopka, rotor, szpula, kabłąk, korbka po lewej) jest przyjęta. Od tej wersji wolno przejść do kolejnych etapów: LOD i bake pod grę, stałe podpięcie w Unity (skala, mechanika korbki), potem kolejne rodziny kołowrotków i wędka.

Użytkownik po V0.4: „Popraw ogon i bok”. Spec `specs/reel_spin_3000_v041.json`.
- Ogon: grzbiet schodzi łukiem do czoła ogona leżącego 9–16 mm pod linią grzbietu; „dziób” zniknął.
- Boki: pełniejsze barki (wykładniki 2,7 / 3,0) i beczka w rzucie (+0,8 mm na środku). Łożysko i korbka idą za skórą.
- Kolizje 0/1810, smoke: korbka po lewej. Rendery: `renders/reel_spin_3000_v0.4.1_*`, PNG w `X:\Gra\equipment-factory-builds\v041\final\`.
- Uczciwie: z oka gracza zmiana jest mało widoczna; bok pod płytą nadal czyta się jako spokojna szeroka powierzchnia; reszta wad V0.4 (LOD, skala w grze, żyłka jak taśma) bez zmian.

## Stan na 2026-12-09, V0.4 (skrzynia G2, korbka po lewej), **niezaakceptowane**

Użytkownik po V0.3: „Tak, skrzynia G2 + korba kołowrotka powinna być z lewej strony”.

Zrobione (szczegóły w CHANGELOG 0.4.0):
- **Skrzynia jako jedna gładka powierzchnia** (loft przez przekroje z połówek superelipsy, złącza styczne, zaokrąglenia czoła i ogona w samym lofcie), skośny tył, płyta boczna i wkręty idą za krzywizną. Spec `specs/reel_spin_3000_v04.json`; V0.3 buduje się dalej po staremu.
- Szyjka wygięta w S i grubsza, stopka 52 × 12 mm (była 60 × 18).
- 15 brył B-rep, wszystkie ważne; korpus ~50 s.
- **Kolizje w ruchu**: 1810 sprawdzeń, 0 kolizji, 0 styków; rotor–korpus 0,39 mm, korbka–korpus 0,60 mm.
- **Korbka po lewej w grze**: podgląd w Unity odbijał kołowrotek lustrzanie. Poprawione w `FactoryReelPreview` (obrót zamiast lustra). Smoke: `crank knob LEFT of the reel`. Build Windows i smoke przeszły. [renders/reel_spin_3000_v0.4_unity_crank_left.jpg](renders/reel_spin_3000_v0.4_unity_crank_left.jpg).
- Rendery (`cad/render_set_v04.sh`): clay V0.3 vs V0.4 z tych samych kamer, zebra obu wersji, glossy, PBR, makra. Arkusze w [renders/](renders/) (`reel_spin_3000_v0.4_*`), PNG w `X:\Gra\equipment-factory-builds\v04\final\`.

Uczciwa ocena:
- Zebra: pasy ciągłe na całej skrzyni, bez płaskich pól i skoków na fazach. Skrzynia czyta się jak odlew, nie blok.
- Przekrój jest G1 w każdym punkcie i G2 w złączach splajnów (z konstrukcji). Krzywizny przez całą skórę nie mierzyłem liczbowo (brak wykresu grzebieniowego); ocena G2 opiera się na zebrze.
- Bok skrzyni pod płytą jest prawie płaski (wykładnik superelipsy 3,2–3,4), więc w bocznym widoku dalej jest szeroka spokojna ściana; linia charakteru to tylko ciasna, ale ciągła krzywizna barku.
- Ogon skrzyni kończy się lekkim „dziobem” (czoło ogona 9 mm wysokości z zaokrągleniem 2 mm), w makro wygląda jak zadarta krawędź. Do dopracowania kształtem przekroju na ogonie.
- Kadr makro stopki ucina jej część; stopka ma dalej płaski soczewkowy kształt.
- Bez zmian z V0.3: brak LOD i bake'a (~1,07 mln trójkątów renderu), kołowrotek w grze mały (bounds 7–9 cm), szara bryła `Angler` w ujęciu z oka (ukrywana w smoke), żyłka wygląda jak biała taśma, rozstrzał słaby.

## Stan na 2026-12-09, V0.3 (precyzyjna inżynieria), **niezaakceptowane**

Użytkownik ocenił V0.2 jako wyraźny krok naprzód, ale wciąż „wygładzony, jak z drukarki 3D”. Zamówił V0.3: precyzyjną powierzchnię, dopasowanie do referencji, kontrolę mechaniki, nawój, materiały i pełny zestaw renderów.

Zrobione (szczegóły w CHANGELOG 0.3.0):
- **Generator i części.** Generator `cad/reel_front.py`, spec `specs/reel_spin_3000_v03.json`. 15 brył B-rep, wszystkie `is_valid`, build ok. 1 min.
  - Części: Body, SidePlate, RearProtector, Screws, Spool, LineClip, DragKnob, Rotor, BailArm, Roller, BailWire, BailHolder, BailScrews, Crank, Knob.
  - Każda część ma swój pivot. Nawój Line_025..100 powstaje razem z nimi.
- **Kolizje w ruchu** (`cad/interference.py`, dokładny B-rep): 1810 sprawdzeń, **0 kolizji**. Na starcie było 101. Zakres:
  - oscylacja szpuli ±7,5 mm;
  - obrót rotora;
  - otwieranie kabłąka 0–130°;
  - obrót korbki.
  - Luzy minimalne: szpula–rotor 1,18 mm, rotor–korpus 0,39 mm, korbka–korpus 0,60 mm. Szczegóły w VISUAL_QA.md (V0.3).
- **Przekrój szpuli** z wymiarami, przestrzenią nawoju i pojemnością: [renders/reel_spin_3000_v0.3_spool_section.png](renders/reel_spin_3000_v0.3_spool_section.png). Wynik: 404 m × 0,16 mm, 165 m × 0,25 mm, 527 m plecionki 0,14 mm (k 0,85 to założenie).
- **Dopasowanie do zdjęcia**: IoU 0,704, Chamfer 3,2 mm, H95 11,9 mm. Dopasowana jest tylko kamera, kształt nie. Opis w REFERENCE_STUDY.md.
- **Rendery** (`cad/render_set_v03.sh`, Cycles):
  - V0.2 i V0.3 z identycznych kamer;
  - clay, glossy (pasy świateł), zebra, PBR;
  - makra: korpus, rotor, kabłąk, korbka, pusta szpula, nawój;
  - rozstrzał, siatka, wypełnienie 0/25/50/75/100 %.
  - Arkusze w [renders/](renders/), pełne PNG w `X:\Gra\equipment-factory-builds\v03\final\`.
- **Unity**: podgląd kołowrotka z fabryki w grze (`FISHSIM_FACTORY_REEL`). `LineWindingMesh` jest podpięty do `LineData`: 303 m z 404 m, wypełnienie 0,75. Shader rozróżnia mono, plecionkę i fluoro. Build Windows i smoke przeszły. Ujęcia z perspektywy gracza: [renders/reel_spin_3000_v0.3_unity_hands.jpg](renders/reel_spin_3000_v0.3_unity_hands.jpg).

Uczciwa ocena:
- Detal mechaniczny jest wyraźnie lepszy niż w V0.2: śruby w gniazdach, podziały, zawias, rolka, radełko, przegub korbki, prawdziwe szczeliny między częściami.
- **Skrzynia jest teraz graniastym blokiem.** Płaskie ściany z ostrymi fazami; zebra pokazuje płaskie pola z ostrymi przejściami. Prawdziwe skrzynie premium mają ciągłe krzywizny (G2) z wyraźnymi liniami charakteru, a nasza czyta się jak obudowa przemysłowa, nie kołowrotek premium.
- Stopka w sylwetce za długa i owalna (wobec zdjęcia), szyjka za prosta i cienka.
- Nasada ramion rotora nie ma zaokrąglenia 3D, bo OCC go nie liczy. Wybiegi radełka są ostre.
- W grze kołowrotek wychodzi mniejszy od modelu Meshy: bounds 8–9 cm, bo rodzic montażu ma swoją skalę. Do sprawdzenia przy podpinaniu na stałe.
- Nie ma LOD, bake'a ani budżetu trójkątów do gry: teselacja renderu to ~1,07 mln trójkątów.
- Gra przy spojrzeniu w dół pokazuje płaską szarą bryłę `Angler` (SkinnedMeshRenderer pod `Wedkarz-szkielet`). To nie należy do fabryki, ale widać to w ujęciach z oka.
## Wędki: materiały V0.5 (2026-12-10), **czeka na ocenę użytkownika**

Prośba użytkownika: „tekstury chropowatości, wygląd prawdziwego korka i pianki EVA” + poprawka LOD2.
- **Tekstury** (`cad/rod_textures.py`, MATERIAL_LIBRARY.md): 15 rodzajów, wspólne dla całego katalogu, `X:\Gra\equipment-factory-builds\rod_catalog\textures\` (43 MB PNG). Odtwarzalne z kodu, bez pobranych zdjęć.
- **UV i tangenty** (`cad/rod_uv.py`): wszystkie 198 wędek × 4 poziomy (792 GLB). QA materiałów (`rod_material_qa.py`): 0 błędów.
- **LOD2**: szczytówka zachowana we wszystkich wędkach (23 przebudowane), budżety dalej spełnione (0 ponad budżetem).
- **Rendery**: `renders/rod_materials_v0.5_*.jpg` (VISUAL_QA.md, V0.5).
- **V0.5.1, gatunki korka** (prośba użytkownika: „warianty korka”): flor, standard, aglomerat, burl, gumokorek; 82 wędki z korkiem przeteksturowane, QA 0 błędów. Rendery `renders/rod_materials_v0.5.1_cork_*.jpg`.
- **V0.5.2, chwyt wędki** (prośba z sesji orkiestratora dla angler-anim i angler-game):
  - `GripPoint` (nóżka kołowrotka), `RearGripPoint` (koniec najdalszego chwytu) i `grip` w JSON-ach oraz w GLB wszystkich 198 wędek;
  - siatki bez zmian (`cad/rod_grip.py`), QA 792/792 GLB bez błędu.

Czego nie ma: zużycia (`wear`), napisów/logo serii, przezroczystości szkła, anizotropii metalu (glTF bez rozszerzeń) i sprawdzenia w Unity (glTFast, HDRP). Tekstury leżą obok GLB jako osobne pliki, więc w Unity trzeba je skopiować razem z modelami (UNITY_INTEGRATION.md).

## Wędki: katalog V0.4 (2026-12-09), 70 serii / 198 wędek, **czeka na ocenę użytkownika**

Prośba użytkownika: „~70 różnych wędek, każda w kilku długościach, ze swoją specyfiką gięcia, po analizie sklepów”. Co jest zrobione:
- **Badanie rynku:** ROD_MARKET_STUDY.md (typowe zakresy, źródła).
- **Katalog:** ROD_CATALOG.md.
  - 27 serii z gry: te same id, długości i marki.
  - 43 nowe serie: spinning UL/pstrąg/finesse/jig/big bait/morski, feedery i pickery, gruntówki, sumowe, karpiowe, spod/marker, odległościówki, bolonki do 8 m, teleskopy, surf.
- **Model gięcia:** `cad/rod_bend.py`, elastica dużych ugięć, krzywa testowa przy 80°, akcja z udziału górnej 1/3. Każda wędka osiąga zadaną krzywą testową i deklarowaną akcję.
- **Wykresy gięcia:** `X:\Gra\equipment-factory-builds\rod_catalog\charts\` (5 arkuszy).
- **Generator V0.4:** profil blanku ze specu, N części (nasuwki, teleskop), malowany szczyt, opcjonalne odcinki rękojeści, przelotki z dala od wylotów łączeń.
- **Budowa:** `X:\Gra\equipment-factory-builds\rod_catalog\<id>\` (GLB gry + LOD1–3 + `<id>.json` z blokiem `game_rod_data`). Liczby są w PERFORMANCE_REPORT.md (V0.4).
- **Zestawienia:** `rod_catalog\lineups\` (GLB gry w skali 1:1).
- **Budżety (V0.4.1):** wszystkie 198 wędek mieszczą się w budżetach hero, LOD1, LOD2 i LOD3. Zgrubiane są tylko dalekie przelotki. QA przeszło (PERFORMANCE_REPORT.md, VISUAL_QA.md, V0.4.1).

Czego nie ma:
- **Materiały.** Od V0.5 tekstury kafelkowe i UV (sekcja wyżej).
- **Podpięcie w grze.** Unity i RodData bez zmian. Blok `game` czeka na decyzję, czy gra ma czytać `JointStiffness`.
- **Kategorie bez generatora:** casting, mucha, podlodówka.
- **Wspólny uchwyt.** Wszystkie wędki mają uchwyt benchmarku. Karpiówki i surfy na rynku mają inne uchwyty (np. skręcane nakrętki 20+ mm) i grubsze dolniki. Tutaj blank musi zmieścić się w rdzeniu gwintu 17,4 mm.

## Wędki: stan na 2026-12-09, rod_spin_270_bench V0.3, **zaakceptowane przez użytkownika (2026-12-09)**

V0.3 (otwarte punkty V0.2):
- normalne z powierzchni B-rep;
- gładka omotka (obwiednia, analityczny przekrój);
- klin żywicy na każdej przelotce;
- zwężony koniec środnika;
- zaokrąglona pięta zaczepu;
- LOD2–3 z profilu toczenia.

Hero 77,3 tys., LOD1–3 18,0 / 5,8 / 1,3 tys. (wszystko w budżecie). Arkusze `renders/rod_spin_270_v0.3_*.jpg`. Co zostało (VISUAL_QA.md, sekcja V0.3):
- dołki przy palcu stopki w omotce (tylko makro);
- wąska szczelina rozwidlenia;
- pięta zaczepu nadal jak blaszka.

Użytkownik zaakceptował geometrię V0.3 z tymi drobiazgami. Materiały, warianty serii i podpięcie w Unity czekają na jego decyzję, od czego zacząć.

## Wędki: rod_spin_270_bench V0.2

V0.2 (lista użytkownika po V0.1):
- rama przelotek z tłoczonego pasa, rama zbierająca KL-podobna;
- klin żywicy;
- kanał i okno w uchwycie;
- pięta zaczepu;
- hero 75,9 tys. i LOD1–3 (18,1 / 7,9 / 3,1 tys.).

Build w `X:\Gra\equipment-factory-builds\rod_v02\`, arkusze `renders/rod_spin_270_v0.2_*.jpg`. Otwarte punkty są w VISUAL_QA.md (sekcja V0.2):
- szew rozwidlenia ramy zbierającej;
- grudkowata omotka nad stopką;
- brak klina na Guide3;
- pięta zaczepu wciąż jak języczek;
- LOD2–3 ponad budżetem, LOD3 z zagnieceniami.

Stan V0.1 (opis poniżej):

Zrobione (gałąź `claude/rod-factory-2fc006`):
- **Generator B-rep** `tools/equipment_factory/cad/rod_spin.py` (build123d / OCCT) ze specu `specs/rod_spin_270_bench.json`. Benchmark: BOREALIS GLIMT 270 S, spinning 270 cm, 10–30 g, Fast, 2 sekcje.
  - Blank z prawem zwężania zależnym od akcji, nasuwka z omotką.
  - Rękojeść dzielona z korka, zaślepka z kieszenią na logo.
  - Uchwyt rurowy: gwint helisą, nakrętka z frezowanymi rowkami, dwa kaptury z gniazdem stopki.
  - 8 przelotek z ramą z jednego pasa blachy, osobnym wkładem i omotką-powłoką. Szczytowa, zaczep.
  - 65 brył, wszystkie ważne.
- **Budowa i eksport** `cad/rod_build.py` (~80 s):
  - części do GLB i plik parts.json;
  - GLB gry w ramie RodRig: `Handle` + `Seg0..Seg9` na stawach, siatki według materiału, punkty RodRoot, ReelMount, GripPoint, RodTip, LineGuidePoint0..7, RodBendReference;
  - JSON z punktami, stawami, tabelą przelotek, kontrolą przebiegu żyłki i dopasowania stopki kołowrotka V0.2.
- **Rendery clay**: `cad/rod_clay.py`, `rod_render.sh`, `rod_render_set.sh`. Wędka z boku i 3/4, rękojeść, uchwyt, nakrętka, kaptur, przelotki, omotka, szczytowa, nasuwka, zaślepka, zaczep, siatki, GLB prosty i zgięty. Arkusze `renders/rod_spin_270_v0.1_*.jpg`.
- **Specyfikacja**: [ROD_GENERATOR_SPEC.md](ROD_GENERATOR_SPEC.md) (wymiary ze statusem, tabela przelotek, punkty montażowe).

Liczby: master 4,32 mln trójkątów; GLB gry 95,7 tys. (budżet hero 80 tys. przekroczony o 20 %), 3,1 MB.

Uczciwa ocena (szczegóły w VISUAL_QA.md): sylwetka, uchwyt z gwintem i przelotki z omotkami są wiarygodne. **To jeszcze nie jest poziom premium.**
- Przelotka zbierająca ma cienkie druciane nogi zamiast tłoczonej ramy KL.
- Przy końcu omotki widać ząbek pasa i wgniecenie powłoki.
- Zaczep kończy się klockiem, a korpus uchwytu to walec.
- Brak napisów, materiałów i LOD.
- Żaden wymiar nie pochodzi ze zdjęć ani katalogu.

Niezrobione: materiały PBR i bake, LOD1–3, warianty serii (długości, moce, typy wędek), podpięcie w Unity (ścieżka z k = 1 zamiast `FitLength`/`DressRod`). **Czeka na ocenę renderów przez użytkownika.**
## Przynęty spinningowe: stan na 2026-12-09, generator 0.7.1, **niezaakceptowane**

## Przynęty spinningowe: stan na 2026-12-10, generator 0.8.0, **niezaakceptowane**

- **0.8.0** (otwarte punkty LOD z 0.7.1 i nowe serie metalu):
  - wahadłówka klasyczna schodzi do LOD3, obrotówka okrągła do LOD2–3 (normalne blachy z mastera);
  - hak główki offsetowej jest ciemny na każdym LOD-zie (6 boków, szorstki materiał), paletka tail-spinnera przebudowywana na kółku;
  - paski spódniczek leżą płasko na kołnierzu, także w masterze; na LOD2–3 są skrzyżowanymi wstążkami z własnym układem UV;
  - nowe serie `spinner_long`, `spinner_tail`, `spinner_headed`, `spoon_narrow`, `spoon_wide`, `spoon_jig` (23 rozmiary, arkusze `renders/lure_v0.8_<seria>_catalog.jpg`).
  - Kontrola 12 przedstawicieli: VISUAL_QA v0.8, [renders/lure_v0.8_lodcheck.jpg](renders/lure_v0.8_lodcheck.jpg).
  - Otwarte: spinnerbait LOD2 na granicy tolerancji, wahadłówka wąska LOD2 (kolor 5 %), willow LOD3, pilker (tłoczenie młotkowe, nawet LOD1).
  - ASSET_REGISTRY jeszcze ze stanu 0.7.1.
- **0.8.1 (2026-12-13, gałąź `claude/factory-lures`, wznowione po etapie 2 sklepu):**
  - (W) Przeliczenie eksportu do gry dla 0.8.0: 69 z 69 geometrii z [lure_rebake_0.8_todo.txt](lure_rebake_0.8_todo.txt), wszystkie rc=0. Budżetów trójkątów całego katalogu nie liczyłem ponownie, ASSET_REGISTRY nadal ze stanu 0.7.1.
  - Cztery modele poza tolerancją kontroli LOD (spinnerbait_14, spoon_narrow_14, spinner_long_3, spoon_jig_40): generator dostał szorstkość ≥ 0,35 dla metalu na LOD3, poprawione warianty `_far` i opcję `LURE_PLATE_BLUR` (domyślnie wyłączoną). (W) Żaden z czterech nadal nie mieści się na LOD2–3, a pilker nawet na LOD1. W grze LOD2 włącza się dopiero poniżej ok. 29 px, a LOD3 poniżej 9 px. Liczby i ocena: VISUAL_QA v0.8.1.
  - Zamknięte mapą poziomów (`lod_map`, decyzja Dostępu): każdy próg LOD w grze pokazuje ostatni poziom, który przechodzi tolerancję, a jeśli żaden nie przechodzi, hero. Pilker 0000, willow 0022, wahadłówka wąska 0111, spinnerbait 0011. (W) Wszystkie cztery mieszczą się w tolerancji na każdym używanym poziomie (VISUAL_QA v0.8.1, „Zamknięcie”).
  - Do sprawdzenia później (nie teraz): dlaczego obrys spódniczki spinnerbaita na LOD2 wzrósł do 10–11 % (w 0.8 było 6–8 %); ziarno blachy pilkera, które w hero powinno mięknąć z odległością; mosiężny korpus willow na LOD3.
  - Przynęty fabryki są w grze: UNITY_INTEGRATION, „Przynęty fabryki w sklepie i w wodzie”.
  - Potem kolejne partie przynęt.
- **0.7.1** (budżety LOD i kontrola z odległości gry): wszystkie 92 geometrie mieszczą się w budżetach trójkątów na każdym poziomie (w 0.7.0 52 poziomy były ponad). Ripper i inne gumy przechodzą kontrolę na LOD3. Blachy nadal tylko na LOD1 (przyczyna nieustalona). Spódniczki, hak główki offsetowej i paletka tail-spinnera na LOD2–3 nie przechodzą kontroli. VISUAL_QA v0.7.1, [renders/lure_v0.7.1_lodcheck.jpg](renders/lure_v0.7.1_lodcheck.jpg).

- **0.7.0**: 20 serii (`specs/series/*.json`, `cad/lure_series.py`) z 3–4 rozmiarami i 6–10 kolorystykami, 92 geometrie (74 rozmiary + 18 gum na główce offsetowej). Nowe rodziny: tail-spinner, bladebait, spinnerbait, craw, frog, główka offsetowa, guma na główce offsetowej. Żaba przerobiona po uwadze użytkownika. Rendery: [renders/lure_v0.7_overview.jpg](renders/lure_v0.7_overview.jpg) i arkusze `renders/lure_v0.7_<seria>_catalog.jpg`. Kontrola budżetów: 52 poziomy LOD2/LOD3 ponad budżetem (VISUAL_QA v0.7), poprawione w 0.7.1.

### Wcześniej (0.6.0)

Użytkownik ocenił 0.1.0 i 0.2.0 i kazał poprawiać według list v0.2–v0.5 z VISUAL_QA.md. Lista v0.6 (punkty 1–2) jest zrobiona, maska holo czeka na Unity. Dodano pierwsze nowe rodziny (crank, jerk, vib, pencil, shad, twister, worm, stick na zestawie Texas); warianty serii i Unity są celowo poza tym krokiem.

Zrobione:
- **Generator** `tools/equipment_factory/cad/lure_*.py` + `efactory/lure_blender.py`, `lure_mat.py`, `lure_game.py`. Opis, konwencje i tabele rozmiarów: [LURE_GENERATOR_SPEC.md](LURE_GENERATOR_SPEC.md). Spec JSON daje deterministycznie GLB (drzewo pivotów, przeguby, punkty `pt_*`) i manifest (trójkąty, punkty, kości, kontrola masy).
- **Benchmarki**: minnow 90 (okoń), wahadłówka classic 18 g (okoń i holo), obrotówka round nr 3, ripper 10 cm na główce 15 g, swimbait łamany 160, popper 60, przypon stalowy 20 cm 12 kg i arkusz kontrolny osprzętu.
- **v0.2**: swimbait z przegubami kula–gniazdo, pokrywa skrzelowa, kołnierze oczek, linia podziału formy, łuski folii, goła fazka wahadłówki, agrafka z krętlikiem; eksport do gry (wypalone tekstury, hero + LOD1–3, skóra ogonów, kontrola po odczycie).
- **v0.3**:
  - kieszeń steru w woblerach i kieszeń ogniwa w nosie segmentu swimbaita;
  - wahadłówka z naklejką holo;
  - krętlik łożyskowy z kółkami zgrzewanymi i przypon stalowy z tulejkami i agrafką;
  - normal mapy LOD-ów wypalane high→low, decymacja trafiająca w budżet, kółka z jednym zwojem na LOD3: LOD3 mieści się w budżecie z dokładnością do 3 % (poza wahadłówką +10 % i ripperem +34 %).
- **v0.4**:
  - naklejka holo wycięta po obrysie blachy, tęcza mocniejsza przy skośnym widoku;
  - blacha wahadłówki, paletka obrotówki i główka jigowa na LOD2–3 budowane od nowa w niskiej rozdzielczości (obrys zachowany, bez decymacji) i wypiekane na własnej siatce;
  - ripper LOD3 902 / 900 trójkątów (budżet podniesiony do 900);
  - opcja renderu `--floor` dla luster.
- **v0.5**:
  - guma rippera i ogon swimbaita na LOD2–3 budowane od nowa (żebra w mapie normalnych z mastera, skóra zachowana);
  - korpus, koraliki i strzemiączko obrotówki na LOD2–3 z buildu o mniejszej gęstości;
  - wszystkie LOD-y mieszczą się w budżecie z dokładnością do 1,3 % (budżety LOD3 obrotówki 1400 i wahadłówek 1000 podniesione do osprzętu).
- **v0.6**:
  - render gięcia gum kośćmi na każdym LOD-zie (`--bend`): wagi działają na każdym poziomie;
  - kontrola „z odległości gry” (`--sizes`, `--frame`, `cad/lure_lodcheck.py`): błąd koloru i obrysu każdego LOD-u względem hero przy 320 / 160 / 80 / 40 px i zmierzone progi przełączania;
  - nowe rodziny: woblery crank 70, jerk 100, vib 70, pencil 90, shad 80; gumy twister 60 i worm 80 na główce; stick 100 na zestawie Texas (ołów przelotowy, hak offsetowy EWG `offset_hook`, ogon `curl_tail`);
  - kolory gum w specu liniowe; poprawka grubości `blank()`.
- **Rendery**:
  - v0.6: [renders/lure_v0.6_bend.jpg](renders/lure_v0.6_bend.jpg), [renders/lure_v0.6_lodcheck.jpg](renders/lure_v0.6_lodcheck.jpg), [renders/lure_v0.6_families.jpg](renders/lure_v0.6_families.jpg);
  - v0.5: [renders/lure_v0.5_lod.jpg](renders/lure_v0.5_lod.jpg);
  - v0.4: [renders/lure_v0.4_holo.jpg](renders/lure_v0.4_holo.jpg), [renders/lure_v0.4_lod.jpg](renders/lure_v0.4_lod.jpg);
  - v0.3: [renders/lure_v0.3_pockets.jpg](renders/lure_v0.3_pockets.jpg), [renders/lure_v0.3_hardware.jpg](renders/lure_v0.3_hardware.jpg), [renders/lure_v0.3_lod.jpg](renders/lure_v0.3_lod.jpg);
  - wcześniejsze: `renders/lure_v0.1_*.jpg`, `renders/lure_v0.2_*.jpg`;
  - pełne PNG: `X:\Gra\equipment-factory-builds\lures\renders\`, GLB do gry: `X:\Gra\equipment-factory-builds\lures\game\`.

Uczciwa ocena (szczegóły w VISUAL_QA.md):
- kieszeń steru i krętlik łożyskowy wyglądają dobrze;
- naklejka holo w renderze mastera jest teraz wyraźna także w 3/4; po wypieczeniu do gry traci tęczę (zależy od kąta patrzenia, wypiek utrwala jeden kąt);
- paletka obrotówki na LOD2–3 trzyma obrys i gładkie odbicie, główka rippera na LOD3 jest okrągła;
- guma rippera na LOD2 wygląda jak master (żebra z mapy normalnych), na LOD3 ma 8 równych boków zamiast brył;
- budżety LOD3 obrotówki i wahadłówek zostały podniesione, nie zmieszczone: osprzęt to większość trójkątów;
- woblery: LOD3 mieści się w tolerancji (kolor 4 %, obrys 8 %) nawet przy 320 px; gumy kończą na LOD2 (LOD3 kanciasty); blachy tylko LOD1, bo tekstury LOD2–3 (256/128 px) rozmywają paski i odblask;
- stick po wygięciu ma na hero i LOD1 ciemne smugi z decymacji.

Nie zrobione:
- rodziny craw, frog, tail-spinner, spinnerbait, cykada, główka offsetowa jako osobny produkt;
- warianty serii i Unity (dopiero po akceptacji benchmarku);
- propozycje v0.7 w VISUAL_QA.md.

## Stan na 2026-12-09, V0.2 (przebudowa geometrii), **niezaakceptowane**

Użytkownik ocenił V0.1 na ok. 5/10 („zaokrąglone pudełko”, prosta szyjka, uproszczone ramiona rotora, generyczna szpula) i kazał zmienić metodę.

Zrobione w V0.2:
- **Generator B-rep** `tools/equipment_factory/cad/` (build123d 0.14 / OCCT). Spec: `specs/reel_spin_3000_v02.json`. Build: `python -I tools/equipment_factory/cad/build_cad.py SPEC OUT`, ~80 s, z czego ~75 s zajmuje kabłąk. Wynik: 10 brył, każda na swoim pivocie, oraz parts.json z punktami montażowymi i parametrami nawoju.
- **Pusta szpula**: rdzeń r 18 mm (stożek 0,35 mm), wargi r 24 / 24,8 mm, fartuch r 25,9 mm z 12 otworami. Model nie zawiera żyłki.
  - Parametry nawoju: CoreRadius 18, MaxWindingRadius 23, WindingWidth 14,4, WindingStart/EndY, FrontLip/RearLipClearance 1,0.
  - LineCapacity: **404 m żyłki 0,16 mm** (k 0,85; prawo objętości jak w `SpoolCapacity`). Dla 0,25 mm to ok. 165 m. Wymiary są szacunkowe (S), nie od producenta.
- **Dynamiczny nawój**: `cad/winding.py` (rendery) i `LineWindingMesh.cs` (Unity). Komponent skompilowany z UnityEngine.CoreModule 6000.6.10f1 bez błędów, ale **nie został jeszcze uruchomiony w grze ani podpięty do `Fishing.cs`**.
- **Rendery clay** (jednolita szarość, bez materiałów):
  - widoki boczne, przód, tył, góra, 3/4 ×3;
  - makra korpusu, rotora i pustej szpuli;
  - rozstrzał i siatka;
  - nawój 0/25/50/75/100 %.
  - Arkusze: [renders/reel_spin_3000_v0.2_clay.jpg](renders/reel_spin_3000_v0.2_clay.jpg), [renders/reel_spin_3000_v0.2_winding.jpg](renders/reel_spin_3000_v0.2_winding.jpg), [renders/reel_spin_3000_v0.2_spool_empty.jpg](renders/reel_spin_3000_v0.2_spool_empty.jpg). Pełne PNG: `X:\Gra\equipment-factory-builds\v02\clay\final\`.
- **Referencje**: [REFERENCE_STUDY.md](REFERENCE_STUDY.md). Zdjęć Stelli, Vanquisha, Exista ani Certate nie ma na wolnej licencji, więc proporcje pochodzą ze zdjęć CC0/CC BY innych kołowrotków 2500–3000.

Uczciwa ocena (szczegóły w VISUAL_QA.md): powierzchnie są czyste i gładkie, sylwetka i proporcje bliższe prawdziwemu kołowrotkowi niż w V0.1, szpula pusta i poprawna. **To jednak nie jest jeszcze poziom premium.**
- Skrzynia z tyłu i z góry nadal czyta się jako zaokrąglony blok: brak ostrzejszych linii charakteru i płaszczyzn.
- Ramię korbki to prosta belka.
- Rotor nie ma okien odciążających ani rzeźby przejścia ramię–miska.
- Drut kabłąka wychodzi z OCC jako bryła nieważna (`is_valid = False`), choć renderuje się poprawnie.
- Stopka ma zaokrąglone tylko 2 z 16 krawędzi.
- Nie ma automatycznego dopasowania do zdjęć (sylwetki, IoU).

Następne kroki (V0.3) są w VISUAL_QA.md. Wędek i kolejnych kołowrotków nie ruszamy, dopóki użytkownik nie zaakceptuje geometrii.

Proceduralna fabryka wędek i kołowrotków do Fishfold (Unity 6000.6 HDRP). Decyzja użytkownika z 2026-12-09. Ten plik jest aktualizowany po każdym etapie. Niczego tu nie upiększamy: „zrobione” znaczy zbudowane, wyrenderowane i obejrzane.

## Stan na 2026-12-09 (generator kołowrotka v0.1.0)

### Zrobione

- **Generator kołowrotka spinningowego z przednim hamulcem** (`tools/equipment_factory/efactory/reel_spinning.py`). Budowa z pliku JSON: `tools/equipment_factory/specs/reel_spin_3000_bench.json`, czyli benchmark KAMINARI RAIDEN 3000, 5,2:1. Każda część to osobna bryła na własnej osi. Pełna lista w [REEL_GENERATOR_SPEC.md](REEL_GENERATOR_SPEC.md). Najważniejsze:
  - korpus z zaokrągleniami z remeshu wokselowego;
  - pokrywy boczne z linią podziału i śrubami z prawdziwym gniazdem imbusowym;
  - stopa na wygiętej podstawie;
  - wirnik z oknami i ramionami;
  - kabłąk z drutu po krzywej, rolka z rowkiem i kołnierzami, ramię kabłąka, piasty i śruby;
  - szpula z frezowaniami, otworami w fartuchu i polerowaną krawędzią;
  - nawój plecionki z krzyżujących się helis (prawdziwe pasma o średnicy 0,16 mm);
  - pokrętło hamulca z żeberkami i opisem;
  - korbka, gałka EVA i zaślepka z radełkiem;
  - przełącznik blokady wstecznej;
  - nadruki z geometrii tekstu.
- **Biblioteka geometrii** (`efactory/geo.py`): tokarka z modulacją promienia (żeberka, radełka, owal), przeciąganie przekroju po ścieżce z transportem równoległym, zaokrąglenia łukami, gładkie obrysy (spline), pryzmaty, booleany, łączenie z zachowaniem materiałów.
- **Biblioteka materiałów PBR** (`efactory/mat.py`), tylko węzły, bez pobranych tekstur: grafit satynowy pod lakierem, aluminium anodowane z anizotropią i rowkami toczenia, stal polerowana, metal szczotkowany, tytan, czernienie, EVA z porami, guma, plecionka z połyskiem włókien, farba nadruku.
- **Studio Cycles** (`efactory/studio.py`): światła w skali sceny, świat z gradientem do odbić metalu, kamera z automatycznym kadrem. Rendery: 7 widoków ogólnych, 6 makr i otwarty kabłąk. Arkusz: [renders/reel_spin_3000_bench_v0.1.jpg](renders/reel_spin_3000_bench_v0.1.jpg). Pełne PNG leżą poza repozytorium w `X:\Gra\equipment-factory-builds\reel_spin_3000_bench\renders\`.
- **Eksport do gry**: GLB w budżecie hero (180 000 trójkątów, 4,1 MB) z drzewem pivotów według standardu punktów montażowych. Obok JSON z położeniami pivotów (mm w układzie Blendera i m w układzie glTF), osiami, przełożeniem, skokiem oscylacji i kątem kabłąka. Plik GLB został wczytany z powrotem do pustej sceny i wyrenderowany (`check_glb.py`), czyli sprawdzony okiem, nie tylko „wyeksportował się”.
- **Kontrola jakości**: dwie iteracje poprawek po obejrzeniu renderów, opisane w [VISUAL_QA.md](VISUAL_QA.md).

### Niezrobione (kolejne etapy, w tej kolejności)

1. **Bake tekstur** (4096 → 2048 w grze): kolor, ORM, normal z high-poly (nawój, radełka, rowki toczenia) na UV z LOD-u gry. Dziś GLB niesie tylko stałe współczynniki materiałów. Proceduralna chropowatość i mikrorzeźba istnieją tylko w renderach Cycles. Gałka EVA w GLB wychodzi za jasna (eksporter przenosi połysk włókien jako białą warstwę).
2. **LOD1–3** (70k / 20k / 4k) i rozdział budżetu według widoczności: dziś pokrętło hamulca ma 40 tys. z 180 tys., za dużo.
3. **Integracja w Unity**: ścieżka „fabryczna” w `Fishing.cs` obok dzisiejszej ścieżki Meshy. Plan w [UNITY_INTEGRATION.md](UNITY_INTEGRATION.md). Niczego jeszcze nie podpięto i nie uruchomiono w grze.
4. **Generator wędki** i benchmark 270 cm, 10–30 g, Fast, 2 sekcje: specyfikacja w [ROD_GENERATOR_SPEC.md](ROD_GENERATOR_SPEC.md), kodu jeszcze nie ma.
5. **Narzędzie edytora** „Tools → Fishing Equipment Factory” (kolejka zadań, log, anulowanie): jeszcze nie istnieje.
6. **Automatyczne QA** (kolizje części w ruchu, kabłąk kontra szpula, zgodność z budżetem): dziś są tylko liczniki w `stats.json` i ocena wzrokowa.

### Znane uproszczenia benchmarku v0.1 (do poprawy)

- Ramiona wirnika to proste belki o zaokrąglonym przekroju, bez rzeźbienia i przejścia w miskę.
- Stopa i trzon to jedna gładka bryła bez żeber i otworów odciążających.
- Wnętrze (przekładnia, wałek, łożyska) nie jest modelowane: nie widać go z zewnątrz.
- Wymiary są szacunkami (S) i wyborami generatora (P): żaden nie pochodzi z karty produktu. Patrz [CAD_STANDARDS.md](CAD_STANDARDS.md).

## Jak zbudować

```
bash /x/Gra/heavy-queue/run.sh "kto: reel" "C:/Program Files/Blender Foundation/Blender 5.3/blender.exe" -b --factory-startup \
  --python tools/equipment_factory/build.py -- tools/equipment_factory/specs/reel_spin_3000_bench.json \
  X:/Gra/equipment-factory-builds/reel_spin_3000_bench --render all --export --blend
```

Sama budowa trwa ok. 9 s, wszystkie rendery (96 próbek, 1200×900, RTX 3080 OptiX) ok. 40 s, a eksport GLB ok. 12 s. Blender uruchamiamy tylko bez okna i tylko przez kolejkę ciężkich zadań.

## Przynęty na haczyk: stan na 2026-12-10 (generator 0.3.3)

Lista v0.4 z BAIT_GENERATOR_SPEC.md jest domknięta (0.3.0–0.3.3, zob. CHANGELOG): konik polny, przezroczyste skrzydła jętki, ochotka z głową, pory chleba w mapach, pęczek w kontakcie, włoski chrabąszcza, ruch przynęty w wodzie (`BaitMotion`) i przynęta na drucie haczyka z ekwipunku. Sprawdzone: QA fabryki 24/24, build Unity i smoke `hooks` OK (2026-12-10). Ruch w grze sprawdzony tylko tym, że siatka się porusza (smoke liczy ruchome siatki); zrzut nie pokazuje ruchu, ocena na żywo należy do użytkownika.

## Przynęty na haczyk: stan na 2026-12-09 (generator v0.2.0)

Etap 1 (v0.1) zaakceptowany. Specyfikacja: [BAIT_GENERATOR_SPEC.md](BAIT_GENERATOR_SPEC.md), iteracje: [VISUAL_QA.md](VISUAL_QA.md#przynęty-na-haczyk-v02-iteracje-2026-12-09).

### Zrobione w v0.2

- **Bake do GLB**: kolor, normalne i chropowatość z materiału Cycles; przynęta jako jedna siatka z jednym materiałem. Sprawdzone renderem GLB po imporcie.
- **23 przynęty** (6 z v0.1 poprawionych i 17 nowych): dendrobena (dwa razy przez głowę, pęczek 3), ochotka, pinkie, konopie, groch, kasza, pellet, ciasto, skórka chleba, pędrak, jętka, chrabąszcz, kulka czosnkowa, pop-up, ukleja przez grzbiet, martwa płoć.
- **LOD1** dla wszystkich poza rybami; **LOD0 haczyka** 454–758 tr.
- **Unity**: 18 modeli w `assets/models/baits/` (17,4 MB), `FloatRig.cs` wczytuje je przez ModelLibrary. Kod skompilowany Roslynem z bibliotekami Unity; **nie** zbudowany w Unity i nie uruchomiony w grze.

### Uczciwa ocena

Z bliska w Cycles najlepiej wyglądają robaki, pędrak, chrabąszcz, kulki, ciasto, groch i ryby. Słabiej: skórka chleba (rendery pokazują głównie miąższ, brzeg kanciasty po decymacji). W grze będzie mniej niż w renderach: SSS, mokry coat i przezroczystość nie przechodzą przez bake. Przynęta w wodzie ma ±25 % skali względem haczyka gracza.

### Otwarte

- `HookData.WeightG` w grze jest ok. 3× większe niż masa drutu z B-rep. Decyzja użytkownika: zostawić czy przeliczyć.
- Lista v0.3 w BAIT_GENERATOR_SPEC.md: konik polny, shader ruchu, przynęta niezależna od rozmiaru haczyka, poprawki jętki i chrabąszcza.


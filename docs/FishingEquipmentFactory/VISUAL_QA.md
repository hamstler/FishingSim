# Kontrola wizualna

Zasada: ocena tylko z renderów, które naprawdę powstały i zostały obejrzane. Udany build niczego nie dowodzi. Rendery: Cycles GPU (OptiX, RTX 3080), 96 próbek, odszumianie, AgX Medium High Contrast. Studio z `efactory/studio.py`.

## Zestaw ujęć (`build.py --render all`)

`01_three_quarter`, `02_front`, `03_back`, `04_left_crank`, `05_right`, `06_top`, `07_three_quarter_right`, makra `10_macro_spool`, `11_macro_roller`, `12_macro_knob`, `13_macro_cover`, `14_macro_line`, `15_macro_rotor`, poza `20_bail_open`. Do tego `check_glb.py`: `glb_three_quarter`, `glb_right` z wyeksportowanego GLB. Brakuje jeszcze ujęć siatki (wireframe) i arkusza materiałów: do zrobienia.

## Benchmark reel_spin_3000_bench: przebieg iteracji

### Iteracja 1 (pierwszy render)
- Wszystko prześwietlone: grafit wyglądał jak jasnoszary plastik, plecionka jak mięta. **Przyczyna:** światła studia ok. 8× za mocne (energia skalowana kwadratem odległości od zbyt wysokiej bazy). **Poprawka:** moc bazowa 4/1,3/3/2,2 W przy 0,4 m.
- Wirnik i szpula białe. **Przyczyna:** booleany zostawiły pusty slot materiału jako indeks 0. **Poprawka:** `geo.set_material` po booleanach.
- Bok korpusu jak ośmiokąt. **Przyczyna:** 9-punktowy wielokąt z małymi zaokrągleniami. **Poprawka:** obrys z 13 punktów kontrolnych przez zamknięty spline, resampling co 0,7 mm.
- Trzon za wysoki (80 mm). Zmniejszony do 72 mm (S).

### Iteracja 2
- Na pokrętle hamulca nie było żeberek. **Przyczyna:** bok profilu miał wierzchołki tylko na końcach, więc modulacja promienia nie miała na czym działać. **Poprawka:** zagęszczenie profilu co 0,25 mm (tak samo radełko zakrętki).
- Makro rolki czarne. **Przyczyna:** po obrocie wirnika rolka była po drugiej stronie, kamera patrzyła przez korpus. **Poprawka:** kierunek kamery liczony z położenia rolki (promieniowo na zewnątrz).
- Dodane ujęcie z otwartym kabłąkiem.

### Stan po iteracji 2 (arkusz: [renders/reel_spin_3000_bench_v0.1.jpg](renders/reel_spin_3000_bench_v0.1.jpg))
Dobrze:
- anodowana szpula z frezami i nadrukiem „3000”, krawędź polerowana;
- nawój plecionki z widocznymi pasmami;
- rolka z rowkiem i kołnierzami;
- śruby z gniazdem imbusowym;
- nadruk KAMINARI / RAIDEN 3000 na pokrywie;
- gałka EVA z porami.

Do poprawy:
- ramiona wirnika są proste i surowe (belki);
- trzon i stopa są gładkie i proste;
- przejście korpus–kołnierz jest mało wyraźne;
- brakuje linii podziału na trzonie;
- kabłąk w pozycji otwartej jest słabo widoczny w ujęciu 3/4;
- w GLB gałka jest za jasna (sheen) i brak mikrodetali (przed bake'iem).

## V0.2: przebudowa B-rep, iteracje clay (2026-12-09)

Rendery: `cad/clay.py` (Cycles, jednolity szary materiał, normalne przeliczone po spawaniu łatek OCC, ostre krawędzie powyżej 40°). Iteracje leżą w `X:\Gra\equipment-factory-builds\v02\clay\it01..it10` i `final`.

| Iteracja | Co było widać | Poprawka w generatorze |
|---|---|---|
| it01 | skrzynia jak tarcza na patyku; szpara między szyjką a stopką | szyjka wchodzi w stopkę |
| it02 | z przodu prostokątny blok | przekroje skrzyni zwężają się ku górze (zmienne odsunięcie liczone transformatą odległości; zwykłe odsunięcie pętliło się w ogonie) |
| it03 | loft stopki skręcony w odłamki | stopka jako soczewka przycięta walcami (siedzisko, odchudzenie końców) |
| it04–05 | szyjka falowała (11 ręcznych przekrojów), garb skrzyni za szyjką | szyjka z gładkich funkcji parametru (krzywa Béziera, rozszerzenia wykładnicze); skrzynia kończy się wyżej, szyjka przejmuje przejście |
| it06 | ukośne „odłamki” na szyjce po scaleniu | to były normalne OCC na ściankach przyciętych booleanem; clay spawa łatki i liczy normalne od nowa |
| it07 | korpus czysty | piasty korbki ze stopniem i kołnierzem |
| it08 | gałka korbki unosiła się obok | `export_gltf` build123d obracał części z `Location`; zastąpiony własnym `cad/glb.py` (teselacja globalna) |
| it08 | rotor i szpula „nieważne”, z ujemną objętością | obrót okresowej krzywej B-spline daje w OCC złą bryłę; profile to teraz 4 otwarte odcinki spline (`closed_splines`) |
| it09–10 | ramiona rotora jak cienkie pręty, warga szpuli jak blaszka, wysokie pokrętło | szersze i grubsze ramiona z rozszerzeniem przy misce, większe piasty, warga 2,8 mm z pełnym zaokrągleniem, pokrętło niższe i szersze (20 rowków) |

Stan końcowy V0.2 (arkusz [renders/reel_spin_3000_v0.2_clay.jpg](renders/reel_spin_3000_v0.2_clay.jpg)). Ocena moja, nie użytkownika.

Lepiej niż V0.1:
- gładkie powierzchnie B-spline bez fasetek i artefaktów wokseli;
- szyjka o zmiennym przekroju, płynnie przechodząca w skrzynię i stopkę;
- pusta szpula z prawdziwym rdzeniem i wargami;
- nawój jako osobna siatka.

Wciąż amatorskie, do zrobienia w V0.3:
1. Skrzynia: płaszczyzny boczne i górne z wyraźnymi liniami charakteru (krawędzie o zmiennym promieniu) zamiast jednego miękkiego loftu. Z tyłu i z góry wygląda jak zaokrąglony blok.
2. Rotor: okna odciążające między ramionami i rzeźbione przejście ramię–miska (dziś ramię jest tylko dołożone do miski).
3. Korbka: ramię z przetłoczeniem i zmianą przekroju, przegub składania; gałka bardziej rzeźbiona.
4. Kabłąk: bryła drutu nieważna w OCC (przeciąganie z przejściem ROUND); do przebudowy jako rura po krzywej z naprawą ścian.
5. Stopka: zaokrąglone tylko 2 z 16 krawędzi; zaokrąglenia o zmiennym promieniu albo loft z zaokrąglonym przekrojem.
6. Automatyczne dopasowanie do zdjęć: sylwetka z renderu z kamerą dopasowaną do *Fishing reel 2025 G1* i do 4 widoków Daiwa Freams, IoU i odległość Chamfera konturów, optymalizacja kilku parametrów obrysu w SciPy. Dziś proporcje są tylko odczytane ręcznie (REFERENCE_STUDY.md).

## Przynęty spinningowe: benchmark etapu 1 (generator lure_factory 0.1.0, 2026-12-09)

Rendery: `efactory/lure_blender.py` (Cycles, studio z `efactory/studio.py`, obiektyw 100 mm, kadr dobierany do bryły). Pełne PNG leżą w `X:\Gra\equipment-factory-builds\lures\renders\<id>\`. Arkusze:
- clay: [renders/lure_v0.1_clay.jpg](renders/lure_v0.1_clay.jpg);
- materiały: [renders/lure_v0.1_mat_1.jpg](renders/lure_v0.1_mat_1.jpg), [renders/lure_v0.1_mat_2.jpg](renders/lure_v0.1_mat_2.jpg), [renders/lure_v0.1_mat_3.jpg](renders/lure_v0.1_mat_3.jpg).

| Iteracja | Co było widać | Poprawka |
|---|---|---|
| clay 1 (minnow) | korpus jak cygaro, tępy ogon, oko wystaje kulą | nowa tabela przekrojów (wysoki grzbiet za głową, smukły trzon), oko w wgłębieniu z kopułką |
| mat 1–2 (minnow) | ciemny ster | rozpraszanie przez przezroczysty plastik widzi tło kamery |
| mat 1–2 (minnow) | folia jak piksele | folia diamentowa z iskrą w każdej komórce |
| clay 2 (wszystkie) | ripper: malowane oko lata nad główką; popper: oczy schowane w korpusie, widać tylko wgłębienia | błąd ramki: części wołane w ramce korpusu wstawiano jak w ramce świata, przesunięte o punkt holu. Nowe `Assembly.add_body`; ster, oczka i uszka minnowa też siedzą teraz dokładnie |
| clay 2 (swimbait) | głowa jak klocek, oko kulą, uskok między twardym a miękkim ogonem | nowa głowa (spadzisty pysk), oko w wgłębieniu, ogon wsunięty w gniazdo, asymetryczne zaokrąglenie przegubów, szczelina 2,4 mm |

### Ocena (moja, nie użytkownika)

Najlepsze, blisko zdjęcia produktowego:
- **obrotówka**: młotkowana paletka, strzemiączko, mosiężny korpus z rowkami, czerwony koralik, owijki drutu, kotwica w skali;
- **ripper na główce**: lakierowana kula z okiem, perłowa guma z brokatem, pierścienie, łopatka, hak wychodzący grzbietem.

Dobre, z widocznymi brakami:
- **minnow**:
  - plusy: proporcje, przezroczysty ster z holem, oko pod kopułką, gradient grzbiet/bok/brzuch, paski okonia, łuk skrzeli, kotwice na kółkach;
  - braki: folia czyta się jako regularne romby; korpus nie ma linii podziału formy ani rzeźby głowy (płytka pokrywa skrzelowa jest tylko malowana).
- **popper**: miseczka z holem wewnątrz, czerwona głowa, oczy.
- **wahadłówka**:
  - plusy: wykrój, czasza, otwory, kółka, kotwica #4;
  - braki: malowana strona zbyt matowa, a odblask lakieru rozlewa się szeroką plamą; brzeg blachy bez widocznej fazki.

Najsłabszy, czyli **swimbait**:
- segmenty czytają się jak osobne beczułki z prawie płaskimi czołami;
- prawdziwe swimbaity mają ciągły obrys, czoła ścięte w „V” lub kulisto wpuszczone, a ogniwa schowane w szczelinie;
- miękki ogon jest za blady, za mało przejrzysty i jednolity.

Arkusz osprzętu: kotwice #10–#2 (jedna brązowa), kółka #2–#4, agrafka i hak jigowy 2/0. Geometria w skali, czytelna z bliska. Agrafka z krętlikiem jest wyraźnie prototypowa: krętlik to gładka beczka, pętla agrafki bez zatrzasku.

Eksport do gry (`--export`), sprawdzony odczytem z powrotem JSON-a GLB:
- ripper: 105 936 trójkątów, skóra `SoftBody_Rig` z 5 kośćmi, punkty `pt_LineTie`, `pt_HookPoint`, `pt_CentreOfBody`;
- swimbait: 343 382 trójkątów, skóra `SoftTail_Rig` z 4 kośćmi, przeguby `Seg1`/`Seg2` i ogniwa jako `extras`, 8 punktów;
- obrotówka: 205 328 trójkątów, `BladeSpin` (obrót) i `Blade` (zawias) jako `extras`.

Tekstur jeszcze nie ma (0): materiały proceduralne nie są wypalone. To pierwszy punkt v0.2 dla gry.

### Do następnej wersji (v0.2), w tej kolejności
1. Swimbait: czoła segmentów w „V” / kulisto wpuszczone (bryła z cięciem, nie przeskalowanie przekroju), ciągły obrys z wyłączeniem szczeliny, ogniwa w kieszeniach, półprzezroczysty ogon z SSS.
2. Korpusy twarde: linia podziału formy (mikro-rowek), rzeźbiona pokrywa skrzelowa, gniazda oczek drutowych, kieszeń steru. Folia jako nieregularne łuski (Voronoi skalowane wzdłuż korpusu), nie romby.
3. Wahadłówka: fazka brzegu blachy, lakier o mniejszej chropowatości i cieńszym odblasku, wariant „naklejka holo”.
4. Wypalanie materiałów do tekstur (albedo, normal, ORM; 1024 dla przynęt do 10 cm, 2048 dla większych), decymacja do budżetów hero, LOD1–3, eksport GLB do gry z teksturami i skórą ogona. Kontrola po imporcie: punkty, przeguby, kości.
5. Agrafka z krętlikiem (krętlik baryłkowy z pierścieniami, zatrzask agrafki), krętlik łożyskowy, przypon stalowy.
6. Brakujące rodziny: crank, jerk, vib, pencil, shad, tail-spinner, spinnerbait, cykada, twister, worm, craw, stick, frog, główka offsetowa.
7. Warianty serii (rozmiary, kolory z `generate_tackle.py`) i podpięcie do Unity: dopiero po akceptacji benchmarku.

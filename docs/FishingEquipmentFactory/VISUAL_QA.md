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

## Przynęty spinningowe: v0.2 (generator lure_factory 0.2.0, 2026-12-09)

Poprawki według listy powyżej (użytkownik: „Poprawiaj wg listy v0.2”). Arkusze:
- [renders/lure_v0.2_mat_1.jpg](renders/lure_v0.2_mat_1.jpg): minnow (bok, 3/4, oko, ster, uszko kotwicy, pokrywa skrzelowa w clay), swimbait (3/4, przegub, ogon);
- [renders/lure_v0.2_mat_2.jpg](renders/lure_v0.2_mat_2.jpg): swimbait z boku i z góry, wahadłówka (3/4, góra, spód, brzeg), popper;
- [renders/lure_v0.2_snap.jpg](renders/lure_v0.2_snap.jpg): agrafka z krętlikiem;
- [renders/lure_v0.2_game.jpg](renders/lure_v0.2_game.jpg): GLB z gry z jego własnymi materiałami (tryb `game`). Kolumny: hero, LOD2, LOD3.

| Punkt listy | Zrobione | Stan na renderze |
|---|---|---|
| 1. Swimbait | przegub kula–gniazdo (walce wokół osi zawiasu, szczelina 1,2 mm stała przy skręcie), zaokrąglona krawędź czoła, ogniwa na osi, ogon z ciemniejszym grzbietem | ciągły obrys z wąską, równą szczeliną; segmenty nie czytają się już jak beczułki. Ogniwa schowane w szczelinie, ale nos tylnego segmentu nie ma wyciętej kieszeni |
| 2. Korpusy twarde | wypukła pokrywa skrzelowa w geometrii i malowana linia na tej samej krawędzi; kołnierze oczek drutowych i uszka holu; linia podziału formy w bumpie; folia z łusek | łuski czytają się jak łuski (jasny przód, cień pod poprzednią). Pokrywa skrzelowa widoczna w clay i w świetle bocznym. Kieszeni steru nie ma |
| 3. Wahadłówka | goła fazka brzegu (farba kończy się przed nią), lakier gładszy | brzeg widać jako cienką jasną linię. Odblask lakieru nadal jest dużą plamą, ale to odbicie softboxa w gładkim lakierze, nie chropowatość. Wariantu „naklejka holo” nie ma |
| 4. Gra | wypalanie, decymacja, LOD1–3, skóra, kontrola po odczycie (`efactory/lure_game.py`) | hero i LOD1 wyglądają jak master. Przezroczysty ster jako transmisja |
| 5. Osprzęt | agrafka z krętlikiem baryłkowym i zatrzaskiem | czytelna z bliska: oczka w dwóch płaszczyznach, baryłka, zatrzask zakręcony na nodze. Pętla agrafki trochę długa. Krętlika łożyskowego i przyponu nie ma |

Błędy znalezione po drodze i poprawione:
- Importer glTF Blendera 5.x dokłada do kości kształt „Icosphere” 1 m. Psuł kadr GLB ze skórą (przynęta wychodziła malutka); teraz jest usuwany.
- Ster i kopułka oka szły do GLB jako białe, nieprzezroczyste. Teraz idą jako materiały czynnikowe z transmisją i IOR.
- Kotwice na LOD2 po decymacji zapadały się w czarne płetwy. Teraz druty LOD-ów pochodzą z buildów generatora o mniejszej gęstości (`LURE_TESS`), a decymowane są tylko korpusy.

Eksport do gry (raport `X:\Gra\equipment-factory-builds\lures\game\<id>_game.json`, z odczytu GLB):

| Przynęta | Master | Hero | LOD1 | LOD2 | LOD3 | Tekstury | Skóra | Punkty / przeguby |
|---|---|---|---|---|---|---|---|---|
| minnow 90 | 268 162 | 59 986 | 11 995 | 4 798 (4 500) | 3 182 (2 400) | 1024 | — | 6 / 8 |
| wahadłówka 18 g | 204 272 | 29 994 | 6 000 | 1 894 (1 800) | 1 370 (900) | 1024 | — | 2 / 3 |
| obrotówka nr 3 | 205 328 | 39 994 | 7 995 | 2 711 (2 500) | 1 529 (1 200) | 1024 | — | 3 / 3 |
| ripper 10 cm | 105 964 | 39 993 | 7 996 | 1 996 | 754 (500) | 1024 | 5 kości | 3 / 0 |
| swimbait 160 | 383 366 | 79 981 | 16 058 | 6 310 (6 000) | 3 516 (3 000) | 2048 | 4 kości | 8 / 10 |
| popper 60 | 214 230 | 39 993 | 8 080 | 4 243 (4 000) | 3 082 (2 200) | 1024 | — | 6 / 8 |

W nawiasach budżet, gdy został przekroczony.

Budżety LOD2–3 podniosłem w specach:
- Dawne 500–1000 trójkątów nie mieszczą osprzętu: 2 kotwice i 3 kółka w najprostszej formie (4 boki, zadziory pominięte) to ok. 2 tys.
- LOD3 nadal przekracza budżet o 25–50 %, bo każda część zachowuje min. 48 trójkątów, a korpusy min. 35 % budżetu.
- Do decyzji: LOD3 bez kółek (kotwica wprost na uszku) albo budżety jak w tabeli.

### Ocena (moja, nie użytkownika)

- Swimbait wyraźnie lepszy niż w 0.1. Wciąż jednak najsłabszy z masterów: wzór pstrąga jest prosty, a ogon jednolity.
- Minnow i popper zyskały rzeźbę i łuski.
- Wersja do gry: hero i LOD1 w pełni czytelne.
- Ograniczenia na LOD2–3:
  - paletka obrotówki ma smugi normal mapy (wypalona z gęstej blachy, nałożona na zdecymowaną);
  - ripper na LOD3 jest kanciasty (754 trójkąty na skórowaną gumę);
  - oczy na LOD3 to trójkąty;
  - z daleka wszystko to ma rozmiar kilku pikseli, ale tego nie sprawdziłem w grze.

### Do następnej wersji (v0.3)
1. Brakujące z v0.2: kieszeń steru, wariant „naklejka holo”, krętlik łożyskowy, przypon stalowy, kieszeń ogniwa w nosie segmentu swimbaita.
2. LOD2–3:
   - normal map wypalana high→low zamiast reliefu shaderów;
   - paletka obrotówki decymowana z zachowaniem obrysu;
   - decyzja o kółkach na LOD3.
3. Brakujące rodziny (punkt 6 listy v0.2).
4. Warianty serii i Unity: po akceptacji benchmarku.

## Przynęty spinningowe: v0.3 (generator lure_factory 0.3.0, 2026-12-09)

Poprawki według listy v0.3 powyżej (użytkownik: „Dalej: v0.3”). Rodziny i warianty serii nie wchodzą w ten krok. Arkusze:
- [renders/lure_v0.3_pockets.jpg](renders/lure_v0.3_pockets.jpg), clay: kieszeń steru minnowa (od dołu i z boku), swimbait wygięty o 28° na obu przegubach (z góry i z bliska na kieszeń ogniwa);
- [renders/lure_v0.3_hardware.jpg](renders/lure_v0.3_hardware.jpg): wahadłówka z naklejką holo (3/4 i z góry), arkusz osprzętu z krętlikami łożyskowymi, przypon stalowy (cały w clay, krętlik i agrafka w materiale);
- [renders/lure_v0.3_lod.jpg](renders/lure_v0.3_lod.jpg): GLB z gry z własnymi materiałami, LOD2 i LOD3 (obrotówka, minnow, swimbait, ripper, popper).

| Punkt listy | Zrobione | Stan na renderze |
|---|---|---|
| Kieszeń steru | `HardBody.add_slot`: wciśnięcie powierzchni w oknie wokół nasady steru, 0,7 mm u wylotu, ścianki miękkie 0,28 mm | czyta się jako wklejony ster: wąski cień wokół nasady. Pierwsza wersja (ścianki 0,12 mm, głębokość = cała wsuwka) rwała powierzchnię w piłę, bo rzędy siatki są co ok. 0,3 mm |
| Kieszeń ogniwa swimbaita | szczelina w czapce nosa tylnego segmentu (wysokość = drut + 0,9 mm, szerokość do skrętu granicznego) | przy wygięciu 28° widać ciemną szczelinę, w której ogniwo ma miejsce. Nowa opcja renderu `--yaw` |
| Naklejka holo | wariant `lure_spoon_classic_18_holo`: komórki 0,45 mm, odcień od kąta patrzenia, 0,08 mm uskoku na brzegu, półprzezroczyste paski na wierzchu | z góry widać tęczowe komórki i brzeg naklejki. W 3/4 efekt jest słaby: przy tym świetle dominuje srebro. Naklejka jest prostokątna z zaokrągleniami, a nie wycięta po obrysie blachy |
| Krętlik łożyskowy | `bearing_swivel` #1–#4: korpus z beczułką, fazkami i zawiniętym kapturkiem, trzpienie z oczkami, kółka zgrzewane | proporcje i budowa czytelne z bliska. W materiale polerowany korpus wychodzi prawie czarny: lustro odbija ciemną podłogę studia. W grze zależy to od otoczenia |
| Przypon stalowy | `steel_leader` / rodzina `leader`: krętlik, drut w powłoce przez kółko i tulejkę, tulejka dolna, agrafka; węzły Swivel / Wire / Snap, punkty LineTie / LureClip | drut i tulejki czytelne. Drut wisi prosto (poza spoczynkowa), giąć ma go gra |
| LOD: normal high→low | normal mapa wypalana na każdy poziom osobno z mastera na zdecymowaną siatkę | smugi na paletce obrotówki zniknęły. Na lustrzanej paletce LOD2 widać płaskie trójkąty w odbiciu, na LOD3 falisty brzeg młotkowania przy krawędzi |
| LOD: paletka z obrysem | decymacja z poprawką współczynnika według zmierzonej liczby trójkątów, min. 24 na część | obrys paletki zostaje |
| LOD3: kółka | decyzja: 1 zwój zamiast 2 na LOD3 (drugi jest poniżej piksela) | z odległości LOD3 nie do odróżnienia |

Eksport do gry (trójkąty z odczytu GLB; w nawiasie budżet, gdy przekroczony):

| Przynęta | Master | Hero | LOD1 | LOD2 | LOD3 |
|---|---|---|---|---|---|
| minnow 90 | 268 162 | 59 986 | 11 995 | 4 511 (4 500) | 2 417 (2 400) |
| wahadłówka 18 g okoń | 204 272 | 29 994 | 6 000 | 1 894 (1 800) | 986 (900) |
| wahadłówka 18 g holo | 204 272 | 29 994 | 6 000 | 1 894 (1 800) | 986 (900) |
| obrotówka nr 3 | 205 328 | 39 994 | 7 995 | 2 511 (2 500) | 1 238 (1 200) |
| ripper 10 cm | 105 964 | 39 993 | 7 996 | 1 996 | 668 (500) |
| swimbait 160 | 396 806 | 79 987 | 16 079 | 6 037 (6 000) | 3 022 (3 000) |
| popper 60 | 214 230 | 39 993 | 8 011 | 4 017 (4 000) | 2 228 (2 200) |

LOD3 mieści się teraz w budżecie z dokładnością do 3 % u minnowa, obrotówki, swimbaita i poppera (w v0.2: 25–50 % ponad). Wyjątki:
- wahadłówka +10 %: 2 kółka i kotwica to już 672 z 900 trójkątów;
- ripper +34 %: sam hak jigowy to 492 z 500. Budżet 500 dla rippera jest nierealny. Propozycja: 900.

### Ocena (moja, nie użytkownika)

- Wszystkie brakujące elementy listy v0.2 są w modelu.
- Najlepiej wypadły:
  - kieszeń steru;
  - krętlik łożyskowy.
- Najsłabiej:
  - naklejka holo, z bliska z góry przekonuje, w 3/4 ledwo widać;
  - ripper na LOD3, główka jigowa robi się ośmiościanem, a guma kanciasta. Z odległości LOD3 to kilka pikseli, ale tego w grze nie sprawdziłem.
- Normal mapa high→low usunęła smugi. Lustrzana paletka nadal zdradza płaskie trójkąty na LOD2: tego normal mapa nie ukryje bez gęstszej siatki paletki.

### Do następnej wersji (v0.4), propozycja
1. Naklejka holo wycięta po obrysie blachy i mocniejsza tęcza przy skośnym świetle.
2. Ripper: budżet LOD3 900 albo główka jigowa z buildu `LURE_TESS` (jak druty) zamiast decymacji.
3. Paletka obrotówki na LOD2–3 z buildu `LURE_TESS` zamiast decymacji.
4. Brakujące rodziny (punkt 6 listy v0.2), warianty serii i Unity po akceptacji benchmarku.

## v0.4 (2026-12-09), lista v0.4 punkty 1–3

Rendery:
- [renders/lure_v0.4_holo.jpg](renders/lure_v0.4_holo.jpg): wahadłówka holo v0.3 i v0.4 w 3/4 i z góry (master, materiał, v0.4 z `--floor 0.2`), hero GLB z gry, arkusz osprzętu w materiale z `--floor 0.2`;
- [renders/lure_v0.4_lod.jpg](renders/lure_v0.4_lod.jpg): GLB z gry LOD2 i LOD3 (obrotówka, ripper, wahadłówka okoń, wahadłówka holo). Do porównania v0.3: [renders/lure_v0.3_lod.jpg](renders/lure_v0.3_lod.jpg).

| Punkt listy | Zrobione | Stan na renderze |
|---|---|---|
| 1. Naklejka holo po obrysie, mocniejsza tęcza | brzeg naklejki liczony z półszerokości obrysu w każdym przekroju (margines 6 % szerokości), nasycenie rośnie i srebro maleje przy skośnym widoku | z góry naklejka idzie po obrysie i zwęża się do końców; z przodu i z tyłu kończy się prostym cięciem przed otworem. W 3/4 tęcza jest teraz wyraźna (fiolet, zieleń, błękit w komórkach). Hero GLB z gry: tęcza znika, zostaje srebro z paskami (wypiek utrwala jeden kąt) |
| 2. Ripper LOD3 | budżet 900, główka jigowa z buildu `LURE_TESS` (12 boków, 8 punktów profilu) zamiast decymacji | główka okrągła z okiem (v0.3: ośmiościan); 902 trójkąty. Guma nadal kanciasta: decymacja do ok. 270 trójkątów |
| 3. Paletka obrotówki LOD2–3 | paletka (i blacha wahadłówek) z `lb.blank_lod`, wypiekana na własnej siatce | obrys równy, młotkowanie i odbicie gładkie, bez płaskich trójkątów w lustrze (v0.3: płaskie ściany na LOD2, falisty brzeg na LOD3). Pierwsza próba (wypiek z mastera selected-to-active) dała czarne obrzeże: opis w LURE_GENERATOR_SPEC.md |
| Lustra w studiu | `--floor 0.2` w `lure_blender.py` | krętliki łożyskowe czytają się jako polerowany nikiel zamiast czarnych brył; brzeg blachy wahadłówki jasny |

Eksport do gry (zmienione przynęty; reszta jak w v0.3):

| Przynęta | Hero | LOD1 | LOD2 | LOD3 |
|---|---|---|---|---|
| wahadłówka 18 g okoń / holo | 29 994 | 6 000 | 1 792 | 984 (900) |
| obrotówka nr 3 | 39 994 | 7 995 | 2 494 | 1 324 (1 200) |
| ripper 10 cm | 39 993 | 7 996 | 1 998 | 902 (900) |

### Ocena (moja, nie użytkownika)

- Najlepiej: paletka obrotówki na LOD2–3 i blachy wahadłówek. Obrys i odbicie są czyste, a wcześniejsze błędy decymacji zniknęły.
- Naklejka holo w masterze jest teraz przekonująca także w 3/4. W grze bez własnego shadera będzie srebrna z paskami.
- Najsłabiej: guma rippera na LOD3. Z odległości LOD3 to kilka pikseli, ale w grze tego nie sprawdzałem.
- LOD3 obrotówki i wahadłówek nadal ponad budżetem o 9–10 %: osprzęt to większość trójkątów.

### Do następnej wersji (v0.5), propozycja
1. Guma rippera (i ogon swimbaita) na LOD2–3 z buildu `LURE_TESS` zamiast decymacji, z zachowaniem skóry ogona.
2. Korpus obrotówki (toczony) na LOD2–3 z buildu `LURE_TESS`; albo budżety LOD3 obrotówki 1350 i wahadłówek 1000.
3. Maska naklejki holo w teksturze (np. kanał R w ORM zamiast stałego 1) pod shader tęczy w Unity: dopiero razem z Unity.
4. Brakujące rodziny, warianty serii i Unity po akceptacji benchmarku.

## v0.5 (2026-12-09), lista v0.5 punkty 1–2

Render: [renders/lure_v0.5_lod.jpg](renders/lure_v0.5_lod.jpg), GLB z gry LOD2 i LOD3 (ripper, swimbait, obrotówka, minnow, popper; wszystkie przynęty wyeksportowane od nowa generatorem 0.5.0). Do porównania: [renders/lure_v0.4_lod.jpg](renders/lure_v0.4_lod.jpg).

| Punkt listy | Zrobione | Stan na renderze |
|---|---|---|
| 1. Guma rippera i ogon swimbaita na LOD2–3 | budowane od nowa (`soft_lod_size`), guma bez żeber w geometrii, żebra w mapie normalnych z mastera; wagi skóry liczone od nowa | ripper LOD2: gładka guma z żebrami, w tym kadrze nie do odróżnienia od mastera (v0.4: bryły). LOD3: 8 równych boków z żebrami z mapy (v0.4: zapadnięte bryły). Kopyto na LOD3 z zaokrąglonym brzegiem |
| 2. Korpus obrotówki | korpus i koraliki toczone z profilu po długości łuku, strzemiączko lżejsze (na LOD3 bez pierścieni na drucie); budżet LOD3 1400 | koralik na LOD3 jest kulką (v0.4: romb), korpus ma równe ścianki. Zmiana mała: obrotówka i tak trzymała kształt |
| Wahadłówki | budżet LOD3 1000 | bez zmian w geometrii (984 trójkąty) |

Błędy znalezione i poprawione po drodze:
- przebudowana guma traciła skórę w GLB (`skins []`): w Blenderze 3+ grupy wierzchołków są zapisane w siatce, a podmiana siatki je usuwała. Teraz wagi są liczone od nowa po podmianie; GLB LOD2–3 mają `SoftBody_Rig` i `SoftTail_Rig`;
- oczy główki (2 × 250 trójkątów) nie reagowały na `LURE_TESS` i zjadały minimum budżetu: teraz 16 punktów, na LOD3 wachlarz;
- kopyto na LOD3 z dwóch stożków miało czarny, poszarpany brzeg: normalna z mastera (zaokrąglony brzeg) była przy ostrym obrysie mocno odchylona. Kopyto ma teraz min. 3 rzędy przez grubość, a chybione piksele normal mapy zostają płaskie zamiast czarnych.

Eksport do gry (generator 0.5.0; w nawiasie budżet, gdy przekroczony):

| Przynęta | Hero | LOD1 | LOD2 | LOD3 |
|---|---|---|---|---|
| minnow 90 | 59 986 | 11 995 | 4 511 (4 500) | 2 417 (2 400) |
| wahadłówka 18 g okoń / holo | 29 994 | 6 000 | 1 792 | 984 |
| obrotówka nr 3 | 39 994 | 7 993 | 2 432 | 1 372 |
| ripper 10 cm | 39 993 | 7 996 | 2 022 (2 000) | 908 (900) |
| swimbait 160 | 79 987 | 16 079 | 6 044 (6 000) | 3 024 (3 000) |
| popper 60 | 39 993 | 8 011 | 4 017 (4 000) | 2 228 (2 200) |

Każdy poziom mieści się w budżecie z dokładnością do 1,3 %.

### Ocena (moja, nie użytkownika)

- Najlepiej: ripper LOD2. Siatka 4 razy lżejsza od LOD1, a w tym kadrze wygląda jak master.
- Ripper LOD3 i ogon swimbaita są teraz czyste: zamiast brył widać równe ścianki.
- Obrotówka zyskała mało, bo jej LOD-y były już przyzwoite. Jej budżet LOD3 podniosłem, nie zmieściłem.
- Nie sprawdzałem: wyglądu z odległości, z której gra pokaże LOD2–3 (kilkadziesiąt pikseli), ani gięcia przebudowanej gumy w ruchu (wagi są, animacji nie renderowałem).

### Do następnej wersji (v0.6), propozycja
1. Kontrolny render ruchu: ogon rippera i swimbaita wygięty kośćmi na każdym LOD-zie (sprawdzenie wag po przebudowie).
2. Arkusz „z odległości gry”: każda przynęta na LOD1–3 w rozmiarze, w jakim gra ją pokaże (np. 160 / 80 / 40 px), żeby ocenić, czy progi LOD są dobrze dobrane.
3. Maska naklejki holo w teksturze pod shader tęczy: dopiero razem z Unity.
4. Brakujące rodziny, warianty serii i Unity po akceptacji benchmarku.

## v0.6 (2026-12-09), lista v0.6 + nowe rodziny

Rendery:
- [renders/lure_v0.6_bend.jpg](renders/lure_v0.6_bend.jpg): gumy wygięte kośćmi o 14° na kość (3 kości), widok z góry, hero / LOD1 / LOD2 / LOD3;
- [renders/lure_v0.6_lodcheck.jpg](renders/lure_v0.6_lodcheck.jpg): arkusz „z odległości gry”, 15 przynęt w szerokości 80 px, piksele powiększone bez wygładzania, pod każdą kolumną błąd względem hero;
- [renders/lure_v0.6_families.jpg](renders/lure_v0.6_families.jpg): nowe rodziny (master, Cycles).

| Punkt listy | Zrobione | Stan |
|---|---|---|
| 1. Gięcie ogonów na każdym LOD-zie | `lure_blender.py --bend DEG` wygina łańcuch kości (bez kości głównej); render ripper, swimbait, twister, worm, stick | wagi działają na każdym poziomie: guma gnie się równo, bez oderwanych wierzchołków. Główka i ołów stoją w miejscu |
| 2. Arkusz z odległości gry | `--sizes 320,160,80,40` + `--frame` (wspólny kadr wszystkich poziomów), `cad/lure_lodcheck.py` liczy błąd koloru i obrysu, wskazuje najtańszy poziom w tolerancji (kolor 4 %, obrys 8 %) | tabela niżej |
| 3. Maska holo | odłożona do Unity (decyzja z listy) | — |
| Nowe rodziny | crank, jerk, vib, pencil, shad (woblery), twister, worm (guma na główce), stick na zestawie Texas (nowy budowniczy `softbait_texas`: ołów przelotowy + hak offsetowy EWG ukryty w gumie) | render rodzin |

Błędy znalezione i poprawione po drodze:
- kolory gum ze specu były wartościami sRGB podanymi jako liniowe (guma wychodziła wyblakła); spec ma teraz kolory liniowe i pole `colour_space`;
- przy gięciu kość główna przesuwała ołów: `pose_bend` jej nie rusza;
- `blank()` (płytki, sterami, paletki) miał grubość od −t do 0 zamiast od 0 do t; na LOD-ach obrys przesuwał się o grubość;
- maska obiektu w lodcheck brana z koloru zawodziła na srebrze na szarym tle (vib 13–27 % „błędu obrysu”): rendery są teraz na przezroczystym filmie, maska to alfa;
- twister LOD2 miał 8–10 % błędu obrysu: część to przesunięcie kadru o 1 px między poziomami (teraz `--frame`), część to za rzadki ogon (gęstsze próbkowanie ogona curl na LOD-ach).

Najtańszy poziom w tolerancji (kolor ≤ 4 %, obrys ≤ 8 %; w nawiasie szerokości, przy których się zmienia; pełna tabela: [renders/lure_v0.6_lodcheck.md](renders/lure_v0.6_lodcheck.md)):

| Przynęta | 320 px | 160 px | 80 px | 40 px |
|---|---|---|---|---|
| minnow 90, jerk 100, pencil 90, popper 60, vib 70 | LOD3 | LOD3 | LOD3 | LOD3 (minnow LOD2) |
| crank 70 | LOD2 | LOD2 | LOD2 | LOD2 |
| shad 80 | LOD2 | LOD3 | LOD3 | LOD3 |
| swimbait 160 | LOD2 | LOD2 | LOD3 | LOD2 |
| ripper 100 | LOD2 | LOD2 | LOD2 | LOD3 |
| twister 60, worm 80, stick 100 | LOD2 | LOD2 | LOD2 | LOD2 |
| wahadłówki (okoń, holo), obrotówka | LOD1 | LOD1 | LOD1 | LOD1 |

Proponowane progi przełączania (szerokość przynęty na ekranie):
- woblery: hero ≥ 320 px, LOD1 160–320, LOD2 80–160, LOD3 < 80. Pomiar pozwalałby na LOD3 już przy 320 px (poza crankiem), ale trzymam zapas, bo pomiar jest z jednego kąta i jednego światła;
- gumy: hero ≥ 320, LOD1 160–320, LOD2 < 160; LOD3 dopiero poniżej 40 px (przy 40 px LOD3 nie mieści się jeszcze w tolerancji: stick kolor 4,9 %, worm 5,0 %, twister obrys 10,7 %);
- blachy (wahadłówki, obrotówka): LOD1 przy każdej odległości, dopóki LOD2–3 mają za małe tekstury (niżej).

### Ocena (moja, nie użytkownika)

- Woblery mają LOD-y z dużym zapasem: LOD3 (~2,4 tys. trójkątów) mieści się w tolerancji nawet przy 320 px. Można by zejść z budżetami.
- Gumy gną się czysto na każdym poziomie. LOD3 jest jednak kanciasty (6–8 boków widać na ekranie: worm, stick, korpus twistera), więc w praktyce gumy kończą na LOD2.
- Blachy przegrywają kolorem, nie kształtem: obrys LOD2–3 ma 2–5 %, ale kolor 6–11 %. Przyczyną jest tekstura poziomu (256 px na LOD2, 128 na LOD3): rozmywa paski i zmienia odblask lustra. To trzeba poprawić teksturą, nie siatką.
- Stick: na hero i LOD1 po wygięciu widać ciemne smugi wzdłuż gładkiego walca. To cienkie trójkąty po decymacji; hero gładkiej gumy trzeba budować od nowa, a nie decymować z mastera.
- Nie sprawdzałem: gięcia w ruchu (animacji), widoku spod wody i w innym świetle niż studio. Nowe rodziny nie mają zdjęć porównawczych z gry.

### Do następnej wersji (v0.7), propozycja
1. Tekstury blach na LOD2–3: osobny bake w większym rozmiarze (np. 512 / 256) albo kolor z parametrów zamiast z obrazka; cel: wahadłówka i obrotówka w tolerancji na LOD2.
2. Hero i LOD1 gładkich gum (stick, worm) budowane od nowa z przekroju zamiast decymacji (smugi przy gięciu); LOD3 gum z 10–12 bokami.
3. Brakujące rodziny: craw, frog, tail-spinner, spinnerbait, cykada, główka offsetowa jako osobny produkt.
4. Maska holo i Unity po akceptacji benchmarku.

## v0.7 (2026-12-09): serie, rozmiary, kolorystyki, nowe rodziny, gumy na główce offsetowej

Rendery (Cycles, środkowy rozmiar w każdej kolorystyce, ostatni wiersz: rozmiary w jednej skali):
- przegląd wszystkich serii: [renders/lure_v0.7_overview.jpg](renders/lure_v0.7_overview.jpg);
- arkusz na serię: `renders/lure_v0.7_<seria>_catalog.jpg` (20 plików), np. [renders/lure_v0.7_softbait_craw_catalog.jpg](renders/lure_v0.7_softbait_craw_catalog.jpg). Arkusze gum mają pod rozmiarami wiersze „· główka offsetowa N g”;
- żaba po przeróbce: [renders/lure_v0.7_frog_detail.jpg](renders/lure_v0.7_frog_detail.jpg) i [renders/lure_v0.7_frog_catalog.jpg](renders/lure_v0.7_frog_catalog.jpg).

| Punkt | Zrobione | Stan |
|---|---|---|
| Rozmiary | 3–4 rozmiary na serię (blachy, woblery, gumy), 74 geometrie | wszystkie zbudowane, wypalone i wyrenderowane bez błędów |
| Kolorystyki | 6–10 na serię, w tym kolory z dwóch warstw i plamy | tekstury kolorystyk wypalone dla każdego rozmiaru (`<id>_textures/<kolorystyka>/`) |
| Nowe rodziny | tail-spinner, bladebait (cykada), spinnerbait, craw, frog, główka offsetowa jako produkt | zbudowane i wyrenderowane |
| Gumy na główce offsetowej (prośba użytkownika) | rodzina `softbait_offset`, pole `rigs` w serii; craw, ripper, twister, worm, stick: 18 zestawów | hak dobierany automatycznie do długości i grubości gumy, grot pod grzbietem (zestaw skin-hooked) albo wyprowadzony (Texposed); notka w manifeście mówi który |
| Żaba („nie wygląda jak prawdziwa przynęta”) | korpus-kropla z płaskim brzuchem, oczy na kopczykach, dwie nogi z tylnych narożników, ciemny grzbiet w plamy, jasny brzuch, brodawkowata skóra | przed: fasola z oczami po bokach, jedna kępka nóg z tyłu, jednolity kolor; po: render wyżej. Do oceny użytkownika |

### Automatyczna kontrola (budżety trójkątów), stan po tej partii

Tabela w ASSET_REGISTRY.md (kolumna „Uwagi”). Wynik: 52 poziomy LOD2/LOD3 ponad budżetem o więcej niż 3 %. Hero i LOD1 mieszczą się wszędzie. Przyczyną są części budowane od nowa na niższej teselacji (druty, haki, nogi, gumy), które same przekraczają budżet:
- żaba: LOD3 2,3–2,4 tys. przy budżecie 1,2 tys. (+93–103 %), LOD2 +22–33 %. Nogi (24–28 pasków spódniczki) i podwójny hak zajmują cały budżet;
- bladebait: LOD2 +12 %, LOD3 +14 % we wszystkich rozmiarach;
- gumy na główce offsetowej: LOD2 do +27 %, LOD3 do +34 % (craw, ripper 14, stick 13, worm 12). Hak offsetowy i główka dochodzą do gumy;
- najdłuższe gumy bez zestawu (ripper 14, worm 12, stick 13, craw 10): LOD2 +8–21 %, LOD3 +3–18 %. Liczba pierścieni gumy rośnie z długością;
- tail-spinner LOD3 +6 %.

To nie przechodzi kontroli i jest pierwsze do poprawy (budżety dla gum liczone razem z hakiem, mniej pasków nóg żaby na LOD2–3, LOD3 bladebaita).

### Ocena (moja, nie użytkownika)

- Kolorystyki czytają się dobrze w studio. Tail-spinner w kolorze srebrnym ma ciemne pióro (lustro bez otoczenia odbija szare tło studia); w grze zależy od nieba.
- Główka jigowa craw ma stały brązowy kolor we wszystkich kolorystykach; tak bywa w sklepach, ale to wybór, nie pomiar.
- Lineupy blach były w widoku z boku i pokazywały same krawędzie. Teraz są z góry.
- Spódniczki (spinnerbait, żaba) są sztywne: paski nie mają kości, gną się tylko w renderze statycznym.
- Masa: woblery puste, builder jej nie liczy. Główka craw 10 cm ma 12,9 g przy 14 g w grze (reszta to guma).
- Nie sprawdzałem: kontroli „z odległości gry” (lodcheck) dla nowych rodzin i rozmiarów, widoku spod wody, gięcia gum z hakiem offsetowym.

## v0.7.1 (2026-12-09): budżety LOD i kontrola z odległości gry dla nowych rodzin

Nowa zasada od użytkownika (przez sesję nadrzędną): partia, która przejdzie automatyczne QA z progami, idzie dalej bez czekania na ocenę; co nie przechodzi, jest raportowane tutaj.

Rendery: [renders/lure_v0.7.1_lodcheck.jpg](renders/lure_v0.7.1_lodcheck.jpg) (13 przynęt: hero / LOD1 / LOD2 / LOD3 przy 320 / 160 / 80 / 40 px, piksele powiększone bez wygładzania), pełna tabela: [renders/lure_v0.7.1_lodcheck.md](renders/lure_v0.7.1_lodcheck.md).

### Kontrola 1: budżety trójkątów (wszystkie 92 geometrie, każdy poziom)

**Przechodzi**: 0 poziomów ponad budżet o więcej niż 3 % (w 0.7.0 było 52). Tabela w ASSET_REGISTRY.md. Co zmieniono (szczegóły w LURE_GENERATOR_SPEC.md, „Od 0.7.1”):
- druty na LOD2–3: płaskie końce, bez zadziorów na hakach jigowych i offsetowych, kółka łącznikowe 1 zwój płaskownika (96 zamiast 384 trójkątów);
- gumy: pierścienie nie rosną z długością (ripper 14 cm miał 1442 trójkąty samej gumy na LOD2, teraz 1050);
- spódniczki i nogi żaby: mniej pasków na LOD-ach, ale paski mastera; podmieniane na każdym LOD-zie (decymacja mieszała ich kolory: na LOD1 spinnerbaita pojawiały się czarne paski);
- budżety podniesione tam, gdzie osprzęt sam przekracza stary budżet (zapisane w specu i w dokumentacji): zestawy offsetowe LOD2 +250 / LOD3 +100, żaba 3000 / 1900, spinnerbait 4800 / 2700, tail-spinner LOD3 1500.

### Kontrola 2: z odległości gry (kolor ≤ 4 %, obrys ≤ 8 % względem hero)

Najtańszy poziom w tolerancji przy 160 px (pełna tabela w pliku):

| Przynęta | Wynik | Uwagi |
|---|---|---|
| ripper 10, worm 10 offset, stick 10 offset, twister 8 | **LOD3** | **ripper LOD3 domknięty**: 12 boków zamiast 8; w 0.6 gumy kończyły na LOD2 (kanciaste) |
| craw 8, craw 10 offset | LOD2 (craw 8: LOD3 od 80 px) | LOD3 kolor 4,7–4,8 % |
| bladebait 14 | LOD1 | LOD2–3 kolor 4,2–4,9 % (tuż nad progiem), obrys 2–3 % |
| wahadłówka 18, obrotówka 3 | LOD1 | **blachy powyżej LOD1 nie domknięte**, niżej |
| tail-spinner 14 | LOD1 (LOD2 od 80 px) | LOD3: paletka wychodzi jasna (13 % koloru) |
| żaba 6 | LOD1 | LOD2–3 obrys 10–12 %: mniej pasków nóg |
| główka offsetowa 5 | hero (LOD1 od 80 px) | hak na LOD2–3 wychodzi jasny zamiast czarnego |
| spinnerbait 14 | hero | spódniczka: obrys 12 % już na LOD1 (60 % pasków) |

Blachy (wahadłówka, obrotówka): sprawdziłem dwie hipotezy z v0.6 i obie odrzuciłem pomiarem:
- tekstura LOD2–3 512 / 256 px zamiast 256 / 128: błąd bez zmian (obrotówka co do dziesiątej części procenta);
- gęstsza czasza (8 pierścieni zamiast 4 na LOD2): wahadłówka 8,7 → 9,0 %.

Mapa różnic pokazuje błąd na krawędziach pasków farby i na rancie, nie w odbiciu. Mapowanie UV jest takie samo (oba z `planar_uv` przed tłoczeniem), więc przyczyna nie jest jeszcze ustalona. Na dziś blachy zostają na LOD1 przy każdej odległości (wahadłówka LOD1 = 6000 trójkątów).

### Ocena (moja, nie użytkownika)

- Budżety są domknięte w całym katalogu, a gumy są teraz najtańsze z rodzin: LOD3 w tolerancji już przy 320 px.
- Spódniczki (spinnerbait, nogi żaby) nie przechodzą kontroli obrysu, bo każdy usunięty pasek widać jako różnicę. Metryka obrysu jest dla rzadkich cienkich pasków bardzo surowa; czy z odległości gry to przeszkadza, oceni dopiero widok w grze.
- Druty i paletki z prostym przekrojem na LOD2–3 łapią światło płaską ścianką: czarny hak i paletka tail-spinnera wychodzą jaśniejsze. Poprawka wymaga więcej boków drutu, więc kosztuje budżet w całym katalogu; nie zrobione.
- Nie sprawdzałem: woblerów po zmianach drutów (kotwice i kółka się zmieniły; v0.6 dawała im duży zapas), widoku spod wody.

### Do następnej wersji, propozycja
1. Blachy: znaleźć przyczynę różnicy pasków (porównać wypieki w przestrzeni UV mastera, nie w atlasie poziomu).
2. Druty LOD2–3: przekrój 5–6 boków albo obrócony kwadrat (ciemny hak), w budżetach.
3. Spódniczki: na LOD1 wszystkie paski z mniejszą liczbą rzędów; kontrola obrysu dla pasków z tolerancją na pojedyncze paski.

## v0.8 (2026-12-10): otwarte punkty LOD z 0.7.1 (blachy powyżej LOD1, spódniczki, hak offsetowy) + nowe serie metalu

Zadanie z sesji nadrzędnej: domknąć otwarte punkty z 5f8ee01 bez czekania na ocenę, jeśli QA przechodzi. Prośba użytkownika: „Fix the open LODs”.

Rendery: [renders/lure_v0.8_lodcheck.jpg](renders/lure_v0.8_lodcheck.jpg) (12 przedstawicieli: hero / LOD1 / LOD2 / LOD3 przy 160 / 80 / 40 px, piksele powiększone bez wygładzania), pełna tabela: [renders/lure_v0.8_lodcheck.md](renders/lure_v0.8_lodcheck.md); arkusze katalogu nowych serii `renders/lure_v0.8_<seria>_catalog.jpg`.

### Kontrola 1: budżety trójkątów

Przedstawiciele: wszystkie poziomy w budżecie (decymacja nie dopuszcza już 2 % ponad). Budżety podniesione i zapisane w specach: obrotówka z ołowianą główką LOD2 / LOD3 2900 / 1550, obrotówka z chwostem 3300 / 2100. Pełne przeliczenie katalogu: patrz „Nie sprawdzone” niżej.

### Kontrola 2: z odległości gry (kolor ≤ 4 %, obrys ≤ 8 % względem hero)

Najtańszy poziom w tolerancji przy 160 / 80 / 40 px (w nawiasie 0.7.1 przy 160 px):

| Przynęta | 160 px | 80 px | 40 px | Co zmieniło wynik |
|---|---|---|---|---|
| wahadłówka 18 | **LOD3** (LOD1) | **LOD3** | **LOD3** | normalne blachy z mastera |
| obrotówka okrągła 3 | **LOD2** (LOD1) | **LOD2** | **LOD3** | normalne z mastera, koraliki |
| tail-spinner 14 | **LOD2** (LOD1) | **LOD2** | **LOD2** | paletka przebudowywana na kółku, szorstki hak |
| żaba 6 | LOD1 (LOD1) | **LOD2** | **LOD2** | nogi: skrzyżowane wstążki, układ UV pasków |
| główka offsetowa 5 | **LOD1** (hero) | LOD1 | hero¹ | hak 6 boków + szorstki materiał: hak jest czarny |
| spinnerbait 14 | hero (hero) | LOD1 | LOD1 | paski leżą płasko na kołnierzu: obrys LOD2 13 → 6 % |
| obrotówka z chwostem 3 (nowa) | LOD2 | LOD2 | LOD2 | |
| obrotówka z główką 12 (nowa) | LOD2 | **LOD3** | **LOD3** | |
| wahadłówka szeroka 15 (nowa) | LOD2 | **LOD3** | **LOD3** | |
| wahadłówka wąska 14 (nowa) | LOD1 | LOD1 | LOD1 | LOD2: kolor 4,8–5,6 % |
| obrotówka długa (willow) 3 (nowa) | hero | LOD1 | LOD2 | LOD3: kolor 9,5–11 % |
| pilker 40 g (nowy) | hero | hero | hero | LOD1: kolor 4,9 / 6,5 / 8,8 % (tłoczenie młotkowe) |

¹ Przy 40 px drut główki offsetowej ma 1 piksel; obrys 17 % to różnica jednego piksela na całej długości haka, także LOD1 względem hero. Przy 80 px wszystkie poziomy są w tolerancji obrysu.

### Ocena (moja, nie użytkownika)

- **Domknięte**: blachy (wahadłówka klasyczna do LOD3, obrotówka okrągła do LOD2–3), hak główki offsetowej (ciemny na każdym LOD-zie), paletka tail-spinnera, nogi żaby (LOD2 od 80 px).
- **Prawie**: spinnerbait LOD2 przy 80 / 40 px: kolor 5,0 / 4,3 %, obrys 8,1 / 7,8 %. Na zbliżeniu (renders/lure_v0.8_lodcheck.jpg) LOD-y wyglądają jak hero; reszta błędu to pojedyncze paski i druty o grubości piksela.
- **Otwarte**:
  - wahadłówka wąska LOD2: kolor ok. 5 %, choć na zbliżeniu nie widzę różnicy (odblask na wąskiej blasze);
  - willow LOD3: mosiężny korpus pod paletką wychodzi jaśniejszy;
  - pilker: tłoczenie młotkowe daje odblaski mniejsze niż piksel. Każdy poziom (inna tekstura i siatka) uśrednia je inaczej, więc nawet LOD1 nie mieści się w tolerancji koloru; tę różnicę widać tylko w porównaniu piksel w piksel. Naprawa (mapa normalnych z rozmytym tłoczeniem na LOD-ach albo szorstkość rosnąca z odległością w shaderze gry) jest do następnej wersji.
- **Nie sprawdzone**: pełne przeliczenie 103 pozostałych geometrii z nowymi zasadami (budżety i wygląd) idzie w kolejce ciężkich zadań; wyniki dopiszę w następnej wersji. Widok spod wody i ruch nadal nie były sprawdzane.

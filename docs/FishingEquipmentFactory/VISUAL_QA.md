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

## Rodziny z katalogu, partia 3 (2026-12-10)

Dwanaście nowych rozmiarów, 12 z 12 przechodzi: 0 kolizji w ruchu i w spoczynku między grupami ruchomymi, gęsty luz ≥ 0,1 mm, LOD w budżecie, render, punkty chwytu w bramce 0,5 mm.

| Model | Najmniejszy luz (gęsty pomiar) | Gdzie | Punkty chwytu, odchyłka |
|---|---|---|---|
| R009 C2000S | 0,130 mm | ramię kabłąka–rotor, otwieranie | 0,000 mm |
| R081 1000 | 0,126 mm | ramię kabłąka–rotor, otwieranie | 0,000 mm |
| R081 8000 | 0,188 mm | ramię kabłąka–rotor, spoczynek | 0,000 mm |
| R058 2508QD | 0,144 mm | ramię kabłąka–rotor, otwieranie | 0,000 mm |
| R072 55F | 0,170 mm | uchwyt kabłąka–rotor, otwieranie | 0,000 mm |
| R024 Spod | 0,152 mm | szpula–ramię kabłąka, skok | 0,000 mm |
| R053 45 SCW | 0,183 mm | drut kabłąka–rotor, otwieranie | 0,000 mm |
| R074 60 | 0,183 mm | drut kabłąka–rotor, otwieranie | 0,0001 mm |
| R094 ABF-500 | 0,108 mm | dźwignia wolnego biegu–korpus, przerzut | 0,000 mm |
| R094 ABF-8000 | 0,120 mm | dźwignia–korpus, przerzut | 0,000 mm |
| R015 12000 | 0,120 mm | dźwignia–korpus, przerzut | 0,000 mm |
| R051 LT2500 | 0,120 mm | dźwignia–korpus, przerzut | 0,000 mm |

Pojemność bębna (geometria / producent) zgadza się w modelach z pojemnością podaną w mm: R009, R024, R053, R074 (599 z 600 m), R051, R058, R072.

Uczciwie:
- Raport nie porównuje pojemności podanej w funtach (R081, R094) ani brakującej (R015). Przy moim przeliczeniu funtów na średnicę (20 lb ≈ 0,40 mm, 12 lb ≈ 0,31 mm) bęben R081 8000 mieści 176 m zamiast 311 m (57 %), a R094 ABF-8000 320 m zamiast 402 m (80 %). To ta sama przyczyna co w partii 2: stała komora hamulca V0.4.1 nie pozwala pogłębić bębna dużych rozmiarów.
- Najciaśniejszy luz to dźwignia wolnego biegu R094 ABF-500: 0,108 mm, tuż nad progiem.
- Punkty chwytu spinningów mają odchyłkę 0, bo KnobPivot i HandlePivot pochodzą wprost z generatora, a oś gałki z jej bryły toczonej. Niezależne są tu tylko sprawdzenia przekroju gałki i pivotu w materiale.
- Korpus, stopka i kabłąk są wspólne dla wszystkich serii, więc po znormalizowaniu skali rozmiary jednej serii (ABF-500 i ABF-8000, Bitwa 1000 i 8000) wyglądają na renderach tak samo; serie różnią się głównie kolorem szpuli i pokrętła. W prawdziwych seriach duże rozmiary mają inne proporcje korpusu.
- Drut kabłąka big pitów (R024) zwisa daleko pod szpulą; to kształt z V0.4.1, bez porównania ze zdjęciem.
- Nic nie jest jeszcze podpięte w grze.

Arkusze serii (q34, PBR): `renders/partia_3/series_*.jpg` w katalogu buildów.

## Rodziny z katalogu, partia 2 i korekta etapu 1 (2026-12-10)

**Korekta etapu 1.** Tabela „W ruchu 0 kolizji” niżej była niepełna. W `family_qa.py` zamiana `x, y = y, x` w pętli par ruchu nadpisywała zmienną pętli, więc po pierwszej zamianie reszta par danej części nie była porównywana. Na przykład rotor nie był sprawdzany z korpusem.
- Po naprawie stary R001 4000 miał 16 kolizji rotor–korpus (najgorsza 0,39 mm³) przy obrocie rotora. Przyczyną była nasada ramion rotora z V0.4.1: wybrzusza się za tylną płytę i ociera o górną krawędź czoła korpusu.
- Luz w etapie 1 był liczony z próbek co 0,8 mm (z dokładnością do ~0,5 mm) i dokładnie z B-rep tylko dla najbliższej pary. Dlatego otarcie 0,005 mm przeszło niezauważone.
- Dźwignia wolnego biegu R018 (0,022 mm) i drut big pita R054 (0,076 mm) były w tabeli etapu 1 oznaczone jako „mały luz”. Według nowego progu 0,1 mm to błąd: oba są poprawione.

**Kontrola teraz** (`cad/family_qa.py`, CHANGELOG, partia 2):
- naprawiona pętla par;
- gęsty pomiar luzu: siatka 0,02 mm; trójkąty, które mogą leżeć do 1 mm od drugiej części, dzielone do krawędzi 0,25 mm. Luz = odległość od płaszczyzny stycznej w najbliższej próbce, nie mniej niż odległość punktów minus 0,13 mm;
- próg partii: luz między różnymi grupami ruchomymi ≥ 0,1 mm, w spoczynku i w każdym ruchu.

Gęsty pomiar jest ostrożny: przy krawędzi normalna próbki należy do sąsiedniej ściany, więc wynik może być do 0,13 mm za mały, ale nigdy za duży. Przykład: prowadnik nawijania R031 100 ma 0,235 mm z B-rep, a gęsty pomiar podaje 0,101 mm.

Pierwsza wersja gęstego pomiaru brała trójkąty, których wierzchołki leżą we wspólnym pudełku części. Duże trójkąty płaskiej ramy nie mają tam wierzchołków, więc przy prowadniku multiplikatora pomiar zwracał pustą wartość. Poprawione: teraz liczy się odległość trójkąta od drugiej części.

**Wynik: 20 modeli** (10 nowych rozmiarów i 10 z etapu 1, spinningi przebudowane), wszystkie z kontrolą po poprawkach. Każdy ma 0 kolizji w ruchu i 0 kolizji w spoczynku między grupami ruchomymi:

| Model | Najmniejszy luz (gęsty pomiar) | Gdzie |
|---|---|---|
| R001 4000 | 0,158 mm | uchwyt kabłąka–rotor, otwieranie |
| R001 C2500S | 0,132 mm | ramię kabłąka–rotor, spoczynek |
| R001 1000 | 0,120 mm | ramię kabłąka–rotor, otwieranie |
| R006 500 | 0,119 mm | ramię kabłąka–rotor, otwieranie |
| R070 500 | 0,109 mm | ramię kabłąka–rotor, otwieranie |
| R028 4000 | 0,154 mm | ramię kabłąka–rotor, otwieranie |
| R044 8000-H | 0,186 mm | ramię kabłąka–rotor, spoczynek |
| R061 25QD | 0,197 mm | uchwyt kabłąka–rotor, otwieranie |
| R018 2500 | 0,120 mm | dźwignia wolnego biegu–korpus, przerzut |
| R018 4000 | 0,120 mm | dźwignia–korpus, przerzut |
| R014 Big | 0,118 mm | dźwignia–korpus, przerzut |
| R057 14000 | 0,120 mm | dźwignia–korpus, przerzut |
| R073 10000 | 0,120 mm | dźwignia–korpus, przerzut |
| R054 5000C | 0,183 mm | drut kabłąka–rotor, otwieranie |
| R022 14000 | 0,150 mm | szpula–ramię kabłąka, skok |
| R031 100 | 0,101 mm | prowadnik–rama, przesuw (B-rep 0,235) |
| R031 200 | 0,105 mm | rama–prowadnik, spoczynek |
| R034 200 | 0,115 mm | prowadnik–rama, przesuw |
| R083 1002 | 0,236 mm | bęben–nakrętka osi, obrót |
| R083 463 | 0,234 mm | bęben–nakrętka osi, obrót |

Poprawki geometrii (opis w CHANGELOG, partia 2):
- nasada ramion rotora przycięta za tylną płytą (rotor–korpus 0,005 → 0,32–0,39 mm);
- dźwignia wolnego biegu: otwór wycięty ponownie z luzem 0,25 mm, łopatka przycięta do szerokości piasty (0,020 → 0,118–0,120 mm przy korpusie, 0,25 mm od ucha);
- koniec drutu kabłąka R022 i R054 przycięty równo z uchwytem (0,04 / 0,08 → 0,150 / 0,183 mm);
- nakrętka osi centerpina R083 cofnięta (0,089 → 0,234–0,236 mm).

Uczciwie:
- Najciaśniejsze miejsca są tuż nad progiem: prowadnik R031 100 (0,101 mm, ale z B-rep 0,235) i kabłąk najmniejszych spinningów (R070 500: 0,109 mm). Przy większej tolerancji produkcyjnej prawdziwy kołowrotek tu by ocierał.
- BRepExtrema potrafi zwrócić 0 tam, gdzie jest luz (zgłosiła to też sesja reel-build-2: pokrętło R050 przy 120°). Dlatego bramka korzysta tylko z gęstego pomiaru, a BRepExtrema podaje się wyłącznie informacyjnie.
- Objętość z OCC (GProp) dla loftów różni się od objętości siatki o ~4 %. Przycięcia sprawdzam na siatce albo z ograniczeniem objętości, a nie przez różnicę objętości z OCC.
- Losowe awarie (segfault, NUL w `.brep`, cichy zgon eksportu GLB) mijają przy powtórce. Partia powtarza krok raz. Ich przyczyna nie jest znana.

Arkusze serii (q34, PBR): `renders/etap2/series_*.jpg` w katalogu buildów.

Co widać na renderach:
- Wszystkie spinningi, feedery, big pity i kołowrotki z wolnym biegiem mają ten sam korpus V0.4.1 w skali; serie różnią tylko paleta i proporcje szpuli.
- Wolny bieg ma tylne pokrętło i dźwignię za korpusem.
- Pałąk big pitów jest duży (patrz etap 1).

## Rodziny z katalogu, etap 1 (2026-12-09)

> Korekta z 2026-12-10: wyniki ruchu z tej sekcji były niepełne z powodu błędu w pętli par. Aktualne wyniki są w sekcji wyżej.

Rendery: `cad/family_render.py` przez kolejkę (Cycles 64 próbki, 1200 × 900, studio `efactory/studio.py`), PBR z palety specu i clay. Arkusze w `renders/family_stage1_*.jpg`, przegląd wszystkich dziesięciu: [renders/family_stage1_overview.jpg](renders/family_stage1_overview.jpg).

### Kolizje (`cad/family_qa.py`)

- Kolizja = objętość części wspólnej brył B-rep > 0,05 mm³ (jak `cad/interference.py`); mniejsza niezerowa = styk.
- Próbki powierzchni: teselacja 0,05 mm, trójkąty dzielone aż żadna krawędź nie ma ponad 0,8 mm. Każdy punkt powierzchni leży wtedy najwyżej 0,46 mm od próbki (wierzchołki i środki trójkątów, każda z dokładną normalną powierzchni).
- Boolean B-rep liczy się tylko dla par, które mogą się stykać:
  - próbki bliżej niż 0,15 mm;
  - albo próbka w odległości do 1 mm leży mniej niż 0,1 mm przed powierzchnią drugiej części (znak wzdłuż normalnej);
  - albo pudełko jednej części mieści się w drugiej, a jej najbliższa próbka jest za powierzchnią (część w środku drugiej).
  Przecinające się powierzchnie zawsze schodzą się poniżej 0,92 mm, więc pozostałe pary są rozdzielone.
- Luz: najbliższa próbka (ograniczenie z góry, do ~0,5 mm ponad prawdziwy); dla najbliższej pary w każdym ruchu dodatkowo dokładnie z B-rep (BRepExtrema).
- Historia: pierwsza wersja liczyła dokładną odległość B-rep dla każdej pary w każdej pozie (minuty na parę przy korpusie V0.4.1). Druga liczyła boolean dla każdej pary o nachodzących pudełkach: spinning ponad 2 h. Obecna: te same wyniki co wolne wersje (stary 4000: 19 kolizji korbki, najgorsza 559,24 mm³; R034: luz korbka–gwiazda 0,592 mm). Czas przy komputerze obciążonym budową wędek z innej sesji: R034 19 min (obrót szpuli 17 min), spinning 17 min, z czego 8,5 min to boolean dwunastu par w spoczynku, wszystkich z tej samej grupy ruchomej. Partie po etapie 1 biegną z `--batch`, które te pary pomija.
- Ruchy:
  - korbka: pełny obrót co 30°;
  - spinning: szpula 0…+skok (spoczynek = szpula z tyłu, rolka 1,5 mm za przednią wargą), rotor z kabłąkiem pełny obrót przy obu końcach skoku, otwieranie kabłąka 0–130° przy obu końcach skoku, tylne pokrętło i dźwignia wolnego biegu;
  - multiplikator i centerpin: szpula pełny obrót co 20°, prowadnik na całej drodze, belka kciuka wciśnięta, gwiazda hamulca.

| Model | Spoczynek | Ruch | Najmniejszy luz w ruchu (dokładnie) |
|---|---|---|---|
| R034 200 | 0 | 0 | prowadnik–rama 0,236 mm |
| R031 200 | 0 | 0 | prowadnik–rama 0,235 mm |
| R031 100 | 0 | 0 | prowadnik–rama 0,235 mm |
| R083 1002 | 0 (1 styk w grupie) | 0 | bęben–nakrętka osi 0,09 mm |
| R083 463 | 0 (1 styk w grupie) | 0 | bęben–nakrętka osi 0,09 mm |
| R001 C2500S | 0 (6 w grupie) | 0 | uchwyt kabłąka–rotor 0,134 mm (otwieranie) |
| R001 4000 | 0 (6 w grupie) | 0 | uchwyt kabłąka–rotor 0,158 mm (otwieranie) |
| R018 2500 | 0 (6 w grupie) | 0 | dźwignia wolnego biegu–korpus 0,022 mm (przerzut) |
| R018 4000 | 0 (6 w grupie) | 0 | dźwignia wolnego biegu–korpus 0,024 mm (przerzut) |
| R054 5000C | 0 (7 w grupie) | 0 | drut kabłąka–rotor 0,076 mm (otwieranie) |

Poprawki z tych przebiegów:
- **Skala** (`build_family.py`): `Shape.scale` z build123d skaluje geometrię, ale zostawia `Location`. Rolka, klips żyłki i gałka (ostatni krok `.moved()`) zostawały w miejscu bazy 3000, 2–5 mm obok swoich punktów obrotu. W 4000 rolka wchodziła w fartuch szpuli (22 mm³ przy pełnym skoku), a w C2500S wisiała 2,4 mm od ramienia kabłąka. Teraz skala liczona wokół początku układu (`scale_about_origin`), spinningi przebudowane.
- **Multiplikatory**:
  - ramię korbki było obrócone (grubość wzdłuż osi Y); jest przekrój płaskiej płytki;
  - gałka nachodziła na ramię; tuleja odsunięta;
  - wkręty pokrywy wychodziły poza krawędź; kąt dobierany, aż łeb mieści się na pokrywie;
  - wkręt pokrętła rzutu bez otworu; dodany otwór;
  - belka kciuka: końce loftu pochylały się z torem i wchodziły w ramę (11–13 mm³); końce przycięte prosto 0,4 mm od płyt, a słupek prowadnika podniesiony o 0,6 mm.
- **Centerpin**: kanał bębna dotykał nadlewu osi (101 mm³); nadlew 0,35 mm.

Spinningi, wolny bieg i big pit (ostatni przebieg; pełna kontrola, bez `--batch`):
- **W ruchu 0 kolizji** we wszystkich pięciu: korbka (pełny obrót), szpula 0…+skok, rotor z kabłąkiem przy obu końcach skoku, otwieranie kabłąka do ogranicznika przy obu końcach skoku, tylne pokrętło i dźwignia.
- Wcześniejsze przebiegi znalazły trzy wady, poprawione w pliku rodziny (opis w CHANGELOG, etap 1):
  - **korbka przez rotor**: 19 kolizji, do 559 mm³ (wada V0.4.1);
  - **kabłąk przy otwieraniu**: ramię kabłąka w rotorze od ok. 120°, drut w przedniej wardze i pokrętle hamulca przy szpuli wysuniętej (w 4000 do 144 mm³; wada V0.4.1). Po dopasowaniu pałąka drut ocierał jeszcze o tuleję zawiasu (0,2–2,5 mm³), więc teraz wchodzi w uchwyt od strony uchwytu;
  - **piasta dźwigni wolnego biegu w ogonie korpusu**: 26–35 mm³ przy każdym kącie.
- Dopasowany kabłąk (jednostki bazy; V0.4.1: otwarcie 130°, pałąk 29, pochylenie 14):

| Model | Otwarcie | Pałąk | Pochylenie |
|---|---|---|---|
| R001 C2500S | 116° | 35,5 | 18 |
| R001 4000 | 116° | 36,5 | 21 |
| R018 2500 | 116° | 37,5 | 18 |
| R018 4000 | 116° | 39 | 19 |
| R054 5000C | 117° | 48 | 31 |

- **W spoczynku zostają tylko połączenia w obrębie jednej grupy ruchomej**, takie same jak w V0.4.1:
  - wkręty w płycie bocznej i w ramieniu kabłąka (trzon bez otworu, 4–32 mm³);
  - koniec drutu w uchwycie;
  - oś rolki w gnieździe;
  - oś gałki w ramieniu korbki.
  Razem się poruszają, więc w grze tego nie widać. Uczciwie: to przenikanie brył, nie otwory.
- Dokładna odległość B-rep (BRepExtrema) daje czasem 0,0 tam, gdzie próbki mówią 0,8–0,9 mm (szpula–rotor) albo 0,14 mm (ramię kabłąka–rotor). Boolean dla tych par nie znajduje części wspólnej. To błąd BRepExtrema na tych powierzchniach, nie styk.
- Najciaśniejsze miejsca to dźwignia wolnego biegu przy korpusie (0,02 mm przy przerzucie) i drut big pita przy rotorze (0,08 mm). Kolizji nie ma, ale luz jest mały.

### Rendery: co widać

- **Spinning R001**: przedni hamulec, korpus V0.4.1 w kolorach serii (granat + złota szpula). Wygląda jak prawdziwy kołowrotek. Korpusy C2500S i 4000 różnią się tylko skalą.
  - Po poprawkach ramię korbki jest odgięte na zewnątrz (widać z przodu i z tyłu).
  - Pałąk kabłąka jest szerszy i bardziej pochylony do przodu niż w V0.4.1: z przodu sięga ok. 1,5 średnicy szpuli. Jest wyraźnie większy niż w typowym 4000, ale jeszcze wiarygodny.
- **Wolny bieg R018**: zielone tylne pokrętło na osi i dźwignia pod ogonem czytają się dobrze. Obie wielkości wyglądają poprawnie z każdej strony.
- **Big pit R054**: długa stożkowa szpula i dłuższe ramiona rotora są na miejscu. Korpus ma jednak proporcje przeskalowanego 3000: przy prawdziwym big picie korpus jest mniejszy względem szpuli.
  - **Kabłąk big pita jest za duży**: pałąk ma promień ok. 68 mm (dwa promienie szpuli) i z przodu zwisa do wysokości gałki. Tyle potrzeba, żeby przy skoku 45 mm drut ominął pokrętło hamulca, gdy oś kabłąka leży za rolką jak w V0.4.1. Prawdziwy big pit ma duży, wysunięty kabłąk, ale nie aż tak. Poprawka wymaga zmiany generatora: oś kabłąka bliżej przodu (CHANGELOG, etap 1, punkt 8).
- **Multiplikator niskoprofilowy R034**: obrys pokryw po poprawce jak w rzeczywistych LP, gwiazda i dwie gałki na płaskim ramieniu, prowadnik, belka kciuka. Pokrywy to gładkie kopuły bez linii charakteru.
- **Okrągły R031**: bęben z pierścieniami, wkręty, gwiazda, zatrzask prowadnika. Klasyczny kształt jest czytelny.
- **Centerpin R083**: płyta z otworami, bęben z portami, dwie rączki, zapadka.
  - Na radełku nakrętki widać w renderze „kolce”. Siatka jest czysta (sprawdzone na B-rep i w podglądzie numpy): to cienie radełka przy ostrym świetle.
- **Wspólne wady**:
  - szpule i bębny są puste (żyłkę rysuje gra z danych `winding`, rendery jej nie mają);
  - anodowane wykończenie w PBR jest miejscami plamiste (szum materiału przy 64 próbkach);
  - pominięte zaokrąglenia, gdzie OCC odmawiał: płyta centerpina 8 z 8 krawędzi, końce beczki 4, pokrywa korbki 3, koniec dźwigni.

## V0.4.1: ogon i boki (2026-12-09)

- **Side clay i zebra V0.4 vs V0.4.1** ([renders/reel_spin_3000_v0.4.1_compare_side_r.jpg](renders/reel_spin_3000_v0.4.1_compare_side_r.jpg), `_compare_q34_back`, `_zebra_q34`, `_zebra_side_r`): grzbiet schodzi łukiem w zaokrąglony ogon, „dziób” zniknął; boki są wypukłe (pasy zebry wyginają się na boku zamiast biec równolegle). PBR: `_pbr`.
- **Kolizje**: przebieg 1 — 13 kolizji, piasta korbki w łożysku 10,04 mm³ przy każdym kącie (łożysko poszło za wybrzuszonym bokiem, korbka nie). Poprawka: korbka liczy położenie od tej samej skóry. Przebieg 2: 1810 sprawdzeń, **0 kolizji, 0 styków**; korbka–korpus 0,60 mm, rotor–korpus 0,39 mm.
- **Unity**: smoke z częściami V0.4.1 (po poprawce korbki): `crank knob LEFT of the reel`. Z oka gracza ogon jest pod kątem, więc różnica jest tam subtelna ([renders/reel_spin_3000_v0.4.1_unity.jpg](renders/reel_spin_3000_v0.4.1_unity.jpg)).
- Rendery clay/zebra/PBR V0.4.1 są sprzed przesunięcia korbki o 0,78 mm (sam korpus się nie zmienił).

## V0.4: QA (2026-12-09)

- **Zebra V0.3 vs V0.4** (te same kamery, [renders/reel_spin_3000_v0.4_zebra_q34.jpg](renders/reel_spin_3000_v0.4_zebra_q34.jpg), `_zebra_side_r`, `_zebra_q34_back`): w V0.3 płaskie ściany dawały jednolite pola i skoki na fazach; w V0.4 pasy biegną ciągle przez grzbiet, barki i tył.
- Pierwsza wersja tyłu (ćwiartka elipsy) dawała w boku pionową ścianę z zaokrąglonym rogiem; poprawione wykładnikiem 1,3 (skos). Po tej zmianie ogon składał się (przekrój niższy niż dwa promienie zaokrąglenia) i boolean osłony tylnej zwracał pusty kształt; poprawione gładkim minimum wysokości.
- **Kolizje** (`cad/interference.py`): 1810 sprawdzeń, 0 kolizji, 0 styków (16 min). Luzy: szpula–rotor 1,18; drut–szpula 2,96; rolka–szpula 2,42; rotor–korpus 0,39; korbka–korpus 0,60; gałka–korpus 28,6 mm.
- **Clay** V0.3 vs V0.4: [renders/reel_spin_3000_v0.4_compare_q34.jpg](renders/reel_spin_3000_v0.4_compare_q34.jpg), `_compare_side_r`, `_compare_side_l`. **PBR**, **glossy**, **makra** (korpus z obu stron, stopka, korbka): `_pbr`, `_glossy`, `_macro_clay`, `_macro_pbr`.
- Widoczne wady: zadarty „dziób” ogona; prawie płaski bok pod płytą; kadr makro stopki ucina stopkę.
- **Unity**: smoke z częściami V0.4 wypisał `crank knob LEFT of the reel (-24 mm along the angler's right)`; ujęcie V0.3 (korbka po prawej) i V0.4 obok siebie: [renders/reel_spin_3000_v0.4_unity_crank_left.jpg](renders/reel_spin_3000_v0.4_unity_crank_left.jpg).

## V0.3: QA (2026-12-09)

Tryby renderu (`cad/clay.py --look`): A **clay** (jednolita szarość), B **glossy** (lakier i 3 pasy świateł: ciągłość odbić), **zebra** (pasy z widoku, test G1/G2), C **pbr** (materiały z `efactory/mat.py`). Normalne są z B-rep (OCC), wspólne kadrowanie `--frame -14/5/29/90`.

**Kolizje** (`cad/interference.py`, objętość części wspólnej na B-rep; poniżej 0,05 mm³ liczy się jako styk):

| Przebieg | Wynik |
|---|---|
| 1. (przed poprawkami) | 101 kolizji: rotor w korpusie 470 mm³; szpula w misce rotora 508 mm³ przy skrajnym tylnym położeniu; rolka w rotorze; drut kabłąka w szpuli i rotorze przy otwieraniu |
| 2. | 5 kolizji: mostek i gniazdo rolki w szpuli przy kabłąku 90–130° i szpuli w skrajnym przednim położeniu (0,3–9,4 mm³) |
| 3. (końcowy, 1810 sprawdzeń, 20 min) | **0 kolizji, 0 styków** |

Poprawki:
- płyta rotora y 1,6 (luz 0,4 od korpusu);
- miska 13 mm, fartuch 8,5 mm;
- ścieżka ramienia z dodatkowymi stacjami (spline wyginał się do środka);
- rolka 9,6 mm przed zawiasem i 5,0 mm na zewnątrz od wargi, gniazdo r 3,6;
- drut pochylony do przodu, otwieranie o −130°.

Luzy minimalne w spoczynku (przebieg 3):
- szpula–rotor 1,18 mm;
- drut–szpula 2,96 mm;
- rolka–szpula 2,42 mm;
- rotor–korpus 0,39 mm;
- korbka–korpus 0,60 mm.

Co widać na renderach:
- **Zebra**:
  - płaskie ściany skrzyni dają jednolite pola z ostrym skokiem na fazach, czyli przejścia G0/G1, a nie G2;
  - na częściach toczonych (szpula, miska, pokrętło) pasy są ciągłe;
  - brzeg stopki ma schodki: za rzadka teselacja na krawędzi (do poprawy w `glb.py`, kąt i ugięcie).
- **Glossy/PBR**: odbicia na miedzianej szpuli (anodowane aluminium) i czarnej skrzyni czytają się dobrze. Drut kabłąka to polerowana stal, radełko pokrętła ostre.
- **Nawój PBR**: osobna siatka. Promień rośnie 19,25 / 20,58 / 21,82 / 23,00 mm przy 25 / 50 / 75 / 100 %. Przy 0 % siatki nie ma, widać goły rdzeń. Nigdy nie przekracza R_max = warga − 1,0 mm.
- Pierwszy zestaw renderów wypełnienia pokazał gołą szpulę we wszystkich pięciu stopniach: build kasował nawój z parts.json. Naprawione w `build_cad.py`, rendery zrobione ponownie.
- **Rozstrzał**: odsuwa pokrętło, szpulę, osłonę tylną i wkręty. Kabłąk i rotor zostają jednak w jednej grupie, więc czyta się słabo.
- **Unity** (ujęcia [renders/reel_spin_3000_v0.3_unity_hands.jpg](renders/reel_spin_3000_v0.3_unity_hands.jpg)): po lewej zwykły widok gracza, kołowrotek w dłoni. Po prawej ujęcie z oka w dół; żeby kołowrotek był widoczny, ukryto rękojeść i ręce, które zasłaniała bryła `Angler`. Te ujęcia powstały przed ostatnim przesunięciem rolki o 1,1 mm na zewnątrz.
- Ten test w OCC dwa razy padł (access violation w `BRepBndLib.AddOptimal` po ok. 20 min). Wstępne odrzucanie par robi teraz szybki bbox, a `gc.collect` rusza co 50 sprawdzeń.
## Wędki: rod_spin_270_bench V0.1 (2026-12-09), clay

Arkusze w repo (zmniejszone):
- [renders/rod_spin_270_v0.1_full.jpg](renders/rod_spin_270_v0.1_full.jpg): cała wędka z boku i 3/4, GLB z gry prosty i zgięty po 4° na staw;
- [renders/rod_spin_270_v0.1_views.jpg](renders/rod_spin_270_v0.1_views.jpg): rękojeść i uchwyt;
- [renders/rod_spin_270_v0.1_details.jpg](renders/rod_spin_270_v0.1_details.jpg): nakrętka z gwintem, wylot kaptura, zaślepka, przelotka zbierająca z boku i z przodu, omotka, mała przelotka, szczytowa, nasuwka;
- [renders/rod_spin_270_v0.1_wire.jpg](renders/rod_spin_270_v0.1_wire.jpg): siatki i zaczep.

Pełne PNG są w `X:\Gra\equipment-factory-builds\rod_v01\clay\final\`. Wszystkie ujęcia to Blender Cycles (headless, przez heavy-queue), jednolita szarość, bez materiałów.

### Iteracja 1 (it01)
- Stopka przelotki kończyła się kwadratowym klockiem, a nogi były do niego doklejone. Wyglądało to jak model z primitive'ów, nie jak tłoczona rama.
- Rowki chwytu biegły dookoła korpusu uchwytu, także pod stopką kołowrotka.
- Omotki Guide5 i Guide6 były bryłami nieważnymi (OCC), ShapeFix nie pomógł.
- Blank nie był pocięty na sekcje: cały dolnik w Seg0, cała szczytówka w Seg6, Seg1 pusty.

### Iteracja 2 (it02 i final)
- Rama przelotki to jeden pas blachy: stopka przechodzi w nogę po krzywej. Dwie nogi przy dwóch największych przelotkach, potem jedna. Nogi pogrubione ([1,45, 0,85] mm).
- Rowki chwytu tylko na górze (sektor 150°).
- Wszystkie 65 brył są ważne.
- `split_blank` tnie blank płaszczyznami stawów.
- Teselacja: czyszczenie triangulacji OCC przed każdym przebiegiem. GLB gry spadł z 702 tys. do 95,7 tys. trójkątów.

### Sprawdzenie GLB gry
- Import w Blenderze: drzewo `Handle`, `Seg0..Seg9`, punkty. RodRoot, ReelMount, GripPoint, RodTip i LineGuidePoint0..7 zgadzają się z JSON-em do 0,0004 mm.
- Test gięcia (każdy staw −4°): przelotki, omotki i nasuwka idą za swoimi sekcjami, przelotki leżą po wklęsłej stronie.
- Na stawach widać lekkie załamania, bo sekcje są sztywne. W grze gięcie robi ten sam łańcuch stawów co dla modeli Meshy.

### Uczciwa ocena V0.1

Co działa:
- Sylwetka i proporcje czytają się jak współczesny spinning: dzielony korek, uchwyt rurowy, długi smukły blank, malejące przelotki.
- Gwint jest prawdziwą helisą, a nakrętka ma frezowane rowki.
- Przelotki mają osobne oprawy i wkłady, a omotki są powłoką z żywicznymi ramionami, nie walcem.
- Kontrola przebiegu żyłki i dopasowania stopki kołowrotka przechodzi.

Czego brakuje do poziomu premium:
1. **Przelotka zbierająca**: nogi to cienkie druty. Prawdziwa rama typu K/KL ma szerokie, tłoczone ramię z przetłoczeniem i trzecią podporę. Oprawa jest zbyt prostym torusem.
2. **Przejście omotki w nogę**: przy końcu omotki widać mały „ząbek” pasa i lekkie wgniecenie powłoki nad stopką (zbliżenie `guide_whip`). Omotka powinna schodzić na nogę żywicznym klinem.
3. **Zaczep na haczyk**: pięta stopki nadal kończy się klockiem.
4. **Korpus uchwytu** to walec. Brak płaskiego kanału pod stopkę, brak okna podglądu blanku. Kaptury to własny projekt (W) bez porównania ze zdjęciami.
5. **Brak drobnych szczegółów**: napisów i grafik na blanku (marka, model, ciężar wyrzutu), mikrostruktury nici, pierścieni z tworzywa przy kapsle.
6. **Budżet**: 95,7 tys. trójkątów wobec 80 tys. hero. Nie ma LOD1–3, bake'a ani materiałów.
7. **Referencje**: żaden wymiar nie jest (D). Proporcje nie zostały sprawdzone na zdjęciach wolnych licencyjnie, jak przy kołowrotku (REFERENCE_STUDY.md).
8. **Gięcie**: sztywne sekcje dają załamania na stawach. Do rozważenia skinning (kość na staw) zamiast sztywnych sekcji.

### Lista na V0.2 wędki (po ocenie użytkownika)
1. Studium referencji: zdjęcia CC0/CC BY wędek spinningowych i przelotek (proporcje, wysokości ram, długości omotek).
2. Rama zbierająca KL: szeroka tłoczona noga z przetłoczeniem, podpora, grubsza oprawa z fazą.
3. Klin żywicy omotki na nogę. Stopki bez ząbka (pas wychodzi z omotki stycznie).
4. Korpus uchwytu z płaskim kanałem pod stopkę i oknem na blank. Kaptury dopasowane do zdjęć.
5. Zaczep z zaokrągloną piętą.
6. Odchudzenie: gwint tylko w widocznym odcinku, mniej segmentów w drobnych częściach. Cel 70 tys. hero, potem LOD1–3.
7. Materiały: karbon pod lakierem, korek, anodowane aluminium, ceramika, nić z żywicą, napisy (decale).
8. Złożenie z kołowrotkiem V0.2 (stopka w uchwycie, żyłka z rzeczywistego wylotu szpuli).
9. Ścieżka w Unity: sekcje fabryczne z k = 1, własne przelotki zamiast `DressRod`.

## Wędki: rod_spin_270_bench V0.2 (2026-12-09), clay

Arkusze: [full](renders/rod_spin_270_v0.2_full.jpg), [views](renders/rod_spin_270_v0.2_views.jpg), [details](renders/rod_spin_270_v0.2_details.jpg), [wire](renders/rod_spin_270_v0.2_wire.jpg), [lods](renders/rod_spin_270_v0.2_lods.jpg). Ocena moja, nie użytkownika.

Co z listy V0.2 jest zrobione:
1. **Studium referencji**: zrobione (REFERENCE_STUDY.md, sekcja „Wędki”). Brak wolnych zdjęć nowoczesnej przelotki KL i uchwytu z oknem, więc te kształty są własnym projektem (W).
2. **Rama zbierająca**: jest. Szeroki tłoczony środnik z przetłoczeniem wychodzi ze stopki i rozchodzi się na dwie nogi do oprawy. Stopka i noga to jeden pas, który w stopce jest wygięty po blanku, a im wyżej, tym bardziej płaski. Na zdjęciu z przodu widać szew w miejscu rozwidlenia (dwa pasy stykają się, nie są wyprofilowane w jeden). Na oprawie po lewej jest mały uskok w miejscu, gdzie kończy się noga.
3. **Klin żywicy**: jest (osobna część `_Resin`, materiał `epoxy`). Za omotką opada na nogę bez stopnia. **Słabość**: powierzchnia omotki nad stopką i klina wygląda na grudkowatą (cieniowanie po przecięciu powłoki pasem ramy). Na Guide3 OCC zgubił klin przy przycinaniu, więc ta przelotka ma omotkę bez klina.
4. **Uchwyt**: jest płaski kanał pod stopkę (0,6 mm) i okno na blank od góry (20 × 6,5 mm, zaokrąglone krawędzie). ReelMount obniżony o kanał. Kaptury bez zmian kształtu (W): nie było zdjęcia.
5. **Zaczep**: pięta stopki zwęża się. Na renderze wciąż wygląda jak płaski języczek przy pętli, nie jak zaokrąglona pięta. **Nie uważam tego punktu za zamknięty.**
6. **Budżet i LOD**:
   - hero 75,9 tys. (cel 70–80 tys.);
   - LOD1 18,1 tys. (cel 20 tys.);
   - LOD2 7,9 tys. (cel 6 tys., **+31 %**);
   - LOD3 3,1 tys. (cel podniesiony do 2,5 tys., **+22 %**).
   LOD3 ma zagniecenia na rękojeściach: OCC przy grubej tolerancji tnie długie stożkowe płaty skośnie. W V0.3 LOD3 rękojeści trzeba budować z profilu (prosta bryła obrotowa siatką), a nie teselacją B-rep.

Bez zmian: sztywne sekcje gięcia (załamania na stawach), brak materiałów, napisów i złożenia z kołowrotkiem.

## Wędki: gatunki korka V0.5.1 (2026-12-10)

Rendery Cycles z GLB gry, cztery wędki: `rod_fjern_450` (flor), `rod_klen_240` (aglomerat), `rod_aurora_330` (gumokorek z tyłu, flor z przodu), `rod_hikari_180` (burl z tyłu, flor dalej). `renders/rod_materials_v0.5.1_cork_sheet.jpg` + pojedyncze `_cork_flor`, `_cork_agglo`, `_cork_rubber`, `_cork_burl`.

Ocena:
- **Flor**: czysty, jasny korek z nielicznymi drobnymi przetchlinkami, spoiny pierścieni widoczne; wyraźnie „droższy” od standardu.
- **Aglomerat**: czyta się jak tuleja z prasowanego granulatu (granulki ~1 mm ze spoinami).
- **Gumokorek**: granulki korka w ciemnej gumie, jak tylne rękojeści karpiówek. (W) W makro granulki są dość duże i wyraźnie obrysowane gumą; prawdziwy bywa drobniejszy.
- **Burl**: po drugim podejściu (pierwsze wyglądało jak wzór moro: za duże, jednolite plamy) drobna mozaika ciemnych i jasnych kawałków z rysunkiem. (W) Granice kawałków nie mają antyaliasingu (schodki 0,04 mm, widoczne tylko w powiększeniu tekstury). Na rękojeści o obwodzie poniżej kafla tekstura jest ściśnięta dookoła do 1,2 razy (zaokrąglenie do jednego kafla), więc kawałki są lekko wydłużone wzdłuż wędki.
- Nie oceniane: wygląd w Unity/HDRP.

## Wędki: materiały V0.5 (2026-12-10), zbliżenia GLB gry z teksturami

Rendery Cycles z GLB gry (import glTF w Blenderze, tekstury z `rod_catalog/textures`), studio `efactory.studio`, 14 wędek: po jednej na każde połączenie wykończenia blanku i rękojeści w katalogu. Ujęcia `cad/rod_material_sheet.py`: rękojeść, korek/EVA z bliska, makro, stopka, uchwyt, przelotka, omotka, blank, szczyt.
- `renders/rod_materials_v0.5_grips.jpg`, `_blanks.jpg`: arkusze 14 wędek.
- `_cork_macro`, `_cork_grip`, `_eva_macro`, `_shrink_macro`, `_blank_3k`, `_blank_ash`, `_blank_metallic`, `_seat`, `_whip`: pojedyncze ujęcia.
- `_lod2_tip.jpg`: LOD2 trzech przebudowanych wędek (tuleja szczytówki jest; w `budget_fit` żadna wędka nie pomija już `TipTop_*`).

Ocena:
- **Korek**: widać klejone pierścienie ze spoinami, przetchlinki i drobne plamki, chropowatą powierzchnię w świetle bocznym, a pierścienie różnią się odcieniem. (W) Kafel 6 pierścieni powtarza się na długiej rękojeści co 76 mm. Korek jest jednego gatunku: brak wariantów (premium/flor, burl, gumokorek).
- **EVA**: drobne pory i matowa pianka. Na czarnej EVA widać je tylko z bliska, z daleka to gładki mat, jak w rzeczywistości.
- **Koszulka X** (karpiówki, surf): wyraźny wzór rombów, żebra w normal mapie.
- **Blank**: lakier na połysk gładki, metalik z płatkami (z bliska przypomina brokat, rozjaśnia się przy pochyleniu), jesion ze słojami, szkło z włóknami wzdłuż, karbon nieszlifowany ze spiralą taśmy, splot 3K z wiązkami. (W) Splot 3K na czarnym blanku jest dość ciemny; widoczny głównie w odbiciu.
- **Omotka**: zwoje nici widać przez żywicę (jesion, nić kremowa).
- **Metal**: toczone aluminium nakrętki i pierścieni ze śladami toczenia; na denkach koncentrycznie (po poprawce: w pierwszej próbie biegły w prostych pasach).
- **Pierwsza próba, poprawione przed arkuszami**: na cienkich sekcjach blanku tekstura była ściśnięta 6 razy (reguła „co najmniej jeden kafel dookoła”), szew na denkach aluminium i boki omotek nad stopką dawały rozmazane trójkąty. Wszystko wykrył `rod_material_qa.py`, a po poprawkach QA przechodzi na 792 GLB.
- Nie oceniane: wygląd w Unity/HDRP (wędki nie są podpięte), zużycie, napisy.

## Wędki: katalog V0.4.1 (2026-12-09), budżety, zbliżenia przelotek przed i po

QA automatyczne:
- 198/198 budów ok;
- żaden poziom ponad budżetem;
- porównanie zbliżeń przed i po;
- zestawienia odnowione.

Ocena moja, zgodnie z zasadą „ocena po QA” użytkownik ocenia zbiorczo.

**Pierwsza próba odrzucona.** Arkusz `renders/rod_catalog_v0.4.1_budget_try1.jpg`. Zgrubienie z tą samą siłą dla wszystkich części przelotki dawało kanciaste pierścienie (8–10 boków) na ostatniej przelotce i na szczytówce hero (k do 3,6). Pierścień to część, po której oko rozpoznaje przelotkę, a trójkąty siedzą głównie w omotkach i żywicy.

**Wersja przyjęta.** Arkusz `renders/rod_catalog_v0.4.1_budget_final.jpg`: rzeczna odległościówka 4,20 m i strom 4,50 m, hero i LOD1, przelotka środkowa, ostatnia i szczytówka, przed i po.
- Ramy, wkładki i szczytówka dostają 0,3 siły zgrubienia. Ich kąt jest ograniczony do 0,9 rad.
- Pierścienie hero wyglądają jak przed zmianą. Omotki i żywica dalekich przelotek są grubiej podzielone, co w zbliżeniu widać tylko na krawędzi omotki.
- **LOD1, ostatnia przelotka strom 4,50 m (k 16):** koniec omotki jest lekko poszarpany. To poziom oglądany z kilku metrów, więc zostaje.
- **LOD2:** pominięte ramy przelotki szczytowej w 23 wędkach (PERFORMANCE_REPORT.md, V0.4.1).

Zestawienia `renders/rod_catalog_v0.4_*.jpg` są wyrenderowane od nowa z przebudowanych GLB. Rękojeści, kolory i układ przelotek są bez zmian (rękojeść i uchwyt nie należą do dopasowania).

## Wędki: katalog V0.4 (2026-12-09), zestawienia GLB gry

Arkusze w `renders/rod_catalog_v0.4_*.jpg`. Każdy arkusz ma środkową długość z każdej serii, w skali 1:1, obok siebie, prowadnice w dół, Cycles, kolory serii jako współczynniki PBR. Są dwa ujęcia: `*_full` (cała długość) i `*_handle` (pierwsze 1,25 m). Arkusze:
- spinning_light_1, spinning_1, spinning_heavy_1;
- feeder_1;
- carp_1–2;
- bottom_1;
- float_1–2;
- surf_1.

Wykresy gięcia: `rod_catalog_v0.4_bend_01..05.jpg`, krzywe 25/50/100 % TC dla każdej długości. Ocena moja, użytkownik jeszcze nie oceniał.

Co widać:
- **Rękojeści** odpowiadają rodzajom:
  - split cork (spinning, karp Kaminari);
  - pełny korek albo EVA (feeder, karp);
  - skrócona z koszulką (podchodówki);
  - EVA z długim dolnikiem (bolonki, teleskopy).
- **Kolory blanków i omotek** różnią serie. Szczyt malowany przy szczytówkach jest widoczny w ujęciu pełnym.
- **Przelotki:**
  - 13–14 małych na odległościówkach;
  - 5–7 dużych na karpiówkach (rama zbierająca 40–50 mm leży poza kadrem `handle`);
  - 6–7 na bolonkach.
- **Teleskopy** mają pierścienie na wylotach części. Przelotki są odsunięte od wylotów (42 wędki, `guide_moves`).

Uproszczenia, które widać:
- **Jeden uchwyt kołowrotka (benchmarku) na każdej wędce.** Karpiówki, surfy i sumowe mają na rynku większe uchwyty, często skręcane.
- **Dolnik mocnych wędek ograniczony** rdzeniem gwintu: pod uchwytem do 16,6 mm.
- **Koszulka termokurczliwa** różni się od EVA tylko materiałem (`shrink`), bez faktury. Faktury przyjdą z etapem materiałów.
- **Jedna akcja na serię.** Długości w serii różnią się mocą i zbieżnością blanku. Akcja zostaje (tak deklaruje rynek).

## Wędki: rod_spin_270_bench V0.3 (2026-12-09), otwarte punkty V0.2, clay

Arkusze: [full](renders/rod_spin_270_v0.3_full.jpg), [views](renders/rod_spin_270_v0.3_views.jpg), [details](renders/rod_spin_270_v0.3_details.jpg), [wire](renders/rod_spin_270_v0.3_wire.jpg), [lods](renders/rod_spin_270_v0.3_lods.jpg). Ocena moja. Użytkownik zaakceptował V0.3 (2026-12-09). Iteracje v03–v11 w `X:\Gra\equipment-factory-builds\rod_v02\clay\`.

1. **Szew rozwidlenia ramy zbierającej**: poprawiony, ale nie zniknął całkiem. Koniec środnika zwęża się i cienieje, a nogi zaczynają się wewnątrz niego. Z przodu zamiast szwu przez całą szerokość została wąska szczelina między nogami tuż pod środnikiem, długa na ok. 1 mm. Uskok na oprawie zniknął: nogi kończą się w połowie oprawy.
2. **Grudkowata omotka**: przyczyna była inna, niż sądziłem w V0.2. Pomiar promieniami po siatce pokazał, że kształt omotki jest gładki w skali > 0,1 mm (odchyłki < 5 µm), a ramka nigdzie nie przebija nici. Grudki dawały dwie rzeczy:
   - normalne uśrednione z długich, cienkich trójkątów OCC (do 21° od powierzchni): teraz są liczone z płata B-rep;
   - fale z interpolacji przekroju: plateau z barkami cos² próbkowane w stałych punktach, a granica barku przesuwała się między przekrojami. Przekrój to teraz jedna analityczna funkcja, w 144 punktach. Miara „wahania normalnej” na Guide6 spadła z mediany 2,7° / p95 12,9° do 2,2° / 9,6° (miara obejmuje też prawdziwe krzywizny barków, więc nie spada do zera).

   Na renderach boki omotek są teraz gładkie. **Zostały** małe dołki przy palcu stopki, na początku omotki (Guide4 i Guide6). Widać je tylko w makro (omotka 6 mm na 1600 px, ok. 50×). W grze to poniżej piksela, ale punkt nie jest w pełni zamknięty.
3. **Klin żywicy na Guide3**: zrobione. Wszystkie przelotki mają `_Resin`. Omotka jest dzielona płaszczyznami przed przycięciem ramą, a każdy kawałek jest cięty osobno i sprawdzany objętością. Guide7: cięcia ramą wychodzą nieważne w każdym wariancie, więc omotka zostaje nieprzycięta. Wizualnie to samo, bo nić przykrywa pas (zapis w logu buildu).
4. **Pięta zaczepu**: zaokrąglona w rzucie (półkole) i cieńsza na końcu. Z bliska nadal to płaska blaszka wystająca spod omotki, tyle że z okrągłym końcem, a nie prostokątny języczek. Moim zdaniem lepiej, ale nie wygląda jeszcze jak tłoczona pięta prawdziwego zaczepu.
5. **LOD**: zrobione, wszystkie mieszczą się w budżecie:
   - hero 77 293 (cel 80 tys.);
   - LOD1 17 996 (cel 20 tys.);
   - LOD2 5 821 (cel 6 tys.);
   - LOD3 1 332 (cel 1,5 tys.).
   Rękojeści i zaślepka LOD2–3 są z profilu toczenia, bez zagnieceń. Teselowane bryły LOD mają normalne uśrednione: z normalnymi z powierzchni LOD1 miał smugi na dolnej rękojeści i uchwycie.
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
## Przynęty na haczyk v0.1: iteracje (2026-12-09)

Rendery: Cycles GPU, AgX, studio z `efactory/studio.py`. Ujęcia z `bait_build.py`:
- clay q34/side/front/top/q34_back;
- materiał w tych samych widokach;
- makra z `spec["macros"]`;
- skala z linijką (milimetry, cyfry co 1 cm);
- siatka q34/side.

Wszystko obejrzane. Iteracje pośrednie leżą w `X:\Gra\equipment-factory-builds\bait\check*.jpg`, `mat*.jpg` i `f_*.jpg`.

| Co było widać | Przyczyna | Poprawka |
|---|---|---|
| bryła drutu haczyka z build123d `sweep` miała objętość 0 | multisection sweep build123d zwracał Sketch | loft OCP `ThruSections` z przekrojów kończony wierzchołkiem (prawdziwy szpic) |
| haczyk z oczkiem doklejonym jako torus: bryła nieważna | fuzja dwóch rur | oczko gięte z tego samego drutu (łuki), szczelina 1,15 d |
| LOD0 haczyka identyczny z masterem | OCC trzyma triangulację w cache | `BRepTools.Clean_s` przed każdą teselacją |
| czerwie z odwróconymi normalnymi | macierz z odbiciem (`* -1`) | prawoskrętna rama Z2 = −A |
| rosówka zasłaniała ostrze | nawleczona przez cały łuk | wychodzi na końcu łuku, w bok i w dół; ostrze i zadzior odsłonięte |
| zwis rosówki jak sprężyna | regularne skręty | zmienna amplituda i faza, podwinięty ogon |
| kukurydza jak krople, potem jak kubeczki | zły kształt bazowy | klin: zaokrąglony trzonek, kopuła korony z dołkiem, kiełek, wybrzuszenie; przekłucie przy trzonku, korona na zewnątrz |
| chleb jak kalafior, orzech, ser | garby i kratery zamiast porów | otwarta piana (woronoj F2−F1 w dwóch skalach), postrzępiony brzeg |
| kulka: grudy i cętki jak nadruk cukierka | za duża amplituda, regularny woronoj | mniejsza amplituda; woronoj zaburzony szumem, rozmiar i odcień cętki losowany na komórkę, ciemniejsza baza |
| czerwie porcelanowe, ogony wchodziły w siebie na 1,5 mm, ciała sterczały poziomo, widać było 2 z 3 | za mało SSS, stałe pozycje | kremowy kolor, więcej SSS; zaczep na dole łuku; wyszukiwanie ułożenia z ziarnem (400 prób, ograniczony odchył); miękki kontakt: ciała spłaszczone do wspólnej płaszczyzny (1939 wierzchołków), zostaje 0,67 mm |
| linijka w ujęciu skali ciemna, podziałka nieczytelna; przy wiszących przynętach linijka daleko pod nimi | szczotkowany metal odbijał ciemne studio | satynowa linijka; przy przynęcie wyższej niż szersza pionowa linijka obok, z zerem przy oczku |
| GLB bez koloru wierzchołków (brak COLOR_0) | eksporter glTF brał „aktywny” atrybut koloru, a warstwa „Col” z bmesh nim nie była | eksport po nazwie: `export_vertex_color='NAME'`, `'Col'` |
| haczyk 1/0: zagięcie „S” pod oczkiem | interpolacja loftu przy skoku z gęstych przekrojów oczka do rzadkich (1,6 d) na trzonku | przekroje co 0,9 d (kąt 7°) |
| sode i chinu spade: falujący trzonek | elipsa łopatki leżąca w poprzek ma szew obrócony o 90° względem okręgów, loft się skręcał; spline interpolowany zamiast niej zostawiał dziury w siatce | ta sama elipsa jako wymierny B-spline z początkiem przesuniętym na +n; test: każdy punkt linii środkowej ma powierzchnię w zasięgu 0,8 d |

### Stan po iteracjach

Arkusze:
- [renders/bait_mat_v0.1.jpg](renders/bait_mat_v0.1.jpg)
- [renders/bait_clay_v0.1.jpg](renders/bait_clay_v0.1.jpg)
- [renders/bait_macro_v0.1.jpg](renders/bait_macro_v0.1.jpg)
- [renders/bait_scale_v0.1.jpg](renders/bait_scale_v0.1.jpg)
- [renders/bait_hooks_v0.1.jpg](renders/bait_hooks_v0.1.jpg)

Ocena jest moja, nie użytkownika.

Dobrze:
- **Haczyki**: czysty drut z prawdziwym szpicem, zadziorem, kutym łukiem, oczkiem giętym z drutu (z widoczną szczeliną) albo łopatką. Sześć wzorów jest wyraźnie różnych. Wykończenia czytelne: czerwony, black nickel, nikiel, brąz, PTFE.
- **Rosówka**: mokra, z bruzdami segmentów, siodełkiem, ciemniejszym grzbietem i jaśniejszym końcem. Ostrze wychodzi z ciała przy łuku. W skali ok. 10,5 cm zwisu.
- **Węzeł bezwęzłowy i włos**: zwoje plecionki na trzonku, przypon przez oczko, kulka 15 mm wisi pod łukiem. W skali wszystko się zgadza.
- **Chleb**: czyta się jako miąższ (pory, postrzępiony brzeg).
- **Żywiec**: ukleja z gry (model Meshy użytkownika), 90 mm, ostrze przez górną wargę przed okiem. Wygląda wiarygodnie.

Słabe, do następnej wersji:
- **Kukurydza** nadal trochę „cukierkowa” i walcowata: brak przezroczystej okrywy i mączystego wnętrza w miejscu przekłucia.
- **Czerwie**: między ciałami zostaje 0,67 mm zachodzenia. Brakuje śladu przekłucia skóry.
- **Kulka**: kolor bliżej pastelowego łososia niż ciemnej kulki rybnej. Stoper czyta się jak bursztynowa kropla zamiast płaskiej „kostki”.
- **Chleb**: z przodu za gruby (4,6 mm, ściśnięty płatek bywa cieńszy). Brak skórki.
- **GLB do gry niesie tylko kolor wierzchołków i stałe współczynniki.** Cętki kulki, pory chleba i połysk robaka są tylko w renderach. Bake tekstur to pierwszy punkt v0.2. Kulka i stoper nie mają w GLB koloru wierzchołków, więc dostają stały kolor bazowy.
- **Czerwie: budżet 3000 przekroczony** (3316 tr.). Decymacja liczy każde ciało osobno, a tarczki przetchlinek dochodzą do tego.
- **Haczyki**: łopatka wychodzi na 2,2–2,3 d szerokości zamiast 2,6 d ze specu (zaokrąglona korona i rozstaw przekrojów). Rzeczywistego haczyka do porównania nie mierzyłem.

## Przynęty na haczyk v0.2: iteracje (2026-12-09)

Arkusze: `renders/bait_new_mat_v0.2.jpg` (nowe przynęty), `bait_new_scale_v0.2.jpg` (z linijką), `bait_macro_v0.2.jpg`, `bait_fixed_v0.2.jpg` (poprawione benchmarki), `bait_glb_v0.2.jpg` (GLB LOD0/LOD1 po imporcie).

| Przynęta | Co było źle w pierwszym renderze | Poprawka |
|---|---|---|
| konopie | biała szczelina niewidoczna; dwa ziarna się przenikały | szersza szczelina z wybrzuszeniem brzegów; jedno ziarno |
| pellet | gwiazda trójkątów na biegunie walca | oś walca w poprzek drutu |
| kasza | płaskie ziarna zbite w grudę | grubsze ziarna, rozstawione: dwa na łuku, jedno przy ostrzu |
| skórka chleba | kolce w miąższu, różowa skórka, ostrze w środku kawałka | płytsze pory, gęstsza siatka, złotobrązowa skórka; przebita przez róg, zwisa pod łukiem |
| pędrak | przetchlinki jak duże plamy | mniejsze i ciemniejsze |
| jętka, chrabąszcz | owad leżał na boku (kierunek „w górę” równoległy do ostrza) | przebicie w dnie łuku, „w górę” = trzonek |
| chrabąszcz | pokrywy gładkie i błyszczące jak plastik | wyższe żeberka, punktowanie, nalot włosków, mniej coat |
| dendrobena | za jasna, cielista | ciemniejszy purpurowy grzbiet, węższe jasne pierścienie |
| pinkie | wyglądały jak białe czerwie | różowawy odcień |
| kukurydza, kulka, czerwie | uwagi użytkownika do v0.1 | zob. BAIT_GENERATOR_SPEC.md, „Przynęty v0.2” |

Kontrola GLB (`check_glb.py`, import do pustej sceny): konopie, skórka, pędrak, jętka, chrabąszcz i dendrobena w LOD0 i LOD1 mają tekstury, punkty montażowe i właściwe wymiary w mm. LOD1 różni się od LOD0 tylko obrysem z bliska.

Zostaje (v0.3): ~~jętka ma za szerokie skrzydła, a w grze są nieprzezroczyste~~ (poprawione w 0.3.0 i 0.3.1). Pokrywy chrabąszcza wciąż trochę błyszczą. Brzeg skórki chleba jest kanciasty.

## Wędki: chwyt V0.5.2 (2026-12-10)

Narzędzie: `cad/rod_grip.py BUILDS`. Zapisuje `mounts_m.GripPoint`, `mounts_m.RearGripPoint` i `grip` w `<id>.json`, a puste węzły dopisuje we wszystkich GLB (hero i LOD1–3). Zmienia tylko część JSON pliku GLB, siatek nie dotyka. Wynik kontroli jest w `BUILDS/grip_qa.json`.

Kontrola automatyczna, 198 wędek, 792 GLB, 0 błędów:
- węzeł istnieje i zgadza się z JSON-em do 0,01 mm, punkt leży na osi (x = z = 0);
- oś jest wewnątrz części: z osi wychodzi 180 promieni w płaszczyźnie przekroju i każdy trafia w przekrój siatki;
- średnica w przekroju siatki hero (90. percentyl najdalszych trafień; rowki, kanał stopki i okienko uchwytu obniżają tylko część promieni) zgadza się z JSON-em ±0,5 mm. Maksymalny błąd 0,34 mm, średni 0,06 mm.

Uwagi:
- **13 wędek z rękojeścią carp_abbrev** (rod_stalker_*, rod_karpik_*, rod_koi_*, rod_nordkapp_*, rod_esox_deadbait_*):
  - OCC zostawił w siatce hero tylny chwyt EVA bez pierścieni między −311 a −257 mm, więc siatka jest tam stożkiem bez wybrzuszenia z projektu.
  - W tym miejscu siatka ma 25,5 mm, a projekt 26,4 mm.
  - JSON podaje średnicę zmierzoną na siatce (na niej zamyka się dłoń), a wartość projektową w `diameter_mm_rear_design` (`diameter_source`).
  - Naprawa wymaga przebudowy tych siatek.
- **LOD-y** (tylko ostrzeżenia, 264):
  - LOD1 teseluje chwyty z tolerancją kątową 0,8 rad, więc mają 8 boków i rzadkie pierścienie; średnica wychodzi do 3,4 mm mniejsza niż w projekcie.
  - LOD2 i LOD3 (lathe 12/10) odbiegają do 0,41 / 0,85 mm.
  - Dłonie trzymają siatkę hero.
- W katalogu nie ma wędek castingowych ze spustem ani muchowych czy podlodowych: wszystkie 198 mają kołowrotek stały pod uchwytem `pipe_downlocking`, więc `trigger` = false.
- Rama RodRig jest wspólna (zaślepka −330, siedzisko 22–144 mm), dlatego `GripPoint` (0, 100, 0) i `RearGripPoint` (0, −264, 0) wypadają tak samo wszędzie poza carp_abbrev (−274: tylny chwyt ma 76 mm, dłoń na jego środku).
- Średnice różnią się między wędkami: tył 21,1–28,4 mm; w miejscu prawej dłoni wszędzie 20,5 mm (korpus uchwytu).
- Blender (import glTF): węzły `GripPoint` i `RearGripPoint` w hero i LOD3 wczytują się w swoich miejscach.
- Ścieżka budowania (`rod_spin.build` → `rod_build`), pełny build kontrolny rod_stalker_270 (`X:/Gra/equipment-factory-builds/rod_grip_check`):
  - te same punkty (0, 0,1, 0) i (0, −0,274, 0), styl carp_duplex, `extras.grip` w GLB hero i LOD1–3;
  - OCC znów teseluje tylny chwyt bez wybrzuszenia (25,52 mm wobec 26,36 mm z projektu). Build zapisuje średnicę z projektu, dlatego **po każdej przebudowie wędek trzeba uruchomić `cad/rod_grip.py BUILDS`**: wpisuje średnice z siatki i sprawdza wynik.
- Przy okazji: `rod_build --textures` wymaga, żeby folder wyjściowy i tekstury były na tym samym dysku (`os.path.relpath`). Wcześniej tego nie odnotowano.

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

## v0.8.1 (2026-12-13): przeliczenie 69 geometrii i cztery przypadki LOD z 0.8

Rendery: [renders/lure_v0.8.1_lodcheck.jpg](renders/lure_v0.8.1_lodcheck.jpg) (hero / LOD1 / LOD2 / LOD3 przy 160 / 80 / 40 px), pełna tabela: [renders/lure_v0.8.1_lodcheck.md](renders/lure_v0.8.1_lodcheck.md). Tolerancja jak w 0.8: kolor ≤ 4 %, obrys ≤ 8 %.

- (W) **Przeliczenie 0.8**: 69 z 69 geometrii z `lure_rebake_0.8_todo.txt` przeliczonych przez kolejkę, po 2 naraz, wszystkie rc=0. Budżetów trójkątów całego katalogu nie liczyłem ponownie (ASSET_REGISTRY nadal ze stanu 0.7.1).
- **Zmiany w generatorze** (`efactory/lure_game.py`):
  - LOD3: metalowe części z czynnikami (haki, kółka, druty) mają szorstkość co najmniej 0,35 (`LURE_LOD3_METAL_ROUGH`, 0 wyłącza). To ten sam zabieg przeciw migotaniu odblasków co w haczykach;
  - warianty `game_<klucz>_far` w `_colourways.json` mają teraz kolor i metaliczność swojego klucza (wcześniej szare);
  - `LURE_PLATE_BLUR="lod1,lod2,lod3"` (sigma w pikselach) rozmywa mapę normalnych blach na LOD-ach. Opcja jest domyślnie **wyłączona**: z 1,5 / 1,0 / 0,7 różnice wobec wersji bez rozmycia wyszły w granicach ±0,7 %, czasem na niekorzyść (wahadłówka wąska LOD1 3,4 → 3,7 %).

| Przynęta (przy 160 / 80 / 40 px) | LOD1 kolor % | LOD2 kolor / obrys % | LOD3 kolor / obrys % |
|---|---|---|---|
| pilker spoon_jig_40 | 5,3 / 7,3 / 8,2 | 7,6 / 9,2 / 12,7 (obrys ≤ 3,1) | 7,9 / 9,5 / 12,4 (obrys ≤ 3,8) |
| willow spinner_long_3 | 4,8 / 4,1 / 3,4 | 5,8 / 4,4 / **3,5 / 7,7** | 11,4 / 8,9 / 7,7, obrys 7,3–10,6 |
| wahadłówka wąska spoon_narrow_14 | **3,4 / 3,9 / 3,5** | 5,1 / 5,5 / 5,4 (obrys ≤ 3,0) | 5,3 / 6,1 / 6,4 |
| spinnerbait_14 | 4,7 / 4,1 / **2,0** | 6,9 / 5,5 / 5,0, obrys 10–11 | 6,9 / 5,7 / 4,7, obrys 8,5–10 |

### Ocena (moja, nie użytkownika)

- (W) **Żaden z czterech przypadków nie wszedł w tolerancję na LOD2–3.** Zmiany generatora prawie nic nie zmieniły w liczbach. Pomiar z 0.8 i ten z 0.8.1 różnią się też dlatego, że teraz renderowany był od nowa również hero.
- (W) **Spinnerbait, obrys LOD2:** 6,4–8,1 % w 0.8, teraz 10–11 %. Na arkuszu pojedyncze paski spódniczki leżą inaczej niż w hero. Przyczyny nie ustaliłem: rozmycie jest tu wykluczone (bez niego wynik ten sam), więc różnica pochodzi z przeliczonej geometrii. Do sprawdzenia przy następnej wersji przynęt.
- (P) **Co z tego widać w grze.** `FactoryLure.Spawn` przełącza poziomy przy wysokości na ekranie 0,06 / 0,02 / 0,006 / 0,0008, czyli przy ok. 86 / 29 / 9 / 1 px przy 1440 px wysokości ekranu:
  - LOD1 gra pokazuje między 29 a 86 px. Tu mieszczą się wahadłówka wąska i spinnerbait przy 40 px; willow ma 4,1 % przy 80 px; pilker nie mieści się (7,3–8,2 %);
  - LOD2 gra pokazuje dopiero poniżej 29 px, a LOD3 poniżej 9 px. Pomiar przy 40 px jest więc ostrzejszy niż to, co widać w grze, a przy 9 px przynęta ma kilka pikseli.
- **Pilker:** hero przy 40–80 px migocze od drobnego ziarna polerowanej blachy (szum ok. 0,3 mm w `lure_mat.py`), a każdy LOD uśrednia to ziarno inaczej. Na arkuszu LOD-y wyglądają gładziej niż hero, ale nie gorzej. Rozwiązaniem jest raczej ziarno, które mięknie z odległością w samym materiale hero (np. szorstkość z mipów), niż poprawki LOD-ów. Do następnej wersji.
- **Nie sprawdzone:** przynęty spod wody na różnych odległościach w samej grze. Smoke robi zbliżenie z 0,3 m (`gearcast_*_lure`) i rząd przynęt z bliska.

### Zamknięcie: mapa poziomów zamiast poprawiania generatora (decyzja Dostępu, 2026-12-13)

Przynęta ma kilka tysięcy trójkątów, więc oszczędność na LOD-ach jest pomijalna, a widoczna wada nie. Każdy z czterech modeli dostał więc w json mapę poziomów `lod_map` (tabela `LOD_MAP` w `tools/unity/factory_lures.py`, odczyt w `FactoryLure.MapOf`). Każdy z czterech progów LODGroup (0,06 / 0,02 / 0,006 / 0,0008 wysokości ekranu, czyli ok. 86 / 29 / 9 / 1 px przy 1440 px) pokazuje poziom, który mieści się w tolerancji przy rozmiarach, w jakich ten próg jest rysowany. Jeśli żaden się nie mieści, zostaje hero. Pod ostatnim progiem model znika, tak jak przy innych przynętach. Poziomy, których żaden próg nie pokazuje, nie trafiają do gry.

- (P) Rozmiary, przy których sprawdzam: dla progu LOD1 pomiary przy 80 i 40 px, dla LOD2 i LOD3 najmniejszy pomiar, czyli 40 px. To więcej, niż te progi rysują, więc sprawdzian jest ostrzejszy niż gra.
- (W) Wynik z tych samych renderów i pomiarów co tabela wyżej ([renders/lure_v0.8.1_lodmap.md](renders/lure_v0.8.1_lodmap.md)). Wszystkie cztery mieszczą się w tolerancji na każdym używanym poziomie:

| Przynęta | lod_map | Slot LOD1 (29–86 px): poziom, kolor / obrys % przy 80 / 40 px | Slot LOD2 (9–29 px): przy 40 px | Slot LOD3 (1–9 px): przy 40 px | Wynik |
|---|---|---|---|---|---|
| spoon_jig_40 | 0000 | hero (wzorzec) | hero (wzorzec) | hero (wzorzec) | w tolerancji |
| spinner_long_3 | 0022 | hero (wzorzec) | lod2: 3.5 / 7.7 | lod2: 3.5 / 7.7 | w tolerancji |
| spoon_narrow_14 | 0111 | lod1: 3.9 / 1.4; 3.5 / 0.0 | lod1: 3.5 / 0.0 | lod1: 3.5 / 0.0 | w tolerancji |
| spinnerbait_14 | 0011 | hero (wzorzec) | lod1: 2.0 / 3.9 | lod1: 2.0 / 3.9 | w tolerancji |

- Pilker pokazuje hero aż do zniknięcia. Willow i spinnerbait pokazują hero na progu LOD1 (LOD1 przy 80 px miał 4,1 % koloru). Wahadłówka wąska na trzech dalszych progach pokazuje LOD1.

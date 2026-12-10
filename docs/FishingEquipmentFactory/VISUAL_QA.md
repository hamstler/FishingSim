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

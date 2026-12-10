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

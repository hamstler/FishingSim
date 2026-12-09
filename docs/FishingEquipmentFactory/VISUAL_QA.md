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

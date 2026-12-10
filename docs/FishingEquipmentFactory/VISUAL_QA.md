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

# Changelog fabryki

## Przynęty na haczyk 0.3.3 (2026-12-10): lista v0.4 domknięta (ruch w grze, dopasowanie do drutu, pory chleba, pęczek, włoski chrabąszcza)
- **Ruch w grze** (`unity/Assets/Scripts/Game/BaitMotion.cs`, nowy): dane „Motion” (TEXCOORD_1: odległość od miejsca trzymania i swoboda 0..1) poruszają modelem w wodzie. Wolne części kołyszą się na boki falą biegnącą od miejsca trzymania (0,9 Hz, długość fali 25 mm, wychylenie 0,25 × odległość, najwyżej przy 30 mm od trzymania, czyli ok. 7 mm na końcu ogona rosówki). Wielkość i tempo idą za `BaitWear.Appeal` (Fishing ustawia `FloatRig.Liveliness`; goły haczyk = 0). Kukurydza i kulki (swoboda 0) stoją. Zamiast Shader Graph: na CPU, na kopii siatki (1–8 tys. wierzchołków), tablice tworzone raz, bez alokacji na klatkę i bez przeliczania obwiedni. Poza wodą siatka wraca do spoczynku.
- **Przynęta na drucie haczyka z ekwipunku** (`BaitMotion.Fit`, `FloatRig.FitModel`): przekształcenie wzdłuż drutu oczko → kolano (`BendBottom`) → grot. Na każdym odcinku: obrót i skala, wzdłuż drutu pełna (przeszycia leżą na drucie nowego haczyka), w poprzek ograniczona do ±25 % (robak ma swoją grubość także na dużo większym haczyku); dwa odcinki zmieszane według odległości od drutu. Części trzymane (swoboda 0) idą za drutem, wolne przesuwają się sztywnie za punktem `BaitHeld` i zachowują prawdziwą wielkość. Normalne i styczne obracają się razem z nimi. Przynęty na włosie (węzeł `HairExit`: kulki) zostają przy starym dopasowaniu do kolana, bo wiszą pod łukiem, a nie na drucie. Smoke mierzy średnią odległość części trzymanej od powierzchni haczyka (jego wierzchołki) przed i po: 12 z 13 par bliżej albo tak samo (np. robak na 2/0 3,16 → 3,04 mm, chleb na aberdeenie #8 2,48 → 2,16 mm); czerwie na wbudowanym `hak5` 1,44 → 1,57 mm (bez progu, `hak5` nie jest haczykiem fabryki). Pierwsza wersja ze skalą obciętą na całym odcinku odsuwała robaka na 2/0 (3,16 → 4,35 mm), bo odcinek nie sięgał kolana nowego haczyka.
- **Pory chleba jako mapa** (`bait_shapes.bread_flake`, `bait_more.crust_on_hook`, `bait_build.export`): przy eksporcie powstają dwie bryły: gładka (bez porów, ten sam zarys) idzie do decymacji i do gry, a szczegółowa z porami jest masterem bake'u. Promień bake'u sięga głębiej o `bake_depth_mm` (płatek 0,7 mm, skórka 0,45 mm), żeby złapać dno porów. Brzeg płatka w grze nie jest już kanciasty, a pory są w kolorze i normalnych. GLB płatka 0,77 MB (było 0,98), skórki 2,34 MB (było 1,71; drobniejsza mapa normalnych gorzej się kompresuje).
- **Pęczek robaków w kontakcie** (`bait_shapes._relax_bunch`, `_worm_path`): linie środkowe trzech dendroben rozsuwane jak liny (punkty bliżej niż suma promieni pomniejszona o 12 % rozpychane, długość robaka zachowana, przeszycie 2,5 promienia wokół trzymania stoi), potem spłaszczenie ciał na płaszczyznach styku jak u czerwi (`_squash`). Linie środkowe: 3,79 mm w sobie → 1,22 mm (12 % promienia nacisku celowo); 2073 wierzchołki spłaszczone, 0,26 mm zachodzenia zostaje. Rosówka, dendrobena przez głowę i ochotka po refaktoryzacji mają tę samą geometrię (porównane GLB).
- **Włoski chrabąszcza** (`bait_more.chafer_on_hook`, `hair_tube`, `emit_many`): 260 krótkich szarobiałych włosków na przedpleczu, położonych do tyłu, gęstszych z boków i z przodu, dłuższych na brzegach bocznych, oraz 120 długich bladożółtych pod tułowiem. W renderach fabryki to geometria. W grze to obraz: przy eksporcie włoski idą tylko do mastera bake'u (`bake_only`), są 3 × grubsze (włosek 0,036 mm to ułamek teksela, ok. 0,09 mm na przedpleczu) i proporcjonalnie ciemniejsze, żeby przedplecze nie zrobiło się kredowe. GLB 1,61 MB.
- **QA**: nowa reguła `fresh` (eksport nowszy od specyfikacji). Kompilacja, która padła w Blenderze, zostawiała stary eksport, a reszta reguł przechodziła na nim (tak było przy pierwszej próbie włosków).
- Smoke `hooks`: chleb na aberdeenie #8 pod wodą i na brzegu; żywe przynęty muszą mieć ruchomą siatkę; para z haczykiem fabryki musi być dopasowana do drutu i nie dalej od niego niż stare dopasowanie (+0,1 mm). Zrzuty: `renders/baits_v0.3.3.jpg`.

## Przynęty na haczyk 0.3.2 (2026-12-10): ochotka z głową i posuwkami
- `efactory/bait_more.py` `bloodworm_parts` (blok `bloodworm` w specyfikacji, wywoływany z `worm_on_hook`): części larwy *Chironomus plumosus* na ciele robaka:
  - puszka głowowa 0,72 × 0,48 × 0,42 mm, żółtobrązowa (chityna), z ciemniejszym pyszczkiem i dwiema plamkami ocznymi z każdej strony, osadzona na pierwszym pierścieniu ciała;
  - przednie posuwki: jeden zrośnięty trzonek pod pierwszym segmentem tułowia, rozdwojony na końcu, z bursztynowymi koronkami pazurków;
  - tylna para posuwek z pazurkami, a między nimi 4 blade rureczki analne;
  - 2 pary długich (2,2 mm) rurek brzusznych na 8. segmencie odwłoka;
  - grzbietowe wyrostki (procerci) z pędzelkiem 6 ciemnych szczecinek każdy.
- `specs/bait_ochotka.json`: budżet 2600 trójkątów (było 1500; części dodają ~7,6 tys. trójkątów mastera), nowe ujęcia makro `head` i `tail`. GLB 0,78 MB. QA: PASS.
- Smoke `hooks`: ochotka na sode #16 pod wodą i na brzegu. Zrzuty: `renders/bait_ochotka_v0.3.2.jpg`.

## Przynęty na haczyk 0.3.1 (2026-12-10): przezroczyste skrzydła jętki w grze
- `efactory/bait_bake.py`: części ze specyfikacji `translucent` (u jętki materiał `Wing`) dostają w GLB drugi materiał: te same tekstury, a alfa w teksturze koloru (RGBA), glTF `alphaMode` BLEND, dwustronny. Alfa jest wypalana z jasności koloru tylko na wyspach UV tych ścian (zrasteryzowane trójkąty UV, poszerzone o 3 teksele): jasna błona = `alpha_clear` (0,4), ciemne żyłki i plamy do `alpha_dark` (0,92). Kolory referencyjne ze specyfikacji są linearyzowane, bo `Image.pixels` czyta kolor liniowo (pierwsza wersja dawała błonie 0,6–0,73).
- `efactory/bait_mat.py`: żyłki skrzydła rysuje materiał z UV skrzydła (8 podłużnych, 22 poprzeczne z lekkim falowaniem). Wcześniej siatka kolorów 30×14 rozmywała je w bake'u prawie do zera.
- `cad/bait_qa.py`: reguła `translucent` sprawdza materiał BLEND w GLB i odsetek tekseli z alfą < 1 (od 1 do 60 %). Jętka ma 9,8 % tekstury przezroczystej, a średnia alfa skrzydeł wynosi 0,47.
- Gra: glTFast daje skrzydłom `glTF-pbrMetallicRoughness_transparent_2s` (wariant jest w `Resources/HDVariants`). Pod wodą przezroczyste skrzydło znikało całkiem: przejście podwodne (`Underwater.shader`) i refrakcja wody widzą tylko głębię i kolor obiektów nieprzezroczystych, więc mgła wody przykrywała skrzydło jak tło. `FloatRig` pod wodą (hak poniżej `Waves.HeightAt`) podstawia w miejsce przezroczystego materiału nieprzezroczysty materiał tej samej przynęty, z tymi samymi teksturami (zamiana tylko przy zmianie stanu). Mokre skrzydło i tak traci przejrzystość. Smoke `hooks` wymaga tego dla przynęty pod wodą.
- Zrzuty: `renders/bait_jetka_alpha_v0.3.1.jpg` (render fabryki, gra w powietrzu, gra pod wodą).

## Przynęty na haczyk 0.3.0 (2026-12-09): konik polny, automatyczne QA, jętka i chrabąszcz poprawione
- Nowa zasada użytkownika: partia, która przejdzie automatyczne QA z progami, idzie do gry bez czekania na ocenę; rendery idą zbiorczo, a odrzucone rzeczy są poprawiane.
- `cad/bait_qa.py`: progi dla każdej przynęty: pliki, budżet LOD0 i LOD1, GLB ≤ 3 MB, pozycje skończone, rozmiar 4–160 mm, LOD1 ≤ 5 % różnicy rozmiaru od LOD0 (część odrzucona przez decymację), kolor nie płaski i w zakresie jasności, mapa normalnych z reliefem. Przynęty z rybą gry (bez bake'u) pomijają LOD1 i bake. Kalibracja: 18 zaakceptowanych przynęt przechodzi; test negatywny (płaski kolor, wierzchołek LOD1 wyrzucony o 0,5 m) daje FAIL. Nie sprawdza dziur bake'u wewnątrz wysp UV (bez rasteryzacji UV nie odróżnia ich od czarnego tła) ani kształtu: to nadal oko na renderach.
- `efactory/bait_more.py`: konik polny (`grasshopper`, gra `insect`): Chorthippus 20 mm, siodłowate przedplecze z jasnymi listewkami, głowa ze skośną twarzą, oczy, czułki nitkowate, głaszczki, pokrywy skórzaste wzdłuż grzbietu, przednie i środkowe nogi, tylne uda maczugowate z jodełką i ciemnym kolanem, złożona golenią z kolcami. Przebity przez tułów pod przedpleczem, haczyk chinu #10.
- Jętka: przednie skrzydła trójkątne (`_wing(shape="tri")`, cięciwa 0,36 długości zamiast 0,44): rozszerzają się od wąskiej nasady do długiego brzegu zewnętrznego, już nie „ćmie”. Nadal nieprzezroczyste w grze.
- Chrabąszcz: pokrywy i przedplecze matowe pod włoskami (materiał `hairy`: chropowatość 0,74, prawie bez lakieru, połysk włosków), bake niesie to do gry.
- Instalacja: 19 modeli, 19,1 MB.

## Haczyki gry 0.4.0 (2026-12-09): zużyty haczyk rozgina się na modelu (etap C)
- `cad/hook_series.py` 0.4.0: każdy GLB ma cel morfingu (blend shape) „open”, czyli ten sam haczyk zużyty do końca (`HookQuality.WornOut`). Od początku łuku każde załamanie linii drutu traci 25 % kąta (`OPEN_KEEP` 0,75, wchodzi łagodnie przez pierwsze 15 % łuku), a drut układa się na nowo wzdłuż tej linii. Oczko i trzonek zostają na miejscu, a ostrze odchyla się od trzonka o 41–59° (mediana 43°; najwięcej circle, bo zawinięte ostrze rozkręca się najbardziej). JSON: `open` (kąt, położenie grotu).
- `cad/bait_hook.py`: `lod0_mesh` zapisuje, do którego punktu linii drutu należy każdy wierzchołek (`lod0_src`), a zadziory punkt, na którym siedzą; kształt modeli bez zmian.
- 176 modeli od nowa: 7,9 MB (było 5,3: przesunięcia i normalne celu morfingu), wszystkie bryły poprawne.
- Gra: `FloatRig.Bent` (z `Profile.HookBent`, także w trakcie holu w `WearHook`) ustawia wagę „open” = zużycie × 100 %; sklep (`TacklePreview.HookBent`) pokazuje własny haczyk gracza w jego stanie.
- Render: `renders/hooks_open_v0.4.png` (kontury 16 wzorów: nowy, w połowie, zużyty).

## Haczyki gry 0.3.0 (2026-12-09): 176 modeli w 16 kształtach i 10 wykończeniach
- `specs/bait_hooks.json`: 11 nowych wzorów obok sode, chinu, iseama, livebait i baitholder: okrągły, sproat (parabola), kryształ (kanciasty), limerick (łuk ostry za ostrzem), aberdeen (długi trzonek), kirbed (ostrze w bok 16°), octopus (krótki, oczko odgięte do tyłu), circle (ostrze zawinięte 66°), szeroki łuk, wygięty trzonek, offset (podwójne załamanie pod oczkiem, nowy parametr `crank`).
- `cad/bait_hook.py` 0.3.0: oczko z danych przedmiotu (`eye` nadpisuje wzór), `crank`.
- `cad/hook_series.py`: jeden GLB na przedmiot z `data/tackle/hooks` (jego wzór, oczko, drut `WireMm`, wykończenie), w układzie modeli przynęt (początek = LineAttach), z węzłami punktów i materiałem glTF z wykończenia (kamuflaż: plamy w COLOR_0). `--install` kopiuje do `assets/models/hooks/` (176 plików, 5,3 MB, 746–1406 tr.). Wszystkie bryły poprawne; masa modelu do `WeightG` gry 0,81–1,21 (mediana 0,96).
- `cad/hook_sheet_blender.py` (Blender -b): kafelki QA i miniatury na przezroczystym tle; `cad/hook_thumbnails.py`: miniatura na serię w atlasie sklepu (`gear.png`, klucze `hooks/<seria>`, jasna poświata pod drutem).
- Gra: `FloatRig` wiesza model haczyka z ekwipunku i chowa haczyk wbudowany w model przynęty (przynęta przesunięta na łuk nowego haczyka, `BendBottom`); sklep: miniatura serii i obracany podgląd 3D haczyka (`TacklePreview`).
- Rendery: `renders/hooks_series_v0.3.jpg`, `renders/hooks_sizes_v0.3.jpg`.

## Przynęty na haczyk 0.2.0 (2026-12-09): bake, 17 nowych przynęt, LOD1, podpięcie w Unity
- `efactory/bait_bake.py`: bake koloru, normalnych i chropowatości (ORM) z materiału Cycles do GLB. Przynęta jako jedna siatka i jeden materiał, nowe UV, „Motion” jako TEXCOORD_1.
- `efactory/bait_more.py`: konopie, groch, kasza, pellet, ciasto, skórka chleba, pędrak, jętka, chrabąszcz. W `bait_shapes.py`: dendrobena (head_twice, pęczek), ochotka (head_once), pinkie, kulka czosnkowa i pop-up, żywiec przez grzbiet, martwa płoć.
- LOD1 (`<id>_lod1.glb`, 800 / 1 500 tr.) i LOD0 haczyka jako rura po linii drutu (454–758 tr., było 3,3–5,7 tys.).
- Poprawki: kukurydza (klin, płaska korona), stoper kulki (hantel w poprzek), kolor kulki, kontakt czerwi per wierzchołek (0,18 mm po kontakcie).
- `cad/bait_install.py` kopiuje modele do `assets/models/baits/<id przynęty>.glb` (18 modeli, 17,4 MB). `FloatRig.cs` wczytuje je przez ModelLibrary i chowa przynętę z MeshKit; bez modelu zostaje MeshKit.

## Przynęty na haczyk 0.1.0 (2026-12-09), generator haczyków i 6 benchmarków przynęt
- `cad/bait_hook.py`: haczyki jako bryły B-rep (jeden loft drutu zakończony szpicem, zadziory, oczko-pierścień z tego samego drutu albo łopatka). STEP, GLB master i LOD0, JSON z linią środkową drutu i punktami. Wzory sode, chinu, chinu_spade, iseama, baitholder, livebait; 8 rozmiarów od #16 do 1/0 według tabel gry.
- `efactory/bait_*.py`: rosówka nawleczona, 3 czerwie, 2 ziarna kukurydzy, kulka 15 mm na włosie z węzłem bezwęzłowym, płatek chleba, ukleja na żywca przez wargę. Rendery clay, materiałowe, makra, w skali z linijką, siatka. Eksport GLB (początek = LineAttach, UV „Motion” na ruch, kolor „Col”) z JSON-em punktów montażowych.
- Specyfikacja: BAIT_GENERATOR_SPEC.md.

## 0.2.0 (2026-12-09), przebudowa geometrii: B-rep zamiast siatek z primitive'ów
- V0.1 zabezpieczone: tag `factory-reel-v0.1`, generator v0.1 bez zmian w `efactory/`.
- Nowy generator `tools/equipment_factory/cad/` (build123d / OpenCASCADE), spec `specs/reel_spin_3000_v02.json`:
  - skrzynia z loftu przez przekroje boczne (krzywe B-spline, odsunięcia z transformaty odległości, zwężenie ku górze);
  - szyjka z loftu przekrojów-profili wzdłuż krzywej Béziera, z rozszerzeniami przy skrzyni i stopce;
  - stopka jako płaska soczewka przycięta siedziskiem (walec) i walcem odchudzającym końce;
  - pokrywy boczne jako osobne bryły z prawdziwą szczeliną podziału;
  - piasty korbki toczone ze stopniami;
  - pusta szpula (metalowy rdzeń, wargi, fartuch z otworami) bez żyłki;
  - rotor (miska toczona plus ramiona loftowane po krzywej), kabłąk (drut przeciągany), rolka z rowkiem;
  - korbka (ramię loftowane), gałka toczona.
- `cad/glb.py`: własny zapis GLB z teselacji w układzie globalnym. `export_gltf` z build123d obracał części z `Location` o 90°.
- `cad/clay.py` i `clay_run.sh`: rendery „clay” w jednolitej szarości (widoki, makra, rozstrzał, siatka), przez kolejkę `heavy-queue`.
- `cad/winding.py` (Python) i `unity/Assets/Scripts/Game/LineWindingMesh.cs` (Unity): dynamiczny nawój. Siatka obrotowa z parametrów szpuli i wypełnienia 0–1, wyłączona przy 0. Pojemność według prawa objętości `SpoolCapacity` z gry.
- REFERENCE_STUDY.md: zdjęcia z Commons z licencjami i pomiar proporcji.

## 0.1.0 (2026-12-09)
- Fabryka założona: `tools/equipment_factory/` (build.py, check_glb.py, efactory/geo.py, mat.py, studio.py, reel_spinning.py).
- Generator kołowrotka z przednim hamulcem i spec benchmarku `reel_spin_3000_bench` (KAMINARI RAIDEN 3000, 5,2:1).
- Studio Cycles, 14 ujęć produktowych, eksport GLB hero (180 tys. trójkątów) z drzewem pivotów i JSON-em montażu, kontrola GLB po imporcie.
- Dwie iteracje QA (światła, puste sloty materiałów po booleanach, obrys korpusu, żeberka pokrętła, kadr makra rolki).
- Dokumentacja docs/FishingEquipmentFactory/ (14 plików).

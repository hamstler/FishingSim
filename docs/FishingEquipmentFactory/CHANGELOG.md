# Changelog fabryki

## Wędki 0.5.1 (2026-12-10), gatunki korka
- `rod_textures.py`: cztery nowe rodzaje korka. `cork_flor` (premium: mało, drobne przetchlinki, jaśniejszy i równiejszy), `cork_agglo` (aglomerat: granulki ~1 mm ze spoinami), `cork_burl` (burl: ciemne i jasne kawałki ~1,1 mm z ciemnym rysunkiem, w pierścieniach 12,7 mm), `cork_rubber` (gumokorek: granulki korka w szarej gumie). Granulki to ważony diagram Woronoja oglądany przez okresowe zniekształcenie, więc mają zaokrąglone, nierówne obrysy. Stare rodzaje mają te same bajty (stała kolejność ziaren `SEED_ORDER`).
- `rod_catalog.py`: `look.cork` z gatunkiem dla każdej rękojeści (tył / środek / przód) według klasy blanku (`CORK_GRADE`) oraz akcent z tyłu: gumokorek w karpiówkach z korkiem, burl w pstrągówkach (`CORK_REAR`). Specyfikacje różnią się tylko tym polem.
- `rod_uv.py`: siatka korka (wszystkie rękojeści w jednym prymitywie) jest dzielona po trójkątach według najbliższego zakresu rękojeści i dostaje materiały `cork`, `cork_flor`, `cork_agglo`, `cork_burl`, `cork_rubber` (drugi gatunek jako węzeł potomny `Handle_cork_<gatunek>`).
- 82 wędki z korkiem przeteksturowane, QA materiałów: 792 GLB, 0 błędów.

## Wędki 0.5.0 (2026-12-10), materiały: UV, tekstury kafelkowe, poprawka LOD2
- `cad/rod_textures.py`: 15 rodzajów tekstur PBR (kolor sRGB, ORM, normal OpenGL) malowanych z szumu w numpy, kafelki bez szwu (szum filtrowany na torusie, odległości okresowe), wysokości w mm i prawdziwe nachylenie w normal mapie. Korek (6 klejonych pierścieni po 12,7 mm, każdy pod własnym kątem, przetchlinki, kit korkowy, spoiny), EVA (pory 0,05–0,18 mm, komórki pianki), koszulka X, guma, uchwyt grafitowy, aluminium toczone, ramy przelotek, nić omotki pod żywicą i 7 wykończeń blanku (połysk, mat, metalik, karbon nieszlifowany, jesion, szkło, splot 3K).
- `cad/rod_uv.py`: UV owinięte wokół osi blanku w prawdziwych mm (całkowita liczba kafli dookoła części, losowe przesunięcie na część), rzut płaski na denkach, biegunowy (koncentryczne ślady toczenia) dla aluminium, rzut na (r, y) dla ścianek omotki nad stopką, rzut pudełkowy dla ram przelotek. Tangenty glTF. `retexture` przerabia gotowy GLB bez przebudowy OCC.
- `rod_glb.write_assembly`: TEXCOORD_0, TANGENT, tekstury jako wspólne pliki obok (URI względne, nie osadzone). `rod_build.py --textures DIR`, `rod_catalog_build.py` bierze `OUT/textures` sam.
- `cad/rod_material_qa.py`: kontrola wszystkich GLB (pliki tekstur, liczności i skończoność UV/tangentów, tangenty jednostkowe i prostopadłe do normalnej, rozciągnięcie tekseli z wykrywaniem złych szwów).
- `cad/rod_material_sheet.py` + `rod_material_contact.py`: zbliżenia materiałów z GLB gry w studiu Cycles (rękojeść, korek/EVA, makro, stopka, uchwyt, przelotka, omotka, blank, szczyt) i arkusze.
- LOD2: przy pomijaniu części szczytówka idzie na sam koniec kolejki (`fit_budgets`). W V0.4.1 23 wędki traciły na LOD2 ramę szczytówki; po przebudowie mają ją, a zamiast niej odpadły 34 ramy przelotek pośrednich.

## Wędki 0.4.1 (2026-12-09), budżety trójkątów
- `rod_build.fit_budgets`: poziom ponad budżetem zgrubia tylko tor przelotek, tym mocniej, im dalej od uchwytu. Pierścienie i ramy zgrubiają z siłą 0,3. Gdy to nie wystarcza, pomija części od najdalszej przelotki. Siatki są wspólne z budową (`level_mesh`, pamięć podręczna). Zapis w `<id>.json` jako `budget_fit`.
- Przebudowane 122 wędki ponad budżetem. Teraz 0 wędek ponad budżetem na którymkolwiek poziomie. Na LOD2 w 23 wędkach pominięte są ramy szczytówki lub najdalszych przelotek.
- `rod_catalog_build.sh`: STREAMS (równoległe zadania kolejki), IDS_FILE, FORCE. `rod_catalog_stats.py`: trójkąty z `<id>.json`, wiersz zgodności z budżetami.
- `rod_guide_compare.py`: zbliżenia przelotek z dwóch budów, przed i po. `rod_lineup.py` można importować.

## Wędki 0.4.0 (2026-12-09), katalog 70 serii / 198 wędek
- Badanie rynku (ROD_MARKET_STUDY.md): typowe zakresy dla 20 kategorii z publicznych stron sklepów i producentów, bez kopiowania danych konkretnych produktów.
- `catalog/rod_series.py`: 27 serii z gry (te same id, marki i długości) + 43 nowe serie (ultralekkie, pstrągowe, drop shot, jig, big bait, sandaczowe pionowe, morskie, pilkery, szczupakowe, teleskopy, pickery, feedery dalekie i rzeczne, węgorzowe, linowe, sumowe gruntowe, markerówki, spodówki, odległościówki, bolonki do 8 m, surf).
- `cad/rod_bend.py`: model gięcia blanku. Elastica dużych ugięć liczona strzałem od szczytu. Krzywa testowa przy 80° pochylenia szczytu, akcja jako udział górnej 1/3 w obrocie przy 10 % TC. `solve_blank` dobiera średnicę szczytu, dolnika i wykładnik zbieżności tak, żeby osiągnąć TC i akcję w granicach uchwytu (rdzeń gwintu 17,4 mm). Szczytówki szklane dopasowywane osobno. Raport gięcia, sztywności 10 przegubów gry.
- `cad/rod_catalog.py`: specy `specs/catalog/*.json` (zapis tylko przy zmianie treści), indeks `catalog/rod_catalog.json`, wykresy gięcia, tabela w ROD_CATALOG.md.
- Generator (`rod_spin.py`):
  - profil blanku ze specu (`blank.profile`);
  - N części: nasuwki z omotką albo teleskop (gniazda z pierścieniem);
  - nazwy `Blank_Butt/Tip`, `Blank_One`, `Blank_P<i>`;
  - malowany szczyt (`blank_tip`);
  - opcjonalne odcinki rękojeści;
  - przelotki odsunięte od stref łączeń (`guide_moves`).
- `rod_build.py`:
  - materiały ze specu (`materials`), nowe klasy `shrink` i `blank_tip`;
  - `--no-master` (bez brył części);
  - w `<id>.json` bloki `catalog`, `bend`, `game_rod_data`.
- `rod_catalog_build.py` (budowa wsadowa: 1500 s na wędkę i druga próba, bo OCC bywa niedeterministyczny), `rod_catalog_build.sh` (grupy przez kolejkę), `rod_catalog_stats.py`, `rod_lineup.py` + `rod_lineup_label.py` + `rod_lineup_all.sh` (zestawienia GLB w skali 1:1).
- Poprawki z budowy 198 wędek:
  - przelotka szczytowa: zaokrąglenie tulejki zaczyna się 0,04 mm pod oprawą pierścienia, bo przy rozmiarze 10 ścianki w jednej płaszczyźnie wieszały albo psuły fuse; ponowienie z przesunięciem oprawy;
  - zaczep: omotka próbuje kolejnych miejsc (do +15 mm), gdy loft OCC zawiedzie;
  - strefa łączenia dla przelotek to tylko wylot nasuwki z omotką, a nie cała zakładka. Przelotka benchmarku stoi tam, gdzie w V0.3.
- Wszystkie 198 wędek zbudowane. Regresja benchmarku: punkty montażowe identyczne z V0.3.

## Wędki 0.3.0 (2026-12-09), otwarte punkty V0.2
- Normalne z powierzchni B-rep: `rod_build.tessellate` liczy normalną wierzchołka z płata OCC w jego węźle UV (`BRepGProp_Face.Normal`), zamiast uśredniać ją z długich, cienkich trójkątów. Normalne trafiają do części, GLB gry i LOD-ów (`rod_glb`), a `rod_clay` renderuje części z normalnymi z pliku.
- Omotka:
  - wysokość i szerokość wzdłuż blanku jako gładka obwiednia (maksimum ±0,3 mm, potem Gauss 0,25 mm), przekroje rozłożone równo;
  - przekrój to jedna analityczna funkcja 1/(1 + (φ/q)^8) w 144 punktach, a nie plateau z barkami cos²;
  - nić owija pas ramy w miejscu, gdzie unosi się on przed końcem omotki (`strip().last_cover`);
  - żywica to osobny loft od końca nici.
- Przycinanie omotki: najpierw blankiem, potem podział płaszczyznami na nić, pasek i żywicę. Każdy kawałek jest cięty ramą osobno i przyjmowany tylko wtedy, gdy stracił nie więcej niż zakładkę ramy. Każda przelotka ma klin żywicy (wcześniej Guide3 go gubił).
- Rama zbierająca: koniec środnika zwęża się i cienieje. Nogi zaczynają się wewnątrz środnika, a kończą w połowie oprawy, więc nie ma szwu ani uskoku.
- Zaczep: pięta stopki zaokrąglona w rzucie (przecięcie z walcem), cieńsza na końcu.
- LOD2–3: rękojeści i zaślepka budowane z profilu toczenia (`lathe_mesh`: Douglas-Peucker, podział na narożach > 35°, 12/10 segmentów), bez teselacji B-rep. Nadpisania tolerancji usunięte.
- `add()` pomija bryły puste po operacjach logicznych.
- Teselowane bryły LOD1–3 mają normalne uśrednione (`smooth_normals`). Normalne z powierzchni na grubej siatce dawały smugi.

## Wędki 0.2.0 (2026-12-09), lista V0.2
- Przelotki: stopka i noga z jednego tłoczonego pasa (`band_section`: przekrój wygięty po blanku, prostujący się z wysokością, z przetłoczeniem). Ścieżka pasa to jedna krzywa Béziera próbkowana równo po długości (loft przez nierówno rozłożone przekroje zapętlał się). Rama zbierająca: środnik rozchodzący się na dwie nogi.
- Omotka z klinem żywicy na nogę (część `_Resin`, materiał `epoxy`), przycinana płaszczyznami. Gdy OCC gubi objętość, cięcie powtarzane jest inną metodą.
- Uchwyt: kanał pod stopkę, okno na blank, gwint tylko do nakrętki (+1,5 mm). ReelMount obniżony o kanał.
- Zaczep: zwężająca się pięta.
- `rod_build.py`: LOD1–3 (`<id>_lod1..3.glb`) ze specu `lods`. Na każdy poziom: tolerancje, nadpisania per część, lista pominiętych części (fnmatch) i uproszczone bryły (`proxies`: korpus uchwytu bez rowków, nakrętka bez frezów). Liczby trójkątów zapisywane do JSON.
- `rod_clay.py --lod N`, arkusz LOD w `rod_render_set.sh`.

## Wędki 0.1.0 (2026-12-09), generator wędki spinningowej B-rep
- `cad/rod_spin.py`: wędka spinningowa ze specu (`specs/rod_spin_270_bench.json`, BOREALIS GLIMT 270 S).
  - Blank z prawem zwężania według akcji, nasuwka z omotką.
  - Rękojeść dzielona (korek), zaślepka z logo.
  - Uchwyt rurowy z gwintem helisą, nakrętką i kapturami.
  - 8 przelotek (rama z pasa blachy, wkład, omotka-powłoka), szczytowa, zaczep.
  - Blank pocięty na 10 sekcji gięcia ramy RodRig.
- `cad/rod_build.py` i `cad/rod_glb.py`: części, GLB gry z hierarchią `Handle`/`Seg0..9` i punktami montażowymi, JSON z kontrolą przebiegu żyłki i stopki kołowrotka. Teselacja z czyszczeniem triangulacji OCC (`BRepTools.Clean_s`).
- `cad/rod_clay.py`, `rod_render.sh`, `rod_render_set.sh`: rendery clay i test gięcia GLB w Blenderze headless.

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

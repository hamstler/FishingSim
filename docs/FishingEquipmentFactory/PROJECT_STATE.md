# Project Precision: stan projektu

## Wędki: materiały V0.5 (2026-12-10), **czeka na ocenę użytkownika**

Prośba użytkownika: „tekstury chropowatości, wygląd prawdziwego korka i pianki EVA” + poprawka LOD2.
- **Tekstury** (`cad/rod_textures.py`, MATERIAL_LIBRARY.md): 15 rodzajów, wspólne dla całego katalogu, `X:\Gra\equipment-factory-builds\rod_catalog\textures\` (43 MB PNG). Odtwarzalne z kodu, bez pobranych zdjęć.
- **UV i tangenty** (`cad/rod_uv.py`): wszystkie 198 wędek × 4 poziomy (792 GLB). QA materiałów (`rod_material_qa.py`): 0 błędów.
- **LOD2**: szczytówka zachowana we wszystkich wędkach (23 przebudowane), budżety dalej spełnione (0 ponad budżetem).
- **Rendery**: `renders/rod_materials_v0.5_*.jpg` (VISUAL_QA.md, V0.5).
- **V0.5.1, gatunki korka** (prośba użytkownika: „warianty korka”): flor, standard, aglomerat, burl, gumokorek; 82 wędki z korkiem przeteksturowane, QA 0 błędów. Rendery `renders/rod_materials_v0.5.1_cork_*.jpg`.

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

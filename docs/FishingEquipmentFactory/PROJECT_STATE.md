# Project Precision: stan projektu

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

## Przynęty na haczyk: stan na 2026-12-10 (generator 0.3.3)

Lista v0.4 z BAIT_GENERATOR_SPEC.md jest domknięta (0.3.0–0.3.3, zob. CHANGELOG): konik polny, przezroczyste skrzydła jętki, ochotka z głową, pory chleba w mapach, pęczek w kontakcie, włoski chrabąszcza, ruch przynęty w wodzie (`BaitMotion`) i przynęta na drucie haczyka z ekwipunku. Sprawdzone: QA fabryki 24/24, build Unity i smoke `hooks` OK (2026-12-10). Ruch w grze sprawdzony tylko tym, że siatka się porusza (smoke liczy ruchome siatki); zrzut nie pokazuje ruchu, ocena na żywo należy do użytkownika.

## Przynęty na haczyk: stan na 2026-12-09 (generator v0.2.0)

Etap 1 (v0.1) zaakceptowany. Specyfikacja: [BAIT_GENERATOR_SPEC.md](BAIT_GENERATOR_SPEC.md), iteracje: [VISUAL_QA.md](VISUAL_QA.md#przynęty-na-haczyk-v02-iteracje-2026-12-09).

### Zrobione w v0.2

- **Bake do GLB**: kolor, normalne i chropowatość z materiału Cycles; przynęta jako jedna siatka z jednym materiałem. Sprawdzone renderem GLB po imporcie.
- **23 przynęty** (6 z v0.1 poprawionych i 17 nowych): dendrobena (dwa razy przez głowę, pęczek 3), ochotka, pinkie, konopie, groch, kasza, pellet, ciasto, skórka chleba, pędrak, jętka, chrabąszcz, kulka czosnkowa, pop-up, ukleja przez grzbiet, martwa płoć.
- **LOD1** dla wszystkich poza rybami; **LOD0 haczyka** 454–758 tr.
- **Unity**: 18 modeli w `assets/models/baits/` (17,4 MB), `FloatRig.cs` wczytuje je przez ModelLibrary. Kod skompilowany Roslynem z bibliotekami Unity; **nie** zbudowany w Unity i nie uruchomiony w grze.

### Uczciwa ocena

Z bliska w Cycles najlepiej wyglądają robaki, pędrak, chrabąszcz, kulki, ciasto, groch i ryby. Słabiej: skórka chleba (rendery pokazują głównie miąższ, brzeg kanciasty po decymacji). W grze będzie mniej niż w renderach: SSS, mokry coat i przezroczystość nie przechodzą przez bake. Przynęta w wodzie ma ±25 % skali względem haczyka gracza.

### Otwarte

- `HookData.WeightG` w grze jest ok. 3× większe niż masa drutu z B-rep. Decyzja użytkownika: zostawić czy przeliczyć.
- Lista v0.3 w BAIT_GENERATOR_SPEC.md: konik polny, shader ruchu, przynęta niezależna od rozmiaru haczyka, poprawki jętki i chrabąszcza.


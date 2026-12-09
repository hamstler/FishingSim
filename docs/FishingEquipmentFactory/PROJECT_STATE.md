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

## Przynęty na haczyk: stan na 2026-12-09 (generator v0.1.0, etap 1), **czeka na ocenę użytkownika**

Specyfikacja: [BAIT_GENERATOR_SPEC.md](BAIT_GENERATOR_SPEC.md). Iteracje i ocena: [VISUAL_QA.md](VISUAL_QA.md#przynęty-na-haczyk-v01-iteracje-2026-12-09).

### Zrobione

- **Generator haczyków B-rep** (`cad/bait_hook.py`, build123d/OCCT):
  - 6 wzorów (sode, chinu, chinu z łopatką, iseama, baitholder, livebait), 8 egzemplarzy od #16 do 1/0;
  - wymiary L i d z tabel gry, proporcje wzorów (S);
  - wszystkie bryły ważne;
  - wyjście: STEP, GLB master i LOD0 (3,3–5,7 tys. tr.; za ciężki, do v0.2), JSON z linią środkową drutu, punktami i masą.
- **6 benchmarków przynęt** (`efactory/bait_*.py`):
  - rosówka nawleczona na baitholder #4;
  - 3 czerwie na sode #16;
  - 2 ziarna kukurydzy na chinu #10;
  - kulka 15 mm na włosie z węzłem bezwęzłowym na iseama #6;
  - płatek chleba na chinu spade #10;
  - ukleja 90 mm przez wargę na livebait #2 (model ukleji z gry).
- **Rendery**: clay, materiałowe, makra, w skali z linijką, siatka. Arkusze w `renders/bait_*_v0.1.jpg`, pełne PNG w `X:\Gra\equipment-factory-builds\bait\`.
- **Eksport GLB do gry**:
  - początek układu = LineAttach (węzeł żyłki), +Y w górę, metry;
  - puste obiekty montażowe: PointTip, BarbTip, EyeCentre, BendBottom, BaitHeld oraz dla kulki HairExit i BoilieCentre;
  - UV „Motion” (TEXCOORD_1) do ruchu miękkich przynęt w shaderze, kolor wierzchołków (COLOR_0);
  - JSON z punktami w mm i m.
  - Sprawdzone przez odczyt nagłówka GLB.
  - Budżety: przynęta 3–4 tys. tr. plus haczyk LOD0; żywiec 30 tys. (model z gry bez zmian).

### Uczciwa ocena

Haczyki, rosówka, węzeł z włosem, chleb i żywiec wyglądają realistycznie w renderach Cycles z bliska i w skali. Kukurydza i czerwie są poprawne, ale słabsze: kukurydza „cukierkowa”, czerwie lekko się przenikają (0,67 mm). Kulka ma za jasny kolor i zły kształt stopera.

**Gra dostanie mniej niż widać w renderach.** GLB niesie tylko kolor wierzchołków i stałe współczynniki, bez wypalonych tekstur. Pory, cętki i mokry połysk zostają w Cycles. W Unity nic nie jest podpięte ani uruchomione.

### Następne kroki (v0.2, po ocenie użytkownika)

Pełna lista jest w BAIT_GENERATOR_SPEC.md. Najważniejsze:
1. Bake tekstur do GLB.
2. Pozostałe przynęty z gry: czerwony robak, pinkie, ochotka, konopie, groch, kasza, ciasto, pellet, pop-up, skórka, pędrak, jętka.
3. Pozostałe sposoby zakładania robaka i żywiec przez grzbiet.
4. LOD1.
5. Integracja w `FloatRig.Dress` z vertex shaderem ruchu.

# Project Precision: stan projektu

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

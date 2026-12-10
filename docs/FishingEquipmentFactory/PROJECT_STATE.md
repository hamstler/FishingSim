# Project Precision: stan projektu

## Przynęty spinningowe: stan na 2026-12-10, generator 0.8.0, **niezaakceptowane**

- **0.8.0** (otwarte punkty LOD z 0.7.1 i nowe serie metalu):
  - wahadłówka klasyczna schodzi do LOD3, obrotówka okrągła do LOD2–3 (normalne blachy z mastera);
  - hak główki offsetowej jest ciemny na każdym LOD-zie (6 boków, szorstki materiał), paletka tail-spinnera przebudowywana na kółku;
  - paski spódniczek leżą płasko na kołnierzu, także w masterze; na LOD2–3 są skrzyżowanymi wstążkami z własnym układem UV;
  - nowe serie `spinner_long`, `spinner_tail`, `spinner_headed`, `spoon_narrow`, `spoon_wide`, `spoon_jig` (23 rozmiary, arkusze `renders/lure_v0.8_<seria>_catalog.jpg`).
  - Kontrola 12 przedstawicieli: VISUAL_QA v0.8, [renders/lure_v0.8_lodcheck.jpg](renders/lure_v0.8_lodcheck.jpg).
  - Otwarte: spinnerbait LOD2 na granicy tolerancji, wahadłówka wąska LOD2 (kolor 5 %), willow LOD3, pilker (tłoczenie młotkowe, nawet LOD1).
  - ASSET_REGISTRY jeszcze ze stanu 0.7.1.
- **Wstrzymane 2026-12-10** (decyzja użytkownika: najpierw postać wędkarza). Do zrobienia po wznowieniu:
  1. Przeliczenie eksportu do gry dla 0.8.0: z 103 geometrii poza 12 przedstawicielami zrobione 34, zostało 69 (lista: [lure_rebake_0.8_todo.txt](lure_rebake_0.8_todo.txt); `lure_popper_80` i `lure_ripper_10` przerwane w trakcie, liczyć od nowa). Wznowienie z `tools/equipment_factory`, po 2 naraz przez kolejkę:
     `xargs -P 2 -I{} bash cad/lure_game.sh {} < ../../docs/FishingEquipmentFactory/lure_rebake_0.8_todo.txt`
     Potem kontrola budżetów trójkątów całego katalogu i aktualizacja ASSET_REGISTRY.
  2. Cztery modele poza tolerancją kontroli LOD (kolor ≤ 4 %, obrys ≤ 8 %; `python -I cad/lure_lodcheck.py OUTDIR ID… --sheet-sizes 160,80,40`):
     - spinnerbait_14: LOD2 przy 80 px kolor 5,0 % / obrys 8,1 % (na granicy);
     - spoon_narrow_14: LOD2 kolor 4,8–5,6 % (odblaski, na oko bez różnicy);
     - spinner_long_3 (willow): LOD3 kolor 9,5–11 %, mosiężny korpus wychodzi jaśniejszy;
     - spoon_jig_40 (pilker): nawet LOD1 kolor 4,9 / 6,5 / 8,8 %, tłoczenie młotkowe daje odblaski mniejsze od piksela; potrzebny inny sposób (np. relief tylko w mapie normalnych z filtrowaniem mipów).
  3. Potem kolejne partie przynęt.
- **0.7.1** (budżety LOD i kontrola z odległości gry): wszystkie 92 geometrie mieszczą się w budżetach trójkątów na każdym poziomie (w 0.7.0 52 poziomy były ponad). Ripper i inne gumy przechodzą kontrolę na LOD3. Blachy nadal tylko na LOD1 (przyczyna nieustalona). Spódniczki, hak główki offsetowej i paletka tail-spinnera na LOD2–3 nie przechodzą kontroli. VISUAL_QA v0.7.1, [renders/lure_v0.7.1_lodcheck.jpg](renders/lure_v0.7.1_lodcheck.jpg).

- **0.7.0**: 20 serii (`specs/series/*.json`, `cad/lure_series.py`) z 3–4 rozmiarami i 6–10 kolorystykami, 92 geometrie (74 rozmiary + 18 gum na główce offsetowej). Nowe rodziny: tail-spinner, bladebait, spinnerbait, craw, frog, główka offsetowa, guma na główce offsetowej. Żaba przerobiona po uwadze użytkownika. Rendery: [renders/lure_v0.7_overview.jpg](renders/lure_v0.7_overview.jpg) i arkusze `renders/lure_v0.7_<seria>_catalog.jpg`. Kontrola budżetów: 52 poziomy LOD2/LOD3 ponad budżetem (VISUAL_QA v0.7), poprawione w 0.7.1.

### Wcześniej (0.6.0)

Użytkownik ocenił 0.1.0 i 0.2.0 i kazał poprawiać według list v0.2–v0.5 z VISUAL_QA.md. Lista v0.6 (punkty 1–2) jest zrobiona, maska holo czeka na Unity. Dodano pierwsze nowe rodziny (crank, jerk, vib, pencil, shad, twister, worm, stick na zestawie Texas); warianty serii i Unity są celowo poza tym krokiem.

Zrobione:
- **Generator** `tools/equipment_factory/cad/lure_*.py` + `efactory/lure_blender.py`, `lure_mat.py`, `lure_game.py`. Opis, konwencje i tabele rozmiarów: [LURE_GENERATOR_SPEC.md](LURE_GENERATOR_SPEC.md). Spec JSON daje deterministycznie GLB (drzewo pivotów, przeguby, punkty `pt_*`) i manifest (trójkąty, punkty, kości, kontrola masy).
- **Benchmarki**: minnow 90 (okoń), wahadłówka classic 18 g (okoń i holo), obrotówka round nr 3, ripper 10 cm na główce 15 g, swimbait łamany 160, popper 60, przypon stalowy 20 cm 12 kg i arkusz kontrolny osprzętu.
- **v0.2**: swimbait z przegubami kula–gniazdo, pokrywa skrzelowa, kołnierze oczek, linia podziału formy, łuski folii, goła fazka wahadłówki, agrafka z krętlikiem; eksport do gry (wypalone tekstury, hero + LOD1–3, skóra ogonów, kontrola po odczycie).
- **v0.3**:
  - kieszeń steru w woblerach i kieszeń ogniwa w nosie segmentu swimbaita;
  - wahadłówka z naklejką holo;
  - krętlik łożyskowy z kółkami zgrzewanymi i przypon stalowy z tulejkami i agrafką;
  - normal mapy LOD-ów wypalane high→low, decymacja trafiająca w budżet, kółka z jednym zwojem na LOD3: LOD3 mieści się w budżecie z dokładnością do 3 % (poza wahadłówką +10 % i ripperem +34 %).
- **v0.4**:
  - naklejka holo wycięta po obrysie blachy, tęcza mocniejsza przy skośnym widoku;
  - blacha wahadłówki, paletka obrotówki i główka jigowa na LOD2–3 budowane od nowa w niskiej rozdzielczości (obrys zachowany, bez decymacji) i wypiekane na własnej siatce;
  - ripper LOD3 902 / 900 trójkątów (budżet podniesiony do 900);
  - opcja renderu `--floor` dla luster.
- **v0.5**:
  - guma rippera i ogon swimbaita na LOD2–3 budowane od nowa (żebra w mapie normalnych z mastera, skóra zachowana);
  - korpus, koraliki i strzemiączko obrotówki na LOD2–3 z buildu o mniejszej gęstości;
  - wszystkie LOD-y mieszczą się w budżecie z dokładnością do 1,3 % (budżety LOD3 obrotówki 1400 i wahadłówek 1000 podniesione do osprzętu).
- **v0.6**:
  - render gięcia gum kośćmi na każdym LOD-zie (`--bend`): wagi działają na każdym poziomie;
  - kontrola „z odległości gry” (`--sizes`, `--frame`, `cad/lure_lodcheck.py`): błąd koloru i obrysu każdego LOD-u względem hero przy 320 / 160 / 80 / 40 px i zmierzone progi przełączania;
  - nowe rodziny: woblery crank 70, jerk 100, vib 70, pencil 90, shad 80; gumy twister 60 i worm 80 na główce; stick 100 na zestawie Texas (ołów przelotowy, hak offsetowy EWG `offset_hook`, ogon `curl_tail`);
  - kolory gum w specu liniowe; poprawka grubości `blank()`.
- **Rendery**:
  - v0.6: [renders/lure_v0.6_bend.jpg](renders/lure_v0.6_bend.jpg), [renders/lure_v0.6_lodcheck.jpg](renders/lure_v0.6_lodcheck.jpg), [renders/lure_v0.6_families.jpg](renders/lure_v0.6_families.jpg);
  - v0.5: [renders/lure_v0.5_lod.jpg](renders/lure_v0.5_lod.jpg);
  - v0.4: [renders/lure_v0.4_holo.jpg](renders/lure_v0.4_holo.jpg), [renders/lure_v0.4_lod.jpg](renders/lure_v0.4_lod.jpg);
  - v0.3: [renders/lure_v0.3_pockets.jpg](renders/lure_v0.3_pockets.jpg), [renders/lure_v0.3_hardware.jpg](renders/lure_v0.3_hardware.jpg), [renders/lure_v0.3_lod.jpg](renders/lure_v0.3_lod.jpg);
  - wcześniejsze: `renders/lure_v0.1_*.jpg`, `renders/lure_v0.2_*.jpg`;
  - pełne PNG: `X:\Gra\equipment-factory-builds\lures\renders\`, GLB do gry: `X:\Gra\equipment-factory-builds\lures\game\`.

Uczciwa ocena (szczegóły w VISUAL_QA.md):
- kieszeń steru i krętlik łożyskowy wyglądają dobrze;
- naklejka holo w renderze mastera jest teraz wyraźna także w 3/4; po wypieczeniu do gry traci tęczę (zależy od kąta patrzenia, wypiek utrwala jeden kąt);
- paletka obrotówki na LOD2–3 trzyma obrys i gładkie odbicie, główka rippera na LOD3 jest okrągła;
- guma rippera na LOD2 wygląda jak master (żebra z mapy normalnych), na LOD3 ma 8 równych boków zamiast brył;
- budżety LOD3 obrotówki i wahadłówek zostały podniesione, nie zmieszczone: osprzęt to większość trójkątów;
- woblery: LOD3 mieści się w tolerancji (kolor 4 %, obrys 8 %) nawet przy 320 px; gumy kończą na LOD2 (LOD3 kanciasty); blachy tylko LOD1, bo tekstury LOD2–3 (256/128 px) rozmywają paski i odblask;
- stick po wygięciu ma na hero i LOD1 ciemne smugi z decymacji.

Nie zrobione:
- rodziny craw, frog, tail-spinner, spinnerbait, cykada, główka offsetowa jako osobny produkt;
- warianty serii i Unity (dopiero po akceptacji benchmarku);
- propozycje v0.7 w VISUAL_QA.md.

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

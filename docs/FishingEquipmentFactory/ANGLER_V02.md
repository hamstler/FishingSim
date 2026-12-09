# Project Precision: wędkarz V0.2, ubranie

Stan na 2026-12-09, **czeka na akceptację użytkownika**. Ciało V0.1 (zaakceptowane) ubrane w koszulę flanelową, kamizelkę z kieszeniami, spodnie, buty i kapelusz, z włosami, brwiami, rzęsami, oczami i teksturą skóry. W grze jeszcze go nie ma (to V0.3).

## Jak powstaje

```
python -I tools/angler_factory/outfit.py tools/angler_factory/specs/angler_v02.json X:/Gra/angler-factory-builds/v02 --size 2048
python -I tools/angler_factory/cloth_qa.py X:/Gra/angler-factory-builds/v02/angler_v02.glb --frames 12
python -I tools/angler_factory/qa.py X:/Gra/angler-factory-builds/v02/angler_v02.glb --fit-pelvis --reference mh_male_worker --out .../qa
python -I tools/assets/rig_qa.py X:/Gra/angler-factory-builds/v02/angler_v02.glb --out .../rig_qa --no-render
bash /x/Gra/heavy-queue/run.sh "..." python -I tools/angler_factory/render.py .../angler_v02.glb .../render --compare assets/models/anglers/spinning_retrieve.glb --title angler_v02 --textured
```

Generator działa w czystym numpy i scipy, bez Blendera.

- **Źródła**: zasoby systemowe MakeHumana (`makehuman_system_assets_cc0.zip`, **CC0**) w `X:\Gra\angler-factory-src`.
  - ubrania `male_casualsuit03` (koszula, spodnie), `male_casualsuit05` (kurtka, z której jest kamizelka), `shoes03`, `fedora01`;
  - włosy `short02`, brwi `eyebrow002`, rzęsy `eyelashes01`, oczy `low-poly` (brązowe);
  - skóra `middleage_lightskinned_male`.
  Pliki `.mhclo` czyta własny kod (`clothes.py`). Kodu MPFB (GPL) ani jego plików konfiguracyjnych nie używam.
- **Spec** `specs/angler_v02.json`: każda decyzja ma status (W) własny wybór albo (S) ze źródła. Kolory i wzory to wybory projektowe, nie odwzorowanie konkretnych produktów.

| element | źródło | co zrobione (W) | trójkąty |
|---|---|---|---|
| koszula | casualsuit03, część 0 | flanela w kratę granat/rdza/brąz/krem, raport 8,4 cm (kolory jak w obecnym rękawie gracza); wątek biegnie wokół tułowia i wzdłuż rękawów; normal i AO z MakeHumana | 2364 |
| spodnie | casualsuit03, część 1 | oliwkowa bawełna robocza (skośny splot 1,2 mm, lekkie przetarcia), krój i szwy dżinsów | 1496 |
| kamizelka | casualsuit05, część 1 | korpus kurtki z kieszeniami piersiowymi, bez kołnierza i koszulki; rękawy odcięte w barku; płótno w kolorze tan | 1556 |
| buty | shoes03 | detal z obrazka CC0, barwa natłuszczonej brązowej skóry | 3840 |
| kapelusz | fedora01 | kształt fedory, wyblakła oliwka, płótno | 1244 |
| włosy / brwi / rzęsy / oczy | short02 / eyebrow002 / eyelashes01 / low-poly | obrazki CC0 bez zmian, alfa-maska | 2682 / 192 / 368 / 172 |
| ciało | V0.1 | twarz, szyja i dłonie widoczne; skóra pod ubraniem usunięta | 14 212 |

Razem **28 126 trójkątów**. `angler_v02.glb` z teksturami 2048: 26,7 MB (z teksturami 1024 było 14,4 MB).

## Jak ubranie trzyma się ciała

1. **Dopasowanie MHCLO**: każdy wierzchołek ubrania leży na trójkącie ciała (wagi barycentryczne i przesunięcie, skalowane w osiach jak ciało).
2. **Warstwy po kolei** (spodnie, koszula, kamizelka, kapelusz). Każda warstwa w pozie modelowanej jest odsuwana od wszystkiego pod spodem na co najmniej 3 mm. Potem przejmuje wagi skinningu powierzchni tuż pod sobą (najbliższy trójkąt, wagi barycentryczne). Dzięki temu dwie warstwy w jednym miejscu ruszają się razem.
3. **Przemapowanie kości** (W):
   - mankiety idą za przedramieniem, a nie za dłonią;
   - kołnierz idzie za szyją i górną klatką, a nie za głową;
   - pachy kamizelki w połowie za obojczykiem, dół kamizelki za miednicą;
   - wagi spodni wygładzone po ich własnej powierzchni (10 przebiegów).
4. **Nowa pacha kamizelki**: cięcie po wagach skóry (ramię i niżej > 0,2). Brzeg cięcia ma wygładzone schodki. Jego obrzeże stoi 8 mm od koszuli, zanikając na 4 cm, bo rękaw rusza się pod nim.
5. **Ukrywanie tego, czego nie widać**, jak `delete_verts` w MakeHumanie:
   - powierzchnia pod warstwą wierzchnią dalej niż 3 cm od jej brzegu znika (skóra pod koszulą 1,5 cm);
   - reszta pod spodem (przy mankietach, kołnierzach, nogawkach) dostaje wagi warstwy nad sobą;
   - skóra w pasie 2,5 cm od kołnierza, mankietów i ronda nie znika nigdy. Usuwanie tuż przy brzegu otwierało dziury, przez które widać wnętrze (kark, skronie, mankiety). Dotyczy to też listy `delete_verts` MakeHumana, zrobionej dla całego stroju casualsuit03, którego kołnierz sięga wyżej niż ta koszula (120 wierzchołków przywróconych);
   - nogawka w bucie nie jest usuwana: odsłaniała dziury na kostkach w ruchu. Zamiast tego dostaje wagi buta i jest wsunięta co najmniej 4 mm pod cholewkę.
6. **Włosy pod kapeluszem**: kosmyki, które w pozie modelowej wystawały przez kapelusz, są cofnięte ku skórze głowy, aż leżą 5 mm pod nim (457 wierzchołków, maks. 22,8 mm). Kosmyki pod rondem zostają.

## QA przenikania tkanin (`cloth_qa.py`, 23 animacje × 12 klatek = 276)

Próg (W) z planu: nic nie wychodzi przez warstwę nad sobą o więcej niż 1 mm.

- **W ruchu**: dla każdego zakrytego wierzchołka jego punkt na warstwie wierzchniej (trójkąt + wagi barycentryczne z pozy modelowej) jest śledzony w każdej klatce. Liczy się odległość po stronie zewnętrznej tej warstwy.
- **W pozie modelowej**: każdy wierzchołek w zasięgu warstwy wierzchniej, z wyjątkiem 1,5 cm przy jej brzegach. Odcinek od miejsca, z którego „rośnie” (najbliższy punkt skóry głowy dla włosów, najbliższa kość dla skóry i tkanin), do wierzchołka nie może przeciąć warstwy wierzchniej wcześniej niż 1 mm przed nim.

**Wynik: FAIL w jednej parze z 11.** Skóra pod koszulą wychodzi przez nią w 49 z 276 klatek, najwięcej o **8,1 mm**. Pozostałe 10 par: 0 klatek z przebiciem. W pozie modelowej: 0 przebić.

| warstwa wewn. > zewn. | zakryte wierzchołki w teście | klatki z przebiciem | najgorzej |
|---|---|---|---|
| skóra > koszula | 104 | **49 / 276** | **8,1 mm** |
| skóra > kamizelka | 14 | 0 / 276 | 0 mm |
| skóra > spodnie / buty | 0 (usunięte pod ubraniem) | 0 / 276 | 0 mm |
| skóra > kapelusz | 110 | 0 / 276 | 0 mm |
| spodnie > koszula | 0 (usunięte) | 0 / 276 | 0 mm |
| spodnie > kamizelka | 56 | 0 / 276 | 0 mm |
| koszula > kamizelka | 17 | 0 / 276 | 0 mm |
| spodnie > buty | 3 | 0 / 276 | 0 mm |
| buty > spodnie | 0 (usunięte) | 0 / 276 | 0 mm |
| włosy > kapelusz | 448 | 0 / 276 | 0 mm |

**Gdzie skóra przechodzi przez koszulę:** dwa miejsca 2–3 cm pod dekoltem, nad obojczykami (prawy do 8,1 mm, lewy do 2,9 mm), w siedmiu animacjach:

| animacja | najgorzej | wierzchołki |
|---|---|---|
| Farm_Harvest | 8,1 mm | 2 |
| Fixing_Kneeling | 7,9 mm | 3 |
| Idle_Rail_Call | 7,5 mm | 2 |
| Idle_Lantern_Loop | 7,3 mm | 2 |
| Idle_FoldArms_Loop | 4,0 mm | 1 |
| TreeChopping_Loop | 2,4 mm | 1 |
| Farm_PlantSeed | 1,8 mm | 1 |

W skłonach to miejsce jest zwrócone do ziemi. W Idle_Lantern i Idle_Rail_Call (uniesione ramię) może być widoczne z przodu. Próby naprawy:

- usunięcie tej skóry zamyka test, ale otwiera dziury przy kołnierzu i mankietach;
- wagi z punktu na koszuli zamiast z trzech najbliższych wierzchołków: gorzej (77 klatek, 9,3 mm);
- wciśnięcie skóry o 16 mm pod koszulę: gorzej (10,9 mm).

Zostawiam to jako znany błąd. Poprawka przyjdzie razem z korektami skinningu (blend shapes) w V0.4.

**Uczciwie o reszcie wyników:**

- Wcześniejsze buildy tego etapu: kamizelka na koszuli do 26 mm w głębokim skłonie (Fixing_Kneeling, Crouch), bo luźne poły fałdują się w skinningu liniowym. Dziś 0. Pod pełnymi polami kamizelki nie ma już koszuli ani skóry, więc to fałdowanie nie ma czego odsłonić. Fałdy dalej istnieją, a poprawią je korekty w V0.4.
- Te zera wynikają w dużej części z usunięcia powierzchni, której nie widać. Test sprawdza to, co zostało (kolumna „zakryte wierzchołki”).
- Wierzchołki tuż przy brzegu warstwy wierzchniej (skóra na krawędzi mankietu) nie są liczone jako zakryte. Obrzeża oceniam wzrokowo, na renderach.

**Widoczne na renderach, do decyzji:**

- pod rondem kapelusza, nad brwiami, widać ciemny pas: wnętrze kapelusza w szczelinie między nim a czołem;
- na skroni, przy linii włosów, jasne kreski: końcówki kosmyków włosów;
- wnętrze mankietów jest bardzo ciemne;
- kark w cieniu włosów wpada w czerwień (skóra z rozpraszaniem podpowierzchniowym w cieniu).

## QA deformacji (`qa.py`, porównanie z mieszkańcem `mh_male_worker`)

`pelvis_scale` dopasowane tak, żeby podeszwy butów w Idle_Loop stały na ziemi: **1,0677** (z pozycji stawów 1,0284, buty dodają podeszwę).

| | wędkarz V0.2 | mieszkaniec |
|---|---|---|
| rozciągnięte trójkąty, Idle_Loop | 0,46 % | 0,43 % |
| Walk_Loop | 0,60 % | 0,52 % |
| Sitting_Idle_Loop | 0,64 % | 0,73 % |
| Crouch_Idle_Loop | 1,79 % | 1,45 % |
| Fixing_Kneeling | **2,93 %** | 1,95 % |
| Farm_Harvest | **2,12 %** | 1,17 % |
| podeszwy w stojących animacjach | −6,1 … +18,3 mm | −9,2 … +20,4 mm |
| wierzchołki odrzucone > 0,6 m | 0 | 0 |

**Progi własne (W), co nie przeszło:**

- rozciągnięcia ≤ 0,5 % albo nie więcej niż odniesienie: 17 z 23 animacji ponad odniesieniem. Najwięcej w skłonach i przysiadach. Rozciąga się głównie szew w kroku spodni i biodra w siadzie i przysiadzie. V0.1 (samo ciało) było poniżej odniesienia w 22 animacjach.
- podeszwy w stojących −5…+20 mm: TreeChopping −6,1 mm i Yes −6,0 mm (odniesienie −9,2 i −5,2: tu też nie przechodzi).
- podeszwy ±15 mm od odniesienia: Fixing_Kneeling (−64,8 vs −44,3 mm) i Farm_PlantSeed (−50,9 vs −29,8 mm). To klęczenie: kolano i podeszwa buta schodzą pod ziemię. To samo `pelvis_scale` co w staniu. Dopasowanie miednicy w grze wejdzie w V0.3.

`rig_qa.py` (istniejące narzędzie):

- mesh, rig, animation, collision i grip: **ok**.
- **weights FAIL**: rozdarte trójkąty spodni 5,9 % w siadzie i 8,0 % w przysiadzie, kamizelki 7,1 % w przysiadzie (limit 3 %). Koszula maks. 2,5 %, buty 0,7 %, ciało 0,2 %.
- **alignment FAIL**: najniższy punkt do −63 mm w Interact. To znany błąd narzędzia opisany w V0.1: skaluje miednicę w złej osi tych plików. `qa.py`, liczący w pionie, daje podeszwy w Idle_Loop −1,4…+1,3 mm.

## Rendery (Cycles, z teksturami, `render.py --textured`)

- `renders/angler_v0.2_outfit.jpg`: przód, bok, tył w pozie modelowej.
- `renders/angler_v0.2_poses_vs_villager.jpg`: 9 klatek animacji gry. Górny rząd wędkarz, dolny mieszkaniec.
- `renders/angler_v0.2_vs_meshy.jpg`: obok obecne ciało gracza (Meshy `anglers/spinning_retrieve`).

## Czego V0.2 jeszcze nie ma (uczciwie)

- **korekt skinningu** (blend shapes) na skłony i przysiad: poły kamizelki i krok spodni (V0.4);
- symulacji tkaniny: ubranie jest skinowane, nie ma fizyki;
- LOD, dopasowania miednicy w Unity, wpięcia do gry (V0.3);
- zębów i jamy ust (siatka bazowa MakeHumana ma usta otwarte do środka);
- własnej kamizelki wędkarskiej z większą liczbą kieszeni: to korpus kurtki MakeHumana z dwiema kieszeniami piersiowymi.

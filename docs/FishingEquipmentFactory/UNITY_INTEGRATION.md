# Integracja z Unity

Status: **eksport gotowy, nic jeszcze nie jest podpięte w grze.** Ten plik opisuje standard punktów montażowych i plan podpięcia.

## Standard punktów montażowych

| Kołowrotek | Znaczenie | Wędka | Znaczenie |
|---|---|---|---|
| ReelRoot | korzeń | RodRoot | koniec dolnika |
| ReelFoot | środek górnej powierzchni stopki: łączy się z `ReelMount` wędki | ReelMount | środek uchwytu kołowrotka |
| HandlePivot | oś korbki (X) | GripPoint | dłoń na rękojeści |
| KnobPivot | oś gałki (X) | RodTip | oczko szczytówki |
| RotorPivot | oś wirnika (Y) | LineGuidePoint<i> | środki wkładów przelotek |
| SpoolPivot | oś i posuw szpuli (Y) | RodBendReference | 10 stawów gięcia |
| BailPivot | zawias kabłąka (X, dziecko RotorPivot) | | |
| DragPivot | oś pokrętła hamulca (Y) | | |
| LineExitPoint | dno rowka rolki (dziecko BailPivot) | | |

Siatka każdej ruchomej części leży w układzie swojego pivotu. Obrót pivotu o jedną oś lokalną daje ruch, bez dodatkowych przesunięć.

## Co daje eksport (`build.py --export`)

- `<id>.glb`: LOD hero, drzewo jak w tabeli (węzły Empty to pivoty), materiały ze stałymi współczynnikami.
- `<id>.json`: `mounts` (każdy pivot: `blender_mm`, `gltf_m`, `parent`), `axes_blender`, `gear_ratio`, `oscillation_stroke_mm`, `bail_open_deg`, `parts` (trójkąty), `frame`.

Przykład benchmarku (Blender, mm): HandlePivot (0, −24, −15), KnobPivot względem korbki (−26,6, 29,7, 40,9), BailPivot (0, 31, 0), ReelFoot (0, −15, 74,8), LineExitPoint w układzie kabłąka (−30,0, 2,1, 6,7).

## Jak gra wczytuje dziś kołowrotki Meshy

Źródło: `unity/Assets/Scripts/Game/Fishing.cs`, od ok. linii 680.
- `ModelLibrary.Spawn(reelId)` i plik JSON obok (`ReelFrame`: `hub`, `rotor`, `bail_pivot`, `bail_axis`, `body`, `arm`, `knob_out`) w ramie riga z Godota. `M()` odbija x.
- `AssembleReel` szuka części **Rotor**, **Crank** i **Bail** i wkłada każdą do nowego pivotu w punkcie z JSON-a. Siatki Meshy są zapisane w układach swoich pivotów, tak jak nasze.
- `DressSpool` wycina nawój z korpusu (`SpoolShells`), `ReelSizes` przerabia kształt dla rozmiaru, `ReelMount.Foot` szuka stopki z geometrii, a `KnobCentre` szuka gałki z wierzchołków.

## Plan podpięcia (kolejny etap)

1. **Osobna ścieżka „fabryczna”:** zamiast wciskać nasz model w ścieżkę Meshy, `ModelLibrary` rozpozna metadane fabryki (`generator` w JSON-ie). `Fishing` użyje wtedy gotowych pivotów z GLB:
   - `RotorPivot` i `HandlePivot` jako `_rotor` i `_crank`;
   - `BailPivot` z osią X jako `_bail`;
   - `SpoolPivot` jako `_spoolMover`;
   - `Line` jako nawój, skalowany zamiast wycinanego z korpusu;
   - `LineExitPoint` jako `_lineExit`;
   - `KnobPivot` jako `GripLeft`;
   - `ReelFoot` zamiast `ReelMount.Foot`.
2. **Rama:** stopka fabryczna leży na +Y glTF, oś szpuli na −Z glTF. Rig gry trzyma kołowrotek pod wędką z osią szpuli wzdłuż blanku. Obrót między ramami zostanie policzony z `ReelFoot`, `RotorPivot` i osi i sprawdzony zrzutem `ReelMount.Fit` w grze, nie założony.
3. **Rozmiary:** zamiast `ReelSizes` (przekształcanie jednej siatki) fabryka zbuduje każdy rozmiar z własnego specu. `ReelSizes` zostaje dla modeli Meshy.
4. **Weryfikacja:** smoke gry z kołowrotkiem fabrycznym. Zrzuty z pierwszej osoby (zwijanie, otwarty kabłąk, praca hamulca) i log `REEL knob` (gałka zgodna z dłonią). Wszystko przez kolejkę ciężkich zadań.

## V0.2: LineWindingMesh (dynamiczny nawój)

`unity/Assets/Scripts/Game/LineWindingMesh.cs` (namespace `FishingSim.Game`):
- MonoBehaviour, który buduje siatkę nawoju z parametrów szpuli: CoreRadius, WindingTaper, MaxWindingRadius, StartAlong/EndAlong (w metrach), oś (domyślnie lokalne −Z: +Y generatora po glTF i glTFast).
- `Fill` (0..1) / `SetFill`. Przy 0 renderer jest wyłączony i widać goły rdzeń.
- Promień rośnie według prawa objętości z `Core.Physics.SpoolCapacity`. Topologia powstaje raz, a zmiana wypełnienia przepisuje tylko pozycje wierzchołków.
- `CapacityMetres(d)` liczy pojemność (k 0,85).
- Wartości dla RAIDEN 3000 są w `parts.json` → `_winding` (mm).

Stan: skompilowany z UnityEngine.CoreModule (6000.6.10f1, netstandard2.1) bez błędów. **Nie podpięty** do `Fishing.cs` (`DressSpool` wycina dziś nawój z modeli Meshy i skaluje go `SpoolShells`) i nie sprawdzony w grze. Podpięcie nastąpi po akceptacji geometrii.

## V0.4: strona korbki

- Ramka generatora jest prawoskrętna (+Y do przodu, +Z w stronę stopki), więc −X, gdzie stoi korbka, to lewa strona wędkarza. Ramka modelu kołowrotka w grze (+Y do szczytówki, +Z do siedziska) leży w lewoskrętnym układzie Unity: ta sama strona to tam +X w liczbach, więc przejście musi zamienić znak X bez odbicia lustrzanego.
- V0.3 dawał części skalę (1, 1, −1) po obrocie `LookRotation(up, forward)`: to odbicie, korbka lądowała po prawej (widać w ujęciu `factory_eye_noon` V0.3). V0.4: skala (−1, 1, −1) = obrót o 180° wokół Y. Punkt stopki z `_points.ReelFoot` dostaje to samo (x → −x).
- Smoke wypisuje `SMOKE FACTORY crank knob LEFT/RIGHT of the reel` (rzut środka gałki na prawą stronę kamery gracza).

## V0.5: kołowrotek z fabryki jako przedmiot w grze

- Model: `assets/models/factory/reel_spin_3000.glb` + `.json` (z `cad/game_reel.py`). CI kopiuje go do `StreamingAssets/Models/factory/` jak inne modele (`tools/unity/convert_glb.py` przenosi też `.json`). Lokalnie skopiowany ręcznie.
- Pozycja sklepu: `StreamingAssets/data/tackle/reels/r_kaminari_raiden_3000.json`, `Model` = `factory/reel_spin_3000`, `ModelScale` 1 (model ma rzeczywisty rozmiar w mm, nie jest skalowaną kopią innego rozmiaru; `ReelSizes` go nie zmienia).
- `FactoryReel.Assemble` (wołane z `Fishing` zamiast `AssembleReel`/`DressSpool` Meshy):
  - węzeł modelu przesunięty tak, że punkt stopki `foot` leży na `ReelMount.FootDatum`; `_mountFoot` = ±połowa `foot_length` (26 mm);
  - `Rotor` obraca się wokół lokalnej osi Y (przełożenie 5,2 w `SetCrank`), `Bail` jest jego dzieckiem i obraca się wokół `bail_open_sign × M(bail_axis)` (= +X Unity), `Crank` wokół lokalnej X przez `HandlePivot`;
  - `SpoolMove` w początku układu (oś rotora): szpula + `SpoolLine` (walec `Fishing.WoundLine` o promieniu `max_radius` od `start` do `end`, kurczony przez `Fishing` z wypełnieniem); skok `oscillation_stroke/2`; pas nawoju `_spoolBand` = start..end;
  - `LineExit` na górze nawoju w miejscu rolki; lewa dłoń: `KnobCentre(_crank)`.
- `M(a) = (−a0, a1, a2)`: ta sama zamiana co w json kołowrotków Meshy. Kierunek otwierania kabłąka: obrót w ramce prawoskrętnej `Rot(a, θ)` po odbiciu x to `Rot(Sa, −θ)`, stąd znak z `bail_open_sign`.
- LOD: L1 (cięciwa 0,2 mm) zajmuje kadr z oka wędkarza: piksel na odległości 0,46 m to ok. 0,5 mm, więc błąd jest poniżej piksela. L0 tylko z bliska (sklep), L2 na podpórce w oddali.
- Smoke: `FISHSIM_SMOKE_FACTORY_ITEM=r_kaminari_raiden_3000` (z `FISHSIM_SMOKE_HANDS=1`). Log: `SMOKE FACTORY LODs: 246126, 69788, 30932 triangles, scale 1,000`, `reel bounds … size (0.09, 0.12, 0.11)`, `crank knob LEFT`, `reel pose … stroke 7,5 mm`.

## V0.3: podgląd kołowrotka z fabryki w grze

- `FactoryReelPreview.cs`: zmienna `FISHSIM_FACTORY_REEL=<folder parts>` wczytuje GLB części V0.3 przez glTFast. Każda część trafia na swój pivot z `parts.json`, a całość jest kładziona pod siedzisko wędki (`ReelMount.FootDatum`). Podgląd ukrywa model Meshy i dodaje `LineWindingMesh` z parametrami `_winding`.
  - Ścieżka tylko do testów (smoke). Gra bez tej zmiennej działa jak dotąd.
- `LineWindingMesh.SetLine(LineData, metres)` i `SetMetres`: promień nawoju z objętości żyłki o danej średnicy, ograniczony do `MaxWindingRadius` (nigdy ponad wargi). Przy 0 m renderer jest wyłączony.
  - Zmiana długości przepisuje tylko pozycje wierzchołków, topologia zostaje.
  - Obrót osi (`FromToRotation(up, Axis)`) liczony jest w `Rebuild`, bo `Awake` biegł przed ustawieniem osi.
- Shader FS/Tackle, tryb 10 (nawinięta żyłka): `_Braid` 0 = mono, 1 = plecionka, 2 = fluorocarbon (twardszy połysk, mocniejszy lakier, inne pasmo anizotropii). `Fishing.SpoolMaterial` przekazuje rodzaj żyłki z `LineData.Kind`.
- Smoke: `FISHSIM_SMOKE=1 FISHSIM_SMOKE_HANDS=1 FISHSIM_FACTORY_REEL=...`. Log potwierdza 15 części i żyłkę g_zylka_016 303 m z 404 m (wypełnienie 0,75). Ujęcia z oka wędkarza: `factory_eye_*`, `factory_eye_wide_*`, w południe i o złotej godzinie.
## Wędki: rod_spin_270_bench V0.1 (niepodpięta)

Co daje eksport (`cad/rod_build.py`): `OUT/<id>.glb` w ramie RodRig (metry; blank wzdłuż +Y, kołowrotek i przelotki po −Z; glTF = rama Godota, bez obrotu) oraz `OUT/<id>.json`.
- Węzły: `Handle` (rękojeść, uchwyt, zaślepka w ramie wędki), `Seg0..Seg9` z translacją na stawie (y = 0,25 + i·L_sekcji). Siatki w układzie sekcji, nazwane `<węzeł>_<materiał>`. Puste węzły `RodRoot`, `ReelMount`, `GripPoint`, `RearGripPoint` (od 0.5.2), `RodBendReference` oraz `LineGuidePoint0..7` i `RodTip` pod swoimi sekcjami.
- JSON: `mounts_m`, `joints_m`, `section_length_m_for_game` (0,212 dla 2,7 m), tabela przelotek, przebieg żyłki, dopasowanie stopki kołowrotka.

Jak gra wczytuje dziś wędki Meshy (`Fishing.cs` RodRig, `TackleLook.cs`): części `Handle` i `Seg0..Seg9` robione na sekcję 0,3 m. `TackleLook.FitLength` rozciąga je do `SectionLength` = (L − 0,58)/10, a `DressRod` dobudowuje przelotki.

Plan podpięcia (po akceptacji wyglądu):
1. Rozpoznać model fabryczny po `generator` w JSON-ie. Wtedy **k = 1** (sekcje mają już prawdziwą długość, `FitLength` ich nie rozciąga) i **bez `DressRod`** (przelotki są w modelu).
2. `LineGuidePoint0..7` i `RodTip` jako punkty linii zamiast markerów `LineGuide<i>` budowanej wędki.
3. `ReelMount` jako miejsce stopki kołowrotka (dziś `SeatCentre`). Złożenie z kołowrotkiem fabrycznym V0.2 sprawdzić zrzutem w grze.
4. Chwyt (od 0.5.2, `cad/rod_grip.py`):
   - `GripPoint` to środek prawej dłoni na osi przy nóżce kołowrotka, (0, 0,1, 0). We wszystkich 198 wędkach katalogu leży w tym samym miejscu, bo rama RodRig jest wspólna (siedzisko 22–144 mm).
   - `RearGripPoint` to lewa dłoń przy końcu najdalszego chwytu.
   - JSON `grip`: `style`, `diameter_mm_at_grip`, `diameter_mm_rear`, `trigger`, `seat_type`, `two_handed` i inne. Ten sam słownik jest w `extras.grip` węzła `GripPoint` i korzenia GLB.
   - Dłoń obejmuje korpus uchwytu (20,5 mm) razem ze stopką kołowrotka po −Z. Stopka nie jest wliczona w średnicę.
5. glTFast odbija x: wędka jest symetryczna w x, więc bez wpływu.

## Wędki V0.5: tekstury (niepodpięte, nic w Unity nie zmienione)

- GLB odwołują się do tekstur przez względne URI (`../textures/<rodzaj>_base|orm|nrm.png`), więc katalog `textures/` musi trafić do Unity razem z modelami w tym samym układzie folderów (glTFast wczytuje zewnętrzne obrazy względem pliku). Tekstury nie są osadzane: 198 wędek × 4 poziomy dzieli 45 plików.
- Materiał glTF: baseColorTexture × baseColorFactor (kolor serii), metallicRoughnessTexture i occlusionTexture z jednego ORM, normalTexture (OpenGL, +Y w górę obrazka), sampler REPEAT z mipmapami. GLB mają własne TANGENT (konwencja glTF), więc glTFast nie musi ich liczyć.
- Do sprawdzenia przy podpięciu (P): czy glTFast w HDRP bierze nasze tangenty i czy normal mapa nie jest odwrócona (render kontrolny w grze z bocznym światłem na pierścieniach korka); import ORM jako tekstury liniowej (nie sRGB); kompresja BC7 (kolor) i BC5 (normal), wtedy wszystkie 15 rodzajów to ok. 66 MB pamięci GPU, a jedna wędka używa 5–8 z nich.
## Przynęty na haczyk (v0.2: podpięte w FloatRig, nieuruchomione w grze)

- **Pliki**: `assets/models/baits/<id przynęty w grze>.glb` + `.json`, kopiowane z wyjścia fabryki przez `cad/bait_install.py` (tabela `INSTALL`: jeden model na id). Istniejący krok CI (`tools/unity/convert_glb.py assets/models → StreamingAssets/Models`) przenosi je do Unity bez zmian w workflow; PNG zostają PNG (konwerter przerabia tylko WebP i zbyt duże obrazy).
- **Wczytanie** (`unity/Assets/Scripts/Game/FloatRig.cs`): `Dress(realSize, baitId)` jak dotąd buduje przynętę z MeshKit, a jeśli istnieje `Models/baits/<baitId>.glb`, zaczyna ładowanie przez `ModelLibrary.Start`. `Step` co klatkę sprawdza `ModelLibrary.Settled` i wtedy wiesza model pod haczykiem (`TakeModel`), ukrywa haczyk i przynętę z MeshKit. Brak modelu albo błąd wczytania: zostaje MeshKit.
- **Układ**: początek GLB = LineAttach (oczko), trzonek w dół −Y jak w haczyku z MeshKit. Obrót wokół Y liczony z węzła `PointTip` tak, by ostrze wypadło na +Z jak w starym haczyku, bez zakładania, jak importer odbija osie.
- **Skala**: model ma prawdziwe wymiary na własnym haczyku (`hook_length_mm` w JSON-ie). Gdy gracz ma haczyk innego rozmiaru, cały model skaluje się w stronę jego długości, ale najwyżej o ±25 %, żeby przynęta została blisko prawdziwej wielkości. Przy większej różnicy haczyk w wodzie ma zły numer (świadomy kompromis v0.2; docelowo: przynęta osobno od haczyka i dopasowanie do linii drutu).
- **Materiał**: glTF PBR z wypalonymi teksturami (kolor, normalne, ORM) przez glTFast; cienie wyłączone jak w reszcie zestawu.
- **Ruch i dopasowanie do drutu** (0.3.3, `Game/BaitMotion.cs`): `BaitMotion.Of(model)` kopiuje siatki przynęty (bez `*_Hook`) z UV „Motion” (uv2 = TEXCOORD_1). `Fit` przenosi część trzymaną na drut haczyka z ekwipunku po węzłach `LineAttach`/`BendBottom`/`PointTip` obu modeli, a wolne części sztywno za `BaitHeld`; modele z `HairExit` (kulki) zostają przy dopasowaniu do kolana. `Tick` kołysze wolne części w wodzie, z siłą `FloatRig.Liveliness` = `BaitWear.Appeal(świeżość)` (Fishing, metoda spławikowa). `Describe` podaje liczbę ruchomych siatek i odległość części trzymanej od haczyka przed/po.
- **Nie zrobione**: LOD1 (`<id>_lod1.glb` jest w wyjściu fabryki, nie instaluję go: przynęta w wodzie jest widoczna tylko z bliska); ruch przynęty na gruncie i na spinningu (tylko zestaw spławikowy ma model przynęty).
- **Sprawdzone**: kompilacja FloatRig.cs i ModelLibrary.cs kompilatorem Roslyn z referencjami do bibliotek Unity 6000.6.4f1 i glTFast (bez błędów w tych plikach). **Nie** sprawdzone: build Unity i gra uruchomiona z modelami (do zrobienia przez kolejkę ciężkich zadań).

## Haczyki gry (v0.3: podpięte w FloatRig i sklepie)

- **Pliki**: `assets/models/hooks/<id haczyka>.glb` + `.json` (`cad/hook_series.py --install`). Ten sam krok CI co przy przynętach przenosi je do `StreamingAssets/Models/hooks`. JSON jest w ASCII, bo konwerter czyta go kodowaniem systemu.
- **FloatRig**: `Dress(HookData, baitId)` ładuje `hooks/<id>` (`TakeHookModel`).
  - Model obraca się po `PointTip` jak model przynęty i ma prawdziwą wielkość pod skalą haczyka.
  - Węzły `*_Hook` w modelu przynęty są wtedy ukryte, a przynęta przesuwa się tak, by jej `BendBottom` wypadł na `BendBottom` haczyka.
  - Bez modelu haczyka zostaje haczyk z modelu przynęty, a bez obu modeli: MeshKit.
- **Sklep**:
  - `GameRoot.InventoryIcon` bierze miniaturę `hooks/<seria>` z atlasu, a gdy jej brak, zwykłą ikonę „hook”.
  - `TacklePreview` pokazuje obracany model `hooks/<id>`. Najmniejszy kadr kamery zmalał z 25 do 3 mm, bo haczyk ma wymiary w milimetrach.
- **Sprawdzone** (2026-12-09, build Unity 6000.6.4f1 i smoke `FISHSIM_SMOKE_ONLY=hooks`):
  - wszystkie 6 haczyków z testu wczytuje się z modeli, a haczyk z modelu przynęty jest ukryty;
  - w wodzie widać kształty i kolory (kamuflaż, niebieski offset, brąz);
  - sklep pokazuje miniatury serii i obracany model haczyka.
- **Nie sprawdzone**: kadr podglądu dla haczyka #24 (4,8 mm).
- **Zużycie widać na modelu** (hook_series 0.4.0, etap C):
  - GLB ma cel morfingu „open” (`extras.targetNames`), glTFast robi z niego blend shape na `SkinnedMeshRenderer`;
  - `FloatRig.OpenHook(model, bent)` ustawia wagę `bent / HookQuality.WornOut` × waga klatki blend shape'a (glTFast zostawia glTF-owe 1, a nie unity'owe 100: waga 100 wyrzucała drut stokrotnie dalej, co wyszło w pierwszym smoke'u); `FloatRig.Bent` przychodzi z `Fishing.ApplyTackle` i z `WearHook` (każde zużycie w holu), więc haczyk otwiera się na bieżąco;
  - `TacklePreview.HookBent`: sklep pokazuje własny haczyk gracza w jego stanie (cudzy, czyli nowy z półki, ma 0);
  - przynęta nie idzie za otwieraniem się łuku: dopasowanie do drutu (0.3.3) liczy się z węzłów haczyka w spoczynku, nie z rozgiętego blend shape'a;
  - smoke `hooks`: ten sam haczyk (`h_targ_okragly_10`) nowy, w połowie zużyty i zużyty do końca; test sprawdza, że waga blend shape to 0/50/100 %.
- **Poprawione po smoke'u** (2026-12-09):
  - pod wodą czerwie, kukurydza i rosówka były białe: Underwater.shader dodawał rozproszone światło wody jako stałą
    do bufora HDRP, który jest już przemnożony przez ekspozycję, więc tło nie jaśniało, a automatyczna ekspozycja
    rosła do granicy i przynęty oświetlone prawdziwym słońcem się przepalały. Teraz rozproszone światło jest
    w jednostkach fizycznych (`_UWLight`: HdLook.LuxPerUnit / pi w dzień, księżyc w nocy) razy
    GetCurrentExposureMultiplier(); dodatkowo pod wodą odbicia nieba na przedmiotach są stłumione do 5 %
    (WaterLook: Volume `UnderwaterLight`, IndirectLightingController), bo niebo widać spod wody tylko w oknie Snella.
    Skutek uboczny: woda z bliska jest jaśniejsza, a dno znika wcześniej niż przedtem;
  - „robak przy łuku" okazał się fałszywym alarmem: dendrobena (`worm`) jest z założenia zakładana za głowę
    (head_twice); rosówka (`rosowka`, nawleczona) na hak5 i aberdeen #8 kryje trzonek.

## Sklep: cała fabryka w grze (2026-12-13, gałąź `claude/factory-shop`)

- **Skąd modele.** `tools/unity/factory_gear.py --models` kopiuje do `StreamingAssets/Models/factory` (katalog w `.gitignore`, więc modele nie trafiają do historii git):
  - 198 wędek z `X:/Gra/equipment-factory-builds/rod_catalog` (sam model główny `<id>.glb` + json; wspólne obrazy do `Models/textures`);
  - kołowrotki z `family_stem13/game` (29, nóżka 1.3) i `family_b_stem13/game` (3× R097 Borealis Szron, przebudowane z nóżką 1.3).
  - (P) Para z klipów wędkarza (`rod_raiden_270`, `reel_r001_hokuto_szczyt_c2500s`) nie jest nadpisywana: klipy rozwiązano na tych plikach co do milimetra. Ich pozycje sklepu pokazują wersję, którą gra już ma.
- **Pozycje sklepu** (`--items`, pisze i `.tres`, i `.json`, bo `build_local.ps1` bez `-SkipConvert` przelicza json z `.tres`):
  - 81 dotychczasowych wędek `s_*` zachowuje swoje liczby (balans gry) i zmienia tylko `Model` na `factory/rod_<seria>_<cm>` (każde id ma swój odpowiednik w katalogu 1:1, więc wędki nie wymagają migracji);
  - 117 nowych wędek `s_*` z `game_rod_data` katalogu (D); cena i poziom (P): mediana trzech najbliższych dotychczasowych wędek tego samego rodzaju (log udźwigu + 0,8 log długości) × mnożnik marki;
  - kołowrotki `fr_<rid>`: nazwa z `kolowrotki_100.csv` (D, marki wymyślone), hamulec, przełożenie i pojemność z wiersza katalogu (D); `ReelSpeed` = cm żyłki na obrót / 24 (W: gra liczy obrót korbki jako `ReelSpeed` × 0,24 m); pojemność = metry żyłki 0,25 mm przeliczone z wiersza katalogu (lb → mm: 0,09·√lb) (W), a gdy wiersz jej nie podaje, pojemność kołowrotka o najbliższej średnicy szpuli (P); cena (W) z dopasowania log-liniowego cen wycofanych kołowrotków do log hamulca i log pojemności × marka, poziom z ceny tym samym sposobem.
- **Wycofane z Meshy** (decyzja użytkownika z 2026-12-09):
  - 87 kołowrotków (`r_*` oraz `mlynek1000`, `beben_sumowy`, `fjordline_freespool6000`) znika ze sklepu (`Profile.Reels`: tylko `fr_*` i `r_kaminari_raiden_3000`). Ich json zostaje, więc stare zapisy dalej się czytają.
  - `RetiredGear.Reels` (wygenerowany) mapuje każdy wycofany na najbliższy w hamulcu i pojemności `fr_*`. `Profile.Upgrade` → `MigrateRetired` przy każdym wczytaniu zamienia posiadane i założone.
  - Zestaw startowy: kołowrotek `fr_r070_ostoja_jesion_500` (35 zł, Lv1, hamulec 3 kg), wędka `s_jesion_240` jest już na modelu fabryki.
- **Co pokazuje gra** (`ShownGear` w FactoryReel.cs):
  - pozycja z modelem fabryki: jej własny model w dłoni, na podpórce i w podglądzie sklepu;
  - pozycja z modelem Meshy: para wędkarza (jak dotąd);
  - brak pliku fabryki (np. build CI, który kopiuje tylko `assets/models`): para wędkarza albo model Meshy rodzaju wędki.
- **Pamięć.** `ModelLibrary.Sweep` co 5 s zwalnia modele fabryki, których nikt nie trzyma i o które nikt nie prosił od 20 s (szablon, siatki, materiały i obrazy przez `GltfImport.Dispose`). Zostają: wędka i kołowrotek w dłoni oraz sprzęt wędkarzy NPC. Sklep ładuje model dopiero, gdy pozycja jest oglądana. `FactoryReel.FrameOf` czyta json raz.
- **Miniatury.** `tools/unity/render_factory_thumbnails.py` (Blender, to samo studio co miniatury Meshy; kołowrotki z wykończeniami z nazw siatek jak `FactoryReel.FinishOf`) → `tools/unity/add_factory_thumbnails.py` dokłada je do atlasu `Inventory/gear.png` pod kluczami `factory/<id>`; `GameRoot.InventoryIcon` szuka najpierw miniatury modelu fabryki.
- **Paczka wydania.** `Models/factory` i `Models/textures` idą do `czesc2` (z budynkami i rybami); czesc1 miał już 1,3 GB w 0.19.
- **Sklep.** Filtr rozmiaru kołowrotków czyta rozmiar jak `SpoolCapacity.SizeFromName` (także „C2500S”, „ABF-500”). Kołowrotki fabryki z jednego wiersza katalogu są jedną kartą z rozmiarami do wyboru, jak serie Meshy.
- **Kontrola.** `FISHSIM_SMOKE_ONLY=gear` (Smoke.Gear.cs) bierze do ręki każdą pozycję sklepu i sprawdza:
  - wczytanie modelu fabryki;
  - LOD-y kołowrotka;
  - długość wędki względem `RodData.Length`;
  - skalę kołowrotka;
  - korbkę po LEWEJ;
  - chwyt: palce prawej dłoni na rękojeści i lewa dłoń na gałce, limit 0,5 mm (odstępy ze znakiem, ujemny = opuszka wciśnięta w powierzchnię).
- **Wynik** (build Unity 6000.6.4f1 na tej gałęzi, 2026-12-13, `FISHSIM_SMOKE_ONLY=gear,gearcast,inventory`, pełny smoke: SMOKE OK):
  - (W) 230 z 230 pozycji: model fabryki się wczytuje; kołowrotki mają 3 LOD-y i skalę 1,000 (najdłuższy wymiar 95–242 mm); korbka po LEWEJ (8–23 mm w lewo od środka kołowrotka w oku gracza); długość wędek zgodna z `RodData.Length` (±3 cm).
  - (W) Chwyt: najbliższa opuszka prawej dłoni 0,0–0,4 mm od rękojeści (3 palce w styku), opuszka palca wskazującego lewej dłoni 0,0 mm od gałki na każdym kołowrotku.
  - (W) Kciuk prawej dłoni ma −3 mm (wchodzi w rękojeść). Tak samo jest na parze Raiden w buildach angler-game, więc to cecha pozy, nie nowego sprzętu.
  - (W) Pamięć: po 231 pozycjach w pamięci zostają 4 modele fabryki (229 zwolnionych); przydzielona pamięć 1975 → 2167 MB, płasko od ok. 80. pozycji.
  - (W) Trzy zestawy kupione w sklepie i rzucone: spławik (s_bologna_400 + Hokuto Szczyt 1000, robak) 17,8 m; spinning (s_esox_270 + Ironwood Bitwa 1000, obrotówka) 24,0 m; grunt (s_barbel_360 + Fjordline Strzała 4000, koszyczek) 41,8 m.
  - (W) Rozmiar buildu Windows: 4881 MB (angler-game 0.22.1) → 5822 MB (+941 MB; `Models/factory` 896 MB).
- **Ograniczenie widoku z trzeciej osoby:** ciało świata (klawisz C, cienie, inne kamery) gra klipy na ich własnej parze Raiden + Hokuto C2500S, bo klipy rozwiązano tylko na niej. Z pierwszej osoby gracz trzyma kupiony sprzęt, z trzeciej widać parę z klipów. Do zrobienia po stronie angler-game.
- **Nie zrobione:**
  - (P) Kołowrotki multiplikatorowe, centrepiny, spincasty, podlodowe inline i jiggery z katalogu nie są w sklepie: `FactoryReel.Assemble` umie złożyć tylko kołowrotek o stałej szpuli (Rotor/Bail/Spool/Crank), a gra montuje kołowrotek tylko pod wędką.
  - Przynęty z fabryki: etap 2, sekcja „Przynęty fabryki w sklepie i w wodzie”.

## Przynęty fabryki w sklepie i w wodzie (2026-12-13, gałąź `claude/factory-lures`, etap 2)

- **Skąd modele.** `tools/unity/factory_lures.py --models` kopiuje do `StreamingAssets/Models/factory` (w `.gitignore`) każdy rozmiar z `X:/Gra/equipment-factory-builds/lures/game`, który ubiera przynajmniej jedną pozycję sklepu:
  - cztery GLB: `<id>.glb` (hero) i `<id>_lod1..3.glb`;
  - obrazy kolorystyk, których gra używa: `lure_textures/<id>/<klucz>/<Część>_albedo[_lodN].png` i `_orm`;
  - `<id>.json` z długością, częściami pieczonymi i czynnikami małych części dla każdej kolorystyki.
  - Wynik: 46 rozmiarów, 790 obrazów, 320 MB.
- **Pozycje sklepu.** `--items` wpisuje do `data/tackle/baits/l_*.tres` i do ich json w `StreamingAssets` dwa nowe pola `BaitData`: `Model = "factory/lure_<rozmiar>"` i `Colourway = "<klucz>"`. Liczby gry (cena, poziom, `SizeCm`, `WeightG`, zachowanie w wodzie) się nie zmieniają. Które pozycje ubiera który rozmiar, mówi `colourways[].game_item` w specach serii fabryki (D).
  - (W) 149 przynęt ma model fabryki. 14 much (`l_fly_*`) zostaje bez modelu: fabryka much nie robi.
- **`Game/FactoryLure.cs`.**
  - `ModelOf(bait)` zwraca model przynęty, gdy plik jest na dysku; inaczej `null` i zostaje dotychczasowa przynęta z `LureModels`.
  - `Spawn(id, kolorystyka, rodzic, lods)` składa korzeń z `LODGroup`. Poziomy przełączają się przy wysokości na ekranie 0,06 / 0,02 / 0,006 / 0,0008; brakujący poziom oddaje swój zakres następnemu, dokładniejszemu.
  - `Dress` kopiuje materiały: części pieczone dostają obrazy kolorystyki (na LOD2–3 te z `_lodN`, jeśli fabryka je upiekła), małe części (`game_<wykończenie>`) jej czynniki. Warianty `game_<klucz>_far` biorą kolor i metaliczność klucza, a szorstkość nie mniejszą niż własna GLB. Kopie materiałów giną razem z przynętą.
  - `MapOf` / `LodCountOf`: który poziom pokazuje każdy próg (json `lod_map` z tabeli `LOD_MAP` w `factory_lures.py`; domyślnie 0123). Próg, który pokazuje ten sam poziom co poprzedni, wydłuża jego zakres, a model powstaje raz. Cztery przypadki LOD z 0.8: VISUAL_QA v0.8.1, „Zamknięcie”.
  - `BoundsOf`, `NoseOf`, `TieOf`: obrys hero, nos (najdłuższa oś, skierowana do `pt_LineTie`) i punkt zawiązania żyłki w układzie korzenia.
- **W wodzie** (`Fishing.ShowLure`, wołane z `UpdateLine` przy spinningu):
  - przynęta wisi na końcu żyłki punktem `pt_LineTie`, nosem wzdłuż ostatniego odcinka żyłki;
  - w wodzie, przy prędkości powyżej 0,03 m/s (wygładzonej), paletki (`BladeSpin`) obracają się wokół własnej osi Z. Wahadłówki kołyszą się na boki o ±28° z częstotliwością 4,5 Hz, woblery o ±9° z częstotliwością 7 Hz, mocniej przy szybszym ściąganiu;
  - bez modelu fabryki zostaje przynęta z `LureModels`.
- **Sklep i ekwipunek.** `TacklePreview` pokazuje obracany model hero w kolorystyce pozycji. `GameRoot.InventoryIcon` bierze miniaturę spod klucza = id pozycji (`l_*`).
- **Pamięć.** `ModelLibrary.Releasable` obejmuje też `factory/lure_*`. `GameRoot.SweepModels` zostawia cztery poziomy przynęty założonej w zestawie, a resztę zwalnia jak wędki i kołowrotki: po 20 s bez prośby o model.
- **Miniatury.** `render_factory_thumbnails.py -- --lures` renderuje każdą pozycję w jej kolorystyce:
  - pomija kształty kości z importera, a blachy pokazuje od strony pomalowanego lica;
  - gdy pomalowana strona patrzy w jedną stronę, kamera patrzy wzdłuż jej normalnej, a obrotówki ustawia trochę bokiem.
  - `add_factory_thumbnails.py` dokłada miniatury do atlasu `Inventory/gear.png` pod id pozycji.
- **Kontrola.** Część `lures` smoke'u (Smoke.Gear.cs) sprawdza każdą przynętę ze sklepu:
  - czy model się wczytuje: dwie próby, 45 s i 30 s; przy błędzie log pokazuje stan każdego poziomu;
  - LOD-y;
  - długość: najdłuższy bok obrysu hero wobec `SizeCm`, dozwolone 0,5–2,2;
  - obecność `pt_LineTie`;
  - pamięć po przejściu przez sklep.
  - Do tego zdjęcia rzędów przynęt; `gearcast` robi zbliżenie przynęty w wodzie po rzucie (`gearcast_<n>_lure`).
- **Poprawka z 0.22.1 (Codex):** pasek podpowiedzi ekwipunku pokazywał nazwę ostatniego kafelka najechanego gdziekolwiek, bo Unity trzyma `GUI.tooltip` między ekranami. Po obejrzeniu Raidena 3000 w sklepie widać było „Raiden 3000” przy założonym Hokuto Sora. Teraz `GameRoot.DrawInventory` liczy własne `_inventoryHover`, tylko z kafelka pod kursorem w widoku ekwipunku.
  - Smoke nie rusza myszą, więc tego nie sprawdza.
  - Zastępcza miniatura Raidena 3000 zniknęła już na `claude/factory-shop`.
- **Wynik:** build Unity 6000.6.4f1 na tej gałęzi, 2026-12-13:
  - (W) pełny smoke: SMOKE OK;
  - (W) `FISHSIM_SMOKE_ONLY=lures,gearcast`: SMOKE OK. Ze 172 przynęt w sklepie 149 jest na modelach fabryki, wszystkie się wczytują i wszystkie przechodzą (0 błędów). Każda ma tyle LOD-ów, ile przewiduje jej mapa (4, a po zamknięciu: pilker 1, willow, wahadłówka wąska i spinnerbait po 2; build z `lod_map`: SMOKE OK, 0 błędów) i ma `pt_LineTie`, a długość hero to 0,81–1,64 `SizeCm`. 23 bez modelu to 14 much i 9 starych przynęt robionych ręcznie;
  - (W) pierwszy przebieg zgłosił 17 gum o długości ×0,31–0,54. Winny był test, nie modele: `BoundsOf` czytał tylko `MeshFilter`, a korpus gumy to `SkinnedMeshRenderer`. Po poprawce gumy mają ×0,99–1,07;
  - (W) pamięć: 2029 → 2103 MB po 172 przynętach; w pamięci zostały 3 modele fabryki, 401 zwolnionych;
  - (W) `gearcast`: spinning s_esox_270 + Ironwood Bitwa 1000 + obrotówka `l_spinner_headed_12_srebrna` (model `factory/lure_spinner_headed_12#srebrna`) rzucona na 24,9 m, przynęta 1,1 cm od końca żyłki; spławik 17,7 m, grunt 42,8 m;
  - (W) zdjęcia rzędów przynęt (`lures_row_0/1`) i ekwipunek z miniaturą kupionej obrotówki;
  - (W) rozmiar buildu Windows: 5822 MB (factory-shop) → 6130 MB (+308 MB), `Models/factory` 1206 MB.
- **Nie zrobione:**
  - muchy (fabryka ich nie robi);
  - przynęty w grze widziane z różnych odległości pod wodą: smoke robi tylko zbliżenia;
  - multiplikatory, centrepiny i reszta pominiętych typów kołowrotków (na później, decyzja Dostępu).

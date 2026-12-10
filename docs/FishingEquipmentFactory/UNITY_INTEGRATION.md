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

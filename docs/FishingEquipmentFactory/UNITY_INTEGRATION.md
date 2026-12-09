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

## Przynęty na haczyk (plan, nic nie podpięte)

Czeka na akceptację renderów przez użytkownika.

- **Wczytanie**: `FloatRig.Dress(realSize, baitId)` dziś buduje haczyk i przynętę z MeshKit. Ścieżka fabryczna wczytuje `<bait>.glb` (początek = LineAttach), wiesza go na końcu przyponu i ukrywa przynętę z MeshKit. Haczyk bez przynęty: GLB haczyka (LOD0) z `hooks/`.
- **Punkty montażowe** z JSON-a:
  - `PointTip`: test przebicia i debug;
  - `BaitHeld`: skubanie i zsuwanie przynęty (BaitWear);
  - `HairExit` i `BoilieCentre`: metoda karpiowa.
- **Ruch**: shader HDRP z TEXCOORD_1 („Motion”: x = łuk od miejsca trzymania, y = swoboda), przesunięcie wierzchołka `A·y²·sin(2π(x/λ − f·t))`. Amplituda rośnie z `BaitWear.Appeal`, jest 0 dla twardych przynęt. Żywiec: dotychczasowa fala pływania ryby, z pyskiem przypiętym do haczyka.
- **Skala**: GLB jest w metrach, 1:1, tak jak dzisiejszy haczyk z `FloatRig.Dress` (to samo prawo długości). Przynęta z fabryki ma prawdziwe wymiary, więc kukurydza czy czerwie mogą być w grze mniejsze niż dzisiejsze bryły MeshKit. Do sprawdzenia przy integracji.

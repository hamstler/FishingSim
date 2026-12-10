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

## Wędki: rod_spin_270_bench V0.1 (niepodpięta)

Co daje eksport (`cad/rod_build.py`): `OUT/<id>.glb` w ramie RodRig (metry; blank wzdłuż +Y, kołowrotek i przelotki po −Z; glTF = rama Godota, bez obrotu) oraz `OUT/<id>.json`.
- Węzły: `Handle` (rękojeść, uchwyt, zaślepka w ramie wędki), `Seg0..Seg9` z translacją na stawie (y = 0,25 + i·L_sekcji). Siatki w układzie sekcji, nazwane `<węzeł>_<materiał>`. Puste węzły `RodRoot`, `ReelMount`, `GripPoint`, `RodBendReference` oraz `LineGuidePoint0..7` i `RodTip` pod swoimi sekcjami.
- JSON: `mounts_m`, `joints_m`, `section_length_m_for_game` (0,212 dla 2,7 m), tabela przelotek, przebieg żyłki, dopasowanie stopki kołowrotka.

Jak gra wczytuje dziś wędki Meshy (`Fishing.cs` RodRig, `TackleLook.cs`): części `Handle` i `Seg0..Seg9` robione na sekcję 0,3 m. `TackleLook.FitLength` rozciąga je do `SectionLength` = (L − 0,58)/10, a `DressRod` dobudowuje przelotki.

Plan podpięcia (po akceptacji wyglądu):
1. Rozpoznać model fabryczny po `generator` w JSON-ie. Wtedy **k = 1** (sekcje mają już prawdziwą długość, `FitLength` ich nie rozciąga) i **bez `DressRod`** (przelotki są w modelu).
2. `LineGuidePoint0..7` i `RodTip` jako punkty linii zamiast markerów `LineGuide<i>` budowanej wędki.
3. `ReelMount` jako miejsce stopki kołowrotka (dziś `SeatCentre`). Złożenie z kołowrotkiem fabrycznym V0.2 sprawdzić zrzutem w grze.
4. `GripPoint` (0, 0,03, 0) to oś pod dłonią. `GripRight` gry leży na (0, 0,03, 0,03), czyli dłoń na górze. Do uzgodnienia z IK zrzutem z pierwszej osoby.
5. glTFast odbija x: wędka jest symetryczna w x, więc bez wpływu.

## Wędki V0.5: tekstury (niepodpięte, nic w Unity nie zmienione)

- GLB odwołują się do tekstur przez względne URI (`../textures/<rodzaj>_base|orm|nrm.png`), więc katalog `textures/` musi trafić do Unity razem z modelami w tym samym układzie folderów (glTFast wczytuje zewnętrzne obrazy względem pliku). Tekstury nie są osadzane: 198 wędek × 4 poziomy dzieli 45 plików.
- Materiał glTF: baseColorTexture × baseColorFactor (kolor serii), metallicRoughnessTexture i occlusionTexture z jednego ORM, normalTexture (OpenGL, +Y w górę obrazka), sampler REPEAT z mipmapami. GLB mają własne TANGENT (konwencja glTF), więc glTFast nie musi ich liczyć.
- Do sprawdzenia przy podpięciu (P): czy glTFast w HDRP bierze nasze tangenty i czy normal mapa nie jest odwrócona (render kontrolny w grze z bocznym światłem na pierścieniach korka); import ORM jako tekstury liniowej (nie sRGB); kompresja BC7 (kolor) i BC5 (normal), wtedy wszystkie 15 rodzajów to ok. 66 MB pamięci GPU, a jedna wędka używa 5–8 z nich.

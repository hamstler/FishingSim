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

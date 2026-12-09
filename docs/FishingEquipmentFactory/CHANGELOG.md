# Changelog fabryki

## Przynęty na haczyk 0.2.0 (2026-12-09): bake, 17 nowych przynęt, LOD1, podpięcie w Unity
- `efactory/bait_bake.py`: bake koloru, normalnych i chropowatości (ORM) z materiału Cycles do GLB. Przynęta jako jedna siatka i jeden materiał, nowe UV, „Motion” jako TEXCOORD_1.
- `efactory/bait_more.py`: konopie, groch, kasza, pellet, ciasto, skórka chleba, pędrak, jętka, chrabąszcz. W `bait_shapes.py`: dendrobena (head_twice, pęczek), ochotka (head_once), pinkie, kulka czosnkowa i pop-up, żywiec przez grzbiet, martwa płoć.
- LOD1 (`<id>_lod1.glb`, 800 / 1 500 tr.) i LOD0 haczyka jako rura po linii drutu (454–758 tr., było 3,3–5,7 tys.).
- Poprawki: kukurydza (klin, płaska korona), stoper kulki (hantel w poprzek), kolor kulki, kontakt czerwi per wierzchołek (0,18 mm po kontakcie).
- `cad/bait_install.py` kopiuje modele do `assets/models/baits/<id przynęty>.glb` (18 modeli, 17,4 MB). `FloatRig.cs` wczytuje je przez ModelLibrary i chowa przynętę z MeshKit; bez modelu zostaje MeshKit.

## Przynęty na haczyk 0.1.0 (2026-12-09), generator haczyków i 6 benchmarków przynęt
- `cad/bait_hook.py`: haczyki jako bryły B-rep (jeden loft drutu zakończony szpicem, zadziory, oczko-pierścień z tego samego drutu albo łopatka). STEP, GLB master i LOD0, JSON z linią środkową drutu i punktami. Wzory sode, chinu, chinu_spade, iseama, baitholder, livebait; 8 rozmiarów od #16 do 1/0 według tabel gry.
- `efactory/bait_*.py`: rosówka nawleczona, 3 czerwie, 2 ziarna kukurydzy, kulka 15 mm na włosie z węzłem bezwęzłowym, płatek chleba, ukleja na żywca przez wargę. Rendery clay, materiałowe, makra, w skali z linijką, siatka. Eksport GLB (początek = LineAttach, UV „Motion” na ruch, kolor „Col”) z JSON-em punktów montażowych.
- Specyfikacja: BAIT_GENERATOR_SPEC.md.

## 0.2.0 (2026-12-09), przebudowa geometrii: B-rep zamiast siatek z primitive'ów
- V0.1 zabezpieczone: tag `factory-reel-v0.1`, generator v0.1 bez zmian w `efactory/`.
- Nowy generator `tools/equipment_factory/cad/` (build123d / OpenCASCADE), spec `specs/reel_spin_3000_v02.json`:
  - skrzynia z loftu przez przekroje boczne (krzywe B-spline, odsunięcia z transformaty odległości, zwężenie ku górze);
  - szyjka z loftu przekrojów-profili wzdłuż krzywej Béziera, z rozszerzeniami przy skrzyni i stopce;
  - stopka jako płaska soczewka przycięta siedziskiem (walec) i walcem odchudzającym końce;
  - pokrywy boczne jako osobne bryły z prawdziwą szczeliną podziału;
  - piasty korbki toczone ze stopniami;
  - pusta szpula (metalowy rdzeń, wargi, fartuch z otworami) bez żyłki;
  - rotor (miska toczona plus ramiona loftowane po krzywej), kabłąk (drut przeciągany), rolka z rowkiem;
  - korbka (ramię loftowane), gałka toczona.
- `cad/glb.py`: własny zapis GLB z teselacji w układzie globalnym. `export_gltf` z build123d obracał części z `Location` o 90°.
- `cad/clay.py` i `clay_run.sh`: rendery „clay” w jednolitej szarości (widoki, makra, rozstrzał, siatka), przez kolejkę `heavy-queue`.
- `cad/winding.py` (Python) i `unity/Assets/Scripts/Game/LineWindingMesh.cs` (Unity): dynamiczny nawój. Siatka obrotowa z parametrów szpuli i wypełnienia 0–1, wyłączona przy 0. Pojemność według prawa objętości `SpoolCapacity` z gry.
- REFERENCE_STUDY.md: zdjęcia z Commons z licencjami i pomiar proporcji.

## 0.1.0 (2026-12-09)
- Fabryka założona: `tools/equipment_factory/` (build.py, check_glb.py, efactory/geo.py, mat.py, studio.py, reel_spinning.py).
- Generator kołowrotka z przednim hamulcem i spec benchmarku `reel_spin_3000_bench` (KAMINARI RAIDEN 3000, 5,2:1).
- Studio Cycles, 14 ujęć produktowych, eksport GLB hero (180 tys. trójkątów) z drzewem pivotów i JSON-em montażu, kontrola GLB po imporcie.
- Dwie iteracje QA (światła, puste sloty materiałów po booleanach, obrys korpusu, żeberka pokrętła, kadr makra rolki).
- Dokumentacja docs/FishingEquipmentFactory/ (14 plików).

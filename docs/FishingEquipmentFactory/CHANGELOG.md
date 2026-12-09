# Changelog fabryki

## Przynęty spinningowe 0.1.0 (2026-12-09), generator przynęt: benchmark etapu 1
- Nowy generator `tools/equipment_factory/cad/lure_*.py` (siatki numpy + blacha B-rep build123d), opis w [LURE_GENERATOR_SPEC.md](LURE_GENERATOR_SPEC.md).
- Osprzęt z tabel rozmiarów (S):
  - kotwice z trzech lutowanych drutów z grotem i zadziorem;
  - kółka łącznikowe (2 zwoje płaskiego drutu ze ściętymi końcami);
  - oczka drutowe i pętle owijane, trzonek obrotówki, strzemiączko;
  - hak jigowy 90°, agrafka z krętlikiem (prototyp).
- Rodziny:
  - wobler (minnow, popper z miseczką);
  - swimbait łamany (przeguby, ogniwa, miękki ogon z kośćmi);
  - wahadłówka (wykrój B-rep, tłoczenie na czaszę);
  - obrotówka (paletka na strzemiączku, oś obrotu, korpus toczony);
  - guma na główce jigowej (średnica kuli z masy ołowiu).
- Specy: 6 benchmarków i arkusz kontrolny osprzętu. GLB z drzewem pivotów, przegubami i punktami `pt_*`. Manifest JSON z trójkątami, punktami, kośćmi i kontrolą masy z objętości.
- `efactory/lure_blender.py` i `lure_mat.py`: materiały proceduralne Cycles (lakier z folią holograficzną, blacha młotkowana, guma z brokatem i SSS, przezroczysty ster), rendery clay, materiałowe, makra i ujęcie w skali, eksport GLB ze skórą ogona.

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

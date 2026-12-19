# Architektura fabryki

```
spec JSON  ──>  build.py (Blender, bez okna)
                 ├─ efactory/geo.py           geometria w mm: tokarka, przeciąganie, zaokrąglenia, booleany
                 ├─ efactory/mat.py           materiały PBR z węzłów (Cycles), klucze wg funkcji części
                 ├─ efactory/reel_spinning.py architektura „przedni hamulec”: części, drzewo pivotów, pozy
                 ├─ (efactory/rod.py)         generator wędki, jeszcze nie istnieje
                 └─ efactory/studio.py        studio Cycles: światła, świat, kadry
        wyjście (poza repozytorium, X:/Gra/equipment-factory-builds/<id>/):
                 stats.json        drzewo części, trójkąty, materiały, pivoty, osie, wymiary
                 <id>_master.blend edytowalny master (high-poly, pełne materiały)
                 renders/*.png     widoki produktowe i makra
                 <id>.glb + .json  LOD gry (hero) i metadane montażu
check_glb.py    wczytuje GLB do pustej sceny, wypisuje drzewo i renderuje (kontrola tego, co dostanie gra)
```

## Zasady

- **Deterministycznie.** Ten sam spec daje tę samą bryłę. Nie ma losowości bez ziarna `seed`; dziś generator nie używa losowości wcale. Wzory (żeberka, radełka, otwory) są funkcjami kąta i położenia.
- **Parametrycznie.** Wszystkie wymiary są w spec JSON. Tylko kształty wewnętrzne, np. obrys boku korpusu, są w kodzie architektury jako punkty kontrolne w mm. Mają się przenieść do specu przy drugim rozmiarze.
- **Architektury, nie skalowanie.** Każda kategoria kołowrotka (przedni hamulec, tylny, wolny bieg, multiplikator) to własny moduł z własną mechaniką. Rozmiary w obrębie architektury robi spec, nie skala całości.
- **Każda ruchoma część to osobny obiekt na osi swojego pivotu** (standard w [UNITY_INTEGRATION.md](UNITY_INTEGRATION.md)). Siatka części leży w układzie pivotu, więc gra obraca pivot o jedną oś lokalną.
- **Master i LOD gry z tego samego kodu.** Flaga `game` wyłącza to, co należy do tekstury (np. pasma nawoju plecionki zamiast tego trafią do normal mapy). Potem następuje decymacja do budżetu.
- **Ciężkie zadania** (Blender, buildy Unity) uruchamiamy tylko przez `bash /x/Gra/heavy-queue/run.sh`, jedno naraz, bez okna.

## Format spec JSON

Pola wspólne: `id`, `generator`, `generator_version`, `type`, `category`, `display` (marka, model, rozmiar: własne, wymyślone), `seed`, `lod`, `units`, `dimension_status`, `wear`, `pose`, `budgets` (master/hero/lod1/lod2/lod3), `textures` (bake/game), `references`. Do tego sekcje części danej architektury. Dla kołowrotka: `gear`, `spool`, `drag_knob`, `line`, `rotor`, `bail`, `roller`, `body`, `stem`, `crank`. Opis pól: [REEL_GENERATOR_SPEC.md](REEL_GENERATOR_SPEC.md).

## V0.2: ścieżka B-rep (`tools/equipment_factory/cad/`)

```
spec JSON ─> cad/build_cad.py (venv: build123d/OCCT, numpy, OpenCV)
              ├─ cad/reel_front.py   FrontDragReel: korpus, pokrywy, szpula, pokrętło, rotor, kabłąk+rolka, korbka+gałka
              ├─ cad/shapes.py       krzywe 2D, odsunięcia, lofty, obroty, zaokrąglenia, rury
              └─ cad/glb.py          GLB z teselacji globalnej (mm -> m, (x, z, -y))
          ─> OUT/<Part>.glb + parts.json (pivot, objętość, bbox, trójkąty, _points, _winding)
cad/winding.py   ─> OUT/Line_<pct>.glb (nawój dla wypełnień)
cad/clay.py      ─> rendery clay w Blenderze (heavy-queue): widoki, makra, rozstrzał, siatka   [clay_run.sh, render_set.sh]
```
Generator v0.1 (`efactory/`, `build.py`) zostaje bez zmian jako punkt odniesienia (tag `factory-reel-v0.1`).

## Wędki (`tools/equipment_factory/cad/rod_*`)

```
specs/rod_<id>.json ─> cad/rod_build.py (venv: build123d/OCCT, numpy)
              ├─ cad/rod_spin.py   SpinningRod: blank + nasuwka, rękojeść, uchwyt (gwint, nakrętka, kaptury),
              │                    przelotki (rama, wkład, omotka), szczytowa, zaczep, cięcie blanku na sekcje
              ├─ cad/shapes.py     wspólne krzywe, lofty, obroty (bez zmian)
              └─ cad/rod_glb.py    GLB z hierarchią (Handle, Seg0..9, puste węzły punktów), wygładzone normalne
          ─> OUT/parts/<Part>.glb + parts.json (master, rama RodRig)
          ─> OUT/<id>.glb (gra) + OUT/<id>.json (punkty, stawy, przelotki, żyłka, stopka, trójkąty)
cad/rod_clay.py ─> rendery clay w Blenderze (heavy-queue): części albo GLB gry, `--bend` zgina stawy  [rod_render.sh, rod_render_set.sh]
```
Wspólne moduły kołowrotka (`build_cad.py`, `clay.py`, `glb.py`, `efactory/*`) nie są zmieniane. Wędka ma własne pliki z prefiksem `rod_`.

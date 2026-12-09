# Zależności

| Narzędzie | Wersja | Do czego | Skąd | Instalowane przez fabrykę |
|---|---|---|---|---|
| Blender | 5.3 (`C:\Program Files\Blender Foundation\Blender 5.3\blender.exe`) | bpy/bmesh, modyfikatory (Remesh, Laplacian Smooth, Decimate, Bevel, Boolean Exact), Cycles OptiX, eksporter i importer glTF | już zainstalowany u użytkownika | nie |
| Python Blendera + mathutils | wbudowany | całe `efactory` | Blender | nie |
| Pillow | systemowy Python | tylko arkusze kontaktowe renderów (skrypty pomocnicze) | już był | nie |
| build123d | 0.14 (venv `X:/Gra/FishingSim/build/venv`, `python.exe -I`) | parametryczny CAD (B-rep na OpenCascade): drobnica, okucia, obudowy, gwinty; eksport GLB w metrach (`export_gltf`) i STEP | zainstalowany przez użytkownika 2026-12-09 | nie |
| FreeCAD | 26.3 (`freecadcmd.exe -c "exec(open(r'SKRYPT.py').read())"`) | CAD bez okna (moduły FreeCAD, Part, Mesh), zapas dla build123d | zainstalowany przez użytkownika 2026-12-09 | nie |
| OpenCV | 5.1 (ten sam venv) | analiza obrazów: porównania renderów w QA (jeszcze nieużywane) | zainstalowany przez użytkownika 2026-12-09 | nie |
| Kolejka ciężkich zadań | `X:\Gra\heavy-queue\run.sh` | jeden Blender/Unity naraz | projekt | nie |

Fabryka sama niczego nie pobrała. build123d, FreeCAD i OpenCV zainstalował użytkownik. Kołowrotek v0.1 używa tylko Blendera. build123d służy do drobnicy i części wymiarowych (gwinty uchwytów, okucia). Próba z 2026-12-09 (spławik, oliwka, krętlik, method feeder) jest opisana w docs/KATALOG_MODELI.md §0. Uwaga: jego GLB ma jeden prymityw na ścianę i brak materiałów, więc trzeba scalić je w Blenderze. Każda nowa zależność wymaga uzasadnienia w tym pliku i zgody użytkownika na pobranie.

# Zależności

| Narzędzie | Wersja | Do czego | Skąd | Instalowane przez fabrykę |
|---|---|---|---|---|
| Blender | 5.3 (`C:\Program Files\Blender Foundation\Blender 5.3\blender.exe`) | bpy/bmesh, modyfikatory (Remesh, Laplacian Smooth, Decimate, Bevel, Boolean Exact), Cycles OptiX, eksporter i importer glTF | już zainstalowany u użytkownika | nie |
| Python Blendera + mathutils | wbudowany | całe `efactory` | Blender | nie |
| Pillow | systemowy Python | tylko arkusze kontaktowe renderów (skrypty pomocnicze) | już był | nie |
| Kolejka ciężkich zadań | `X:\Gra\heavy-queue\run.sh` | jeden Blender/Unity naraz | projekt | nie |

Nic nie zostało pobrane ani zainstalowane w tym etapie. Biblioteki CAD (np. build123d/OpenCascade) nie są potrzebne: tokarka, przeciąganie i booleany z Blendera wystarczają dla obecnych części. Do rozważenia dopiero przy gwintach z tolerancją albo eksporcie STEP. Każda nowa zależność wymaga uzasadnienia w tym pliku i zgody użytkownika na pobranie.

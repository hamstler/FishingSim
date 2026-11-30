# LEGACY

Pliki, z których gra (wersja Unity w `unity/`) już nie korzysta. Zachowane na wszelki wypadek, w tych samych
ścieżkach co wcześniej (np. `src/Core/...` jest teraz w `LEGACY/src/Core/...`), z pełną historią w gicie.

- **Gra w Godocie**: `src/`, `shaders/`, `tests/`, `project.godot`, `main.tscn`, `menu.tscn`, `export_presets.cfg`,
  `FishingSim.csproj`, `FishingSim.sln`, `.github/workflows/release.yml` (budował wersję Godota po tagu `v*`).
- **Ryby budowane w Blenderze** (gra używa modeli Meshy z `assets/fish/meshy`): `assets/fish/models/`, profile ze zdjęć
  `assets/fish/*.json`, narzędzia `tools/fish_model/` i `tools/fish_photos/`.
- **Obrazy menu Godota**: `assets/menu/`.
- **Stary pakowacz wydania** w jednym zipie: `tools/unity/package_release.ps1`. Zastąpił go `tools/release/package_unity.py`.
- **Pliki importu Godota** (`*.import`, `*.uid`) leżące przy zasobach i narzędziach.

`tools/tackle/generate_tackle.py` zapisuje listę sprzętu Godota do `LEGACY/src/Progress/GeneratedTackle.cs`. Unity czyta
sprzęt z `data/` przez `tools/unity/tres_to_json.py`.

Żeby przywrócić plik, przenieś go z powrotem przez `git mv LEGACY/<ścieżka> <ścieżka>`.

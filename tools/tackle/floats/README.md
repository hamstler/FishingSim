# Fishfold — fabryka spławików

Worker korzysta z Pythona 3, modułu Part z instalacji FreeCAD i Blendera w trybie tła. Sprawdzono na Windows z Pythonem 3.12, FreeCAD 26.3 i Blenderem 5.3. Nie wymaga pakietów z pip. Otwórz PowerShell w katalogu skryptów.

```powershell
.\run.ps1 --out X:\Gra\FloatBatch01 --preview
```

Skrypt korzysta z kolejki X:\Gra\heavy-queue\run.sh przez Git Bash, gdy plik istnieje. Na innym workerze bez kolejki uruchamia procesy bezpośrednio. Wybierz pusty folder docelowy. Dla innej instalacji ustaw ścieżki do Pythona dostarczanego przez FreeCAD i do programu Blender.

```powershell
python worker.py --first 101 --count 100 --out D:\FloatBatch02 --freecad "D:\FreeCAD\bin\python.exe" --blender "D:\Blender\blender.exe"
```

Zakres numerów wynosi 1–200. Każdy worker musi mieć osobny folder i zakres. Identyfikatory są stabilne dla podzbiorów. Kod 0 i komunikat PASS potwierdzają zakończenie kontroli. Po błędzie sprawdź cad.log i blender.log. Kolejną próbę skieruj do nowego folderu.

## Wynik

- Pliki STEP zawierają bryły w milimetrach. Pliki GLB mają skalę metryczną i pion w osi Y. Początek układu jest na projektowanej linii wody. W Blenderze i CAD pion to Z.
- floats.blend zawiera edytowalne siatki w rzeczywistej skali. Podgląd preview.png pokazuje po jednym przykładzie z każdej dziesiątki, wyrównanym do wspólnej wysokości wyłącznie na ilustracji.
- catalog.csv jest przeznaczony do arkusza, a catalog.json zawiera także profil korpusu oraz oczka w formacie [x, z, promień główny, promień drutu] w mm.
- mass_g oznacza masę własną z obciążeniem wbudowanym, shot_g oznacza dodatkowe obciążenie zestawu w gramach. Liczba w nazwie to shot_g. Suma obu wartości daje displacement_g, projektową masę wypartej wody przy założeniu 1 g/cm³. Wartości są parametrami symulacji. Model nie wylicza masy z materiałów ani wpływu fal i napięcia powierzchniowego.
- mount określa mocowanie. fixed oznacza stałe, bottom dolne, sliding przelotowe. Pole purpose podaje sytuację i sugerowaną głębokość, którą można zmienić w grze po integracji. Dla 20 rodzin określono 10 rozmiarów każdej. Parametry zmienisz w catalog.py.
- Worker nie zmienia ekwipunku, sklepu ani plików wydania. Przy integracji zachowaj naturalną skalę GLB i położenie linii wody.

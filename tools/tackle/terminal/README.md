# Fishfold — 4000 wariantów sprzętu

Uruchom w PowerShell z katalogu workera. Skrypt wymaga Pythona 3, FreeCAD 26.3 z własnym Pythonem i Blendera 5.3. Na tym komputerze run.ps1 korzysta z kolejki X:/Gra/heavy-queue/run.sh i Git Bash. Bez kolejki uruchamia proces bezpośrednio.

```powershell
.\run.ps1 --out X:\Gra\TackleBatch01
.\run.ps1 --out X:\Gra\Batch02 --category feeders --first 101 --count 100
```

Wybierz pusty folder na każdą partię. Dostępne kategorie to lines, leaders, sinkers, feeders. ID 1–1000 w każdej kategorii. Do podziału pracy użyj --first i --count. Etapy --stage cad i --stage mesh można wykonać osobno z tym samym zakresem i katalogiem. Ścieżki --freecad i --blender wskazują odpowiednio python.exe z FreeCAD i blender.exe. Weryfikacja gotowego folderu jest dostępna przez python verify.py ścieżka_do_kategorii.

Każda kategoria zawiera step.zip w mm, glb.zip w metrach, edytowalną scenę models.blend, podgląd dziesięciu rodzin w dopasowanej skali oraz catalog.csv i catalog.json. Dane wejściowe do odtworzenia serii są w catalog.py. Eksport sprawdza poprawność brył w pamięci, kompletność archiwów, unikalność geometrii i wymiary GLB względem CAD.

Parametry są projektowe do gry. Żyłka jest przedstawiona na szpuli, przypon w zwoju. Wytrzymałość, widoczność i rozciągliwość to szacunki dla symulacji. Masa ciężarka wynika z objętości i założonej gęstości. Masa koszyka sumuje elementy bez odejmowania zakładek. Pojemność jest przybliżona. Pakiet nie zmienia automatycznie sklepu ani ekwipunku.

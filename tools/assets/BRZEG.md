# Rośliny brzegowe Fishfold

Z katalogu rozpakowanej paczki w PowerShell uruchom skrypt poniżej. Worker zapisze wynik w assets/models/plants. W projekcie użyj kolejki ciężkich zadań, tak jak przy generowaniu sprzętu.

```powershell
.\tools\assets\bank.ps1
```

Skrypt zakłada domyślne ścieżki instalacji FreeCAD 26.3 i Blender 5.3 w Windows. Ścieżki do obu programów są na początku bank.ps1. Na potrzeby innej maszyny zmień je przed uruchomieniem.

- common_reed.glb zawiera trzcinę na trzech poziomach szczegółowości. reed_plan.py wykonuje generator common_reed.py i przekazuje FreeCAD ścieżki z tego samego planu. W STEP łodygi są bryłami, liście i osie wiech krzywymi prowadzącymi.
- bank_cad.py tworzy bryły łodyg i krzywe liści w milimetrach. bank_mesh.py buduje z nich powierzchnie z kolorem i wagami wiatru. W bank.glb znajdują się turzyca Sedge, cibora Umbels i opadłe liście LeafFall. Siatki mają skalę metryczną.
- bank.blend to edytowalna scena tych trzech modeli na wspólnym początku układu współrzędnych. Aby zobaczyć pojedynczą roślinę, ukryj pozostałe w panelu obiektów.
- Do katalogu Models/plants w wydaniu trafiają jedynie dwa pliki GLB. Rozmieszczenie roślin, krzewów i kamieni obsługuje Forest.cs.

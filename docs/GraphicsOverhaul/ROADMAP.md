# Fotorealizm: plan (2026-12-08)

Plan do instrukcji „PROJECT PHOTOREALISM”, którą wkleił użytkownik. Przed pracą zatwierdza go użytkownik. Opisuje stan na dziś i kolejność etapów. Etap kończy się renderami przed/po i decyzją użytkownika.

## Stan wyjściowy (sprawdzony)

- Unity 6000.6.4f1, **Built-in Render Pipeline** (GraphicsSettings i wszystkie poziomy jakości bez pipeline'u SRP). Pakiety: tylko glTFast, Newtonsoft i moduły. Nie ma URP, HDRP, Shader Graph ani VFX Graph.
- Jedna scena (Main.unity). Świat, UI (IMGUI) i sprzęt powstają z kodu (Assets/Scripts/Game, ~26 tys. linii). Modele Meshy i Poly Haven są ładowane w czasie gry przez glTFast z StreamingAssets.
- Shadery są własne, ręcznie pisane (Assets/Resources/Shaders, 29 plików): woda (Gerstner + falki, refrakcja, absorpcja, symulacja kręgów RippleSim), teren (warstwy z mieszaniem po wysokości), roślinność (Foliage/Plant/GrassCard), niebo, mgła, deszcz, ryby, sprzęt, Post.shader (własny post-processing: PostFx.cs).
- Teren jest z prawdziwego DEM (real_lake.py) i ma tło z Copernicus DEM 34 km. Las to instancje (Forest.cs).
- Pętla kontroli wizualnej już istnieje: smoke (FISHSIM_SMOKE, FISHSIM_SMOKE_ONLY) robi powtarzalne zrzuty ze stałych kamer, o stałej porze i pogodzie, w zbudowanej grze. Ja te zrzuty oglądam.
- Sprzęt użytkownika: RTX 3080 10 GB.
- Narzędzia AI: Blender 5.3 (bezgłowo, bez trybu na żywo: decyzja użytkownika), Meshy (saldo 11 kredytów). Codex pracuje w tym repozytorium (AGENTS.md), ale nie ma go w PATH tej sesji. Gemini niedostępny. Unity MCP niezainstalowany.

## Najważniejsza decyzja: pipeline

| | Zostać przy Built-in i podnieść jakość | Przejść na HDRP |
|---|---|---|
| Co się psuje | nic | **każdy z 29 shaderów** (CG/Built-in nie działa w HDRP), PostFx, kręgi wody, materiały tworzone w kodzie (TackleLook, Photos, GroundLayers), oświetlenie dnia/nocy, mgła, niebo |
| Co się zyskuje | ograniczone: brak volumetryki, SSGI, APV, PBR Sky z silnika; trzeba pisać samemu | HDRP Water (fale, kaustyki, podwodne, piana, deformacje), Physically Based Sky, chmury i mgła wolumetryczna, SSGI/SSR/APV, kontaktowe cienie, ekspozycja fizyczna, DLSS/FSR2 |
| Koszt | mały, przyrostowy | duży: szacunkowo kilka tygodni pracy sesji, przepisanie warstwy renderowania. Mechanika (Core, Fishing logic) zostaje |
| Ryzyko | niskie | średnie: wydajność na słabszych PC, glTFast z HDRP (wspierany), IMGUI działa |

**Rekomendacja:** HDRP, ale najpierw **odizolowany prototyp** (patrz etap 1). Główny projekt migruje dopiero po akceptacji renderów prototypu. URP odpada: daje mniej niż własne shadery Built-in, a migracja kosztuje tyle samo.

## Etapy

0. **Zabezpieczenie (Faza A).** Gałąź `graphics-overhaul` od main. Cudza niezacommitowana praca (bark Codexa, ProjectSettings) zostaje nietknięta. Zrzuty bazowe pełnego smoke'a na obecnym buildzie (`build/graphics_baseline/`). Obok nich pomiar F11 u użytkownika (u mnie FPS jest prawdziwy na RTX 3080: zmierzę sam w smoke'u). Testy regresji to istniejące suity i smoke (łowienie, hol, sklep, zawody).
1. **Prototyp HDRP (Faza B).** Osobna kopia projektu `unity_hdrp/` (git worktree albo kopia, nie główny folder) z HDRP z Package Managera (oficjalny, darmowy). Scena `Photorealistic_Lake_Benchmark` z prawdziwymi elementami gry:
   - wycinek terenu jednej mapy (siatka z Lake);
   - woda HDRP Water;
   - kilka drzew i trzcin z Forest/Plant;
   - kołowrotek, wędka, spławik;
   - jeden gatunek ryby (Meshy).
   Osiem kamer z instrukcji, cztery pory (świt z mgłą, południe, pochmurno, zachód) i noc. Pomiar FPS i czasów klatki. Wynik: rendery obok obecnej gry, decyzja użytkownika.
2. **Migracja renderowania (Faza B, po akceptacji).** Własne shadery na HDRP Lit / Shader Graph tam, gdzie wystarczą (sprzęt, budynki, kamienie). Własne HLSL dla HDRP tylko tam, gdzie trzeba: teren z mieszaniem po wysokości, liście z transmisją, linka. Niebo: PBR Sky + chmury wolumetryczne. Mgła wolumetryczna zamiast Mist. Volume'y na pory dnia i pogody sterowane z obecnego DayClock/WorldState. Post.shader zastąpiony przez HDRP Volume (tonemapping ACES, ekspozycja automatyczna z ograniczeniem, bez przesadnego bloomu).
3. **Woda (Faza C).** HDRP Water w trybie jeziora/rzeki: fale od wiatru WorldState, kolor i przejrzystość z LocationData + Turbidity, kaustyki, widok podwodny. Kręgi, deszcz, spławik i rozpryski przez deformery i pianę HDRP Water. Fizyka gry (Water.HeightAt dla spławika i łodzi) czyta wysokość z HDRP Water (API query) albo zostaje zsynchronizowana z tymi samymi falami.
4. **Środowisko (Faza D).** Teren: materiały PBR Poly Haven/ambientCG (tylko CC0), wariacja makro, decale (błoto, liście, ślady przy pomoście), mokry brzeg. Roślinność: transmisja i SSS liści, rozmieszczenie po wilgotności i odległości od wody (część jest już w kodzie). Drzewa: sprawdzić darmowe skany CC0, a SpeedTree tylko jako propozycja zakupu.
5. **Ryby i sprzęt (Faza E).** Materiały HDRP: mokra skóra z clear coat, łuski w normalach, oczy z rogówką. Metal, korek i karbon w sprzęcie z HDRP Lit (anizotropia dla szczotkowanego metalu).
6. **Polish i QA (Faza F).** Co najmniej pięć iteracji sceny wzorcowej. Każda to rendery ze stałych kamer, moja ocena każdego punktu z konkretnymi uwagami (skala 0-10 tylko pomocniczo) i porównanie z fotografiami jezior Europy Środkowej (CC0/CC BY, rejestr licencji).
7. **Produkcja (Faza G).** Profile Low/Medium/High/Ultra/Photorealistic (obecny GraphicsQuality rozszerzony). DLSS/FSR. Pomiary. Przeniesienie na wszystkie 10 map. Wydanie dopiero za zgodą.

## Czego potrzebuję od użytkownika

- **Zgoda na etap 0 i 1:** gałąź, kopia projektu i instalacja HDRP (darmowe, odwracalne, w kopii). Do tego około 1-2 GB pobrań z Unity Package Managera.
- **Zgoda na pobieranie assetów CC0** (Poly Haven, ambientCG) według potrzeb sceny; każdy trafia do rejestru licencji.
- **Budżet na zakupy: domyślnie 0 zł.** Płatne pozycje (SpeedTree, Crest, MicroSplat, Enviro, Gaia) tylko jako propozycja z ceną. HDRP Water je zastępuje, więc dziś żadnej nie polecam.
- **Meshy:** saldo 11 kredytów. Nowe modele tylko po potwierdzeniu modelu i kosztu.
- **Codex/Gemini jako recenzenci:** potrzebne CLI z dostępem do API, dziś niedostępne. Bez nich recenzję wizualną robię ja, na prawdziwych zrzutach.

## Czego nie robię

- Nie migruję głównego projektu przed akceptacją prototypu.
- Nie zmieniam fizyki łowienia, holu ani danych.
- Nie publikuję niczego bez zgody (GitHub release, tagi).
- Nie uruchamiam Blendera na żywo.
- Nie robię osobnych katalogów Docs/GraphicsOverhaul w wielkiej liczbie plików na zapas. Dokumenty (audyt, specyfikacje, licencje, stan) powstają, kiedy jest w nich coś prawdziwego, w `docs/GraphicsOverhaul/`. `PROJECT_STATE.md` jest aktualizowany po każdym etapie.

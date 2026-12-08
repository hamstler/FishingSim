# Fotorealizm: stan projektu

Plan: ROADMAP.md. Ten plik jest aktualizowany po każdym etapie.

## Etap 0: zabezpieczenie (zrobione 2026-12-08)

- Gałąź `graphics-overhaul` w osobnym git worktree `X:\Gra\FishingSim-hdrp`, od 73acf37. Główny folder i jego niezacommitowana praca (bark Codexa, ProjectSettings) są nietknięte.
- Zrzuty bazowe obecnej gry (Built-in RP): 50 PNG z pełnego smoke'a w `X:\Gra\FishingSim\build\graphics_baseline\` (SMOKE OK). Nie są w repozytorium. Build zawierał niezacommitowane zmiany kory Codexa.

## Etap 1: prototyp HDRP (zrobione 2026-12-08, czeka na decyzję użytkownika)

### Co powstało

- HDRP 17.6.0, wbudowany w edytor 6000.6.4f1, więc nic nie było pobierane z sieci. Tylko w kopii: `unity/Packages/manifest.json` gałęzi `graphics-overhaul`.
- `unity/Assets/Editor/HdrpBenchmark.cs`: `FishingSim.EditorTools.HdrpBenchmark.Build` buduje całość z linii poleceń. Pipeline HDRP z HDRP Water, chmurami i mgłą wolumetryczną, SSR, SSGI, SSAO i wektorami ruchu. Volume: Physically Based Sky z mgiełką aerozoli, chmury wolumetryczne, mgła wolumetryczna, ekspozycja automatyczna (histogram), ACES, SSR, SSGI, SSAO, cienie kontaktowe, lista profili dyfuzji z „Foliage”. Szablony HDRP/Lit: liście z wycinaniem alfy, dwustronne, z translucencją przez profil Foliage, oraz drewno. Terrain HDRP zbudowany z mapy gry (`Lake`: wysokości z DEM, rodzaje gruntu z `GroundAt`) z pięcioma warstwami Poly Haven (łąka, ściółka, piasek, dno, skała na stokach i nad linią skał). Warstwy są przyciemnione/zabarwione do kolorów mapy tak jak w grze: zdjęcie leafy_grass jest średnio beżowe (0,58/0,50/0,34) i bez tego wzgórza wyglądały jak wydmy. Wynik to scena `Assets/Scenes/Photorealistic_Lake_Benchmark.unity`. Scena i jej assety (`Assets/Benchmark/`) są generowane, nie leżą w repozytorium.
- `unity/Assets/Scripts/Benchmark/LakeBenchmark.cs`, w czasie działania:
  - mapa Bellcliff Lake (jezioro.tres), kolor i przejrzystość wody z `LocationData`;
  - drzewa i krzewy gry (`Forest.Plant`: drewno Meshy i fotografowane liście z atlasu, komórki atlasu przeniesione z shadera do UV) na materiałach HDRP: 4083 drzewa do 900 m, dalej co czwarte pole siatki. Atlasy liści i kart trawy dostają mipmapy z zachowanym pokryciem (`Benchmark/CoverageMips.cs`, opis niżej);
  - trawa łąki gry: karty `grass_medium_01` z `Forest.GrassField`, 7303 kępy w 16 paczkach instancji, w promieniu 55 m od kamery roślinności;
  - płycizny: trzciny, sit i pałka (98, w kolorach roślin gry), grążele i rdestnica (52), kamienie na dnie (35);
  - kamienie Poly Haven, pień, gałęzie, paprocie, pokrzywy, mech;
  - szczupak Meshy i kołowrotek Hokuto Sora (`Fishing.AssembleReel`) na taborecie;
  - osiem stałych kamer (1_angler, 2_panorama, 3_water, 4_shore, 5_vegetation, 6_underwater, 7_fish, 8_gear) w pięciu ustawieniach światła (noon, dawn z mgłą przy wodzie, overcast, sunset, night z księżycem); 45 klatek na ustalenie się TAA, ekspozycji i chmur;
  - pomiar czasu klatki.
- `GameRoot.Boot` nie startuje gry w scenie z `LakeBenchmark` (zmiana tylko w gałęzi prototypu).

Uruchomienie:

```
Unity.exe -batchmode -quit -projectPath X:\Gra\FishingSim-hdrp\unity -executeMethod FishingSim.EditorTools.HdrpBenchmark.Build -buildTarget StandaloneWindows64 -customBuildPath X:\Gra\FishingSim-hdrp\build\hdrp\Windows\Benchmark.exe -logFile X:\Gra\FishingSim-hdrp\build\hdrp\unity.log
set FISHSIM_SMOKE_DIR=...   (opcjonalnie FISHSIM_BENCH_PRESETS=noon,dawn)
Benchmark.exe -screen-fullscreen 0 -screen-width 1920 -screen-height 1080
```

### Poprawki prototypu (v2, 2026-12-08)

Użytkownik: „Najpierw popraw prototyp”. Poprawione słabe punkty z pierwszej oceny:

- **Teren rysował wszędzie tylko pierwszą warstwę (łąkę).**
  - Przyczyna: `TerrainData` trafiał do assetu dopiero po `SetAlphamaps`, więc mapy kontrolne nie zapisywały się w pliku. W buildzie dno, plaża i góry były w trawie.
  - Poprawka: asset powstaje przed malowaniem, a mapy kontrolne są do niego dodawane.
  - Materiał TerrainLit dostał słowa kluczowe `_TERRAIN_8_LAYERS`, `_NORMALMAP` i `_MASKMAP`, które normalnie ustawia GUI edytora. Bez nich nie działały piąta warstwa (skała) ani mapy normalnych.
  - Efekt: dno z kamyków, piaszczysty pas przy wodzie, skała na stokach i szczytach, wypukłość gruntu z map normalnych.
  - Wzdłuż linii wody trawa przechodzi w piasek do 0,35 m nad wodą (teksel mapy ma 2,4 m).
- **Dalekie korony.** Zwykłe mipmapy uśredniały alfę, więc z odległością korony łysiały, a niższy próg alfy robił z nich czarne bloki. `CoverageMips` liczy każdy poziom mip tak, żeby przy progu wycięcia zostało tyle samo liści co w pełnej teksturze. Kolor liści rozlewa w przezroczyste tło (pull-push). Dalekie lasy mają teraz pełne, zielone korony.
- **Łąka bez trawy.** Karty trawy gry są rysowane przez `Graphics.RenderMeshInstanced` na materiale HDRP z tymi samymi mipmapami, w trzech odcieniach (zwykła, sucha, bujna) według szumu.
- **Puste dno.** Kamyki z warstwy terenu (patrz wyżej), kamienie, rośliny wynurzone i pływające.
- **Woda przy zachmurzeniu.** Cieńsza warstwa chmur o większym rozpraszaniu i jaśniejsze kolory rozpraszania wody. Woda jest teraz szaroołowiana zamiast czarnobrązowej.
- **Ogólnie za ciemno.** Więcej aerozoli w niebie, kompensacja ekspozycji +0,8 (noc +1,5).

Porównanie tych samych kamer przed i po: `img/prototyp_v1_v2.jpg`.

### Wyniki

- Rendery v2: `img/hdrp_<pora>.jpg` (8 kamer na arkusz).
- Porównanie z obecną grą: `img/porownanie_przed_po.jpg` (z v1). Kamera obecnej gry stoi na pomoście innej mapy, więc porównanie dotyczy wyglądu, nie tego samego kadru.
- Pełne PNG 1920x1080 leżą poza repozytorium: v2 w `X:\Gra\FishingSim-hdrp\build\hdrp\shots_final\`, v1 w `shots_all\`.
- Wydajność (RTX 3080, 1920x1080, TAA, wszystkie efekty włączone, 300 klatek, południe):
  - widok wędkarza: 14,4 ms (69 FPS), najgorsza klatka 15,9 ms (v1: 13,7 ms);
  - panorama: 16,2 ms (62 FPS), najgorsza 17,8 ms (v1: 15,6 ms);
  - bez lasu (tylko 1783 stare drzewa bez liści): ~6,5 ms (155 FPS).

  Las jest tu zwykłymi GameObjectami (8 tys. rendererów), nie instancjami jak w grze, więc w migracji ten koszt spadnie.

### Ocena (moja, na zrzutach)

Lepiej niż obecna gra:

- **Woda.** Fizyczne odbicia nieba i chmur, refrakcja z widocznym dnem przy brzegu, zielony podwodny widok z absorpcją. O świcie i o zachodzie odbite chmury i złote pasma wyglądają jak na zdjęciu.
- **Niebo i światło.** Physically Based Sky z mgiełką, chmury wolumetryczne oświetlone przez słońce (różowo-złote o zachodzie), mgła przy wodzie o świcie, noc z księżycem i jego odbiciem.
- **Bliskie liście.** Translucencja przy słońcu z tyłu, miękkie cienie i SSAO pod krzewami.
- **Model sprzętu i ryby.** Metal kołowrotka i drewno taboretu dobrze reagują na światło.

Po poprawkach v2 dno, plaża, skały w górach, dalekie lasy i trawa przy roślinności są poprawne (opis wyżej).

Nadal słabsze. To praca na etapy 3-4 i nie blokuje decyzji o migracji:

- **Dalekie wzgórza** są gładkie. Nie ma wrzosowisk, żlebów ani zmienności makro, które gra maluje w shaderze terenu. Skała w górach jest brązowa i jednolita.
- **Trawa** rośnie tylko w promieniu 55 m od jednej kamery i tylko na łące powyżej 0,6 m (zasada gry). Na brzegu przy wędkarzu jest jej mało.
- **Grążele** są w scenie, ale żadna kamera dobrze ich nie pokazuje.
- **Woda przy zachmurzeniu** jest poprawna, ale ciemna. Do strojenia razem z kolorami map.

**Wniosek:** HDRP daje to, czego Built-in nie dostanie tanio: wodę, niebo, chmury, mgłę i translucencję liści. Ma przy tym zapas wydajności na RTX 3080. Kosztem jest przepisanie warstwy renderowania (ROADMAP, etap 2). Po poprawkach v2 kadr jest spójny od dna po horyzont. Do „fotografii” brakuje jeszcze szczegółów dalekiego terenu i gęstszej roślinności (etapy 3-4).

### Licencje

Nic nowego. HDRP to Unity Companion License (część edytora). Tekstury Poly Haven (CC0), modele Meshy użytkownika i kamienie Poly Haven (CC0) są już w grze (CREDITS).

### Czego nie zrobiłem

- Główny projekt (`X:\Gra\FishingSim\unity`) nie został zmieniony ani przełączony na HDRP.
- Niczego nie kupowałem ani nie pobierałem poza tym, co już jest w repozytorium i w edytorze.

## Etap 2: gra na HDRP (w toku, gałąź graphics-overhaul)

Użytkownik: „Tak, migruj”. Gra (nie tylko prototyp) działa na HDRP 17.6 w worktree `X:\Gra\FishingSim-hdrp`. Mechanika i architektura są bez zmian. Główny folder i gałąź main nie są ruszane.

### Co zmieniono

- **Shadery.** 29 shaderów Built-in przepisano jako Shader Graph w `unity/Assets/Resources/Shaders/HD/`. Grafy generuje `tools/hdrp/shadergraphs.py`, a matematykę mają w plikach HLSL obok (FSCommon, FSLit, FSNature, FSTerrain, FSWater, FSWaves, FSModels, FSLine, FSUnlit). Stare shadery leżą w `unity/BuiltinShaders/`, poza Resources. Waves.cginc zostaje dla RippleSim.
- **Wygląd.** `Game/HdLook` tworzy globalny Volume i ustawia:
  - niebo Physically Based Sky z chmurami wolumetrycznymi;
  - mgłę wolumetryczną i ekspozycję automatyczną (histogram, kompensacja `lerp(2.3, 1.7, dzień)`);
  - tonemapping ACES, bloom, SSAO, SSR i cienie kontaktowe;
  - jednostki światła: słońce 120 000 lx, księżyc ≈ 0,3-0,5 lx, lampy w lumenach.

  DayCycle zmienia te ustawienia co godzinę i przy zmianie pogody. Przy skoku zegara ekspozycja przeskakuje od razu (`SnapExposure`), zamiast adaptować się sekundami.
- **Izolacja świateł.** HDRP nie ma `cullingMask` świateł. Studia (podgląd sprzętu, zdjęcia ikon) i światło na przedramionach działają przez warstwy renderowania: `HdLook.LightOnly`, `StudioRender`, `supportLightLayers`.
- **Warianty shaderów.** W trybie batch nie działa żaden potok renderowania, więc `Editor/HdrpProject.VariantMaterials` najpierw ustawia `Shader.globalRenderPipeline = "HDRenderPipeline"`. Potem zapisuje w `Resources/HDVariants` po jednym materiale na wariant, który gra tworzy w czasie działania: instancjonowany, dwustronny, wycinany, przezroczysty, z mapą AO dla glTFast. Bez tego build wycinał słowa kluczowe: woda znikała, a liście i trawa rysowały się jako kwadraty.
- **Ustawienia.** Wygładzanie krawędzi ma opcje: wyłączone / FXAA / SMAA / TAA.

### Stan (smoke run 3 i test światła)

- Dzień, świt z mgłą, złota godzina, wioska, łódź i woda wyglądają jak w Built-in. Niebo jest lepsze, a chmury są wolumetryczne. Średnie jasności kadrów zgadzają się z bazą (pomost 138 wobec 139, wioska 102 wobec 102).
- **Noc** w smoke run wychodziła czarna. Przyczyna: `DayCycle.SetWeatherNow` zerował zapamiętaną godzinę, więc skok zegara ze złotej godziny do nocy nie przełączał ekspozycji na natychmiastową. Oko adaptowało się kilka sekund. Teraz godzinę do przeskoku ekspozycji zapamiętuje osobne pole, a przeskok trwa 8 klatek. Po ustaleniu ekspozycji noc ma jasność zbliżoną do Built-in (średnio ~12 wobec ~11).
- **Podgląd sprzętu** (ekwipunek, sklep) i studia smoke były puste. Naprawione w `hdrp-studio`, scalone (notatki niżej).

### Równoległe sesje (gałęzie od graphics-overhaul)

- `hdrp-studio`: podgląd sprzętu i studia renderów na HDRP.
- `hdrp-water`: etap 3, woda HDRP sterowana wiatrem, kolorem mapy i zmętnieniem, zsynchronizowana z wysokością fal w kodzie.
- `hdrp-materials`: etap 5, materiały ryb (mokra skóra, łuski, oczy, płetwy) i sprzętu (anizotropowy metal, karbon, korek).
- `hdrp-terrain`: etap 4a, teren i brzeg (warstwy CC0 z repozytorium, wariacja makro, daleki teren jak w Godot, mokry brzeg).
- `hdrp-vegetation`: etap 4b, roślinność (transmisja liści, mipmapy z zachowanym pokryciem, gęstsza trawa, kora).
- `hdrp-quality`: etap 7, profile Low…Ultra/Photorealistic, DLSS/FSR, pomiary czasu klatki.

Zasady wspólne: gra uruchamiana tylko wtedy, gdy nie działa inna kopia Fishfold.exe (RTX 3080, 10 GB); jeden folder buildu na worktree (dysk X:); każda sesja ma swoje pliki; sesję, która skończyła pracę, scalam do graphics-overhaul i archiwizuję (decyzja użytkownika); main i release dopiero za zgodą.

## Etap 2: migracja gry na HDRP (notatki)

### Studia: podgląd sprzętu i zrzuty smoke (2026-12-08)

- Studia renderują warstwę 30 kamerą z `HdLook.Studio`, która widzi tylko Volume studia (EV 0, bez tonemappingu, niebo gradientowe). Światła działają przez rendering layers (bit 6).
- Profil studia wyłącza też to, co włącza domyślny profil HDRP: motion blur (0,5), SSR, SSGI, głębię ostrości, aberrację, ziarno i dystorsję. Motion blur rozmazywał zdjęcia po przeskoku kamery.
- Podgląd w ekwipunku, sklepie i dzienniku działa jak w Built-in. Zrzuty studia sprzętu i ryb też (img/studio_przed_po.jpg).
- Kontrola: `FISHSIM_SMOKE_ONLY=inventory,tackle,fish,plants`. Część `inventory` robi zrzuty ekwipunku, sklepu i dziennika, a `TacklePreview` zapisuje `preview_<model>.png`.
- Otwarte (shadery innych sesji): liście roślin w studiu są prześwietlone przez transmisję (FSNature), a nawój żyłki jest chłodniejszy niż w Built-in.

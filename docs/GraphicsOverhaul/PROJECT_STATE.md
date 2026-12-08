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

- **Noc po scaleniu gałęzi** znów była jasna jak dzień, ale tylko po otwarciu ekwipunku. Światła studia podglądu oświetlały świat (las i teren rysowane instancyjnie nie respektowały warstw świateł). Teraz świecą tylko w czasie renderu studia (`HdLook.StudioRender`).

### Równoległe sesje (gałęzie od graphics-overhaul; wszystkie poza dźwiękami scalone 2026-12-08)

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

## Etap 5: materiały ryb i sprzętu (HDRP, 2026-12-08, gałąź `claude/hdrp-materials-a7d94a`)

Ryby zostają malowane (obrazy Meshy), sprzęt ma swoje tekstury. Zmienia się tylko to, jak powierzchnia oddaje światło.

### Ryby (`FS/Fish`, `FSFishFrag` w `FSModels.hlsl`)

- Typ materiału HDRP Translucent (profil dyfuzji Foliage, cienki obiekt) z clear coat i dwustronnością.
- **Śluz:** clear coat w smugach (szum wzdłuż ciała). `_Wet` = 1 w wodzie; trzymana ryba schnie (`Fishing`: 0,18 + 0,82·e^(−t/50 s)). Sucha ryba traci lakier i połysk, skóra lekko szarzeje, najpierw na grzbiecie i płetwach.
- **Łuski:** wzór namalowany na obrazie zostaje. Relief z górnoprzepustowego filtra jasności obrazu idzie do normalnej, a błysk łusek (wyższa gładkość na jasnych krawędziach) idzie za tą normalną. Boki dostają trochę srebrnego połysku według koloru.
- **Płetwy:** mapa płetw liczona raz na gatunek z siatki Meshy (`FishAnatomy`: grubość ciała w osi X w siatce 128×96 w układzie ryby; cienkie = płetwa). Płetwy mają małą grubość i transmisję 0,85, więc słońce z tyłu prześwieca przez nie; ciało transmisji nie ma.
- **Oko:** pozycję i promień oka znajduje filtr dopasowany na obrazie skóry (ciemna źrenica w jaśniejszym pierścieniu, w przedniej części głowy). Tam shader stawia kopułę rogówki: normalna wypukła, clear coat 1, gładkość 0,93, więc oko łapie odblask nieba i słońca.

### Sprzęt (`FS/Tackle`, `FS/TackleTex`)

- Oba typu HDRP Anisotropy z clear coat. Kierunek rys liczony z osi części (`tk_round`: wokół osi obrotu, czyli jak ślady toczenia).
- Metal kołowrotka: obwodowe toczenie, anizotropia −0,6. Anodowane aluminium (kolorowy metal): drobniejsze rysy, −0,45, trochę bardziej matowe.
- Karbonowy blank: lakier (clear coat) na splocie z włókien wzdłuż blanku. Wersja matowa: bez lakieru, mocniejsza anizotropia.
- Korek: granulki, wypełniacz, pory i dziurki w normalnej, bez połysku. EVA: komórki pianki i „skórka pomarańczy”.
- Żyłka na szpuli: połysk i lakier żyłki mono, anizotropia wzdłuż zwojów. Plecionka: matowa, bez lakieru.
- Owijki przelotek i farba: lakier.

### Generowanie i warianty

- `tools/hdrp/shadergraphs.py`: nowe bloki `TangentWS` i `Anisotropy`, typy materiału `anisotropy` i `translucent` (`m_MaterialTypeMask`). Grafy Fish, Tackle i TackleTex wygenerowane na nowo.
- `HdrpProject.VariantMaterials`: tabela `Features` sprawdza przy buildzie, czy zapisane warianty mają słowa kluczowe (`_MATERIAL_FEATURE_TRANSMISSION`, `_ANISOTROPY`, `_CLEAR_COAT`, `_DOUBLESIDED_ON`). Brak = błąd w logu.
- `HdrpProject.CheckShaders` (FS/Fish, FS/Tackle, FS/TackleTex): 0 błędów.

### Sprawdzenie

- Build po scaleniu z graphics-overhaul (3c2c89e): 370 MB, 0 błędów. Smoke `catch,hands,tackle` (jakość 2): SMOKE OK. Wariant materiału bez słów kluczowych daje w logu `HDVARIANT ... missing`. Tak było w buildzie „przed”, w buildzie „po” tych błędów nie ma.
- Nowa część smoke `catch`: okoń, szczupak, karp i pstrąg trzymani na wędce o 12:00 (świeżo wyjęci i po 4 min w powietrzu) i o 18:12 pod słońce. Każda ujęcie ma też zbliżenie zza ryby (`*_close`). Dochodzą zbliżenia kołowrotka i blanku w dłoni (`gear_*`).
- „Przed” to ten sam build ze shaderami ryb i sprzętu z 6c13cfc, „po” to ten etap. Kadry są te same:
  - `img/etap5_ryby_przed_po.jpg`: mokry karp i szczupak mają smugi śluzu i błyski łusek, okoń pod słońce ma jaśniejsze, prześwitujące płetwy i odblask na oku;
  - `img/etap5_ryby_mokra_sucha.jpg`: ryba po 4 min w powietrzu jest matowa;
  - `img/etap5_sprzet_przed_po.jpg`: w dłoni różnica jest mała (pasma odblasku na metalu szpuli i korbki, połysk żyłki);
  - `img/etap5_studio_builtin_hdrp.jpg`: studio sprzętu Built-in obok HDRP.
- Zrzuty PNG leżą poza repozytorium: `build/before2`, `build/after2` w worktree tej gałęzi.

### Uwagi

- Zmiana jest celowo umiarkowana: ryby zostają „malowane”, bo użytkownik odrzucił ryby zbyt fotograficzne. Siłę efektów można zwiększyć w `FSFishFrag`: zasięg śluzu (`filmCover`), błysk (`glint`), transmisja płetw (0,85).
- Żyłka na szpuli była w HDRP chłodniejsza niż w Built-in (uwaga sesji studia). Mono ma teraz słabszy lakier (0,15) i lekko ocieplony kolor. Mały Hokuto w studiu nadal wygląda trochę chłodniej niż w Built-in.
- `FishAnatomy` znajduje oko na obrazie skóry. Promień rogówki jest ograniczony do 0,028 długości ryby, bo przy płoci, karpiu i kleniu filtr trafiał w górną granicę.
- Część gatunków bez modelu Meshy (np. pstrąg w tym buildzie) nie ma zbliżenia: kamera bierze model Meshy.

## Etap 7 (część 1): profile jakości i wydajność na HDRP (2026-12-08, sesja hdrp-quality)

### Presety

Sześć presetów (`Game/Settings`): Bardzo niska, Niska, Średnia, Wysoka, Ultra i nowy **Fotorealistyczna**. Preset ustawia każdą opcję, a każdą opcję można potem zmienić osobno („Własne”). Rozdzielczość 3D i zasięg widzenia są poza presetami, jak w grze Godot.

| Opcja | B. niska | Niska | Średnia | Wysoka | Ultra | Fotorealistyczna |
|---|---|---|---|---|---|---|
| Tekstury | 1K | 1K | 2K | 4K | 8K | 8K |
| Cienie słońca (mapa, zasięg, kaskady) | brak | 1024, 40 m, 1 | 2048, 70 m, 2 | 2048, 110 m, 4 | 4096, 160 m, 4 | 4096, 250 m, 4 |
| Cienie kontaktowe | – | – | – | normalne | wysokie | wysokie |
| AO (SSAO) | – | – | pół rozdz. | pół rozdz. | pełna rozdz. | pełna, 32 kroki |
| SSGI | – | – | – | – | pół rozdz. | pełna rozdz., 64 kroki |
| SSR | tylko niebo | tylko niebo | niskie | średnie | wysokie | 128 kroków |
| Mgła wolumetryczna | wył. | wył. | niska | średnia | wysoka | budżet 0,85, 128 m |
| Chmury (kroki, cienie) | 32/4 | 32/4 | 48/6 | 64/8 + cienie | 64/8 + cienie | 128/16 + cienie 512 |
| LOD bias | 0,7 | 1,0 | 1,4 | 2,0 | 2,5 | 3,5 |
| AA | brak | FXAA | SMAA | TAA | TAA (wysoka) | TAA (wysoka) |
| Roślinność | bez trawy | mało | średnio | dużo | dużo | dużo |

Poziomy „niska/średnia/wysoka” to tabele HDRP z assetu (Fog, SSAO, SSR, SSGI, Contact Shadows). „Maksymalne” to własne wartości komponentów (tryb Custom). Rozmiar mapy cieni słońca jest ustawiany na świetle (`RenderSettings.sun`), zasięg i kaskady w Volume.

### Rozdzielczość 3D i upscaling

- Opcja „Rozdzielczość 3D”: 100 (natywna), 85, 77, 67, 58, 50 %.
- `HdrpProject.Pipeline` włącza dynamiczną rozdzielczość: upscalery DLSS, potem FSR 2, a bez nich TAA Upscale. Mip bias idzie za rozdzielczością. DLSS i FSR 2 działają bez „optimal settings”, żeby procent z opcji obowiązywał.
- `HdLook.Ensure` podaje procent przez `DynamicResolutionHandler.SetDynamicResScaler`. `HdLook.Camera` włącza dynamiczną rozdzielczość tylko kamerom świata rysującym na ekran i tylko poniżej 100 %.
- DLSS pochodzi z wbudowanego modułu NVIDIA edytora (`com.unity.modules.nvidia`), FSR 2 z modułu AMD (`com.unity.modules.amd`). Oba są dodane do `Packages/manifest.json`, nic nie było pobierane. Build zawiera `nvngx_dlss.dll`, `NVUnityPlugin.dll` i `AMDUnityPlugin.dll`. Na RTX 3080 gra wykrywa DLSS i FSR 2 i używa DLSS.

### Pierwsze uruchomienie

`Settings.FirstStart`: zintegrowana grafika (Intel bez Arc, AMD „Radeon Graphics”/Vega, poniżej 2 GB pamięci) daje Niską i 67 % (FSR 2 / TAAU). Pozostałe karty dostają preset według VRAM: poniżej 4 GB Niska, poniżej 6 GB Średnia, poniżej 12 GB Wysoka (RTX 3080 10 GB), od 12 GB Ultra. Fotorealistyczna nigdy sama.

### Pomiary (smoke `FISHSIM_SMOKE_ONLY=quality`)

GPU: NVIDIA GeForce RTX 3080 (10053 MB, Direct3D11), CPU: Intel(R) Core(TM) i9-14900K, ekran 1920x1080, upscaler: DLSS, mapa jezioro, bezchmurnie 14:00, 300 klatek na widok, VSync i limit FPS wyłączone.

Czasy w ms: średnia klatka (FPS), najgorsza klatka, średni czas GPU.

| Preset | Pomost | najgorsza | GPU | Panorama | najgorsza | GPU | Ląd (las, wieś) | najgorsza | GPU |
|---|---|---|---|---|---|---|---|---|---|
| Bardzo niska | 6,5 ms (155 FPS) | 12,8 | 3,5 | 6,5 ms (155 FPS) | 6,7 | 3,4 | 6,4 ms (155 FPS) | 7,5 | 4,9 |
| Niska | 6,4 ms (155 FPS) | 8,6 | 6,1 | 6,5 ms (155 FPS) | 8,8 | 6,4 | 6,5 ms (155 FPS) | 8,9 | 5,9 |
| Średnia | 6,4 ms (155 FPS) | 10,6 | 6,5 | 6,5 ms (155 FPS) | 9,8 | 6,4 | 6,5 ms (154 FPS) | 10,2 | 6,4 |
| Wysoka | 6,6 ms (151 FPS) | 9,4 | 6,6 | 7,0 ms (143 FPS) | 9,9 | 7,0 | 7,9 ms (127 FPS) | 9,7 | 7,8 |
| Ultra | 11,0 ms (91 FPS) | 14,2 | 11,0 | 11,5 ms (87 FPS) | 15,2 | 11,5 | 16,3 ms (61 FPS) | 21,3 | 16,3 |
| Fotorealistyczna | 17,8 ms (56 FPS) | 22,8 | 17,8 | 19,2 ms (52 FPS) | 24,7 | 19,2 | 20,0 ms (50 FPS) | 26,8 | 20,0 |
| Wysoka 67 % DLSS | 6,5 ms (155 FPS) | 8,3 | 6,0 | 6,5 ms (155 FPS) | 8,2 | 6,1 | 6,5 ms (155 FPS) | 8,7 | 6,4 |
| Ultra 67 % DLSS | 6,5 ms (155 FPS) | 9,4 | 6,4 | 6,5 ms (153 FPS) | 12,4 | 6,5 | 9,6 ms (105 FPS) | 12,4 | 9,5 |

Wnioski:

- **Limit ~155 FPS.** Do presetu Wysoka średnia klatka stoi na 6,45 ms. GPU liczy wtedy 3,5-7,8 ms, a CPU (dłuższy z wątków głównego i renderującego) 1,7-3,3 ms. Gra nie ustawia limitu (VSync 0, targetFrameRate -1, ekran 144 Hz), więc to najpewniej limiter sterownika NVIDIA. Koszt presetu pokazuje kolumna GPU.
- **Koszt presetów (GPU, ląd z lasem):** B. niska 4,9 ms, Niska 5,9, Średnia 6,4, Wysoka 7,8, Ultra 16,3, Fotorealistyczna 20,0. Skok Wysoka → Ultra (+8,5 ms) to głównie SSGI, mapa cieni 4096 z zasięgiem 160 m i AO w pełnej rozdzielczości.
- **DLSS przy 67 %:** Ultra na lądzie 16,3 → 9,5 ms GPU (61 → 105 FPS), Wysoka 7,8 → 6,4 ms.
- **Pierwsze uruchomienie:** RTX 3080 10 GB dostaje Wysoką (127-151 FPS). Ultra trzyma 60 FPS na najcięższym widoku, Fotorealistyczna 50-56 FPS.
- **Najgorsze klatki** przy Wysokiej mieszczą się w 10 ms, przy Ultra w 21 ms, przy Fotorealistycznej w 27 ms.

Zrzuty (bezchmurnie, 14:00, mapa jezioro):

- `img/etap7_presety_pomost.jpg`: widok wędkarza;
- `img/etap7_presety_panorama.jpg`: jezioro, łódka (SSR od Średniej), góry;
- `img/etap7_presety_lad.jpg`: las i ścieżka (cienie, LOD dalekiego lasu).

Pełne PNG i ekrany ustawień (`gui_settings_graphics/lighting/effects/screen`, `_photo`) leżą w `build/smoke_quality2/` worktree `hdrp-quality` (poza repozytorium).

### Zmiany w kodzie

- `Game/Settings`: 6 presetów, nowe opcje (cienie kontaktowe, SSGI, jakość mgły, jakość chmur, szczegółowość modeli = LOD bias, rozdzielczość 3D) z zapisem w PlayerPrefs. Brakujące klucze biorą wartość z presetu. `FirstStart` wybiera preset na pierwsze uruchomienie. MSAA jest wyłączone (w HDRP to frame setting).
- `Game/HdLook`: `ApplySettings` przekłada opcje na Volume i mapę cieni słońca. `Camera` ustawia AA (jakość TAA/SMAA), dynamiczną rozdzielczość i DLSS/FSR 2. Przy wyłączonych cieniach kamera nie rysuje map cieni (frame settings). Volume ma teraz SSGI (`GlobalIllumination`).
- `Editor/HdrpProject.Pipeline`: dynamiczna rozdzielczość i upscalery, mapa cieni kierunkowych do 4096, PCF, `enableFrameTimingStats` (czasy GPU w smoke'u).
- `Game/GameRoot`: ustawienia mają 4 zakładki (Grafika, Oświetlenie, Efekty, Ekran). „Miękkie cienie” zniknęły, bo HDRP zawsze filtruje cienie (PCF). Klucz zapisu został.
- `Game/PostFx`: o własnych frame settings kamery decyduje `HdLook.Camera`.
- `Game/Smoke.Quality.cs` (nowa część `quality`), a w `Smoke.cs` zakładki zrzutów `gui_settings_*` i limit czasu.

### Do zrobienia

- Tekstury modeli (Meshy 4K, glTFast) nie słuchają jeszcze opcji Tekstury: ograniczenie jest tylko dla tekstur malowanych i zdjęć. Na kartach 4 GB warto to dodać przy ładowaniu modeli (ModelLibrary).
- Na widoku lądu z pomostu nie ma trawy nawet przy „dużo”. Do sprawdzenia w sesji roślinności.
- Pomiary na słabszych kartach (zintegrowana, GTX 1060) i w pełnym ekranie.

## Etap 4a: teren i brzeg na HDRP (2026-12-08, gałąź claude/hdrp-terrain-b7c306)

Teren mapy (FS/Terrain, `FSTerrain.hlsl`) i ląd poza mapą (FS/Backdrop, `Backdrop.cs`) w HDRP. Rodzaje gruntu w rozgrywce (kopanie, zbieranie) się nie zmieniły: liczy je nadal `Lake.GroundAt`, shader tylko rysuje.

### Co się zmieniło

- **Warstwy zdjęć z PBR.** Wyjście shadera ma teraz także okluzję (z wysokości w alfie zdjęcia: zagłębienia ciemniejsze). Skała jest chłodniejsza i mniej nasycona, ma zacieki i mech. Łąka ma plamy (przesuszone i bujniejsze) w dwóch skalach i łagodne pofalowanie przez nachylenie normalnej, przeciw powtarzaniu się kafla.
- **Daleki wygląd jak w Godocie.** Wspólne funkcje `Land*` w `FSTerrain.hlsl`: ciemny, cętkowany baldachim lasu (świerk i liściaste), oliwkowe wrzosowiska i łąki z kępami drzew, chłodna szara skała z żlebami wzdłuż spadku, warstwami i wrzosem na półkach, śnieg zsuwający się ze stromizn. Teren mapy przechodzi w ten wygląd między 90 a 280 m.
- **Tło (Backdrop).** Siatka niesie udziały gruntu (uv0: las, skała, śnieg, wrzos; uv1.x: woda), a FS/Backdrop rysuje je tymi samymi funkcjami (`FSLandFrag`). Skała z daleka bierze ziarno zdjęcia rock_face_04. Rzeźba z szumu jest wygaszana, gdy wzór jest mniejszy niż kilka pikseli (`LandResolved`), bo inaczej skos z pochodnych ekranu robił „schodki”.
- **Brzeg.** Mokry, ciemniejszy i bardziej błyszczący pas nad wodą (szerszy na porowatym gruncie), ciemna linia wyrzuconych szczątków nad linią wody, po deszczu (`_Wetness`) grunt nasiąka zależnie od porowatości, a w płaskich zagłębieniach stoją kałuże.
- **Decale HDRP** (`Game/GroundDecals.cs`): rozdeptane mokre błoto przy pomoście (albo, na mapie bez pomostu, przy miejscu startu wędkarza), ślad butów w górę brzegu (malowany, z mapą normalnych) i plamy liści na leśnym gruncie w promieniu 6-18 m. Zdjęcia CC0 z repozytorium (forest_ground_04, forest_leaves_02) z postrzępioną krawędzią. Szablon materiału `HDVariants/GroundDecal` robi `HdrpProject.VariantMaterials` (z zastępczymi teksturami, bo bez nich HDRP zdejmuje słowa kluczowe `_COLORMAP`/`_NORMALMAP`). Obrazy decali są malowane raz i trzymane w texcache: zdjęcia mają 8K, a ich dekodowanie wydłużało wczytanie mapy o 5,7 s. Z cache etap „water and pier” trwa 0,36 s (wcześniej 0,34 s).
- Smoke: część `terrain` (`FISHSIM_SMOKE_ONLY=terrain`): pier, dawn, golden_a/b, terrain_bank, terrain_far, terrain_pierfoot (decale), terrain_bank_rain, menu10, menu17.

### Wyniki

Porównania (Built-in, HDRP przed, HDRP po): img/teren_menu17.jpg, img/teren_golden_b.jpg, img/teren_dawn.jpg. Brzeg z decalami, po deszczu i na sucho: img/teren_decale.jpg.

- Dalekie wzgórza: zamiast gładkiego trawnika jest cętkowany las, szara skała z żlebami i wrzos. Najlepiej widać to w kadrach menu i o świcie.
- Brzeg o zachodzie: mokry pas i linia szczątków są widoczne, grunt ma okluzję w zagłębieniach.
- Pułapki HDRP przy decalach: projektor trzeba włączać dopiero po przypisaniu materiału, a „Global Opacity” (`_DecalBlend`) ma domyślnie 0,5.

### Czego nie zrobiłem

- Na krawędziach dalekich klifów zostały drobne kanciaste plamy. To raczej rozdzielczość siatki tła (udziały gruntu interpolowane między wierzchołkami) niż shader.
- Na zrzucie golden_b „przed” były karty trawy, których „po” nie ma. To nie wynika z moich zmian (trawa należy do sesji roślinności).
- Nie mierzyłem FPS (zmiany są w shaderach terenu, dodatkowe próbki szumu są tanie). Do sprawdzenia F11 na RTX 3080.

## Etap 4b: roślinność na HDRP (2026-12-08, sesja hdrp-vegetation)

### Co zmieniono

- Liście przepuszczają światło. Grafy roślinności (Foliage, PlantLeaf, GrassCard, Plant) mają typ Translucent z profilem dyfuzji Foliage. Grubość zależy od głębokości w koronie: `Forest.CrownDepth` zapisuje w UV1 każdego liścia modeli Meshy, jak głęboko leży w koronie (powłoka korony z 16×8 kierunków), i odgina normalne na zewnątrz korony. FS/PlantLeaf przyciemnia, zasłania (AO) i pogrubia liście w środku, więc pod słońce świeci tylko zewnętrzna warstwa. Igły (sosna, świerk, jałowiec) mają głębokość co najmniej 0,3 i słabsze odgięcie normalnych, bo przy grubości liścia bliskie sosny świeciły blado szaro. Liście korony kartowej (FS/Foliage) biorą grubość z cienia korony.
- Okluzja odblasku (custom specular occlusion = AO²) na liściach, trawie i krzewach. Kora (PlantBark) dostała AO w szczelinach z jasności zdjęcia.
- Mipy kart zachowują pokrycie (`Game/CoverageMips`, przeniesione z prototypu). Każdy mniejszy poziom ma skalowaną alfę, tak by tyle samo tekseli przechodziło test alfy. Kolor jest wciągany w przezroczyste tło (pull-push). Używają ich atlasy liści ze zdjęć, karty trawy i malowane atlasy LeafPainter (który nie kompresuje już na głównym wątku). `TexCache.Encode/Picture` przyjmują próg cięcia, klucz pamięci podręcznej ma `_covNN`.
- Jeden wiatr. Podmuchy idą pasami wzdłuż `_WaterDir` z siłą `_FoliageWind` dla trawy, trzcin, koron i modeli roślin. Kora i liście modelu kołyszą się razem (`fs_plantSway`). Trawa gnie się w przestrzeni świata (wcześniej każda kępa we własnym układzie, w różne strony).
- Normalne kępy trawy w górę i na zewnątrz, więc łąka nie ma już czarnych kart pod słońce.
- Gęstsza łąka: na Średnich i wyżej każda komórka w promieniu 15 m od wędkarza ma drugą kępę (~6 tys. kęp, ~36 tys. trójkątów więcej).
- Gęstszy brzeg: o 30 % więcej trzcin, o 60 % sitowia i o 50 % kosaćców, z osobnego strumienia losowego, więc łany zielska i zatopione gałęzie zostają na swoich miejscach.
- Smoke `FISHSIM_SMOKE_ONLY=vegetation`: dąb i brzoza pod słońce i ze słońcem o złotej godzinie i w południe, łąka na starcie. Część przełącza grę na Wysoką, bo smoke startuje na Bardzo niskiej (Rośliny 0 = brak trawy).

### Wydajność (RTX 3080, 1920×1080, smoke `perf`, ląd z lasem)

| | wszystko | bez lasu | las tylko modele | trójkąty |
|---|---|---|---|---|
| przed 4b (bad2c3b) | 12,2 ms | 10,4 ms | – | 20,94 M |
| etap 4b, build 2 | 10,7 ms | 8,4 ms | 9,9 ms | 19,89 M |
| etap 4b, build 3 | 11,8 ms | 9,4 ms | – | 19,93 M |

Buildy różnią się też scalonymi profilami jakości, a dwa przebiegi tego samego kodu różnią się o ~1 ms, więc porównanie jest przybliżone. Roślinność nie podniosła czasu klatki.

### Zrzuty

- docs/GraphicsOverhaul/img/etap4b_drzewa_dab.jpg, etap4b_drzewa_brzoza.jpg: Godot, HDRP smoke_game3, HDRP przed 4b i etap 4b obok siebie (smoke `trees`).
- docs/GraphicsOverhaul/img/etap4b_pod_slonce.jpg: korony pod słońce i ze słońcem (smoke `vegetation`).
- docs/GraphicsOverhaul/img/etap4b_laka.jpg: łąka na starcie na Wysokiej.

### Do zrobienia

- Łąka jest plackami. GrassField sadzi kępy tylko tam, gdzie `Lake.ColorAt` jest zielony (G > 1,02 R i G > B) i GroundAt to trawa. Na brzegu przy starcie zielony teren (graf Terrain) często nie ma kęp. Filtr trzeba uzgodnić z kolorami terenu z sesji hdrp-terrain.
- Smoke startuje na Bardzo niskiej (Rośliny 0), więc zrzuty `trees` i `perf` nie mają trawy. Część `vegetation` przełącza na Wysoką.

### Styk z innymi pracami

- Codex ma niezatwierdzoną pracę nad korą w głównym folderze (Forest.cs: SetPlantBark/BarkPicture, Plant(); Plants.cs; PlantBark; assets/textures/tree_bark). W korze dodałem tylko AO (`FSPlantBarkFrag`, wyjście occlusion) i wspólne kołysanie (`fs_plantSway`, `FSPlantBarkVert`). W Forest.cs zmieniłem Load (próg pokrycia), CrownDepth, GrassField i Shore. Przy scalaniu konflikt możliwy tylko w okolicy Plant()/ładowania liści.
- `tools/hdrp/shadergraphs.py` jest wspólny: zmieniłem wpisy Plant, Foliage, GrassCard, PlantLeaf, PlantBark i wybór trybu okluzji odblasku (Custom, gdy fragment ma wyjście SpecularOcclusion).

## Etap 3: woda (2026-12-08, sesja hdrp-water)

### Wybór: własna woda zamiast HDRP WaterSurface

Zostaje przeniesiona woda gry (`Waves.cs` + `FSWater.hlsl`, graf Water), a dookoła niej doszły dodatki HDRP. Powód: rozgrywka czyta wysokość wody w wielu miejscach (spławik, łódź, żyłka, rośliny na wodzie, kręgi, deszcz, symulacja RippleSim). `Waves.HeightAt` to dokładnie te same fale co w shaderze: to samo widmo, ta sama mapa fal i globalne parametry co klatkę. Spławik i łódź siedzą więc dokładnie na rysowanej wodzie. Na smoke'u kadłub ma y -0,084 przy wodzie -0,004 pod nim, czyli zanurzenie jak w Built-in.

HDRP WaterSurface ma własne widmo FFT na GPU. Wysokość dla kodu dawałby asynchroniczny odczyt z GPU (opóźniony o klatki) albo CPU-simulation (osobny koszt). Wszystko, co pływa, trzeba by przepiąć, a kręgi i deszcz przenieść na deformery. Ryzyko dla mechaniki jest duże, a zysk wizualny mały wobec tego, co dają dodatki poniżej.

Kierunek fal zostaje stały na mapę (`Waves.Direction`). Obracanie go za wiatrem przeciągałoby grzbiety po całym jeziorze wokół środka mapy. Siła fal idzie za wiatrem pogody (`DayCycle` → `Waves.Wind`, jak dotąd).

### Co doszło

- **Odbicie planarne** (`Game/WaterLook`): `PlanarReflectionProbe` na płaszczyźnie spoczynku wody (y = 0) idzie za kamerą.
  - Zasięg 14 km, bez warstwy wody, rąk i studia. W odbiciu nie ma SSAO, SSR, SSGI, cieni kontaktowych ani map cieni słońca, a LOD jest ×0,5.
  - W jeziorze widać teraz góry, brzegi, pomost i łódź. Wcześniej daleka woda była szarą poświatą nieba: SSR nie widzi tego, co poza ekranem, a sonda nieba nie ma lądu.
  - Rozdzielczość zależy od ustawienia „Odbicia”: wyłączone do Średniej, Wysoka 512, Ultra 1024, Fotorealistyczna 2048.
  - Pułapka: komponent dodany do nieaktywnego obiektu robi Awake (migrację ustawień HDRP) dopiero przy włączeniu i kasuje wszystko, co ustawiono wcześniej. Sonda zostawała wtedy bakowana i nic nie renderowała.
- **Widok pod wodą**: gdy kamera jest pod `Waves.HeightAt`, włącza się custom pass (`Resources/Shaders/Underwater.shader`, przed post-processem).
  - Pass kopiuje kolor kamery i pochłania go po drodze przez wodę: kolor i przejrzystość mapy (`LocationData`), zmętnienie. Działa też rozpraszanie, jaśniejsze ku górze i ciemniejsze z głębokością, oraz szerokie, wolno falujące smugi światła.
  - Tylne ściany wody (graf dwustronny) rysują okno Snella i całkowite wewnętrzne odbicie: `wa_below` w `FSWater.hlsl`.
  - Spławik albo kamera pod wodą widzą to samo.
- **Zmętnienie**: `DayCycle.Murk` krokiem `Core/Methods/Turbidity` (deszcz mąci, potem opada). Na start mapy z deszczem jest 0,5.
  - Wpływa na `_Murk` wody: mocniejsze pochłanianie, brązowo-oliwkowy kolor.
  - Wpływa na widoczność ryb (`Swimmers.Clarity`).
  - Wpływa na widok pod wodą.
  - Zasady brań nadal liczą przejrzystość mapy (osobna sprawa na później).
- **Deszcz na wodzie**: kręgi kropel w dwóch skalach (`wa_rain` w `FSWater.hlsl`). Gasną z odległością i z rozmiarem piksela, więc daleko nie migoczą.
- **Daleka woda**: szorstkość zależy od wiatru (0,06 + 0,1 × wiatr) zamiast stałego minimum 0,24. Przy spokojnej pogodzie lustro jest wyraźne.
- **Kaustyki na dnie** (`FSCaustics.hlsl`, wywołanie w `FSTerrain.hlsl`): sieć spada wzdłuż załamanego słońca, ostrzejsza w ciszy, z lekkim rozszczepieniem barw, tylko w słońcu. Tekstura `ProcTextures.Caustics` ma szersze pasma (cienkie linie znikały w mipmapach). **Na zrzutach nadal ich wyraźnie nie widać** na kamienistym dnie: do sprawdzenia w grze.
- Smoke: część `water` (`FISHSIM_SMOKE_ONLY=water`, także w pełnym przebiegu).
  - Zrzuty: pomost w południe, o świcie, w złotej godzinie, przy zachmurzeniu, w deszczu i przy zmętnieniu; płycizna, brzeg, łódź; pod wodą (w górę, dno, świt); spławik nad i pod wodą.
  - Pomiary klatek dla każdego ustawienia odbić i zapis wysokości łodzi.
  - Uwaga: w `FISHSIM_SMOKE_ONLY` teren powstaje przed warstwami zdjęciowymi i dostaje zastępczy `FS/Lit` (bez kaustyk i kamieni). Porównania robić z pełnego przebiegu.
  - Worktree potrzebuje junction `unity/Assets/StreamingAssets/Textures` i `Models` do głównego folderu (są w .gitignore), inaczej build nie ma zdjęć ani modeli.

### Wyniki

- Pełny smoke: SMOKE OK.
- Porównanie z bazą Built-in i etapem 2 (te same kadry): `img/etap3_woda_przed_po.jpg`. Nowe ujęcia wody: `img/etap3_woda_nowe.jpg`.
- Czas GPU na pomoście (RTX 3080, 1080p, preset Wysoka, bez vsync): odbicia wyłączone 5,6 ms; Wysoka (lustro 512) 6,5 ms, czyli +0,9 ms; Ultra (1024 i SSR 32 kroki) 7,3 ms; Fotorealistyczna (2048 i SSR 48 kroków) 9,9 ms. Odbicie renderuje scenę drugi raz bez map cieni słońca i z LOD ×0,5 (z cieniami 512 kosztowało +2,2 ms). Klatka i tak stoi na ~155 FPS (zewnętrzny limit, jak w etapie 7).
- Po scaleniu graphics-overhaul 9f6d603 (gęstsza roślinność, która też trafia do odbicia): wyłączone 6,1 ms, Wysoka 7,4 ms (+1,4 ms), Ultra 7,9 ms, Fotorealistyczna 10,1 ms. Pełny smoke: SMOKE OK.

### Czego nie zrobiłem

- Kaustyki nie są potwierdzone na zrzutach (patrz wyżej).
- Zmętnienie nie zmienia zasad brań (kolor przynęty, widoczność żyłki). Gra liczy je z przejrzystości mapy, jak w Built-in. Zmiana zasad to decyzja użytkownika.
- Piana i rozbryzgi wokół spławika przy braniu zostały takie jak były.
- O świcie w odbiciu widać ostrą pionową krawędź pasma mgły (`DayCycle`, mist banks). Do poprawy: ominąć mgłę w lustrze albo rozmyć krawędzie pasm.

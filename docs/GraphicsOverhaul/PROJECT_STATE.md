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

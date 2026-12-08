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
  - drzewa i krzewy gry (`Forest.Plant`: drewno Meshy i fotografowane liście z atlasu, komórki atlasu przeniesione z shadera do UV) na materiałach HDRP: 4083 drzewa do 900 m, dalej co czwarte pole siatki, a dalsze korony z niższym progiem alfy;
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

### Wyniki

- Rendery: `img/hdrp_<pora>.jpg` (8 kamer na arkusz), porównanie z obecną grą `img/porownanie_przed_po.jpg`. Kamera obecnej gry stoi na pomoście innej mapy, więc porównanie dotyczy wyglądu, nie tego samego kadru. Pełne PNG 1920x1080 leżą w `X:\Gra\FishingSim-hdrp\build\hdrp\shots_all\` (poza repozytorium).
- Wydajność (RTX 3080, 1920x1080, TAA, wszystkie efekty włączone, 300 klatek, południe):
  - widok wędkarza: 13,7 ms (73 FPS), najgorsza klatka 15,0 ms;
  - panorama: 15,6 ms (64 FPS), najgorsza 17,4 ms;
  - bez lasu (tylko 1783 stare drzewa bez liści): ~6,5 ms (155 FPS).

  Las jest tu zwykłymi GameObjectami (8 tys. rendererów), nie instancjami jak w grze, więc w migracji ten koszt spadnie.

### Ocena (moja, na zrzutach)

Lepiej niż obecna gra:

- **Woda.** Fizyczne odbicia nieba i chmur, refrakcja z widocznym dnem przy brzegu, zielony podwodny widok z absorpcją. O świcie i o zachodzie odbite chmury i złote pasma wyglądają jak na zdjęciu.
- **Niebo i światło.** Physically Based Sky z mgiełką, chmury wolumetryczne oświetlone przez słońce (różowo-złote o zachodzie), mgła przy wodzie o świcie, noc z księżycem i jego odbiciem.
- **Bliskie liście.** Translucencja przy słońcu z tyłu, miękkie cienie i SSAO pod krzewami.
- **Model sprzętu i ryby.** Metal kołowrotka i drewno taboretu dobrze reagują na światło.

Słabsze lub gorsze:

- **Dalekie korony** (powyżej 90 m) to płaskie żółtozielone plamy. Na fotografię potrzebny jest prawdziwy LOD (imposter) zamiast obniżonego progu alfy.
- **Wzgórza** są gładkie, jednolicie zielone, bez trawy, krzewów i odcieni. Obecna gra ma tu więcej szczegółów (kępy, wrzosowiska, skały w żlebach). To jest do zrobienia w etapie 4.
- **Woda przy zachmurzeniu** jest za ciemna, prawie czarnobrązowa: kolor rozpraszania trzeba stroić z mapą.
- **Pod wodą** jest jedna płaszczyzna ściółki. Gra ma kamyki, rośliny wodne i drewno, w prototypie ich nie ma.
- **Brak trawy na łące.** GrassCard gry działa tylko na Built-in.

**Wniosek:** HDRP daje to, czego Built-in nie dostanie tanio: wodę, niebo, chmury, mgłę i translucencję liści. Ma przy tym zapas wydajności na RTX 3080. Kosztem jest przepisanie warstwy renderowania (ROADMAP, etap 2). Prototyp nie jest jeszcze „fotograficzny” w całym kadrze: dalekie drzewa, łąki i dno wymagają pracy z etapów 3-4.

### Licencje

Nic nowego. HDRP to Unity Companion License (część edytora). Tekstury Poly Haven (CC0), modele Meshy użytkownika i kamienie Poly Haven (CC0) są już w grze (CREDITS).

### Czego nie zrobiłem

- Główny projekt (`X:\Gra\FishingSim\unity`) nie został zmieniony ani przełączony na HDRP.
- Niczego nie kupowałem ani nie pobierałem poza tym, co już jest w repozytorium i w edytorze.

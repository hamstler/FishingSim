# Project Precision: solver fabryki klipów wędkarza na GPU

Stan na 2026-12-11, spec `tools/angler_factory/specs/angler_anim_v06.json` (15 klipów), kod jak w 34240c4 plus
`tools/angler_factory/anim_gpu.py` i `anim_triton.py`. Karta RTX 3080 (10 GB), PyTorch 2.11 cu128 i triton-windows
3.7.1 w `build/venv`.

**Wynik: tryb `--device cuda` daje te same klipy co CPU (QA: 0 FAIL, wszystkie 1138 liczb `anim_qa.json` identyczne,
wędka 0,0 mm, stawy 0,02° = rozdzielczość zapisu float32) i z jądrami Triton liczy 15 klipów 6,9× szybciej (suma
czasów klipów 12 152 s -> 1 760 s; cały przebieg przy 5 procesach naraz 2 782 s -> 371 s, 7,5×).** Rzuty, które
dominują czas, przyspieszają 6,8-11,7×; krótkie klipy 1,7-2,7×. Bez Tritona (same jądra PyTorch, wersja z 9ffb701)
było 3,1× (3 957 s) i 3,4× (822 s).

## Jak uruchomić

    python -I tools/angler_factory/anim_build.py SPEC OUT --device cuda [...]          # fabryka z GPU
    python -I tools/angler_factory/anim_gpu.py SPEC OUT --selftest CLIP --frames N       # GPU kontra CPU, klatka po klatce
    python -I tools/angler_factory/anim_bench.py SPEC OUT --device cpu|cuda --par 5      # pomiar 15 klipów + QA
    python -I tools/angler_factory/anim_bench.py --compare OUT_CPU OUT_CUDA --md plik.md  # tabela porównania

Jądra Triton wymagają pakietu `triton-windows` w wersji pasującej do PyTorch (torch 2.11 -> `triton-windows<3.8`,
zainstalowany 2026-12-11 za zgodą użytkownika). Pierwsze użycie każdego wariantu jądra kompiluje go (kilka do
kilkudziesięciu sekund na wariant, razem kilka minut na całą spec); skompilowane jądra leżą w `~/.triton/cache`
i kolejne przebiegi biorą je stamtąd. Bez Tritona `anim_gpu` wypisuje to w logu i liczy jądrami PyTorch.

`--device cpu` zostaje domyślne i jest wzorcem. Bez CUDA (`torch.cuda.is_available()` fałszywe albo brak PyTorch)
`--device cuda` wypisuje ostrzeżenie i liczy na CPU. Zmiany w `anim_build.py`: flaga `--device` i podmiana klasy
Buildera (9 linii); `bake_parallel` przekazuje flagę procesom wypieku.

## Gdzie szedł czas (cProfile, CPU)

- Rozwiązywanie póz (Nelder-Mead na klatkach kluczowych): 80-97 % w `Builder.best_pole` (obrót łokcia wokół osi
  bark-nadgarstek: siatka 9 lub 48 kątów, potem 16 kroków wyszukiwania trójdzielnego, 41 skalarnych wywołań kosztu
  po ~0,5 ms na rękę i klatkę, z czego dużo to scipy `Rotation.from_matrix`). W klipach, w których lewa dłoń trzyma
  dolnik, `Builder.butt_roll` woła `best_pole` 39 razy na klatkę: `cast_overhead_p70` 2 946 s, z tego 2 658 s
  w `butt_roll`.
- Wypiek klipów z ruchomą lewą dłonią (`drag_*`, `bail_close_hand`): prześwit dłoni od powierzchni wędki
  i kołowrotka (`Obstacles.signed` -> `Surface.signed`: KD-drzewo k=10, ponowienie k=80, liczby uzwojenia).

## Co liczy GPU (`anim_gpu.py`)

- `best_pole`: siatka kątów jako jedna partia, potem **to samo wyszukiwanie trójdzielne co na CPU, z tymi samymi
  liczbami**: `ternary_round` liczy naraz wszystkie punkty, które może odwiedzić kolejnych 8 kroków (510 kątów, każdy
  z przedziału rodzica tym samym wyrażeniem co w pętli CPU), i dopiero potem idzie ścieżką porównań. 16 kroków
  sekwencyjnych to 2 partie. Koszt liczony wyraz po wyrazie jak na CPU, w float64. Najbliższy punkt tułowia/wędki to
  iloczyn macierzy float32 (współrzędne od środka zbioru) dla dwóch kandydatów, bliższy w float64. Całe
  wyszukiwanie to jedno odtworzenie grafu CUDA z jedną kopią na kartę.
- **Jądra Triton (`anim_triton.py`, domyślnie, gdy Triton jest zainstalowany).** To samo dokładne wyszukiwanie co
  wyżej, ale całe w 5-9 jądrach zamiast ~900: siatka kątów (jedno jądro), każda runda drzewa (punkty drzewa liczone
  w jądrze z przedziału, ich koszty) i wybór ścieżki porównań (drugie jądro), na końcu kąt i jego koszt. Koszt jest
  wyraz po wyrazie ten sam, jeden wątek liczy jeden kąt w float64; dzielenia poprawnie zaokrąglane (`div_rn`, jak
  numpy; PyTorch dzieli przez skalar mnożąc przez odwrotność), bez łączenia mnożeń z dodawaniem (FMA), stałe
  z bufora float64 (Triton przekazuje liczby z Pythona jako float32). Najbliższy punkt tułowia (2 401 punktów)
  i wędki (1 601) to dwa najbliższe kandydaty w float32 (trzymane na kolumnę, bez redukcji w pętli), bliższy
  w float64, jak wcześniej. Głębokość drzewa zależy od liczby klatek w partii (`ANIM_GPU_FUSED_TREE` = 2048 kątów):
  jedna klatka 8 + 8 kroków, 19-62 obrotów dłoni 4 × 4 kroki (przy 8 krokach partia 62 obrotów liczyłaby 40× więcej
  kątów i była 7× wolniejsza). Na jedno wyszukiwanie łokcia ~0,6-0,8 ms (jądra PyTorch 2,3 ms), na `butt_roll`
  ~4 ms (15,6 ms).
- `butt_roll`: siatka obrotów co 10° jako partia (każdy obrót z własnym wyszukiwaniem łokcia), potem 10 kroków
  trójdzielnych po obrocie, po 5 na partię (62 obroty).
- Powierzchnie wędki i kołowrotka (`GpuObstacles` + `TriStore`): wszystkie trójkąty w jednym magazynie, k
  najbliższych środków trójkątów, dokładna odległość punkt-trójkąt i zasady znaku jak na CPU w float64, ponowienie
  k=80 i odwrócenie przez liczbę uzwojenia na tych samych punktach co CPU. Ta sama odległość ze znakiem z dokładnością
  1e-14 m i ten sam najbliższy element. Wypiek `drag_tighten` (rozwiązania z pamięci): 268 s -> 43 s.

Selftest (`fight_hold`, `cast_overhead_p70`), jądra PyTorch i Triton: obrót łokcia 0,0000°, koszt różni się
o 1e-13, obrót dłoni 0,000°.
Pozy z Neldera-Meada są równe CPU do zapisanych cyfr, więc pamięć póz (`pose_solve`) jest wspólna z CPU.

## Pomiar: 15 klipów, CPU kontra CUDA

5 procesów naraz (`--par 5`, jeden klip na proces), `OMP_NUM_THREADS=1`, przez kolejkę ciężkich zadań; maszyna była
w tym czasie obciążona przez sesję angler-game (~77 % CPU, ~44 procesy Pythona), więc czasy CPU są zawyżone
podobnie dla obu trybów (czas procesora jest bliski czasowi ściennemu: każdy proces miał swój rdzeń). Uchwyty
(`grips.npz`) wzięte z `v06r8` w obu przebiegach. Odchylenie: największa różnica obrotu stawu (°, ze `frames.npz`,
liczona przez arccos z danych float32, więc 0,02° to szum zapisu) i położenia wędki (mm) w całym klipie.

| klip | CPU s | CUDA Triton s | × | odchyl. ° / mm | CUDA PyTorch s | × | odchyl. ° / mm | CUDA próbkowane s | × | odchyl. ° / mm |
|---|---|---|---|---|---|---|---|---|---|---|
| hold_idle | 94 | 34 | 2,7 | 0,02 / 0,0 | 74 | 1,3 | 0,02 / 0,0 | 41 | 2,3 | 0,18 / 0,2 |
| reel_loop | 81 | 30 | 2,7 | 0,02 / 0,0 | 64 | 1,3 | 0,02 / 0,0 | 35 | 2,3 | 0,18 / 0,3 |
| cast_prep | 2 228 | 328 | 6,8 | 0,02 / 0,0 | 763 | 2,9 | 0,02 / 0,0 | 383 | 5,8 | 13,33 / 7,1 |
| cast_overhead_p35 | 1 999 | 177 | 11,3 | 0,02 / 0,0 | 523 | 3,8 | 0,02 / 0,0 | 221 | 9,0 | 6,45 / 4,2 |
| cast_overhead_p70 | 1 986 | 184 | 10,8 | 0,02 / 0,0 | 531 | 3,7 | 0,02 / 0,0 | 240 | 8,3 | 8,87 / 4,8 |
| cast_overhead_p100 | 1 934 | 166 | 11,7 | 0,02 / 0,0 | 504 | 3,8 | 0,02 / 0,0 | 213 | 9,1 | 1,76 / 4,8 |
| cast_side_p70 | 2 686 | 277 | 9,7 | 0,02 / 0,0 | 699 | 3,8 | 0,02 / 0,0 | 342 | 7,8 | 18,18 / 34,1 |
| bail_close_hand | 194 | 112 | 1,7 | 0,02 / 0,0 | 155 | 1,3 | 0,02 / 0,0 | 116 | 1,7 | 0,09 / 0,2 |
| bail_close_crank | 30 | 15 | 2,0 | 0,02 / 0,0 | 26 | 1,1 | 0,02 / 0,0 | 15 | 2,0 | 0,05 / 0,1 |
| drag_tighten | 277 | 146 | 1,9 | 0,02 / 0,0 | 193 | 1,4 | 0,02 / 0,0 | 155 | 1,8 | 0,15 / 0,2 |
| drag_loosen | 311 | 151 | 2,1 | 0,02 / 0,0 | 209 | 1,5 | 0,02 / 0,0 | 160 | 1,9 | 0,15 / 0,2 |
| strike | 54 | 27 | 2,0 | 0,02 / 0,0 | 52 | 1,0 | 0,02 / 0,0 | 32 | 1,7 | 0,10 / 0,2 |
| fight_hold | 104 | 41 | 2,6 | 0,02 / 0,0 | 67 | 1,6 | 0,02 / 0,0 | 46 | 2,2 | 179,86 / 98,8 |
| fight_pump | 128 | 48 | 2,7 | 0,02 / 0,0 | 65 | 2,0 | 0,02 / 0,0 | 49 | 2,6 | 0,78 / 0,6 |
| land_hand | 45 | 24 | 1,9 | 0,02 / 0,0 | 32 | 1,4 | 0,02 / 0,0 | 29 | 1,6 | 177,48 / 98,8 |
| **suma** | **12 152** | **1 760** | **6,9** | | 3 957 | 3,1 | | 2 078 | 5,8 | |
| przebieg (ścienny) | 2 782 | 371 | 7,5 | | 822 | 3,4 | | 435 | 6,4 | |
| QA | 0 FAIL | 0 FAIL | | | 0 FAIL | | | 4 FAIL | | |

Kolumna Triton jest z przebiegu z gotowymi jądrami w `~/.triton/cache`. W pierwszym przebiegu po instalacji
(`gpu_cuda4`: suma 1 894 s, QA też 0 FAIL i te same liczby) `hold_idle` i `reel_loop` trwały 105 i 102 s, bo
kompilowały jądra, które pozostałe procesy potem wzięły z pamięci podręcznej.

Czas procesora (CPU time) każdego klipu jest w `timing/<klip>.json` i `compare.json` buildów; różni się od czasu
ściennego o 0-3 %.

Buildy: `X:/Gra/angler-factory-builds/gpu_cpu` (CPU), `gpu_cuda5` (CUDA z Tritonem, tryb domyślny), `gpu_cuda3`
(CUDA, jądra PyTorch, `ANIM_GPU_FUSED=0`), `gpu_cuda` (CUDA próbkowane), w każdym `bench.log`, `anim_qa.md`, `timing/`, tabela `compare.md` w buildach CUDA.

## Tryb próbkowany (`ANIM_GPU_EXACT=0`) i dlaczego nie jest domyślny

Pierwsza wersja zastępowała wyszukiwanie trójdzielne gęstymi próbkami (65 kątów, potem wierzchołek paraboli; obrót
dłoni 41 + 41 próbek). Jest 2× szybsza od trybu dokładnego (5,8× wobec CPU), a koszt jej odpowiedzi różni się od
CPU o 1e-4 względnie. Ale Nelder-Mead jest na to czuły: w `fight_hold` pierwsza klatka kluczowa skończyła w innym
minimum (koszt 5,83 zamiast 3,10), a każda następna startuje od poprzedniej, więc cały klip dostał inną pozę (`land_hand` tak samo, od pierwszej
klatki): wędka 99 mm dalej, prawy nadgarstek zgięty 71,7° przy granicy 70°. QA:
4 przekroczenia o 0,2-1,7 (`cast_overhead_p35` i `fight_hold` wędka w sylwetce 10,2 i 10,3 mm przy 10,0;
`fight_hold` i `land_hand` zgięcie nadgarstka). Dlatego domyślny jest tryb dokładny. Odpowiedzi trybu próbkowanego
mają w pamięci póz osobny klucz (`+gpu1`).

## Co dalej przyspieszy najbardziej

Profil rzutu z Tritonem (`cast_overhead_p70`, 120 s pod cProfile): ~42 s to czekanie na kartę (`.cpu()` po
wyszukiwaniach), reszta to Python: przygotowanie partii w numpy, Nelder-Mead, `evaluate`, wypiek.

1. **Krótsze jądra przy jednej klatce.** Wyszukiwanie dla jednej klatki zajmuje tylko ~32 z 68 multiprocesorów,
   a każdy wątek sam przechodzi po wszystkich punktach tułowia i wędki dla swoich 10 punktów przedramienia. Rozdzielenie
   tych punktów między więcej wątków (albo wstępne odrzucenie punktów dalszych niż 0,12 m od łuku łokcia) skróciłoby
   każde jądro kilkukrotnie. Strojenie rozmiarów bloków było niemiarodajne, bo kartę dzieliła sesja angler-game
   (ten sam pomiar dawał 2,4 albo 3,4 ms).
2. **Obie ręce w jednej partii.** `evaluate` woła `best_pole` dla prawej i lewej ręki po kolei; jedna partia na obie
   połowiłaby liczbę synchronizacji z kartą. To zmiana w `anim_build.evaluate`, który zmienia sesja angler-game, więc
   lepiej zrobić ją po scaleniu.
3. **Mniej procesów na jednej karcie.** 5 procesów CUDA dzieli kartę przez przełączanie kontekstów (na Windows nie ma
   MPS). Jeden proces z wątkami na klipy przyspieszyłby przebieg bez zmiany wyników.
4. **Krótkie klipy (1,7-2,7×).** Ograniczają je kroki, których GPU nie liczy: wypiek (skinning, kontakty prawej
   dłoni, Python w `evaluate`), wczytanie siatek i uchwytów. Ponowne liczenie uchwytów (`--regrip`, ~200 s) nie jest
   przeniesione na GPU; w pomiarze uchwyty były wczytane z pliku.

## Utrzymanie

`anim_gpu.py` (jądra PyTorch) i `anim_triton.py` (jądra Triton, ten sam koszt drugi raz) odwzorowują `Builder.best_pole`, `Builder.butt_roll`, `Obstacles.signed` i `Surface.signed` z 34240c4.
Gdy te funkcje się zmienią (np. inne wyrazy kosztu, inne okno), trzeba zmienić GPU tak samo i puścić `--selftest`
na klipie z trzymaniem dolnika i na klipie walki: obrót łokcia i obrót dłoni mają wyjść 0,0000°.
Przełączniki: `ANIM_GPU_FUSED=0` (jądra PyTorch mimo Tritona), `ANIM_GPU_FUSED_TREE` (kątów na rundę drzewa w jądrach
Triton, 2048), `ANIM_TRITON_BLOCK` / `ANIM_TRITON_PB` / `ANIM_TRITON_WARPS` (16 / 64 / 4), `ANIM_GPU_EXACT=0` (próbkowane), `ANIM_GPU_TREE` (kątów na partię, 512), `ANIM_GPU_ROLL_DEPTH` (5),
`ANIM_GPU_GRAPHS=0` (bez grafów CUDA), `ANIM_GPU_SURFACES=0` (powierzchnie na CPU).

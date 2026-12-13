# Fabryka klipów wędkarza: przekazanie (angler-anim → angler-game)

Stan na 2026-12-10, gałąź `claude/angler-anim-287156`. Ten plik wystarcza, żeby zbudować poprawne V0.6 bez znajomości historii. Szczegóły V0.5 (wyniki, poprawiona miara, ujęcia do oceny) są w `ANGLER_V05.md`.

## 1. Stan

**V0.5 (gotowe, commit 0fd50bc).**
- 15 klipów przechodzi QA na każdej klatce przy 30 fps, na siatce V0.2 i na finalnej V0.3 `v03l`, z progami bez zmian.
- Sprzęt: ławka `rod_spin_270_bench` i `assets/models/factory/reel_spin_3000.glb`.
- Wyniki w `X:/Gra/angler-factory-builds/v05/`. Tam gra ma dziś klipy.

**V0.6 (rozpoczęte, nieskończone).**

Zrobione (commity 44372ce i ten z tym plikiem):
- `anim_core.Reel` czyta kołowrotki rodziny fabryki (`family/game/reel_*.json`: `groups`, `points`, `real`).
  - Pokrętło hamulca i gałkę znajduje po miejscu.
  - Kabłąk obraca się wokół `BailAxis` o `BailOpenDeg` (116°).
  - `ReelFoot` siedzi na `ReelMount`.
  - Przełożenie, skok i promień nawinięcia bierze z `real` i `winding`.
  - Stara ścieżka (json z `pivots`) działa jak w V0.5.
- `anim_core.Rod` czyta z json wędki:
  - `mounts_m`: ReelMount, GripPoint, RearGripPoint, RodRoot, RodTip;
  - `grip.diameter_mm_at_grip` i `diameter_mm_rear`, jako `grip_radius` i `rear_radius`.
- `anim_grip.solve_all`: z `grips.from_rod: true` średnice i położenie dolnika (`RearGripPoint`) idą z wędki, a nie z liczb ławki. Bez tej flagi V0.5 jest bez zmian.
- `anim_scene` i `anim_preview`: materiały renderu dobierane z nazw materiałów rodziny (`family_finish`).
- `specs/angler_anim_v06.json`:
  - wędka `rod_raiden_270` (LOD1 + json), kołowrotek `reel_r001_hokuto_szczyt_c2500s` (L1);
  - postawa według wzoru użytkownika i poprawki z recenzji Codexa (rozdział 5).
- `anim_build.clip_cast`: opcjonalne klucze `pelvis_back`, `pelvis_release`, `pelvis_follow` (przeniesienie ciężaru) i `left_follow` (lewa dłoń puszcza dolnik po wyrzucie i opada przy biodrze, potem bierze gałkę).
- `anim_build.clip_strike`: opcjonalne `top_pose` (szczyt zacięcia jako osobna poza `strike_top`, a nie poza holu).
- `anim_build`: `pose_solver` per klip, `swivel_guide.clips` per klip, `frames_npz_units` w `clips.json`.

Nie zrobione:
- **Pełne rozwiązanie V0.6 na obecnym sprzęcie nie dobiegło końca.** Wynik próby jest w rozdziale 9.
- **Finalne V0.6 czeka na dwa wejścia:**
  - nowe rękojeści `rod_raiden_270` (rod-factory przebudowuje 198 rękojeści; ReelMount, GripPoint, RearGripPoint i `grip.*` się zmienią);
  - nowa, mniejsza dłoń `v03m`: już gotowa (`X:/Gra/angler-factory-builds/v03m/angler_v03.glb`); chwyty i klipy trzeba na niej przeliczyć (`--regrip`) i sprawdzić QA na v03m.
- Wynik ma trafić do `X:/Gra/angler-factory-builds/v06` (nie nadpisywać v05).
- Warianty chwytu per kategoria kołowrotka (baitcasting, centerpin), cele dłoni względem punktów montażu w `clips.json`/`grips.npz` i QA każdego klipu na każdej wędce z `rod_catalog/*/*.json` i każdym kołowrotku z `family/game`. To zadania po V0.6 od Dostępu. Format danych trzeba uzgodnić z grą.

## 2. Jak działa fabryka

Czysty numpy i scipy, deterministycznie. Blender służy tylko do renderów, zawsze `-b` i przez kolejkę.

| plik | rola |
|---|---|
| `anim_core.py` | szkielet (65 kości gry, skinning), dwukościowe IK z ciągłym skrętem (`twist_ref`), wędka i kołowrotek z fabryki (części i ich ramy: korbka, rotor, kabłąk, szpula z oscylacją, hamulec), odległość ze znakiem do siatek (KD-tree, normalne ważone polem, liczba nawinięć) |
| `anim_grip.py` | chwyty na prawdziwych siatkach, liczone raz i trzymane w `OUT/grips.npz` (`--regrip` liczy od nowa); szczegóły niżej |
| `anim_build.py` | klipy ze specu (`clip_<kind>`), solver póz, wypiekanie klatek, zapis GLB, `clips.json`, `frames.npz` |
| `anim_qa.py` | QA każdej klatki |
| `anim_preview.py`, `anim_scene.py`, `anim_render.py`, `anim_sheets.py` | sceny do renderu, render Blender, arkusze i MP4; `--review` daje ujęcia z raportu |
| `specs/angler_anim_v0X.json` | każda liczba ze statusem: (S) ze źródła, (M) zmierzone, (P) z fizyki, (W) własny wybór |

Nie zmieniać `body.py`, `outfit.py`, `clothes.py` ani `textures.py`: to siatka postaci (model-catalog).

### Kolejność etapów w `anim_build.py`

1. **Chwyty (`anim_grip.solve_all`):**
   - prawa dłoń na stopce: stopka między środkowym a serdecznym palcem, kciuk na górze, sprawdzana przy 16 kątach rotora;
   - wariant wskazującego zbierającego żyłkę z rolki (`hook`) i warianty `hold`/`release` do rzutu;
   - lewa dłoń na gałce (szczypiec kciuk–wskazujący na ściankach gałki, reszta palców podwinięta), na dolniku, na drucie kabłąka, na obrzeżu pokrętła hamulca;
   - palce domykane do styku, potem rozluźniane tam, gdzie wchodzą w sprzęt.
2. **Klucze klipu:** funkcja `clip_<kind>` stawia klucze w `Track`:
   - poza wędki: `rod_at` (punkt uchwytu w świecie), `rod_ypr` (odchylenie, pochylenie nad poziom, obrót);
   - `torso` (skręt, pochylenie, skłon boczny), `pelvis` (przesunięcie miednicy względem bazy), `poles` (bieguny łokci), `look`;
   - co trzyma lewa dłoń (`LEFT`) i prawa (`RIGHT`), stan kołowrotka (`theta` w obrotach, `bail`, `drag`, `slip`), `load`.

   Nazwane pozy (`hold`, `wait`, `fight`, `strike_top`, `pump_low`/`pump_high`, `land`, `reach_*`, `cast_ready`) są w `spec.poses`.
3. **Solver póz (`--solve-only` wystarczy do tego etapu):**
   - W każdym kluczu i co `max_gap_s` między kluczami Nelder–Mead przesuwa uchwyt (do kilku cm) i obraca wędkę wokół blanku.
   - Cel: oba nadgarstki w 0,85 progów QA, zasięg ≤ 0,93, przedramiona i grzbiety dłoni poza wędką.
   - Kierunek wędki i czasy zostają z klipu.
   - Wynik zapisuje się w cache `OUT/pose_solve/<klip>.json`. Klucz cache to wejścia plus `SOLVER_VERSION` (7), więc zmiana pozy, chwytu albo sprzętu rozwiązuje klip od nowa.
   - Klip może mieć własny `pose_solver` (np. cast_prep: `max_gap_s` 0,1, `maxfev` 400, 3 starty).
4. **Wypiekanie klatek (30 fps):**
   - baza: `Idle_Loop` gry (oddech), stopy przyklejone w `stance` przez IK nóg;
   - tułów rozłożony na miednicę i trzy kości kręgosłupa;
   - wędka z ugięciem od `load`, wypychana z tułowia i nóg (`rod_clearance`);
   - prawa ręka IK do uchwytu;
   - lewa ręka do ramy tego, co trzyma, z przejściami odsuwanymi od sprzętu (`away`, `clearance`);
   - łokieć (`swivel`) prowadzony za rozwiązanymi kątami najwyżej `swivel_guide.clips[klip]` (3°) albo `max_step_deg` (6°) na klatkę;
   - palce mieszane z chwytów, głowa patrzy na `look`.
5. **Zapis:**
   - `angler_anim_v0X.glb`: szkielet, węzły napędowe `Rod`, `Rod_Seg*`, `Reel`, `Reel_*` i wszystkie klipy;
   - `clips.json`: długość, pętla, zdarzenia (`release`, `hook_set`, `grab`, `drag_turned`), krzywe kołowrotka, fizyka rzutu, `frames_npz_units`;
   - `frames.npz`: lokalne pozy, `Mrod`, stan kołowrotka; theta, drag i slip są w radianach.

Nazw węzłów, klipów i zdarzeń oraz formatu `clips.json` nie zmieniać bez uzgodnienia z angler-game (gra je importuje).

### Polecenia

Zmienne użyte poniżej:
- `PY=X:/Gra/FishingSim/build/venv/Scripts/python.exe`
- `BL="/c/Program Files/Blender Foundation/Blender 5.3/blender.exe"`
- `SPEC=tools/angler_factory/specs/angler_anim_v06.json`
- `OUT=X:/Gra/angler-factory-builds/v06`

Wszystko uruchamiać z katalogu repozytorium.

```
# 1) chwyty (raz; po zmianie dłoni albo rękojeści: --regrip)
$PY -I -u tools/angler_factory/anim_build.py $SPEC $OUT --no-glb --clips hold_idle --regrip
# 2) solver równolegle, jeden proces na klip (~15–40 min na 8 procesach)
for c in cast_overhead_p100 cast_overhead_p70 cast_overhead_p35 cast_side_p70 cast_prep land_hand bail_close_hand fight_pump drag_tighten drag_loosen strike bail_close_crank fight_hold reel_loop hold_idle; do echo $c; done | \
  OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2 xargs -P 8 -I{} sh -c "$PY -I -u tools/angler_factory/anim_build.py $SPEC $OUT --clips {} --solve-only > $OUT/solve_{}.log 2>&1"
# 3) pełne zbudowanie (czyta cache solvera) i QA każdej klatki
$PY -I -u tools/angler_factory/anim_build.py $SPEC $OUT > $OUT/build.log 2>&1
$PY -I tools/angler_factory/anim_qa.py $SPEC $OUT --every 1          # -> OUT/anim_qa.md, anim_qa.json; exit 1 przy FAIL
$PY -I tools/angler_factory/anim_qa.py $SPEC $OUT --every 1 --skeleton <inna siatka.glb> --out $OUT/anim_qa_<nazwa>
# 4) ujęcia do oceny (bok, 3/4, zbliżenia, z oczu, numery klatek) i render przez kolejkę
$PY -I tools/angler_factory/anim_preview.py $SPEC $OUT $OUT/review_scenes --clips reel_loop,cast_overhead_p70,drag_tighten,fight_pump --step 1 --sheet 8 --review --span reel_loop:0:0.9
bash /x/Gra/heavy-queue/run.sh "angler-game: render <klip>" "$BL" -b --factory-startup --python tools/angler_factory/anim_render.py -- $OUT/review_scenes/<klip>.npz $OUT/review_renders/<klip> --engine EEVEE --samples 16
$PY -I tools/angler_factory/anim_sheets.py $OUT/review_scenes $OUT/review_renders $OUT/review_sheets --ffmpeg /x/Gra/tools/ffmpeg/bin/ffmpeg.exe
```

Jeden klip na szybko: `anim_build.py $SPEC $OUT --no-glb --clips strike` (solver i wypiekanie), potem `anim_qa.py ... --clips strike`.

## 3. Progi QA i skąd się wzięły

Progi wpisano do specu (`qa`), zanim cokolwiek zmierzono. **Nie obniżać ich, żeby klip przeszedł** (polecenie użytkownika). Jeśli próg okaże się fizycznie nieosiągalny, opisać to z liczbami.

| miara | próg | dlaczego |
|---|---|---|
| kąty nadgarstka względem przedramienia | zgięcie 70°, wyprost 60°, promieniowe 20°, łokciowe 35° | czynny zakres ruchu dorosłego z zapasem; solver celuje w 0,85 tych liczb |
| dłoń w wędce lub kołowrotku | 1,5 mm | grubość skóry pod naciskiem; odległość ze znakiem do prawdziwych siatek w każdej klatce |
| lewa dłoń wobec części ruchomych | 1 mm | korbka, rotor i kabłąk obracają się przez dłoń, więc każde wejście widać |
| szczypiec na gałce | kciuk i wskazujący −1,5…1,5 mm przy każdym kącie korbki | dłoń ma trzymać, a nie wisieć obok |
| szczelina prawej dłoni na uchwycie | −1,5…3 mm | dłoń leży na rękojeści |
| przedramię w tułowiu | 8 mm | rękaw na kamizelce się ugniata; ramię pominięte, bo pod pachą rękaw celowo wchodzi pod kamizelkę |
| wędka w sylwetce (bez dłoni) | 10 mm | wędka może przycisnąć ubranie, nie może przejść przez ciało |
| zasięg rąk i nóg | ≤ 0,98 | pełny wyprost wygląda jak zablokowany staw i łamie IK |
| poślizg stóp | 5 mm; podeszwy −5…20 mm | stopy stoją |
| rozdarte trójkąty | 1 % (krawędź > 1,8× i > 2 cm) | skinning nie rwie siatki |
| korbka | tylko do przodu | kołowrotek nie kręci się wstecz |
| krok łokcia na klatkę | bez progu, tylko informacja | przeskok gałęzi IK dawał dziesiątki cm |

Miara „wędka w sylwetce” jest poprawiona: punkt jest w środku, gdy leży pod powierzchnią ≥ 6 z 8 najbliższych wierzchołków, a głębokość to ich mediana. Stara miara (jeden wierzchołek) dawała fałszywe trafienia przy mankietach i odwróconych normalnych rękawa. Liczby są w `ANGLER_V05.md`. Starą włącza `QA_ROD_NEAREST=1`.

## 4. Wejścia V0.6

| wejście | gdzie | uwagi |
|---|---|---|
| wędka | `X:/Gra/equipment-factory-builds/rod_catalog/rod_raiden_270/rod_raiden_270_lod1.glb` + `rod_raiden_270.json` | punkty z `mounts_m`, średnice z `grip`; **niczego nie wpisywać na sztywno**. rod-factory przebudowuje rękojeści i powiadomi o commicie, a po nim trzeba zrobić `--regrip` i rozwiązać od nowa |
| kołowrotek | `X:/Gra/equipment-factory-builds/family/game/reel_r001_hokuto_szczyt_c2500s.glb` + `.json` | rama jak w całej rodzinie: +Y szpula do przodu, +Z do stopki, korbka po −X, gałka na +Z przy theta 0; przełożenie 5,1, skok 13,5 mm, kabłąk 116°, MaxWindingRadius 21,08 mm |
| postać | dziś w specu `skeleton` = `X:/Gra/angler-factory-builds/v02/angler_v02.glb`; docelowo **`X:/Gra/angler-factory-builds/v03m/angler_v03.glb` (gotowe, model-catalog c2b09e7)**: dłoń 180 mm zamiast 200, w kostkach 85 mm zamiast 95, smuklejsze palce; te same kości, nazwy i hierarchia, nadgarstek w tym samym miejscu, kości palców o 10 % krótsze (stawy ×0,9 wokół nadgarstka); reszta jak v03l | chwyty liczą się na siatce dłoni ze `skeleton`, więc po zmianie dłoni potrzebne jest `--regrip` i nowy solver. QA na V0.3 przez `--skeleton` działa (dopasowanie póz po nazwach, `remap`); budowania ze `skeleton` = v03 jeszcze nie próbowano |
| wzór postawy użytkownika | `C:/Users/naskr/AppData/Local/Claude-Data/claude_pzs8sxrjxfjjc/side-session-notes/local_dcc8d681-0861-460b-8878-5e7aedbed3c2/referencja_postawa_wedkarza/` (README + rzuty postawa/zarzut50/zarzut100) | słowa użytkownika: „wzoruj się na tej postawie jeśli chodzi o całe body wędkarza i kończyny, dłonie rób dalej tak jak robisz” |
| recenzja Codexa | `X:/Gra/angler-factory-builds/reviews/angler_v05_pozycje_codex_build29/README.md` + `poza_*.jpg` | oceny 5–8/10; tabela mówi, które dawne oceny wzięły się ze złego kadru (np. „wymach 4/10” z buildu 27 to ostatnia klatka klipu) |

Liczby ze wzoru:
- stopy 0,45–0,5 m w przód i tył, przednia noga pionowo, kolana ugięte;
- wędka ~14° nad poziomem, prawa dłoń 1,15–1,2 m nad ziemią i ~0,3 m przed klatką, łokieć przy boku zgięty ~100°;
- rzut 50 %: wędka ~35° za pionem nad prawym barkiem, dłonie przy głowie, tułów ~15° w tył;
- rzut 100 %: prawa ręka prosto w przód na wysokości barku (~1,4 m), wędka ~25°, lewa dłoń przy biodrze.

## 5. Co spec v06 już zmienia (wzór + Codex)

| miejsce | było (v05) | jest (v06) | skąd |
|---|---|---|---|
| `stance` | stopy 0,6 m przód–tył, 0,49 m w bok | ~0,46 m i ~0,25 m | wzór; Codex: w bok o 10–15 cm węziej |
| `pelvis_drop` | [0, −0,04, 0] | [0, −0,07, 0,03] | ugięte kolana, miednica ku przedniej nodze |
| `hold` / `wait` | rod_at y 1,08/1,03, pochylenie 30°/14° | y 1,15/1,12, z 0,36/0,37, pochylenie 14°/10° | wzór 14°; Codex: reel_loop 30° → 14°, dłoń 8–12 cm wyżej |
| `reach_*` | — | +6 cm w górę i w przód | za wyższym trzymaniem |
| `poles` (lewy łokieć) | x 0,35 | x 0,22, y −0,5 | Codex: lewy łokieć 4–6 cm bliżej żeber |
| `cast.seat_back` | [−0,22, 1,65, 0,24] | [−0,2, 1,61, 0,12] | Codex: dłoń 12–15 cm bliżej ucha |
| `cast.seat_release` | z 0,515 | z 0,47 | Codex: zostawić zapas na wymach |
| `cast.seat_follow`, `follow_pitch` | 1,27 m, 20° | 1,4 m, 25° | wzór 100 %: dłoń na wysokości barku, wędka 25° |
| `cast.torso_back` | pochylenie −6 | −14 | wzór: tułów ~15° w tył |
| `cast.pelvis_*` | — | tył [0, −0,11, −0,05] → wyrzut [0, −0,08, 0,05] → wymach [0, −0,09, 0,1] | Codex: przeniesienie ciężaru |
| `cast.left_follow` | lewa zostaje na dolniku | lewa puszcza dolnik i opada przy lewym biodrze | wzór i Codex (wymach) |
| `strike` | szczyt = poza `fight` | `top_pose: strike_top`: wędka 75°, dłoń 1,25 m i bliżej żeber, tułów −10°, miednica w tył | Codex 5/10: zacięcie wyglądało jak hol |
| `fight` | rod_at z 0,27 | z 0,22, miednica [0, −0,09, −0,03] | Codex: chwyt bliżej żeber, ciężar w tył |
| `pump_high` | z 0,25, tułów −6 | z 0,17, tułów −11, miednica wyżej (−0,05) | Codex: nogi i tułów w pompowaniu |
| `land` + `land_hand.free` | dłoń przy grab na 1,03 m, 0,32 m przed postacią | 0,9 m, 0,43 m; tułów +10° w przód, miednica −0,13 | Codex: dłoń 15–20 cm niżej i dalej w przód |
| `reach_drag` | tułów 8, look y 1,0 | tułów 4, look y 1,08 | Codex: mniejszy skłon głowy |

Z recenzji Codexa niezrobione:
- **Hamulec:** przeciwny obrót przedramienia przy dokręcaniu i luzowaniu, dłoń przy czole szpuli. Obrót już ma przeciwne znaki (+45° / −40°), ale chwyt hamulca jest jeden. Potrzebne byłyby dwa chwyty startowe albo większy `catch_offset_deg` w przeciwne strony.
- **Zamach:** lewa dłoń wyżej, ku brodzie. Wynika z geometrii wędki (dłoń trzyma dolnik), więc to sprawa `seat_back` i `rod_ypr`, a nie osobny cel.
- **Przygotowanie rzutu:** prawy łokieć niżej.
- **Łata na prawym barku w wymachu** (`bark_05_090.jpg`): przez koszulę prześwituje skóra lub wnętrze rękawa. To siatka i wagi V0.3 (model-catalog) albo skrajna poza barku. QA tego nie mierzy.

## 6. Pułapki i to, co już zawiodło

- **Globalne `swivel_guide` 3° łamie rzuty, cast_prep i kabłąk ręką** (nadgarstek łokciowy 44°, promieniowy 20–24°, wyprost 63°). Dlatego 3° jest tylko per klip, w spokojnych klipach.
- **Zmiana specu w trakcie solvera:** procesy czytają spec przy starcie. Zmiana pozy w trakcie miesza wersje. Zatrzymać, poprawić, uruchomić od nowa; cache rozpozna, co trzeba policzyć.
- **Zamieniając linię `reel` w specu, nie zgubić `drag_turns_full`** (3.0). Bez niego klipy hamulca padają na `KeyError`.
- **Edycje specu skryptem:** `"pose_solver": {` występuje dwa razy (globalnie i w klipie). Kotwiczyć z wcięciem i sprawdzać `count == 1`.
- **cast_prep jest najtrudniejszy:** lewa dłoń między kabłąkiem, dolnikiem i gałką przy obracanej wędce. Wymaga `max_gap_s` 0,1, 400 wywołań, 3 startów i pozy `reach_bail_prep` (rod_ypr [45, 26, −15]). Na v06 (sprzęt i postawa) koszt w t = 1,79 s wyszedł 75 przy dobrych wartościach < 3, czyli do poprawy.
- **Hamulec:** zakres promieniowo-łokciowy nadgarstka (20 + 35 = 55°, solver 0,85 → 47°) mieści jeden obrót bez przekładania palców. 54° (krok kółka w grze) się nie mieści, stąd +45° i −40°.
- **Przeskok skrętu przedramienia o 180°** był w V0.5 źródłem złych nadgarstków. Nie usuwać `twist_ref` z `two_bone`.
- **Fałszywe trafienia starej miary wędki** opisuje rozdział 3.
- **Prawy kciuk 23–26 mm od celu** w logu chwytu to wskazówka, a nie błąd: kciuk leży tam, gdzie dotyka rękojeści. Było tak też w V0.5, które przeszło.
- **Blender:** tylko `-b` i tylko przez kolejkę. **Python:** zawsze `-I`.
- **Wędki z katalogu** mają LOD0–LOD3. Do kolizji i renderu brać LOD1, jak ławka w V0.5.

## 7. Otwarte punkty

1. Zbudować V0.6 na finalnej `rod_raiden_270` i dłoni `v03m`:
   - `skeleton` w specu na v03m, `--regrip`, solver, build do `X:/Gra/angler-factory-builds/v06`;
   - QA każdej klatki, ujęcia do oceny ze wzorem obok;
   - raport do Dostępu i do gry.
2. Recenzja Codexa ponownie na v06 w grze (angler-game).
3. Dalsze zadania od Dostępu:
   - warianty chwytu per kategoria kołowrotka;
   - cele dłoni względem punktów montażu;
   - QA wszystkich wędek i kołowrotków;
   - merge `graphics-overhaul` (35b2ecf).
4. Z raportu V0.5:
   - przejścia między klipami (różnice `Mrod`, faza korbki);
   - P1: różnice mocy rzutu i praca ciała w holu;
   - odkładanie na podpórkę.

## 8. Notatka sesji

Ostatnia notatka angler-anim: `side-session-notes/local_dcc8d681-0861-460b-8878-5e7aedbed3c2/angler-v05-animacje.md`.

## 9. Ostatnia próba V0.6 (obecny sprzęt, przed nową rękojeścią i dłonią)

Spec v06 (wzór i Codex), wędka raiden_270 sprzed nowych rękojeści, siatka V0.2 (`skeleton` w specu), solver na 8 procesach od 12:38. Zatrzymany po ~47 min, zgodnie z poleceniem Dostępu (limit ~30 min).

- **Rozwiązane 13 z 15 klipów:** hold_idle, reel_loop, bail_close_crank, bail_close_hand, drag_tighten, drag_loosen, strike, fight_hold, fight_pump, land_hand, cast_overhead_p35, p70, p100.
  - Pliki: `X:/Gra/angler-factory-builds/v06_proba/` (`grips.npz`, `pose_solve/`, logi solvera w `solve_logs/`, skrypt równoległy `solve_all.sh` z parametrami SPEC, OUT, LOGS, P).
- **Nierozwiązane:** cast_prep (21 kluczy, wysokie koszty, np. 269 → 5,8) i cast_side_p70 (16 kluczy).
- **Koszty końcowe kluczy** (cel < ~1, koszt rośnie z naruszeniem 0,85 progów nadgarstka i zasięgu):
  - wysokie: strike 4,5, cast_overhead_p35 5,2, cast_prep 5,8;
  - pozostałe: 0,7–2,7.

  Wysoki koszt nie oznacza, że QA nie przejdzie, ale te klipy trzeba sprawdzić najpierw. Najpewniej poprawi je złagodzenie pozy `strike_top` (np. wędka 70° zamiast 75°, `rod_at` z 0,22) i `seat_back` rzutu.
- **QA v06_proba nie zostało dokończone.** Uruchomić:

```
PY=X:/Gra/FishingSim/build/venv/Scripts/python.exe; SPEC=tools/angler_factory/specs/angler_anim_v06.json; OUT=X:/Gra/angler-factory-builds/v06_proba
C=hold_idle,reel_loop,bail_close_crank,bail_close_hand,drag_tighten,drag_loosen,strike,fight_hold,fight_pump,land_hand,cast_overhead_p35,cast_overhead_p70,cast_overhead_p100
$PY -I -u tools/angler_factory/anim_build.py $SPEC $OUT --no-glb --clips $C > $OUT/build.log 2>&1   # czyta cache, nie rozwiązuje od nowa
$PY -I tools/angler_factory/anim_qa.py $SPEC $OUT --every 1 --clips $C                              # -> $OUT/anim_qa.md
```

Wyniki próby nie są finalne: po nowych rękojeściach raiden_270 i dłoni v03m chwyty (`--regrip`) i solver trzeba policzyć od nowa, do `X:/Gra/angler-factory-builds/v06`.

## 10. V0.6 w grze (angler-game, rundy 2–5, 2026-12-10)

- **Równolegle:** `anim_build.py --jobs N` wypieka klipy w osobnych procesach (`bake_parts/`), `anim_qa.py --jobs N` sprawdza je równolegle (`qa_parts/`) i składa jeden raport. Solver dalej jeden proces na klip (klucze cache łańcuchują się w obrębie klipu). Na 32 rdzeniach: `xargs -P 15` + `--jobs 15`, ustawić `OMP_NUM_THREADS=2`.
- **Kabłąk Hokuto:** siatka kabłąka jest podzielona na kilka części `Bail_*`. Wierzchołek kabłąka liczony z samych ramion dawał zły cel dla lewego palca. `anim_grip.py` bierze teraz wszystkie części `Bail*`.
- **Ręce NPC w grze = ręce z klipów:** jeśli klipy powstały z tym samym sprzętem co NPC (`clips.json`: rod/reel, porównanie nazw plików bez `_lod*`), `AnglerMotion.GripNpc` nie liczy chwytu od nowa (`_clipGear`; `FISHSIM_NPC_REGRIP=1` przywraca stare zachowanie). Sprawdzone w buildzie 36: nadgarstek, knykcie i kąty palców w układzie węzła `Rod` zgadzają się z fabryką co do 0,1 mm i 1°. Wygląd chwytu NPC w grze to więc dokładnie chwyt z fabryki.
- **Prawa ręka od ciała (użytkownik):** `swivel.elbow_out_r` [0,12, 0,03] (łokieć mierzony wzdłuż linii obojczyków) i `right_seat` `palm_roll_deg` 20, `cross_deg` 60, czyli dłoń z boku rękojeści, a wędka między dłonią a tułowiem. Przegląd hold_idle (v06_elbowG1–G4):

  | Wariant | Łokieć | Nadgarstek |
  |---|---|---|
  | palm_roll 20 (wybrany) | 14 cm na zewnątrz | wyprost 16°, odchylenie 12° |
  | palm_roll 80 (dłoń na górze) | 4–6 cm | wyprost 38°, odchylenie 17° |

  Runda 5: hold 11 cm na zewnątrz, 16,5 cm pod barkiem.
- **Widok z oczu (użytkownik: „ręka zasłania wędkę, ma iść z prawej”):**
  - Przyczyna: gra trzymała kołowrotek 51 cm przed oczami, na wysokości barku, więc ramię było wyprostowane. Do tego `GripRight` szukał skosu rękojeści w dłoni tylko 15–45°, a w tym zakresie przedramię może przyjść tylko z lewej, spod brody nad wędkę. Kopia wyszukiwania w Pythonie dała łokieć 12–21 cm do środka przy każdej głębokości i wadze.
  - Prawdziwy chwyt spinningowy (dłoń z prawej strony, kciuk na górze, kostki wzdłuż rękojeści) leży przy skosie 60–85°.
  - Ustawienia FPP (`AnglerMotion`):

    | Parametr | Wartość |
    |---|---|
    | `FirstPersonSeat` | z = 0,42 (ten sam punkt ekranu) |
    | `FirstPersonElbow` | 0,8 |
    | `FirstPersonElbowOut` | 0,15–0,35 |
    | `FirstPersonSlantMax` | 72° |
    | `FirstPersonRoll` | −150..−40° |
    | `MaxStep` | 0,22 m |
    | `FirstPersonReach` | 0,86 |

    Lokalne kroki obrotu są przycięte do zakresu.
  - **Tryb na żywo** (`FISHSIM_SMOKE_ONLY=angler FISHSIM_ANGLER_FP_ONLY=1 FISHSIM_FP_LIVE=<tune.json>`): gra czyta plik przy każdej zmianie (`seat_z`, `eye_back`, `reach`, `step`, `elbow_w`, `out_min`, `out_max`, `slant_max`, `rho_min`, `rho_max`, `yaw`, `pitch`, `quit`), liczy chwyt od nowa i zapisuje `live_NNN.png` + `.txt` z raportem. Zmienne `FISHSIM_FP_*` ustawiają to samo na starcie. Smoke robi też ujęcie w dół: `angler_fp_hold_down`.
- **Runda 6:**
  - **Własne ustawienia łokcia w klipie:** wpis klipu może mieć `"swivel": {...}` nadpisujące globalne `swivel` (w kluczu cache klipu). Rzuty mają `elbow_out_r: null`. Po rundzie 5 (łokieć odsunięty jak w trzymaniu) prawy nadgarstek w rzucie szedł 35–40° łokciowo, a dolnik wchodził w przedramię na 10,2–10,5 mm. W rundzie 3 rzuty przechodziły.
  - **Pierwsza klatka przejścia:** gdy lewa dłoń odchodzi z gałki, wagi chwytów mieszają się od pierwszej klatki (0,991–0,995), a dłoń już jedzie do następnego chwytu.
    - W land_hand palec wskazujący wszedł przez to w gałkę na 2 mm. Builder uznawał tę klatkę za „trzymanie” (próg 0,99) i nie odsuwał palców.
    - Teraz próg wynosi 0,999 w builderze (`moving`) i w QA (zaciśnięcie gałki). `SOLVER_VERSION` 8.
    - Klatki trzymania mają wagę dokładnie 1,0, więc limit ±1,5 mm dalej obejmuje każde trzymanie. Klatkę przejścia ocenia test „dłoń w sprzęcie” (≤ 1,5 mm).
    - `QA_PINCH_FRAMES=1` wypisuje zaciśnięcie klatka po klatce.
  - **Kołowrotek NPC w grze:** węzły `Reel_*` klipów stoją w osiach kołowrotka, z którym klipy powstały (`clips.json` `reel`). `DressTackle` liczył przesunięcie części zawsze względem starego kołowrotka ławki (`reel_spin_3000`). Przy Hokuto, z którym powstały klipy v06, korbka stała 1,5 mm, a kabłąk 2,5 mm obok swoich osi, a korbka obracała się wokół złego punktu. Teraz `ClipReelOf` bierze kołowrotek z `clips.json`.
- **Runda 7, `pre_move`:** wpis klipu `pre_move` ma wiersze [t, dx, dy, dz, droll] (m, °), interpolowane pchip i dodawane do własnej drogi klipu (`rod_at`, `rod_ypr`) przed solverem.
  - Wiersze pochodzą z ruchów solvera z poprzedniej rundy (klucze z kosztem < 5).
  - Gdzie gniazdo ma się przesunąć o kilka cm w ułamku sekundy (rzut między zamachem a wypuszczeniem, szczyt zacięcia), stałość solvera między kluczami (`steady_m`) trzymała go ~1 cm na klucz z tyłu.
  - Nadgarstek wychodził wtedy poza zakres między kluczami: zacięcie 23° promieniowo, rzut 36–42° łokciowo.
  - `QA_WRIST_FRAMES=1` wypisuje nadgarstki klatka po klatce. Szczyt między kluczami solvera to znak, że solver nie nadąża.
- **Przegląd NPC na żywo w grze:** `FISHSIM_SMOKE_ONLY=angler FISHSIM_NPC_LIVE=<npc.json>` (skrypt `npc_live.sh`).
  - Wędkarz nad wodą zatrzymany w dowolnej chwili dowolnego klipu, kamera z dowolnej strony.
  - Pola pliku (zostają do następnej zmiany):

    | Pole | Znaczenie |
    |---|---|
    | `clip` | nazwa klipu |
    | `t` | chwila w sekundach |
    | `u` | chwila jako 0..1 długości klipu |
    | `mark` | `back`, `release`, `pump` albo zdarzenie klipu |
    | `yaw` | kąt kamery, 0 = przód, 90 = jego prawa |
    | `dist`, `up` | odległość i wysokość kamery |
    | `aim` | `body`, `head`, `hand_r`, `hand_l` |
    | `fov` | kąt widzenia |
    | `quit` | koniec sesji |

  - Po każdej zmianie gra zapisuje `npc_NNN.png` i `.txt` (chwila, kamera, `GripReport`).
- **Runda 7 (warianty) i 8 (scalenie): QA 0 FAIL we wszystkich 15 klipach** (`X:/Gra/angler-factory-builds/v06r8`, limity bez zmian).

  | Klip | Co przeszło |
  |---|---|
  | rzuty | `pre_move` + klucze co 0,1 s + `wrist_weight` 120 (przy 80 p35 miał jeszcze 10,9 mm dolnika w rękawie) |
  | cast_prep | `scale_roll_deg` 40 i poza `reach_bail_prep` obrócona o −25° (było −15°) |
  | zacięcie | `pre_move` + `steady_m` [0,004, 0,3] |

  Klucze cache solvera zależą od wejść klipu, więc rozwiązania wariantów (`v06r7w` rzuty, `v06r7r` cast_prep, `v06r7s` zacięcie) skopiowane do scalonego katalogu dały ten sam wynik bez ponownego solvera.

## 11. Rundy 9–11 (angler-game, 2026-12-10)

- **Prawa dłoń owija gniazdo (runda 9):** `right_seat` `cross_deg` 40 i `lateral` 0,010 (dłoń 10 mm dalej po drodze palców wokół rękojeści). Przy 60° kostki szły prawie w poprzek rękojeści, a palce leżały wzdłuż niej (wskazujący 0/21/43°). Przy 40° wskazujący zgina się 58/66/46°, środkowy, serdeczny i mały zamykają się do końca, kciuk leży na górze. Przegląd: `g1` (cross 30–60 × lateral 0/10 mm).
  - Co nie działa (rundy 11, `e1`/`e2`/`g2`):
    - Dłoń bardziej z boku (`palm_roll_deg` 0–10) obniża łokieć o 15 cm, ale serdeczny i mały zostają proste wzdłuż nóżki (0°).
    - `palm_roll_deg` 35 podnosi łokieć o 4 cm.
    - `lateral` ujemny (dłoń wyżej) prostuje knykieć wskazującego (0°).
    - `lateral` ≥ 15 mm zaciska palce w pięść pod rękojeścią, a kciuk odchodzi od góry o 12–59 mm.
- **Szersza postawa (runda 9):** `stance.foot_r` [0,12, 0,02] (prawa stopa 10 cm dalej w tył) i `pelvis_drop` [0, −0,025, 0,04]. Bez obniżenia miednicy nogi przekraczały zasięg 0,98 (1,004–1,015).
- **Solver, ruch zerowy:** po starcie z poprzedniego klucza i innych punktów startowych solver sprawdza też ruch zerowy. Gdy jest tańszy, szuka od niego. Przykład: cast_side_p70, klucz 0,2 s: 398 bez ruchu wobec 544 ze startu ciepłego (lewe przedramię 93 mm w klatce). To zmiana samego szukania, więc `SOLVER_VERSION` zostaje 8.
- **Rzut (runda 10):**
  - `cast.index_back` 0,5: wskazujący po wypuszczeniu wraca w połowie na gniazdo. `index_back_after` 0,25 s.
  - Zamykanie kabłąka zaczyna od tej samej mieszanki (`right_after_cast`).
  - Miednica po wypuszczeniu jest 1,5 cm niżej: wymach trafiał w zasięg nóg 0,981–0,986.
- **Lądowanie:** `land_hand.pre_grab` [przy sięgnięciu, przy chwycie] układa lewą dłoń w chwyt już w drodze (było 0, a dłoń zaciskała się dopiero po chwycie).
- **Łokieć w dół (runda 11, Codex do rundy 38: „łokieć na wysokości barku, przedramię stromo w dół”):** obniżenie gniazda chwytu działa, a zmiana chwytu nie.

  | Wariant (`e3`) | Łokieć pod barkiem | Nadgarstek prawy |
  |---|---|---|
  | hold 1,15 m (przed) | +5 mm (nad barkiem) | wyprost 35°, łokciowo 23° |
  | hold 1,08 m | 136 mm | wyprost 31°, łokciowo 23° |
  | hold 1,03 m, z 0,42 | 158 mm | wyprost 20°, łokciowo 22° |

  - Wzięte: hold [−0,29, 1,08, 0,38], wait [−0,29, 1,05, 0,39], reach_drag [−0,18, 1,08, 0,38].
  - Kara za łokieć nad progiem pod barkiem (`e1`, w kodzie tylko na próbę) ruszała łokieć o 1 cm, bo nadgarstek był już na granicy zakresu.
- **Klucze cache bez opisów (runda 13):** pola `status` i `*_status` nie wchodzą do kluczy cache (solver: klucz globalny i wejścia klucza; chwyty: `grips.npz`). Do rundy 12 każda dopisana notatka w `grips`, `swivel` albo `pose_solver` po cichu wymuszała pełny ponowny solver: przy scaleniu rundy 13 przez sam `tuck_status` wszystkie 324 klucze policzyły się od nowa. Przez tę zmianę stare cache (do v06r13) nie pasują już do nowych kluczy.
- **Palce bez ponownego solvera:** `left_knob.tuck` (podwinięcie wolnych palców lewej dłoni) też nie wchodzi do klucza solvera (`FINGER_ONLY` w `anim_build.py`). Solver nie widzi palców, a ramka dłoni zostaje ta sama. Zmiana palców przelicza same chwyty (~5 min) i wypiek, nie pozy.
- **Runda 13 (`v06r13`): 14 z 15 klipów przechodzi QA.**

  | Element | Wartość |
  |---|---|
  | rzuty znad głowy | zamach z rundy 10, dłoń 4 cm dalej w tył (`seat_back` z 0,08), `back_pitch` [107, 125] |
  | przeniesienie ciężaru | miednica 9 cm w tył w zamachu, 9 i 13 cm w przód przy wypuszczeniu i wymachu |
  | `knob_early` | 0,15 s: lewa dłoń na gałce przed końcem rzutu |
  | `index_back` | 0,75 |
  | drag_tighten | klucze co 0,08 s, waga nadgarstka 200 |
  | lądowanie | dłoń 11 cm niżej i 7 cm dalej niż w rundzie 8, tułów 24° w przód |
  | `left_knob.tuck` | 8° luźniej |

  - Nie przeszło w rundzie 11:
    - dłoń przy uchu w zamachu: prawy nadgarstek trzyma wyprost 60° przez cały zamach, a solver i tak przesuwa dłoń 6 cm w górę i 5 cm w przód;
    - miednica 15 cm w przód w wymachu: wolne lewe ramię wchodzi w kamizelkę na 11 mm;
    - `pelvis_drop` 2 cm w przód: lewy nadgarstek przy dolniku w cast_prep dochodzi do wyprostu 79°.
  - p35: dolnik 10,3 mm w rękawie w 8. klatce zamachu, czyli 0,3 mm ponad limit. Większy `rod_radius` przedramienia i waga nadgarstka 200 nie zmieniają wyniku. Warianty z obrotem wędki ±3° i ±6° w zamachu są w `v06r14rp/rm/rp6/rm6`.
- **Gra, runda 39 (klipy `v06r13`), Codex:**

  | Poza | Runda 38 | Runda 39 |
  |---|---|---|
  | 01 trzymanie | 6 | 8 |
  | 02 przygotowanie rzutu | 7 | 6 |
  | 03 zamach | 6 | 8 |
  | 04 wypuszczenie | 8 | 7 |
  | 05 wymach | 8 | 8 |
  | 05b koniec rzutu | 7 | 7 |
  | 06 zamknięcie kabłąka | 6 | 6 |
  | 07 zwijanie | 6 | 7 |
  | 08 zacięcie | 7 | 7 |
  | 09 hol | 8 | 7 |
  | 10 pompowanie | 7 | 6 |
  | 11 lądowanie | 8 | 8 |
  | 12 dokręcanie hamulca | 7 | 8 |
  | 13 luzowanie hamulca | 7 | 7 |

  - Dłonie: prawa 6–7 we wszystkich pozach (kciuk wzdłuż rękojeści, ale nad jej górą; środkowy i serdeczny nie domykają chwytu). Lewa 3–8: przygotowanie rzutu 3 (dłoń pod kołowrotkiem, szpula na mankiecie), przy gałce 5–7.
- **Lewa dłoń na gałce (przyczyna, runda 14):** palce leżały wzdłuż osi gałki. Gałka to łopatka: 28 mm wzdłuż osi (`x`, wolny koniec przy −14,5 mm), 20 mm szerokości, 9 mm grubości, ścianki ±Y. Opuszki mogły dojść do ścianek tylko 4 mm w głębi gałki, więc solver chwytu zsuwał je na zaokrąglony koniec (oba 0,7–1 mm od końca, na czole, nie na ściankach). Codex widział to jako chwyt obok gałki, przy jej końcu.
  - Przegląd (`scratchpad/knob/try.py`, obrót dłoni wokół normalnej dłoni −60…60°, cele na ściankach, `index_gap`): przy −45° kciuk leży na ściance +Y, a wskazujący na −Y, 4–6 mm od końca. Opuszki 0,8 mm od celów, dłoń 1° od zadanego kierunku.
  - W specu: `finger_dir` [0,531, −0,051, −0,846], nowe pary `at_search` (cele na ściankach, z = 0) i `pad_x_min` [−0,0115, 2]: wybór pary kosztuje 2 punkty za każdy mm, o który opuszka dotyka bliżej niż 3 mm od końca gałki. Log chwytu podaje `x` styku obu opuszek.
- **Kciuk prawej dłoni (runda 14):** `right_seat.thumb_height` i `thumb_ahead` są w `FINGER_ONLY`. Cel kciuka liczony jest po tym, jak `wrap()` wybrał ramkę dłoni, a podniesienie dłoni po nim czyta tylko dłoń, więc zmiana kciuka nie wymaga solvera póz.
  - Przy 15 mm (było 18) koniuszek kciuka wchodził 1,3 mm w obwiednię gniazda, a w rzutach 1,55 mm (QA 1,5), stąd 16,5 mm.
  - Nie działa:
    - Zluzowanie kciuka ku pozie spoczynkowej wbija go głębiej (8,8 mm).
    - Cel kciuka podniesiony o 0,25 mm daje zupełnie inne rozwiązanie `thumb_to`: 12,8 mm od celu, kciuk z dala od rękojeści.
- **drag_tighten z nowym chwytem gałki:** w ostatnich 0,15 s lewy łokieć przy prowadzeniu 3°/klatkę wciąż wracał od pokrętła hamulca, gdy dłoń brała gałkę, więc nadgarstek szedł 21,8° promieniowo. `swivel_guide` 4,5°/klatkę daje 16,1°. To ustawienie wypieku, nie solvera: nie wchodzi do klucza.
- **Łokieć pod barkiem (`swivel.elbow_low_r`, runda 14):** nowy człon kosztu łokcia: [metry pod stawem barkowym, tolerancja]. Tylko jako ustawienie klipu. W bail_close_crank przy tej samej pozycji dłoni co w hold_idle łokieć szedł w połowie klipu z 14 do 6 cm pod barkiem (Codex: „łokieć na wysokości barku, przedramię stromo w dół”).
- **Runda 14 (`X:/Gra/angler-factory-builds/v06r14a4`): QA 0 FAIL we wszystkich 15 klipach** (limity bez zmian).
  - Zmiany:
    - chwyt gałki obrócony o 45°;
    - kciuk 16,5 mm;
    - `elbow_low_r` w bail_close_* (0,13 m) i cast_prep (0,14 m);
    - cast_prep `lift` 0,08;
    - hold i wait [−0,29, 1,10, 0,33] (5 cm bliżej klatki, 2 cm wyżej);
    - fight, pump_high i strike_top bliżej klatki, miednica dalej w tył;
    - wzrok w pompowaniu i zacięciu bliżej żyłki;
    - drag_tighten: `swivel_guide` 4,5°.
  - p35: wiersze `pre_move` z obrotem wędki −6° w zamachu (wariant `rm6`; dolnik w rękawie 8,8 mm, bez obrotu 10,5 mm).
  - Zapasy QA: prawa dłoń w rękojeści 1,24–1,30 mm w klipach spokojnych i 1,46–1,47 mm w rzutach (limit 1,5). Dolnik w rękawie 7,8–8,8 mm (limit 10).
  - Wariant b (trzymanie jak w rundzie 13) nie przechodzi zacięcia: lewy nadgarstek 22,6° promieniowo.


## 12. Rundy 15–16 (angler-game, 2026-12-11): lewy łokieć przy gałce

- **Codex o grze, runda 40 (klipy v06r14a4):**
  - Dłonie lepsze: lewa na gałce 06 5 → 8, 07 6 → 8, 01 6 → 7, 02 3 → 5.
  - Pozy gorsze: 01 8 → 6, 07 7 → 6, 06 5, 08 5.
  - We wszystkich pozach przy gałce ta sama uwaga: lewy łokieć na wysokości barku, ramię poziomo, przedramię stromo w dół do korbki, a w zacięciu rękaw pod brodą.
  - Pomiar (`scratchpad/arm_pts.py`, teraz dla obu rąk):
    - runda 13: lewy łokieć 25 cm pod barkiem, przedramię 72–80° od pionu;
    - runda 14: łokieć na wysokości barku (+1 cm), przedramię 16–23° od pionu, w zacięciu łokieć 21 cm nad barkiem.
- **Przyczyna:** chwyt zadany w ramce gałki (obrót o 45° wokół normalnej dłoni) wyznacza kierunek przedramienia przy prostym nadgarstku. Ramię idzie za nim, bo bez tego łamie się nadgarstek.
  - Łokieć leży na okręgu, który wyznaczają bark, nadgarstek i długości kości (`scratchpad/fore_pts.py` wypisuje ten okrąg).
  - Przy łokciu około 25 cm pod barkiem przedramię (od nadgarstka do łokcia) idzie 35–75° w lewo od kierunku „prosto w tył” i 9–25° w górę. Wysokość zależy od azymutu: el ≈ 9 + 0,0105·(az − 55)² w trzymaniu.
- **Runda 15 (nie wysłana):** dłoń zadana w świecie (przedramię 20° w lewo, 5° w dół).
  - Takiego łokcia nie ma na okręgu, więc solver łamał nadgarstek: wyprost 40–57°, promieniowo do 24,5° w reel_loop.
  - QA: 6 FAIL w klipach przy gałce.
- **Runda 16:**
  - Przegląd `scratchpad/knob/try3.py` i `try4.py`: azymut i wysokość przedramienia, obrót dłoni, strona kciuka i wysokość celów opuszek. Wybrany chwyt jest blisko okręgu.
  - Ustawienie: przedramię 42° w lewo i 15° w górę, dłoń ku kołowrotkowi obrócona o 20°, kciuk na ściance −Y.
  - Opuszki obejmują górną połowę gałki (z ≈ 8 mm), na przeciwnych ściankach, 4–11 mm od końca.
  - `pad_face` [0,002, 1] w `at_search`: punkt za każdy mm, o który opuszka leży bliżej niż 2 mm od środkowej płaszczyzny gałki po swojej stronie.
  - Szybka próba (`scratchpad/r16/calm.sh`, 9 klipów bez rzutów, około 5 min po chwytach):
    - lewy łokieć 25–26 cm pod barkiem w trzymaniu, zwijaniu, kabłąku i holu, 16 cm w zacięciu;
    - wszystkie klipy przy gałce PASS.
  - Pozy według Codexa:
    - trzymanie i oczekiwanie: miednica 3,5 cm ku przedniej stopie, wędka 3 cm za nią;
    - hamulec: broda w górę;
    - zacięcie: miednica w tył, chwyt wyżej i bliżej;
    - hol: chwyt 4 cm bliżej, wzrok niżej;
    - pompowanie: ciężar na tylnej nodze, odchylenie, chwyt wyżej;
    - lądowanie: miednica w przód, wzrok na dłoń.
  - Zasięg nogi ogranicza przesuwanie miednicy w tył: przy [0, −0,03, −0,18] w zacięciu wyszło 0,982, przy [0, 0, −0,10] w pompowaniu 0,992 (limit 0,98).
- **Pełna runda 16 (`v06r16`):** 13/15 PASS.
  - cast_prep i bail_close_hand przekraczają limit lewego nadgarstka przy odejściu od gałki: w cast_prep wyprost 76° przy t 2,25, w bail_close_hand łokciowo 39,6° przy t 0,4.
  - Ramię schodzi z gałki na niskiej gałęzi łokcia. Przy 6°/klatkę łokieć nie zdąży przejść na gałąź, której chce kabłąk albo dolnik.
  - Poprawka 16b: w obu klipach `swivel.max_step_deg` 14 i `pose_solver.wrist_weight` 160, w bail_close_hand `max_gap_s` 0,1. bail_close_hand przechodzi.
- **Codex o grze, runda 41 (klipy v06r16):**

  | poza | runda 40 | runda 41 |
  |---|---|---|
  | 01 trzymanie | 6 | 7 |
  | 02 przygotowanie rzutu | 6 | 7 |
  | 03 zamach | 7 | 8 |
  | 04 wypuszczenie | 7 | 7 |
  | 05 wymach | 8 | 6 |
  | 05b koniec rzutu | 7 | 7 |
  | 06 zamknięcie kabłąka | 5 | 6 |
  | 07 zwijanie | 6 | 7 |
  | 08 zacięcie | 5 | 7 |
  | 09 hol | 6 | 8 |
  | 10 pompowanie | 6 | 7 |
  | 11 lądowanie | 8 | 8 |
  | 12 dokręcanie hamulca | 7 | 8 |
  | 13 luzowanie hamulca | 7 | 8 |

  - Klipy rzutów w rundzie 16 zmieniły się tylko przez ponowne rozwiązanie, a uwagi Codexa do 05 są te same co w rundzie 40, więc spadek 8 → 6 to w dużej mierze rozrzut ocen (±1 między przebiegami).
  - Dłonie, prawa i lewa:

    | poza | prawa | lewa |
    |---|---|---|
    | 01 | 7 | 7 |
    | 02 | 7 | 4 |
    | 03 | 6 | 8 |
    | 04 | 6 | 8 |
    | 05 | 6 | 8 |
    | 05b | 6 | 7 |
    | 06 | 7 | 7 |
    | 07 | 7 | 7 |
    | 08 | 5 | 6 |
    | 09 | 6 | 7 |
    | 10 | 5 | 7 |
    | 11 | 6 | 7 |
    | 12 | 7 | 6 |
    | 13 | 7 | 6 |

    - Prawa: kciuk nad korkiem, a środkowy i serdeczny otwarte przy stopce. Palce zatrzymuje obwiednia wirnika w pełnym obrocie (`ob_r`), a kciuk na 16,5 mm trzyma QA rzutów (1,46 mm przy limicie 1,5).
    - Lewa w 02: kabłąk przecina obrys nadgarstka.
- **Drut kabłąka w przedramieniu (runda 41, 02 lewa 4/10):** na zrzucie otwarty kabłąk opasuje lewy nadgarstek jak bransoletka, w drodze z kabłąka do dolnika. QA tego nie widziało z dwóch powodów:
  - sprawdzało tylko wierzchołki dłoni, a nie przedramienia;
  - drut (około 1,5 mm) jest cieńszy niż odstępy wierzchołków rękawa, więc żaden wierzchołek nie leży w środku drutu.
- **Nowy test w `anim_qa.py` (limity bez zmian, test tylko dochodzi):** `l/r forearm into the reel` z limitem `hand_into_mm` (1,5 mm). Sprawdza dwie rzeczy:
  - wierzchołki przedramion (skóra, rękaw, mankiet) w ruchomych częściach kołowrotka;
  - punkty drutu kabłąka wewnątrz powierzchni przedramienia i dłoni. Kryterium jak dla wędki w sylwetce: 8 najbliższych wierzchołków, mediana głębokości po normalnych.
- **v06r16 w nowym teście:**

  | klip | ręka | drut w środku | t |
  |---|---|---|---|
  | cast_prep | lewa | 12,4 mm | 1,9 |
  | cast_prep | prawa (wskazujący przy rolce) | 6,1 mm | 0,87 |
  | bail_close_hand | lewa | 7,2 mm | — |
  | drag_tighten | lewa | 6,0 mm | — |
  | drag_loosen | lewa | 5,2 mm | — |

- **Poprawka w `anim_build.py`:** odsuwanie lewej dłoni od sprzętu w przejściach (`clearance`) liczy też punkty drutu wewnątrz przedramienia i dłoni (`arm_l`: Body, Shirt i Vest z wagą lewego przedramienia i dłoni ≥ 0,5). Dłoń przesuwa się po tych samych kierunkach co dotąd. `SOLVER_VERSION` 9, bo solver póz mierzy tym samym kodem.
- **Haczyk prawego wskazującego:** `right_seat.hook_out` (domyślnie 0,004 m, jak było w kodzie), w specu 0,009. Jest w `FINGER_ONLY`.
- **Runda 18 (pozy rundy 17 + powyższe), wstępnie:** 10 spokojnych klipów PASS, z nowym testem 0,0 mm.
- **Runda 18, pełna: 8 FAIL.**
  - cast_prep:
    - lewy mankiet 2,4 mm w gałce (t 1,97);
    - drut kabłąka 5,2 mm w ostatnim członie prawego wskazującego.
  - Rzuty: noga zakroczna 0,985–0,988 (miednica rundy 17 o 4–5 cm do przodu, tylko 0,5 cm niżej) oraz lewe ramię 8,5–11,3 mm w tułowiu (`left_follow` 0,23).
- **Poprawki rundy 19:**
  - odsuwanie lewej dłoni sprawdza też przedramię (`arm_l`) we wszystkich częściach kołowrotka, które `reel.parts` podaje z pełnymi nazwami, bo materiały dzielą części na `Bail_polished_*` itd.;
  - QA podaje kość, w której siedzi drut;
  - `SOLVER_VERSION` 10;
  - przesunięcie miednicy w rzutach zmniejszone, `left_follow` z powrotem 0,26.
- **Runda 19: 4 FAIL.**
  - cast_prep: drut 5,9 mm w prawym wskazującym.
  - cast_overhead p35 i p100: lewy nadgarstek odgięty 62,1 i 60,4° przy wypuszczeniu (miednica 2 cm niżej podnosi dolnik względem barku).
  - cast_side_p70: łokciowe 35,4° między kluczami solvera 1,94 i 2,03 s.
- **Prawy wskazujący a drut (diagnoza na v06hook*):**
  - w samym zaczepie palec jest 4 mm od drutu;
  - w drodze od siedziska do rolki (t 0,57) i z powrotem (t 0,87) czubek przecina czoło szpuli tam, gdzie drut biegnie nad szpulą (rama wędki: x 4–16 mm, z −48…−60 mm), bo palce mieszają się liniowo między siedziskiem a zaczepem;
  - same przesunięcia punktu zaczepu (`hook_out`, `hook_up`, `hook_along`) dawały 5,2–6,3 mm.
- **Poprawka: chwyt pośredni `right_hook_via`.**
  - Wskazujący wycelowany w punkt zaczepu + `hook_via` (0,006; 0,006; 0,03 m), czyli 3 cm ku wędce, na zewnątrz drutu.
  - Waga w mieszaniu `min(1, gain·w_hook·(w_seat+w_hold))`, `hook_via_gain` 16: poza ostatnimi 6 % drogi palec idzie górą nad drutem i dopiero na końcu schodzi do linki.
  - `gain` 4 i 8 dawały jeszcze 1,6–3,5 mm.
  - Parametry tylko palców (`FINGER_ONLY`): bez ponownego liczenia póz cast_prep przechodzi QA.
- **Runda 20: QA 0 FAIL we wszystkich 15 klipach (commit 96f30aa).**
  - Przeniesienie ciężaru w rzutach o 1,5 cm do przodu i 1 cm niżej niż w rundzie 16 (runda 19 przy 3–3,5 cm do przodu i 2 cm niżej odginała lewy nadgarstek na dolniku o 60–62°).
  - cast_side kluczowany co 0,05 s.
  - `right_hook_via`.
- **Gra, runda 42 (klipy v06r20), Codex:**

  | poza | r41 | r42 |
  |---|---|---|
  | 01 | 7 | 7 |
  | 02 | 7 | 6 |
  | 03 | 8 | 7 |
  | 04 | 7 | 8 |
  | 05 | 6 | 8 |
  | 05b | 7 | 7 |
  | 06 | 6 | 7 |
  | 07 | 7 | 7 |
  | 08 | 7 | 7 |
  | 09 | 8 | 8 |
  | 10 | 7 | 7 |
  | 11 | 8 | 8 |
  | 12 | 8 | 8 |
  | 13 | 8 | 8 |

  - Dłonie: prawa 6–7 w każdej pozie (środkowy i serdeczny w szerokim „C” wokół stopki, kciuk odstaje); lewa 6–8 (02: kabłąk wokół nadgarstka).
- **Bransoleta w 02 (t 1,92 s):** drut nie wchodzi w rękę (QA 0,0 mm), ale nadgarstek przechodzi 2–3 mm nad końcem otwartego drutu, a palce pod nim (rama wędki: nadgarstek z = −75…−85 mm, drut −85…−120 mm). Widać to jako bransoletę.
  - Poprawka: `cast_prep.away_butt` (−0,3; 0,15; −0,95), czyli w drodze kabłąk → dolnik dłoń najpierw schodzi 10 cm (`lift_butt`) pod kabłąk.
  - Kanał `left_away` jest kluczowany w klipie: `away` do `bail_on`, `away_butt` od `bail_open`.
- **Prawy chwyt siedziska, próba wariantów** (skrypt próbny: odległość każdego palca od rękojeści i kołowrotka):

  | `lateral` | środkowy od rękojeści | serdeczny | mały | uwagi |
  |---|---|---|---|---|
  | 10 mm | 19 mm (owinięty wokół nóżki) | 9 mm | 24 mm | |
  | 5 mm | 6 mm (dotyka nóżki 0,4 mm) | 3 mm | 18 mm | kciuk płaściej (środkowy staw 4 mm niżej), wskazujący zgięty 47/62/68 |
  | 0–4 mm | | | | wskazujący prosty w nasadzie (9–21°) |

  - `palm_roll` 25–28 i `cross` 34–37 nie pomagały: kciuk tracił cel o 3–12 mm.
  - Runda 21: `lateral` 5 mm.
- **Czas ładowania mapy w smoke:** rundy 36–40 około 35 s, runda 41: 212 s, runda 42: dwa razy ponad 240 s (FAIL), potem 487 s.
  - Pomiar A/B przy tym samym ustawieniu (`FISHSIM_SMOKE_ONLY=tackle`): klipy v06r14a4 dały 126 s, klipy v06r20 dały 35 s.
  - Wniosek: zmienność środowiska, a nie klipy.
  - `Smoke.cs`: limit ładowania z `FISHSIM_SMOKE_LOAD_S` (domyślnie 240 s jak dotąd); runda gry ustawia 900.
- **Runda 21, pierwsze QA: 7 FAIL, wszystkie w rzutach** (cast_prep, trzy rzuty z góry, boczny).
  - Warianty P / H / PH / L (cofnięte biodra w zamachu / trzymanie / oba / dłoń jak dawniej) pokazały, że przyczyną jest tylko prawa dłoń 5 mm wyżej (`lateral` 5 mm):
    - w zamachu z góry solver wpada w inny basen (rolka wędki +12…15° zamiast −5°, koszt 8 zamiast 1);
    - prawy nadgarstek odgina się na 60,5–61° (limit 60);
    - przy dojściu do gałki w ustaleniu lewy nadgarstek ma 40° łokciowo (limit 35).
  - Próba palców: środkowy przylega do rękojeści dopiero przy 5 mm (6 mm odstępu). Przy 6–9 mm ma 14–18 mm (próg, gdy środkowy przestaje owijać stopkę).
- **Haczenie żyłki przy dłoni 5 mm wyżej:**
  - wskazujący nie sięgał rolki (10,7 mm) i wchodził w drut 4,7 mm;
  - `hook_along` 6 mm i `hook_via` [6, 12, 30] mm dają 0,66 mm (12 wariantów).
- **Lądowanie, lewa dłoń:** sięgnięcie 8 cm wyżej (przy biodrze), chwyt 6 cm wyżej, palce mniej zamknięte po drodze (`pre_grab` 0,2/0,7).
- **Zamknięcie kabłąka ręką:** gałka osiągana o 1,25 s (było 1,1 s), klucze solvera co 0,05 s. Lewy nadgarstek miał 62° odgięcia przy wyższym trzymaniu, teraz 55,7°.
- **Zacięcie:** szczyt 2 cm do tyłu (4 cm odginało prawy nadgarstek na 60,4°).
- **Pompowanie:** biodra 1,5 cm wyżej prostowały nogę do 0,994 (limit 0,98), cofnięte.

### Solver GPU, rundy 22–24, rundy gry 43–44 (2026-12-11)

- **Scalony solver GPU** (`claude/gpu-solver-0188b4`, 9ffb701 + f06893d; `--device cuda`, `anim_gpu.py`, `anim_triton.py`).
  - Gałąź wyszła z 34240c4 (runda 8). Koszt łokcia na CPU dostał od tego czasu `swivel.elbow_low_<side>` (runda 14), więc człon dopisano do jąder PyTorch w tym samym miejscu sumy (c31a9de).
  - Jądra Triton go nie mają: wyszukiwanie z `elbow_low` idzie dokładną ścieżką PyTorch.
  - Selftest na spec rundy 21 (fight_hold, bail_close_hand, cast_prep): łokieć 0,0000°, koszt ±1e-13.
  - Pełna runda (15 klipów) na GPU trwa 5–20 min zamiast 45–60 min na CPU.
  - Uwagi praktyczne:
    - 15 procesów wypieku CUDA na wariant przy dwóch wariantach naraz (30 kontekstów) padło: puste logi części. Wystarcza 7 na wariant.
    - Raz proces solvera padł przy starcie (rc 139) przy 7 startach naraz. Wypiek dolicza brakujące pozy, więc wynik jest pełny; sprawdzać `[solve]` w logu wypieku.
- **Kolana wg wzorca użytkownika** (`referencja_postawa_wedkarza/side90`: noga przednia prawie prosta, biodra między stopami).
  - Trzymanie miało przednie kolano 45°, tylne 27°. Miednica 3 cm wyżej i 10,5 cm do tyłu daje obie nogi przy zasięgu 0,973 (~27°).
  - Limit QA nóg 0,98 trzyma co najmniej ~23°, więc bardziej się nie da.
  - Hol: miednica 3,5 cm wyżej, 5 cm do przodu.
  - Runda 24:
    - szczyt zacięcia: 3 cm wyżej, 5 cm do przodu (tylne kolano 55° → ~45°);
    - szczyt pompowania: 5 cm do przodu;
    - lądowanie: 4 cm wyżej, 6 cm do tyłu (przednie 66° → ~56°).
  - Przesunięcia liczone na klatkach rundy 23 przeszukaniem (dy, dz) pod limit 0,977.
- **Prawa dłoń 5 mm wyżej (`lateral` 5 mm) w rzutach.** Wymagała trzech zmian:
  - drugi start solvera z rolką wędki −15° w rzutach z góry (inaczej basen z prawym nadgarstkiem odgiętym na 60–61°);
  - przedramię sprawdzane względem wędki do 92 % drogi do nadgarstka, a w rzutach z góry dalej od osi (8 / 6,5 cm), bo kolba 10–12 cm za siedziskiem wchodziła 10–12 mm w rękaw;
  - lewa dłoń na gałce 0,05 s przed końcem rzutu (było 0,15; przy 0,1 rzut boczny miał nadal 35,4° łokciowo).
- **Runda 22b2** (stara dłoń, `lateral` 10 mm, kolana): QA 0 FAIL, runda gry 43.
  - Codex, pozy: 01 8, 02 6, 03 7, 04 8, 05 8, 05b 7, 06 7, 07 8, 08 7, 09 8, 10 7, 11 8, 12 7, 13 7.
  - Prawa dłoń 4–7: środkowy i serdeczny otwarte wokół stopki w każdej pozie, w 08–11 kciuk sterczy.
  - Lewa dłoń 6–8: pozostałe palce przy gałce za ciasno podwinięte.
- **Runda 23:** nowa dłoń (`lateral` 5 mm) plus powyższe. QA 0 FAIL, runda gry 44.
- **Runda 24:**
  - kolana jak wyżej;
  - podwinięcie palców przy gałce o 7–9° luźniej;
  - wolna lewa dłoń przy biodrze z palcami zgiętymi o 6–10° mocniej, stopniowo od wskazującego.
  - `left_free.flex` dopisane do FINGER_ONLY: tryb suchy solvera kończy przed palcami.

### Rundy 25–27, runda gry 45, stopklatki z fabryki (2026-12-11)

- **Runda 25: prawa dłoń wyżej na rękojeści** (`lateral` −10 mm, `stem_offset` +10 mm, `lift_deepest`; kod w `anim_grip.py`).
  - Przyczyna otwartych palców: pętla palców obejmowała stopkę 2–3 cm pod rękojeścią.
  - `stem_offset`: przerwa między środkowym a serdecznym stoi 10 mm przed środkiem stopki. Przy 0 serdeczny wisiał prosto przy omiatanym obszarze kabłąka i rotora (zatrzymany na 4–17°).
  - `lift_deepest`: pętla podnoszenia dłoni podnosi też najgłębszy punkt dłoni, potem następuje `relax`. Kostka wskazującego w przedniej nakrętce: −2,8 mm → −1,3 mm.
  - Geometria Hokuto C2500S: stopka ma 17 mm wzdłuż wędki (16–20 mm pod osią) i 8 mm grubości.
    - Między środkowym a serdecznym musi więc zostać ~17 mm.
    - Serdeczny za stopką (warianty t1–t6: `stem_offset` −5..+5 mm, rozstaw 10–14°) zatrzymuje się prosto (5/17/13°) na omiatanym obszarze rotora. Przy `cross_deg` 40° palce biegną w dół i do przodu.
    - Szczelina między środkowym a serdecznym przy skórze: 1,8 mm.
    - Rura uchwytu kołowrotka ma promień 9 mm, tak jak obwiednia: palce leżą na niej (0,8 mm), więc luz nie bierze się z obwiedni.
- **QA rundy 25:** 3 rzuty z góry FAIL.
  - Prawy nadgarstek: 60,2–60,4° odgięcia w zamachu.
  - Lewy nadgarstek: 35,1–37,6° łokciowo w drodze do gałki.
  - Naprawa:
    - w rzutach z góry wagi limitów nadgarstka 1500 od połowy limitu (`excess_from` 0,5);
    - lewa dłoń na gałce 0,02 s przed końcem;
    - rzut boczny zachowuje 0,05 s (`cast.side.knob_early`, nowe w `anim_build.py`).
  - Odrzucone warianty:
    - sama waga (1500/3000): pręt w postaci 10,4 mm albo ramię w tułowiu 9 mm;
    - gałka wcześniej (0,1–0,15 s): łokciowe do 44°.
- **Codex, runda gry 45 (v06r25):**
  - pozy: 01 7, 02 7, 03 7, 04 8, 05 6, 05b 8, 06 8, 07 7, 08 7, 09 8, 10 7, 11 8, 12 8, 13 7;
  - prawa dłoń: 8 w trzymaniu, zwijaniu, kabłąku i hamulcu, 5–6 w zacięciu i holu (środkowy i serdeczny rozstawione wokół stopki);
  - lewa dłoń: 5–9.
- **Runda 26** (QA 0 FAIL jako v06r26b):
  - kolana wg wzorca:
    - szczyt zacięcia 2,5 cm wyżej i 10 cm w przód, wędka 8 cm w przód (sama miednica odginała prawy nadgarstek do 62,6°);
    - hamulec 2,5 cm wyżej i 6 cm w tył (3,5/7 cm: noga 0,980);
    - lądowanie 2 cm wyżej i 3 cm w tył (4/6 cm: ryba poza zasięgiem lewej ręki, 0,996);
  - ciężar w rzucie: miednica 3 cm dalej w tył na szczycie, 3 i 5 cm dalej w przód przy wypuszczeniu i w wymachu, obie 1,5 cm niżej;
  - wymach: dłoń 6 cm w przód i 3 cm wyżej;
  - szczyt pompowania: dłonie 7 cm wyżej;
  - wolna lewa dłoń w wymachu przesunięta razem z miednicą (w miejscu odginała nadgarstek do 68–72° i wchodziła 18 mm w tułów).
- **Stopklatki z fabryki** (pomysł użytkownika, `scratchpad/posestill.py`, do przeniesienia do `tools/angler_factory`):
  - render numpy z buforem głębokości z `frames.npz`, bez Unity;
  - te same chwile co `Smoke.Angler.cs` (FISHSIM_ANGLER_TURN): 8 stron plus obie dłonie z bliska;
  - ~30 s za 14 póz, wobec ~10 min rundy gry;
  - tryb `--shots` zapisuje pliki jak gra, więc `turn_review.py` i Codex działają na nich bez zmian.
  - Na stopklatkach rundy 26 użytkownik odrzucił łokcie: prawy odstawiony 12 cm w bok (po jego dawnej prośbie, teraz wycofanej) oraz lewy w wymachu (dłoń wsparta na biodrze).
- **Runda 27:**
  - prawy łokieć przy boku (`elbow_out_r` 3 cm, `elbow_low_r` 20 cm pod barkiem; bieguny bardziej w dół);
  - luźna lewa dłoń w wymachu przy udzie na prawie prostej ręce (0,86 m).

### Rundy 28–31: reguły anatomiczne ruchu (2026-12-11)

Reguły: [ANATOMIA_REGULY_RUCHU.md](ANATOMIA_REGULY_RUCHU.md), sekcje A–H. Limity trafiły do `qa.motion` w specu
(commit 225bffd) przed pierwszym pomiarem. Żadnego limitu nie zmieniono pod wynik.

- **Runda 28:** prawy łokieć luźno 12 cm pod barkiem w rzutach z góry (`elbow_low_r` [0,12; 0,06]), lewy 25 cm
  (wolna dłoń w wymachu stała „pod bokiem”).
- **Runda 29:** bez członu `elbow_out_r` (użytkownik wycofał rękę odstawioną od ciała). QA fabryki: 6 FAIL
  (cast_prep: wędka 11,4 mm w postaci; rzuty z góry: prawy nadgarstek 35,7–38,3° łokciowo; p70/p100: noga 0,980/0,981).
- **QA ruchu (`anim_motion.py`, wpięte w `anim_qa.py`):** reguły A–G klatka po klatce. Wynik `res["worst_elbow"]`
  to najgorszy moment łokcia w klipie, z którego powstają paski dla Codexa.
  - Pomiar bazowy: runda 26b 299 FAIL, runda 29 301 FAIL (bez poprawek ruchu).
  - Główne przyczyny:
    - szarpnięcie na szwie pętli (klatka 149/0; stan łokcia startował świeży w klatce 0);
    - szew bazowego Idle_Loop po 2,5 s (łydki, dłonie);
    - palce zgięte ponad zakres (MCP 95, PIP 105, DIP 80);
    - obojczyk opadał przy unoszeniu ramienia (udział ujemny);
    - prawy łokieć w trzymaniu wchodził do środka, przed brzuch (0,82 drogi od linii bark–nadgarstek, przywodzenie poziome 134°);
    - kolana 26–39° w staniu (limit 25°);
    - kolejność w rzucie odwrócona: łokieć zginał się 62 → 94° w zamachu i prostował dopiero po wyrzucie (szczyt 7–10 klatek po nadgarstku), a miednica ruszała 3–4 klatki po barku.
- **Narzędzia:**
  - `anim_stills.py --motion anim_qa.json`: paski co 2 klatki wokół najgorszego momentu łokcia (±8 klatek), z przodu i z boku, czerwony łańcuch na gorszej ręce;
  - `scratchpad/motion_codex.sh`: paski z listą kontrolną reguł dla Codexa, ocena „ruch łokcia” /10 na klip;
  - w grze `AnglerMotion.TraceFirstPerson` / `TraceNpc` zapisują `elbow_trace_fp.csv` i `elbow_trace_npc.csv` (smoke, `FISHSIM_SMOKE_DIR`);
  - `tools/angler_factory/game_trace.py` sprawdza te same limity (A łokieć, C1–C4, D) w śladzie z gry.
- **Runda 30 (kod):**
  - `swivel.elbow_line_r/_l` [0,1; 0,04]: koszt łokcia skierowanego do środka i, przy nadgarstku pod barkiem, w górę (C1); na CPU i GPU (ścieżka dokładna, bez jąder Triton), selftest 0,0000°;
  - `track_smooth_s` 0,15: klucze i bazowe Idle_Loop przez to samo okno Hanna, pętle okresowo;
  - pętla przeliczana raz przed zapisem klatek (stan łokcia i skrętu wchodzi w klatkę 0 taki, jak wychodzi z ostatniej);
  - `grips.curl_max_deg` (`anim_grip.CURL_MAX`): palce przycinane do zakresu z reguły A;
  - `clavicle.rhythm` 0,25 od 30°: obojczyk dokłada ćwierć uniesienia ramienia ponad 30° (F);
  - `stance.knee_max_deg` 23° (rzuty i lądowanie 55°): miednica unosi się pionowo, aż bardziej zgięte kolano zmieści się w limicie.
- **Runda 31 (spec):**
  - `cast.sequence`: rozpędzanie od środka na zewnątrz (E); tułów osiąga szczyt prędkości w 54 % zamachu, dłoń w 61 %, wędka przy wyrzucie, piąta część przeniesienia ciężaru już w pauzie;
  - dłoń przy wyrzucie 12 cm dalej z przodu, łokieć prostuje się w zamachu;
  - kolana w rzucie ≤ 38°, przy lądowaniu ≤ 40° (Dostęp, ujęcia 05 i 11: za głęboki przysiad); biodra w wymachu 1 cm za kostką przedniej stopy.
    Przy stopach 40 cm od siebie przednie kolano 38° i tylna noga < 0,975 długości spotykają się tylko tam.

### Runda 32: wypiek dwuprzebiegowy i pamięć (2026-12-11)

- **Runda 31 (wynik):** 150 FAIL (runda 30: 218). Zniknęły: palce MCP/PIP (27 → 1), zasięg nóg, łokciowe zgięcie
  prawego nadgarstka, wędka w postaci. Zostały: D szarpnięcia (64 + 12 „krok–stop–krok”), C2 obrót łokcia na klatkę 16,
  C3 prędkość łokcia 14, A rotacja wewnętrzna barku 10, nowe: lewa dłoń obok gałki 6, zasięg ręki 4.
- **Kod (runda 32, `anim_build.bake`, spec `bake_smooth`):**
  - przebieg 1 jak dotąd, klatka po klatce. Zapisuje:
    - koszt obrotu każdego łokcia wokół osi bark–nadgarstek (siatka co 2°, w układzie przenoszonym z klatki na klatkę jak w QA);
    - odsunięcia lewej dłoni od sprzętu;
    - przesunięcia miednicy z limitu kolan.
  - `plan_swivel`: obrót łokcia planowany na cały klip programowaniem dynamicznym (siatka 1°):
    - najmniejszy koszt przy obrocie w klatce ≤ 0,85 limitu QA (z prędkości nadgarstka i reguły C3);
    - `straight_deg` 12 przy prawie prostej ręce;
    - `turn_weight` 0,05 za °²;
    - pętla planowana na trzech okrążeniach, bierze środkowe;
    - na koniec okno Hanna `swivel_s` 0,1 s.
  - przebieg 2 z tymi przebiegami:
    - odsunięcia dłoni wygładzone z „największym w oknie” (`push_s` 0,15);
    - miednica zwykłym oknem (`pelvis_s` 0,15).
  - `stance.knee_shift_max_m` 0,02: gdzie samo uniesienie bioder nie mieści obu kolan, najmniejsze dalsze przesunięcie bioder, poziomo najwyżej 2 cm. Swobodny rzut na obie nogi cofał biodra o 3–5 cm, a lewa ręka sięgała wtedy 1,04 długości.
  - Szukanie wyjścia lewej dłoni ze sprzętu zbiorczo: wszystkie kierunki i kroki w jednym zapytaniu. Wcześniej trzy zapytania na krok, 140 z 160 s wypieku klipu.
- **Wyciek pamięci (zatrzymał komputer o 16:50):**
  - Przyczyna: zbiorcze zapytanie wysyłało do GPU do 2,2 mln punktów naraz. Tablice pośrednie (N, 10..80, 3) float64 przerosły 10 GB karty, a sterownik Windows przelał je do RAM-u hosta: 21–23 GB na proces.
  - Poprawka:
    - `anim_gpu` dzieli zapytania na porcje po 40 tys. punktów;
    - pamięć podręczna alokatora PyTorch ma limit `ANIM_GPU_MEM_GB` 2,5 GB na proces (bez niego trzymała 5 GB);
    - `anim_core.memory_guard` w `anim_build`, `anim_qa` i `anim_stills` przerywa proces z błędem powyżej 6 GB zbioru roboczego (`ANIM_MEM_LIMIT_GB`) albo 12 GB pamięci prywatnej (`ANIM_COMMIT_LIMIT_GB`), a na końcu wypisuje szczyty.
  - Szczyt procesu wypieku po poprawce: 2,3 GB zbioru roboczego, 5,0 GB prywatnej. PyTorch z CUDA zajmuje ok. 4,5 GB prywatnej pamięci, której prawie nie dotyka.
  - Uruchamianie procesów (`anim_build --jobs`, `anim_qa --jobs`):
    - kolejny proces startuje tylko wtedy, gdy wolny RAM po odjęciu 3 GB na każdy proces młodszy niż 90 s wynosi co najmniej 3 + 4 GB;
    - w wypieku dodatkowo, gdy wolna pamięć GPU starczy na limit nowego procesu i rosnących;
    - starty co 2 s.
    Wcześniej sześć procesów ruszyło w 12 s, każdy jeszcze z ok. 1 GB, i zostało 0,3 GB RAM-u.
  - `anim_build --resume` zachowuje już upieczone klipy. Etapy rundy (solver, wypiek, QA) idą osobno przez heavy-queue.

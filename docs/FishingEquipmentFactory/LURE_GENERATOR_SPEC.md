# Generator przynęt spinningowych (Project Precision, etap 1)

Wersja generatora **0.1.0** (2026-12-09), stan: **benchmark, niezaakceptowany przez użytkownika**.

Jedna parametryczna maszyna, która ze specu JSON buduje sztuczną przynętę spinningową: korpus, osprzęt (kotwice, kółka łącznikowe, oczka, trzonek, paletka, główka jigowa) i punkty montażowe. Wynik jest deterministyczny: ten sam spec daje ten sam plik. Marki i modele są wymyślone (Loirette, Nordvik, Saimaa Craft, Kawase, Bayou Bill, Highland Fly Co. z `tools/tackle/generate_tackle.py`). Kształty wynikają z typu przynęty, nie z konkretnego produktu.

Zakres docelowy (bez much i przynęt morskich):
- obrotówki: round, long, tail, headed, tail-spinner, spinnerbait;
- wahadłówki: classic, narrow, wide, jig; cykady;
- woblery: minnow, crank, jerk, popper, vib, pencil, shad, jointed swimbait;
- gumy: ripper, twister, worm, craw, stick, frog;
- główki jigowe i offsetowe, przypony, kotwice, kółka łącznikowe, agrafki, krętliki.

W etapie 1 zbudowano 6 benchmarków i arkusz kontrolny osprzętu (tabela niżej).

## Pliki

| Plik | Rola |
|---|---|
| `tools/equipment_factory/cad/lure_mesh.py` | siatki numpy: `Mesh`, siatka parametryczna `grid`, przeciąganie profilu po krzywej z ramkami minimalnej rotacji (`sweep`, `tube`), łuki, helisy, zaokrąglanie załamań ścieżki (`smooth_joins`), import B-rep (`from_shape`), zapis GLB (`write_glb`: mm → m, drzewo pivotów, materiały nazwane kluczami, extras) |
| `cad/lure_hardware.py` | osprzęt z tabel rozmiarów: `treble`, `split_ring`, `wire_eye`, `wrapped_loop`, `spinner_shaft`, `clevis`, `jig_hook`, `snap_swivel` |
| `cad/lure_bodies.py` | korpusy: `HardBody` (wobler z tabeli przekrojów, miseczka poppera, wgłębienia na oczy), `SoftBody` (guma z pierścieniami), `paddle`; blacha: `outline_spoon`, `blank` (B-rep build123d), `press` (tłoczenie), `revolve_mesh` |
| `cad/lure_families.py` | składanie rodzin: `wobbler` (też popper), `swimbait`, `spoon`, `spinner`, `softbait_jig`, `hardware_sheet`; klasa `Assembly` (węzły, punkty, przeguby, kości, kontrola masy) |
| `cad/lure_build.py` | CLI: spec → `<id>.glb` + `<id>.json` (manifest) |
| `efactory/lure_blender.py` | Blender headless: materiały Cycles, armatura gumowych ogonów, rendery clay i materiałowe, makra, ujęcie skali, eksport GLB do gry |
| `efactory/lure_mat.py` | materiały proceduralne Cycles: lakier woblera (gradient grzbiet/bok/brzuch, wzory, folia holograficzna, skrzela, lakier bezbarwny), blacha młotkowana i malowana, guma z brokatem i SSS, ołów malowany, przezroczysty ster, tęczówka oka |
| `cad/lure_render.sh` | `bash cad/lure_render.sh ID clay\|mat WIDOKI [RES] [SPP] [arg...]`, przez kolejkę `heavy-queue` |
| `specs/lure_*.json` | specy benchmarków i arkusza osprzętu |

Wyjścia (poza repozytorium): `X:\Gra\equipment-factory-builds\lures\` (`<id>.glb`, `<id>.json`, `renders\<id>\`).

## Układ współrzędnych i konwencje

- **Ramka przynęty = ramka glTF**: +Y w górę, +Z nos (w stronę żyłki), +X lewy bok przynęty. Generator liczy w mm, GLB jest w metrach.
- **Korzeń `Lure`** ma początek w punkcie holu: dalszy koniec oczka/kółka, w którym zaczepia żyłka (agrafka). Pod nim `Model` przesunięty o -tow; wszystkie części leżą w ramce korpusu (`Assembly.add_body`).
- **Części ruchome** to osobne węzły na swoich pivotach, z `extras.joint`:
  - `hinge` z osią: paletka na strzemiączku (oś X), segmenty swimbaita (oś Y, `limit_deg`);
  - `spin`: `BladeSpin`, obrót wokół trzonka (Z);
  - `ball`: kółka łącznikowe i kotwice;
  - `fixed`: oczka, ster;
  - `skinned`: gumowe ogony z kośćmi `Tail0..n` w manifeście (Blender dokłada armaturę przy eksporcie).
- **Części wiszące** (kółko, kotwica, agrafka): pivot to wewnętrzny szczyt własnego otworu. Lokalne -Y wskazuje kierunek zwisu, płaszczyzna otworu to lokalne YZ (normalna +X). `hang_point` to wewnętrzny dół otworu, na którym wisi następna część. Kolejne ogniwa łańcucha obracają płaszczyznę otworu o 90° (`Assembly.chain`), jak prawdziwe ogniwa.
- **Pozycja spoczynkowa**: kotwice odchylone do tyłu o `pose.hook_trail_deg` (przynęta w ruchu), paletka odchylona o `flare_deg`.
- **Punkty** to puste węzły `pt_*`:
  - `pt_LineTie`: hol;
  - `pt_HookN`: oczka kotwic;
  - `pt_EyeL/R`: oczy;
  - `pt_HingeN`: przeguby swimbaita;
  - `pt_BladeHole`: otwór paletki na strzemiączku (oś obrotu paletki niesie węzeł `BladeSpin`, `extras.axis`);
  - `pt_HookPoint`: grot haka jigowego;
  - `pt_CentreOfBody`: środek korpusu.

  Lista z pozycjami w mm jest w manifeście (`points_mm`).

## Spec (pola wspólne)

`id`, `family` (wobbler/popper/swimbait/spoon/spinner/softbait_jig), `shape`, `display` (marka, model, rozmiar, kolor), `game_item` (id przynęty w grze), `weight_g` (masa z gry), `hollow_mats`, `seed`, `dimension_status`, `pose`, `finish` (opis wykończenia dla `lure_mat.py`), `budgets` (master/hero/LOD1–3), `textures`, `references` („type study only”).

Pola rodzin:
- **wobbler/popper**:
  - `body.stations` = [t, góra, dół, półszerokość, wykładnik superelipsy] w ułamkach długości (PCHIP między stacjami), `nose_round`, `tail_round`, `cup.depth`;
  - `eye` {t, h, diameter, dimple, sink};
  - `lip` {angle_deg, length, root_width, width, insert, thickness};
  - `line_tie` {at nose|cup, ring};
  - `hooks` [{at belly|tail, t, ring, treble, phase}].
- **swimbait**: jak wobbler oraz `segments` [[t0, t1]...], `joint_gap`, `joint_round_front/rear`, `link`, `soft_tail` {stations, bones, paddle}.
- **spoon**:
  - `blank` {outline classic|narrow|wide, length, width, thickness (z masy), dish, holes};
  - `rings`, `treble`, `trail_deg`.
- **spinner**:
  - `shaft` {length, wire_d, eyes, wraps};
  - `blade` {outline round_blade|willow_blade, length, width, thickness, dish, finish};
  - `clevis`, `parts` (koraliki, korpus toczony z profilu z rowkami), `treble`, `flare_deg`.
- **softbait_jig**:
  - `jig_head` {weight_g → średnica kuli z gęstości ołowiu, collar, hook, eye_angle};
  - `soft_body` {length, stations, rings, paddle, bone_t}.

## Tabele osprzętu (wszystkie wartości: S = szacunek)

Typowe proporcje klas rozmiarów, odczytane z rysunków katalogowych i pomiarów ogólnie. Nie skopiowano liczb żadnego producenta i żadnej nie podajemy jako potwierdzonej.

| Kotwica | długość mm | prześwit mm | drut mm | oczko wewn. mm |
|---|---|---|---|---|
| #14 | 8,0 | 2,6 | 0,40 | 1,2 |
| #12 | 9,6 | 3,2 | 0,46 | 1,3 |
| #10 | 11,5 | 4,0 | 0,55 | 1,5 |
| #8 | 13,5 | 4,8 | 0,65 | 1,7 |
| #6 | 16,0 | 5,8 | 0,75 | 2,0 |
| #4 | 19,0 | 7,0 | 0,90 | 2,3 |
| #2 | 23,0 | 8,5 | 1,05 | 2,7 |
| #1 | 26,0 | 9,5 | 1,15 | 3,0 |
| 1/0 | 29,0 | 10,5 | 1,30 | 3,3 |

| Kółko łącznikowe | śr. zewn. mm | szerokość drutu mm | grubość mm |
|---|---|---|---|
| #0 | 4,2 | 0,55 | 0,32 |
| #1 | 5,0 | 0,65 | 0,38 |
| #2 | 5,7 | 0,75 | 0,42 |
| #3 | 6,5 | 0,85 | 0,48 |
| #4 | 7,5 | 1,00 | 0,55 |
| #5 | 8,6 | 1,15 | 0,62 |
| #6 | 10,0 | 1,30 | 0,72 |

Hak jigowy 90° (trzonek / prześwit / drut, mm):
- #2: 20 / 7,5 / 0,85
- #1: 23 / 8,5 / 0,95
- 1/0: 26 / 9,5 / 1,05
- 2/0: 30 / 11 / 1,15
- 3/0: 34 / 12,5 / 1,25
- 4/0: 38 / 14 / 1,35

Agrafka z krętlikiem: #3, #2, #1 (18/21/24 mm). Wykonanie prototypowe.

Masy z objętości zamkniętych siatek razy gęstość materiału (`DENSITY` w `lure_families.py`: ołów 11,34, mosiądz 8,5, stal 7,85, guma 1,1 g/cm³ …). Korpusy twardych woblerów są puste (ABS), więc ich masy się nie liczy. Grubość blachy wahadłówki wynika z masy w grze.

## Benchmarki etapu 1

| id | rodzina | z gry | wymiary (S) / (P) | masa: model / gra |
|---|---|---|---|---|
| `lure_minnow_90_perch` | wobler minnow, ster 42°, 2 × kotwica #6 na kółkach #3, kółko #2 na holu | l_wobbler_minnow_9_* (okoń) | korpus 90 mm (S), przekroje (P) | korpus pusty: nie liczona |
| `lure_spoon_classic_18_perch` | wahadłówka classic 65 × 23 mm, mosiądz, kółka #3, kotwica #4 | wahadłówka 18 g | grubość 1,86 mm z masy (P), wybrzuszenie 5,5 mm (P) | 18,5 g / 18 g |
| `lure_spinner_round_3_silver` | obrotówka round nr 3, paletka 26 × 19 × 0,5 mm młotkowana, strzemiączko, korpus toczony, kotwica #6 | obrotówka nr 3, 8 g | paletka nr 3 (S) | 7,4 g / 8 g |
| `lure_ripper_100_pearl` | ripper 88 mm + ogonek łopatkowy na główce 15 g (kula 12,97 mm z gęstości ołowiu), hak 2/0 | ripper 10 cm, główka 15 g | korpus i łopatka (P) | główka + hak 14,6 g / 15 g; guma 8,8 g osobno |
| `lure_swimbait_160_trout` | swimbait 3-częściowy 128 mm + miękki ogon 24 mm, 2 przeguby, ster 32°, 2 × kotwica #2 na kółkach #4 | swimbait 16 cm, 45 g | klasa 160 (S), segmenty (P) | balast wewnętrzny niemodelowany |
| `lure_popper_60_white_red` | popper 60 mm z miseczką, hol w miseczce, 2 × kotwica #8 | popper 6 cm, 9 g | klasa 60 (S) | korpus pusty |
| `lure_hardware_sheet` | arkusz kontrolny: kotwice #10–#2, kółka #2–#4, agrafka #2, hak 2/0 | — | (S) | — |

## Polecenia

```
X:/Gra/FishingSim/build/venv/Scripts/python.exe -I tools/equipment_factory/cad/lure_build.py tools/equipment_factory/specs/lure_minnow_90_perch.json
bash tools/equipment_factory/cad/lure_render.sh lure_minnow_90_perch clay side,top,q34 1600x1000 64
bash tools/equipment_factory/cad/lure_render.sh lure_minnow_90_perch mat side,q34,macro:eye:EyeL:0/-8/3:6 1600x1000 128
bash tools/equipment_factory/cad/lure_render.sh lure_minnow_90_perch mat q34 1600x1000 64 --scale
bash tools/equipment_factory/cad/lure_render.sh lure_ripper_100_pearl mat q34 800x500 16 --export X:/Gra/equipment-factory-builds/lures/game/lure_ripper_100_pearl.glb
```

Widoki: side, side_r, top, bottom, front, back, q34, q34_back, q34_low, q34_top oraz `macro:<nazwa>:<obiekt>:<dx/dy/dz mm>:<promień mm>`. Kamera ma obiektyw 100 mm i kadr dobrany automatycznie do bryły.

## Ograniczenia v0.1.0 (uczciwie)

- **GLB do gry nie ma jeszcze wypalonych tekstur.** Wygląd jest w proceduralnych materiałach Cycles. GLB generatora niesie tylko kolory bazowe kluczy materiałów. Wypalanie (albedo, normal, ORM 1024–2048) i LOD1–3 to następna wersja.
- Siatki master mają 106–343 tys. trójkątów. Budżety hero (40–80 tys.) nie są spełnione: decymacja należy do następnej wersji.
- Agrafka z krętlikiem jest w jakości prototypu.
- Reszta rodzin (crank, jerk, vib, pencil, shad, twister, worm, craw, stick, frog, spinnerbait, cykada, tail-spinner, offset) nie ma jeszcze ani specu, ani buildera.

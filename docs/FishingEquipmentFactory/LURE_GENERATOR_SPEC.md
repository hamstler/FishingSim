# Generator przynęt spinningowych (Project Precision)

Wersja generatora **0.8.0** (2026-12-10; blachy masterów wytłoczone na całej powierzchni, LOD-y spódniczek i drutów, sześć nowych rodzin metalowych), stan: **benchmark, niezaakceptowany przez użytkownika**. Wersja 0.1.0 (etap 1) i 0.2.0 były oceniane; użytkownik kazał poprawiać według list v0.2–v0.6 (VISUAL_QA.md), a w 0.7.0 dodać rodziny, rozmiary (3–4 na model) i do 10 kolorystyk.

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
| `cad/lure_hardware.py` | osprzęt z tabel rozmiarów: `treble`, `split_ring`, `wire_eye`, `wrapped_loop`, `spinner_shaft`, `clevis`, `jig_hook`, `offset_hook` (0.6.0; 0.7.0: parametr `neck`), `snap_swivel`, `skirt` (0.7.0: spódniczka / nogi żaby z pasków silikonu) |
| `cad/lure_bodies.py` | korpusy: `HardBody` (wobler z tabeli przekrojów, miseczka poppera, wgłębienia na oczy, wypukła pokrywa skrzelowa `relief`, segmenty swimbaita z czołami przegubów `segment_mesh`), `SoftBody` (guma z pierścieniami), `paddle`, `curl_tail` (sierpowaty ogon twistera, 0.6.0); blacha: `outline_spoon`, `blank` (B-rep build123d), `press` (tłoczenie), `revolve_mesh` |
| `cad/lure_families.py` | składanie rodzin: `wobbler` (też popper, crank, jerk, vib, pencil, shad), `swimbait`, `spoon`, `spinner`, `softbait_jig` (ripper, twister, robak; 0.7.0: rak, `tail.kind = craw`), `softbait_texas` (stick, 0.6.0), 0.7.0: `offset_head`, `tailspinner`, `bladebait` (cykada), `spinnerbait`, `frog`, `softbait_offset` (guma na główce offsetowej), `blade_part` (paletka jako część wisząca na kółku); `hardware_sheet`; klasa `Assembly` (węzły, punkty, przeguby, kości, kontrola masy) |
| `cad/lure_build.py` | CLI: spec → `<id>.glb` + `<id>.json` (manifest) |
| `efactory/lure_blender.py` | Blender headless: materiały Cycles, armatura gumowych ogonów, rendery clay i materiałowe, makra, ujęcie skali, eksport GLB do gry |
| `efactory/lure_mat.py` | materiały proceduralne Cycles: lakier woblera (gradient grzbiet/bok/brzuch, wzory, folia holograficzna, skrzela, lakier bezbarwny), blacha młotkowana i malowana, guma z brokatem i SSS, ołów malowany, przezroczysty ster, tęczówka oka |
| `efactory/lure_game.py` | eksport do gry: wypalanie materiałów do tekstur (albedo, ORM, normal) na nowym układzie Smart UV, decymacja do budżetów hero/LOD1–3, skóra ogonów, GLB na poziom, odczyt kontrolny i raport `<id>_game.json` |
| `cad/lure_game.sh` | `bash cad/lure_game.sh ID`: to samo przez kolejkę `heavy-queue`, wynik w `X:\Gra\equipment-factory-builds\lures\game\` |
| `cad/lure_lodcheck.py` | kontrola z odległości gry (0.6.0): rendery `--sizes` każdego poziomu porównane z hero tej samej szerokości (błąd koloru i obrysu w %), najtańszy poziom w tolerancji, arkusz z pikselami powiększonymi bez wygładzania |
| `cad/lure_render.sh` | `bash cad/lure_render.sh ID clay\|mat\|game WIDOKI [RES] [SPP] [arg...]` (`game` + `--glb PLIK`: render GLB z gry z jego własnymi, wypalonymi materiałami), przez kolejkę `heavy-queue` |
| `specs/lure_*.json` | specy benchmarków i arkusza osprzętu; od 0.7.0 także specy bazowe serii |
| `cad/lure_series.py` | serie (0.7.0): spec bazowy + rozmiary + kolorystyki → `BUILD/specs/<id>.json`, jeden plik na rozmiar |
| `cad/lure_catalog.py` | arkusz katalogowy serii (0.7.0): wiersze = rozmiary, kolumny = kolorystyki, ostatni wiersz = rozmiary w jednej skali |
| `specs/series/*.json`, `specs/series/palettes.json` | definicje serii i palety kolorystyk (0.7.0) |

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
  - `body.gill` {u, bulge, height mm, edge}: wypukła pokrywa skrzelowa, krawędź to łuk wypukły ku ogonowi, u = u0 + bulge·sin²φ; malowana linia skrzeli w `finish` (`gill_u`, `gill_bulge`) leży na tej samej krawędzi;
  - `eye` {t, h, diameter, dimple, sink};
  - `lip` {angle_deg, length, root_width, width, insert, thickness};
  - `line_tie` {at nose|cup|lip|back, ring}: `lip` (crank, 0.6.0) = oczko wtopione w górną ściankę steru, `s` mm od podbródka; `back` (vib) = oczko na grzbiecie w `t`, pochylone do przodu o `lean`;
  - `hooks` [{at belly|tail, t, ring, treble, phase}] (kilka `belly`: jerk z dwiema kotwicami pod brzuchem);
  - bez `lip`: przynęta bez steru (jerk, vib, pencil).
- **swimbait**: jak wobbler oraz:
  - `segments` [[t0, t1]...];
  - przegub kula–gniazdo:
    - czoło tylnego segmentu to pionowy walec o promieniu R = `joint_radius` × lokalna półszerokość wokół osi zawiasu;
    - gniazdo przedniego segmentu to walec R + `joint_gap` wokół tej samej osi, więc szczelina jest stała przy każdym skręcie;
    - `joint_edge_r` zaokrągla krawędź czoła;
  - `link`: ogniwa drutu na osi zawiasu, widać tylko drut w szczelinie;
  - `soft_tail` {stations, bones, paddle}.
- **spoon**:
  - `blank` {outline classic|narrow|wide, length, width, thickness (z masy), dish, holes};
  - `rings`, `treble`, `trail_deg`.
- **spinner**:
  - `shaft` {length, wire_d, eyes, wraps};
  - `blade` {outline round_blade|willow_blade, length, width, thickness, dish, finish};
  - `clevis`, `parts` (koraliki, korpus toczony z profilu z rowkami), `treble`, `flare_deg`.
- **softbait_jig**:
  - `jig_head` {weight_g → średnica kuli z gęstości ołowiu, collar, hook, eye_angle};
  - `soft_body` {length, stations, rings, paddle, bone_t} albo od 0.6.0 `tail` {kind paddle|curl|none}: `curl` = sierp twistera {width, length, turn_deg, thick_root, thick_tip, power, bone_s}: wstęga cienka w poprzek, zakręca w dół i do przodu, kości biegną po zakręcie; `none` = guma kończy się własnym zaokrągleniem (`tail_round`, robak).
- **softbait_texas** (0.6.0): guma na haczyku offsetowym za przelotową oliwką (zestaw bez zaczepów):
  - `bullet` {weight_g → średnica z gęstości ołowiu przy długości 1,75 D, bore, gap};
  - `hook` {size z `OFFSET_HOOKS`}: oczko i zagięcie Z w nosie gumy, trzonek pod brzuchem (spadek = promień gumy), kolano przez gumę, grot pod skórą grzbietu (wynik w notatkach budowy);
  - `soft_body` {length, stations, rings, bone_t}; początek układu = nos oliwki (wejście żyłki), punkt `LineTie` = oczko haczyka, oliwka ma przegub `slide` wzdłuż Z.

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

Hak offsetowy EWG (0.6.0; trzonek od zagięcia Z do kolanka / prześwit / drut / oczko wewn. / szyjka przed zagięciem, mm):
- #1: 22 / 8 / 0,8 / 1,8 / 3,2
- 1/0: 25 / 9 / 0,9 / 2,0 / 3,5
- 2/0: 28 / 10 / 0,95 / 2,1 / 3,8
- 3/0: 31 / 11 / 1,0 / 2,2 / 4,0
- 4/0: 34 / 12,5 / 1,1 / 2,4 / 4,3

Agrafka z krętlikiem: #3, #2, #1 (18/21/24 mm). Wykonanie prototypowe.

Krętlik łożyskowy z kółkami zgrzewanymi (`bearing_swivel`; korpus długość / średnica, kółko śr. zewn. / drut, mm):
- #1: 5,6 / 2,6, kółko 4,2 / 0,6
- #2: 6,4 / 3,0, kółko 4,8 / 0,7
- #3: 7,2 / 3,4, kółko 5,4 / 0,8
- #4: 8,2 / 3,9, kółko 6,2 / 0,9

Korpus: polerowana stal, lekka beczułka, fazki, zawinięty kapturek na dole z rowkiem zaciskowym. Z każdego końca wychodzi trzpień z małym oczkiem obróconym o 90° względem swojego kółka.

Przypon stalowy (`steel_leader`, rodzina `leader`): drut 7×7 w powłoce, średnica według wytrzymałości (S): 9 kg 0,36, 12 kg 0,45, 18 kg 0,54, 27 kg 0,64 mm. Tulejki zaciskowe 5 mm (6 mm od 0,5 mm drutu), owalne z dwoma wgnieceniami. Na górze krętlik łożyskowy, na dole agrafka (`snap_wire`, ten sam drut co w agrafce z krętlikiem). Drut wisi prosto: to poza spoczynkowa, wygięcie robi gra. Węzły: `Swivel` (obrót wokół osi Y), `Wire` (drut i tulejki), `Snap` (przegub kulowy); punkty `pt_LineTie` (wiązanie żyłki) i `pt_LureClip` (wpięcie przynęty).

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
| `lure_hardware_sheet` | arkusz kontrolny: kotwice #10–#2, kółka #2–#4, agrafka #2, krętliki łożyskowe #3 i #1, hak 2/0 | — | (S) | — |
| `lure_spoon_classic_18_holo` (0.3) | wahadłówka jak okoniowa, srebrna z naklejką holo i 5 półprzezroczystymi paskami | — | jak wyżej | 18,5 g |
| `lure_leader_steel_20_12kg` (0.3) | przypon stalowy 20 cm 12 kg, krętlik łożyskowy #3, agrafka #2 | — | (S) | 1,1 g |
| `lure_crank_70_firetiger` (0.6) | wobler crank 70 mm, ster 22°, hol na sterze, 2 × kotwica (brzuch, ogon) | l_wobbler_crank_* | korpus (S), przekroje (P) | korpus pusty |
| `lure_jerk_100_perch` (0.6) | jerk 100 mm bez steru, hol w nosie, 2 × kotwica pod brzuchem | l_wobbler_jerk_* | korpus (S), przekroje (P) | korpus pusty |
| `lure_vib_70_silver` (0.6) | vib 70 mm bez steru, hol na grzbiecie, 2 × kotwica (brzuch, ogon) | l_wobbler_vib_* | korpus (S), przekroje (P) | korpus pusty |
| `lure_pencil_90_roach` (0.6) | pencil 90 mm (stickbait powierzchniowy), hol w nosie, 2 × kotwica (brzuch, ogon) | l_wobbler_pencil_* | korpus (S), przekroje (P) | korpus pusty |
| `lure_shad_80_trout` (0.6) | shad 80 mm, ster 38°, 2 × kotwica (brzuch, ogon) | l_wobbler_shad_* | korpus (S), przekroje (P) | korpus pusty |
| `lure_twister_60_yellow` (0.6) | twister 60 mm z ogonem curl (`curl_tail`) na główce jigowej | l_softbait_twister_* | korpus i ogon (P) | guma osobno |
| `lure_worm_80_red` (0.6) | worm 80 mm na główce jigowej | l_softbait_worm_* | (P) | guma osobno |
| `lure_stick_100_motor_oil` (0.6) | stick 100 mm na zestawie Texas: ołów przelotowy 5 g (stożek z masy), hak offsetowy EWG 2/0 z grotem ukrytym w gumie | l_softbait_stick_10_motor_oil | ołów z gęstości (P), hak (S) | ołów 5 g |

## Polecenia

```
X:/Gra/FishingSim/build/venv/Scripts/python.exe -I tools/equipment_factory/cad/lure_build.py tools/equipment_factory/specs/lure_minnow_90_perch.json
bash tools/equipment_factory/cad/lure_render.sh lure_minnow_90_perch clay side,top,q34 1600x1000 64
bash tools/equipment_factory/cad/lure_render.sh lure_minnow_90_perch mat side,q34,macro:eye:EyeL:0/-8/3:6 1600x1000 128
bash tools/equipment_factory/cad/lure_render.sh lure_minnow_90_perch mat q34 1600x1000 64 --scale
bash tools/equipment_factory/cad/lure_game.sh lure_ripper_100_pearl
bash tools/equipment_factory/cad/lure_render.sh lure_ripper_100_pearl game q34 1200x750 64 --glb X:/Gra/equipment-factory-builds/lures/game/lure_ripper_100_pearl.glb
```

Od 0.6.0:
```
bash tools/equipment_factory/cad/lure_render.sh lure_ripper_100_pearl game top 900x600 32 --glb .../lure_ripper_100_pearl_lod3.glb --bend 12
bash tools/equipment_factory/cad/lure_render.sh lure_minnow_90_perch game q34 900x600 64 --glb .../lure_minnow_90_perch_lod2.glb --sizes 320,160,80,40
X:/Gra/FishingSim/build/venv/Scripts/python.exe -I tools/equipment_factory/cad/lure_lodcheck.py OUT lure_minnow_90_perch ...
```
`--bend DEG` gnie każdą kość miękkiej części o DEG w bok (kontrola wag skóry; kość główna stoi), `--sizes` renderuje widok w podanych szerokościach w pikselach na przezroczystym filmie (bez odszumiania; prefiks `v6px_<poziom>_` czyta `lure_lodcheck.py`, maska obiektu z alfy), `--frame PLIK.json` zapisuje kadr (środek i odległość kamery na widok) przy pierwszym renderze i czyta go przy następnych, więc wszystkie poziomy LOD mają ten sam kadr co hero.

Widoki: side, side_r, top, bottom, front, back, q34, q34_back, q34_low, q34_top oraz `macro:<nazwa>:<obiekt>:<dx/dy/dz kierunek kamery>:<promień kadru mm>`. Kamera ma obiektyw 100 mm i kadr dobrany automatycznie do bryły.

## Kieszenie i naklejka (0.3.0)

- `HardBody.add_slot(centre, e_width, e_normal, e_in, half_width, half_thick, depth, reach, soft)`: wciska powierzchnię korpusu wzdłuż `e_in` w prostokątnym oknie (szerokość × grubość) z miękką krawędzią `soft`. Działa po dołkach, w `mesh()` i w `segment_mesh`.
- Kieszeń steru (`lure_families.lip_slot`): szczelina o 0,2 mm szersza i ok. 0,35 mm grubsza od nasady steru, 0,7 mm głęboka u wylotu (`lip.pocket_depth`; `lip.pocket: false` ją wyłącza). Siatka korpusu ma rzędy co ok. 0,3 mm, więc ścianki są miękkie (0,28 mm): ostrzejsze rwały powierzchnię w piłę.
- Kieszeń ogniwa w nosie segmentu swimbaita: czapka cięcia z `cut["slot"]` (wysokość = drut ogniwa + `link_slot_clearance` 0,9 mm, szerokość do skrętu granicznego, głębokość do promienia czoła minus oczko). Ogniwo ma miejsce przy pełnym skręcie.
- Naklejka holo na wahadłówce (`finish.sticker`, `lure_mat.plate_paint`): komórki Voronoi 0,45 mm, odcień od kąta patrzenia i komórki, wymieszany ze srebrem; krawędź naklejki 0,08 mm uskoku. Paski (`bar_opacity`) leżą na naklejce.
  - Od 0.4.0 `sticker.outline` (rodzaj obrysu z `lure_bodies.OUTLINES`) wycina naklejkę po obrysie blachy: brzeg leży `inset` (udział szerokości) w głąb od obrysu w każdym przekroju; `v0` / `v1` ucinają ją prosto przed otworami.
  - `grazing` (0–1): przy skośnym widoku nasycenie rośnie do `saturation` × (1 + `grazing`), a domieszka srebra (`silver`) maleje; `hue_turn` to obrót odcienia od kąta (domyślnie 1,3).
  - `lure_blender.py --floor 0.2` podnosi dolną połowę świata studia (widoczną tylko w odbiciach) do szarości 0,2: lustra (krętlik, chrom) pokazują kształt zamiast czarnej podłogi.
- `lure_blender.py --yaw DEG` wygina segmenty swimbaita (Seg1, Seg2, …) wokół osi zawiasu.

## Eksport do gry (0.2.0, LOD poprawione w 0.3.0–0.5.0)

`efactory/lure_game.py` działa w Blenderze headless, przez `cad/lure_game.sh`.

Wypalanie:
- Części o wyglądzie proceduralnym dostają własny atlas: korpus, segmenty, guma, ogon, główka jigowa, wahadłówka, paletka. Klucze materiałów są w `BAKE_KEYS`.
- Atlas leży na nowym układzie Smart UV z upakowaniem wysp. UV mastera sterują materiałem proceduralnym, a potem są usuwane.
- Przebiegi emisji: kolor bazowy, szorstkość, metaliczność. Do tego normal w przestrzeni stycznej z reliefu shaderów: łuski folii, pory gumy, młotkowanie.
- ORM pakuje kanały tak: R = 1 (bez AO), G = szorstkość, B = metaliczność.
- Rozmiar tekstur to spec `textures.game`: 1024 do 10 cm, 2048 dla swimbaita 160.
- Lakier bezbarwny zostaje jako stała (KHR_materials_clearcoat).

Bez tekstur:
- haki, kółka, drut, przezroczysty plastik i oczy mają materiały czynnikowe mastera.

LOD:
- Hero: jeden współczynnik kolapsu dla wszystkich części (`DECIMATE`, zachowuje szwy UV, stoi przed armaturą). Każda część zachowuje min. 48 trójkątów.
- LOD1–3: części drutowe (kotwice, kółka, oczka, trzonek) nie są decymowane. Biorą siatkę tego samego węzła z buildu generatora o mniejszej gęstości: `LURE_TESS` 0,15 / 0,08 / 0,05 w `cad/lure_mesh.py`, buildy w `lures\tess\tNNN\`, robi je `cad/lure_game.sh`.
  - `LURE_TESS` działa tak:
    - ścieżka drutu: udział punktów według indeksu, więc gięcia zostają gęstsze;
    - boki przekroju: √TESS (min. 5, poniżej 0,15 min. 4);
    - pierścienie czapek;
    - kółka łącznikowe;
    - zadziory są pomijane poniżej 0,3.
  - Decymacja zwijała drut 0,3 mm w czarne płetwy.
- Korpusy dzielą to, co druty zostawią z budżetu (min. 25 % budżetu, do 0.3.0 35 %).
- Budżety ze spec `budgets` (hero, lod1, lod2, lod3). LOD2–3 w 0.2.0 są podniesione do tego, co mieści osprzęt (VISUAL_QA.md).
- Od 0.3.0:
  - minimum na część to 24 trójkąty, a decymacja poprawia współczynnik do 3 razy według zmierzonej liczby trójkątów (kolaps chybia przy małych współczynnikach);
  - kółka łącznikowe na LOD3 (`LURE_TESS` < 0,06) mają 1 zwój zamiast 2;
  - normal mapa jest wypalana na każdy poziom osobno, high→low: kopia mastera z materiałami proceduralnymi (geometria + relief shaderów), Cycles selected-to-active na zdecymowaną siatkę tego poziomu, w jej własnej przestrzeni stycznej (`<część>_normal_lodN.png`, rozmiar tekstury / 2^N, min. 128). Mapa z mastera nałożona na zdecymowaną siatkę dawała smugi na cienkich blachach (paletka obrotówki).

Wynik:
- `<id>.glb` (hero), `<id>_lod1..3.glb`, `<id>_textures\`;
- raport `<id>_game.json`: trójkąty na poziom, obrazy, skóry, punkty `pt_*`, węzły z przegubami. Raport powstaje z odczytu JSON-a gotowego GLB.

- Od 0.4.0 (LOD2–3, `LURE_TESS` ≤ 0,1):
  - węzły z `lod_rebuild` (Plate wahadłówki, Blade obrotówki, JigHead) generator buduje od nowa w niskiej rozdzielczości zamiast decymacji: `lb.blank_lod` (obrys próbkowany po długości łuku, 115·√TESS punktów, pierścienie do środka z wąskim pierścieniem fazki 0,6 grubości od obrysu, prosty rant, bez otworów), główka z profilu po długości łuku (48·TESS^0,6 punktów, 96·TESS^0,7 boków, min. 8 i 12);
  - `lure_game.py` (`swap_wires(..., rebuild=True)`) bierze je z buildu `LURE_TESS`, nie decymuje ich i wypieka im własny atlas poziomu z materiałów proceduralnych na nowej siatce (`bake_object(..., level=...)`, `<część>_<kanał>_lodN.png`). UV planarne blach i przestrzeń obiektu są takie same jak w masterze, więc wzór się zgadza;
  - wypiek selected-to-active z mastera nie nadaje się do blach: przy wahadłówce wygiętej na 5,5 mm cięciwy siatki LOD leżą pod licem mastera, promienie przebijały blachę i trafiały w drugą stronę (obrzeże lica srebrne lub czarne, plama farby na spodzie).

- Od 0.5.0:
  - przebudowywane są też: guma rippera i ogon swimbaita (`soft_lod_size`, bez żeber w geometrii; `lod_normal_from_master`: albedo i ORM z materiałów na nowej siatce, normal z mastera selected-to-active z klatką 1 mm i zasięgiem 3 mm), korpus i koraliki obrotówki (`turned_lod`: profil po długości łuku 110·TESS punktów, 96 / 64 boki × TESS^0,75, bez rowków; to części bez tekstur, więc przechodzą zwykłą drogą drutów), strzemiączko (`hw.clevis` reaguje na `LURE_TESS`; na LOD3 bez pierścieni na drucie), oczy główki (16 punktów, na LOD3 wachlarz z 10);
  - po podmianie siatki części ze skórą `weigh_soft` liczy wagi od nowa (grupy wierzchołków są w siatce: podmiana je gubiła i GLB wychodził bez skóry);
  - obraz normal mapy poziomu jest przed wypiekiem wypełniony płaską normalną, więc chybione promienie nie zostawiają czarnych pikseli.

- Od 0.7.1 (budżety LOD2–3 po kontroli serii 0.7.0, gdzie 52 poziomy były ponad budżetem):
  - druty na LOD2–3 (`LURE_TESS` < 0,15) kończą się płaską czapką zamiast półkuli; haki jigowe i offsetowe nie mają zadziorów poniżej 0,3 (jak kotwice);
  - kółko łącznikowe na LOD2–3 ma 1 zwój o prostym przekroju płaskownika (`rounded_rect2d(..., 0)`): 96 zamiast 384 trójkątów;
  - spódniczka i nogi żaby na LOD-ach: 60 / 32 / 20 % pasków (min. 6), każdy szerszy o √(stosunek), najwyżej 1,8 raza; zostają paski mastera (losowania robione dla wszystkich, reszta pominięta), bo nowe losowanie dla mniejszej liczby kładło je gdzie indziej niż na hero (12–31 % obrysu w kontroli z odległości gry); przekrój: LOD1 zaokrąglony 1, LOD2–3 prostokąt i 4 rzędy;
  - spódniczka i nogi (`kind: skirt`, `lod_rebuild`) są podmieniane na wersję generatora na każdym LOD-zie, także LOD1, i wypiekane na nowo: decymacja mieszała kolory pasków (kolor paska wybiera UV u);
  - kopczyki oczu żaby na LOD2–3: profil 7 punktów, 12 boków;
  - `soft_lod_size`: liczba pierścieni nie rośnie z długością gumy (udział długości 88 mm ograniczony do 0,75–1, bo LOD wybiera się po wielkości na ekranie); na LOD3 12 boków zamiast 8;
  - budżety: zestaw na główce offsetowej dostaje do budżetów gumy LOD2 +250, LOD3 +100 (`OFFSET_RIG_BUDGET_ADD` w `cad/lure_series.py`: główka, sprężynka i hak offsetowy); żaba LOD2 3000, LOD3 1900 (dwa oczy z kopułkami, dwa kopczyki, hak podwójny, dwie nogi po min. 6 pasków); spinnerbait LOD2 4800, LOD3 2700; tail-spinner LOD3 1500;
  - sprawdzone i odrzucone dla blach: tekstura LOD2–3 512 / 256 px zamiast 256 / 128 i gęstsza czasza (8 pierścieni na LOD2) nie zmieniły błędu koloru w kontroli z odległości gry (wahadłówka 8,7 → 8,8 / 9,0 %, obrotówka bez zmian), więc zostały wycofane.
- Od 0.8.0 (otwarte punkty 0.7.1):
  - **blachy** (wahadłówki, paletki): przyczyną błędu LOD2–3 był master, nie LOD. Płaską ścianę blanku OCC tesseluje kilkoma długimi cięciwami (do 22 mm), a `press()` przesuwa tylko wierzchołki, więc czasza mastera, hero i LOD1 nie była wytłoczona w środku (dno 1,9 mm za płytko). Przebudowana blacha LOD2–3 miała czaszę prawdziwą i dlatego różniła się od hero. Teraz `lure_bodies.refine` dzieli przed tłoczeniem każdą krawędź dłuższą niż `PRESS_EDGE` (0,05 szerokości blachy, wahadłówka 65 × 23 mm: 1,15 mm) w połowie, zgodnie dla sąsiednich trójkątów (siatka zostaje szczelna: objętość mastera i LOD2 963 / 962 mm³). `blank_lod` próbkuje obrys osobno po obu stronach, z oboma czubkami (równe próbkowanie po łuku ucinało tylny czubek, 1,2 mm z 65 mm). Sprawdzone też: LOD2–3 z decymacji mastera zamiast przebudowy daje błąd koloru 14–18 % (gorzej), więc przebudowa zostaje;
  - normalne blach na LOD2–3 są wypiekane z mastera (`PLATE_NORMAL_FROM_MASTER`, wyłącza `LURE_PLATE_NFM=0`): po poprawce tłoczenia master i przebudowana blacha leżą na sobie, a polerowana blacha jest najbardziej czuła na normalne (willow LOD2 7,9 → 6,2 %, wahadłówka LOD3 mieści się od 160 px);
  - paletki wieszane na kółku (`Assembly.chain`: tail-spinner, willow spinnerbaitu) gubiły flagę `lod_rebuild` (szła tylko jako `part_lod_rebuild`) i na LOD2–3 były decymowane z mastera; teraz flagi `lod_*` przechodzą wprost;
  - **haki**: sam próg wygładzania (`SMOOTH_ANGLE` 100° dla drutu i haków) nie zmienił niczego: normalne były gładkie. Przyczyną jest odbicie: czarny polerowany hak o 4 bokach odbija softbox całą ścianą i wychodzi jasnoszary, a na hero ten sam odblask to cienka linia uśredniona w pikselu. Pojedyncze haki (jigowe, offsetowe) mają na LOD-ach co najmniej 6 boków (`SINGLE_HOOK_MIN_SIDES`, `tube(..., n_min)`), a haki na LOD2–3 dostają materiał `game_<klucz>_far` o szorstkości co najmniej 0,5 (`LOD_HOOK_ROUGH`; zastępuje uśrednione odbicie, jak specular anti-aliasing), co nie kosztuje trójkątów;
  - sprężynka główki offsetowej: `tube()` zostawia na LOD-ach udział `LURE_TESS` punktów, więc z 2,5 zwoju zostawały 3 punkty na zwój i zygzak; teraz zostaje co najmniej 8 na zwój;
  - **paski spódniczki leżą płasko na kołnierzu** (master też): szerokość wokół kołnierza, grubość promieniowo, jak paski cięte z arkusza silikonu. Do 0.7.1 `sweep` kładł pierwszą oś przekroju (szerokość) wzdłuż promienia, więc paski stały na sztorc, a płaskie wstążki LOD-ów leżały: w kontroli z odległości gry całe paski były szerokie na hero i cienkie na LOD2 (i odwrotnie);
  - **spódniczki, nogi żaby, włos kotwicy**: każdy poziom ma wszystkie paski mastera na ich własnych torach (podzbiór szerszych pasków zmieniał obrys o 12–31 %). Hero (nowy poziom `LURE_TESS` 0,4, budowany przez `lure_game.sh` jako `tess/t040`, `swap_wires(..., skirts_only=True)`; decymacja mastera rwała cienkie paski na strzępy) i LOD1 mają paski o przekroju prostokąta; LOD2–3 płaskie wstążki (`flat_ribbon`) z drugim paskiem w poprzek o szerokości grubości paska (`cross`): sama wstążka widziana z boku znikała, a pasek mastera pokazuje wtedy swoje 0,3 mm (nogi żaby traciły całe paski). Paski spódniczek mają na poziomach gry 1,5 raza więcej rzędów (`rows_scale` 1,5: przy 4–5 rzędach na LOD2–3 cięciwy przecinały fale pasków o 1–2 mm i końce pasków lądowały gdzie indziej niż na hero). Włos kotwicy (0,18 × 0,08 mm, gęsty) to skrzyżowane wstążki już od LOD1, z mniejszą liczbą rzędów (`ribbon_tess` 0,3, `rows_scale` 0,75, `min_rows` 3);
  - **układ wypieku pasków** (`lure_game.strand_layout`): Smart UV kładł długie, faliste paski w mapach, które zawijały się na siebie i na sąsiednie paski, więc na małym atlasie kolor jednego paska przykrywał drugi (biało-czerwona spódniczka wychodziła na LOD2 prawie biała). Teraz każdy pasek ma własną kolumnę atlasu (u z generatora = numer paska, v = długość, miejsce w kolumnie z osi głównej przekroju), kolumny w k pasmach (co najmniej 6 tekseli szerokości), a opaska na kołnierzu ma pasek przy prawej krawędzi;
  - decymacja nie przekracza budżetu (do 0.7.1 dopuszczała +2 %); koraliki na LOD3 mają profil z 4 punktów (−64 trójkąty na obrotówce: LOD3 obrotówek mieścił się w 1400 tylko z tolerancją);

## Serie, rozmiary i kolorystyki (0.7.0)

Seria (`specs/series/<seria>.json`) to model w kilku rozmiarach i kolorystykach:
- `base_spec`: spec bazowy z `specs/`;
- `id`: wzór nazwy, np. `lure_minnow_{size}`;
- `length_key`: ścieżka długości, od której skaluje się reszta; bez niej (główki, cykady, spinnerbaity) rozmiary podają wszystko jawnie;
- `game`: wzór id przedmiotu w grze, np. `l_wobbler_minnow_{game_size}_{game_colour}`; `game_item` wpisuje się tylko, gdy istnieje `data/tackle/baits/<id>.tres`;
- `sizes`: `key`, `length` (mm), `weight_g`, `label`, `game_size` oraz `set` (ścieżka → wartość, np. `hooks/*/treble`, `jig_head/hook`, `rings/Line`);
- `colourways`: `key` z palety, `base: true` dla kolorystyki speca bazowego, opcjonalnie `finish` z nadpisaniami (np. kolor paletki tail-spinnera, nogi żaby).
- `rigs` (gumy): inne uzbrojenie tych samych gum, np. `{"key": "offset", "label": "główka offsetowa", "family": "softbait_offset", "sizes": {"6": {"weight_g": 5}, ...}}`. Każdy wymieniony rozmiar dostaje drugi spec `<id>_offset` (bez główki jigowej / ołowiu przelotowego, z blokiem `offset_head` według masy z tabeli `OFFSET_RIG_ROWS`, te same kolorystyki, bez przedmiotu w grze).

`cad/lure_series.py` rozwija serię w pełne specy, jeden plik na rozmiar:
- wymiary w mm skalują się tabelą `SCALE` (wykładnik s = nowa długość / bazowa: korpus 1, drut i oczka 0,5, oczy 0,8, grubość steru 0,7, profil korpusu obrotówki 1);
- osprzęt nie skaluje się płynnie, tylko z tabel rozmiarów: kotwice, kółka, haki i masę ołowiu podaje `set` każdego rozmiaru;
- tekstury: 2048 powyżej 100 mm, niżej 1024.

Każdy rozwinięty spec ma `colourways` (klucz, nazwa, przedmiot w grze, pełny `finish`), a `finish` / `colourway` to kolorystyka pierwsza. Spec jest deterministyczny: te same pliki serii dają te same specy.

`specs/series/palettes.json` trzyma kolorystyki w grupach. Grupa wynika z `finish.kind` speca bazowego:
- `hard`: lakier woblera, tail-spinnera;
- `plate`: wahadłówka, cykada;
- `blade`: paletka obrotówki;
- `soft`: gumy, żaba;
- `lead`: główka;
- `spinnerbait`: główka, spódniczka i paletki.

Zasady palety:
- kolory w palecie są w sRGB `#rrggbb`, rozwinięcie zamienia je na liniowe;
- `null` usuwa klucz speca bazowego;
- kropki woblera: `pitch_rel` = rozstaw jako udział długości, `dot_mm` = promień kropki jako udział rozstawu (komórki voronoi);
- kropki blach: `dot_rel` / `pitch_rel` = udziały szerokości blachy.

Kolorystyki różnią się tylko wykończeniem, geometria rozmiaru jest jedna:
- `lure_game.py` wypala każdą kolorystykę na ten sam atlas UV (albedo i ORM) do `<id>_textures/<klucz>/` z tymi samymi nazwami plików;
- mapa normalnych jest wspólna;
- `<id>_colourways.json` podaje każdą kolorystykę: klucz, nazwę, przedmiot w grze, katalog tekstur (null = domyślna) i kolory części bez tekstury (`factors`: hak, kółka, oczy).

W grze zmiana kolorystyki to podmiana tekstur i współczynników materiału na tym samym modelu. 10 kolorystyk woblera 90 mm to 1 min 37 s pieczenia (hero + LOD1–3 + 9 dodatkowych wypieków).

Polecenia:
```
X:/Gra/FishingSim/build/venv/Scripts/python.exe -I tools/equipment_factory/cad/lure_series.py --all
X:/Gra/FishingSim/build/venv/Scripts/python.exe -I tools/equipment_factory/cad/lure_build.py X:/Gra/equipment-factory-builds/lures/specs/lure_minnow_90.json --out X:/Gra/equipment-factory-builds/lures
bash tools/equipment_factory/cad/lure_game.sh lure_minnow_90
PREFIX=cat_ bash tools/equipment_factory/cad/lure_render.sh lure_minnow_90 mat q34 640x400 32 --colourways 1
PREFIX=cat_lineup_ bash tools/equipment_factory/cad/lure_render.sh lure_minnow_90 mat side 640x400 32 --dist 0.42
X:/Gra/FishingSim/build/venv/Scripts/python.exe -I tools/equipment_factory/cad/lure_catalog.py OUT wobbler_minnow
```
`lure_render.sh` i `lure_game.sh` czytają spec z `specs/`, a gdy go tam nie ma, z `BUILD/specs/`. `--colourways 1` renderuje każdą kolorystykę jako `<prefiks>cw_<klucz>_<widok>.png`. `--dist M` ustawia stałą odległość kamery (m), żeby rozmiary serii stały w jednej skali.

## Nowe rodziny (0.7.0)

- **Główka offsetowa** (`offset_head`, osobny produkt):
  - ołowiana główka (kula, „football”, jajo) odlana na szyjce haka offsetowego;
  - oczko wychodzi z nosa, za główką spirala z drutu, na którą wkręca się gumę;
  - średnica główki z masy ołowiu (P); hak 1/0–4/0 z `OFFSET_HOOKS` (S);
  - wykończenie `lead`: `head_rough` / `head_coat` (goły ołów 0,55 / 0, farba proszkowa 0,22 / 0,6).
- **Tail-spinner** (`tailspinner`):
  - wysoki, płaski korpus z ołowiu malowany jak wobler (materiał `lead_body` = lakier woblera, gęstość ołowiu), oczy 3D;
  - oczko na grzbiecie, kotwica na kółku pod brzuchem, a na ogonie wirująca paletka Colorado na kółku;
  - długość korpusu dobrana tak, żeby masa zgadzała się z grą (7 / 10 / 14 / 20 g; zbudowane 6,90 / 10,01 / 14,18 / 20,22 g).
- **Cykada** (`bladebait`):
  - stalowa blacha o obrysie ryby, pionowa, malowana z obu stron (`spoon_paint` na obu ścianach);
  - ołowiany brzuch owinięty wokół dolnej przedniej krawędzi (`lead_plate`, ta sama farba i UV co blacha), jego przekrój skalowany do masy;
  - trzy otwory na grzbiecie (kółko w jednym = punkt holowania, pozostałe zmieniają pracę), kotwice na kółkach za ołowiem i w ogonie;
  - obrys próbkowany po długości łuku i zaokrąglony ogon: przy obrysie z punktami zagęszczonymi przy nosie fazka B-rep się nie udawała;
  - wykończenie `face_rough`: płaska polerowana blacha odbijała w studiu tylko ciemne tło i wychodziła czarna.
- **Spinnerbait** (`spinnerbait`):
  - jeden drut zgięty w V z pętlą R na wierzchołku (punkt holowania);
  - dolne ramię wchodzi w ołowianą główkę na haku jigowym (grot do góry) ze spódniczką na kołnierzu;
  - górne ramię niesie paletkę Colorado na strzemiączku między mosiężnymi koralikami (przegub `spin` wokół ramienia, `hinge` paletki), a na końcu willow na kółku;
  - masa główki to masa z gry minus osprzęt (S).
- **Spódniczka** (`lure_hardware.skirt`):
  - opaska na kołnierzu i 40–64 płaskie paski silikonu, rozchylone, lekko opadające i falujące (deterministycznie z `seed`);
  - UV u = numer paska, więc materiał `skirt` przydziela paskom kolory według udziałów `skirt_colours`, opcjonalnie z płatkami (`skirt_flake`).
- **Rak** (`softbait_jig`, `tail.kind = craw`):
  - segmentowany odwłok i głowotułów (pierścienie);
  - szczypce: płaska dłoń i dwa palce na cienkim ramieniu, każde jako węzeł z osią w barku;
  - trzy pary odnóży i dwa czułki, każde jako węzeł z osią u nasady;
  - przynęta jest uzbrojona odwłokiem na haku, szczypce ciągną się z tyłu.
- **Guma na główce offsetowej** (`softbait_offset`, uzbrojenie bezzaczepowe):
  - dowolna guma z `softbait_jig` (ripper, twister, robak, rak) albo stick, nosem wkręcona na spiralę główki aż do ołowiu;
  - kolanko haka siedzi w nosie, trzonek biegnie w gumie wzdłuż brzucha, łuk wychodzi w górę, a grot leży tuż pod skórą grzbietu (0,5 mm gumy nad nim); gdy guma jest cieńsza od prześwitu haka, grot wychodzi przez grzbiet i na nim leży („Texposed”), a notatka buildu podaje, o ile;
  - rozmiar haka `auto`: największy haczyk, którego łuk mieści się w 90 % długości gumy, a prześwit (z drutem) w najcieńszym miejscu gumy wzdłuż ramienia grotu z zapasem 20 %; opad haka dobrany tak, żeby ramię grotu leżało pod najniższym miejscem grzbietu, a trzonek nad brzuchem aż do łuku;
  - główka i jej osprzęt jak w produkcie `offset_head` (wspólny kod `_offset_head_parts`), masa ołowiu z rozmiaru uzbrojenia; `OFFSET_HOOKS` dostał #4 i #2 (S) dla gum 3–5 cm;
  - punkty: `pt_LineTie` (oczko), `pt_Keeper` (koniec spirali), `pt_Nose` (nos gumy; od 0.7.0 także w gumach na główce jigowej), `pt_HookPoint`; to styk dwóch produktów, gdyby gra składała gumę i główkę osobno.
- **Żaba** (`frog`):
  - pusta guma (materiał `soft_hollow`; masa powłoki S w specu, liczona osobno);
  - podwójny hak: trzon w środku wzdłuż brzucha, oczko wystaje z nosa, łuki wychodzą z tyłu, a groty leżą na grzbiecie po obu stronach;
  - kształt (poprawiony na uwagę użytkownika, że żaba „nie wygląda jak prawdziwa przynęta”): z góry kropla, czyli wąski zaokrąglony pyszczek, najszerzej w 60–80 % długości i szeroki tył między nogami; z boku niski kopulasty grzbiet i płaski brzuch (superelipsa 2,4–2,9);
  - oczy 3D na kopczykach z tej samej gumy (`eye/mound`), wysoko na głowie (`eye/h` 0,82);
  - nogi: dwa osobne pęczki pasków ze spódniczki (`LegL`, `LegR`), wychodzące z tylnych narożników i rozchylone na zewnątrz (`legs/splay_deg`), każdy z osią przy korpusie;
  - malowanie (`soft_plastic`, 0.7.0): ciemniejszy grzbiet (`soft_back`), jasny brzuch (`soft_belly`, `soft_belly_to`), nieregularne plamy na grzbiecie i bokach (`soft_spots`: kolor, wielkość w mm, udział komórek), brodawkowata skóra (`skin_mm`).

## Nowe rodziny (0.8.0): metal z katalogu gry

Sześć kształtów, które gra ma w katalogu (`tools/tackle/generate_tackle.py`), a fabryka jeszcze nie miała. Każdy to seria 3–4 rozmiarów z 8–10 kolorystykami; masy zbudowanych modeli zgadzają się z grą w granicach 4 %.
- **Obrotówka wydłużona** (`spinner_long`, Loirette Saule): paletka willow (`willow_blade`, 34 × 13 mm dla nr 3, płytka czasza z żebrem), wąsko odchylona (15°), dłuższy mosiężny korpus; nr 1–4 (3 / 6 / 9 / 17 g).
- **Obrotówka z chwostem** (`spinner_tail`, Loirette Plumet): okrągła paletka i kotwica uzbrojona włosiem (`_dressed_treble`): pęczek 72 włosów 1,5 × długości kotwicy, przywiązany nicią pod oczkiem i spływający wzdłuż trzonka za łuki. Materiał `tail_hair` (matowa keratyna z połyskiem, kolory włosów jak spódniczka z `tail_colours`, ciemniej przy wiązaniu). Paleta `tail`: 8 kolorystyk (paletka + włos); nr 2–4 (6 / 10 / 16 g); budżety 45000 / 9000 / 3300 / 2100 (72 włosy jako skrzyżowane wstążki).
- **Obrotówka z ołowianą główką** (`spinner_headed`, Loirette Plombée): pocisk z ołowiu odlany na trzonku przed paletką (`front_stack`, `_spinner_lead_head`); promienie profilu skalowane tak, żeby ołów ważył masę z gry minus osprzęt (P), malowany (`lead_paint`) z dwoma oczami; 4 / 7 / 12 / 18 g; budżety LOD2 / LOD3 2900 / 1550 (obrotówka 2500 / 1400 plus główka z oczami).
- **Wahadłówka wąska** (`spoon_narrow`, Nordvik Sild): obrys `narrow`, 60 × 14 mm dla 14 g, grubość z masy (2,7 mm), lekki skręt 5°; 10 / 14 / 22 / 30 g.
- **Wahadłówka szeroka** (`spoon_wide`, Nordvik Brede): obrys `wide`, 70 × 32 mm dla 15 g, cienka (1,0 mm), szeroka płytka czasza; 5 / 8 / 15 / 24 g.
- **Pilker** (`spoon_jig`, Nordvik Stål Jig): gruba stalowa sztabka (obrys `narrow`, 80 × 17 × 5,1 mm dla 40 g; grubość z masy stali), prawie płaska z lekkim wygięciem w banan, zaokrąglone krawędzie, duże kółka i kotwica; 12 / 20 / 40 / 60 g.

## Ograniczenia (stan 0.8.0, uczciwie)

- Tęcza holo zależy od kąta patrzenia; wypiek do gry utrwala widok na wprost, więc w GLB naklejka jest prawie srebrna. Prawdziwe holo w grze potrzebuje maski naklejki i shadera po stronie Unity.
- Blachy LOD2–3 nie mają otworów (poniżej piksela w tych odległościach); kółko przechodzi przez pełną blachę.
- Guma rippera na LOD3 ma 12 boków (od 0.7.1; wcześniej 8): żebra są tylko w mapie normalnych.
- Budżety LOD3 obrotówki (1400) i wahadłówek (1000) podniesione do tego, co zajmuje osprzęt z blachą; mniej dałoby tylko uproszczenie kotwicy lub paletki poniżej czytelności.
- Brokat gumy (płatki 0,28 mm) jest mniejszy niż teksel atlasu 1024: w grze zostaje tylko średni kolor.
- Swimbait: balast wewnętrzny nie jest modelowany.
- Przypon wisi prosto (poza spoczynkowa); gięcie drutu jest po stronie gry.
- Gięcia (`--bend`) nowych rodzin 0.7.0 nie sprawdzałem; kontrolę „z odległości gry” przeszły w 0.7.1–0.8.0 (VISUAL_QA).
- Paski spódniczki i nogi żaby są sztywne (w manifeście `skinned_hint`): kołysanie zostaje po stronie silnika (tkanina albo łańcuch kości).
- Paletka willow (spinnerbait) i blacha cykady: fazka B-rep udaje się nie zawsze (`try_fillet`); przy porażce krawędź zostaje ostra. Przy grubości 0,35–0,9 mm i tłoczeniu tak też bywa w prawdziwych przynętach, ale nie jest to zamierzone.
- Masa żaby: builder liczy hak i nogi, a powłokę (S) i wewnętrzne obciążenie tylko zapisuje; ciężaru wewnątrz nie modeluje.
- Żaba nie ma szwu formy ani łap przednich; jej grzbiet jest gładką superelipsą, a skóra ma brodawki tylko w mapie normalnych.
- Cykada: masa blachy w kontroli masy liczona gęstością mosiądzu (8,5), dobór ołowiu stalą (7,85); różnica ok. 0,3 g przy 14 g.
- Blachy: od 0.8.0 (normalne z mastera) wahadłówka klasyczna i obrotówka okrągła przechodzą na LOD2–3. Pilker (`spoon_jig`) z tłoczeniem młotkowym nie przechodzi nawet LOD1 przy 80 / 40 px: drobne wgłębienia dają odblaski mniejsze niż piksel (aliasing połysku), które na każdym poziomie wypadają inaczej. Paletka willow (obrotówka długa) na LOD3 wychodzi poza tolerancję (VISUAL_QA v0.8).
- Gumy na LOD3 mają 12 boków od 0.7.1 i przechodzą kontrolę; raki i żaba mają na LOD2–3 błąd 4–5 % na końcach pasków i nóg.
- Stick po wygięciu ma na hero i LOD1 ciemne smugi: cienkie trójkąty z decymacji gładkiego walca.
- Progi LOD zmierzone z jednego kąta (q34) i w świetle studia; widok spod wody i ruch nie były sprawdzane.

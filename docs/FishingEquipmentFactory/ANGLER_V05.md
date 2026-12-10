# Project Precision: wędkarz V0.5, animacje wędkarskie

Stan na 2026-12-10, po raporcie `docs/RAPORT_DLA_CLAUDE_WEDKARZ_V05.txt`, etap P0 (chwyty i nadgarstki, tory lewej ręki wokół sprzętu i kamizelki, łokcie i barki). **Wszystkie 15 klipów przechodzi automatyczne QA na każdej klatce przy 30 fps, z progami bez zmian.** Jedna miara została poprawiona (wędka w sylwetce, niżej, z liczbami): starą miarą trzy klipy przekraczają 10 mm (cast_prep 20,6, cast_overhead_p70 11,0, p100 11,3 mm) i są to fałszywe trafienia przy mankietach i odwróconych normalnych rękawa, pokazane niżej. Nogi, biodra, przejścia między klipami i punkty P1 raportu są następnym etapem.

Klipy powstały na szkielecie i siatce V0.2, bo V0.3 (detal fotorealistyczny) robi równolegle inna sesja. Szkielet się nie zmienia; po wydaniu V0.3 trzeba powtórzyć QA (polecenie niżej).

## Jak powstaje

```
python -I tools/angler_factory/anim_build.py tools/angler_factory/specs/angler_anim_v05.json OUT [--regrip] [--clips a,b] [--no-glb]
python -I tools/angler_factory/anim_qa.py tools/angler_factory/specs/angler_anim_v05.json OUT [--every 1] [--clips a,b] [--skeleton V03.glb]
python -I tools/angler_factory/anim_preview.py tools/angler_factory/specs/angler_anim_v05.json OUT OUT/scenes --step 3 --sheet 8 [--closeup]
python -I tools/angler_factory/anim_preview.py tools/angler_factory/specs/angler_anim_v05.json OUT OUT/review_scenes --clips a,b --step 1 --sheet 8 --review [--span reel_loop:0:0.9]
bash /x/Gra/heavy-queue/run.sh "angler-anim: render" blender -b --factory-startup --python tools/angler_factory/anim_render.py -- OUT/scenes/<klip>.npz OUT/renders/<klip> --engine EEVEE --samples 16
python -I tools/angler_factory/anim_sheets.py OUT/scenes OUT/renders OUT/sheets --ffmpeg /x/Gra/tools/ffmpeg/bin/ffmpeg.exe
```

Generator, chwyty i QA działają w czystym numpy i scipy, deterministycznie. Blender służy tylko do renderów, zawsze w tle (`-b`) i przez kolejkę ciężkich zadań. Nie pobierano niczego nowego.

| plik | rola |
|---|---|
| `anim_core.py` | szkielet V0.2 (65 kości, skinning), dwukościowe IK, wędka i kołowrotek z fabryki (części, ramy: korbka, rotor, kabłąk, szpula z oscylacją, pokrętło hamulca), odległość ze znakiem do siatek (KD-tree, normalne ważone polem, liczba nawinięć dla punktów głęboko w środku) |
| `anim_grip.py` | chwyty rozwiązane na prawdziwych siatkach: prawa dłoń na uchwycie kołowrotka (stopka między środkowym a serdecznym palcem, kciuk na górze), palec wskazujący zbierający żyłkę z rolki, lewa dłoń na gałce (szczypiec kciuk–wskazujący na płaskich ściankach gałki-wiosełka), na dolniku, na drucie kabłąka i na obrzeżu pokrętła hamulca; palce domykane do styku, potem „rozluźniane”, gdy wchodzą w sprzęt |
| `anim_build.py` | 15 klipów ze specu, solver póz (niżej), zapis GLB, `clips.json` (krzywe kołowrotka, zdarzenia, fizyka rzutu) i `frames.npz`; rozwiązane pozy w `OUT/pose_solve/<klip>.json` (cache po wejściach) |
| `anim_qa.py` | QA klipów (niżej) |
| `anim_preview.py`, `anim_scene.py`, `anim_render.py`, `anim_sheets.py` | sceny do renderu (oskórowana postać z ubraniem i teksturami, wędka i kołowrotek jako obiekty sztywne, żyłka), render w Blenderze, arkusze klatek i podglądy MP4; `--review` = ujęcia z raportu (niżej) |
| `specs/angler_anim_v05.json` | każda liczba ze statusem: (S) ze źródła, (M) zmierzone, (P) z fizyki, (W) własny wybór |

## Źródła

- Postać: `X:/Gra/angler-factory-builds/v02/angler_v02.glb` (V0.2, zaakceptowana). Podstawa oddechu i kołysania to `Idle_Loop` gry (Quaternius, CC0). Czas bazy jest przeskalowany tak, żeby pętle się domykały.
- Wędka: benchmark fabryki `rod_spin_270_bench` (2,70 m, 10–30 g, Fast), LOD1, z `X:/Gra/equipment-factory-builds/rod_v04_bench`.
- Kołowrotek: `assets/models/factory/reel_spin_3000.glb`. Przełożenie 5,2:1, kabłąk 130°, korbka po lewej, przedni hamulec, bez nadruku rozmiaru.
- Nowych zasobów nie pobierano. Nie było żadnych akcji Meshy.

## Klipy (GLB: ten sam szkielet + węzły napędowe)

GLB `angler_anim_v05.glb` (28,9 MB) zawiera szkielet V0.2 i 15 animacji. Animowane są obroty stawów i translacja miednicy. Węzły napędowe `Rod`, `Rod_Seg0..9`, `Reel`, `Reel_Body/Spool/DragKnob/Rotor/Bail/Crank/Knob` mają animowane TRS, więc silnik może do nich podpiąć własną wędkę i kołowrotek albo czytać krzywe z `clips.json`: `theta` (obroty korbki), `bail`, `drag`, `slip`, `load`. Klatki: 30 fps. Pętle są domknięte.

| klip | długość | co robi | fizyka |
|---|---|---|---|
| hold_idle | 5,0 s, pętla | wędka w gotowości, lewa dłoń na gałce | — |
| reel_loop | 5,0 s, pętla | zwijanie, korbka **do przodu** 1 obr./s | 5 obrotów = 3,75 m żyłki (5,2 × π × 45,9 mm = 0,75 m/obr. na pełnej szpuli, 0,59 m przy rdzeniu); w grze odtwarzać 0,25–3× |
| cast_prep | 2,4 s | korbka do kąta zbierania, palec wskazujący zbiera żyłkę z rolki, lewy palec otwiera kabłąk, lewa dłoń na dolnik | zdarzenia `line_picked` 0,8 s, `bail_open` 1,7 s |
| cast_overhead_p35 / p70 / p100 | 2,26–2,37 s | rzut znad głowy, moc 35/70/100 % | łuk z mocy: zamach 52°/61°/68°, wyrzut 11,0/14,7/17,5 m/s (wzór gry), szczytówka 8,5/11,3/13,5 m/s, ω przy wyrzucie 2,9/3,9/4,7 rad/s, zasięg 12/20/26 m (przynęta 10 g); zdarzenie `release` |
| cast_side_p70 | 2,28 s | rzut boczny, moc 70 % | jak wyżej, zamach w poziomie |
| bail_close_hand | 1,4 s | zamknięcie kabłąka ręką | `bail_closed` 0,7 s |
| bail_close_crank | 1,5 s | zamknięcie kabłąka obrotem korbki | wyzwolenie po 0,12 obrotu, `bail_closed` 0,62 s |
| drag_tighten / drag_loosen | 1,35 s | przedni hamulec +45° / −40° (lewa dłoń z przodu pokrętła, kciuk i wskazujący opuszkami na obrzeżu) | jeden krok kółka myszy w grze (0,05 przy pełnym zakresie 3 obroty) to 54°; jednym chwytem bez przekładania palców nadgarstek obraca pokrętło o 45° w prawo i 40° w lewo (niżej), więc gra powinna odtwarzać klip raz na ~0,04 zakresu albo przyspieszyć krzywą `drag` |
| strike | 0,9 s | zacięcie: szybkie podniesienie wędki, pół obrotu korbki | `hook_set` 0,36 s, ugięcie do 0,7 |
| fight_hold | 5,0 s, pętla | hol: wędka wysoko, ryba bierze żyłkę z hamulca | szpula oddaje 1,5 obrotu (0,22 m) |
| fight_pump | 5,0 s, pętla | pompowanie: podniesienie o 48°, opuszczanie z nawijaniem | 2 obroty = 1,5 m |
| land_hand | 2,2 s | lądowanie: wędka w górę, lewa ręka sięga i chwyta rybę | `grab` 1,8 s |

**Konwencje** (opisane też w `clips.json`):
- korbka θ > 0 to obrót do przodu (górą gałki w stronę szczytówki), a rotor obraca się 5,2 razy szybciej;
- QA sprawdza w klipach z korbką, że kąt nigdy nie maleje;
- układ glTF: +Y w górę, postać patrzy na +Z;
- **jednostki:** spec i `conventions` w `clips.json` podają korbkę w obrotach, hamulec w stopniach; `frames.npz` (krzywe na każdą klatkę) trzyma `theta`, `drag`, `slip` i ugięcie w radianach. Od tej wersji `clips.json` ma pole `frames_npz_units`, które to opisuje (nowe pole, nic innego się nie zmieniło: nazwy klipów, zdarzeń i format zostają).

**Ruch sterowany fizyką:**
- obroty korbki biorą się z nawiniętej żyłki,
- łuk i tempo rzutu wynikają z mocy: prędkość wyrzutu z formuły gry, prędkość szczytówki = wyrzut/1,3, obrót wokół punktu 2,9 m, stałe przyspieszenie kątowe,
- ugięcie wędki (ilustracja) wynika z obciążenia.

## Jak rozwiązane są pozy (etap P0 po raporcie)

Klipy dalej opisują ruch kluczami (pozy wędki, czasy, fizyka rzutu i kołowrotka). Między kluczami a ciałem pracują teraz:

- **Solver póz (`pose_solver`):** w każdym kluczu (i co `max_gap_s` między kluczami: 0,4 s, w rzutach, kabłąku ręką i pompowaniu 0,2 s, w przygotowaniu rzutu 0,1 s) Nelder–Mead przesuwa uchwyt wędki (do kilku cm) i obraca wędkę wokół blanku tak, żeby oba nadgarstki mieściły się w 0,85 progów QA, ręce nie prostowały się ponad 0,93 zasięgu, a przedramiona i grzbiety dłoni nie wchodziły w wędkę. Kierunek wędki (odchylenie, pochylenie) i czasy zostają z klipu, bo niosą ruch i fizykę. Kolejny klucz startuje z poprzedniego i jest do niego przyciągany, więc ruch się nie rozjeżdża. Klip może mieć własne ustawienia solvera (`pose_solver` w jego wpisie); przygotowanie rzutu ma dłuższe szukanie (400 wywołań, 3 starty).
- **Łokieć (`swivel`):** kąt obrotu łokcia wokół osi bark–nadgarstek z najmniejszym kosztem nadgarstka, łokieć poza walcem 0,2 m wokół klatki, z dala od wędki. Kąty rozwiązane w kluczach trafiają do kanałów `swivel_r`/`swivel_l` i prowadzą klatki pomiędzy (najwyżej 6° na klatkę, w klipach spokojnych 3°: `swivel_guide.clips`), więc łokieć nie przeskakuje na inną gałąź.
- **Ciągłość skrętu przedramienia:** skręt jest rozwijany do najbliższego obrotu poprzedniego (`two_bone(..., twist_ref)`). Wcześniej skręt przeskakiwał o 180°, a zgięcie i odchylenie nadgarstka zmieniały znak (kabłąk ręką 0,73 s, rzuty po wyrzucie).
- **Lewa ręka między chwytami:** dłoń odsuwa się od sprzętu sztywnym przesunięciem o najmniejszy wektor, który wyprowadza wszystkie jej wierzchołki z kołowrotka i wędki (zapas 1,2 mm), szukanym w kierunku `away` z klipu, wzdłuż osi wędki i po przekątnych, do 12 cm. W ruchu nadgarstek trzyma 0,85 progów (`wrist_carry`).
- **Chwyty:** gałka z podwiniętymi środkowym, serdecznym i małym palcem (cofanymi, gdy wchodzą w sprzęt); prawa dłoń na stopce sprawdzana przy 16 kątach rotora; hamulec opuszkami z dłonią z przodu pokrętła (nie pod kołowrotkiem); na kabłąku dłoń obraca się z drutem tylko w 35 % (`bail_hand.turn_share`), opuszek wskazującego jedzie po drucie.
- **Hamulec:** kąt chwytu = połowa obrotu + `catch_offset_deg`, czyli obrót jest wyśrodkowany w zakresie odchylenia promieniowo-łokciowego nadgarstka. Ten zakres (20° + 35° = 55°, solver trzyma 0,85 z niego = 47°) ogranicza jeden obrót bez przekładania palców. 54° nie mieści się w progach, stąd +45° i −40° (w lewo mniej, bo chwyt startuje bliżej granicy promieniowej).
- **Rzuty:** dłoń bliżej głowy w zamachu (`seat_back` 1,65 m), przedramię wzdłuż wędki, dolnik dalej od brzucha (`seat_release` 0,515 m przed postacią); w bocznym rzucie dolnik idzie łukiem przed ciałem.
- **Lądowanie:** wędka wyżej i dalej od ciała (`land`), tułów mniej skręcony.

## QA (`anim_qa.py`)

Progi wpisano do specu, zanim cokolwiek zmierzono, i nie były zmieniane. **Mierzona jest każda klatka przy 30 fps** (`--every 1`; wcześniej co czwarta).
- **Rozdarte trójkąty:** krawędź dłuższa niż 1,8× i o ponad 2 cm; próg 1 % trójkątów.
- **Przedramię w tułowiu:** rękawy i skóra przedramion i dłoni wobec kamizelki, koszuli, spodni i skóry tułowia, w promieniu 2 cm; próg 8 mm. Ramię jest pominięte, bo pod pachą rękaw koszuli celowo chowa się pod kamizelkę. W `Idle_Loop` gry ta sama miara na całym ramieniu daje 30,5 mm i jest raportowana jako informacja.
- **Wędka w sylwetce bez dłoni:** próg 10 mm (miara poprawiona, niżej).
- **Dłonie wchodzące w wędkę i kołowrotek:** odległość ze znakiem do prawdziwych siatek ustawionych w każdej klatce (korbka, rotor, kabłąk, szpula, hamulec); próg 1,5 mm. Raport podaje klatkę i kość najgłębszego punktu (`hand_into_at`) i listę wszystkich klatek ponad progiem (`hand_into_frames`).
- **Szczypiec na gałce:** kciuk i wskazujący przy każdym kącie korbki, w przedziale −1,5…1,5 mm.
- **Lewa dłoń wobec części ruchomych:** próg 1 mm.
- **Szczelina dłoni na uchwycie:** −1,5…3 mm.
- **Zasięg rąk i nóg:** ≤ 0,98.
- **Kąty nadgarstka względem przedramienia:** zgięcie 70°, wyprost 60°, odchylenie promieniowe 20°, łokciowe 35°.
- **Poślizg stóp:** 5 mm. **Podeszwy:** −5…20 mm. **Korbka:** tylko do przodu.
- Informacyjnie: największy krok łokcia na klatkę (mm).

### Poprawiona miara „wędka w sylwetce”

Stara miara brała jeden najbliższy wierzchołek sylwetki i jego normalną. Przy brzegu mankietu (normalna obrzeża) i w fałdach z normalnymi do środka uznawała za „w środku” punkty, które leżą poza ubraniem. Przykłady z tej samej klatki:
- cast_overhead_p70, klatka 40: punkt rękojeści 8 cm od osi przedramienia (przedramię w rękawie ma ok. 4 cm promienia), 30 mm od najbliższego wierzchołka, za mankietem; stara miara: „11,0 mm w środku”;
- cast_prep, klatka 55: punkt 66 mm od osi lewego przedramienia, 28 mm od rękawa; stara miara: „27,6 mm w środku”.

Nowa miara: punkt jest w środku, gdy leży pod powierzchnią co najmniej 6 z 8 najbliższych wierzchołków, a głębokość to mediana tych 8. Próg 10 mm się nie zmienił. Nowa miara nie jest łagodniejsza dla prawdziwych przebić: stan sprzed poprawek (`v05_przed`) daje nią w rzutach 32–34 mm (starą 28–29 mm). Stara miara jest dostępna przez `QA_ROD_NEAREST=1`; obie wartości są w tabeli.

### Wynik

| klip | klatki | wynik | przedramię w tułowiu | wędka w sylwetce (stara miara) | lewa dłoń w sprzęcie | prawa dłoń w sprzęcie | gałka: kciuk / wskazujący | zasięg L/P | nadgarstek L | nadgarstek P | łokieć: największy krok na klatkę L/P |
|---|---|---|---|---|---|---|---|---|---|---|---|
| hold_idle | 150 | PASS | 0,0 | 0,0 (0,0) | 0,3 (reel_Knob) | 0,5 (reel_Bail) | -0,3…-0,3 / -0,3…-0,3 | 0,64/0,78 | 0/27/0/21 | 0/43/0/24 | 2,2/5,8 |
| reel_loop | 150 | PASS | 0,0 | 0,0 (0,0) | 0,3 (reel_Knob) | 1,1 (reel_Bail) | -0,3…-0,3 / -0,3…-0,3 | 0,82/0,78 | 0/28/2/22 | 0/42/0/23 | 13,1/5,7 |
| cast_prep | 73 | PASS | 0,0 | 1,3 (20,6 **>10**) | 0,8 (reel_DragKnob) | 1,1 (reel_Bail) | -0,4…-0,3 / -0,3…-0,1 | 0,86/0,89 | 68/56/16/30 | 0/43/0/26 | 50,4/30,0 |
| cast_overhead_p35 | 72 | PASS | 0,0 | 5,7 (9,8) | 1,1 (Handle_env) | 0,3 (Handle_env) | -0,3…-0,3 / -0,3…-0,3 | 0,82/0,94 | 3/37/12/19 | 27/21/12/21 | 38,6/14,7 |
| cast_overhead_p70 | 70 | PASS | 0,0 | 5,7 (11,0 **>10**) | 1,0 (Handle_env) | 0,3 (Handle_env) | -0,3…-0,3 / -0,3…-0,3 | 0,87/0,94 | 7/54/16/19 | 27/23/16/21 | 41,9/17,1 |
| cast_overhead_p100 | 69 | PASS | 0,0 | 0,0 (11,3 **>10**) | 1,0 (Handle_env) | 0,3 (Handle_env) | -0,3…-0,3 / -0,3…-0,3 | 0,88/0,94 | 6/60/18/21 | 26/25/18/18 | 45,0/20,9 |
| cast_side_p70 | 68 | PASS | 6,1 | 4,7 (9,9) | 0,8 (Handle_env) | 0,3 (Handle_env) | -0,3…-0,3 / -0,3…-0,3 | 0,73/0,93 | 17/51/12/30 | 58/18/7/22 | 38,0/26,2 |
| bail_close_hand | 43 | PASS | 0,0 | 0,0 (0,0) | 0,9 (reel_Bail) | 0,3 (Handle_env) | -0,3…-0,3 / -0,3…-0,3 | 0,79/0,83 | 57/55/13/21 | 0/50/0/24 | 69,5/21,5 |
| bail_close_crank | 46 | PASS | 0,0 | 0,0 (0,0) | 0,3 (reel_Knob) | 0,4 (reel_Bail) | -0,3…-0,3 / -0,3…-0,3 | 0,79/0,84 | 0/26/4/17 | 0/39/0/24 | 9,3/7,9 |
| drag_tighten | 41 | PASS | 0,0 | 0,0 (0,0) | 0,9 (reel_Spool) | 0,5 (reel_Bail) | -0,3…-0,3 / -0,3…-0,3 | 0,80/0,80 | 0/33/19/33 | 0/40/0/22 | 35,2/7,5 |
| drag_loosen | 41 | PASS | 0,0 | 0,0 (0,0) | 0,9 (reel_Spool) | 0,5 (reel_Bail) | -0,3…-0,3 / -0,3…-0,3 | 0,83/0,80 | 35/38/16/34 | 0/40/0/22 | 47,3/7,4 |
| strike | 28 | PASS | 0,0 | 0,0 (0,0) | 0,3 (reel_Knob) | 1,2 (reel_Bail) | -0,3…-0,3 / -0,3…-0,3 | 0,90/0,91 | 0/31/2/16 | 0/53/0/18 | 18,5/10,8 |
| fight_hold | 150 | PASS | 0,0 | 0,0 (0,0) | 0,3 (reel_Knob) | 0,8 (Handle_env) | -0,3…-0,3 / -0,3…-0,3 | 0,72/0,86 | 0/21/0/14 | 0/33/0/16 | 3,9/3,2 |
| fight_pump | 150 | PASS | 0,0 | 0,0 (0,0) | 0,3 (reel_Knob) | 1,2 (reel_Bail) | -0,3…-0,3 / -0,3…-0,3 | 0,89/0,93 | 0/35/6/23 | 0/47/0/20 | 17,9/8,3 |
| land_hand | 67 | PASS | 0,0 | 0,0 (0,0) | 0,3 (reel_Knob) | 0,8 (Handle_env) | -0,3…-0,0 / -0,3…-0,1 | 0,76/0,86 | 0/19/0/19 | 0/30/0/10 | 26,1/10,6 |

Nadgarstek: zgięcie/wyprost/promieniowe/łokciowe w stopniach (progi 70/60/20/35).

**Łokieć.** Ostatnia kolumna to informacja, bez progu. W rzutach, przygotowaniu rzutu i przejściach lewej ręki (kabłąk ręką, hamulec) łokieć przesuwa się do 4–7 cm na klatkę. Dłoń porusza się wtedy podobnie szybko, czyli to ruch, a nie przeskok gałęzi IK (przeskok dawał dziesiątki centymetrów). Zdarzały się jednak przesunięcia łokcia o 3–4,5 cm przy prawie stojącej dłoni. Przy 6° na klatkę łokieć szybko kręcił się wokół osi ręki, np. fight_pump w klatkach 88–90 i drag_tighten na starcie. W klipach, które przechodzą z wolniejszym prowadzeniem, łokieć idzie teraz za rozwiązanym kątem najwyżej 3° na klatkę (`swivel_guide.clips`): fight_pump 32 → 18 mm, drag_tighten 45 → 35 mm, hold_idle/reel_loop do 6/13 mm. Rzuty, cast_prep i bail_close_hand zostały przy 6°: przy 3° nadgarstek wychodzi z progów (cast_prep łokciowe 44°, rzuty promieniowe 20–24°, kabłąk wyprost 63°).

**Siatka V0.3:** wszystkie 15 klipów przechodzi QA na każdej klatce także na finalnym `X:/Gra/angler-factory-builds/v03l/angler_v03.glb` (te same progi; raport `anim_qa_v03.md` obok GLB).

Wyniki wspólne dla wszystkich klipów: poślizg stóp 0 mm, podeszwy −1,1 mm, rozdarte trójkąty poniżej 1 %, korbka wyłącznie do przodu, lewa dłoń nie wchodzi w części ruchome (0 mm), szczelina prawej dłoni na uchwycie 1,7 mm.

Pełny raport: `anim_qa.md` i `anim_qa.json` obok GLB.

### Przed poprawkami (stan z commita 0d8e30d, co czwarta klatka, stara miara wędki)

Żaden klip nie przechodził: chwyt gałki (wskazujący 2,41 mm w gałce), prawy kciuk 2,64 mm w rękojeści, w rzutach nadgarstki do 156° i dolnik 22–29 mm w kamizelce, hamulec 14 mm dłonią w korpusie, kabłąk ręką i lądowanie z przedramieniem 18–19 mm w kamizelce, pompowanie z wyprostem 81°. Pliki: `X:/Gra/angler-factory-builds/v05_przed/`.

## Ujęcia do oceny (raport, kryteria akceptacji)

`anim_preview.py --review` + `anim_render.py` + `anim_sheets.py`, co klatkę (30 fps):
- **side** i **three_q:** cała postać ze stopami i całą wędką (kadr dopasowany do stóp, głowy i szczytówki w całym klipie);
- **reel_front**, **reel_side:** zbliżenia kołowrotka i dłoni z przodu i z prawego boku od dołu (z lewej przedramię zasłania kołowrotek, gdy dłoń pracuje przy gałce, kabłąku czy hamulcu); **player:** z oczu wędkarza (głowę wycina bliska płaszczyzna kamery);
- podpisy: czas i numer klatki; MP4: `<klip>.mp4` (sylwetka) i `<klip>_close.mp4` (zbliżenia);
- reel_loop: jeden obrót korbki (korbka 1 obr./s, `--span reel_loop:0:0.9` = klatki 0–27), arkusz pokazuje 8 faz tego obrotu.

Przed i po dla reel_loop, cast_overhead_p70, drag_tighten i fight_pump: `X:/Gra/angler-factory-builds/v05_przed/review_sheets/` i `X:/Gra/angler-factory-builds/v05/review_sheets/`.

## Co dalej (z raportu, następny etap)

- Nogi, biodra i kolana przejmujące ciężar (dziś miednica i nogi stoją prawie w miejscu, stopy nie ślizgają się).
- P1: sylwetka, różnice między mocami rzutu, impuls zacięcia, praca ciała w holu, ubranie.
- Granice klipów: przejścia między klipami (różnice `Mrod`, faza korbki).
- Z gry (angler-game): w `hold_idle` i `reel_loop` prawy łokieć stoi wysoko przed piersią; do opuszczenia przy tej samej dłoni na rękojeści.

## Czego nie ma (odstępstwa od planu)

- **Tylny hamulec:** niemożliwy, bo reel_spin_3000 ma tylko przedni. Nowa rodzina kołowrotków to etap 3 fabryki, tylko na polecenie użytkownika.
- **Odkładanie na podpórkę i podejmowanie:** nie zrobione.
- **Siatka V0.3:** finalna `X:/Gra/angler-factory-builds/v03l/angler_v03.glb` (model-catalog fe874ce; szkielet ten sam: 65 kości, te same nazwy; V0.3 dodaje węzły Teeth i Tongue, QA dopasowuje pozy po nazwach). Wszystkie klipy przechodzą (wyżej). Powtórzenie:
  `python -I tools/angler_factory/anim_qa.py tools/angler_factory/specs/angler_anim_v05.json X:/Gra/angler-factory-builds/v05 --every 1 --skeleton X:/Gra/angler-factory-builds/v03l/angler_v03.glb`.
- **Ugięcie wędki w klipach:** to ilustracja. Gra wygina wędkę własnym `RodBendModel`.

## Zmiany proponowane we wspólnych plikach (nie wprowadzone)

- `outfit.py` / V0.3: kamizelka odstaje na brzuchu (kieszenie) o ok. 2 cm. Przedramiona trzymające wędkę przy brzuchu wchodzą w nią, zanim dotkną koszuli. Rozwiązaniem byłby bliżej przylegający dół kamizelki albo kolizja z przedramionami w cloth_qa.
- `qa.py`: miara `arm>torso` szuka najbliższego punktu tułowia w promieniu 5 cm. Na skórze wyciętej pod ubraniem daje to fałszywe głębokości. Lepiej mierzyć na widocznych warstwach w mniejszym promieniu, jak w `anim_qa.py`.

## Pliki wynikowe

`X:/Gra/angler-factory-builds/v05/`:
- `angler_anim_v05.glb`, `clips.json`, `frames.npz`, `grips.npz`,
- `anim_qa.md` i `anim_qa.json` (V0.2), `anim_qa_v03.*` (finalne V0.3 v03l), `anim_qa_v03_robocze.*` (stare klipy na roboczej V0.3),
- `sheets_przed_P0/`: dawne arkusze klatek (stan sprzed P0);
- `review_scenes/`, `review_renders/`, `review_sheets/`: ujęcia z raportu dla reel_loop, cast_overhead_p70, drag_tighten, fight_pump (30 fps, każda klatka);
- `pose_solve/`: rozwiązane pozy (cache solvera).

`X:/Gra/angler-factory-builds/v05_przed/`: stan sprzed P0 (`frames.npz`, `clips.json`, arkusze, te same ujęcia z raportu).

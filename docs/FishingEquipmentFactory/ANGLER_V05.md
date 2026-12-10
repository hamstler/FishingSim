# Project Precision: wędkarz V0.5, animacje wędkarskie

Stan na 2026-12-09. **Nie przeszło automatycznego QA: żaden z 15 klipów nie mieści się we wszystkich progach.** Sześć klipów (spoczynek, zwijanie, zacięcie, hol, pompowanie, zamknięcie kabłąka korbką) przekracza tylko dwa progi chwytu, każdy o ok. 1 mm. Rzuty, przygotowanie rzutu, zamknięcie kabłąka ręką, hamulec i lądowanie mają poważne błędy, opisane niżej. Klipy powstały na szkielecie i siatce V0.2, bo V0.3 (detal fotorealistyczny) robi równolegle inna sesja. Szkielet się nie zmienia. Na roboczej siatce V0.3 klipy grają bez zmian i QA daje te same wyniki (niżej). Po wydaniu V0.3 trzeba je powtórzyć.

## Jak powstaje

```
python -I tools/angler_factory/anim_build.py tools/angler_factory/specs/angler_anim_v05.json OUT [--regrip] [--clips a,b] [--no-glb]
python -I tools/angler_factory/anim_qa.py tools/angler_factory/specs/angler_anim_v05.json OUT [--every 4] [--skeleton V03.glb]
python -I tools/angler_factory/anim_preview.py tools/angler_factory/specs/angler_anim_v05.json OUT OUT/scenes --step 3 --sheet 8 [--closeup]
bash /x/Gra/heavy-queue/run.sh "angler-anim: render" blender -b --factory-startup --python tools/angler_factory/anim_render.py -- OUT/scenes/<klip>.npz OUT/renders/<klip> --engine EEVEE --samples 16
python -I tools/angler_factory/anim_sheets.py OUT/scenes OUT/renders OUT/sheets --ffmpeg /x/Gra/tools/ffmpeg/bin/ffmpeg.exe
```

Generator, chwyty i QA działają w czystym numpy i scipy, deterministycznie. Blender służy tylko do renderów, zawsze w tle (`-b`) i przez kolejkę ciężkich zadań. Nie pobierano niczego nowego.

| plik | rola |
|---|---|
| `anim_core.py` | szkielet V0.2 (65 kości, skinning), dwukościowe IK, wędka i kołowrotek z fabryki (części, ramy: korbka, rotor, kabłąk, szpula z oscylacją, pokrętło hamulca), odległość ze znakiem do siatek (KD-tree, normalne ważone polem, liczba nawinięć dla punktów głęboko w środku) |
| `anim_grip.py` | chwyty rozwiązane na prawdziwych siatkach: prawa dłoń na uchwycie kołowrotka (stopka między środkowym a serdecznym palcem, kciuk na górze), palec wskazujący zbierający żyłkę z rolki, lewa dłoń na gałce (szczypiec kciuk–wskazujący na płaskich ściankach gałki-wiosełka), na dolniku, na drucie kabłąka i na obrzeżu pokrętła hamulca; palce domykane do styku, potem „rozluźniane”, gdy wchodzą w sprzęt |
| `anim_build.py` | 15 klipów ze specu, zapis GLB, `clips.json` (krzywe kołowrotka, zdarzenia, fizyka rzutu) i `frames.npz` |
| `anim_qa.py` | QA klipów (niżej) |
| `anim_preview.py`, `anim_scene.py`, `anim_render.py`, `anim_sheets.py` | sceny do renderu (oskórowana postać z ubraniem i teksturami, wędka i kołowrotek jako obiekty sztywne, żyłka), render w Blenderze, arkusze klatek i podglądy MP4 |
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
| drag_tighten / drag_loosen | 1,35 s | przedni hamulec ±54° (lewa dłoń: kciuk i wskazujący na obrzeżu pokrętła) | 54° = jeden krok kółka myszy w grze (0,05), przy pełnym zakresie przyjętym jako 3 obroty |
| strike | 0,9 s | zacięcie: szybkie podniesienie wędki, pół obrotu korbki | `hook_set` 0,36 s, ugięcie do 0,7 |
| fight_hold | 5,0 s, pętla | hol: wędka wysoko, ryba bierze żyłkę z hamulca | szpula oddaje 1,5 obrotu (0,22 m) |
| fight_pump | 5,0 s, pętla | pompowanie: podniesienie o 48°, opuszczanie z nawijaniem | 2 obroty = 1,5 m |
| land_hand | 2,2 s | lądowanie: wędka w górę, lewa ręka sięga i chwyta rybę | `grab` 1,8 s |

**Konwencje** (opisane też w `clips.json`):
- korbka θ > 0 to obrót do przodu (górą gałki w stronę szczytówki), a rotor obraca się 5,2 razy szybciej;
- QA sprawdza w klipach z korbką, że kąt nigdy nie maleje;
- układ glTF: +Y w górę, postać patrzy na +Z.

**Ruch sterowany fizyką:**
- obroty korbki biorą się z nawiniętej żyłki,
- łuk i tempo rzutu wynikają z mocy: prędkość wyrzutu z formuły gry, prędkość szczytówki = wyrzut/1,3, obrót wokół punktu 2,9 m, stałe przyspieszenie kątowe,
- ugięcie wędki (ilustracja) wynika z obciążenia.

## QA (`anim_qa.py`)

Progi wpisano do specu, zanim cokolwiek zmierzono. Mierzona jest co czwarta klatka.
- **Rozdarte trójkąty:** krawędź dłuższa niż 1,8× i o ponad 2 cm; próg 1 % trójkątów.
- **Przedramię w tułowiu:** rękawy i skóra przedramion i dłoni wobec kamizelki, koszuli, spodni i skóry tułowia, w promieniu 2 cm; próg 8 mm. Ramię jest pominięte, bo pod pachą rękaw koszuli celowo chowa się pod kamizelkę. W `Idle_Loop` gry ta sama miara na całym ramieniu daje 30,5 mm i jest raportowana jako informacja.
- **Wędka w sylwetce bez dłoni:** próg 10 mm.
- **Dłonie wchodzące w wędkę i kołowrotek:** odległość ze znakiem do prawdziwych siatek ustawionych w każdej klatce (korbka, rotor, kabłąk, szpula, hamulec); próg 1,5 mm.
- **Szczypiec na gałce:** kciuk i wskazujący przy każdym kącie korbki, w przedziale −1,5…1,5 mm.
- **Lewa dłoń wobec części ruchomych:** próg 1 mm.
- **Szczelina dłoni na uchwycie:** −1,5…3 mm.
- **Zasięg rąk i nóg:** ≤ 0,98.
- **Kąty nadgarstka względem przedramienia:** zgięcie 70°, wyprost 60°, odchylenie promieniowe 20°, łokciowe 35°.
- **Poślizg stóp:** 5 mm.
- **Podeszwy:** −5…20 mm.
- **Korbka:** tylko do przodu.

Wynik (mm, kąty w stopniach; nadgarstek: zgięcie/wyprost/promieniowe/łokciowe):

| klip | wynik | przedramię w tułowiu | wędka w sylwetce | lewa dłoń w sprzęcie | prawa dłoń w sprzęcie | gałka: kciuk / wskazujący | zasięg L/P | nadgarstek L | nadgarstek P |
|---|---|---|---|---|---|---|---|---|---|
| hold_idle | FAIL | 0,0 | 0,0 | 2,41 (gałka) | 2,64 (blank w rękojeści) | −0,89 / −2,41 | 0,66/0,76 | 0/16/0/10 | 0/47/0/31 |
| reel_loop | FAIL | 3,4 | 0,0 | 2,41 (gałka) | 2,64 | −0,89 / −2,41 | 0,84/0,76 | 3/22/12/12 | 0/46/0/31 |
| strike | FAIL | 0,0 | 0,0 | 2,41 (gałka) | 2,64 | −0,89 / −2,41 | 0,74/0,83 | 0/18/0/14 | 0/68/0/38 |
| fight_hold | FAIL | 0,0 | 0,0 | 2,41 (gałka) | 2,64 | −0,89 / −2,41 | 0,64/0,76 | 0/27/0/9 | 0/42/0/29 |
| fight_pump | FAIL | 7,3 | 0,0 | 2,41 (gałka) | 2,64 | −0,89 / −2,41 | 0,80/0,80 | 0/27/14/21 | 0/**81**/0/58 |
| bail_close_crank | FAIL | 0,0 | 0,0 | 2,41 (gałka) | 2,64 | −0,89 / −2,41 | 0,83/0,82 | 33/24/12/9 | 0/43/0/30 |
| cast_prep | FAIL | **19,1** | **18,3** | **4,37** (rękojeść) | 2,64 | −1,8 / −2,41 | **1,04**/0,76 | **73/156/137/156** | 0/**70**/0/**63** |
| cast_overhead_p35 | FAIL | **19,0** | **27,2** | **5,36** (rękojeść) | 2,64 | — | 0,81/0,79 | 69/**116/43/118** | 0/**94**/0/**97** |
| cast_overhead_p70 | FAIL | **19,9** | **29,0** | **5,30** | 2,64 | — | 0,80/0,79 | 69/**102/50/139** | 0/**87**/0/**86** |
| cast_overhead_p100 | FAIL | **19,6** | **28,5** | **3,85** | 2,64 | −0,89 / −2,41 | 0,80/0,80 | **72/108/48/132** | 0/**91**/0/**92** |
| cast_side_p70 | FAIL | **17,6** | **21,8** | **5,66** | 2,64 | −0,89 / −2,41 | 0,92/0,82 | **90**/14/**43/90** | **98**/54/0/**96** |
| bail_close_hand | FAIL | **18,3** | **24,3** | **5,55** (hamulec) | 2,64 | −0,89 / −2,41 | 0,81/0,82 | **73/88/58**/9 | 0/**68**/0/**64** |
| drag_tighten | FAIL | 3,6 | 3,9 | **13,96** (korpus) | 2,64 | −0,89 / −2,41 | 0,65/0,76 | 66/14/0/**60** | 0/**68**/0/**63** |
| drag_loosen | FAIL | 0,0 | **22,8** | **14,39** (korpus) | 2,64 | −0,89 / −2,41 | 0,65/0,76 | **76**/14/**42/67** | 0/**68**/0/**63** |
| land_hand | FAIL | **19,1** | **13,0** | 2,41 (gałka) | 2,64 | −0,89 / −2,41 | 0,70/0,75 | 0/**116**/0/**128** | **116**/40/**147**/43 |

Wyniki wspólne dla wszystkich klipów:
- poślizg stóp 0 mm, podeszwy w normie;
- rozdarte trójkąty poniżej progu;
- korbka wyłącznie do przodu;
- lewa dłoń nie wchodzi w części ruchome (0 mm);
- szczelina prawej dłoni na uchwycie 1,7 mm.

Pełny raport: `anim_qa.md` i `anim_qa.json` obok GLB.

### Co nie przechodzi i dlaczego

1. **Chwyt gałki (wszystkie klipy z lewą dłonią na gałce):** opuszek wskazującego wchodzi 2,41 mm w ściankę gałki (próg 1,5 mm), kciuk 0,89 mm (w normie). Solver szczypca trafia w cele z dokładnością 2–3 mm. Wygląda to jak lekko wciśnięty opuszek, ale próg nie jest spełniony.
2. **Prawy kciuk w rękojeści:** środkowy człon kciuka wchodzi 2,64 mm w część `Handle_blank` (próg 1,5 mm). Podniesienie celu kciuka o 5,5 mm zmniejszyło przebicie tylko z 3,31 do 2,64 mm. Przyczyną jest kształt kciuka MakeHumana wzdłuż rękojeści, a nie wysokość celu.
3. **Rzuty i przygotowanie rzutu:**
   - nadgarstki wyginają się nierealnie: prawy wyprost do 94°, lewy na dolniku do 156°; ani wybór łokcia, ani obrót dłoni wokół dolnika tego nie usuwają;
   - dolnik wchodzi w kamizelkę na brzuchu (22–29 mm), lewa dłoń wchodzi w rękojeść (4–6 mm);
   - w cast_prep lewa ręka nie sięga (1,04).
   
   Trzeba przeprojektować tor rzutu: dłoń bliżej głowy, przedramię wzdłuż wędki, dolnik dalej od brzucha.
4. **Hamulec:** pokrętło jest ciasno między rotorem a szpulą. Przy obrocie dłoni o ±54° kciuk i wskazujący trafiają w obrzeże, ale dłoń wchodzi w korpus kołowrotka na 14 mm. Solver szczypca zostawił wskazujący 19 mm od celu. Potrzebny chwyt samymi opuszkami z dłonią z przodu kołowrotka, a nie pod nim.
5. **Zamknięcie kabłąka ręką i lądowanie:** w przejściach lewej dłoni między chwytami ręka wchodzi w hamulec (5,6 mm), przedramię w kamizelkę (18–19 mm), a nadgarstki wyginają się nierealnie. Odpychanie dłoni od sprzętu działa tylko w mieszaniu chwytów, nie zmienia toru całej ręki.
6. **Pompowanie:** prawy nadgarstek ma wyprost 81° w górnym położeniu wędki.

### Pomiar przy wyciętej skórze

V0.2 wycięło skórę pod ubraniem. Dlatego miara „ręka w tułowiu” na samej skórze znajdowała najbliższy punkt tułowia 5 cm dalej i dawała fałszywe 44–50 mm. Obecna miara bierze widoczne powierzchnie i promień 2 cm. Pomiar ubrania metodą qa.py dalej daje ok. 50 mm wobec 30,5 mm w `Idle_Loop` gry: to rękaw schowany pod pachą kamizelki, niewidoczny.

## Czego nie ma (odstępstwa od planu)

- **Tylny hamulec:** niemożliwy, bo reel_spin_3000 ma tylko przedni. Nowa rodzina kołowrotków to etap 3 fabryki, tylko na polecenie użytkownika.
- **Odkładanie na podpórkę i podejmowanie:** nie zrobione.
- **Siatka V0.3:** sprawdzona na roboczym pliku `X:/Gra/angler-factory-builds/v03/angler_v03.glb` (stan gałęzi `claude/model-catalog-6b78ee` z 98a3745, V0.3 jeszcze nie wydane), co ósma klatka.
  - Szkielet jest ten sam: 65 kości, te same nazwy.
  - Klipy grają bez zmian. QA dopasowuje pozy po nazwach węzłów, bo V0.3 dodaje węzły Teeth i Tongue; w GLB animacje adresują kości po nazwach.
  - Nie pojawiły się nowe błędy (rozciągnięcia w normie).
  - Porażki są takie same jak na V0.2, a na rękawach V0.3 w rzutach trochę mniejsze (przedramię w tułowiu 15–19 mm zamiast 18–20).
  - Raport: `anim_qa_v03_robocze.md` obok GLB.
  - Po wydaniu V0.3 powtórzyć:
    `python -I tools/angler_factory/anim_qa.py tools/angler_factory/specs/angler_anim_v05.json X:/Gra/angler-factory-builds/v05 --skeleton <angler_v03.glb>`.
- **Ugięcie wędki w klipach:** to ilustracja. Gra wygina wędkę własnym `RodBendModel`.

## Zmiany proponowane we wspólnych plikach (nie wprowadzone)

- `outfit.py` / V0.3: kamizelka odstaje na brzuchu (kieszenie) o ok. 2 cm. Przedramiona trzymające wędkę przy brzuchu wchodzą w nią, zanim dotkną koszuli. Rozwiązaniem byłby bliżej przylegający dół kamizelki albo kolizja z przedramionami w cloth_qa.
- `qa.py`: miara `arm>torso` szuka najbliższego punktu tułowia w promieniu 5 cm. Na skórze wyciętej pod ubraniem daje to fałszywe głębokości. Lepiej mierzyć na widocznych warstwach w mniejszym promieniu, jak w `anim_qa.py`.

## Pliki wynikowe

`X:/Gra/angler-factory-builds/v05/`:
- `angler_anim_v05.glb`, `clips.json`, `frames.npz`, `grips.npz`,
- `anim_qa.md` i `anim_qa.json` (V0.2), `anim_qa_v03_robocze.*` (robocza V0.3),
- `sheets/`: arkusze klatek (8 klatek, z przodu i z boku), podglądy MP4 (10 fps: co trzecia klatka, przód i bok obok siebie), zbliżenia dłoni.

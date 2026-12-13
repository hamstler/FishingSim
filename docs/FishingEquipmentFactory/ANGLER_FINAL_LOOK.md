# Project Precision: wędkarz, ostateczny wygląd (statycznie)

2026-12-11, prośba użytkownika: „wypiecz na podstawie obecnego modelu wędkarza w trybie statycznym ostateczny wygląd wędkarza, ma być ultrarealistyczny człowiek, pokaż efekt końcowy”. Punktem wyjścia był build V0.3m (`v03m`, sesja model-catalog), opisany w [ANGLER_V03.md](ANGLER_V03.md); ten krok zamyka jego punkt 7 („rendery z HDRI, zbliżenia, QA”).

Uczciwie: to nadal człowiek z danych CC0 MakeHumana i własnego kodu, nie skan. Z bliska widać to głównie po kształcie twarzy i brwiach z kart. W plenerze i w portrecie wygląda jednak jak zdjęcie, a nie jak postać z gry.

```
python -I tools/angler_factory/outfit.py tools/angler_factory/specs/angler_v03.json X:/Gra/angler-factory-builds/final_v11 --size 2048 --folds X:/Gra/angler-factory-builds/v03g/folds
python -I tools/angler_factory/final_look.py X:/Gra/angler-factory-builds/final_v11/angler_v03.glb X:/Gra/angler-factory-builds/final_look/final11 --res 2560 --samples 192
python -I tools/angler_factory/outfit.py tools/angler_factory/specs/anglerka_v01.json X:/Gra/angler-factory-builds/anglerka_v05 --size 2048 --folds X:/Gra/angler-factory-builds/v03g/folds
python -I tools/angler_factory/final_look.py X:/Gra/angler-factory-builds/anglerka_v05/anglerka_v01.glb X:/Gra/angler-factory-builds/final_look/anglerka5 --res 2560 --samples 192
```

(Python z `X:/Gra/FishingSim/build/venv`; oba przez `bash /x/Gra/heavy-queue/run.sh`.)

## Co jest wypieczone (do gry)

Wszystko trafia do glb i do `textures/` obok niego, tak jak w V0.3. Szkielet, kości, rest pose, IBM, wagi i kolejność wierzchołków ciała są bez zmian, więc animacje fabryki klipów działają jak dotąd.

**Skóra** (`skin.py`, nowe opcje `skin.detail.colour`; wszystkie mają w kodzie domyślnie 0, więc starsze specyfikacje malują się jak wcześniej):

| opcja | co robi | wartość |
|---|---|---|
| `tan` | opalenizna człowieka z pleneru na odkrytej skórze (twarz, szyja, dłonie), najmocniejsza tam, gdzie skóra patrzy w górę i do przodu (grzbiet nosa, kości policzkowe) | 0,55 |
| `blotch` | nierówne, plamiste zaczerwienienie twarzy | 0,6 |
| `capillaries` | popękane naczynka na skrzydełkach nosa i policzkach | 0,45 |
| `lips` | wargi głębsze, różowobrązowe, ciemniejsze w linii zetknięcia | 0,8 |
| `spots` | piegi, plamy słoneczne i kilka znamion na odkrytej skórze | 0,8 |
| `veins` | miękkie żyłki na dłoniach | 0,35 |
| `red` | zaczerwienienie nosa, policzków, uszu i kostek (było 0,6) | 0,75 |

**Oczy** (`eyes.py`):

- **Tęczówka i twardówka:** tęczówka ciemniejsza (orzechowa), z mocniejszym pierścieniem rąbkowym; twardówka złamana biel (170, 156, 144). Jaśniejszy bursztyn w świetle dziennym świecił.
- **Menisk łzowy** (`tear_line`): cienki, mokry pasek w kącie między gałką a brzegiem dolnej powieki.
  - Brzeg powieki znajduje się z wierzchołków skóry przylegających do gałki.
  - Pasek jest częścią siatki `Cornea`, więc w grze dostaje ten sam przezroczysty materiał i nie trzeba dodawać nowej części.
- **Gałka pod powieką** (`tuck_mm` 0,4), poprawka wady widocznej na zbliżeniach. Dopasowana gałka (promień 15,6 mm) jest większa niż ta, do której przylegają powieki MakeHumana, i jej góra przebijała górną powiekę jako biały skrawek.
  - Teraz promień ze środka oka przez każdy wierzchołek gałki sprawdza, czy po drodze trafia na skórę. Jeśli trafia, wierzchołek jest cofany 0,4 mm pod nią. Część oka widoczna między powiekami nie trafia na skórę i zostaje bez zmian.
  - Rogówki nie cofa się (poszarpany brzeg łamał odblask na białe kropki). Jej trójkąty leżące w całości poza skórą są usuwane: 18 032 → 6 306 trójkątów, z tego ~180 to menisk.

**Koszula** (`outfit.py`, `piece_check`; spec: `albedo.grain = "pieces"`):

- **Wada:** krata była malowana wokół ciała według wysokości, więc na barkach jej poziome nitki układały się w daszki „^”.
- **Teraz:** krata leży prosto na każdym płaskim kawałku wykroju, jak na uszytej koszuli. Wyspa UV jest obrócona tak, żeby nitka szła w dół (`fabric.piece_angles`), i przeskalowana do metrów. Jej środek jest zakotwiczony tam, gdzie miała go krata owinięta wokół ciała, więc sąsiednie kawałki mniej więcej się schodzą.

**Rozmiar:** glb 85,0 MB, 175 392 trójkątów (v03m: 186 942; mniej o rogówkę pod powiekami).

| tekstury | rozdzielczość |
|---|---|
| skóra | 4096 |
| ubrania, oczy, włosy | 2048 |
| mapy detalu tkanin | 1024 na kafel |

## Rendery (`final_look.py`)

Nowe narzędzie robi zdjęcia jednej nieruchomej pozy, domyślnie `Idle_Loop` z gry: swobodna postawa, ręce wzdłuż ciała. A-poza buildu (`--pose modelled`) wyglądała jak manekin.

- **Siatka:** ciało i ubrania są zespawane na szwach UV i wygładzone dwoma poziomami Catmull-Clarka. To statyczny poziom szczegółu do zbliżeń; w grze siatka jest ta sama, bez podziału. Karty włosów, oczy, rogówka, zęby i język zostają bez zmian.
- **Materiały:** te same co w `render.py`, wyciągnięte do `render.material_factory`. Jedyna zmiana: włosy odbijają w swoim kolorze (`Specular Tint` = kolor, poziom 0,3), bo biały połysk w świetle kontrowym robił siwe skronie.
- **Plener:** HDRI z Poly Haven (pobrane w V0.3): `resting_place` (dzień) i `lilienstein` (złota godzina). Ziemia to łapacz cieni.
- **Studio:** ciemne tło, cztery softboxy i światło na odblask w oczach.
- **Kadr i ekspozycja:** AgX (Medium High Contrast), obiektywy 70–100 mm z głębią ostrości ustawioną na wierzchołek rogówki.
- **Wydajność:** Cycles na RTX 3080 (OptiX), adaptacyjne próbkowanie, OIDN, całe klatki w pamięci (`use_auto_tile` wyłączone).
  - `full_day` i `three_day`: 3200 px, 256 próbek, ok. 13 min na ujęcie przy karcie dzielonej z innymi sesjami.
  - Pozostałe: 2560 px, 192 próbki, ok. 40 s na ujęcie, gdy karta była wolna.
  - Pierwszy przebieg przerwał się po trzech ujęciach: ktoś usunął pliki kafli Cycles z `%TEMP%`. Pomijanie gotowych ujęć: `FINAL_SKIP_EXISTING=1` z `--no-prepare`.

Ujęcia: `full_day`, `three_day`, `back_day`, `portrait_day`, `profile_day`, `portrait_gold`, `studio_face`, `studio_three`, `eye`, `hands`, `hand_close`, `cloth_chest`, `boots`. Pliki są w `X:/Gra/angler-factory-builds/final_look/final/` (`final_<ujęcie>.png`, kopie JPG w `jpg/`, `sheet_final.jpg`); arkusz pomniejszony: [renders/angler_final_look.jpg](renders/angler_final_look.jpg).

## QA (build `final_v4` wobec `v03m`)

| | v03m | **final_v4** |
|---|---|---|
| `see_qa`: piksele dziur (48 widoków) | 0 | **0** (PASS) |
| `cloth_qa`: przebicia > 1 mm (23 animacje × 12 klatek) | 0 | **0** (PASS) |
| `qa.py`: rozciągnięte trójkąty, Idle_Loop / Fixing_Kneeling | 107 / 721 | **106 / 724** |
| `rig_qa` | alignment, weights FAIL | identycznie (te same liczby) |

`qa.py` pokazuje teraz więcej FAIL-i rozciągnięcia, ale to tylko mianownik. Procent liczy się od wszystkich trójkątów, a usunięta rogówka (sztywna, nigdy się nie rozciąga) zmniejszyła ich liczbę z 44 782 do 33 232. Liczba rozciągniętych trójkątów jest ta sama, co pokazuje tabela. Stare FAIL-e (`rig_qa` alignment i weights, podeszwy w `qa.py`) są opisane w ANGLER_V03.md.

## Widoczne i jeszcze otwarte

- **Brwi** z kart w makro (ujęcie `eye`, 17 cm) mają ostre, ciemne kreski przy ogonie; w portrecie wyglądają dobrze.
- **Dolne rzęsy** MakeHumana są długie i gęste jak na mężczyznę.
- **Krata na szwach** kawałków się nie schodzi (zakotwiczenie jest przybliżone). Tak też bywa w prawdziwych koszulach, ale szwu nie ma w geometrii.
- **Dłonie** w `Idle_Loop` są w luźnej pięści. Siatka palców MakeHumana jest na zbliżeniu miękka, ale już bez kantów (Catmull-Clark).
- **W grze (HDRP)** potrzebne są:
  - menisk łzowy z materiałem rogówki (`FS/Cornea`): działa bez zmian w kodzie, bo jest częścią siatki `Cornea`;
  - nowe tekstury skóry i koszuli: wystarczy podmienić glb.

  Import do Unity należy do sesji angler-game.

## Poprawka po uwagach (v6): skóra i tkaniny były za gładkie

Uwaga użytkownika do v4: „skóra, tekstury to wszystko jest za gładkie, nie ma w tym realizmu”. Przyczyny, po zmierzeniu tekstur:

- **Rzeźba skóry:** pory i mikrorzeźba były wypieczone, ale za płytko. Odchylenie normal mapy na policzku wynosiło 2,2/128; skany prawdziwej skóry mają kilka razy więcej.
- **Połysk skóry:** szorstkość twarzy była prawie równa (0,50 ± 0,04), więc połysk nie rozbijał się na porach i skóra wyglądała jak wosk.
- **Kolor skóry:** prawie jednolity.
- **Spodnie:** AO MakeHumana ma namalowane zagięcia jego dżinsów, które na symulowanych fałdach wyglądały jak brudne smugi.
- **Koszula:** krata była ostra i nasycona, jak nadruk.

| zmiana | gdzie | v4 → v6 |
|---|---|---|
| pory głębsze (głowa 0,03 → 0,08 mm, policzki 0,045 → 0,12, nos 0,06 → 0,15) | spec `skin.detail.pores` | |
| mikrorzeźba między porami: szum 0,35 i 1,6 mm, mocniejsza na odkrytej skórze | `skin.py` `detail.micro` (nowe, domyślnie 0) | |
| zmarszczki 1,6–2 razy głębsze (czoło, kurze łapki, bruzdy, szyja) | spec `skin.detail.wrinkles` | |
| siła normal mapy | spec `normal_strength` 1 → 2 | odchylenie 2,2 → **12,5** /128 |
| drobna nierówność pigmentu (1,8 mm), ciemniejsze pory i bruzdy | `skin.py` `colour.fine_mottle` (nowe) | |
| szorstkość: strefa T 0,34, policzki 0,44, plamy tłuste/suche, pory szorstsze | spec `skin.detail.roughness`, `skin.py` `noise`/`micro` (nowe) | 0,50 ± 0,04 → **0,46 ± 0,07** |
| flanela szczotkowana: rozmyte brzegi pasów (0,8 mm), mocniejszy szum włókien, barwy o 18 % szarsze, sprane plamy | `textures.flannel`: `edge_fuzz_mm`, `fuzz`, `saturation`, `fade` (nowe) | |
| AO MakeHumana osłabione (koszula 0,3, spodnie 0,15; było 0,55) | `outfit.py` `material.ao_weight` (nowe) | |
| delikatny połysk włókien tkanin w renderach | `render.CLOTH_SHEEN` | |

- **Połysk tkanin:** wartości 0,3–0,6 kładły srebrną mgiełkę, więc zostały 0,08–0,18. W grze odpowiada temu shader Fabric w HDRP; w Lit połysku tkanin nie będzie.
- **Nowe ujęcie** `skin_cheek` (makro policzka, 22 cm) pokazuje pory.
- **Geometria:** bez zmian (175 392 trójkąty, `see_qa` 0 dziur). Zmieniły się tylko tekstury; glb ma 101 MB, bo mapy ze szczegółem gorzej się kompresują.
- **Porównania:** `X:/Gra/angler-factory-builds/final_look/final6/jpg/przed_po_*.jpg`.
- **Dalej widać:**
  - twarz MakeHumana jest młoda i gładka w bryle: brak worków pod oczami, bruzdy nosowo-wargowe tylko w teksturze;
  - spodnie mają jeszcze lekkie smugi z fałd zdjęcia dżinsu;
  - jaśniejsze nitki kraty są lekko „kropkowane”.

  Dalszy krok realizmu wymagałby rzeźby twarzy (geometria) albo skanu, którego nie mamy na licencji CC0.

## Rzeźba twarzy (v8)

Decyzja użytkownika 2026-12-11: „Rzeźba twarzy”, czyli starsza, zmęczona, ogorzała twarz w bryle, a nie tylko w teksturze.

**Skąd kształty.** Użyte są własne celowniki twarzy MakeHumana (CC0, ten sam pakiet MPFB co baza; nic nie pobierano), nałożone w `body.py` po makrach, tak jak robi to MakeHuman.

- **Nowy klucz specyfikacji:** `detail_targets` (ścieżka pod `targets/` → waga), w `angler_v03.json` w `body_override`, więc specyfikacja V0.1 zostaje bez zmian.
- **Siatka i rig:** te same wierzchołki ciała, a szkielet, wagi i kości bez zmian. Rogówka ma o 1 030 trójkątów mniej (174 362 zamiast 175 392), bo przy cięższych powiekach więcej jej trójkątów leży w całości pod skórą i odpada.
- **Przesunięcia:** do ~4–9 mm na celownik, głównie na twarzy.

| celownik | waga | co daje |
|---|---|---|
| `head/head-age-incr` | 1,0 | formy wieku twarzy |
| `eyes/*-eye-bag-incr`, `*-eye-bag-height-incr` | 1,0 / 0,5 | pełniejsze i niższe worki pod oczami |
| `eyes/*-eye-eyefold-down` | 0,5 | cięższe górne powieki |
| `mouth/mouth-laugh-lines-out` | 1,0 | głębsze bruzdy nosowo-wargowe |
| `mouth/mouth-angles-down` | 0,35 | kąciki ust lekko w dół |
| `cheek/*-cheek-volume-decr`, `*-cheek-bones-incr` | 0,4 / 0,4 | szczuplejsze policzki na mocniejszych kościach |
| `forehead/forehead-temple-decr` | 0,5 | zapadnięte skronie |
| `head/head-square` | 0,35 | kanciastsza żuchwa |
| `nose/nose-hump-incr` | 0,3 | lekki garb nosa |

**Kurze łapki** (`skin.py`): na v7 widać było długie proste kreski przez skronie. Promienie liczone tylko w płaszczyźnie twarzy biegły dalej po boku głowy. Teraz:
- okno jest mierzone w 3D od kącika oka;
- każdy promień ma inną długość, faluje i się rwie;
- zasięg to `wrinkles.crows_reach_m` 0,02.

**QA** (`final_v7`, ta sama geometria co v8):
- `see_qa`: 0 dziur;
- `cloth_qa`: PASS;
- `qa.py`: rozciągnięcie w granicach 0,01–0,03 punktu procentowego od v4;
- `rig_qa`: te same FAIL-e co v4 (alignment, weights; znane z V0.3).

**Pliki:**
- build: `X:/Gra/angler-factory-builds/final_v8`;
- rendery: `X:/Gra/angler-factory-builds/final_look/final8`.

**W grze:**
- glb i tekstury trzeba podmienić; import należy do sesji angler-game;
- twarz jest częścią siatki `Body`, więc animacje i klipy działają bez zmian;
- klipy fabryki animacji liczone na starej siatce warto przepuścić jeszcze raz przez ich QA, choć głowa porusza się sztywno z kośćmi.

## Głębia oczu (v9)

Uwaga użytkownika do v8: „oczy itp. nie mają dobrej głębi”. Przyczyny:

1. **Za duża gałka.** Gałka dopasowana do kulki oka MakeHumana miała promień 15,65 mm; prawdziwe oko ma około 12. Na tak dużej kuli widoczne białko prawie się nie zakrzywia pod powieki: oko wyglądało na płaskie, jak naklejone.
   - **Poprawka:** `eye.radius_scale` 0,8 (12,5 mm) i `keep_front` (nowe w `eyes.py`). Przód oka zostaje w tym samym miejscu, a środek przesuwa się do przodu wzdłuż kierunku patrzenia.
   - **Efekt:** białko ucieka w głąb oczodołu i ciemnieje w kącikach.
   - Rogówka, menisk łzowy i cień powiek liczą się od nowa z nowego promienia.
2. **Brak odblasku światła w rogówce** (w renderach).
   - Sprawdzone lustrzaną rogówką (`FINAL_DEBUG_MIRROR=Cornea`, nowe w `final_look.py`): rondo kapelusza zasłania oczom każde światło z góry, łącznie z dawnym światłem na odblask 45 cm nad oczami. W rogówce odbijało się tylko ciemne studio.
   - **Poprawka:** światło odblaskowe nisko, na wysokości obiektywu, mniejsze i ostrzejsze.
   - W plenerze to prawda fizyczna: pod rondem oczy są ciemniejsze.

**QA** `final_v9`: `see_qa` 0 dziur, `cloth_qa` PASS (zmieniły się tylko oczy).

**Pliki:** build `X:/Gra/angler-factory-builds/final_v9`, rendery `final_look/final9` (porównania: `jpg/przed_po_oko.jpg`, `przed_po_oczy.jpg`).

## Uśmiech, wzrok bez zeza i otwarte oczy (v10–v11)

Uwagi użytkownika:
- „lekki, nieprzesadzony uśmiech … chwila odprężenia … naturalność … niech nie mają zeza”;
- potem do v10: „tęczówka i źrenica powinna być widoczna w pełni, a nie jak teraz gdzie oczy wyglądają jakby patrzył w sufit”.

Zmiany (obie postaci, w `body_override.detail_targets` i w pozycji `Eyes`):
1. **Uśmiech:** celownik CC0 MakeHumana `expression/units/caucasian/mouth-corner-puller` 0,3 (pełna wartość to szeroki uśmiech, ~12,8 mm w kącikach). Usunięte `mouth-angles-down`.
2. **Bez zeza:** `eye.converge_m` 1,2 (nowe w `eyes.py`). Obie gałki patrzą na jeden punkt 1,2 m przed twarzą. Wcześniej patrzyły równolegle, a z bliskiej, ukośnej kamery wyglądało to jak zez rozbieżny.
3. **Otwarte oczy:**
   - **Przyczyna sufitu:** szpara powiek MakeHumana leży 1,2–2,5 mm poniżej osi gałki. Gałka patrząca po osi głowy chowała tęczówkę i źrenicę pod górną powieką. Dokładało się do tego przymrużenie z v10 (`eye-*-slit` 0,1) i opadające fałdy powiek.
   - **Poprawka:**
     - `eye.aperture_pitch` 1,0 (nowe w `eyes.py`): kierunek patrzenia każdej gałki obniżony na środek szpary powiek, zmierzony na skórze, która przylega do gałki;
     - usunięte `eye-*-slit`;
     - `eye-left/right-opened-up` 0,35 (górna powieka ~1,3 mm wyżej);
     - u wędkarza `eyefold-down` 0,5 → 0,25.
   - **Zmierzone** (raport `eyes` w `outfit_report.json`):

     | | obniżenie wzroku | szpara powiek |
     |---|---|---|
     | wędkarz | 9,3° | 6,7 mm |
     | wędkarka | 2,0° | 9,4 mm |

**Efekt:** cała źrenica i prawie cała tęczówka są widoczne (górna powieka nachodzi na nią tylko odrobinę, jak u człowieka), wzrok idzie na wprost, a uśmiech został. Porównanie: [renders/angler_eyes_open_v11.jpg](renders/angler_eyes_open_v11.jpg).

**Nowe ujęcie** `studio_front` w `final_look.py`: twarz z przodu, obiektyw na wysokości oczu (15 ujęć).

**QA** `final_v11`: `see_qa` 0 dziur, `cloth_qa` PASS (Body>Shirt 0/276).

**Pliki:** build `X:/Gra/angler-factory-builds/final_v11`, rendery `final_look/final11`, arkusz [renders/angler_final_look.jpg](renders/angler_final_look.jpg).

## Wędkarka (v01 spec, build anglerka_v05)

Spec: `specs/anglerka_v01.json`, ciało: `specs/anglerka_body_v01.json`. Ta sama fabryka, szkielet, animacje i krój ubrań co u wędkarza.

**Ciało:** makra MakeHumana:
- płeć 0, wiek 0,6, mięśnie 0,55, waga 0,5, proporcje 0,6;
- wzrost 1,67 m;
- twarz: `head-age-incr` 0,4, bruzdy śmiechu 0,45, worki pod oczami 0,35, kości policzkowe 0,3.

**Bez kapelusza.** Włosy:
- MakeHumanowy kucyk `ponytail01`, przebarwiony z luminancji obrazka na kasztan (`tint_colour`, nowe w `outfit.py`);
- matowy, bez anizotropii (render hints w `<id>.json`, czytane przez `render.py`): na skorupie z kartami pasm anizotropia dawała szare, lśniące płaty;
- uczciwie: to skorupa, nie pasma, więc z bliska widać „kask” i twardą linię włosów.

**Brwi:** karty pasm jak u wędkarza (533 karty). Nowa gałąź w `outfit.py` buduje brwi z kart także bez proceduralnych włosów.

**Rzęsy:** `eyelashes02`.

**Oczy:**
- szaroniebieska tęczówka;
- gałka 12,5 mm;
- wzrok na środek szpary powiek, zbieżność 1,2 m, lekki uśmiech (jak wyżej).

**Skóra:** `middleage_lightskinned_female_diffuse`, bez zarostu, płytsze pory i zmarszczki.

**Ubranie:** te same części (koszula w kratę granat/rdza/brąz/krem, kamizelka, spodnie, buty) w innych kolorach.

**QA** `anglerka_v05`:
- `see_qa`: 0 dziur.
- `qa.py --fit-pelvis --reference mh_female_casual`:
  - `stretch` FAIL w 8 animacjach z rękami daleko od pozy modelowanej (Interact, PickUp_Table, Consume, Farm_Watering, FoldArms, Lantern, TreeChopping, Walk_Carry), tak samo jak u wędkarza;
  - `ground_vs_reference` FAIL w siedzeniu;
  - `thrown` i `ground` ok.
- `cloth_qa`: **FAIL**, jedno miejsce:
  - **gdzie:** skóra pod prawą pachą (wierzchołek 8739) wychodzi do 2,64 mm przez koszulę w 44 z 276 klatek, gdy ręka idzie do przodu i w górę (Farm_*, FoldArms, Rail_Call, TreeChopping);
  - **przyczyna:** w tych klatkach trójkąt koszuli nad nią składa się sam na siebie (jego normalna odwraca się względem skóry);
  - **co nie pomogło:** głębsze osadzenie (`settle` 3 mm), `weight_fit` ani przesunięcie wierzchołka w głąb (próba: w 153 ze 161 klatek przesunięcie działało w złą stronę, cofnięta);
  - **otwarte:** wagi koszuli pod pachą.

**Pliki:** build `X:/Gra/angler-factory-builds/anglerka_v05`, rendery `final_look/anglerka5`, arkusz [renders/anglerka_final_look.jpg](renders/anglerka_final_look.jpg).

## Do gry: wędkarz v13, wędkarka v08 (2026-12-13)

Użytkownik wznowił prace nad modelami, żeby oba ciała trafiły do gry. Szkielet i poza spoczynkowa się nie zmieniły (od nich zależą klipy angler-game).

**QA także na klipach gry.** Gra odtwarza na tym ciele 15 klipów wędkarskich z fabryki (a nogom przy chodzeniu daje Walk_Loop z animacji wieśniaków). Dotąd QA sprawdzało tylko animacje wieśniaków.
- `cloth_qa.py`, `qa.py` i `weight_fit.py` biorą teraz klipy gry: `--anims GLB` w CLI, `"anims": {"M": [...]}` w specu `weight_fit`.
- Kopie klipów gry: `X:/Gra/angler-factory-builds/game_clips/` (`angler_anim_v05_1213.glb`, `anglerka_anim_ka40.glb`).
- `build_qa.sh SPEC OUT ID REFERENCE CLIPS` buduje model i uruchamia see_qa, cloth_qa ×2 i qa ×2. Wynik trafia do `OUT/qa_summary.txt`.

**Co QA na klipach gry znalazło w v11:**
- rozciągnięcia 0,61–0,90 % trójkątów w każdym klipie (limit 0,5 %), nawet w `hold_idle`. Źródła:
  - palce i kostki butów: 130 z 267 trójkątów. Wygładzenie wag butów z pozycji ubrania nadpisywał późniejszy krok;
  - koszula nad ramionami;
  - krok spodni;
  - gardło pod brodą, gdy głowa patrzy na kołowrotek;
- `cloth_qa`: skóra wychodzi przez koszulę z przodu barków do 5,5 mm. Trójkąt koszuli składa się tam sam na siebie, gdy ręka idzie do przodu.

**Co zmieniono w fabryce:**
- `final_smooth` (`outfit.py`): ostatnie wygładzenie wag przed zapisem (buty, spodnie, koszula przy ramionach, skóra gardła). Daje 0,17–0,45 % w każdym klipie gry.
- `weight_fit`:
  - nowe pary: spodnie pod koszulą, kamizelką i butami (ich wygładzenie je przesunęło);
  - `cut_through_mm`: skóra, której żadne wagi nie utrzymają pod koszulą (z przodu barków, pod pachą), jest wycinana z siatki. Tylko dalej niż 5 cm od otwartych krawędzi koszuli (kołnierz, mankiety, pachy), więc nie widać dziury. see_qa to potwierdza;
- wędkarka:
  - prawa pacha: lokalne wygładzenie wag koszuli (`smooth_weights_near`) i wycięcie;
  - włosy: kucyk z kart pasm (`hair.py` `build_ponytail`) zamiast skorupy MakeHumana. Na głowie karty płyną do gumki, ogon to wiązka kart od gumki w dół, gumkę oplata 6 kart. Na LOD0 około 100 tys. trójkątów, tyle co włosy wędkarza;
- skóra twarzy:
  - wędkarz: mniej czerwieni i plam, mniej połysku strefy T (uwaga Codexa z rundy 58: twarz pomarańczowa i błyszcząca przy dłoniach);
  - wędkarka: więcej opalenizny na odsłoniętej skórze (Codex: twarz i dłonie bardzo jasne).

**Jasna kropka na kamizelce w arkuszach gry** to celownik HUD w środku kadru, nie wada modelu.

**Zdjęcia z gry:** `tools/angler_factory/game_shots.py --player KOPIA_BUILDU --models DIR --out DIR [--body anglerka]`.
- Podmienia modele w kopii buildu. Każdy plik najpierw usuwa, więc przy kopii z twardymi dowiązaniami nie nadpisuje oryginału.
- Uruchamia smoke `angler` gry: ciało gracza z 3,2 m (`angler_around_*`), potem wędkarza nad wodą w pozach klipów z bliska (`FISHSIM_NPC_LIVE`), w południe.

**Zbliżenia w Cycles:** `final_look.py --clips GLB --pose cast_side_p70@0.46` daje pozy z klipów gry. Ujęcia `hair_back`, `hair_side`, `collar`, `collar_back`, `armpit`, `cuff_r`, `cuff_l`, `hem_waist`, `hem_boot` celują w stawy pozy.

**Wyniki QA** (`qa_summary.txt` w każdym buildzie):

| | wędkarz `final_v13b` | wędkarka `anglerka_v08` |
|---|---|---|
| see_qa | PASS (0 dziur) | PASS (0 dziur) |
| cloth_qa, klipy gry | PASS | PASS |
| cloth_qa, animacje wieśniaków | PASS | PASS |
| qa, klipy gry | PASS (rozciągnięcia, wyrzucone wierzchołki, podeszwy) | PASS |
| qa, animacje wieśniaków | FAIL tylko na podeszwach: TreeChopping i Yes −6,2 / −6,0 mm (limit −5); klęczenie i Farm_PlantSeed 23–27 mm głębiej niż model odniesienia | FAIL tylko na `ground_vs_reference` w siedzeniu (podeszwy 24 mm, odniesienie 53 mm) |

- Rozciągnięcia mieszczą się wszędzie w limicie albo w wyniku modelu odniesienia.
- Pozostałe FAIL dotyczą animacji wieśniaków, których to ciało w grze nie gra (rąbanie, klęczenie, siedzenie na pniu). Grę obejmują klipy wędkarskie i Walk_Loop/Idle_Loop, a tam wszystko przechodzi.

**Szczegóły:**
- `final_v13b` to build `final_v13` plus drugi przebieg `weight_fit` (`passes: 2` w specu daje to samo). Wycięto 11 ścian skóry z przodu barków i 4 ściany koszuli pod kamizelką.
- `anglerka_v08`: drugi przebieg nic nie zmienia (plik identyczny). Wycięto 6 ścian skóry pod lewą pachą.
- LOD w formacie gry (`angler_import.body`) w trójkątach:

  | | LOD0 | LOD1 | LOD2 |
  |---|---|---|---|
  | wędkarz | 180 211 | 76 676 | 25 300 |
  | wędkarka | 175 922 | 72 394 | 23 517 |

- Pliki: `X:/Gra/angler-factory-builds/game_import/v13b`, `game_import/ka08`.

**Rendery i zdjęcia z gry:**
- Zbliżenia Cycles: `final_look/v13b` i `final_look/after_ka08`. Porównanie przed/po: `final_look/anglerka_before_after.jpg`.
- Zdjęcia z gry: `game_shots/sheet_man.jpg` i `game_shots/sheet_anglerka.jpg` (FishingSim 0.22.1, południe, jakość 4).

**Do poprawy u wędkarki** (widać na zbliżeniach):
- Karty pasm kończą się na karku prostą, twardą linią, jak przy podgolonym karku.
- Z boku między czaszką a początkiem kucyka widać szczelinę.
- W grze włosy łapią szary połysk na czubku.

## Wędkarka v09: włosy (2026-12-13)

**Co było źle w v08 i co się zmieniło:**

- **Kark: twarda, prosta linia.**
  - Przyczyna: karty o szerokości 7–9 mm dochodziły do samej krawędzi.
  - Teraz: linia jest niżej (`nape_drop_m` 0.04) i ma szerszy pas przejścia (`fade_m` 0.016). Karty zwężają się na ostatnich 2 cm (`edge_m` 0.02, `edge_width` 0.3).
  - Doszła warstwa meszku (`fuzz`, 994 karty): krótkie pasemka 2–3 mm z kilkoma pojedynczymi włosami (wycinek komórki atlasu, `u_window` 0.14). Rosną z wnętrza krawędzi w dół, leżą na skórze i kończą się cienkimi końcówkami.
- **Szczelina z boku między głową a kucykiem.**
  - Przyczyna: wszystkie karty z głowy kończyły się na gumce.
  - Teraz: 40 % kart przechodzi przez gumkę do kucyka (`into_tail`, `into_tail_reach` 0.12–0.55 długości). Część na głowie jest skórowana jak skóra, część w kucyku jak kucyk.
- **Szary połysk na czubku w grze.**
  - Przyczyna: anizotropowy odblask HDRP w shaderze FS/Hair (`_Smooth` 0.55, `_Aniso` 0.8, na sztywno w AnglerMotion) na kartach o zgodnych normalnych.
  - Teraz: karty są skręcone mocniej (`head_twist` 0.35, `tail_twist` 0.3), a json ma `materials.hair` `smooth` 0.4 i `aniso` 0.6.
  - angler-game czyta te klucze od 0.22.3. Już w 0.22.1, bez nich, płachta zniknęła.

**Wyniki:**
- Build: `anglerka_v09b`.
- QA: see_qa, cloth_qa i qa na klipach gry przechodzą. Na animacjach wieśniaków, jak w v08, zostaje tylko `ground_vs_reference` w siedzeniu.
- Włosy mają 119 650 trójkątów (było 99 988).
- LOD w formacie gry:

  | LOD0 | LOD1 | LOD2 |
  |---|---|---|
  | 190 586 | 79 942 | 26 621 |

**Pliki:**
- Format gry: `game_import/ka09b`.
- Porównania: `final_look/anglerka_hair_v08_v09.jpg` i `game_shots/anglerka_hair_game_v08_v09.jpg`.
- `HAIR_DUMP=plik.pkl outfit.py ...` zapisuje wejścia kucyka i zatrzymuje build, żeby dało się pracować nad `hair.py` osobno.

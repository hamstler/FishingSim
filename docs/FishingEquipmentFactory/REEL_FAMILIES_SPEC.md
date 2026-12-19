# Rodziny kołowrotków z katalogu (etap 1 i partie)

Stan: 2026-12-09. Podstawa: [katalog 100 kołowrotków](../katalog_modeli/kolowrotki_100.md) (`kolowrotki_100.csv`, jeden wiersz na rozmiar). Brief: `X:\Gra\FishingSim\build\PROJECT_PRECISION_brief.md`.

## Zasada

- Wspólne moduły V0.4 zostają bez zmian: `cad/reel_front.py`, `shapes.py`, `build_cad.py`, `clay.py`, `game_reel.py`, `efactory/*`. Rozwija je sesja katalogu.
- Nowe rodziny leżą obok, w nowych plikach. Moduły V0.4 tylko importują, nie przepisują ich.
- Spinningowe, z wolnym biegiem i big pit są specyfikacjami (JSON) dla generatora V0.4.1.
- Multiplikatory i centerpin mają własne generatory (`reel_<typ>_*.py`), bo ich architektura jest inna: oś szpuli w poprzek wędki, inna rama i brak rotora.

| Plik | Co robi |
|---|---|
| `cad/reel_spin_family.py` | Spinning, wolny bieg, big pit. Bierze spec V0.4.1 i nadpisuje jego pola w jednostkach bazy (głębokość, szerokość i stożek szpuli, oś rotora, korbka). Konstrukcja V0.4.1 biegnie bez zmian, potem całość jest skalowana do rzeczywistego rozmiaru: średnica szpuli z katalogu / 48 mm bazy. Dokłada części rodziny: tylne pokrętło i dźwignię wolnego biegu na uchu korpusu. |
| `cad/reel_bc_lowprofile.py` | Multiplikator niskoprofilowy (BC_LP). |
| `cad/reel_bc_round.py` | Multiplikator okrągły (BC_ROUND); dziedziczy szpulę, prowadnik, kciuk, gwiazdę, korbkę i stopkę z niskoprofilowego. |
| `cad/reel_centerpin.py` | Centerpin (CENTERPIN). |
| `cad/reel_common.py` | Wspólne pomocnicze dla nowych rodzin: obrys, kopuła z loftu, promień do powierzchni, śruba, gwiazda, radełko, objętość wspólna, odległość. |
| `cad/build_family.py` | Buduje rodzinę ze specu. Wynik w tym samym formacie co `build_cad.py` (`.brep` + `.glb` na część, `parts.json`), plus wykończenie każdej części i `_meta`. |
| `cad/family_game.py` | GLB do gry: grupy ruchome z punktów obrotu, LOD L0/L1/L2 teselowane z B-rep, pilnuje budżetów ze specu, materiały z palety do json. Używa `game_reel.py` bez zmian. |
| `cad/family_qa.py` | Kolizje na dokładnym B-rep, w spoczynku i w ruchu, oraz gęsty pomiar luzu: siatka o cięciwie 0,02 mm, a trójkąty w miejscu spotkania części, czyli te, które mogą leżeć do 1 mm od drugiej części, dzielone do krawędzi 0,25 mm. Wynik jest ostrożny: przy krawędzi może zaniżyć luz najwyżej o 0,13 mm, nigdy go nie zawyża. `--batch` pomija pary z tej samej grupy ruchomej. |
| `cad/family_render.py`, `cad/family_run.sh`, `cad/render_family_stage1.sh` | Rendery Cycles przez kolejkę ciężkich zadań: PBR z palety części i clay. |
| `cad/quick_preview.py` | Roboczy podgląd siatek bez Blendera (numpy). Nie jest renderem do oceny. |
| `cad/family_specs.py` | Partie po etapie 1: z wierszy katalogu (spinningi, feedery i match, wolny bieg, big pity) robi specyfikacje w `specs/reels/`. Każda wartość ma status P/D/S/W (szczegóły w docstringu): średnica szpuli z danych producenta, z nawoju na obrót albo z klasy rozmiaru; skok z danych albo z proporcji; rdzeń szpuli z pierwszej podanej pojemności (żyłka w lb przeliczona); paleta serii. Tylny hamulec pomija. Specyfikacje etapu 1 zostawia. |
| `cad/family_batch.sh`, `cad/family_batch_report.py` | Partia: budowa, GLB z kontrolą (`family_qa.py --batch`) oraz render q34 i bok każdego modelu, każde jako osobne zadanie kolejki (kolejka uznaje slot starszy niż 50 min za porzucony). Krok, który padnie, jest powtarzany raz; log pierwszej próby zostaje jako `*.fail1.log`. `FORCE=1` przebudowuje model; model ze specem nowszym niż `qa.json` też jest przebudowywany. Progi: zbudowany, GLB, 0 kolizji w ruchu, 0 kolizji w spoczynku między grupami ruchomymi, gęsty luz między grupami ≥ 0,1 mm, L0/L1/L2 w budżecie, render. Wynik w `report.md`, `report.json` i arkusze serii. Raport czyta też katalogi etapu 1 (`r031_100` zamiast pełnego id). |

Uruchamianie:
- python: `X:/Gra/FishingSim/build/venv/Scripts/python.exe -I`;
- Blender: tylko przez `bash /x/Gra/heavy-queue/run.sh`.

## Układ i jednostki

- Wszędzie milimetry, `+Z` ku stopce (wędce), korbka lub uchwyty na `−X` (lewa ręka, jak każdy kołowrotek w grze).
- Spinning: oś szpuli `+Y` (do przodu), początek w punkcie obrotu rotora (jak V0.4).
- Multiplikatory i centerpin: oś szpuli `X`, żyłka wychodzi do przodu (`+Y`), początek w środku szpuli.
- Korbka kręci się do przodu: gałka nad górą w stronę szczytówki. Zapisane w `animation` specu.
- Brak napisów rozmiaru i marki na modelach.

## Status wymiarów (w każdym specu: `dimension_status`)

| Znak | Znaczenie |
|---|---|
| P | potwierdzone u producenta (źródło i data w `catalogue`) |
| D | wyprowadzone z danych producenta, na przykład rdzeń szpuli z podanej pojemności żyłki (gęstość nawoju 0,85) albo średnica nawoju z nawoju na obrót i przełożenia |
| S | oszacowane: proporcje ze zdjęć na wolnych licencjach (`build/reel_refs/<id>`) albo z bazy V0.4.1 |
| W | projekt generatora |

## Etap 1: modele

| Spec | Wzorzec (katalog) | Typ | Rozmiar | Dane P | Wyprowadzone (D) i szacunki (S) |
|---|---|---|---|---|---|
| `reel_r001_hokuto_szczyt_c2500s` | R001 | przedni hamulec | C2500S | szpula 44 × skok 13,5, 5,1:1, 175 g, 0,16-150 | rdzeń z pojemności; reszta = V0.4.1 × 0,917 |
| `reel_r001_hokuto_szczyt_4000` | R001 | przedni hamulec | 4000 | szpula 52 × skok 19, 5,3:1, 260 g, 0,30-180 | rdzeń z pojemności; V0.4.1 × 1,083 |
| `reel_r018_borealis_luz_fb_2500` | R018 | wolny bieg (baitrunner) | 2500 | 4,8:1, 68 cm, 360 g, 0,25-160 | średnica szpuli z nawoju (45,1); szerokość nawoju 18,5 (S); pokrętło i dźwignia W |
| `reel_r018_borealis_luz_fb_4000` | R018 | wolny bieg (baitrunner) | 4000 | 4,8:1, 75 cm, 415 g, 0,30-180 | średnica z nawoju (49,7); szerokość 20,5 (S) |
| `reel_r054_borealis_rozlewisko_5000c` | R054 | big pit | 5000C | skok 45, 4,9:1, 104 cm, 600 g, 0,35-300 | średnica z nawoju (67,6); stożek 1,0 i tylna warga 25,3 (S); korpus = V0.4.1 × 1,408 |
| `reel_r034_kaminari_iskra_dc_200` | R034 | multiplikator niskoprofilowy | 201 (lewa) | szpula 35 × 28, 7,4/8,5:1, 230 g | obrys, rama, prowadnik, stopka, rozstaw rączek 84 mm, rdzeń 0,7 R (S) |
| `reel_r031_hokuto_beben_200` | R031 | multiplikator okrągły | 201 | szpula 38 × 21, 4,8:1, 235 g | płyty R + 6,5, beczka 25–235°, oś korbki, rączki 78 mm (S) |
| `reel_r031_hokuto_beben_100` | R031 | multiplikator okrągły | 101 | szpula 33 × 19, 5,6/7,4:1, 220 g | jak wyżej, rączki 72 mm |
| `reel_r083_fjordline_kolowrot_1002` | R083 | centerpin | 1002 | bęben 114 × 18,5, 233 g, 8 lb-251 m | głębokość kanału 0,10 R z pojemności (żyłka 0,25 mm) |
| `reel_r083_fjordline_kolowrot_463` | R083 | centerpin (mooching) | 463 | bęben 116 × 25,4, 482 g, 30 lb-366 m | kanał 0,40 R (żyłka 0,55 mm); hamulec dźwigniowy niemodelowany (brak danych) |

## Partia 2: modele (specyfikacje z `family_specs.py`)

Dziesięć skrajnych rozmiarów z 197 specyfikacji, żeby sprawdzić generator na krańcach skali bazy (0,76–1,59):
- przedni hamulec: R001 1000, R006 500, R070 500, R028 4000, R044 8000-H, R061 25QD (feeder);
- big pit: R022 14000;
- wolny bieg: R014 Big, R057 14000, R073 10000.

Każdy wymiar ma status w `dimension_status` specu. Wszystkie dziesięć przechodzi progi partii, a z nimi przebudowane modele etapu 1 (zestawienie: `renders/etap2/report.md` w katalogu buildów).

Poprawki geometrii w `reel_spin_family.py`, wykryte gęstym pomiarem (CHANGELOG, partia 2). Moduły V0.4.1 są bez zmian:
- nasada ramion rotora jest przycięta za tylną płytą;
- otwór dźwigni wolnego biegu ma 0,25 mm luzu wokół sworznia, a łopatka między uszami jest przycięta do szerokości piasty;
- koniec drutu kabłąka jest przycięty równo z wewnętrzną ścianą uchwytu.

Każde cięcie jest sprawdzane (poprawna bryła, ograniczona objętość, położenie), a gdy coś się nie zgadza, budowa się zatrzymuje.

Wolne zdjęcia z katalogu użyte do proporcji:
- R001/R003/R004: spinning;
- R015–R018: wolny bieg;
- R022: Delphin Mamut, big pit;
- R034/R035/R066: niskoprofilowe;
- R031/R063/R064: okrągłe;
- R083/R084/R100: centerpin.

## Części i grupy ruchome

| Rodzina | Części (bryły B-rep) | Grupy w GLB (punkt obrotu) |
|---|---|---|
| spinning / wolny bieg / big pit | jak V0.4.1 (Body, SidePlate, RearProtector, Screws, Spool, LineClip, DragKnob, Rotor, BailArm, Roller, BailWire, BailHolder, BailScrews, Crank, Knob); wolny bieg dodatkowo RearKnob, FreeSpoolLever, a ucho z bolcem jest częścią Body | Body, Spool, Rotor, Bail, Crank; RearKnob (oś Y), Lever (oś X) |
| niskoprofilowy / okrągły | Frame, CoverPalm, BrakeDial, CoverCrank, CastControl, Screws, Spool, LineGuide, ThumbBar, StarDrag, Crank, Knob | Body (rama, pokrywy, pokrętła), Spool (oś X), LineGuide (przesuw po X), ThumbBar (oś X), Star, Crank (oś X) |
| centerpin | Backplate, LineGuard, CheckButton, Spool, SpindleNut, Handle1, Handle2 | Body, Spool (z rączkami, oś X) |

## Punkty chwytu wędkarza (`cad/reel_grip.py`, 2026-12-10)

Każdy kołowrotek z katalogu ma punkty, za które łapią ręce wędkarza (angler-anim, angler-game). `family_game.py` dopisuje je po zapisaniu GLB. Dla gotowych modeli: `python -I cad/reel_grip.py --all X:/Gra/equipment-factory-builds/family`.

**Gdzie i w jakich jednostkach.** Punkty trafiają do `points` w `<id>.json`, w metrach, w ramie generatora jak reszta punktów (Unity neguje x). W GLB są to puste węzły o tych samych nazwach, dzieci grupy, z którą się ruszają.

| Punkt | Rodziny | Co to jest | Węzeł w GLB pod |
|---|---|---|---|
| `HandlePivot`, `HandleAxis` | wszystkie | oś obrotu korbki; wektor osi wskazuje na zewnątrz, w stronę korbki (-X). Centerpin: oś szpuli w płaszczyźnie, w której stoją rączki | Crank (centerpin: Spool) |
| `KnobPivot`, `KnobAxis` | wszystkie | punkt na osi gałki tam, gdzie gałka styka się z ramieniem; wektor osi od ramienia ku końcówce. Spinning zachowuje punkt z generatora (koniec ramienia, 1,8–3,8 mm w głąb końcówki ramienia). Centerpin: rączka Handle1 na ścianie szpuli | Crank (centerpin: Spool) |
| `KnobPivot2`, `KnobAxis2` | baitcaster (podwójna rączka), centerpin (Handle2) | druga gałka | jak wyżej |
| `KnobGrip`, `KnobGrip2` | wszystkie | środek gałki na jej osi, tam gdzie chwytają palce | jak wyżej |
| `ThumbRest` | baitcaster | wierzch belki kciuka (ThumbBar) od strony przeciwnej do stopki (-Z), w połowie jej szerokości, tam gdzie naciska prawy kciuk | ThumbBar |
| `RimGripPoint` | centerpin | zewnętrzne obrzeże przedniego kołnierza szpuli od strony stopki, czyli wędki, tam gdzie palce hamują szpulę. Nie obraca się | Body |

**Pole `grip` w json:**

| Klucz | Znaczenie |
|---|---|
| `category` | spinning, baitcasting, centerpin, spincast albo ice |
| `knobs` | liczba gałek |
| `knob_diameter_mm` | największa szerokość w poprzek osi; przy gałce-łopatce to szerokość łopatki |
| `knob_thickness_mm` | najmniejsza szerokość w poprzek osi |
| `knob_length_mm` | długość wzdłuż osi |
| `crank_arm_mm` | odległość KnobPivot od osi korbki, czyli promień, po którym idzie ręka; centerpin: od osi szpuli |
| `crank_arm2_mm` | to samo dla drugiej gałki |
| `knob_offset_mm` | przesunięcie KnobPivot wzdłuż osi korbki |
| `qa` | wynik kontroli |

**QA.** Bramka 0,5 mm. Każdy wynik zapisuje się w `grip.qa` oraz w `<build>/grip_qa.json`. Zestawienie jest w `family/renders/grip/report.md`, a `family_batch_report.py` odrzuca model bez punktów albo z nieudaną kontrolą.
- **Punkty na osi.** HandlePivot, KnobPivot* i KnobGrip* leżą w odległości ≤ 0,5 mm od osi obrotu, którą niesie B-rep części: powierzchni obrotowej, walca, stożka, torusa albo krawędzi kołowej, równoległych do osi w granicy 0,5°. Toczone gałki nie mają krawędzi kołowych, za to ich ściany są powierzchniami obrotowymi.
- **Kontrole niezależne od tej osi:**
  - przekrój gałki na siatce 0,03 mm jest na niej wyśrodkowany;
  - KnobPivot leży w materiale gałki albo ramienia, ≤ 0,5 mm;
  - ThumbRest leży na powierzchni belki, na jej wierzchu (0,3 mm nad nim jest już poza bryłą, 0,3 mm pod nim w bryle);
  - RimGripPoint leży na powierzchni szpuli, na jej zewnętrznym promieniu (odchyłka promienia ≤ 0,5 mm, test na zewnątrz i do środka).
- **Węzły GLB.** Położenie każdego węzła (grupa plus węzeł) musi się zgadzać z punktem w json z dokładnością do 1 µm.

**Stan 2026-12-10: 28 z 28 kołowrotków przechodzi** (23 spinningowe, w tym wolny bieg, big pit i feeder; 3 baitcastery; 2 centerpiny). Największa odchyłka to 0,142 mm: KnobPivot baitcastera leży na tylnej ścianie gałki, 0,1–0,14 mm od bryły.

**Słabe strony:**
- Punkt kciuka i obrzeża to jeden punkt, nie obszar. Dłoń i palce dopasowuje IK po stronie animacji.
- Kolejność gałek podwójnej rączki jest umowna. KnobPivot to gałka bliżej stopki (+Z), przy pozycji spoczynkowej korbki.

## Wyjścia

- **Bryły i manifest**: `X:\Gra\equipment-factory-builds\family\<model>\` (`*.brep`, `*.glb`, `parts.json`, `qa.json`).
- **GLB do gry**: `X:\Gra\equipment-factory-builds\family\game\<id>.glb` + `.json` (grupy, punkty, nawój, materiały, poziomy LOD).
  - Do repozytorium (`assets/models/factory/`) trafią dopiero po akceptacji użytkownika, bo każdy plik ma 5–7 MB.
- **Rendery**: `X:\Gra\equipment-factory-builds\family\renders\`; arkusze w [renders/](renders/) (`family_stage1_*`).

## Czego generatory jeszcze nie mają (uczciwie)

- **Spinning, wolny bieg, big pit**: korpus to zawsze skrzynia V0.4.1 w skali.
  - Kształt korpusu nie zmienia się między seriami, różni je tylko paleta i rozmiar.
  - Big pit dostaje długą szpulę i dłuższe ramiona rotora, ale korpus ma proporcje spinningu 3000. Prawdziwy big pit ma korpus mniejszy względem szpuli.
  - Tylny hamulec (SPIN_RD, FREESPOOL_RD) jeszcze nie istnieje.
  - Komora hamulca ma stałe promienie, więc rdzeń szpuli nie schodzi poniżej 16,6 mm w jednostkach bazy. Głębokie szpule z katalogu (duża pojemność cienkiej żyłki) mają przez to mniej żyłki niż u producenta. `family_batch_report.py` zaznacza modele poniżej 85 % podanej pojemności.
    - W partii 2: R044 84 %, R057 77 % i R073 59 % podanej pojemności. Bęben R073 jest za płytki na 310 m żyłki 0,45.
  - Zaokrąglenie końca dźwigni wolnego biegu (r 0,9) OCC zawsze odrzuca, więc koniec zostaje ostry. Jest to w logu budowy („0 edges rounded, 4 skipped”).
  - Luz kabłąka przy rotorze w najmniejszych rozmiarach to tylko 0,11–0,12 mm (R070 500: 0,109): pałąk i ogranicznik są dobrane do 116°, a mała skala zbliża ramię kabłąka do rotora.
- **Multiplikatory**:
  - brak rzeczywistego mechanizmu w środku: przekładni, ślimaka poziomownicy, hamulca odśrodkowego czy magnetycznego (z zewnątrz ich nie widać);
  - pokrywy są kopułami z loftu przez wsunięte obrysy, bez linii charakteru i bez osobnej płyty bocznej;
  - okienko DC i pokrętło hamulca elektronicznego są tylko symbolicznym pokrętłem.
- **Centerpin**: brak zapadki i sprężyny w środku; przycisk zapadki to suwak na płycie. Hamulec dźwigniowy modelu 463 nie jest modelowany.
- **Spincast, underspin, podlodowe, trolling z licznikiem, feeder z tylnym hamulcem**: jeszcze nie ma (etap 2, po akceptacji).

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
| `cad/family_qa.py` | Kolizje na dokładnym B-rep, w spoczynku i w ruchu. |
| `cad/family_render.py`, `cad/family_run.sh`, `cad/render_family_stage1.sh` | Rendery Cycles przez kolejkę ciężkich zadań: PBR z palety części i clay. |
| `cad/quick_preview.py` | Roboczy podgląd siatek bez Blendera (numpy). Nie jest renderem do oceny. |
| `cad/family_specs.py` | Partie po etapie 1: z wierszy katalogu (spinningi, feedery i match, wolny bieg, big pity) robi specyfikacje w `specs/reels/`. Każda wartość ma status P/D/S/W (szczegóły w docstringu): średnica szpuli z danych producenta, z nawoju na obrót albo z klasy rozmiaru; skok z danych albo z proporcji; rdzeń szpuli z pierwszej podanej pojemności (żyłka w lb przeliczona); paleta serii. Tylny hamulec pomija. Specyfikacje etapu 1 zostawia. |
| `cad/family_batch.sh`, `cad/family_batch_report.py` | Partia: budowa, GLB, kontrola (`family_qa.py --batch`) i render q34 + bok każdego modelu przez kolejkę. Potem progi: zbudowany, GLB, 0 kolizji w ruchu, 0 kolizji w spoczynku między grupami ruchomymi, L0/L1/L2 w budżecie, render. Wynik w `report.md` i arkusze serii. |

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
- **Multiplikatory**:
  - brak rzeczywistego mechanizmu w środku: przekładni, ślimaka poziomownicy, hamulca odśrodkowego czy magnetycznego (z zewnątrz ich nie widać);
  - pokrywy są kopułami z loftu przez wsunięte obrysy, bez linii charakteru i bez osobnej płyty bocznej;
  - okienko DC i pokrętło hamulca elektronicznego są tylko symbolicznym pokrętłem.
- **Centerpin**: brak zapadki i sprężyny w środku; przycisk zapadki to suwak na płycie. Hamulec dźwigniowy modelu 463 nie jest modelowany.
- **Spincast, underspin, podlodowe, trolling z licznikiem, feeder z tylnym hamulcem**: jeszcze nie ma (etap 2, po akceptacji).

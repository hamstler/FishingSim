# Rodziny kołowrotków z katalogu: spincast, underspin i podlodowe (druga sesja budowy)

Stan: 2026-12-09. Podstawa: [katalog 100 kołowrotków](../katalog_modeli/kolowrotki_100.md). Pierwsza sesja (etap 1, [REEL_FAMILIES_SPEC.md](REEL_FAMILIES_SPEC.md)) robi spinningi, karpiowe, feederowe, multiplikatory i centerpin. Ta sesja przejęła rodziny, których etap 1 nie obejmuje.

## Co jest w tej partii

| Typ w katalogu | Wzorce | Rozmiary | Generator |
|---|---|---|---|
| SPINCAST | R050, R077, R078, R079, R098 | 12 | `cad/reel_spincast.py` (`SpincastReel`, nad wędką) |
| UNDERSPIN | R080 | 1 | `cad/reel_spincast.py` (ten sam, `mount: under`, spust zamiast przycisku) |
| ICE_INLINE | R085, R086 | 3 | `cad/reel_ice.py` (`InlineIceReel`) |
| ICE_STRAIGHT | R091 | 1 | `cad/reel_ice.py` (`JiggerReel`) |
| ICE_SPIN | R097 | 3 | specyfikacje dla `cad/reel_spin_family.py` (pierwszej sesji, bez zmian) |

Razem 20 specyfikacji, po jednej na wiersz rozmiaru w katalogu.

## Pliki

| Plik | Co robi |
|---|---|
| `cad/reel_spincast.py` | Spincast i underspin. Korpus toczony z kołnierzem i pokładem, pokrywa przednia (walec i kopuła superelipsy do płaskiego nosa z otworem), wkładka otworu, nieruchoma szpula, głowica z dwoma bolcami odbierającymi (wirnik), przycisk kciuka albo spust na widełkach wokół języka na trzonie, gwiazda albo pokrętło hamulca, korbka z jednym ramieniem i gałką. |
| `cad/reel_ice.py` | Inline: płyta tylna z trzpieniem, częściowa osłona szpuli, ramię z oczkiem prowadzącym, belka do stopki, obudowa przekładni, gwiazda hamulca, korbka, dźwignia wolnego spadku (FreeFall). Prosty bęben: płaska stopka-wspornik z oś i haczykiem na żyłkę, szpula z oknami w przedniej ściance, rączka na szpuli, nakrętka motylkowa. |
| `cad/spec_closed_ice.py` | Pisze wszystkie 20 specyfikacji z danych katalogu i opisuje, skąd każda liczba (pole `dimension_status`). |
| `cad/closed_build.py` | Budowa. Ten sam format wyjścia co `build_family.py`, które importuje bez zmian, plus nowe generatory. Skaluje wokół początku układu: poprawka, którą pierwsza sesja ma u siebie jeszcze poza commitem. |
| `cad/closed_game.py` | GLB do gry: `family_game.py` bez zmian, z nowymi nazwami grup (Button, Trigger, DragDial). |
| `cad/closed_qa.py` | QA z progami (bramki G1–G7, niżej). |
| `cad/closed_run.sh` | Cała partia: budowa → GLB z LOD → QA, kilka modeli naraz. Na końcu `closed_summary.py` pisze `summary.md`. |
| `cad/closed_render.sh` | Rendery PBR i clay przez kolejkę ciężkich zadań (`family_render.py` bez zmian) oraz zbiorczy arkusz `overview.jpg`. |

Uruchamianie (python `X:/Gra/FishingSim/build/venv/Scripts/python.exe -I`):

```
python -I tools/equipment_factory/cad/spec_closed_ice.py
JOBS=5 bash tools/equipment_factory/cad/closed_run.sh X:/Gra/equipment-factory-builds/family_b
bash tools/equipment_factory/cad/closed_render.sh X:/Gra/equipment-factory-builds/family_b
```

## Układ

- Spincast i underspin: jak spinning (oś szpuli +Y do przodu, +Z ku stopce, korbka na −X). Początek w płaszczyźnie obrotu głowicy.
- Spincast stoi na wędce (render ze stopką w dół, `--up +z`). Underspin wisi pod wędką (`--up -z`).
- Podlodowe: jak centerpin i multiplikatory (oś szpuli X, korbka lub rączka na −X, żyłka schodzi ze strony +Z do przodu, kołowrotek wisi pod wędką). Początek w środku szpuli.
- Korbka kręci się do przodu. Bez nadruków rozmiaru i marki.

## Skąd wymiary

| Znak | Znaczenie |
|---|---|
| P | z katalogu (strona producenta lub sprzedawcy, data odczytu w `catalogue`) |
| D | wyprowadzone z danych katalogu: średnica szpuli z nawoju na obrót i przełożenia, rdzeń i szerokość nawoju z podanej pojemności (gęstość nawoju 0,85) |
| S | oszacowane: proporcje ze zdjęć na wolnych licencjach (`build/reel_refs/R078` CC0, `R080` CC BY-SA 4.0) albo z mas modeli sąsiednich |
| W | wybór projektowy generatora |

- **Spincast**: kołnierz szpuli = średnica nawoju / 2 + 1 mm (D). Szerokość szpuli dobrana tak, żeby rdzeń wyszedł około 0,6 promienia nawoju; potem rdzeń policzony dokładnie z pojemności (D). Głowica, pokrywa, korpus, trzon i korbka (S) według zdjęć R078/R080. Profile, rowki pokrywy, rodzaj hamulca i paleta (W).
- **Ostoja Kapsel (R098)**: katalog nie podaje nawoju na obrót. Średnica nawoju (S) z masy obok rodzeństwa w katalogu: 44 mm (rozm. 6) i 48 mm (rozm. 10).
- **Linki US**: klasy lb przeliczone na typową średnicę żyłki mono (S): 2 lb 0,13; 4 lb 0,18; 6 lb 0,23; 8 lb 0,25; 10 lb 0,28; 12 lb 0,30; 15 lb 0,33; 20 lb 0,38 mm.
- **Podlodowe inline (W)**: wolnych zdjęć nie ma, a katalog nie podaje średnicy szpuli. Średnica (50 i 54 mm) i szerokość nawoju (10 mm) to mój wybór (W). Rdzeń policzony ze średniej z wierszy pojemności (D). Wiersze katalogu nie zgadzają się ze sobą: dla R085 różnią się do 38 %, dla R086 do 29 % objętości (pole dimension_status w specyfikacjach). Cała rama, osłona, oczko, korbka i dźwignia to (W).
- **Prosty bęben R091**: 76 × 19 mm z katalogu (P). Kołnierz 74 (S), rdzeń 0,5 R i całe mocowanie (W).
- **Podlodowy mini-spinning R097**: katalog mówi „zwykły SPIN_FD w skali 500”. Średnica szpuli (S) według klasy rozmiaru: 35 / 40 / 44 mm. Reszta to V0.4.1 w skali. Rdzeń z pojemności (D).

## QA z progami (`closed_qa.py`)

Metoda jak `family_qa.py` pierwszej sesji: wspólna objętość dokładnych brył B-rep i odległości na teselacji 0,05 mm. Ruchy podaje sam generator (`_report.motions`): korbka pełny obrót, głowica pełny obrót, poślizg szpuli przy hamulcu, przycisk do końca skoku, spust, gwiazda, pokrętło, szpula inline i bębna z rączką. Dla mini-spinningów ruchy liczone tak jak w `family_qa.py` (skok szpuli, wirnik z kabłąkiem na obu końcach skoku, otwieranie kabłąka, korbka).

| Bramka | Próg |
|---|---|
| G1 | każda bryła ważna |
| G2 | brak kolizji (> 0,05 mm³) w spoczynku między częściami różnych grup ruchomych |
| G3 | brak kolizji w żadnej pozycji ruchu |
| G4 | najmniejszy luz w ruchu ≥ 0,10 mm |
| G5 | pojemność z modelowanego nawoju w granicach ±10 % katalogu (średnia objętość wierszy) |
| G6 | każdy poziom LOD w budżecie trójkątów ze specu |
| G7 | istnieją grupy ruchome potrzebne do animacji (korbka, szpula / wirnik, przycisk lub spust) |

Wyniki: niżej.

## Wyniki (2026-12-09)

Buildy: `X:/Gra/equipment-factory-builds/family_b/` (części, `qa.json`, logi), GLB z LOD w `family_b/game/`, rendery w `family_b/renders/` (6 widoków PBR i 3 clay na model). Wybrane arkusze i przegląd są w `renders/closed_ice/`.

### Generatory tej sesji: 17 z 17 przechodzi wszystkie bramki

| Model | Generator | Size mm (X × Y × Z) | Parts | Triangles L0 / L1 / L2 | Capacity model / catalogue | Min clearance in motion | QA |
|---|---|---|---|---|---|---|---|
| reel_r050_ostoja_puszka_100 | reel_spincast | 92.0 × 74.2 × 74.0 | 9 | 141419 / 30651 / 11865 | 100 % | 0.4 | PASS |
| reel_r050_ostoja_puszka_120 | reel_spincast | 94.9 × 77.3 × 76.9 | 9 | 93057 / 30939 / 12183 | 100 % | 0.395 | PASS |
| reel_r050_ostoja_puszka_80 | reel_spincast | 76.3 × 69.2 × 58.3 | 9 | 118627 / 26553 / 9611 | 100 % | 0.399 | PASS |
| reel_r077_ostoja_baczek_202 | reel_spincast | 86.5 × 74.3 × 69.8 | 9 | 129563 / 28269 / 10899 | 100 % | 0.4 | PASS |
| reel_r077_ostoja_baczek_404 | reel_spincast | 93.8 × 77.0 × 76.9 | 9 | 89369 / 32517 / 12867 | 100 % | 0.4 | PASS |
| reel_r077_ostoja_baczek_606 | reel_spincast | 95.8 × 81.7 × 79.4 | 9 | 94595 / 32135 / 12711 | 100 % | 0.4 | PASS |
| reel_r077_ostoja_baczek_808 | reel_spincast | 103.7 × 86.5 × 89.3 | 9 | 100659 / 39453 / 13965 | 100 % | 0.4 | PASS |
| reel_r078_borealis_baczek_33 | reel_spincast | 89.9 × 75.6 × 72.0 | 9 | 141361 / 32023 / 11653 | 100 % | 0.397 | PASS |
| reel_r078_borealis_baczek_33_max | reel_spincast | 96.2 × 80.7 × 78.6 | 9 | 99967 / 35161 / 12651 | 100 % | 0.4 | PASS |
| reel_r079_kaminari_pocisk_30 | reel_spincast | 93.0 × 80.3 × 75.0 | 9 | 128337 / 30033 / 11227 | 100 % | 0.4 | PASS |
| reel_r080_ostoja_spust_10 | reel_spincast | 71.5 × 75.0 × 62.4 | 9 | 111921 / 24213 / 9563 | 100 % | 0.351 | PASS |
| reel_r085_kaminari_przerebel_carbon | reel_ice_inline | 55.0 × 85.0 × 75.6 | 6 | 95815 / 25971 / 8929 | 100 % | 0.352 | PASS |
| reel_r085_kaminari_przerebel_ghost | reel_ice_inline | 55.0 × 85.0 × 75.6 | 6 | 95815 / 25971 / 8929 | 100 % | 0.352 | PASS |
| reel_r086_ironwood_przerebel_27 | reel_ice_inline | 55.0 × 62.6 × 79.2 | 5 | 104857 / 27777 / 9529 | 100 % | 0.399 | PASS |
| reel_r091_ostoja_bebenek_r10b | reel_ice_jigger | 45.7 × 74.0 × 84.2 | 4 | 69997 / 17001 / 7625 | - | 0.555 | PASS |
| reel_r098_ostoja_kapsel_10 | reel_spincast | 92.7 × 74.5 × 75.8 | 9 | 140395 / 31139 / 12025 | 100 % | 0.4 | PASS |
| reel_r098_ostoja_kapsel_6 | reel_spincast | 87.5 × 71.8 × 70.7 | 9 | 133363 / 30687 / 11579 | 100 % | 0.4 | PASS |

17 of 17 pass every gate.

Pojemność wychodzi 100 %, bo rdzeń szpuli jest liczony z katalogu. G5 sprawdza tu tylko, czy modelowany nawój (rdzeń, szerokość, kołnierze) daje ten sam metraż, a nie zgodność z prawdziwym kołowrotkiem.

### R097 Borealis Szron S5 / S8 / S15 (mini-spinning, generator pierwszej sesji): FAIL G3 na zacommitowanym generatorze

- Na `reel_spin_family.py` z commitu ae69efc ramię korbki przechodzi przez wirnik przy obrocie korbki (Crank–Rotor 160 / 239 / 318 mm³). Ten generator ustawia szpulę z katalogu, a resztę skaluje, więc wirnik jest szerszy względem korpusu niż w 3000.
- Pierwsza sesja ma w kopii roboczej (jeszcze bez commitu) poprawkę „crank stepped out”: ramię jest odsunięte poza zasięg wirnika. Pełne QA próbne tych samych specyfikacji na jej kopii roboczej (`family_b_check/`, ~50 min na model) daje:
  - obrót korbki czysty: 0 kolizji, luz 0,44–0,55 mm;
  - w spoczynku drut kabłąka nachodzi na wirnik: BailWire–Rotor 0,15 / 0,22 / 0,29 mm³ (G2); w pełnowymiarowym r001_4000 pierwszej sesji tej pary nie ma;
  - przy obrocie wirnika luz Body–Rotor wynosi 0,005–0,01 mm (G4, próg 0,10).
- Oba problemy siedzą w geometrii `reel_spin_family.py`. Wysłałem je pierwszej sesji, plików nie zmieniam. Po jej poprawce wystarczy przebudować R097: `bash tools/equipment_factory/cad/closed_run.sh X:/Gra/equipment-factory-builds/family_b reel_r097_borealis_szron_s5 reel_r097_borealis_szron_s8 reel_r097_borealis_szron_s15`.
- Poprawka w moim `closed_qa.py`: otwarcie kabłąka sprawdzam teraz do ogranicznika generatora (`BailOpenDeg`, 116°), jak `family_qa.py`, a nie do 130° ze specu bazowego. Przy 130° wychodziła dodatkowo kolizja BailWire–Rotor, której przy 116° być nie powinno; po przebudowie trzeba to potwierdzić.
- Rendery R097 pokazują pozycję spoczynkową z zacommitowanego generatora.

### Czego nie ma, uczciwie

- Podlodowe inline R085/R086 mają wymiary i całą konstrukcję z mojego projektu (W). Nie było wolnych zdjęć, więc nie dało się ich porównać z oryginałem.
- Spincast: szpula nie oscyluje (ruch w GLB to tylko obrót głowicy z bolcami i poślizg szpuli przy hamulcu). Żyłka pod pokrywą nie jest modelowana.
- Underspin R080 renderuje się stopką w dół, jak wszystkie modele w etapie 1. W wędce wisi pod nią.
- Rendery pokazują modele bez sprawdzenia w grze (Unity). GLB z LOD są gotowe, ale nie importowałem ich do `unity/`.


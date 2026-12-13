# Changelog fabryki

## Przynęty fabryki w grze, przynęty 0.8.1 (2026-12-13, gałąź `claude/factory-lures`)

- **Przynęty w sklepie:** 149 przynęt na modelach fabryki (46 rozmiarów: hero i LOD1–3 w kolorystyce danej pozycji).
  - `BaitData.Model` / `Colourway`, `tools/unity/factory_lures.py`, nowy `Game/FactoryLure.cs`.
  - Muchy zostają bez modelu.
- **W wodzie:** model wisi na żyłce przy spinningu. Paletki obrotówek się kręcą, wahadłówki i woblery kołyszą się zależnie od prędkości ściągania (`Fishing.ShowLure`).
- **Sklep i ekwipunek:** podgląd 3D i miniatury każdej pozycji (`render_factory_thumbnails.py --lures`).
- **Pamięć:** nieużywane modele przynęt są zwalniane jak wędki i kołowrotki.
- **Przeliczenie 0.8:** 69 z 69 geometrii przeliczonych przez kolejkę.
- **Cztery przypadki LOD:** szorstkość metalu na LOD3, poprawione warianty `_far`, opcjonalne rozmycie normalnych blach (domyślnie wyłączone) nie wystarczyły. Zamknięte mapą poziomów `lod_map`: każdy próg pokazuje ostatni poziom w tolerancji, w razie potrzeby hero. Teraz wszystkie cztery mieszczą się w tolerancji (VISUAL_QA v0.8.1).
- **Poprawka z 0.22.1 (Codex):** pasek podpowiedzi ekwipunku nie pokazuje już nazwy przedmiotu oglądanego w sklepie.
- Testy smoke: `lures` sprawdza każdą przynętę, `gearcast` robi zbliżenie przynęty po rzucie.
- Szczegóły: UNITY_INTEGRATION, „Przynęty fabryki w sklepie i w wodzie”.

## Sklep na sprzęcie fabryki (2026-12-13, gałąź `claude/factory-shop`)

- **Wędki:** 198 wędek z `rod_catalog` w sklepie.
  - 81 dotychczasowych id zmienia tylko model, ich liczby zostają.
  - 117 jest nowych, z `game_rod_data` katalogu.
- **Kołowrotki:** 32 kołowrotki o stałej szpuli (`fr_*`, nóżka 1.3) zastępują 87 pozycji na modelach Meshy.
  - Posiadane i założone stare kołowrotki przechodzą przy wczytaniu zapisu na najbliższe z fabryki (`RetiredGear`, `Profile.MigrateRetired`).
  - Zestaw startowy: Ostoja Jesion 500.
- **Pozycja w dłoni:** gra pokazuje model fabryki tej pozycji, nie stałą parę wędkarza. Para zostaje dla starych przedmiotów Meshy i jako zapas, gdy brak plików.
- **Pamięć:** `ModelLibrary.Sweep` zwalnia nieużywane modele fabryki.
- **Miniatury:** dołożone do atlasu sklepu (`render_factory_thumbnails.py`, `add_factory_thumbnails.py`).
- **Testy smoke:** `gear` sprawdza każdą pozycję, `gearcast` robi trzy zestawy z zakupem i rzutem.
- Szczegóły: UNITY_INTEGRATION, „Sklep: cała fabryka w grze”.

## Rodziny kołowrotków z katalogu, partia 3 (2026-12-10, gałąź `claude/reel-references-834a13`)

- **12 nowych rozmiarów**, wszystkie przechodzą automatyczne progi (12 z 12):
  - spinning R009 C2000S, R081 1000 i 8000;
  - feeder R058 2508QD, R072 55F;
  - big pit R024 Spod, R053 45 SCW, R074 60;
  - wolny bieg R094 ABF-500 i ABF-8000, R015 12000, R051 LT2500.
- **Pierwsza partia z punktami chwytu.** `family_game.py` dopisał je do każdego GLB; wszystkie 12 przechodzą bramkę 0,5 mm (najwięcej 0,0001 mm). `family_batch_report.py` sprawdza je razem z resztą progów.
- `cad/reel_grip.py`: komentarz przy `GRIP_NODES`, że `cad/closed_grip.py` sesji reel-build-2 dopisuje do tej listy swoje nazwy i woła `compute`. Zmianę nazw albo sygnatury trzeba im zgłosić.
- Kod generatorów bez zmian; partia przeszła bez powtórek kroków.
- Zestawienie: `family/renders/partia_3/report.md`, arkusze serii `series_*.jpg`. Liczby: PERFORMANCE_REPORT, luzy i słabe punkty: VISUAL_QA (partia 3).

## Punkty chwytu kołowrotków dla wędkarza (2026-12-10, gałąź `claude/reel-references-834a13`)

- **Nowe narzędzie `cad/reel_grip.py`.** Mierzy na bryłach B-rep, gdzie wędkarz chwyta kołowrotek, i zapisuje to w json gry.
  - Punkty: HandlePivot z HandleAxis, KnobPivot z KnobAxis, KnobGrip, przy drugiej gałce KnobPivot2, KnobAxis2 i KnobGrip2. W baitcasterze dochodzi ThumbRest na belce kciuka, w centerpinie RimGripPoint na obrzeżu szpuli i rączki szpuli jako gałki.
  - Pole `grip` w json: kategoria, liczba gałek, średnica, grubość i długość gałki, ramię korbki.
  - W GLB te same nazwy jako puste węzły pod grupami, z którymi się ruszają.
- **QA z bramką 0,5 mm.**
  - Punkty-osie leżą na osi obrotu niesionej przez B-rep.
  - Punkty styku leżą na powierzchni części, po właściwej stronie.
  - Węzły GLB zgadzają się z json.
  - Sprawdzane też niezależnie: przekrój gałki jest wyśrodkowany na osi, a pivot leży w materiale.
- **Wynik: 28 z 28 kołowrotków przechodzi**, najwięcej 0,142 mm. Zestawienie: `family/renders/grip/report.md`, podgląd rzutów: `grip_points.png`.
- **Automatyzacja.** `family_game.py` dopisuje punkty po każdym GLB, więc dostaje je partia 3 i każda następna. `family_batch_report.py` odrzuca model bez punktów chwytu.
- Opis punktów: REEL_FAMILIES_SPEC, „Punkty chwytu wędkarza”.

## Rodziny kołowrotków z katalogu, partia 2 i naprawa kontroli (2026-12-10, gałąź `claude/reel-references-834a13`)

- **Błąd w `family_qa.py`, który unieważnił wyniki ruchu z etapu 1.** W pętli par ruchu zamiana `x, y = y, x` nadpisywała zmienną pętli. Po pierwszej zamianie reszta par danej części nie była już porównywana: na przykład rotor nigdy nie był sprawdzany z korpusem.
  - Zapis „0 kolizji w ruchu” z etapu 1 był więc niepełny.
  - Po naprawie stary R001 4000 dał 16 kolizji rotor–korpus (0,39 mm³).
  - Wszystkie modele etapu 1 przeszły kontrolę od nowa (VISUAL_QA, korekta etapu 1).
- **Gęsty pomiar luzu** (`family_qa.py`). Próbki co 0,8 mm dawały luz z dokładnością do ~0,5 mm, a boolean nie widzi szczeliny. Dlatego otarcie 0,005 mm przeszło obie kontrole.
  - Teraz obie części są teselowane z cięciwą 0,02 mm, a trójkąty w miejscu spotkania dzielone do krawędzi 0,25 mm.
  - Luz to odległość próbki od płaszczyzny stycznej w najbliższej próbce drugiej części. Nie spada niżej niż odległość punktów minus 0,13 mm, więc przy krawędzi zaniża wynik najwyżej o 0,13 mm.
  - Pomiar obejmuje spoczynek oraz najbliższą pozę każdej pary w każdym ruchu.
- **Poprawka wyboru miejsca spotkania.** Pierwsza wersja brała trójkąty, których wierzchołki leżą we wspólnym pudełku części. Duże trójkąty płaskiej ściany ramy nie mają tam wierzchołków, więc prowadnik nawijania multiplikatora wychodził „bez luzu” (pusta wartość).
  - Teraz liczą się trójkąty, które mogą mieć punkt do 1 mm od drugiej części.
  - Przy okazji pomiar obrotu szpuli multiplikatora skrócił się z 1406 do 370 s.
- **Próg w partii** (`family_batch_report.py`): luz między różnymi grupami ruchomymi ≥ 0,1 mm, ten sam co w sesji reel-build-2.
- **Wady znalezione nowym pomiarem, poprawione we własnych plikach rodzin** (moduły V0.4.1 bez zmian):
  - **nasada ramion rotora** (wada V0.4.1). Loft nasady wybrzusza się za tylną płytę do y ≈ 1,2 i raz na obrót mija górną krawędź czoła korpusu o 0,005 mm; boolean pokazuje 0,4 mm³.
    - Przesunięcie tylnej płyty do przodu (`back_y` 2,0) psuło fuzję ramienia w R014.
    - Przesunięcie czoła korpusu do tyłu psuło fuzję korpusu ze stopką.
    - Dlatego `c_rotor` obcina sam nadmiar: pierścień 0,05 mm za tylną płytą, poza nią. Cięcie jest sprawdzane na siatce, bo objętość OCC tych loftów różni się od siatki o ~4 %.
    - Luz rotor–korpus wynosi teraz 0,35–0,39 mm.
  - **dźwignia wolnego biegu**:
    - pierwszy przekrój łopatki przecinał otwór piasty 0,007 mm bazy od sworznia;
    - otwór z toczenia dawał sworzniowi tylko 0,05 mm bazy;
    - loft łopatki wybrzuszał się między uszami poza szerokość piasty (0,116 mm od ucha w R018 2500 według BRepExtrema).
    - Teraz otwór jest wycinany ponownie po połączeniu z łopatką, z luzem 0,25 mm w rzeczywistej skali, a łopatka między uszami jest przycięta do ścian piasty.
    - Przy 0,15 mm gęsty pomiar dawał na krawędzi otworu 0,02 mm, bo normalna próbki należała do sąsiedniej ściany i działało dolne ograniczenie.
  - **koniec drutu kabłąka** przy dużych pałąkach (R022, R054). Loft ostatniego, ciasnego łuku wychodził poza wewnętrzną ścianę uchwytu w stronę tulei zawiasu ramienia rotora: 0,04 i 0,08 mm.
    - Teraz drut jest przycinany równo ze ścianą uchwytu, tylko w ostatnim łuku.
    - Cięcie jest sprawdzane: jedna poprawna bryła, ≤ 1 mm³ bazy, środek wyciętej części ≤ 4 mm od końca drutu.
    - W modelach, które już przechodziły, cięcie niczego nie zmienia (R028: 0,001 mm³; przebudowany).
  - **centerpin R083**: tylna ściana nakrętki osi stała 0,1 mm przed piastą bębna (gęsty pomiar 0,089). Jest teraz 0,25 mm (`reel_centerpin.py`).
- **Zapis części sprawdzany** (`build_family.py`). Dwa pliki `.brep` z partii próbnej miały wstawiony bajt NUL i OCC ich nie czytał. Zapis jest teraz czytany z powrotem i w razie błędu ponawiany do 3 razy.
- **Partie** (`family_batch.sh`):
  - budowa oraz GLB z kontrolą to osobne zadania w kolejce. Kolejka uznaje slot starszy niż 50 minut za porzucony, a budowa z kontrolą w jednym zadaniu trwała 45–60 minut, więc chodziło więcej niż 3 zadania naraz;
  - krok, który padł, jest powtarzany raz, a log nieudanej próby zostaje jako `*.fail1.log`;
  - przy przebudowie usuwane są stare pliki części.
- **Losowe awarie**:
  - segfault OCC przy budowie lub kontroli (R014, R070, R006);
  - cichy zgon eksportu GLB (R057, pusty log);
  - pusta bryła po odejmowaniu w `reel_front` (sesja reel-build-2).
  - Każda z nich przy powtórce przeszła bez zmian. Działo się to i przy trzech, i przy czterech zadaniach naraz.
  - Hipoteza, niesprawdzona: niestabilność pod obciążeniem (pamięć?) albo nadmiar zadań poza kolejką. Zgłoszona użytkownikowi.

## Rodziny kołowrotków z katalogu, etap 1 (2026-12-09, gałąź `claude/reel-references-834a13`)
- Sześć wzorców z [katalogu 100 kołowrotków](../katalog_modeli/kolowrotki_100.md), każdy w 1–2 rozmiarach katalogowych (10 modeli). Specyfikacje: `specs/reel_r0*.json` (P/D/S/W przy każdym wymiarze, źródło i data). Opis w [REEL_FAMILIES_SPEC.md](REEL_FAMILIES_SPEC.md).
  - przedni hamulec: R001 C2500S i 4000;
  - wolny bieg: R018 2500 i 4000;
  - big pit: R054 5000C;
  - multiplikator niskoprofilowy: R034 200;
  - okrągły: R031 200 i 100;
  - centerpin: R083 1002 i 463.
- Moduły V0.4.1 i wspólne (`reel_front.py`, `shapes.py`, `build_cad.py`, `clay.py`, `game_reel.py`, `efactory/*`) **bez zmian**. Nowe pliki obok nich:
  - `cad/reel_spin_family.py`: spinning, wolny bieg i big pit na generatorze V0.4.1 (nadpisania w jednostkach bazy, potem skala z rzeczywistej średnicy szpuli; tylne pokrętło i dźwignia wolnego biegu na uchu korpusu);
  - `cad/reel_bc_lowprofile.py`, `cad/reel_bc_round.py`, `cad/reel_centerpin.py`: nowe architektury (oś szpuli X, rama/płyty, pokrywy, prowadnik poziomujący, belka kciuka, gwiazda hamulca, podwójna korbka; centerpin: płyta tylna, bęben z portami, rączki, zapadka);
  - `cad/reel_common.py`: pomocnicze funkcje nowych rodzin;
  - `cad/build_family.py`: budowa ze specu do `.brep` + `.glb` + `parts.json` (wykończenie każdej części, nawój, pojemność dla grubości z `line_check_mm`);
  - `cad/family_game.py`: GLB do gry, grupy ruchome z punktów obrotu, L0/L1/L2 z B-rep, budżety ze specu (gdy L0 przekracza budżet, tolerancja rośnie i jest to zapisane w json);
  - `cad/family_qa.py`: kolizje na dokładnym B-rep, w spoczynku i w ruchu;
  - `cad/family_render.py`, `family_run.sh`, `render_family_stage1.sh`: rendery przez kolejkę;
  - `cad/quick_preview.py`: roboczy podgląd bez Blendera.
- Pojemność z geometrii zgadza się z danymi producenta tam, gdzie były podstawą rdzenia:
  - 150 m × 0,16 (C2500S);
  - 180 m × 0,30 (4000);
  - 160 m × 0,25 i 180 m × 0,30 (wolny bieg);
  - 300 m × 0,35 (big pit);
  - 243,8 m × 0,25 przy 251 m podanych (centerpin 1002);
  - 366,9 m × 0,55 (463).
- Poprawki w trakcie:
  - kanał bębna centerpina dotykał nadlewu osi na płycie (101 mm³; nadlew jest teraz 0,35 mm, nie 2,6 mm);
  - obrys multiplikatora niskoprofilowego był za wysoki (rama jak u okrągłego);
  - rączki multiplikatorów w spoczynku ustawione na 25–30° (były 70°: gałka nad pokrywą);
  - multiplikatory po kontroli kolizji: ramię korbki jako płaska płytka (było obrócone), tuleja gałki odsunięta od ramienia, wkręty pokrywy w obrębie pokrywy, otwór pod wkręt pokrętła rzutu, końce belki kciuka przycięte prosto 0,4 mm od płyt (wchodziły w ramę na 11–13 mm³), słupek prowadnika podniesiony o 0,6 mm;
  - **skala spinningów** (`build_family.py`): `Shape.scale` z build123d nie skaluje `Location`, więc rolka, klips żyłki i gałka zostawały w miejscu bazy 3000 (2–5 mm obok punktów obrotu; w 4000 rolka wchodziła w fartuch szpuli, w big picie gałka w szpulę). Teraz `scale_about_origin`; spinningi przebudowane.
- `cad/family_qa.py` przepisany dwa razy:
  - kolizje dalej dokładnie na B-rep, ale boolean liczy się tylko dla par, które według próbek powierzchni mogą się stykać. Trójkąty dzielone do krawędzi ≤ 0,8 mm, każda próbka z normalną. Reguły w VISUAL_QA;
  - luzy z próbek; dokładna odległość B-rep tylko dla najbliższej pary każdego ruchu;
  - nowe ruchy: otwieranie kabłąka przy obu końcach skoku i rotor przy obu końcach skoku.
  Czas spinningu spadł z ponad 2 h (pierwsza wersja nie skończyła) do ~17 min przy obciążonym komputerze. Na starym 4000 dał te same kolizje korbki co wersja wolna: 19, najgorsza 559,24 mm³.
- **Spinningi, poprawki we własnym pliku rodziny** (`reel_spin_family.py`; moduł V0.4.1 bez zmian):
  - **korbka** (wada 6 poniżej): ramię odchodzi od piasty skośnie na zewnątrz, najwyżej 35°. Omija obrotowy obrys rotora i zamkniętego kabłąka (mierzony z ich brył) o 1,8 mm w jednostkach bazy. Nakrętka piasty dłuższa o 3–3,7 mm. Po przebudowie 0 kolizji przy obrocie korbki we wszystkich pięciu;
  - **kabłąk** (wada 8): otwarcie kończy się tam, gdzie ramię kabłąka dochodzi do rotora (ogranicznik), 2° wcześniej. Pałąk drutu jest poszerzany i pochylany do przodu o najmniejszą zmianę (dA² + dpochylenia²), aż przy otwieraniu mija szpulę, klips i pokrętło hamulca o 0,8 mm na pięciu pozycjach skoku. Wynik jest w `parts.json` → `BailOpenDeg`, a `family_qa` otwiera kabłąk do tego kąta.
    - Drut wchodzi w uchwyt nad uchwytem, a nie nad tuleją zawiasu ramienia rotora. W V0.4.1 punkt (−(x0 − 0,2), py + 5, 6) leży nad tuleją: przy pałąku 29 mm drut mija ją o 0,03 mm, a szerszy pałąk wciągał ostatni łuk splajnu w tuleję (0,2–2,5 mm³).
    - Dopasowanie pilnuje też prawdziwej odległości drutu od rotora przy każdym kącie otwarcia (≥ 0,2 mm w jednostkach bazy).
  - **dźwignia wolnego biegu**: piasta (promień 3) wchodziła 1–2 mm w spód ogona korpusu (26–35 mm³ przy każdym kącie: ogon się zwęża, więc obok osi korpus schodzi niżej niż na osi). Oś dźwigni leży teraz 3,45 mm pod najniższym punktem korpusu na szerokości piasty. Łopatka ma szerokość piasty, dopóki nie wyjdzie z uszu (dotykała ich ścianek przy przerzucie).
- Do zmiany w generatorze V0.4 (opis, nie zmiana; decyzja należy do sesji katalogu):
  1. Komora hamulca i czoło szpuli mają stałe promienie (14,6 i 18,4 mm), więc rdzeń szpuli nie zejdzie poniżej ok. 16,4 mm w jednostkach bazy. Szpula do cienkiej żyłki o dużej pojemności (głęboka) się nie zbuduje. Lepiej dać te promienie jako ułamek `lip_radius`.
  2. Korpus skaluje się razem ze szpulą. Big pit i szpule shallow potrzebują osobnej skali korpusu (`housing.scale`) i osobnej skali rotora.
  3. `clay.py` ma bibliotekę PBR wpisaną na sztywno po nazwach części (kolory Kaminari) i uruchamia `main()` przy imporcie, więc nie da się go użyć dla palety ze specu. Stąd osobny `family_render.py`.
  4. `game_reel.py` ma grupy wpisane na sztywno dla spinningu. `family_game.py` wyprowadza je z punktów obrotu; to samo przydałoby się w `game_reel.py`.
  5. Brak wariantu z tylnym hamulcem (SPIN_RD, FREESPOOL_RD w katalogu).
  6. **Ramię korbki przechodzi przez ramiona rotora.** Gdy korbka jest skierowana do przodu (obrót 240–300° od spoczynku), ramię wchodzi w rotor: w samym benchmarku V0.4.1 to 413 mm³ przy 270°. Rotor robi 5,2 obrotu na obrót korbki, więc przy każdym obrocie jego ramię mija to miejsce. `interference.py` sprawdzał obrót korbki tylko względem korpusu. Ramię idzie 20–33 mm od osi, a rotor z zamkniętym kabłąkiem zakreśla promień 34,9 mm (sam rotor 31,3). Rodziny mają poprawkę we własnym pliku (wyżej); w V0.4.1 zostaje.
  7. **Zakres skoku szpuli.** Spoczynek generatora to szpula z tyłu (rolka 1,5 mm za przednią wargą), więc szpula jedzie 0…+skok. Tymczasem `interference.py` sprawdza ±skok/2, a docstring `spool_stations` mówi „at mid-stroke”. Przy ±skok/2 rolka wyszłaby przed przednią wargę, a pełnego skoku do przodu nikt nie sprawdzał. Szpula względem rotora przy pełnym +15 mm jest w benchmarku w porządku (rolka 1,1 mm od szpuli), ale kabłąk nie (punkt 8). W grze (V0.5) szpula chodzi ±7,5 mm wokół spoczynku: do ujednolicenia.
  8. **Kabłąk przy otwieraniu.**
     - Ramię kabłąka wchodzi w rotor od ok. 120° (5 mm³ przy 130°), a `interference.py` sprawdzał tylko drut i rolkę względem rotora.
     - Drut, otwierany przy szpuli wysuniętej do przodu, przechodzi przez przednią wargę i pokrętło hamulca: w 4000 do 144 mm³, od połowy skoku.
     - Powód: oś kabłąka leży 9,6 mm za rolką, a pokrętło hamulca wystaje ok. 15 mm przed wargę. Pokrętło przy pełnym skoku jest więc ~45 mm od osi kabłąka, a drut zakreśla promień 37,8 mm.
     - Rodziny poprawiają to we własnym pliku (szerszy i pochylony pałąk, ogranicznik). W big picie (skok 45 mm) pałąk wychodzi jednak bardzo duży.
     - W generatorze lepiej przesunąć oś kabłąka do przodu, bliżej rolki, i obniżyć pokrętło hamulca. Wtedy pałąk może zostać blisko szpuli.

## 0.5.0 (2026-12-09), kołowrotek w grze: LOD, skala 1:1, ruch
- `cad/build_cad.py` zapisuje obok każdego GLB bryłę `.brep` (OCC BRepTools).
- `cad/game_reel.py PARTS OUT.glb --spec SPEC`: grupy ruchome Body / Spool / Rotor / Bail / Crank (węzły w punktach obrotu, siatki względem nich), wykończenia złączone w obrębie grupy (gunmetal, rubber, graphite, copper, satin, steel), trzy LOD teselowane z B-rep (0,05/0,3; 0,2/0,6; 0,5/1,0; L2 bez części < 4,5 mm). Ramka GLB = ramka generatora w metrach (x y z), więc po imporcie glTFast Unity ma (−x, y, z). Wynik `assets/models/factory/reel_spin_3000.glb` (9,3 MB) + `.json`.
- Unity: `FactoryReel.cs` (Dress: materiały FS/Lit + LODGroup 0,35 / 0,05 / 0,003; Assemble: stopka na `ReelMount.FootDatum`, kabłąk pod rotorem, `SpoolMove` z nawojem, `LineExit`), gałąź w `Fishing.ApplyTackle` dla `factory/*`, `TacklePreview` ubiera model, pozycja sklepu `r_kaminari_raiden_3000.json`, smoke `FISHSIM_SMOKE_FACTORY_ITEM`.
- Bake AO pominięty (powód w PROJECT_STATE V0.5).

## 0.4.1 (2026-12-09), ogon i boki skrzyni
- **Zaakceptowane przez użytkownika** (geometria benchmarku).
- Spec `specs/reel_spin_3000_v041.json` (V0.4 dalej buduje się z `reel_spin_3000_v04.json`, tag `factory-reel-v0.4`).
- **Ogon**: grzbiet od y −27 schodzi do ogona ćwiartką elipsy (`housing.rear_top`: `from_y` −27, `drop` 9, `p` 2), a tył od podkładki dochodzi do dolnej krawędzi czoła ogona (`tail_height` 7). Czoło ogona leży 9–16 mm pod linią grzbietu, więc znika „dziób” z V0.4 (czoło 9 mm na wysokości grzbietu).
- **Boki**: wykładniki superelipsy niższe (`n_top` 3,2 → 2,7, `n_bot` 3,4 → 3,0: pełniejsze barki) i beczka w rzucie z góry (`side_bulge` 0,8 mm na środku, 0 na obu końcach). Łożysko po stronie korbki siedzi teraz na skórze (`boss_seat_x`), a piasta korbki idzie za nim: pierwszy przebieg kolizji złapał piastę 10 mm³ w łożysku przy każdym kącie korbki (łożysko wyszło 0,78 mm na zewnątrz, korbka została).
- Kolizje, smoke (korbka po lewej) i rendery: VISUAL_QA (V0.4.1).

## 0.4.0 (2026-12-09), skrzynia G2, korbka po lewej w grze
- V0.1–V0.3 zostają bez zmian (tag `factory-reel-v0.3`; skrzynia V0.3 nadal buduje się z `reel_spin_3000_v03.json`).
- Spec `specs/reel_spin_3000_v04.json`, generator `cad/reel_front.py` 0.4.0:
  - **Skrzynia jako jedna gładka powierzchnia**: loft przez przekroje z dwóch połówek superelipsy, złącza splajnów styczne (`closed_splines_g1`), zaokrąglenia przodu i ogona wbudowane w loft. Zebra: pasy ciągłe na całej skrzyni (w V0.3 płaskie pola i skoki na fazach). Szczegóły w REEL_GENERATOR_SPEC (V0.4).
  - Tył skrzyni skośny (ćwiartka superelipsy, wykładnik 1,3) z gładkim minimum wysokości ogona; pierwsza wersja z ćwiartką elipsy dawała pionową „ścianę”, a bez minimum loft składał się na ogonie i boolean osłony tylnej zwracał pusty kształt.
  - Kieszeń i płyta boczna idą za krzywizną skóry; wkręty prostopadle do skóry; dolny wkręt przesunięty (gniazdo ocierało o pokrywkę łożyska, bryła była nieważna).
  - Szyjka wygięta (S, `bow` −3) i grubsza, stopka krótsza i węższa (52 × 12 mm).
  - `occ_fillet` łapie wyjątek OCC już przy dodawaniu krawędzi („only 2 faces”).
- **Korbka po lewej w Unity**: `FactoryReelPreview` odbijał kołowrotek lustrzanie (skala (1, 1, −1) po obrocie), przez co korbka z lewej strony generatora (−X) lądowała w grze po prawej. Teraz skala (−1, 1, −1), czyli obrót o 180° wokół Y, bez lustra; punkt stopki idzie tą samą drogą. Smoke loguje stronę gałki względem kamery gracza.
- Kolizje V0.4: 1810 sprawdzeń, 0 kolizji, 0 styków (rotor–korpus 0,39 mm, korbka–korpus 0,60 mm).
- `cad/render_set_v04.sh`: clay V0.3 vs V0.4 z tych samych kamer, zebra obu wersji, glossy, PBR, makra korpusu z obu stron i stopki.

## 0.3.0 (2026-12-09), precyzyjna powierzchnia, kontrola kolizji, dopasowanie do zdjęcia, podgląd w grze
- V0.1 i V0.2 zostają bez zmian: tagi `factory-reel-v0.1` i `factory-reel-v0.2`, zamrożone części V0.2 w `X:\Gra\equipment-factory-builds\v02\parts_frozen`.
- Spec `specs/reel_spin_3000_v03.json` (KAMINARI RAIDEN 3000). Generator jest ten sam, `cad/reel_front.py`, rozbudowany:
  - **Korpus**: linie podziału, osobna płyta boczna (SidePlate) z 4 wkrętami w gniazdach, osłona tylna (RearProtector), kołnierz rotora toczony ze stopniem, szyjka z rozszerzeniem wbudowanym w loft.
  - **Rotor**: miska toczona z rowkami i płytą tylną z luzem 0,4 mm od korpusu. Ramiona o zmiennym przekroju wychodzą promieniowo z krawędzi miski i biegną osiowo do piasty zawiasu. Wgłębienie strukturalne na zewnętrznej ścianie ma rant 1,7 mm. Zaokrąglenia 3D u nasady ramion nie ma, bo OCC go nie liczy; zastępuje je rozszerzenie w samym lofcie.
  - **Szpula** z dokładnego przekroju 2D (lathe):
    - fartuch z dwoma toczonymi rowkami i 12 otworami;
    - wargi tylna i przednia (pełne zaokrąglenie);
    - goły metalowy rdzeń ze stożkiem 0,35;
    - komora hamulca, piasta i otwór;
    - klips żyłki w kieszeni.
    - Pojemność bez zmian: 404 m × 0,16 mm.
  - **Pokrętło hamulca**: radełko z dokładnego zarysu 2D (20 rowków; promienie 0,22 i 0,45 mm), wycięcie indeksu, fazy. Wybiegi rowków są ostre, „jak po frezie”: zaokrąglenie 402 krawędzi w OCC się nie udało.
  - **Kabłąk z osobnych części**: dźwignia, mostek z gniazdem łożyska, rolka z rowkiem V przechodzącym w płaski, drut z rury loftowanej po ścieżce (bryła ważna, w V0.2 była nieważna), uchwyt i wkręty.
    - Drut pochyla się do przodu (lean 14 mm), więc przy otwieraniu omija pokrętło.
    - Otwiera się o −130° wokół osi X. Kierunek obrotu zapisuje `_points.BailOpenSign`.
  - **Korbka**: ramię profilowane z przegubem składania, gałka-łopatka (T) lofowana z superelips.
- Poprawki po kontroli kolizji:
  - płyta rotora odsunięta od korpusu;
  - miska skrócona do 13 mm, żeby szpula w skrajnym tylnym położeniu nie wchodziła w miskę;
  - fartuch skrócony do 8,5 mm;
  - ścieżka ramienia dostała dodatkowe stacje, bo spline wyginał się do środka i ocierał o szpulę;
  - rolka przesunięta 9,6 mm przed zawias (gniazdo wchodziło w piastę ramienia) i 5,0 mm na zewnątrz od wargi, gniazdo r 3,6 (przy kabłąku otwartym na 90–130° i szpuli z przodu mostek wchodził w szpulę);
  - wynik końcowy: 1810 sprawdzeń, 0 kolizji (na starcie 101).
- Nowe narzędzia w `cad/`:
  - `interference.py`: kolizje na dokładnym B-rep w ruchu (oscylacja szpuli, obrót rotora, otwieranie kabłąka, obrót korbki);
  - `section_drawing.py`: zwymiarowany przekrój szpuli z przestrzenią nawoju i pojemnością;
  - `silhouette_fit.py`: dopasowanie kamery i pozy do zdjęcia, IoU, Chamfer, Hausdorff 95 %;
  - `render_set_v03.sh`: pełny zestaw renderów przez kolejkę.
- `shapes.py`: `path_frames` i `tube_loft` (rura bez obrotów ramki). `one_solid` ostrzega przy rozłącznym wyniku booleana. Dzięki temu wykryto zgubiony mostek rolki.
- `build_cad.py` przy pełnym buildzie tworzy też nawój (Line_025..100), więc parts.json zawsze go zawiera. Wcześniej rendery wypełnienia pokazywały gołą szpulę.
- Rendery (`clay.py`):
  - tryby `--look glossy` (pasy świateł), `--look zebra` i `--look pbr`;
  - `--frame`, czyli wspólne kadrowanie V0.2/V0.3;
  - materiał nawiniętej żyłki `efactory/mat.wound_line` (mono, plecionka, fluoro; zwoje krzyżowe o skoku równym średnicy żyłki, anizotropia wzdłuż zwoju).
  - Naprawiony błąd: trzeci argument MULTIPLY_ADD trafiał w `location` węzła i każdy render PBR z żyłką kończył się wyjątkiem.
- Unity:
  - `FactoryReelPreview.cs` (zmienna `FISHSIM_FACTORY_REEL`);
  - `LineWindingMesh.SetLine/SetMetres` i poprawiona oś;
  - tryb 10 shadera rozróżnia fluorocarbon;
  - `Fishing.SpoolMaterial` przekazuje rodzaj żyłki;
  - smoke robi ujęcia `factory_eye_*` z oka wędkarza.
## Wędki 0.5.2 (2026-12-10), chwyt dla wędkarza

Prośba z sesji orkiestratora: angler-anim i angler-game potrzebują chwytu do dopasowania dłoni.
- **`cad/rod_grip.py`**. Dla każdej wędki z katalogu liczy `GripPoint` i `RearGripPoint` oraz opis `grip`: `style` z kategorii (spinning, carp_duplex, carp, feeder, match, bolo, surf…), średnice, `trigger`, `seat_type`, `two_handed`.
  - Wynik zapisuje w `<id>.json` i jako puste węzły w GLB hero i LOD1–3. Zmienia tylko część JSON pliku, bez przebudowy siatek.
  - Wynik kontroli trafia do `grip_qa.json`.
- **GripPoint** przeszedł z (0, 30, 0) na (0, 100, 0): środek prawej dłoni na osi przy nóżce kołowrotka, nóżka między palcem środkowym a serdecznym (P).
- **RearGripPoint**: lewa dłoń przy końcu najdalszego chwytu, pół dłoni (44 mm) i 4 mm od jego początku. Gdy chwyt jest krótszy od dłoni, punkt leży na jego środku.
- `rod_spin.build` i `rod_build.write_game` liczą to samo przy pełnej przebudowie (słownik w `extras.grip`).
- QA: 198 wędek, 792 GLB, 0 błędów.
  - 13 wędek carp_abbrev ma w siatce hero tylny chwyt bez wybrzuszenia z projektu (błąd teselacji OCC), więc JSON podaje dla nich średnicę z siatki.
  - Chwyty w LOD1 są ośmiokątne (do 3,4 mm cieńsze), co jest odnotowane jako ostrzeżenie.
  - Szczegóły w VISUAL_QA.

## Wędki 0.5.1 (2026-12-10), gatunki korka
- `rod_textures.py`: cztery nowe rodzaje korka. `cork_flor` (premium: mało, drobne przetchlinki, jaśniejszy i równiejszy), `cork_agglo` (aglomerat: granulki ~1 mm ze spoinami), `cork_burl` (burl: ciemne i jasne kawałki ~1,1 mm z ciemnym rysunkiem, w pierścieniach 12,7 mm), `cork_rubber` (gumokorek: granulki korka w szarej gumie). Granulki to ważony diagram Woronoja oglądany przez okresowe zniekształcenie, więc mają zaokrąglone, nierówne obrysy. Stare rodzaje mają te same bajty (stała kolejność ziaren `SEED_ORDER`).
- `rod_catalog.py`: `look.cork` z gatunkiem dla każdej rękojeści (tył / środek / przód) według klasy blanku (`CORK_GRADE`) oraz akcent z tyłu: gumokorek w karpiówkach z korkiem, burl w pstrągówkach (`CORK_REAR`). Specyfikacje różnią się tylko tym polem.
- `rod_uv.py`: siatka korka (wszystkie rękojeści w jednym prymitywie) jest dzielona po trójkątach według najbliższego zakresu rękojeści i dostaje materiały `cork`, `cork_flor`, `cork_agglo`, `cork_burl`, `cork_rubber` (drugi gatunek jako węzeł potomny `Handle_cork_<gatunek>`).
- 82 wędki z korkiem przeteksturowane, QA materiałów: 792 GLB, 0 błędów.

## Wędki 0.5.0 (2026-12-10), materiały: UV, tekstury kafelkowe, poprawka LOD2
- `cad/rod_textures.py`: 15 rodzajów tekstur PBR (kolor sRGB, ORM, normal OpenGL) malowanych z szumu w numpy, kafelki bez szwu (szum filtrowany na torusie, odległości okresowe), wysokości w mm i prawdziwe nachylenie w normal mapie. Korek (6 klejonych pierścieni po 12,7 mm, każdy pod własnym kątem, przetchlinki, kit korkowy, spoiny), EVA (pory 0,05–0,18 mm, komórki pianki), koszulka X, guma, uchwyt grafitowy, aluminium toczone, ramy przelotek, nić omotki pod żywicą i 7 wykończeń blanku (połysk, mat, metalik, karbon nieszlifowany, jesion, szkło, splot 3K).
- `cad/rod_uv.py`: UV owinięte wokół osi blanku w prawdziwych mm (całkowita liczba kafli dookoła części, losowe przesunięcie na część), rzut płaski na denkach, biegunowy (koncentryczne ślady toczenia) dla aluminium, rzut na (r, y) dla ścianek omotki nad stopką, rzut pudełkowy dla ram przelotek. Tangenty glTF. `retexture` przerabia gotowy GLB bez przebudowy OCC.
- `rod_glb.write_assembly`: TEXCOORD_0, TANGENT, tekstury jako wspólne pliki obok (URI względne, nie osadzone). `rod_build.py --textures DIR`, `rod_catalog_build.py` bierze `OUT/textures` sam.
- `cad/rod_material_qa.py`: kontrola wszystkich GLB (pliki tekstur, liczności i skończoność UV/tangentów, tangenty jednostkowe i prostopadłe do normalnej, rozciągnięcie tekseli z wykrywaniem złych szwów).
- `cad/rod_material_sheet.py` + `rod_material_contact.py`: zbliżenia materiałów z GLB gry w studiu Cycles (rękojeść, korek/EVA, makro, stopka, uchwyt, przelotka, omotka, blank, szczyt) i arkusze.
- LOD2: przy pomijaniu części szczytówka idzie na sam koniec kolejki (`fit_budgets`). W V0.4.1 23 wędki traciły na LOD2 ramę szczytówki; po przebudowie mają ją, a zamiast niej odpadły 34 ramy przelotek pośrednich.

## Wędki 0.4.1 (2026-12-09), budżety trójkątów
- `rod_build.fit_budgets`: poziom ponad budżetem zgrubia tylko tor przelotek, tym mocniej, im dalej od uchwytu. Pierścienie i ramy zgrubiają z siłą 0,3. Gdy to nie wystarcza, pomija części od najdalszej przelotki. Siatki są wspólne z budową (`level_mesh`, pamięć podręczna). Zapis w `<id>.json` jako `budget_fit`.
- Przebudowane 122 wędki ponad budżetem. Teraz 0 wędek ponad budżetem na którymkolwiek poziomie. Na LOD2 w 23 wędkach pominięte są ramy szczytówki lub najdalszych przelotek.
- `rod_catalog_build.sh`: STREAMS (równoległe zadania kolejki), IDS_FILE, FORCE. `rod_catalog_stats.py`: trójkąty z `<id>.json`, wiersz zgodności z budżetami.
- `rod_guide_compare.py`: zbliżenia przelotek z dwóch budów, przed i po. `rod_lineup.py` można importować.

## Wędki 0.4.0 (2026-12-09), katalog 70 serii / 198 wędek
- Badanie rynku (ROD_MARKET_STUDY.md): typowe zakresy dla 20 kategorii z publicznych stron sklepów i producentów, bez kopiowania danych konkretnych produktów.
- `catalog/rod_series.py`: 27 serii z gry (te same id, marki i długości) + 43 nowe serie (ultralekkie, pstrągowe, drop shot, jig, big bait, sandaczowe pionowe, morskie, pilkery, szczupakowe, teleskopy, pickery, feedery dalekie i rzeczne, węgorzowe, linowe, sumowe gruntowe, markerówki, spodówki, odległościówki, bolonki do 8 m, surf).
- `cad/rod_bend.py`: model gięcia blanku. Elastica dużych ugięć liczona strzałem od szczytu. Krzywa testowa przy 80° pochylenia szczytu, akcja jako udział górnej 1/3 w obrocie przy 10 % TC. `solve_blank` dobiera średnicę szczytu, dolnika i wykładnik zbieżności tak, żeby osiągnąć TC i akcję w granicach uchwytu (rdzeń gwintu 17,4 mm). Szczytówki szklane dopasowywane osobno. Raport gięcia, sztywności 10 przegubów gry.
- `cad/rod_catalog.py`: specy `specs/catalog/*.json` (zapis tylko przy zmianie treści), indeks `catalog/rod_catalog.json`, wykresy gięcia, tabela w ROD_CATALOG.md.
- Generator (`rod_spin.py`):
  - profil blanku ze specu (`blank.profile`);
  - N części: nasuwki z omotką albo teleskop (gniazda z pierścieniem);
  - nazwy `Blank_Butt/Tip`, `Blank_One`, `Blank_P<i>`;
  - malowany szczyt (`blank_tip`);
  - opcjonalne odcinki rękojeści;
  - przelotki odsunięte od stref łączeń (`guide_moves`).
- `rod_build.py`:
  - materiały ze specu (`materials`), nowe klasy `shrink` i `blank_tip`;
  - `--no-master` (bez brył części);
  - w `<id>.json` bloki `catalog`, `bend`, `game_rod_data`.
- `rod_catalog_build.py` (budowa wsadowa: 1500 s na wędkę i druga próba, bo OCC bywa niedeterministyczny), `rod_catalog_build.sh` (grupy przez kolejkę), `rod_catalog_stats.py`, `rod_lineup.py` + `rod_lineup_label.py` + `rod_lineup_all.sh` (zestawienia GLB w skali 1:1).
- Poprawki z budowy 198 wędek:
  - przelotka szczytowa: zaokrąglenie tulejki zaczyna się 0,04 mm pod oprawą pierścienia, bo przy rozmiarze 10 ścianki w jednej płaszczyźnie wieszały albo psuły fuse; ponowienie z przesunięciem oprawy;
  - zaczep: omotka próbuje kolejnych miejsc (do +15 mm), gdy loft OCC zawiedzie;
  - strefa łączenia dla przelotek to tylko wylot nasuwki z omotką, a nie cała zakładka. Przelotka benchmarku stoi tam, gdzie w V0.3.
- Wszystkie 198 wędek zbudowane. Regresja benchmarku: punkty montażowe identyczne z V0.3.

## Wędki 0.3.0 (2026-12-09), otwarte punkty V0.2
- Normalne z powierzchni B-rep: `rod_build.tessellate` liczy normalną wierzchołka z płata OCC w jego węźle UV (`BRepGProp_Face.Normal`), zamiast uśredniać ją z długich, cienkich trójkątów. Normalne trafiają do części, GLB gry i LOD-ów (`rod_glb`), a `rod_clay` renderuje części z normalnymi z pliku.
- Omotka:
  - wysokość i szerokość wzdłuż blanku jako gładka obwiednia (maksimum ±0,3 mm, potem Gauss 0,25 mm), przekroje rozłożone równo;
  - przekrój to jedna analityczna funkcja 1/(1 + (φ/q)^8) w 144 punktach, a nie plateau z barkami cos²;
  - nić owija pas ramy w miejscu, gdzie unosi się on przed końcem omotki (`strip().last_cover`);
  - żywica to osobny loft od końca nici.
- Przycinanie omotki: najpierw blankiem, potem podział płaszczyznami na nić, pasek i żywicę. Każdy kawałek jest cięty ramą osobno i przyjmowany tylko wtedy, gdy stracił nie więcej niż zakładkę ramy. Każda przelotka ma klin żywicy (wcześniej Guide3 go gubił).
- Rama zbierająca: koniec środnika zwęża się i cienieje. Nogi zaczynają się wewnątrz środnika, a kończą w połowie oprawy, więc nie ma szwu ani uskoku.
- Zaczep: pięta stopki zaokrąglona w rzucie (przecięcie z walcem), cieńsza na końcu.
- LOD2–3: rękojeści i zaślepka budowane z profilu toczenia (`lathe_mesh`: Douglas-Peucker, podział na narożach > 35°, 12/10 segmentów), bez teselacji B-rep. Nadpisania tolerancji usunięte.
- `add()` pomija bryły puste po operacjach logicznych.
- Teselowane bryły LOD1–3 mają normalne uśrednione (`smooth_normals`). Normalne z powierzchni na grubej siatce dawały smugi.

## Wędki 0.2.0 (2026-12-09), lista V0.2
- Przelotki: stopka i noga z jednego tłoczonego pasa (`band_section`: przekrój wygięty po blanku, prostujący się z wysokością, z przetłoczeniem). Ścieżka pasa to jedna krzywa Béziera próbkowana równo po długości (loft przez nierówno rozłożone przekroje zapętlał się). Rama zbierająca: środnik rozchodzący się na dwie nogi.
- Omotka z klinem żywicy na nogę (część `_Resin`, materiał `epoxy`), przycinana płaszczyznami. Gdy OCC gubi objętość, cięcie powtarzane jest inną metodą.
- Uchwyt: kanał pod stopkę, okno na blank, gwint tylko do nakrętki (+1,5 mm). ReelMount obniżony o kanał.
- Zaczep: zwężająca się pięta.
- `rod_build.py`: LOD1–3 (`<id>_lod1..3.glb`) ze specu `lods`. Na każdy poziom: tolerancje, nadpisania per część, lista pominiętych części (fnmatch) i uproszczone bryły (`proxies`: korpus uchwytu bez rowków, nakrętka bez frezów). Liczby trójkątów zapisywane do JSON.
- `rod_clay.py --lod N`, arkusz LOD w `rod_render_set.sh`.

## Wędki 0.1.0 (2026-12-09), generator wędki spinningowej B-rep
- `cad/rod_spin.py`: wędka spinningowa ze specu (`specs/rod_spin_270_bench.json`, BOREALIS GLIMT 270 S).
  - Blank z prawem zwężania według akcji, nasuwka z omotką.
  - Rękojeść dzielona (korek), zaślepka z logo.
  - Uchwyt rurowy z gwintem helisą, nakrętką i kapturami.
  - 8 przelotek (rama z pasa blachy, wkład, omotka-powłoka), szczytowa, zaczep.
  - Blank pocięty na 10 sekcji gięcia ramy RodRig.
- `cad/rod_build.py` i `cad/rod_glb.py`: części, GLB gry z hierarchią `Handle`/`Seg0..9` i punktami montażowymi, JSON z kontrolą przebiegu żyłki i stopki kołowrotka. Teselacja z czyszczeniem triangulacji OCC (`BRepTools.Clean_s`).
- `cad/rod_clay.py`, `rod_render.sh`, `rod_render_set.sh`: rendery clay i test gięcia GLB w Blenderze headless.
## Przynęty spinningowe 0.8.0 (2026-12-10): otwarte punkty LOD z 0.7.1, nowe rodziny metalu

- Blachy na LOD2–3: mapa normalnych wypalana z mastera (`LURE_PLATE_NFM`, domyślnie włączone); łańcuch przenosi flagi `lod_*` części, więc paletki na kółku (tail-spinner) też są przebudowywane. Wahadłówka i obrotówka okrągła schodzą z LOD1 na LOD2–3 (VISUAL_QA v0.8).
- Haki: pojedyncze haki co najmniej 6 boków na każdym LOD-zie (`SINGLE_HOOK_MIN_SIDES`), na LOD1–3 szorstszy materiał `game_hook_*_far` (`LOD_HOOK_ROUGH` 0,5: czworokątny drut odbijał softbox płaską ścianką i czarny hak wychodził jasny). Sprężynka główki offsetowej: tyle punktów helisy, żeby nie robiła zygzaka.
- Spódniczki i włos: paski leżą płasko na kołnierzu także w masterze (do 0.7.1 stały na sztorc, a wstążki LOD-ów leżały: obrys spinnerbaita LOD2 13 → 6 %); na LOD2–3 skrzyżowane wstążki (płaska + pasek grubości, szersza o 2/π grubości); 1,5 raza więcej rzędów wzdłuż paska; włos kotwicy jako wstążki od LOD1. Własny układ UV pasków (`strand_layout`: kolumna na pasek) zamiast `smart_project`, który nakładał wyspy i mieszał kolory pasków na LOD-ach.
- Poprawka awarii Blendera przy wypalaniu (nieaktualna referencja `uv_layers` po zmianie trybu).
- Decymacja mieści się w budżecie (wcześniej dopuszczała 2 % ponad); koraliki na LOD3 4 boki.
- Budżety: obrotówka z ołowianą główką LOD2 / LOD3 2900 / 1550, obrotówka z chwostem 3300 / 2100.
- Nowe serie metalu z katalogu gry: obrotówki `spinner_long`, `spinner_tail`, `spinner_headed`, wahadłówki `spoon_narrow`, `spoon_wide`, pilker `spoon_jig` (23 rozmiary, arkusze katalogu).

## Przynęty spinningowe 0.7.1 (2026-12-09): budżety LOD, kontrola z odległości gry

- Budżety LOD: wszystkie 92 geometrie w budżecie na każdym poziomie (było 52 poziomy ponad). Druty LOD2–3 z płaskimi końcami, bez zadziorów na hakach jigowych i offsetowych; kółko łącznikowe 1 zwój płaskownika; pierścienie gum niezależne od długości; LOD3 gum 12 boków; spódniczki z podzbiorem pasków mastera, podmieniane na każdym LOD-zie; kopczyki oczu żaby lżejsze na LOD2–3.
- Budżety: zestawy offsetowe LOD2 +250 / LOD3 +100, żaba 3000 / 1900, spinnerbait 4800 / 2700, tail-spinner LOD3 1500.
- Kontrola z odległości gry dla nowych rodzin (VISUAL_QA v0.7.1). Hipotezy dla blach (większa tekstura LOD2–3, gęstsza czasza) sprawdzone i odrzucone pomiarem.
- `rounded_rect2d(..., 0)`: prosty prostokąt.

## Przynęty spinningowe 0.7.0 (2026-12-09): serie, rozmiary, kolorystyki, nowe rodziny
- Serie (`cad/lure_series.py`, `specs/series/`):
  - model = spec bazowy + 3–4 rozmiary + do 10 kolorystyk;
  - rozmiary skalują wymiary tabelą wykładników, osprzęt (kotwice, kółka, haki, ołów) biorą z tabel rozmiarów;
  - rozwinięte specy trafiają do `BUILD/specs/`.
- 20 serii, 92 geometrie (74 rozmiary + 18 gum na główce offsetowej):
  - 14 istniejących modeli w 3–4 rozmiarach;
  - główka offsetowa ×4, tail-spinner ×4, cykada ×4, spinnerbait ×4, rak ×4, żaba ×3.
- Kolorystyki:
  - `specs/series/palettes.json`: grupy `hard`, `plate`, `blade`, `soft`, `lead`, `spinnerbait`, kolory sRGB;
  - 8–10 kolorystyk na model, każdy przedmiot gry z tych modeli ma swoją;
  - `lure_game.py` wypala kolorystyki na wspólny atlas (`<id>_textures/<klucz>/`, manifest `<id>_colourways.json` z kolorami części bez tekstur);
  - `lure_blender.py --colourways 1` renderuje wszystkie, `--dist` ustawia stałą odległość kamery;
  - `cad/lure_catalog.py` składa arkusz serii.
- Materiały:
  - wzory blach `metal`, `halves`, `stripes`, `edge`, `dots` (także na paletkach: `finish.blade_paint`);
  - `face_rough`;
  - `factor_colours` (kolor części bez tekstury na kolorystykę);
  - `skirt`, `lead_body`, `lead_plate`, `soft_hollow`;
  - ołów: `head_rough`, `head_coat`.
- Nowe rodziny: `offset_head`, `tailspinner`, `bladebait`, `spinnerbait`, `frog`, rak w `softbait_jig`; część `skirt`, `blade_part`; `offset_hook(neck)`; `JIG_HOOKS` #6, #4.
- Żaba przerobiona na uwagę użytkownika: korpus-kropla z płaskim brzuchem, oczy na kopczykach na czubku głowy, dwie nogi z tylnych narożników, ciemny grzbiet w plamy i jasny brzuch (`soft_belly`, `soft_spots`, `skin_mm` w `soft_plastic`).
- Gumy na główce offsetowej (`softbait_offset`, na prośbę użytkownika): rak, ripper, twister, robak i stick nawleczone bezzaczepowo na główkę offsetową. 18 wariantów `<id>_offset` z pola serii `rigs`. Hak dobierany automatycznie do długości i grubości gumy, grot pod skórą grzbietu albo na grzbiecie (Texposed). `OFFSET_HOOKS` #4, #2. Wspólny kod gumy (`_soft_body`) i główki (`_offset_head_parts`); istniejące gumy i główki budują się identycznie (sprawdzone: trójkąty, wymiary, masa).
- Poprawione:
  - kropki blach: promień w mm porównywany z odległością voronoi liczoną w komórkach dawał kropkę na całą blachę;
  - kropki na malowanej paletce leżały na gołym metalu zamiast na farbie;
  - profil korpusu obrotówki i koraliki nie skalowały się z rozmiarem (nr 1 ważył 4,4 g zamiast 3).

## Przynęty spinningowe 0.6.0 (2026-12-09), lista v0.6 i nowe rodziny
- Kontrola z odległości gry (`cad/lure_lodcheck.py`):
  - `lure_blender.py --sizes 320,160,80,40` renderuje widok w szerokościach, w jakich gra pokazuje przynętę (bez odszumiania, przezroczyste tło);
  - `--frame PLIK`: render hero zapisuje środek i odległość kamery, poziomy LOD je czytają; osobny kadr każdego poziomu przesuwał obraz o piksel i wyglądał jak błąd obrysu;
  - błąd koloru (średnia |RGB| na pikselach obiektu) i obrysu (XOR / suma masek z kanału alfa) każdego poziomu względem hero tej samej szerokości; tolerancja 4 % / 8 %; najtańszy poziom, który przechodzi razem ze wszystkimi bogatszymi; arkusz z pikselami powiększonymi bez wygładzania.
- `lure_blender.py --bend DEG`: gnie każdą kość miękkiej części (poza korzeniem, który trzyma ją na haku) o DEG w bok. Kontrola wag skóry na każdym LOD.
- Poprawione błędy znalezione tymi kontrolami:
  - `weigh_chain` zakładała kości ułożone malejąco: przód gumy dostawał ostatnią kość, reszta pierwszą, a wagi skakały na stykach. Teraz każdy wierzchołek ma pozycję wzdłuż łańcucha (rzut na łamaną kości) i płynne przejście między sąsiednimi kośćmi. Ripper i swimbait zginały się dotąd z rozdarciem gumy, także na hero.
  - `lure_bodies.blank()`: build123d wyciąga zarys w kierunku −Z, więc blacha wahadłówki, paletka i ster leżały o jedną grubość niżej niż ich otwory, kółka i kieszeń (z = [−t, 0] zamiast [0, t]). LOD2–3 przebudowane poprawnie wychodziły przez to inne niż hero (błąd 10–24 %).
- Woblery, nowe rodziny (rodzina `wobbler`, nowe pola):
  - crank: `line_tie.at = "lip"`, oczko wtopione w ster (`s` mm od podbródka); ster 22°, długi;
  - jerk: bez steru, dwie kotwice pod brzuchem;
  - vib: bez steru, oczko na grzbiecie (`line_tie.at = "back"`, `t`, `lean`);
  - pencil: bez steru, oczko w nosie;
  - shad: krótki wysoki korpus, ster 38°.
- Gumy, nowe rodziny:
  - `softbait_jig` z polem `tail.kind`: `paddle` (jak dotąd), `curl` (`lure_bodies.curl_tail`: sierp twistera, wstęga zakręcająca w dół i do przodu, przekrój soczewki; kości biegną po zakręcie), `none` (robak kończy się zaokrągleniem);
  - `softbait_texas` (stick): guma na haku offsetowym (`lure_hardware.offset_hook`, tabela `OFFSET_HOOKS` #1–4/0) za przelotową oliwką (średnica z 5 g ołowiu, przegub `slide`); grot leży 1,5 mm pod skórą grzbietu.
- Kolory gum w specach są liniowe (kolor bazowy Blendera); pierwsze rendery z kolorami sRGB wychodziły wyblakłe.
- Twister na LOD2–3: ogon 28 × 8 punktów (LOD2), 20 × 6 (LOD3); budżet LOD3 twistera i sticka 1000 (sam hak ma ~490).

## Przynęty spinningowe 0.5.0 (2026-12-09), lista v0.5
- Miękkie części na LOD2–3 budowane od nowa zamiast decymacji (węzły z `lod_rebuild`, `lod_normal_from_master`):
  - guma rippera i ogon swimbaita: `soft_lod_size` (ripper 36 × 14 na LOD2, 14 × 8 na LOD3; ogon w proporcji do długości), kopyto z min. 3 rzędami przez grubość;
  - guma bez żeber w geometrii; żebra wracają w mapie normalnych wypiekanej z mastera (klatka 1 mm, zasięg 3 mm: gruba guma, inaczej niż blacha, mieści cięciwy grubych pierścieni);
  - wagi skóry liczone od nowa po podmianie siatki (`lure_blender.weigh_soft` / `weigh_chain`): grupy wierzchołków są w siatce (Blender 3+), więc podmiana gubiła skórę.
- Obrotówka na LOD2–3: korpus i koraliki toczone z profilu po długości łuku (`turned_lod`, bez rowków), strzemiączko reaguje na `LURE_TESS` (cieńsza ścieżka, prostsze przekroje, na LOD3 bez pierścieni na drucie).
- Oczy na główce jigowej na LOD2–3: 16 punktów i 2 pierścienie, na LOD3 wachlarz z 10.
- Normal mapy poziomów: piksele, w które promień nie trafił, zostają płaskie (wcześniej czarne).
- Budżety LOD3: obrotówka 1400 (było 1200), wahadłówki 1000 (było 900): osprzęt i blacha zajmują już tyle.

## Przynęty spinningowe 0.4.0 (2026-12-09), lista v0.4
- Naklejka holo:
  - wycięta po obrysie blachy z marginesem (`finish.sticker.outline`, `inset` = margines jako udział szerokości), z prostym cięciem przed otworami (`v0`, `v1`);
  - tęcza mocniejsza przy skośnym widoku: nasycenie rośnie, a domieszka srebra maleje z kątem (`grazing`), odcień obraca się szybciej (`hue_turn`).
  - `lure_bodies.OUTLINES` / `outline_halfwidth`: jedna tabela obrysów dla generatora i materiału.
- LOD2–3 bez decymacji dla blach i główek (`LURE_TESS` ≤ 0,1, węzły z `lod_rebuild`):
  - blacha wahadłówki i paletka obrotówki: `lb.blank_lod`, obrys próbkowany po długości łuku, pierścienie do środka, wąski pierścień fazki przy obrysie, prosty rant, bez otworów;
  - główka jigowa: profil próbkowany po długości łuku (8–10 punktów), 12–16 boków;
  - `lure_game.py` podmienia te części z buildu `LURE_TESS` i wypieka im własne tekstury poziomu (`<część>_<kanał>_lodN.png`) z materiałów proceduralnych na nowej siatce. Wypiek selected-to-active z mastera przebijał głęboko wygiętą blachę: cięciwy siatki LOD leżą pod licem mastera, promienie trafiały w drugą stronę i obrzeże wychodziło czarne.
- Korpusy dzielą to, co zostaje po drutach, z min. 25 % budżetu (było 35 %).
- Ripper: budżet LOD3 900 (było 500; sam hak jigowy ma 492).
- `lure_blender.py --floor 0.2`: jaśniejsza dolna połowa świata studia w odbiciach (lustra krętlików i blach); `studio.py` bez zmian.

## Przynęty spinningowe 0.3.0 (2026-12-09), lista v0.3
- `HardBody.add_slot` / `apply_slots`: kieszenie wciśnięte w powierzchnię korpusu.
  - Kieszeń steru w woblerach (`lip_pose`, `lip_slot`; `lip.pocket`, `lip.pocket_depth`).
  - Kieszeń ogniwa w nosie segmentu swimbaita (`cut["slot"]` w czapce `segment_mesh`, `link_slot_clearance`).
- Wahadłówka z naklejką holo: nowy spec `lure_spoon_classic_18_holo`, `finish.sticker` i `bar_opacity` w `lure_mat.plate_paint`.
- Osprzęt:
  - krętlik łożyskowy z kółkami zgrzewanymi (`bearing_swivel`, `BEARING_SWIVELS` #1–#4);
  - przypon stalowy (`steel_leader`, `LEADER_WIRES`, tulejki zaciskowe), nowa rodzina `leader` i spec `lure_leader_steel_20_12kg`;
  - drut agrafki wydzielony do `snap_wire` (agrafka z krętlikiem bez zmian);
  - materiały `leader_coated` (powłoka nad splotem 7×7), `crimp_black`;
  - arkusz osprzętu z krętlikami #3 i #1.
- Eksport do gry:
  - normal mapa wypalana na każdy poziom high→low (kopia mastera, Cycles selected-to-active, `<część>_normal_lodN.png`);
  - decymacja poprawia współczynnik według zmierzonej liczby trójkątów (do 3 razy), min. 24 trójkąty na część;
  - kółka łącznikowe na LOD3 z jednym zwojem.
- `lure_blender.py --yaw DEG`: wygina segmenty swimbaita do renderu.
- Naprawiona ścieżka `lures\tess\tNNN\` w LURE_GENERATOR_SPEC.md (znaki `\t` zamieniły się w tabulatory).

## Przynęty spinningowe 0.2.0 (2026-12-09), poprawki według listy v0.2
- Swimbait:
  - segmenty budowane przez `HardBody.segment_mesh`;
  - czoło tylnego segmentu to walec wokół osi zawiasu, gniazdo przedniego to walec większy o szczelinę, więc szczelina 1,2 mm jest stała przy każdym skręcie;
  - zaokrąglona krawędź czoła;
  - ogniwa na osi zawiasu;
  - ciemniejszy grzbiet ogona, SSS 0,3.
- Korpusy twarde:
  - wypukła pokrywa skrzelowa (`body.gill`: łuk wypukły ku ogonowi, malowana linia na tej samej krawędzi);
  - kołnierze oczek drutowych i uszka holu (`boss`);
  - linia podziału formy (rowek 0,3 mm w bumpie);
  - folia jako nieregularne łuski (Voronoi z jasnym przodem i cieniem pod krawędzią poprzedniej łuski) zamiast rombów.
- Wahadłówka:
  - farba kończy się przed fazką, więc brzeg jest goły;
  - lakier szorstkość 0,24, warstwa 1,0 / 0,015.
- Agrafka z krętlikiem od nowa:
  - oczko górne;
  - baryłka toczona z profilu;
  - oczko dolne w drugiej płaszczyźnie;
  - drut agrafki z pętlą, nogami, zgięciem i zatrzaskiem zakręconym wokół nogi.
- Nowe `efactory/lure_game.py` i `cad/lure_game.sh`:
  - wypalanie materiałów proceduralnych do tekstur (albedo, ORM, normal) na nowym układzie Smart UV;
  - materiały czynnikowe z transmisją dla przezroczystego plastiku;
  - decymacja do budżetów;
  - LOD1–3 z drutami z buildów o mniejszej gęstości (`LURE_TESS` w `cad/lure_mesh.py`: ścieżka, boki, czapki, kółka łącznikowe, zadziory pominięte poniżej 0,3);
  - skóra ogonów;
  - raport `<id>_game.json` z odczytu GLB.
- `lure_blender.py`:
  - tryb `game` (render GLB z gry z jego materiałami) i `--glb`;
  - usuwa kształty kości, które importer glTF Blendera 5.x dokłada jako „Icosphere” 1 m;
  - `main()` pod `__main__`.
- Specy:
  - `textures.game` 1024 (swimbait 2048);
  - budżety LOD2–3 podniesione: sam osprzęt (2 kotwice, 3 kółka) w najprostszej formie ma ok. 2 tys. trójkątów.

## Przynęty spinningowe 0.1.0 (2026-12-09), generator przynęt: benchmark etapu 1
- Nowy generator `tools/equipment_factory/cad/lure_*.py` (siatki numpy + blacha B-rep build123d), opis w [LURE_GENERATOR_SPEC.md](LURE_GENERATOR_SPEC.md).
- Osprzęt z tabel rozmiarów (S):
  - kotwice z trzech lutowanych drutów z grotem i zadziorem;
  - kółka łącznikowe (2 zwoje płaskiego drutu ze ściętymi końcami);
  - oczka drutowe i pętle owijane, trzonek obrotówki, strzemiączko;
  - hak jigowy 90°, agrafka z krętlikiem (prototyp).
- Rodziny:
  - wobler (minnow, popper z miseczką);
  - swimbait łamany (przeguby, ogniwa, miękki ogon z kośćmi);
  - wahadłówka (wykrój B-rep, tłoczenie na czaszę);
  - obrotówka (paletka na strzemiączku, oś obrotu, korpus toczony);
  - guma na główce jigowej (średnica kuli z masy ołowiu).
- Specy: 6 benchmarków i arkusz kontrolny osprzętu. GLB z drzewem pivotów, przegubami i punktami `pt_*`. Manifest JSON z trójkątami, punktami, kośćmi i kontrolą masy z objętości.
- `efactory/lure_blender.py` i `lure_mat.py`: materiały proceduralne Cycles (lakier z folią holograficzną, blacha młotkowana, guma z brokatem i SSS, przezroczysty ster), rendery clay, materiałowe, makra i ujęcie w skali, eksport GLB ze skórą ogona.
## Przynęty na haczyk 0.3.3 (2026-12-10): lista v0.4 domknięta (ruch w grze, dopasowanie do drutu, pory chleba, pęczek, włoski chrabąszcza)
- **Ruch w grze** (`unity/Assets/Scripts/Game/BaitMotion.cs`, nowy): dane „Motion” (TEXCOORD_1: odległość od miejsca trzymania i swoboda 0..1) poruszają modelem w wodzie. Wolne części kołyszą się na boki falą biegnącą od miejsca trzymania (0,9 Hz, długość fali 25 mm, wychylenie 0,25 × odległość, najwyżej przy 30 mm od trzymania, czyli ok. 7 mm na końcu ogona rosówki). Wielkość i tempo idą za `BaitWear.Appeal` (Fishing ustawia `FloatRig.Liveliness`; goły haczyk = 0). Kukurydza i kulki (swoboda 0) stoją. Zamiast Shader Graph: na CPU, na kopii siatki (1–8 tys. wierzchołków), tablice tworzone raz, bez alokacji na klatkę i bez przeliczania obwiedni. Poza wodą siatka wraca do spoczynku.
- **Przynęta na drucie haczyka z ekwipunku** (`BaitMotion.Fit`, `FloatRig.FitModel`): przekształcenie wzdłuż drutu oczko → kolano (`BendBottom`) → grot. Na każdym odcinku: obrót i skala, wzdłuż drutu pełna (przeszycia leżą na drucie nowego haczyka), w poprzek ograniczona do ±25 % (robak ma swoją grubość także na dużo większym haczyku); dwa odcinki zmieszane według odległości od drutu. Części trzymane (swoboda 0) idą za drutem, wolne przesuwają się sztywnie za punktem `BaitHeld` i zachowują prawdziwą wielkość. Normalne i styczne obracają się razem z nimi. Przynęty na włosie (węzeł `HairExit`: kulki) zostają przy starym dopasowaniu do kolana, bo wiszą pod łukiem, a nie na drucie. Smoke mierzy średnią odległość części trzymanej od powierzchni haczyka (jego wierzchołki) przed i po: 12 z 13 par bliżej albo tak samo (np. robak na 2/0 3,16 → 3,04 mm, chleb na aberdeenie #8 2,48 → 2,16 mm); czerwie na wbudowanym `hak5` 1,44 → 1,57 mm (bez progu, `hak5` nie jest haczykiem fabryki). Pierwsza wersja ze skalą obciętą na całym odcinku odsuwała robaka na 2/0 (3,16 → 4,35 mm), bo odcinek nie sięgał kolana nowego haczyka.
- **Pory chleba jako mapa** (`bait_shapes.bread_flake`, `bait_more.crust_on_hook`, `bait_build.export`): przy eksporcie powstają dwie bryły: gładka (bez porów, ten sam zarys) idzie do decymacji i do gry, a szczegółowa z porami jest masterem bake'u. Promień bake'u sięga głębiej o `bake_depth_mm` (płatek 0,7 mm, skórka 0,45 mm), żeby złapać dno porów. Brzeg płatka w grze nie jest już kanciasty, a pory są w kolorze i normalnych. GLB płatka 0,77 MB (było 0,98), skórki 2,34 MB (było 1,71; drobniejsza mapa normalnych gorzej się kompresuje).
- **Pęczek robaków w kontakcie** (`bait_shapes._relax_bunch`, `_worm_path`): linie środkowe trzech dendroben rozsuwane jak liny (punkty bliżej niż suma promieni pomniejszona o 12 % rozpychane, długość robaka zachowana, przeszycie 2,5 promienia wokół trzymania stoi), potem spłaszczenie ciał na płaszczyznach styku jak u czerwi (`_squash`). Linie środkowe: 3,79 mm w sobie → 1,22 mm (12 % promienia nacisku celowo); 2073 wierzchołki spłaszczone, 0,26 mm zachodzenia zostaje. Rosówka, dendrobena przez głowę i ochotka po refaktoryzacji mają tę samą geometrię (porównane GLB).
- **Włoski chrabąszcza** (`bait_more.chafer_on_hook`, `hair_tube`, `emit_many`): 260 krótkich szarobiałych włosków na przedpleczu, położonych do tyłu, gęstszych z boków i z przodu, dłuższych na brzegach bocznych, oraz 120 długich bladożółtych pod tułowiem. W renderach fabryki to geometria. W grze to obraz: przy eksporcie włoski idą tylko do mastera bake'u (`bake_only`), są 3 × grubsze (włosek 0,036 mm to ułamek teksela, ok. 0,09 mm na przedpleczu) i proporcjonalnie ciemniejsze, żeby przedplecze nie zrobiło się kredowe. GLB 1,61 MB.
- **QA**: nowa reguła `fresh` (eksport nowszy od specyfikacji). Kompilacja, która padła w Blenderze, zostawiała stary eksport, a reszta reguł przechodziła na nim (tak było przy pierwszej próbie włosków).
- Smoke `hooks`: chleb na aberdeenie #8 pod wodą i na brzegu; żywe przynęty muszą mieć ruchomą siatkę; para z haczykiem fabryki musi być dopasowana do drutu i nie dalej od niego niż stare dopasowanie (+0,1 mm). Zrzuty: `renders/baits_v0.3.3.jpg`.

## Przynęty na haczyk 0.3.2 (2026-12-10): ochotka z głową i posuwkami
- `efactory/bait_more.py` `bloodworm_parts` (blok `bloodworm` w specyfikacji, wywoływany z `worm_on_hook`): części larwy *Chironomus plumosus* na ciele robaka:
  - puszka głowowa 0,72 × 0,48 × 0,42 mm, żółtobrązowa (chityna), z ciemniejszym pyszczkiem i dwiema plamkami ocznymi z każdej strony, osadzona na pierwszym pierścieniu ciała;
  - przednie posuwki: jeden zrośnięty trzonek pod pierwszym segmentem tułowia, rozdwojony na końcu, z bursztynowymi koronkami pazurków;
  - tylna para posuwek z pazurkami, a między nimi 4 blade rureczki analne;
  - 2 pary długich (2,2 mm) rurek brzusznych na 8. segmencie odwłoka;
  - grzbietowe wyrostki (procerci) z pędzelkiem 6 ciemnych szczecinek każdy.
- `specs/bait_ochotka.json`: budżet 2600 trójkątów (było 1500; części dodają ~7,6 tys. trójkątów mastera), nowe ujęcia makro `head` i `tail`. GLB 0,78 MB. QA: PASS.
- Smoke `hooks`: ochotka na sode #16 pod wodą i na brzegu. Zrzuty: `renders/bait_ochotka_v0.3.2.jpg`.

## Przynęty na haczyk 0.3.1 (2026-12-10): przezroczyste skrzydła jętki w grze
- `efactory/bait_bake.py`: części ze specyfikacji `translucent` (u jętki materiał `Wing`) dostają w GLB drugi materiał: te same tekstury, a alfa w teksturze koloru (RGBA), glTF `alphaMode` BLEND, dwustronny. Alfa jest wypalana z jasności koloru tylko na wyspach UV tych ścian (zrasteryzowane trójkąty UV, poszerzone o 3 teksele): jasna błona = `alpha_clear` (0,4), ciemne żyłki i plamy do `alpha_dark` (0,92). Kolory referencyjne ze specyfikacji są linearyzowane, bo `Image.pixels` czyta kolor liniowo (pierwsza wersja dawała błonie 0,6–0,73).
- `efactory/bait_mat.py`: żyłki skrzydła rysuje materiał z UV skrzydła (8 podłużnych, 22 poprzeczne z lekkim falowaniem). Wcześniej siatka kolorów 30×14 rozmywała je w bake'u prawie do zera.
- `cad/bait_qa.py`: reguła `translucent` sprawdza materiał BLEND w GLB i odsetek tekseli z alfą < 1 (od 1 do 60 %). Jętka ma 9,8 % tekstury przezroczystej, a średnia alfa skrzydeł wynosi 0,47.
- Gra: glTFast daje skrzydłom `glTF-pbrMetallicRoughness_transparent_2s` (wariant jest w `Resources/HDVariants`). Pod wodą przezroczyste skrzydło znikało całkiem: przejście podwodne (`Underwater.shader`) i refrakcja wody widzą tylko głębię i kolor obiektów nieprzezroczystych, więc mgła wody przykrywała skrzydło jak tło. `FloatRig` pod wodą (hak poniżej `Waves.HeightAt`) podstawia w miejsce przezroczystego materiału nieprzezroczysty materiał tej samej przynęty, z tymi samymi teksturami (zamiana tylko przy zmianie stanu). Mokre skrzydło i tak traci przejrzystość. Smoke `hooks` wymaga tego dla przynęty pod wodą.
- Zrzuty: `renders/bait_jetka_alpha_v0.3.1.jpg` (render fabryki, gra w powietrzu, gra pod wodą).

## Przynęty na haczyk 0.3.0 (2026-12-09): konik polny, automatyczne QA, jętka i chrabąszcz poprawione
- Nowa zasada użytkownika: partia, która przejdzie automatyczne QA z progami, idzie do gry bez czekania na ocenę; rendery idą zbiorczo, a odrzucone rzeczy są poprawiane.
- `cad/bait_qa.py`: progi dla każdej przynęty: pliki, budżet LOD0 i LOD1, GLB ≤ 3 MB, pozycje skończone, rozmiar 4–160 mm, LOD1 ≤ 5 % różnicy rozmiaru od LOD0 (część odrzucona przez decymację), kolor nie płaski i w zakresie jasności, mapa normalnych z reliefem. Przynęty z rybą gry (bez bake'u) pomijają LOD1 i bake. Kalibracja: 18 zaakceptowanych przynęt przechodzi; test negatywny (płaski kolor, wierzchołek LOD1 wyrzucony o 0,5 m) daje FAIL. Nie sprawdza dziur bake'u wewnątrz wysp UV (bez rasteryzacji UV nie odróżnia ich od czarnego tła) ani kształtu: to nadal oko na renderach.
- `efactory/bait_more.py`: konik polny (`grasshopper`, gra `insect`): Chorthippus 20 mm, siodłowate przedplecze z jasnymi listewkami, głowa ze skośną twarzą, oczy, czułki nitkowate, głaszczki, pokrywy skórzaste wzdłuż grzbietu, przednie i środkowe nogi, tylne uda maczugowate z jodełką i ciemnym kolanem, złożona golenią z kolcami. Przebity przez tułów pod przedpleczem, haczyk chinu #10.
- Jętka: przednie skrzydła trójkątne (`_wing(shape="tri")`, cięciwa 0,36 długości zamiast 0,44): rozszerzają się od wąskiej nasady do długiego brzegu zewnętrznego, już nie „ćmie”. Nadal nieprzezroczyste w grze.
- Chrabąszcz: pokrywy i przedplecze matowe pod włoskami (materiał `hairy`: chropowatość 0,74, prawie bez lakieru, połysk włosków), bake niesie to do gry.
- Instalacja: 19 modeli, 19,1 MB.

## Haczyki gry 0.4.0 (2026-12-09): zużyty haczyk rozgina się na modelu (etap C)
- `cad/hook_series.py` 0.4.0: każdy GLB ma cel morfingu (blend shape) „open”, czyli ten sam haczyk zużyty do końca (`HookQuality.WornOut`). Od początku łuku każde załamanie linii drutu traci 25 % kąta (`OPEN_KEEP` 0,75, wchodzi łagodnie przez pierwsze 15 % łuku), a drut układa się na nowo wzdłuż tej linii. Oczko i trzonek zostają na miejscu, a ostrze odchyla się od trzonka o 41–59° (mediana 43°; najwięcej circle, bo zawinięte ostrze rozkręca się najbardziej). JSON: `open` (kąt, położenie grotu).
- `cad/bait_hook.py`: `lod0_mesh` zapisuje, do którego punktu linii drutu należy każdy wierzchołek (`lod0_src`), a zadziory punkt, na którym siedzą; kształt modeli bez zmian.
- 176 modeli od nowa: 7,9 MB (było 5,3: przesunięcia i normalne celu morfingu), wszystkie bryły poprawne.
- Gra: `FloatRig.Bent` (z `Profile.HookBent`, także w trakcie holu w `WearHook`) ustawia wagę „open” = zużycie × 100 %; sklep (`TacklePreview.HookBent`) pokazuje własny haczyk gracza w jego stanie.
- Render: `renders/hooks_open_v0.4.png` (kontury 16 wzorów: nowy, w połowie, zużyty).

## Haczyki gry 0.3.0 (2026-12-09): 176 modeli w 16 kształtach i 10 wykończeniach
- `specs/bait_hooks.json`: 11 nowych wzorów obok sode, chinu, iseama, livebait i baitholder: okrągły, sproat (parabola), kryształ (kanciasty), limerick (łuk ostry za ostrzem), aberdeen (długi trzonek), kirbed (ostrze w bok 16°), octopus (krótki, oczko odgięte do tyłu), circle (ostrze zawinięte 66°), szeroki łuk, wygięty trzonek, offset (podwójne załamanie pod oczkiem, nowy parametr `crank`).
- `cad/bait_hook.py` 0.3.0: oczko z danych przedmiotu (`eye` nadpisuje wzór), `crank`.
- `cad/hook_series.py`: jeden GLB na przedmiot z `data/tackle/hooks` (jego wzór, oczko, drut `WireMm`, wykończenie), w układzie modeli przynęt (początek = LineAttach), z węzłami punktów i materiałem glTF z wykończenia (kamuflaż: plamy w COLOR_0). `--install` kopiuje do `assets/models/hooks/` (176 plików, 5,3 MB, 746–1406 tr.). Wszystkie bryły poprawne; masa modelu do `WeightG` gry 0,81–1,21 (mediana 0,96).
- `cad/hook_sheet_blender.py` (Blender -b): kafelki QA i miniatury na przezroczystym tle; `cad/hook_thumbnails.py`: miniatura na serię w atlasie sklepu (`gear.png`, klucze `hooks/<seria>`, jasna poświata pod drutem).
- Gra: `FloatRig` wiesza model haczyka z ekwipunku i chowa haczyk wbudowany w model przynęty (przynęta przesunięta na łuk nowego haczyka, `BendBottom`); sklep: miniatura serii i obracany podgląd 3D haczyka (`TacklePreview`).
- Rendery: `renders/hooks_series_v0.3.jpg`, `renders/hooks_sizes_v0.3.jpg`.

## Przynęty na haczyk 0.2.0 (2026-12-09): bake, 17 nowych przynęt, LOD1, podpięcie w Unity
- `efactory/bait_bake.py`: bake koloru, normalnych i chropowatości (ORM) z materiału Cycles do GLB. Przynęta jako jedna siatka i jeden materiał, nowe UV, „Motion” jako TEXCOORD_1.
- `efactory/bait_more.py`: konopie, groch, kasza, pellet, ciasto, skórka chleba, pędrak, jętka, chrabąszcz. W `bait_shapes.py`: dendrobena (head_twice, pęczek), ochotka (head_once), pinkie, kulka czosnkowa i pop-up, żywiec przez grzbiet, martwa płoć.
- LOD1 (`<id>_lod1.glb`, 800 / 1 500 tr.) i LOD0 haczyka jako rura po linii drutu (454–758 tr., było 3,3–5,7 tys.).
- Poprawki: kukurydza (klin, płaska korona), stoper kulki (hantel w poprzek), kolor kulki, kontakt czerwi per wierzchołek (0,18 mm po kontakcie).
- `cad/bait_install.py` kopiuje modele do `assets/models/baits/<id przynęty>.glb` (18 modeli, 17,4 MB). `FloatRig.cs` wczytuje je przez ModelLibrary i chowa przynętę z MeshKit; bez modelu zostaje MeshKit.

## Przynęty na haczyk 0.1.0 (2026-12-09), generator haczyków i 6 benchmarków przynęt
- `cad/bait_hook.py`: haczyki jako bryły B-rep (jeden loft drutu zakończony szpicem, zadziory, oczko-pierścień z tego samego drutu albo łopatka). STEP, GLB master i LOD0, JSON z linią środkową drutu i punktami. Wzory sode, chinu, chinu_spade, iseama, baitholder, livebait; 8 rozmiarów od #16 do 1/0 według tabel gry.
- `efactory/bait_*.py`: rosówka nawleczona, 3 czerwie, 2 ziarna kukurydzy, kulka 15 mm na włosie z węzłem bezwęzłowym, płatek chleba, ukleja na żywca przez wargę. Rendery clay, materiałowe, makra, w skali z linijką, siatka. Eksport GLB (początek = LineAttach, UV „Motion” na ruch, kolor „Col”) z JSON-em punktów montażowych.
- Specyfikacja: BAIT_GENERATOR_SPEC.md.

## 0.2.0 (2026-12-09), przebudowa geometrii: B-rep zamiast siatek z primitive'ów
- V0.1 zabezpieczone: tag `factory-reel-v0.1`, generator v0.1 bez zmian w `efactory/`.
- Nowy generator `tools/equipment_factory/cad/` (build123d / OpenCASCADE), spec `specs/reel_spin_3000_v02.json`:
  - skrzynia z loftu przez przekroje boczne (krzywe B-spline, odsunięcia z transformaty odległości, zwężenie ku górze);
  - szyjka z loftu przekrojów-profili wzdłuż krzywej Béziera, z rozszerzeniami przy skrzyni i stopce;
  - stopka jako płaska soczewka przycięta siedziskiem (walec) i walcem odchudzającym końce;
  - pokrywy boczne jako osobne bryły z prawdziwą szczeliną podziału;
  - piasty korbki toczone ze stopniami;
  - pusta szpula (metalowy rdzeń, wargi, fartuch z otworami) bez żyłki;
  - rotor (miska toczona plus ramiona loftowane po krzywej), kabłąk (drut przeciągany), rolka z rowkiem;
  - korbka (ramię loftowane), gałka toczona.
- `cad/glb.py`: własny zapis GLB z teselacji w układzie globalnym. `export_gltf` z build123d obracał części z `Location` o 90°.
- `cad/clay.py` i `clay_run.sh`: rendery „clay” w jednolitej szarości (widoki, makra, rozstrzał, siatka), przez kolejkę `heavy-queue`.
- `cad/winding.py` (Python) i `unity/Assets/Scripts/Game/LineWindingMesh.cs` (Unity): dynamiczny nawój. Siatka obrotowa z parametrów szpuli i wypełnienia 0–1, wyłączona przy 0. Pojemność według prawa objętości `SpoolCapacity` z gry.
- REFERENCE_STUDY.md: zdjęcia z Commons z licencjami i pomiar proporcji.

## 0.1.0 (2026-12-09)
- Fabryka założona: `tools/equipment_factory/` (build.py, check_glb.py, efactory/geo.py, mat.py, studio.py, reel_spinning.py).
- Generator kołowrotka z przednim hamulcem i spec benchmarku `reel_spin_3000_bench` (KAMINARI RAIDEN 3000, 5,2:1).
- Studio Cycles, 14 ujęć produktowych, eksport GLB hero (180 tys. trójkątów) z drzewem pivotów i JSON-em montażu, kontrola GLB po imporcie.
- Dwie iteracje QA (światła, puste sloty materiałów po booleanach, obrys korpusu, żeberka pokrętła, kadr makra rolki).
- Dokumentacja docs/FishingEquipmentFactory/ (14 plików).

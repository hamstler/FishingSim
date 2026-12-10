# Changelog fabryki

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

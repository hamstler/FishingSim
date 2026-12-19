# Generator wędek

Status (2026-12-09): **V0.1 geometrii B-rep, rendery clay, eksport GLB do gry. Czeka na ocenę użytkownika.** Bez materiałów, bez bake'a i bez LOD1–3. Nie jest podpięty w Unity.

Kod: `tools/equipment_factory/cad/rod_spin.py` (generator), `rod_build.py` (budowa i eksport), `rod_glb.py` (zapis GLB z hierarchią), `rod_clay.py`, `rod_render.sh` i `rod_render_set.sh` (rendery). Spec benchmarku: `tools/equipment_factory/specs/rod_spin_270_bench.json`.

```
X:/Gra/FishingSim/build/venv/Scripts/python.exe -I tools/equipment_factory/cad/rod_build.py \
    tools/equipment_factory/specs/rod_spin_270_bench.json X:/Gra/equipment-factory-builds/rod_v01      # ~80 s
bash tools/equipment_factory/cad/rod_render_set.sh X:/Gra/equipment-factory-builds/rod_v01 OUT 96   # Blender, przez heavy-queue
```

## Układ (rama RodRig z gry)

Sprawdzone w `unity/Assets/Scripts/Game/Fishing.cs` (`ButtY`, `BlankStart`, `SegmentLength`, `SectionLength`) i w `tools/assets/meshy_rod_split.py`:

- milimetry w specu i generatorze;
- blank wzdłuż **+Y**;
- dolnik na y = −330 (`ButtY` −0,33 m);
- środek uchwytu kołowrotka na y = 100 (`SeatCentre`);
- odsłonięty blank od y = 250 (`BlankStart`);
- przelotki i kołowrotek po stronie **−Z**.

Długość wędki L liczona jest od dolnika do szczytówki, jak `RodData.Length`. Blank od y = 250 do szczytu dzieli się na 10 sekcji gięcia po (L − 580)/10. Dla 270 cm to 212 mm.

GLB zapisuje tę ramę wprost w metrach. glTF ma +Y w górę i jest prawoskrętny jak rama Godota, więc nie ma obrotu. glTFast w Unity odbija x, ale wędka jest symetryczna względem x.

## Benchmark `rod_spin_270_bench`

BOREALIS GLIMT 270 S. Marka projektu, model wymyślony. Spinning 270 cm, 10–30 g, akcja Fast, moc M, 2 sekcje (nasuwka). Rękojeść dzielona z korka, uchwyt rurowy dokręcany od dołu (down-locking).

Znaczniki statusu wymiarów jak w [CAD_STANDARDS.md](CAD_STANDARDS.md): **(S)** szacunek typowy dla klasy, **(P)** wybór generatora, **(W)** własny projekt. Wymiarów **(D)** nie ma.

| Część | Wymiary (mm) | Status | Budowa B-rep |
|---|---|---|---|
| Blank | Ø 12,4 przy dolniku → Ø 1,7 na szczycie; d(t) = d_szczyt + (d_dolnik − d_szczyt)(1 − t)^q, t = s/L, q z akcji (XF 0,75, F 0,85, MF 0,92, M 1,0, S 1,15) | (S) średnice, (P) prawo zwężania | obrót profilu B-spline (56–66 punktów); dwie sekcje |
| Nasuwka (put-over) | żeński koniec szczytówki na s = 1380, zakładka 95, ścianka 0,55, luz 0,03, zgrubienie wygasa na 70 | (S) | gniazdo w bryle szczytówki (stożkowy otwór po profilu męskiego czopa), czop dolnika w środku; omotka wzmacniająca 16 × 0,22 z paskiem ozdobnym 1,4 |
| Zaślepka dolnika | Ø 25,6 × 18, zaokrąglenie 4,2, kieszeń Ø 14 × 0,8 z krążkiem logo 0,6 | (S)/(W) | obrót profilu, otwór na blank |
| Rękojeść tylna (korek) | −312…−178, Ø 24,0 → 25,6 → 20,8 | (S)/(W) | obrót profilu Catmulla-Roma, zaokrąglone końce, otwór po zwężeniu blanku |
| Przerwa (odsłonięty blank) | −174…−64 z pierścieniami Ø 16,4 i 16,0 | (S) | — |
| Rękojeść dolna (korek) | −60…22, Ø 19,6 → 22,6 → 21,4 | (W) | j.w. |
| Gwint uchwytu | 24…60, Ø 17,4 / 19,0, skok 1,5, zarys 60° ścięty | (S)/(P) | **prawdziwa helisa** (sweep trapezu po `Helix`) |
| Nakrętka | 36…60, Ø 25, 24 rowki 1,3 × 0,55 | (W) | obrót + rowki frezem tarczowym R 87 (łagodny wybieg na końcach, jak przy frezowaniu) |
| Kaptur ruchomy / stały | 60…80 / 120…144; wylot jajowaty 26 × (11,6 + 16,6), gniazdo stopki 10,4 w głąb | (W) | loft 8 przekrojów (koło → jajo, wykładnik 2,6), zaokrąglenia OCC wylotu 0,7 i tyłu 0,35, wycięcie otworu i szczeliny stopki |
| Korpus uchwytu | Ø 20,5 pod stopką, 7 rowków chwytu 1,4 × 0,45 tylko na górze (150°) | (W) | obrót + torusy przycięte do sektora |
| Stopka kołowrotka (kontrola) | 60 × 18 × 3,2, spód R 13 (kołowrotek V0.2) → szczelina od kaptura do kaptura 60,8 (luz 0,8) | z kołowrotka V0.2 | sprawdzane w `rod_build.py` |
| Rękojeść przednia (korek) | 148…242, Ø 21,4 → 22,2 → 15,2 | (W) | obrót |
| Kapsel (winding check) | 242…250, Ø 15 → 12 | (S) | obrót |
| Zaczep na haczyk | y 262, stopka 7, pętla Ø 5 z drutu 0,8 | (W) | stopka-loft + torus, omotka |
| Przelotki | 8 + szczytowa, rozmieszczenie geometryczne od szczytu: pierwszy odstęp 110, iloraz q = 1,1464 (z warunku: przelotka zbierająca 780 od środka uchwytu) | (P) | patrz niżej |
| Szczytowa | rurka 9 × ścianka 0,3 na końcu blanku, pierścień 7, wspornik tłoczony | (S)/(W) | obrót + oprawa + loft wspornika |

### Przelotki

| # | y (mm) | Rozmiar (Ø oprawy) | Wysokość osi pierścienia nad blankiem | Wkład ID | Rama | Stopka |
|---|---|---|---|---|---|---|
| 0 (zbierająca) | 880,0 | 25 | 36,0 | 15,50 | dwie nogi | 14,5 |
| 1 | 1166,2 | 16 | 22,0 | 9,92 | dwie nogi | 10,0 |
| 2 | 1415,9 | 12 | 15,5 | 7,44 | jedna noga | 8,0 |
| 3 | 1633,7 | 10 | 12,0 | 6,20 | jedna noga | 7,0 |
| 4 | 1823,6 | 8 | 9,5 | 4,96 | jedna noga | 6,0 |
| 5 | 1989,3 | 7 | 8,0 | 4,34 | jedna noga | 5,5 |
| 6 | 2133,9 | 7 | 7,5 | 4,34 | jedna noga | 5,5 |
| 7 | 2260,0 | 7 | 7,0 | 4,34 | jedna noga | 5,5 |
| szczyt | 2370,8 | 7 | (środek −3,05) | 4,34 | rurka | — |

Wszystko w tej tabeli ma status (S)/(P). Proporcje odpowiadają typowym niskim zestawom spinningowym, ale nie pochodzą z katalogu żadnego producenta.

Budowa jednej przelotki:
- **Oprawa**: pierścień z kanałem (wargi 0,16 szerokości zachodzą na czoła wkładu). Obrót profilu z zaokrąglonymi rogami, na osi Y w środku pierścienia.
- **Wkład ceramiczny**: osobna bryła o wypukłym (półokrągłym) wnętrzu.
- **Stopka i noga**: jeden pas blachy, jak w tłoczonych ramach.
  - Stopka to loft 6 przekrojów-pasm na blanku: cienka i wąska na czubku (0,14 mm), pełna przy pięcie.
  - Noga jest przedłużeniem pasa: krzywa kwadratowa, której pierwsza styczna biegnie wzdłuż blanku, odgina się do oprawy. Rama dwunożna ma dwa pasy rozchodzące się na boki oprawy pod ±40°.
  - Szerokość pasa maleje płynnie od szerokości stopki do 0,75–1,6 mm przy oprawie.
  - Wszystko jest scalone w jedną bryłę `GuideN_Frame`.
- **Omotka**: powłoka, nie pełna bryła.
  - Loft 16 przekrojów r(φ) = blank + powłoka 0,16 + grubość stopki pod nicią, z żywicznymi „ramionami” 28° po bokach stopki. Końce zwężone.
  - Odjęte są blank, stopka i początek nogi, więc nie ma przenikania.
  - Pasek ozdobny 1,2 mm na początku omotki to osobna bryła z osobnym materiałem.

### Przebieg żyłki (kontrola w `rod_build.py`)

Żyłka napięta przy prostej wędce, w płaszczyźnie YZ, od wylotu z kołowrotka do szczytówki. Liczona jest najkrótsza droga przez otwory wkładów.
- Wylot z kołowrotka przyjęty w przybliżeniu (0, 140, −62,4): góra wargi szpuli kołowrotka V0.2 na tym uchwycie. Do potwierdzenia po złożeniu z kołowrotkiem.
- Wynik: żyłka dotyka krawędzi przelotek 2, 3 i 7. Odchylenia wynoszą 0,60°, 0,13° i 0,47°, przez resztę przechodzi swobodnie. Przelotka zbierająca jest w osi żyłki (−39,1 wobec środka −40,1).
- Kontrola nie uwzględnia ugięcia ani stożka schodzenia żyłki ze szpuli. To sprawdzian układu przelotek, nie symulacja.

## Punkty montażowe (w GLB i w `<id>.json`)

| Punkt | Rama (mm) | Węzeł w GLB |
|---|---|---|
| RodRoot | (0, −330, 0) | korzeń |
| ReelMount | (0, 100, −10,25): górna powierzchnia korpusu pod stopką, tu wchodzi `ReelFoot` | korzeń |
| GripPoint | (0, 100, 0) od wersji 0.5.2: środek prawej dłoni na osi, na wysokości stopki kołowrotka. Nóżka kołowrotka wypada między palcem środkowym a serdecznym (P). Do 0.5.1 był to (0, 30, 0) | korzeń, `extras.grip` |
| RearGripPoint | środek lewej dłoni przy rzucie oburęcznym, na osi przy końcu najdalszego chwytu (0.5.2) | korzeń |
| RodBendReference | (0, 250, 0); stawy `joints_m` w JSON (11 punktów) | korzeń |
| LineGuidePoint0..7 | środki wkładów (tabela) | dziecko swojej `SegN` |
| RodTip | środek wkładu szczytowej | dziecko `Seg9` |

Drzewo GLB (sprawdzone importem w Blenderze: zgodność punktów z JSON-em do 0,0004 mm):
- korzeń `rod_spin_270_bench` (extras: generator, wersja, `section_length_m`);
- `Handle` z siatkami według materiału (`Handle_cork`, `Handle_seat`...);
- `Seg0..Seg9` na swoich stawach (translacja y = 250 + i·212 mm), siatki w układzie sekcji (`Seg3_blank`, `Seg3_metal_frame`...) i punkty przelotek;
- puste węzły punktów.

Blank jest pocięty płaszczyznami stawów, a przelotki, omotki i nasuwka należą do sekcji, w której leży ich środek. Test: każdy staw obrócony o 4° (render `glb_bent_side`). Przelotki i omotki idą za sekcjami i leżą po wklęsłej stronie łuku.

**Różnica wobec modeli Meshy:** `TackleLook.FitLength` rozciąga dziś sekcje modelu (robione na 0,3 m) do długości wędki. Sekcje fabryczne mają prawdziwą długość, więc ścieżka fabryczna musi użyć k = 1, a nie `DressRod`/`FitLength`. Patrz [UNITY_INTEGRATION.md](UNITY_INTEGRATION.md).

## Klasy materiałów (nazwy w GLB; od V0.5 z teksturami, MATERIAL_LIBRARY.md)

`blank`, `cork`, `eva`, `rubber`, `seat`, `metal_alu`, `metal_frame`, `ceramic`, `thread`, `thread_trim`, `epoxy` (klin żywicy, V0.2). Materiały PBR (splot karbonu, pory korka, anodowanie, ceramika, nić pod żywicą) powstaną w następnym etapie, po akceptacji geometrii.

## Budżety (pomiar V0.1)

- **Master**: 4,32 mln trójkątów. Teselacja 0,01 mm / 0,1 rad: obrysy bardzo gładkie, ale ramy przelotek mają po 0,3–0,4 mln, więcej niż potrzeba.
- **GLB gry**: 95,7 tys. trójkątów, 3,1 MB.
  - Teselacja 0,05 mm / 0,3 rad, drobne części 0,08 / 0,6.
  - Rękojeść 39,7 tys. (gwint 8,2 tys., korpus uchwytu 6,4 tys.), sekcje 0,2–10 tys.
  - **Budżet hero (80 tys.) przekroczony o 20 %.** Największa oszczędność: gwint ukryty pod nakrętką.
- OCC zachowuje pierwszą triangulację bryły. `rod_build.tessellate` czyści ją przed każdą teselacją, inaczej grubsza tolerancja nie działa (pomiar: torus 31,7 tys. → 1,4 tys. dopiero po wyczyszczeniu).

## V0.3: normalne, omotka, LOD z profilu
- **Normalne**: `tessellate(solid, tol, ang)` zwraca (V, T, N). N to normalna powierzchni płata w węźle UV, odwrócona dla odwróconych ścian, a zerowa zastępowana średnią ważoną polem. Długie, cienkie trójkąty OCC dawały uśrednionym normalnym odchyłki do 21°.
- **Omotka** (`whipping`):
  - wysokość i szerokość wzdłuż y to gładka górna obwiednia surowych wartości (stopka, owijany pas `cover`, klin);
  - przekrój r(φ) = blank + powłoka + h · 1/(1 + (|φ|/q)^8), gdzie q = a + bark/2 i a = (hw + 0,6 h)/r, w 144 punktach;
  - dwa lofty: nić y0..y1 i żywica y1..y_end.
- **LOD z profilu**: `lathe_part` zapisuje profil (r, y) części toczonych do `rod.profiles`. Poziom ze `lathe: {segments, tol}` buduje z niego siatkę obrotową zamiast teselować B-rep.

## V0.2: rama z pasa, uchwyt, LOD

- **Rama przelotki (P/W)**:
  - Stopka i noga to jeden tłoczony pas. Przekrój `band_section(w, t, kappa, rib)`: pas wygięty łukiem o krzywiźnie blanku (kappa = 1/(r + t/2)), z zaokrąglonymi brzegami i opcjonalnym przetłoczeniem.
  - Wygięcie zanika z wysokością (smoothstep wysokości / 1,2 mm).
  - Ścieżka pasa to jedna krzywa Béziera od środka stopki do oprawy, próbkowana równo po długości (5 + 13 przekrojów).
  - Szerokość nogi jednonożnej: od szerokości stopki do max(0,85; 0,12·rozmiar + 0,4) mm. Nogi dwunożne: 0,06·rozmiar + 0,7 mm, kąt na oprawie 52°.
  - Rama zbierająca: środnik od stopki do rozwidlenia na 62 % wychylenia, potem dwie nogi.
- **Omotka**: kończy się przed odejściem nogi. Za nią klin żywicy (`_Resin`) na szerokość pasa, opadający do zera na długości clamp(0,35·wychylenie; 0,9; 3,5) mm.
- **Uchwyt (W)**:
  - kanał pod stopkę: wycięcie poniżej wklęsłej stopki (R 13 mm), 0,6 mm pod korpusem, między ustami kapturów;
  - okno na blank od góry: y 91–111 mm, szerokość 6,5 mm, krawędzie R 0,35;
  - gwint do nakrętki + 1,5 mm.
- **LOD** (spec `lods`): każdy poziom ma
  - `game`/`game_small` (tolerancja mm, kąt rad),
  - `overrides` per część,
  - `drop` (wzorce fnmatch),
  - `proxies` (uproszczone bryły z generatora).
  Pliki `<id>_lod1..3.glb` mają tę samą hierarchię i punkty co hero. Pomiar V0.2: 75 926 / 18 149 / 7 855 / 3 058 trójkątów (V0.3: 77 293 / 17 996 / 5 821 / 1 332).

## V0.4: katalog (ROD_CATALOG.md)

Spec katalogowy (`specs/catalog/rod_<seria>_<cm>.json`, `generator_version` 0.4.0) ma ten sam układ co benchmark. Różnice:
- `blank.profile`: [[t, d mm]] z `rod_bend.solve_blank` (61 próbek). `rb()` interpoluje ten profil zamiast prawa zwężania benchmarku.
- `blank.ferrules`: lista łączeń.
  - `put_over`: nasuwka z omotką `Ferrule<i>_Whip/_WhipTrim` na żeńskiej części.
  - `put_in`: teleskop, czyli gniazdo z pierścieniem `Ferrule<i>_WhipTrim` i punktem `TeleMouth<i>`.
  - Benchmark z jednym `ferrule` czyta się jak jedna nasuwka.
- Części blanku: `Blank_Butt`/`Blank_Tip` (2 części), `Blank_One` (1), `Blank_P<i>` (3+, teleskop). Malowany szczyt (`blank.tip_paint`, długość mm) to osobny kawałek z materiałem `blank_tip`, w GLB jako sekcja `S9t`.
- `handle`: każdy odcinek (`rear_grip`, `lower_grip`, `fore_grip`) jest opcjonalny. Rękojeści: split cork/EVA, pełna, pstrągowa, jerkowa, feederowa, karpiowa skrócona i z koszulką termokurczliwą (`shrink`), matchowa, teleskopowa, surfowa.
- `guides`: rozmiary, wysokości i odstępy z presetów rodzin (`rod_catalog.GUIDES`). Przelotka, która wypada na strefę łączenia, przesuwa się poza nią (`guide_moves` w `<id>.json`).
- `materials`: kolory serii (sRGB → liniowe) nadpisują `MATERIALS` w GLB.
- `bend`, `catalog`, `game`: raport gięcia, dane katalogowe i RodData z sztywnościami przegubów. `rod_build.py` przepisuje je do `<id>.json` (`game_rod_data`).

Rama gry się nie zmienia: ButtY −330, BlankStart 250, SegmentLength = (L − 580)/10, węzły Handle i Seg0..Seg9. Uchwyt jest wspólny dla wszystkich wędek, więc blank musi przejść przez rdzeń gwintu (17,4 mm). To ogranicza najmocniejsze wędki (surf, sum: dolnik do 17,9 mm na samym końcu, pod uchwytem, 352–360 mm od końca, najwyżej 16,6 mm). Prawdziwe surfy mają grubsze dolniki i inne uchwyty, co jest zapisane w ROD_CATALOG.md jako uproszczenie.

## V0.4.1: dopasowanie budżetów (`rod_build.fit_budgets`)

Budżety ze specu (`budgets`: hero 80 tys., LOD1 20 tys., LOD2 6 tys., LOD3 1,5 tys.) są sprawdzane na każdym poziomie, a wędka w budżecie jest siatkowana dokładnie jak wcześniej. Gdy poziom przekracza budżet:
- **Co się zgrubia.** Tylko części przelotek i szczytówki (`Guide*`, `TipTop_*`). Ich tolerancja liniowa rośnie o czynnik k = 1 + m·w, a kątowa o √k (najwyżej 1,3 rad). Waga w = (odległość od środka uchwytu − 600 mm) / 600 mm, a przelotki bliżej niż 600 mm od uchwytu się nie zmieniają. W pierwszej osobie oko jest przy kołowrotku, więc wielkość przelotki na ekranie spada z jej odległością (P).
- **Pierścienie i ramy** (`*_Frame`, `*_Insert`, `TipTop_*`): zgrubiają z siłą 0,3·m i kątem do 0,9 rad, bo pełna siła robiła z nich ośmiokąty (VISUAL_QA.md, V0.4.1).
- **Dobór m.** Najmniejsze m z (0, 0,25, 0,5, 0,75, 1, 1,5, 2, 3, 4, 6), przy którym poziom mieści się w budżecie. Czynnik k jest ograniczony do 16.
- **Gdy m = 6 nie wystarcza**, części przelotek są pomijane w kolejności żywica, obszycie omotki, wkładka, omotka, rama, od najdalszej przelotki. **Szczytówka idzie na sam koniec** (V0.5: w V0.4.1 to ona odpadała pierwsza, bo leży najdalej; brak szczytówki czyta się gorzej niż brak jednej przelotki pośredniej). W praktyce zdarzyło się to tylko na LOD2, przy ramach.
- **Liczenie trójkątów.** Siatki każdego kroku są w pamięci podręcznej (`level_mesh`), więc liczba trójkątów jest dokładna, a nie szacowana.
- **Zapis.** `<id>.json` → `budget_fit`: {poziom: budżet, m, pominięte części, trójkąty}. `rod_catalog_stats.py` podaje, ile wędek przekracza budżet i ile zostało dopasowanych.

## V0.5: UV, tangenty i tekstury (`cad/rod_uv.py`)

- **Rzut.** Każdy trójkąt dostaje jeden z rzutów (wierzchołki są dzielone, gdzie rzut się zmienia):
  - owinięcie wokół osi blanku (oś +Y ramy, x = z = 0; sekcje leżą na niej): u = kąt / 2π · n, v = −y_rig / kafel; y liczone w ramie wędki, więc tekstura idzie bez skoku przez stawy sekcji;
  - płaski na (x, z), gdy |n_y| > 0,75 (denka, krawędzie kapturków); dla aluminium biegunowy (u = kąt, v = r), więc ślady toczenia są koncentryczne;
  - (r, y) dla ścianek zwróconych wzdłuż obwodu (|n·t| > 0,75: boki omotki wchodzącej na stopkę), na których owinięcie dawało krawędziom zerową długość w UV;
  - pudełkowy według głównej osi normalnej dla ram przelotek.
- **Ile kafli dookoła.** n = zaokrąglona liczba kafli wokół mediany promienia spójnego kawałka (części), więc szwu nie ma. Kawałki cieńsze niż 3/4 kafla (górne sekcje blanku, 1–3 mm) biorą swój prawdziwy ułamek kafla i mają szew po stronie −z, od przelotek. Wcześniejsze „co najmniej 1 kafel” ściskało teksturę na szczycie 6 razy (wykryte przez QA).
- **Przesunięcie.** Każdy kawałek zaczyna kafel w losowym miejscu (ziarno z id wędki i węzła), więc dwie rękojeści korkowe tej samej wędki nie pokazują tych samych pierścieni.
- **Tangenty.** Metoda Lengyela z UV, ortogonalizacja do normalnej, w = ±1 z bitangentem w stronę −v (konwencja glTF, normal mapy OpenGL).
- **Gdzie.** `rod_build.py --textures DIR` (katalog: `OUT/textures`) albo `rod_uv.py BUILDS TEX` na gotowych GLB (bez OCC). URI tekstur są względne wobec GLB.
- **Gatunki korka** (V0.5.1): spec `look.cork = {rear, lower, fore}` (gatunki: standard, flor, agglo, burl, rubber). Siatka korka w GLB to wszystkie rękojeści naraz (`Handle_cork`), więc `rod_uv.split_cork` przypisuje każdy trójkąt do rękojeści, której zakres `handle.<x>_grip.y0..y1` (mm ramy) leży najbliżej jego środka (rękojeści są rozdzielone uchwytem i blankiem, więc podział jest czysty). Gatunek „standard” zostaje materiałem `cork`, pozostałe to `cork_<gatunek>`; pierwszy gatunek zostaje w węźle, kolejne są jego dziećmi `Handle_cork_<gatunek>` w tym samym miejscu.
- **QA** (`rod_material_qa.py`): obecność plików, liczności i skończoność UV/tangentów, tangent jednostkowy i prostopadły do normalnej, rozciągnięcie tekseli na trójkąt (krawędź UV × kafel / krawędź w świecie); błąd, gdy > 1 % powierzchni siatki ma rozciągnięcie > 4×. Pomijane są otwory zwrócone do osi (wnętrze rękojeści na blanku) i drzazgi OCC (wysokość < 0,02 mm).

## Warianty z jednego specu (V0.4: zrobione dla katalogu, poza castingiem, muchą i podlodówką)

Długość i liczba sekcji, moc (średnice), akcja (q), rozmiary i wysokości przelotek, typ ramy, materiał rękojeści i jej odcinki, typ uchwytu, kolory. Dziś generator zna jedną architekturę: spinning z uchwytem rurowym dokręcanym od dołu i nasuwką. Casting, feeder (wymienne szczytówki), karp, match, bolonka, mucha, surf, teleskop i podlodowa wymagają własnych modułów `cad/rod_<typ>.py`.

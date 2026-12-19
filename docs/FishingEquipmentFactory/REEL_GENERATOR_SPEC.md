# Generator kołowrotków

Status: architektura **„przedni hamulec” (`reel_spinning`) zbudowana w wersji 0.1.0**. Pozostałe architektury są tylko opisane (patrz koniec pliku).

## Układ i jednostki

Milimetry. Układ Blendera:
- oś szpuli **+Y** (do przodu, ku szczytówce);
- **+Z** w górę (ku wędce: stopka jest na +Z);
- korbka na **−X** (lewa ręka wędkarza).

Początek układu leży w punkcie obrotu wirnika na osi szpuli. glTF: (x, z, −y) w metrach. Szczegóły w [CAD_STANDARDS.md](CAD_STANDARDS.md).

## Drzewo części (wynik budowy)

| Węzeł | Rodzaj | Ruch | Oś lokalna | Co zawiera |
|---|---|---|---|---|
| ReelRoot | pivot | — | — | cały kołowrotek |
| Body | siatka | statyczna | — | korpus (woksel + wygładzenie), kołnierz, trzon, stopa, pokrywy boczne z linią podziału, 6 śrub imbusowych, piasta korbki (−X), zakrętka z radełkiem (+X), pierścień kołnierza, przełącznik blokady wstecznej, nadruki marki i modelu |
| RotorPivot | pivot | obrót | Y | — |
| Rotor | siatka | z pivotem | — | miska z dwoma oknami, dwa ramiona do zawiasów kabłąka, nakrętka wałka |
| BailPivot | pivot (dziecko RotorPivot) | obrót 0–150° | X | — |
| Bail | siatka | z pivotem | — | drut kabłąka (półokrąg wokół przodu szpuli), kołnierze obudowy rolki, ramię kabłąka po stronie rolki, piasty zawiasów, śruby |
| Roller | siatka | obrót | własna Y = kierunek drutu | rolka z rowkiem (głębokość 0,5 mm) |
| LineExitPoint | punkt | z kabłąkiem | — | dno rowka rolki: stąd wychodzi żyłka |
| SpoolPivot | pivot | posuw wzdłuż Y (oscylacja) | Y | — |
| Spool | siatka | z pivotem | — | szpula: fartuch z 12 otworami, pusty w środku (miska wirnika wchodzi do środka), rdzeń, polerowana krawędź (osobny materiał), 6 frezów na czole, nadruk rozmiaru |
| Line | siatka | z pivotem (skala z wypełnieniem) | — | rdzeń nawoju + pasma krzyżowe (tylko w masterze) |
| DragPivot | pivot | obrót | Y | — |
| DragKnob | siatka | z pivotem | — | pokrętło hamulca z 18 żeberkami, zaślepka szczotkowana, napis „− DRAG +” |
| HandlePivot | pivot | obrót | X | — |
| Crank | siatka | z pivotem | — | piasta korbki, ramię (przekrój zaokrąglony, zwężany, odsadzony na zewnątrz), gniazdo gałki |
| KnobPivot | pivot | obrót | X | — |
| Knob | siatka | z pivotem | — | gałka typu I z EVA (owal 0,64 w poprzek), zaślepka |
| ReelFoot | punkt | — | — | środek górnej powierzchni stopki (styk z uchwytem wędki) |

## Parametry (spec JSON, benchmark `reel_spin_3000_bench`)

Wszystkie wartości są (S), czyli szacunkiem dla klasy 3000, albo (P), czyli wyborem generatora. Żadna nie jest daną producenta.

| Sekcja | Pole | Wartość | Znaczenie |
|---|---|---|---|
| gear | ratio | 5.2 | obroty wirnika na obrót korbki |
| gear | oscillation_stroke | 15.0 mm | skok szpuli na obrót korbki (S) |
| spool | lip_radius / lip_thickness / lip_taper | 24.0 / 1.6 / 0.35 | krawędź szpuli: Ø 48 mm (S), stożek nawoju 0,35 mm |
| spool | arbor_radius / line_length | 17.0 / 17.0 | rdzeń i długość nawoju (S) |
| spool | skirt_radius / skirt_length | 24.6 / 18.0 | fartuch zachodzący na miskę wirnika |
| spool | skirt_holes / skirt_hole_radius / front_face_holes | 12 / 1.9 / 6 | otwory odciążające (P) |
| drag_knob | radius / height / ribs / rib_depth | 12.5 / 13 / 18 / 0.9 | pokrętło (P) |
| line | kind / diameter / fill / pitch | braid8 / 0.16 / 0.93 / 2.4 | plecionka 8-splotowa, wypełnienie 93 %, skok nawoju |
| rotor | cup_radius / cup_length / wall | 22.6 / 16 / 1.6 | miska |
| rotor | arm_radius / pivot_y / windows | 27.6 / 31 / 2 | ramiona i zawiasy kabłąka |
| bail | wire_diameter / apex_y / apex_radius / open_angle_deg | 2.2 / 39.5 / 28.2 / 150 | drut Ø 2,2 mm; wierzchołek łuku przed krawędzią szpuli |
| roller | radius / length / groove_depth | 3.2 / 6.4 / 0.5 | rolka |
| body | width / bevel / collar_radius / crank_axis | 27 / 5 / 13.5 / (−24, −15) | korpus; oś korbki (y, z) |
| stem | height / foot_length / foot_width / foot_thickness / foot_y | 72 / 62 / 18 / 2.8 / −15 | trzon i stopka (stopka wygięta pod uchwyt Ø 44 mm) |
| crank | arm_length / knob_length / folding | 52 / 30 / true | ramię korbki i gałka |

Wynik benchmarku (master): bryła 89 × 110 × 124 mm (X × Y × Z), 909 tys. trójkątów. Liczby części są w [PERFORMANCE_REPORT.md](PERFORMANCE_REPORT.md).

## Biblioteka mikrodetali (dziś)

- `screw_head`: łeb z gniazdem imbusowym wyciętym booleanem.
- Radełka i żeberka: modulacja promienia tokarki `rmod(theta, axial, r)`. Profil trzeba zagęścić (`resample`), bo inaczej wzór nie ma na czym się odbić; to był błąd v0.1-rc, patrz VISUAL_QA.
- Otwory i frezy: booleany z wyciętymi bryłami.
- Nadruki: krzywe tekstu na geometrii (`text_mesh`), grubość 0,03 mm.

## Pozostałe architektury (do zrobienia, tylko opis)

- **Tylny hamulec:** pokrętło z tyłu korpusu, szpula bez pokrętła (zaślepka), dłuższy korpus.
- **Wolny bieg:** dźwignia na tyle, drugie pokrętło, większa szpula Ø 55–60 mm (S).
- **Big pit:** stożkowa szpula 65–72 mm, długi skok 30–35 mm, składana korbka z dużą gałką.
- **Multiplikator niskoprofilowy:** szpula w poprzek, prowadnik żyłki na ślimaku (ruch posuwisty sprzężony z korbką), hamulec gwiazdowy, przycisk sprzęgła, korbka podwójna.
- **Multiplikator okrągły:** okrągłe pokrywy, klips przycisku.

Każda z nich będzie osobnym modułem `efactory/reel_<arch>.py` z tym samym drzewem pivotów, tam gdzie część istnieje.

## V0.2 (`cad/reel_front.py`, spec `reel_spin_3000_v02.json`)

Układ: mm, oś szpuli +Y (do przodu), +Z w stronę stopki, korbka po stronie −X, początek układu na pivocie rotora. Stacje szpuli przy połowie skoku oscylacji: fartuch y 12–22, tylna warga 22–23,6, przestrzeń nawoju 23,6–40,6, przednia warga do 43,4, pokrętło 43,5–54,5.

| Parametr nawoju (parts.json `_winding`) | Wartość | Status |
|---|---|---|
| CoreRadius | 18,0 mm (z przodu 17,65: WindingTaper 0,35) | (S) |
| MaxWindingRadius | 23,0 mm (warga 24,0 − FrontLipClearance 1,0) | (S) |
| WindingWidth | 14,4 mm (między zboczami warg, y 24,9–39,3) | (S) |
| FrontLipClearance / RearLipClearance | 1,0 / 1,0 mm | (P) |
| LineCapacity | 404 m × 0,16 mm (k 0,85) | wyliczone |

Części i pivoty: Body, CoverL i CoverR (ReelRoot); Spool (SpoolPivot); DragKnob (DragPivot); Rotor (RotorPivot); Bail i Roller (BailPivot); Crank (HandlePivot); Knob (KnobPivot). Punkty: `_points` w parts.json.

## V0.4.1 (spec `reel_spin_3000_v041.json`)

Nowe klucze `body.housing` (bez nich skrzynia jest jak w V0.4):
- `rear_top` {`from_y`, `drop`, `p`}: od `from_y` grzbiet schodzi o `drop` do ogona ćwiartką superelipsy o wykładniku `p` (zastępuje `tail_drop`);
- `tail_height`: wysokość czoła ogona; tył (`back_p`) dochodzi do jego dolnej krawędzi (`top_z` + `drop` + `tail_height`);
- `side_bulge`: wybrzuszenie boków w rzucie (parabola, mm na środku długości).

## V0.4 (`cad/reel_front.py`, spec `reel_spin_3000_v04.json`)

Ten sam układ, te same części i pivoty co V0.3. Zmienia się skrzynia, szyjka i stopka.

**Skrzynia** (`body.housing.kind = "loft"`; bez tego klucza generator buduje skrzynię V0.3 z trzech pryzmatów):
- jeden loft przez przekroje prostopadłe do osi szpuli, od `front_y` 1,2 do `tail_y` −44;
- przekrój to dwie połówki superelipsy na wspólnej osi: górna o wykładniku `n_top` 3,2 (wypukły grzbiet), dolna `n_bot` 3,4; pod podkładką szyjki dolny wykładnik rośnie do `n_pad` 6 (płaskie dno, na którym stoi nasada szyjki);
- połówki łączą się w wierzchołkach bocznych, gdzie obie mają zerową krzywiznę, a każde złącze splajnów ma wspólną styczną (`shapes.closed_splines_g1`), więc przekrój jest G1 wszędzie i G2 w złączach;
- szerokość: `width`/2 = 15 z przodu, zwęża się do `tail_half` 11,5 (smootherstep, C2);
- grzbiet: `top_z` −25, opada o `tail_drop` 1,5 ku ogonowi; `top_depth` 17 to wysokość górnej połówki;
- dół: `pad` [−27, 0, 24]; przód podnosi się łukiem o `front_lift` 5; tył idzie od podkładki do ogona ćwiartką superelipsy o wykładniku `back_p` 1,3 (2 = ćwiartka elipsy, pudełkowy tył) z gładkim minimum wysokości `tail_height` 9 mm;
- zaokrąglenia przodu (`fillets.front` 1,2) i ogona (`fillets.tail_tip` 2,0) są wbudowane w loft: ostatnie przekroje kurczą się po ćwiartce okręgu;
- `stations` 22 przekroje plus po 7 na każde zaokrąglenie.

**Płyta boczna**: kieszeń ma dno równoległe do skóry (skóra pomniejszona o `pocket_depth` 0,9), płyta to skorupa od dna kieszeni do skóry powiększonej o `cover_proud` 0,7; gniazda wkrętów i pokrywka łożyska są ustawione wzdłuż normalnej skóry (`side_point`). Dolny wkręt przeniesiony na (−12,0; 8,6), bo na zakrzywionej płycie jego gniazdo ocierało o pierścień pokrywki.

**Szyjka i stopka**: `bow` −3 (punkt kontrolny grzbietu szyjki za podkładką: noga najpierw ugina się do tyłu, potem do przodu), `half_width` 3,9, `half_length` 8,0; stopka `foot_length` 52, `foot_width` 12, `foot_y` 5.

## V0.3 (`cad/reel_front.py`, spec `reel_spin_3000_v03.json`)

Ten sam układ co V0.2. Zmiany w specu:
- rotor: `cup_length` 13, `back_y` 1,6, `boss_inner` 26,8, `recess_depth` 1,0;
- spool: `skirt_length` 8,5;
- bail: `lean` 14, `open_angle_deg` 130, kierunek otwierania −1 (`_points.BailOpenSign`);
- roller: `ahead` 9,6, `offset` 5,0, `seat_over` 0,3;
- drag_knob: `radius` 14,2.

Nawój bez zmian: CoreRadius 18, MaxWindingRadius 23, WindingWidth 14,4, LineCapacity 404 m × 0,16 mm. Przekrój: `cad/section_drawing.py` → renders/reel_spin_3000_v0.3_spool_section.png.

Części i pivoty:
- ReelRoot: Body, SidePlate, RearProtector, Screws;
- SpoolPivot: Spool, LineClip, Line_025..100;
- DragPivot: DragKnob;
- RotorPivot: Rotor;
- BailPivot: BailArm, Roller, BailWire, BailHolder, BailScrews;
- HandlePivot: Crank;
- KnobPivot: Knob.

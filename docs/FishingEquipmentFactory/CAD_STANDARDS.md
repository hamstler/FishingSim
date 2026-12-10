# Standardy CAD

## Jednostki i układy

- Spec i kod generatora: **milimetry**. Blender: metry (`geo.MM = 0.001`), bez skali obiektów (transformacje są wypalane w siatki).
- Kołowrotek (Blender): oś szpuli +Y do przodu, +Z w górę ku wędce (stopka na +Z), korbka na −X, początek w punkcie obrotu wirnika.
- Eksport glTF (+Y w górę): punkt Blendera (x, y, z) ma w glTF współrzędne (x, z, −y). Oś szpuli to −Z glTF, stopka na +Y glTF. Import do Unity przez glTFast odbija x (patrz `Fishing.M()`).
- Kąty w specu w stopniach, w kodzie w radianach.

## Status wymiaru (obowiązkowy w dokumentacji)

| Znak | Znaczenie |
|---|---|
| (D) | potwierdzony: z rysunku, pomiaru lub normy, ze źródłem |
| (S) | szacowany z typowych konstrukcji danej klasy, bez źródła produktu |
| (P) | wybrany proceduralnie przez generator (estetyka, wykonalność) |
| (W) | własny projekt: kształt bez odpowiednika, np. obrys korpusu |

W benchmarku v0.1 nie ma żadnych wymiarów (D). Spec ma pole `dimension_status`, które to mówi wprost. Nie przepisujemy danych z kart produktów ani z modeli cudzych firm.

## Nazewnictwo

- Pivoty: `<Część>Pivot` (RotorPivot, BailPivot, SpoolPivot, DragPivot, HandlePivot, KnobPivot), korzeń `ReelRoot` lub `RodRoot`.
- Siatki części: nazwa części (Body, Rotor, Bail, Roller, Spool, Line, DragKnob, Crank, Knob).
- Punkty bez siatki: ReelFoot, LineExitPoint, ReelMount, GripPoint, RodTip, LineGuidePoint<i>.
- Materiały: `<Część>_<Wykończenie>` (Body_GraphiteSatin, Spool_Anodized, Spool_PolishedLip, Bail_Titanium...).
- Spec: `<rodzaj>_<kategoria>_<rozmiar>_<seria>`, np. `reel_spin_3000_bench`.

## Jakość geometrii

- Krzywizny: tokarki 96–192 segmenty na obrót (szpula 192, pokrętło 18 żeberek × 14), łuki zaokrągleń 4–10 kroków. Gładkie obrysy przez spline Catmulla-Roma i równomierny resampling co 0,7 mm.
- Zaokrąglenia złożonych brył (korpus + trzon + kołnierz) przez remesh wokselowy 0,16 mm i wygładzanie Laplace'a z zachowaniem objętości, potem decymacja 0,35 w masterze.
- Ostre krawędzie przez kąt (`set_smooth`: 35–60°), bez fałszywego cieniowania na ściankach.
- Linie podziału pokryw: osobne bryły wysunięte o 1,1 mm z fazą 0,7 mm, nie malowane rowki.
- Zakazane: skalowanie jednej bryły na inne rozmiary, płaski walec zamiast nawoju, malowane śruby, tekstury z cudzych modeli lub zdjęć produktów.

## Marki i oznaczenia

Tylko marki wymyślone w projekcie (Ostoja, Kaminari, Borealis, Ironwood, Hokuto, Fjordline). Nie mogą przypominać prawdziwych znaków. Krój pisma: dziś wbudowany font obiektów tekstowych Blendera („Bfont”). Nie sprawdziłem jeszcze jego licencji w Blenderze 5.3. Przed wydaniem trzeba to sprawdzić albo podać własny font OFL w specu; patrz [LICENSES.md](LICENSES.md).

## V0.2: technologia według części (`tools/equipment_factory/cad/`)

Rdzeń: build123d 0.14 na OpenCASCADE (B-rep, NURBS/B-spline). Teselacja: `shape.tessellate(0.012 mm, 0.12 rad)` w `cad/glb.py`.

| Część | Metoda | Uwagi |
|---|---|---|
| skrzynia | loft (ruled=False) przez 7 przekrojów bocznych | obrys: proste i łuki o zadanych promieniach, wygładzone w stronę G2; przekroje boczne to odsunięcia zmienne w płaszczyźnie (transformata odległości OpenCV: nie pętlą się jak odsunięcie po normalnych) |
| szyjka | loft 8 przekrojów-profili | przekroje z gładkich funkcji parametru u (krzywa Béziera, rozszerzenia exp), żadnych ręcznych tabel (te dawały fale) |
| stopka | pryzmat soczewki ∩ walec dolny − walec siedziska ∩ walec odchudzający | zaokrąglenia OCC tylko tam, gdzie się udają (`fillet_each`, raport) |
| pokrywy | loft od obrysu do kopuły (zwężanie ku środkowi obrysu) | osobne bryły, szczelina 0,45 mm |
| szpula, pokrętło, miska rotora, piasty, rolka, gałka | obrót profilu: łamana z zaokrągleniami łukami, przepróbkowana co 0,3 mm, 4 otwarte odcinki spline | **nigdy okresowy spline w bryłach** (zła objętość, zepsute booleany) |
| ramiona rotora, dźwignie kabłąka, ramię korbki | loft przekrojów prostopadłych do krzywej Béziera (`loft_along`) | |
| drut kabłąka | przeciągnięcie koła po spline | bryła nieważna w OCC (V0.3) |

Zasady: transformacji nie zostawiamy w `Location` przy eksporcie (zapis globalny), a w clay normalne liczy Blender po spawaniu. Booleany prymitywów to tylko otwory i rowki (otwory fartucha, rowki pokrętła), nigdy główne kształty.

## V0.4: skrzynia jako jedna powierzchnia

- Gładki korpus budujemy loftem przez przekroje, nie przecięciem pryzmatów z filetami. Przekrój z połówek superelipsy łączymy w wierzchołkach, gdzie krzywizna jest zerowa, a złącza splajnów mają wspólną styczną (`closed_splines_g1`). Zwykłe `closed_splines` zostawiały złącza G0 i loft niósł cztery słabe przełamania przez całą długość.
- Zaokrąglenia krawędzi loftu (czoło, ogon) robimy w samym lofcie: ostatnie przekroje kurczą się po ćwiartce okręgu. Filet OCC na krawędziach czoła B-spline'owego loftu się nie udawał i trwał minutami.
- Każdy przekrój musi mieć wysokość większą niż dwa promienie zaokrąglenia, inaczej loft się składa (samoprzecięcie) i booleany zwracają pusty kształt. Minimum wysokości dajemy gładko (`(d⁴ + h⁴)^¼`), bez załamania.
- Elementy na krzywej skórze (kieszenie, płyty, gniazda wkrętów) liczymy od tej samej skóry: kieszeń = skóra minus skóra pomniejszona, płyta = skóra powiększona minus skóra pomniejszona, wkręty wzdłuż normalnej z równania przekroju.

## V0.3: precyzyjna powierzchnia (hard surface)

Generator: `cad/reel_front.py` + `specs/reel_spin_3000_v03.json`. Pomocnicze funkcje: `cad/shapes.py`. V0.2 zostaje w tagu `factory-reel-v0.2`.

**Zasada:** każde zaokrąglenie ma własny promień, przypisany do roli krawędzi. Nie ma globalnego wygładzania ani „jednego promienia wszędzie”.

| Rola krawędzi | Jak powstaje | Promień (mm) |
|---|---|---|
| przejście góry skrzyni w fazę | dokładny łuk 2D w obrysie (`rounded_segs`), wyciągnięty w pryzmat | 2,6 |
| linia charakteru (faza → płaski bok) | łuk 2D | 1,2 |
| ostrze ogona | łuk 2D | 1,6 |
| krawędzie przecięcia trzech rzutów skrzyni | filet 3D przez surowe `BRepFilletAPI_MakeFillet` (`occ_fillet`) | 0,7 |
| podział korpus / osłona tylna / płyta boczna | prawdziwa szczelina 0,25 + kieszeń 0,9 w boku | filet 0,25 na krawędzi kieszeni |
| płyta boczna (wystaje 0,7) | obrys z łukami 3,2, odsunięty o szczelinę | 0,55 na krawędzi zewnętrznej |
| szyjka przy skrzyni i przy stopce | rozszerzenie wbudowane w loft (ćwierćokrąg, ok. 20° do podkładki) | 2,2 / 2,6 |
| stopka: spód / siedzisko | jeden wspólny filet OCC na samej stopce, przed złączeniem | 0,75 / 0,5 |
| rotor: stopnie miski, wręby | łuki w profilu tokarki | 0,1–2,6 |
| szpula: koronka przedniej wargi (linia zsuwa się z pełnego łuku) | łuk w profilu | 1,25 |
| szpula: stopień czoła (toczony, ostry) | łuk w profilu | 0,2 |
| szpula: rowki toczone fartucha i czoła | łuki w profilu | 0,05 |
| otwory fartucha (frezowane) | filet OCC na krawędziach otworów | 0,2 |
| radełko pokrętła hamulca | obrys 2D zębatki: podstawa rowka i krawędź grzbietu to dokładne łuki, wyciągnięte wzdłuż osi | rowek 0,45, grzbiet 0,22, wybieg rowka ostry (jak po skrawaniu) |
| kabłąk: płyta dźwigni / uchwyt | filety OCC po klasach krawędzi | 0,6 (zewn.) / 0,35 (wewn.) |

**Ciągłość:** łuki styczne do prostych i filety OCC dają ciągłość G1. G2 (ciągłość krzywizny) mają tylko lofty B-spline: szyjka, ramiona rotora, ramię korbki, gałka, drut kabłąka. Nie twierdzimy, że promienie łukowe są G2. Pasy zebry pokazują załamanie odbicia na każdym przejściu G1 i tak ma być przy obróbce skrawaniem.

**Normalne:** GLB niesie normalne policzone z powierzchni B-rep (`BRepLib_ToolTriangulatedShape.ComputeNormals_s`), a nie uśrednione z trójkątów. To dokładniejsze niż „weighted normals” z modelowania siatkowego: płaskie ściany mają normalną ściany, filety normalną filetu, a na krawędziach ścian nie ma rozmycia. Clay V0.3 (`--normals occ`) ich nie przelicza. Zamrożone GLB V0.2 renderujemy z `--normals weld`.

**Ograniczenia OCC, których się trzymamy:**
- `fillet()` z build123d zawodzi na wynikach booleanów (topo_parent). Ten sam filet przez surowe `BRepFilletAPI_MakeFillet` działa, więc wszędzie jest `occ_fillet`.
- Zachłanny filet wieloma `Build()` kończył się segfaultem, więc go nie używamy.
- Filety między loftem B-spline a ścianami płaskimi zawodzą również w surowym OCC. Rozszerzenie szyjki jest więc częścią loftu, a na styku zostaje ok. 20° bez filetu (raport `housing_sharp_left`).
- Nie wolno obracać ani wyciągać okresowych B-spline'ów.
- Drut kabłąka to loft okręgów prostopadłych do spline'a (`tube_loft`), a nie sweep. Sweep dawał bryłę nieważną.
- `one_solid` ostrzega, gdy boolean zostawia rozłączne bryły. Dzięki temu w V0.3 wykryto zgubiony mostek rolki.

**Kontrola:** `cad/interference.py` sprawdza na B-rep wspólną objętość par części w ruchu: oscylacja szpuli × obrót rotora, obrót rotora × korpus, otwieranie kabłąka 0…open_angle × szpula na obu końcach skoku, obrót korbki × korpus. Podaje też luzy spoczynkowe. `cad/section_drawing.py` rysuje wymiarowany przekrój szpuli z tego samego profilu, z którego tokarka robi bryłę. `cad/silhouette_fit.py` dopasowuje sylwetkę do zdjęcia (IoU, Chamfer).
## Wędki: technologia według części (`cad/rod_spin.py`)

Jednostki: mm w ramie RodRig (blank wzdłuż +Y, dolnik y = −330, przelotki po −Z). GLB w metrach bez obrotu osi (rama RodRig = rama glTF).

| Część | Metoda | Uwagi |
|---|---|---|
| blank, korki, zaślepka, kapsel, pierścienie, korpus uchwytu, nakrętka | obrót profilu (krawędzie L/S obracane wokół Y), końce zaokrąglone ćwiartką elipsy | otwór po profilu blanku (dokładne pasowanie) |
| gwint | trapez 60° przeciągany po `Helix` (Frenet) | ukryty pod nakrętką w większości: kandydat do odchudzenia |
| rowki nakrętki | walce-frezy tarczowe R ≈ 87 mm | frezy kuliste dawały bryły nieważne |
| kaptury | loft koło → „jajo” (wykładnik 2,6), minus otwór i szczelina stopki (pas między łukami R 13 i R 16,2) | zaokrąglenia OCC wylotu i tyłu |
| rama przelotki | stopka: loft 6 przekrojów-pasm; noga: ten sam pas wzdłuż krzywej Béziera (`loft_along`), pierwsza styczna wzdłuż blanku | jedna bryła po fuzji z oprawą |
| oprawa i wkład | obrót profilu na osi przelotki (oprawa z kanałem i wargami, wkład z półokrągłym wnętrzem) | |
| omotka | loft 16 przekrojów r(φ) = blank + powłoka + garb stopki z ramionami żywicy, minus blank, stopka i nogi | podział na pasek ozdobny i główną część pudełkiem |
| cięcie na sekcje | blank ∩ pudełka między płaszczyznami stawów | części przypisane do sekcji według środka |

Teselacja: zawsze `BRepTools.Clean_s` przed `tessellate` (OCC trzyma pierwszą triangulację). Master 0,01 mm / 0,1 rad, gra 0,05 / 0,3, drobne części 0,08 / 0,6.

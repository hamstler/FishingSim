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

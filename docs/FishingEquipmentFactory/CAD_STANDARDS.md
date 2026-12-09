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

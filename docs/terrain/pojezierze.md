# pojezierze: teren 1:1

Pierwowzór: Jezioro Inari, szkiery koło Ukonsaari, Finlandia. Wycinek 2400 × 1700 m (EPSG:3067, W 506817, S 7647950, E 509217, N 7649650), 1 m = 1 jednostka gry (siatka gry co 2 m), poziom wody 117.50 m n.p.m. = 0. Pomost gracza w EPSG:3067 (508017, 7649068).

## Co jest zmierzone, a co szacowane

- Ląd: Copernicus DEM 30 m (model powierzchni z koronami drzew): wygładzony, brzegi łagodzone do spadku 0.35 m/m przy wodzie.
- Linia brzegu: woda z ESA WorldCover 10 m, wygładzona.
- Dno: **szacowane** (brak otwartych danych sonarowych). Inari ma do 92 m; między wyspami w wycinku do ok. 35 m. Stok przybrzeżny: 2/3 głębokości po ok. 50 m od brzegu, płycizny przy wyspach. Najgłębsze miejsce w modelu: 35.0 m.
- Las, mokradła i piasek: z ESA WorldCover 10 m i odległości od brzegu.
- Obiekty łowiska (skałki, pomosty, mostek, grobla) ustawione automatycznie tam, gdzie pasuje brzeg: rocks,33,-62, rocks,-72,-5, rocks,72,-38.

## Źródła

- Model terenu: Copernicus DEM GLO-30, © DLR e.V. 2010-2014 i © Airbus Defence and Space GmbH 2014-2018, w ramach programu Copernicus UE i ESA: https://spacedata.copernicus.eu/collections/copernicus-digital-elevation-model (licencja Copernicus DEM (wolne użycie, także komercyjne, z podaniem źródła))
- Pokrycie terenu: ESA WorldCover 10 m 2021 v200 (© ESA WorldCover project 2021, dane Copernicus Sentinel): https://esa-worldcover.org (CC BY 4.0)
- Lake Inari: głębokość: https://en.wikipedia.org/wiki/Lake_Inari (wiedza ogólna, do oszacowania dna)

Zmiany względem danych źródłowych: przycięcie, przeskalowanie do siatki 1 m, wygładzenie, połączenie z szacowanym dnem.

## Village fit

`tools/terrain/fit_village.py`: pojezierze: turned +70 deg, moved (-4, +56) m; buildings off dry level ground 3 -> 0 of 6; score 1231 -> 2.

# jezioro_brzosz: teren 1:1

Pierwowzór: Loch Lomond przy Rowardennan, Szkocja. Wycinek 1700 × 2400 m (EPSG:27700, W 234692, S 695546, E 236392, N 697946), 1 m = 1 jednostka gry (siatka gry co 2 m), poziom wody 7.00 m n.p.m. = 0. Pomost gracza w EPSG:27700 (234916, 696932).

## Co jest zmierzone, a co szacowane

- Ląd: Copernicus DEM 30 m (model powierzchni z koronami drzew): wygładzony, brzegi łagodzone do spadku 0.50 m/m przy wodzie.
- Linia brzegu: woda z ESA WorldCover 10 m, wygładzona.
- Dno: **szacowane** (brak otwartych danych sonarowych). Południowa część płytka (do ok. 20 m), północna wąska i głęboka (do 190 m); w wycinku do 70 m. Stok przybrzeżny: 2/3 głębokości po ok. 60 m od brzegu, płycizny przy wyspach. Najgłębsze miejsce w modelu: 70.0 m.
- Las, mokradła i piasek: z ESA WorldCover 10 m i odległości od brzegu.
- Obiekty łowiska (skałki, pomosty, mostek, grobla) ustawione automatycznie tam, gdzie pasuje brzeg: rocks,-17,-69.

## Źródła

- Model terenu: Copernicus DEM GLO-30, © DLR e.V. 2010-2014 i © Airbus Defence and Space GmbH 2014-2018, w ramach programu Copernicus UE i ESA: https://spacedata.copernicus.eu/collections/copernicus-digital-elevation-model (licencja Copernicus DEM (wolne użycie, także komercyjne, z podaniem źródła))
- Pokrycie terenu: ESA WorldCover 10 m 2021 v200 (© ESA WorldCover project 2021, dane Copernicus Sentinel): https://esa-worldcover.org (CC BY 4.0)
- Loch Lomond: głębokość: https://en.wikipedia.org/wiki/Loch_Lomond (wiedza ogólna, do oszacowania dna)

Zmiany względem danych źródłowych: przycięcie, przeskalowanie do siatki 1 m, wygładzenie, połączenie z szacowanym dnem.

## Village fit

`tools/terrain/fit_village.py`: jezioro_brzosz: turned +64 deg, moved (-66, +70) m; buildings off dry level ground 4 -> 0 of 6; score 2093 -> 12.

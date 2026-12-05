# wyrobisko: teren 1:1

Pierwowzór: Jezioro Garda przy Punta San Vigilio, Włochy. Wycinek 2400 × 1700 m (EPSG:32632, W 631037, S 5047932, E 633437, N 5049632), 1 m = 1 jednostka gry (siatka gry co 2 m), poziom wody 64.50 m n.p.m. = 0. Pomost gracza w EPSG:32632 (632305, 5048496).

## Co jest zmierzone, a co szacowane

- Ląd: Copernicus DEM 30 m (model powierzchni z koronami drzew): wygładzony, brzegi łagodzone do spadku 0.60 m/m przy wodzie.
- Linia brzegu: woda z ESA WorldCover 10 m, wygładzona.
- Dno: **szacowane** (brak otwartych danych sonarowych). Garda ma do 346 m; przy wschodnim brzegu koło San Vigilio do ok. 90 m w wycinku, szybki spadek za żwirem. Stok przybrzeżny: 2/3 głębokości po ok. 70 m od brzegu, płycizny przy wyspach. Najgłębsze miejsce w modelu: 90.0 m.
- Las, mokradła i piasek: z ESA WorldCover 10 m i odległości od brzegu.
- Obiekty łowiska (skałki, pomosty, mostek, grobla) ustawione automatycznie tam, gdzie pasuje brzeg: rocks,-62,33, rocks,55,-45, platforms,-17,36.

## Źródła

- Model terenu: Copernicus DEM GLO-30, © DLR e.V. 2010-2014 i © Airbus Defence and Space GmbH 2014-2018, w ramach programu Copernicus UE i ESA: https://spacedata.copernicus.eu/collections/copernicus-digital-elevation-model (licencja Copernicus DEM (wolne użycie, także komercyjne, z podaniem źródła))
- Pokrycie terenu: ESA WorldCover 10 m 2021 v200 (© ESA WorldCover project 2021, dane Copernicus Sentinel): https://esa-worldcover.org (CC BY 4.0)
- Lake Garda: głębokość: https://en.wikipedia.org/wiki/Lake_Garda (wiedza ogólna, do oszacowania dna)

Zmiany względem danych źródłowych: przycięcie, przeskalowanie do siatki 1 m, wygładzenie, połączenie z szacowanym dnem.

## Village fit

`tools/terrain/fit_village.py`: wyrobisko: turned +14 deg, moved (+58, +126) m; buildings off dry level ground 1 -> 0 of 6; score 4247 -> 9.

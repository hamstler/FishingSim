# rozlewisko: teren 1:1

Pierwowzór: Yellowstone Lake, West Thumb, Wyoming, USA. Wycinek 2400 × 1700 m (EPSG:26912, W 533836, S 4916101, E 536236, N 4917801), 1 m = 1 jednostka gry (siatka gry co 2 m), poziom wody 2357.00 m n.p.m. = 0. Pomost gracza w EPSG:26912 (534728, 4916969).

## Co jest zmierzone, a co szacowane

- Ląd: Copernicus DEM 30 m (model powierzchni z koronami drzew): wygładzony, brzegi łagodzone do spadku 0.35 m/m przy wodzie.
- Linia brzegu: woda z ESA WorldCover 10 m, wygładzona.
- Dno: **szacowane** (brak otwartych danych sonarowych). West Thumb to kaldera do ok. 53 m; w wycinku do 50 m. Stok przybrzeżny: 2/3 głębokości po ok. 70 m od brzegu, płycizny przy wyspach. Najgłębsze miejsce w modelu: 50.0 m.
- Las, mokradła i piasek: z ESA WorldCover 10 m i odległości od brzegu.
- Obiekty łowiska (skałki, pomosty, mostek, grobla) ustawione automatycznie tam, gdzie pasuje brzeg: rocks,17,68, platforms,-1,23.

## Źródła

- Model terenu: Copernicus DEM GLO-30, © DLR e.V. 2010-2014 i © Airbus Defence and Space GmbH 2014-2018, w ramach programu Copernicus UE i ESA: https://spacedata.copernicus.eu/collections/copernicus-digital-elevation-model (licencja Copernicus DEM (wolne użycie, także komercyjne, z podaniem źródła))
- Pokrycie terenu: ESA WorldCover 10 m 2021 v200 (© ESA WorldCover project 2021, dane Copernicus Sentinel): https://esa-worldcover.org (CC BY 4.0)
- Yellowstone Lake, West Thumb: https://www.nps.gov/yell/learn/nature/yellowstone-lake.htm (wiedza ogólna, do oszacowania dna)

Zmiany względem danych źródłowych: przycięcie, przeskalowanie do siatki 1 m, wygładzenie, połączenie z szacowanym dnem.

## Village fit

`tools/terrain/fit_village.py`: rozlewisko: turned -54 deg, moved (-84, -6) m; buildings off dry level ground 3 -> 0 of 6; score 3216 -> 4.

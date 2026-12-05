# starorzecze: teren 1:1

Pierwowzór: Upper Lough Erne, wyspy przy zamku Crom, Irlandia Północna. Wycinek 2400 × 1700 m (EPSG:2157, W 634713, S 823849, E 637113, N 825549), 1 m = 1 jednostka gry (siatka gry co 2 m), poziom wody 42.50 m n.p.m. = 0. Pomost gracza w EPSG:2157 (636077, 824987).

## Co jest zmierzone, a co szacowane

- Ląd: Copernicus DEM 30 m (model powierzchni z koronami drzew): wygładzony, brzegi łagodzone do spadku 0.25 m/m przy wodzie.
- Linia brzegu: woda z ESA WorldCover 10 m, wygładzona.
- Dno: **szacowane** (brak otwartych danych sonarowych). Upper Lough Erne jest płytkie (średnio ok. 2,3 m); kanały między wyspami do kilku metrów. Stok przybrzeżny: 2/3 głębokości po ok. 45 m od brzegu, płycizny przy wyspach. Najgłębsze miejsce w modelu: 6.0 m.
- Las, mokradła i piasek: z ESA WorldCover 10 m i odległości od brzegu.
- Obiekty łowiska (skałki, pomosty, mostek, grobla) ustawione automatycznie tam, gdzie pasuje brzeg: stilthouse,-35,20.

## Źródła

- Model terenu: Copernicus DEM GLO-30, © DLR e.V. 2010-2014 i © Airbus Defence and Space GmbH 2014-2018, w ramach programu Copernicus UE i ESA: https://spacedata.copernicus.eu/collections/copernicus-digital-elevation-model (licencja Copernicus DEM (wolne użycie, także komercyjne, z podaniem źródła))
- Pokrycie terenu: ESA WorldCover 10 m 2021 v200 (© ESA WorldCover project 2021, dane Copernicus Sentinel): https://esa-worldcover.org (CC BY 4.0)
- Upper Lough Erne: głębokość: https://en.wikipedia.org/wiki/Lough_Erne (wiedza ogólna, do oszacowania dna)

Zmiany względem danych źródłowych: przycięcie, przeskalowanie do siatki 1 m, wygładzenie, połączenie z szacowanym dnem.

## Village fit

`tools/terrain/fit_village.py`: starorzecze: turned +50 deg, moved (+22, +46) m; buildings off dry level ground 3 -> 0 of 6; score 1241 -> 2.

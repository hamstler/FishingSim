# gory: teren 1:1

Pierwowzór: Lake Rotoiti, Kerr Bay i West Bay, Nelson Lakes, Nowa Zelandia. Wycinek 1700 × 2400 m (EPSG:2193, W 1585695, S 5369551, E 1587395, N 5371951), 1 m = 1 jednostka gry (siatka gry co 2 m), poziom wody 618.00 m n.p.m. = 0. Pomost gracza w EPSG:2193 (1586709, 5370949).

## Co jest zmierzone, a co szacowane

- Ląd: Copernicus DEM 30 m (model powierzchni z koronami drzew): wygładzony, brzegi łagodzone do spadku 0.60 m/m przy wodzie.
- Linia brzegu: woda z ESA WorldCover 10 m, wygładzona.
- Dno: **szacowane** (brak otwartych danych sonarowych). Rynna polodowcowa do 82 m; w północnej części wycinka do ok. 60 m, strome stoki. Stok przybrzeżny: 2/3 głębokości po ok. 55 m od brzegu, płycizny przy wyspach. Najgłębsze miejsce w modelu: 60.0 m.
- Las, mokradła i piasek: z ESA WorldCover 10 m i odległości od brzegu.
- Obiekty łowiska (skałki, pomosty, mostek, grobla) ustawione automatycznie tam, gdzie pasuje brzeg: rocks,-27,-66, rocks,3,72.

## Źródła

- Model terenu: Copernicus DEM GLO-30, © DLR e.V. 2010-2014 i © Airbus Defence and Space GmbH 2014-2018, w ramach programu Copernicus UE i ESA: https://spacedata.copernicus.eu/collections/copernicus-digital-elevation-model (licencja Copernicus DEM (wolne użycie, także komercyjne, z podaniem źródła))
- Pokrycie terenu: ESA WorldCover 10 m 2021 v200 (© ESA WorldCover project 2021, dane Copernicus Sentinel): https://esa-worldcover.org (CC BY 4.0)
- Lake Rotoiti (Nelson Lakes): głębokość: https://en.wikipedia.org/wiki/Lake_Rotoiti_(Tasman) (wiedza ogólna, do oszacowania dna)

Zmiany względem danych źródłowych: przycięcie, przeskalowanie do siatki 1 m, wygładzenie, połączenie z szacowanym dnem.

## Village fit

`tools/terrain/fit_village.py`: gory: turned +40 deg, moved (-162, +34) m; buildings off dry level ground 21 -> 0 of 31; score 16528 -> 34.

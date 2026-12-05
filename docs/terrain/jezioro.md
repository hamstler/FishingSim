# jezioro: teren 1:1

Pierwowzór: Lake Bled (Blejsko jezero), Slovenija. Wycinek 2600 × 1450 m (EPSG:3794, W 428850, S 135750, E 431450, N 137200), 1 m = 1 jednostka gry (siatka gry co 2 m), poziom wody 475.91 m n.p.m. = 0. Pomost gracza w EPSG:3794 (430160, 136762).

## Co jest zmierzone, a co szacowane

- Ląd: zmierzony: 77 % wycinka z LiDAR 1 m, reszta z Copernicus DEM 30 m (model powierzchni: wygładzony, dopasowany wysokością).
- Linia brzegu: woda z ESA WorldCover 10 m i płaska woda w modelu LiDAR.
- Dno: **szacowane** (brak otwartych danych sonarowych). Głębokość maksymalna 30,6 m (zachodnia misa), dwie misy rozdzielone grzbietem pod wyspą. Stok przybrzeżny: 2/3 głębokości po ok. 38 m od brzegu, płycizny przy wyspach. Najgłębsze miejsce w modelu: 30.6 m.
- Las, mokradła i piasek: z ESA WorldCover 10 m i odległości od brzegu.
- Na wschód od pomostu jest krótkie żwirowe zejście. Odnoga ścieżki zaczyna się przy rozstaju (X 0 m, Z 8 m), a oś zejścia wypada przy X 10 m. Generator łagodzi profil tylko w pasie około 16 × 18 m. Obrys wody zachowuje maskę akwenu.
- Obiekty łowiska (skałki, pomosty, mostek, grobla) ustawione automatycznie tam, gdzie pasuje brzeg: chapel,-175,-527,180,1, tower,619,298,200.

## Źródła

- Model terenu: ARSO, LiDAR DMR 1 m (Agencija RS za okolje): https://gis.arso.gov.si/evode/ (CC BY 4.0)
- Model terenu: Copernicus DEM GLO-30, © DLR e.V. 2010-2014 i © Airbus Defence and Space GmbH 2014-2018, w ramach programu Copernicus UE i ESA: https://spacedata.copernicus.eu/collections/copernicus-digital-elevation-model (licencja Copernicus DEM (wolne użycie, także komercyjne, z podaniem źródła))
- Pokrycie terenu: ESA WorldCover 10 m 2021 v200 (© ESA WorldCover project 2021, dane Copernicus Sentinel): https://esa-worldcover.org (CC BY 4.0)
- Lake Bled: głębokość i misy: https://en.wikipedia.org/wiki/Lake_Bled (wiedza ogólna, do oszacowania dna)

Zmiany względem danych źródłowych: przycięcie, przeskalowanie do siatki 1 m, wygładzenie, połączenie z szacowanym dnem.

## Village fit

`tools/terrain/fit_village.py`: jezioro: turned +12 deg, moved (-6, +164) m; buildings off dry level ground 17 -> 0 of 47; score 7727 -> 132.

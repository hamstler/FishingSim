# zatoka: teren 1:1

Pierwowzór: Balaton, zatoka przy półwyspie Tihany, Węgry. Wycinek 2400 × 1700 m (EPSG:23700, W 561394, S 173989, E 563794, N 175689), 1 m = 1 jednostka gry (siatka gry co 2 m), poziom wody 103.50 m n.p.m. = 0. Pomost gracza w EPSG:23700 (562126, 174617).

## Co jest zmierzone, a co szacowane

- Ląd: Copernicus DEM 30 m (model powierzchni z koronami drzew): wygładzony, brzegi łagodzone do spadku 0.25 m/m przy wodzie.
- Linia brzegu: woda z ESA WorldCover 10 m, wygładzona.
- Dno: **szacowane** (brak otwartych danych sonarowych). Balaton jest płytki (średnio 3,2 m); zatoki przy Tihany do ok. 3,5 m, łagodne dno. Stok przybrzeżny: 2/3 głębokości po ok. 140 m od brzegu, płycizny przy wyspach. Najgłębsze miejsce w modelu: 3.6 m.
- Las, mokradła i piasek: z ESA WorldCover 10 m i odległości od brzegu.
- Obiekty łowiska (skałki, pomosty, mostek, grobla) ustawione automatycznie tam, gdzie pasuje brzeg: platforms,-12,-16, stilthouse,33,23.

## Źródła

- Model terenu: Copernicus DEM GLO-30, © DLR e.V. 2010-2014 i © Airbus Defence and Space GmbH 2014-2018, w ramach programu Copernicus UE i ESA: https://spacedata.copernicus.eu/collections/copernicus-digital-elevation-model (licencja Copernicus DEM (wolne użycie, także komercyjne, z podaniem źródła))
- Pokrycie terenu: ESA WorldCover 10 m 2021 v200 (© ESA WorldCover project 2021, dane Copernicus Sentinel): https://esa-worldcover.org (CC BY 4.0)
- Balaton: głębokość: https://en.wikipedia.org/wiki/Lake_Balaton (wiedza ogólna, do oszacowania dna)

Zmiany względem danych źródłowych: przycięcie, przeskalowanie do siatki 1 m, wygładzenie, połączenie z szacowanym dnem.

## Village fit

`tools/terrain/fit_village.py`: zatoka: turned -70 deg, moved (+16, +120) m; buildings off dry level ground 15 -> 0 of 32; score 6058 -> 7.

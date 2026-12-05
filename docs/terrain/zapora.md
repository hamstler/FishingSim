# zapora: teren 1:1

Pierwowzór: Lake Minnewanka, zachodni kraniec z zaporą, Banff, Kanada. Wycinek 2400 × 1700 m (EPSG:26911, W 603839, S 5677630, E 606239, N 5679330), 1 m = 1 jednostka gry (siatka gry co 2 m), poziom wody 1472.50 m n.p.m. = 0. Pomost gracza w EPSG:26911 (605031, 5678562).

## Co jest zmierzone, a co szacowane

- Ląd: Copernicus DEM 30 m (model powierzchni z koronami drzew): wygładzony, brzegi łagodzone do spadku 0.55 m/m przy wodzie.
- Linia brzegu: woda z ESA WorldCover 10 m, wygładzona.
- Dno: **szacowane** (brak otwartych danych sonarowych). Zbiornik do 142 m; przy zachodnim krańcu w wycinku do ok. 60 m. Stok przybrzeżny: 2/3 głębokości po ok. 60 m od brzegu, płycizny przy wyspach. Najgłębsze miejsce w modelu: 60.0 m.
- Las, mokradła i piasek: z ESA WorldCover 10 m i odległości od brzegu.
- Obiekty łowiska (skałki, pomosty, mostek, grobla) ustawione automatycznie tam, gdzie pasuje brzeg: dike,-256,-177,90,60, rocks,-46,-53, rocks,14,70.

## Źródła

- Model terenu: Copernicus DEM GLO-30, © DLR e.V. 2010-2014 i © Airbus Defence and Space GmbH 2014-2018, w ramach programu Copernicus UE i ESA: https://spacedata.copernicus.eu/collections/copernicus-digital-elevation-model (licencja Copernicus DEM (wolne użycie, także komercyjne, z podaniem źródła))
- Pokrycie terenu: ESA WorldCover 10 m 2021 v200 (© ESA WorldCover project 2021, dane Copernicus Sentinel): https://esa-worldcover.org (CC BY 4.0)
- Lake Minnewanka: głębokość: https://en.wikipedia.org/wiki/Lake_Minnewanka (wiedza ogólna, do oszacowania dna)

Zmiany względem danych źródłowych: przycięcie, przeskalowanie do siatki 1 m, wygładzenie, połączenie z szacowanym dnem.

## Village fit

`tools/terrain/fit_village.py`: zapora: turned +80 deg, moved (-76, +110) m; buildings off dry level ground 4 -> 0 of 6; score 2204 -> 23.

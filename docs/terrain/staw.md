# staw: teren 1:1

Pierwowzór: Windermere przy Belle Isle, Kumbria, Anglia. Wycinek 1700 × 2400 m (EPSG:27700, W 338620, S 495421, E 340320, N 497821), 1 m = 1 jednostka gry (siatka gry co 2 m), poziom wody 38.50 m n.p.m. = 0. Pomost gracza w EPSG:27700 (339430, 496551).

## Co jest zmierzone, a co szacowane

- Ląd: Copernicus DEM 30 m (model powierzchni z koronami drzew): wygładzony, brzegi łagodzone do spadku 0.35 m/m przy wodzie.
- Linia brzegu: woda z ESA WorldCover 10 m, wygładzona.
- Dno: **szacowane** (brak otwartych danych sonarowych). Basen północny do 64 m, południowy do 42 m; przy Belle Isle płytkie przewężenie z wyspami. W wycinku do 30 m. Stok przybrzeżny: 2/3 głębokości po ok. 70 m od brzegu, płycizny przy wyspach. Najgłębsze miejsce w modelu: 30.0 m.
- Las, mokradła i piasek: z ESA WorldCover 10 m i odległości od brzegu.
- Obiekty łowiska (skałki, pomosty, mostek, grobla) ustawione automatycznie tam, gdzie pasuje brzeg: platforms,12,16, rocks,-27,-65.

## Źródła

- Model terenu: Copernicus DEM GLO-30, © DLR e.V. 2010-2014 i © Airbus Defence and Space GmbH 2014-2018, w ramach programu Copernicus UE i ESA: https://spacedata.copernicus.eu/collections/copernicus-digital-elevation-model (licencja Copernicus DEM (wolne użycie, także komercyjne, z podaniem źródła))
- Pokrycie terenu: ESA WorldCover 10 m 2021 v200 (© ESA WorldCover project 2021, dane Copernicus Sentinel): https://esa-worldcover.org (CC BY 4.0)
- Windermere: baseny i głębokości: https://en.wikipedia.org/wiki/Windermere (wiedza ogólna, do oszacowania dna)

Zmiany względem danych źródłowych: przycięcie, przeskalowanie do siatki 1 m, wygładzenie, połączenie z szacowanym dnem.

## Village fit

`tools/terrain/fit_village.py`: staw: turned -6 deg, moved (-110, +4) m; buildings off dry level ground 16 -> 0 of 39; score 6657 -> 18.

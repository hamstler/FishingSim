# Project Precision: wędkarz V0.3, detal fotorealistyczny (w toku)

Start 2026-12-09, po akceptacji V0.2 jako bazy („Tak, zaczynaj V0.3”). Plan etapu: [ANGLER_PLAN.md](ANGLER_PLAN.md), sekcja V0.3. Cel: poziom dobrych gier wędkarskich (darmowych skanów ludzi na CC0 nie ma, więc nie poziom MetaHuman).

```
python -I tools/angler_factory/fetch_polyhaven.py X:/Gra/angler-factory-src/polyhaven
python -I tools/angler_factory/outfit.py tools/angler_factory/specs/angler_v03.json X:/Gra/angler-factory-builds/v03 --size 2048
```

## Źródła pobrane (zgoda użytkownika 2026-12-09)

Poza repozytorium, w `X:\Gra\angler-factory-src\polyhaven\<id>\`, pliki bez zmian, z `info.json` (autorzy, wymiary, adresy, md5 sprawdzone przy pobraniu). Wszystko CC0 (Poly Haven). Do gry i do CREDITS trafią dopiero po akceptacji V0.3.

| id | do czego | mapy (4K JPG) | MB |
|---|---|---|---|
| rough_linen | splot koszuli (kratę maluje generator) | kolor, normal, szorstkość, AO | 56,9 |
| book_pattern | płótno kamizelki i kapelusza | kolor, normal, szorstkość, AO | 18,1 |
| denim_fabric_05 | skośny splot spodni (barwiony na oliwkowo) | kolor, normal, szorstkość, AO | 61,6 |
| brown_leather | buty | kolor, normal, szorstkość, AO | 31,8 |
| resting_place | HDRI 2K: dzień nad jeziorem, do renderów | | 6,5 |
| lilienstein | HDRI 2K: złota godzina, do renderów | | 7,0 |

Razem 181,9 MB. Z paczki CC0 MakeHumana (pobranej w V0.1) rozpakowane `teeth/teeth_base` i `tongue/tongue01`.

## Stan wyjściowy (V0.2, tekstury 2048), gęstość tekseli

Zmierzona z UV i powierzchni trójkątów w pozie modelowej:

| część | px/mm | uwagi |
|---|---|---|
| twarz | 1,85 (p10 0,98, p90 2,72) | ok. 280 px na szerokość twarzy; kolor skóry MakeHumana ma 2048 px na całe ciało |
| dłonie | 1,05 | |
| koszula / spodnie / kamizelka | 1,19 / 1,17 / 0,86 | cały strój na jednej teksturze 2048 na część |
| buty / kapelusz | 3,71 / 5,67 | |

Kafle zdjęciowych tkanin mają 26–40 cm na 4096 px, czyli ok. 10–15 px/mm przy powtarzaniu. Splot będzie z nich (mapa detalu), a kolor i krój z tekstury części.

## Zrobione

- **Zęby i język** (`Teeth` 7120 trójkątów, `Tongue` 448) dopasowane do ust przez ich `.mhclo`, wagi głowy. Na zbliżeniach w Cycles nic nie wychodzi przez wargi; najmniejsza odległość zębów od skóry 1,5 mm. Liczba trójkątów zębów do zmniejszenia w LOD (V0.4).

## Dalej (kolejność robocza)

1. Gęstsze ubranie (zamyka też szczeliny przy kamizelce z V0.2) i QA przenikania jak w V0.2.
2. Fałdy z symulacji tkaniny w Blenderze (w tle, przez kolejkę), wypalone do normal map i AO.
3. Tkaniny ze zdjęć: splot jako mapa detalu, krata koszuli na splocie lnu, skóra butów.
4. Skóra: pory, zmarszczki, zarost w mapie detalu; szorstkość strefowa.
5. Włosy, brwi, rzęsy: karty pasm z krzywych włosów Blendera.
6. Oczy: rogówka z refrakcją, linia łez, cień powieki.
7. Rendery z HDRI (dzień, złota godzina), zbliżenia, QA, raport do akceptacji.

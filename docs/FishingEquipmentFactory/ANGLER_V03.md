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
- **Szczeliny przy kamizelce zamknięte** (otwarte z V0.2). Szczegóły i liczby: sekcja „Szczeliny i przenikanie” niżej.

## Szczeliny i przenikanie

```
python -I tools/angler_factory/see_qa.py X:/Gra/angler-factory-builds/v03/angler_v03.glb
python -I tools/angler_factory/cloth_qa.py X:/Gra/angler-factory-builds/v03/angler_v03.glb --frames 12 --out .../cloth_qa
```

Nowe narzędzie **`see_qa.py`**: czy widać którąkolwiek ścianę usuniętą pod ubraniem. `outfit.py` zapisuje usunięte ściany (w pozie modelowej) do `hidden_faces.npz` obok modelu. `see_qa` rysuje model z 48 kierunków (co 30° dookoła, 30° i 10° z góry i z dołu) z-buforem 2,5 mm/px. Dziura to piksel, w którym usunięta ściana leży przed wszystkim widocznym, a za nią jest ponad 15 mm pustki (wnętrze ciała albo drugiej strony ubrania). Nie liczą się:
- skóra wychodząca przez warstwę (np. palce przez bok buta), bo jest usunięta właśnie dlatego, że byłoby ją widać;
- widoki od dołu, których kamera stojąca nad ziemią, co najmniej 30 cm od postaci, nie mogłaby zobaczyć (np. w górę podeszwy).

Co zrobiono w `outfit.py` (wszystko w `specs/angler_v03.json`, każda opcja z opisem `*_status`):
- `fit_closer` (kamizelka): kamizelka (z kurtki `male_casualsuit05`) odstawała od koszuli średnio o 24 mm, a w 90 % miejsc o mniej niż 40 mm, maksymalnie 54 mm. Gładka część odstępu ponad 6 mm jest skalowana do 0,15, a relief (kieszenie, patki, fałdy) zostaje. Teraz środek odstępu to ok. 8 mm.
- `hug_edges` (kamizelka): otwarte brzegi (bez wyciętych pach) dociągnięte do 4 mm od koszuli, z wygaszeniem na 6 cm.
- `restore_visible`: ściany usunięte, które jednak widać, wracają (tym samym testem co `see_qa`). Najpierw ubrania, także ściany, które wyszły przez warstwę nad nimi (`settle` potem je chowa). Potem skóra, ale tylko do 10 cm od kołnierza i dekoltu i do 20 cm w głąb mankietów.
- `settle`: wierzchołki warstwy wewnętrznej nad warstwą zewnętrzną albo płycej niż 1,5 mm pod nią idą na 1,5 mm pod nią. Wyjątek: punkty, których najbliższy punkt leży na otwartym brzegu (rękaw za pachą).
- `keep_band_not_bones`: brzeg koszuli wiszący na spodniach nie chroni skóry; skóra pod nim leży w spodniach.
- `surface_weights`: dla par skóra>koszula, koszula>kamizelka, spodnie>kamizelka i spodnie>koszula warstwa wewnętrzna bierze dokładne wagi punktu warstwy zewnętrznej nad sobą.
- `closed_below` (buty): skóra poniżej cholewki, którą promień w dół przecina parzyście, leży poza butem.

Poprawki **`cloth_qa.py`**: potwierdzenie przebicia w danej klatce odległością od najbliższej powierzchni warstwy zewnętrznej. Stronę zewnętrzną każdego trójkąta ustala się raz, w pozie modelowej, względem całej skóry (razem z usuniętą, z `hidden_faces.npz`), i ten znak obowiązuje w każdej klatce. Wcześniejsza wersja tego potwierdzenia brała tylko zachowaną skórę. Pod kamizelką najbliższa była wtedy wewnętrzna strona ramienia, co odwracało kamizelkę na lewą stronę, i część prawdziwych przebić znikała z raportu. Dlatego liczby niżej liczone są nową miarą, także dla bazy V0.2.

Odrzucone po próbach (liczby w historii sesji):
- wagi z promienia wzdłuż normalnej zamiast z najbliższego punktu: gorzej;
- zagęszczanie podziałem siatki na tym etapie: znacznie gorzej;
- przywracanie skóry wszędzie, gdzie ją widać: wychodziła przez koszulę w 101 z 276 klatek;
- przywracanie ścian koszuli pod luźną kamizelką: w klęku poła kamizelki przechodziła przez nie, do 16 mm. Dlatego `fit_closer`.
- przywracanie skóry bez pasa przy pachach (tylko kołnierz i mankiety): przebicia bez zmian (21 klatek), a z góry widać 10 px dziury przy szyi.
- wygładzanie wag koszuli w pasie kołnierza: przesuwa problem zamiast go usuwać (pas 5 cm: sąsiednie wierzchołki szyi do 12,6 mm; pas 8 cm: bok szyi 6 mm, 27 klatek).

### Wyniki (build 2048, `angler_v03.glb`, 29,5 MB)

| | baza V0.2 | po hug_edges | **V0.3 teraz** |
|---|---|---|---|
| `see_qa`: piksele dziur (48 widoków) | wiele* | 6466 | **0** (PASS) |
| skóra przez koszulę (`cloth_qa`, nowa miara) | 16 / 276 klatek, 7,7 mm | 13 / 276, 6,7 mm | 21 / 276, 9,3 mm |
| koszula przez kamizelkę | 0 | 0 | 2 / 276, 1,7 mm (Fixing_Kneeling) |
| pozostałe 9 par | 0 | 0 | 0 |
| przebicia w pozie modelowej | 0 | 0 | 0 |

\* `see_qa` powstało w tym kroku; dziury bazy widać było na renderach V0.2 jako czarne szczeliny przy przednich brzegach kamizelki.

- Najgorsze miejsce w parze skóra>koszula to przedni brzeg kołnierza w skrajnych pozach (Fixing_Kneeling, Farm_Harvest). To ta sama klasa co wierzchołek kołnierza otwarty w V0.2.
  - Diagnoza: wierzchołek skóry (5112) ma dokładnie wagi punktu koszuli nad sobą i trzyma się 10–11 mm od niego we wszystkich klatkach. To nie skóra przechodzi przez koszulę. To trójkąt zagięcia kołnierza obraca się wokół swojej krawędzi, bo jego narożniki idą za szyją w różnym stopniu (waga szyi 0,16 i 0,33). Przy głowie pochylonej w dół skóra jest wtedy po zewnętrznej stronie jego płaszczyzny.
  - Dochodzą do 3,4 mm przywrócone fragmenty skóry na barku przy pasze kamizelki, w pojedynczych klatkach.
  - Próg (W) 1 mm nie jest jeszcze spełniony. Kołnierz potrzebuje własnej sztywności (krok fałd z symulacji tkaniny) albo korekt w V0.5.
- `qa.py`: rozciągnięcia minimalnie lepsze niż V0.2 (Fixing_Kneeling 2,88 % zamiast 3,01 %, Farm_Harvest 1,94 % zamiast 2,10 %, Idle 0,41 % zamiast 0,43 %). Podeszwy jak w V0.2: te same FAIL-e progów własnych (klęczenie poniżej ziemi, dopasowanie miednicy w V0.4).
- `rig_qa.py`: mesh, rig, animation, collision i grip ok. Wagi: spodnie 8,3 % w przysiadzie (V0.2: 8,0 %), kamizelka 6,9 % (7,1 %), koszula 2,3 % (2,5 %), ciało 0,18 % (bez zmian); limit 3 %, FAIL jak w V0.2. Alignment −63 mm w Interact: ten sam znany błąd osi w narzędziu.
- Szkielet (kości, rest pose) bez zmian; zmieniło się tylko ubranie i wagi warstw.

### Rendery (Cycles, z teksturami, `render.py --textured` i `--closeups`, przez kolejkę)

- `renders/angler_v0.3_vest_before_after.jpg`: kołnierz z przodu, V0.2 i teraz. Czarne szczeliny przy brzegach kamizelki zniknęły.
- `renders/angler_v0.3_closeups.jpg`: zbliżenia pozy modelowej.
- `renders/angler_v0.3_outfit.jpg`: przód, bok, tył, T-poza.
- `renders/angler_v0.3_poses_vs_villager.jpg`: 9 klatek animacji gry obok mieszkańca.

Widoczne na zbliżeniach i jeszcze otwarte: jaśniejsza plama skóry na boku szyi pod uchem (`head_side`; jest już na renderach V0.2). To szew tekstury skóry MakeHumana, do kroku „Skóra” niżej.

## Dalej (kolejność robocza)

1. Fałdy z symulacji tkaniny w Blenderze (w tle, przez kolejkę), wypalone do normal map i AO; kołnierz jako sztywny pas (przebicie skóry na zagięciu kołnierza, wyżej); QA przenikania jak wyżej.
2. Gęstsze ubranie, gdzie gruba siatka tnie cięciwy (zagęszczanie podziałem siatki odrzucone, wyżej).
3. Tkaniny ze zdjęć: splot jako mapa detalu, krata koszuli na splocie lnu, skóra butów.
4. Skóra: pory, zmarszczki, zarost w mapie detalu; szorstkość strefowa.
5. Włosy, brwi, rzęsy: karty pasm z krzywych włosów Blendera.
6. Oczy: rogówka z refrakcją, linia łez, cień powieki.
7. Rendery z HDRI (dzień, złota godzina), zbliżenia, QA, raport do akceptacji.

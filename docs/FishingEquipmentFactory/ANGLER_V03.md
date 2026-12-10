# Project Precision: wędkarz V0.3, detal fotorealistyczny (w toku)

Start 2026-12-09, po akceptacji V0.2 jako bazy („Tak, zaczynaj V0.3”). Plan etapu: [ANGLER_PLAN.md](ANGLER_PLAN.md), sekcja V0.3. Cel: poziom dobrych gier wędkarskich (darmowych skanów ludzi na CC0 nie ma, więc nie poziom MetaHuman).

```
python -I tools/angler_factory/fetch_polyhaven.py X:/Gra/angler-factory-src/polyhaven
python -I tools/angler_factory/outfit.py tools/angler_factory/specs/angler_v03.json X:/Gra/angler-factory-builds/v03g --size 2048
bash /x/Gra/heavy-queue/run.sh "angler folds" python -I tools/angler_factory/folds.py tools/angler_factory/specs/folds_v03.json X:/Gra/angler-factory-builds/v03g --size 2048
python -I tools/angler_factory/outfit.py tools/angler_factory/specs/angler_v03.json X:/Gra/angler-factory-builds/v03g --size 2048 --folds X:/Gra/angler-factory-builds/v03g/folds
python -I tools/angler_factory/qa.py X:/Gra/angler-factory-builds/v03g/angler_v03.glb --fit-pelvis --reference mh_male_worker --out .../qa
```

Build ma dwa przebiegi. Pierwszy zapisuje `cloth_input.npz`, czyli ubrania w pozie modelowej. Z tego pliku `folds.py` robi symulację w Blenderze, przez kolejkę. Drugi przebieg nakłada fałdy na tekstury. Geometria i wagi są w obu przebiegach takie same: zmieniają się tylko obrazy.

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
- **Sztywny kołnierz.** Przebicie na zagięciu kołnierza (z V0.2, 9,3 mm) usunięte. Sekcja „Sztywny kołnierz” niżej.
- **Fałdy z symulacji tkaniny** (Blender, przez kolejkę) wypalone do normal map i AO koszuli, spodni i kamizelki. Sekcja „Fałdy” niżej.
- **Skóra, oczy, włosy** (prośba „model ultra realistycznego człowieka”): skóra 4K liczona z geometrii, nowe oczy z rogówką, fryzura i brwi z kart pasm. Sekcja „Skóra, oczy, włosy” niżej.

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

## Sztywny kołnierz (`stiff_collar`, `smooth_weights` koszuli)

Przyczyna przebicia (diagnoza wyżej): górny rząd zagięcia kołnierza miał wagę neck_01 0,35, rząd pod nim 0,2, więc zagięcie obracało się przy pochylonej głowie.

Co zrobiono w `outfit.py` (`stiffen_collar`, opcje w `specs/angler_v03.json`, każda z `*_status`):
- Kołnierz to sztywny pas: każdy wierzchołek koszuli do 4,5 cm pod linią zagięcia i do 14 cm od osi szyi dostaje średnią wag pasa. Średnia jest ważona odległością kątową wokół szyi (σ 15°) i różnicą wysokości (σ 10 mm). Przez kolejne 2 cm przechodzi to płynnie w wagi własne.
  - Zagięcie idzie razem ze stójką pod nim i już się nie obraca.
  - Linia zagięcia jest szukana co 7,5° wokół szyi (najwyższy punkt koszuli w każdym wycinku).
- Wagi koszuli są wcześniej wygładzone po jej powierzchni: 20 przejść po 0,5.
  - Na przodzie barku trójkąt koszuli miał narożniki z wagą ramienia 0,13 i 0,55. Przy ramieniu wysuniętym do przodu przewracał się i skóra wychodziła na 3,6 mm.
  - Po wygładzeniu jest 2,5 mm, a koszula przestała wychodzić przez kamizelkę.

Odrzucone po próbach (te same 276 klatek):
- średnia tylko po kącie, bez wysokości: bok szyi przez koszulę w 124 klatkach, do 15,7 mm;
- źródło wag tylko z górnego rzędu: 65 klatek;
- wygładzanie koszuli 30, 40 i 80 przejść: koszula przez kamizelkę w 33 klatkach do 3,2 mm, w 127 do 6,2 mm, przy 80 gorzej;
- wygładzanie wag kamizelki: koszula przez kamizelkę w 261 klatkach, do 4,2 mm.

## Fałdy z symulacji tkaniny (`folds.py`, `specs/folds_v03.json`)

Nowe narzędzie **`folds.py`**. Dla każdej części ubrania:
1. Bierze kształt z `cloth_input.npz`, zszywa szwy, dzieli siatkę dwa razy (Catmull-Clark).
2. Każdy czworokąt tnie po losowej przekątnej i dodaje 0,5 mm szumu w położeniu startowym. Na zwykłej siatce po podziale fałdy układały się w równe plisy wzdłuż pętli krawędzi grubej siatki.
3. Puszcza 60 klatek symulacji tkaniny w Blenderze 5.3. Kolizje: ciało (cofnięte o 1,5 mm wzdłuż normalnych) i warstwy pod spodem (cofnięte o 4 mm). Część jest przypięta tam, gdzie trzyma się ciała: pas spodni, karczek i barki.
4. Wypala różnicę kształtów do mapy w UV części (numpy):
   - górnoprzepustowo: bez przesunięć szerszych niż 4 cm, czyli bez zsuwania się całej części;
   - wysokość wzdłuż normalnej wygładzona na 6 mm;
   - z niej normal mapa (OpenGL) i AO wnęk.
5. `outfit.py --folds` łączy fałdy z normal mapą MakeHumana metodą RNM. Z mapy MakeHumana zostaje tylko detal drobniejszy niż 6 mm (szwy, splot), bo jej łagodne fałdy przeczyłyby symulacji. AO przyciemnia kolor.

| część | wierzchołki po podziale | krawędź | przesunięcie p95 | fałdy p5..p95 | piksel mapy | czas symulacji |
|---|---|---|---|---|---|---|
| spodnie | 13 819 | 10,5 mm | 37,6 mm (nogawki osiadają na butach) | −3,2..+2,4 mm | 0,82 mm | 27 s |
| koszula | 24 983 | 8,0 mm | 16,4 mm | −2,7..+2,3 mm | 0,84 mm | 68 s |
| kamizelka | 12 727 | 8,6 mm | 14,3 mm | −1,8..+1,5 mm | 1,06 mm | 18 s |

Materiały (W, wartości robocze, nie zmierzone na prawdziwych tkaninach):
- spodnie: skośny splot bawełniany, blisko presetu Blendera „denim”;
- koszula: flanela, lżejsza, sztywniejsza na zginanie niż bawełna;
- kamizelka: sztywne woskowane płótno.

Odrzucone po próbach:
- kamizelka z presetem „denim” (masa 0,6, sztywność 40) i zderzeniami tkaniny z samą sobą: zsuwała się o 23–49 cm i gniotła. Klapki kieszeni leżą na panelach i są do nich przyszyte, więc zderzenia rozpychały tkaninę. Teraz kamizelka jest lekka (0,05) i sztywna (120, zginanie 20) i nie zderza się sama ze sobą.
- warstwy startujące 1,5 mm od siebie (tyle zostawia `settle`) bez cofnięcia kolizji: kamizelka zsunęła się o 28 cm.
- ciało cofnięte o 4 mm (jak warstwy): nogawki wisiały luźno w równych plisach dookoła. Teraz 1,5 mm.
- 2–3 % tkaniny więcej niż w dopasowanym kształcie: równe plisy dookoła nogawek. Teraz 1 % (spodnie, koszula), kamizelka bez zapasu.
- AO o pełnej sile (do 0,55): dna fałd wyglądały jak plamy, brud na plecach kamizelki i mokre pasy na nogawkach. Teraz 0,4 siły, najciemniej 0,85. Kamizelka (same wgniecenia 1–2 mm, rzędu jednej komórki siatki) wygładzona na 12 mm, siła 0,6, bez AO.

Ograniczenie: fałdy są wypalone w pozie modelowej i w animacji się nie zmieniają. Fałdy zależne od pozy (mapy marszczeń w shaderze) to temat V0.4/V0.5.

### Wyniki po kołnierzu i fałdach (build 2048 `v03g`, `angler_v03.glb`, 32,0 MB)

| | po see_qa (1e57c77) | **V0.3 teraz** |
|---|---|---|
| `see_qa`: piksele dziur (48 widoków) | 0 | **0** (PASS) |
| skóra przez koszulę (`cloth_qa`) | 21 / 276 klatek, 9,3 mm | **19 / 276, 2,49 mm** |
| koszula przez kamizelkę | 2 / 276, 1,7 mm | **0** (największe zbliżenie 0,82 mm, poniżej progu 1 mm) |
| pozostałe 9 par | 0 | 0 |
| przebicia w pozie modelowej | 0 | 0 |
| `qa.py` rozciągnięcia: Fixing_Kneeling / Farm_Harvest / Crouch / Yes | 2,88 / 1,94 / 1,74 / 0,78 % | **2,69 / 1,63 / 1,50 / 0,68 %** |
| `qa.py` najgłębszy kontakt kończyny: Idle / Crouch / Farm_Harvest | 24,6 / 45,9 / 47,9 mm | **1,7 / 5,0 / 8,2 mm** |
| `rig_qa` wagi (limit 3 %): koszula / kamizelka / spodnie | 2,3 / 6,9 / 8,3 % | **1,2 / 3,4 / 8,3 %** |

- Kołnierz już nie przebija. Zostało 19 klatek z przebiciem na przodzie barku, do 2,49 mm, w skrajnych pozach: Fixing_Kneeling 2,49, Yes 1,71, Idle_Rail_Call 1,5, Farm_Harvest 1,08 mm. To przywrócone fragmenty skóry przy pasze kamizelki. Próg (W) 1 mm nadal nie jest spełniony (FAIL), do kroku „gęstsze ubranie” albo korekt w V0.5.
- `qa.py`: podeszwy jak w V0.3 przed zmianą (`--fit-pelvis`: pelvis_scale 1,0677). Bez dopasowania stoją 35 mm za nisko, tak jak w każdym buildzie.
- `rig_qa`: mesh, rig, animation, collision i grip ok. Alignment −63 mm w Interact to ten sam znany błąd osi w narzędziu. Wagi spodni 8,3 % w przysiadzie bez zmian, FAIL.
- Szkielet (kości, rest pose, IBM) bez zmian. Pozycje wierzchołków identyczne w obu przebiegach buildu (sprawdzone).

### Rendery (Cycles, z teksturami, `render.py --textured` i `--closeups`, przez kolejkę)

- `renders/angler_v0.3_vest_before_after.jpg`: kołnierz z przodu, V0.2 i teraz. Czarne szczeliny przy brzegach kamizelki zniknęły.
- `renders/angler_v0.3_closeups.jpg`: zbliżenia pozy modelowej.
- `renders/angler_v0.3_outfit.jpg`: przód, bok, tył, T-poza.
- `renders/angler_v0.3_poses_vs_villager.jpg`: 9 klatek animacji gry obok mieszkańca.

- `renders/angler_v0.3_folds_before_after.jpg`: zbliżenia tkanin (pierś, plecy, rękaw, pas, kolana, bok nogawki), u góry bez fałd, u dołu z fałdami.
- `renders/angler_v0.3_collar.jpg`: kołnierz z przodu i z tyłu, mankiet, po sztywnym kołnierzu.

Zbliżenia, strój i pozy są od 2026-12-10 renderami buildu `v03h` (sztywny kołnierz, fałdy, skóra, oczy, włosy; normalne w `render.py` poprawione).

Widoczne na zbliżeniach i jeszcze otwarte:
- ~~Jaśniejsza plama skóry na boku szyi pod uchem~~: błąd renderu (normalne na szwach UV), poprawiony; sekcja „Skóra, oczy, włosy”.
- Krata koszuli nie schodzi się na szwie główki rękawa, z przodu barku (już w V0.2). Do kroku „Tkaniny ze zdjęć”: tam kratę trzeba malować na nowo, zgodnie z kierunkiem nitki na każdej części kroju.

## Skóra, oczy, włosy (2026-12-10)

Prośba użytkownika: „wolałbym abyś przygotował model ultra realistycznego człowieka”. Wybrana droga: „Własny potok, maksimum”, czyli MakeHuman CC0 i własny kod, bez nowych kont i instalacji; szkielet i animacje bez zmian. Uczciwie: wyraźnie lepiej niż było, ale nie poziom skanu.

```
python -I tools/angler_factory/outfit.py tools/angler_factory/specs/angler_v03.json X:/Gra/angler-factory-builds/v03h --size 2048 --folds X:/Gra/angler-factory-builds/v03g/folds
python -I tools/angler_factory/render.py X:/Gra/angler-factory-builds/v03h/angler_v03.glb .../render_face --textured --face
```

Nowe moduły wołane z `outfit.py`: `skin.py`, `eyes.py`, `hair.py`. Opcje są w `specs/angler_v03.json`, każda z opisem `*_status`.

### Skóra (`skin.py`)

- **Nowy układ UV ciała** na obrazie 4096. Wyspy MakeHumana są skalowane według regionu (głowa 1,45, dłonie 1,9, reszta ciała 0,35, stopy 0,3) i pakowane od najniższego miejsca (z obrotem o 90°).
  - Skóra, której ubranie nie zakrywa (szyja, dekolt), odcięta od wyspy tułowia i pakowana jak głowa (`exposed_faces`, `split_off`): 284 ściany, 118 kopii wierzchołków UV. Test: żadnego punktu tkaniny wzdłuż normalnej ściany w 4,5 cm; potem 2 pierścienie ścian w głąb, żeby szew leżał pod kołnierzem.
  - Gęstość tekseli: twarz 6,33 px/mm (V0.2: 1,85), szyja 3,86 (było ok. 1,2), dłonie 4,08 (V0.2: 1,05). Reszta ciała 0,64, ale ona jest pod ubraniem.
- **Każdy teksel liczony z punktu na ciele w pozie modelowej** (8,88 mln tekseli):
  - kolor MakeHumana; czarny pas przy prawej krawędzi jego obrazu, który trafiał w paznokieć, wypełniony sąsiednimi tekselami;
  - pory, ze strefami: nos, policzki, czoło, broda, reszta twarzy, dłonie, ciało; bez porów na powiekach i czerwieni warg;
  - siateczka bruzd skóry i zmarszczki: kurze łapki, łuki pod oczami (faliste, przerywane), czoło, bruzdy nosowo-wargowe, pionowe linie tylko na czerwieni warg;
  - stawy palców: kilka krzywych, przerywanych łuków nad każdym stawem, zanikających na bokach palca; od spodu bruzdy zgięcia;
  - zarost (włoski ok. 1,2 mm) w masce z punktów twarzy: wąs do nasady nosa, na szyi linia od płatka ucha w dół i do przodu, nic wewnątrz ust (to, czego nie widać z przodu w pudełku wokół ust);
  - skóra głowy pod fryzurą przyciemniona do koloru nasady włosów, z krótkimi włoskami, żeby między kartami włosów nie prześwitywała jasna skóra; pod brwiami miękki cień.
  - Mapy: kolor, normal (z mapy wysokości), szorstkość strefowa (czoło i nos bardziej błyszczące, wargi, zarost) i okluzja z wnęk zmarszczek (glTF metallicRoughness: R okluzja, G szorstkość).
- Render Cycles: SSS random walk (skin), promień 1 / 0,35 / 0,2 × 4 mm, IOR 1,4.

### Oczy (`eyes.py`)

- Gałka i osobna rogówka zbudowane od nowa na środkach i promieniu dopasowanych sferą do oczu MakeHumana.
  - Promień gałki 15,6 mm. Prawdziwe oko ma ok. 12 mm, ale widać tylko przód, więc zostaje.
  - Tęczówka wklęsła 0,45 mm, rogówka o promieniu 7,8 mm z komorą przednią 3,58 mm. W glTF: `KHR_materials_transmission` i `KHR_materials_ior` 1,376. W Blenderze szkło, przezroczyste dla promieni cienia.
- Obraz 2048 malowany kodem:
  - tęczówka: włókna, kryza, krypty, bruzdy, brzeg źrenicy, ciemny pierścień przy rąbku;
  - twardówka: ciepła biel z czerwonymi naczyniami i różową poświatą wokół nich;
  - cień powiek wypalony z siatki (okluzja: 48 promieni z każdego wierzchołka gałki, zasięg 12 mm).
- Rzęsy MakeHumana przebarwione z czarnych na ciemnobrązowe i cieńsze o 15 %.

### Włosy i brwi (`hair.py`)

- **Fryzura**: krótkie męskie cięcie wyznaczone geometrycznie od punktów twarzy (`skin.hair_region`):
  - linia włosów nad czołem, skronie i baki przed uchem do połowy jego wysokości;
  - łuk ok. 8 mm wokół ucha (ucho zmierzone na głowie hm08);
  - kark cieniowany ku środkowi; brzeg postrzępiony szumem.
- **Karty pasm**: atlas 2048 (6 komórek po 26–40 pasm i 2 komórki brwi), trzy warstwy (11, 8 i 5 korzeni na cm², szerokość 4,5–5,5 mm, 7 odcinków).
  - Czesane od ciemienia w dół i do tyłu. Na ostatnich 2 cm przy brzegu krótsze i płaskie.
  - W Blenderze: anizotropia 0,7 wzdłuż pasma.
- **Pod kapeluszem** rośnie tylko pas 2,2 cm nad dolną krawędzią jego opaski. Wysokość włosów jest tam ograniczona odstępem do kapelusza minus 1,5 mm, więc są dociśnięte.
  - Bez kapelusza głowa byłaby u góry łysa (render kontrolny). Kapelusz jest częścią tej postaci; gdyby kiedyś miał znikać, wystarczy zwiększyć `under_hat_band_m`.
- 8812 kart, 105 744 trójkątów. To za dużo na grę: LOD i redukcja w V0.4.
- **Brwi**: 440 kart z dwoma lub trzema grubszymi włosami każda. Korzenie z namalowanych brwi MakeHumana, kierunek od nasady w górę, przy ogonie w dół i na zewnątrz.
- Odrzucone po próbach:
  - karty tam, gdzie obraz powłoki włosów MakeHumana ma alfę: łaty jak na mapie i łysy pas pod rondem (test kapelusza łapał też rondo);
  - brwi malowane w skórze kreskami: przy tej metodzie włoski wychodzą krótkie i przy brzegach brwi wyglądały jak plamki brudu; zostaje sam cień.

### Znalezisko: jasna plama na szyi

Plama z renderów V0.2 i V0.3 (bok szyi pod uchem, ostre proste brzegi) nie była teksturą ani cieniem kapelusza. Sprawdzone renderami: bez kapelusza, bez koszuli, z szerokim słońcem, z SSS Burley; plama zostawała.

Przyczyna: `render.py` budował siatki w Blenderze z wierzchołków rozdzielonych na szwach UV, bez normalnych z glb. Pas ścian między dwoma szwami dostawał przez to normalne liczone tylko z siebie i cieniował się płasko. Teraz `render.py` liczy normalne po zespawanych pozycjach, tak jak są w glb i jak widzi je gra.

Wcześniejsze rendery miały ten błąd. W grze go nie było.

Do szukania takich rzeczy `render.py` ma teraz zmienne środowiska: `FACTORY_HIDE=Hat,Shirt` (pomija siatki), `FACTORY_SUN_ANGLE` (szerokość słońca w radianach), `FACTORY_SSS=BURLEY` (inna metoda SSS).

### Wyniki (build `v03h`, `angler_v03.glb` 67,9 MB, 186 902 trójkątów, z tego włosy 105 744)

| | v03g | **v03h** |
|---|---|---|
| `see_qa`: piksele dziur (48 widoków) | 0 | **0** (PASS) |
| `cloth_qa`: skóra przez koszulę | 19 / 276 klatek, 2,49 mm | 19 / 276, 2,49 mm (bez zmian) |
| `cloth_qa`: włosy przez kapelusz | 0 (783 wierzchołki pod kapeluszem) | **0** (11 180 wierzchołków kart pod kapeluszem) |
| `cloth_qa`: pozostałe pary | 0 > 1 mm | 0 > 1 mm |
| `rig_qa`: rozdarte trójkąty | spodnie 8,3 %, kamizelka 3,4 % | to samo; włosy, brwi, oczy, rogówka 0 |

- `qa.py`: rozciągnięcia ubrań bez zmian. Procenty spadły (np. Fixing_Kneeling 2,69 → 1,61 %), ale tylko dlatego, że liczba trójkątów w mianowniku wzrosła z 26 886 do 44 742 (nowe siatki oczu). To nie jest poprawa ubrania.
- Szkielet (kości, rest pose) i makra ciała bez zmian. Nowe siatki (włosy, brwi, oczy, rogówka) są skinowane do istniejących kości: włosy i brwi z wag najbliższego punktu skóry, oczy do kości głowy.

### Rendery (Cycles, `render.py --textured`, przez kolejkę, z poprawionymi normalnymi)

- `renders/angler_v0.3_head_before_after.jpg`: głowa z przodu, z boku i z tyłu, u góry build `v03g`, u dołu `v03h`. W górnym rzędzie z boku widać też starą jasną plamę na szyi (błąd renderu, wyżej).
- `renders/angler_v0.3_face.jpg`: zbliżenia twarzy, oka, policzka i dłoni.
- `renders/angler_v0.3_closeups.jpg`, `angler_v0.3_outfit.jpg`, `angler_v0.3_poses_vs_villager.jpg`: od teraz z buildu `v03h`.

### Otwarte po tym kroku

- Włosy: 105 tys. trójkątów (LOD w V0.4). Karty brwi trochę zbyt regularne.
- Linia łez i mięsko łzowe w kąciku oka: jeszcze nie.
- Dłonie: brak żył i włosków na grzbiecie; siatka MakeHumana na palcach widocznie kanciasta na zbliżeniach (zagęszczenie w V0.4).
- W grze (HDRP) włosy będą potrzebowały alpha-to-coverage albo dithera: do V0.4.

## Dalej (kolejność robocza)

1. ~~Fałdy z symulacji tkaniny, sztywny kołnierz~~ (zrobione, wyżej).
2. Gęstsze ubranie, gdzie gruba siatka tnie cięciwy (zagęszczanie podziałem siatki odrzucone, wyżej). Przy okazji: skóra na przodzie barku (19 klatek, 2,49 mm).
3. Tkaniny ze zdjęć: splot jako mapa detalu, krata koszuli na splocie lnu, skóra butów.
4. ~~Skóra: pory, zmarszczki, zarost; szorstkość strefowa~~ (zrobione, wyżej).
5. ~~Włosy, brwi, rzęsy~~ (karty pasm z własnego kodu zamiast krzywych Blendera; zrobione, wyżej).
6. ~~Oczy: rogówka z refrakcją, cień powieki~~ (zrobione; linia łez jeszcze nie).
7. Rendery z HDRI (dzień, złota godzina), zbliżenia, QA, raport do akceptacji.

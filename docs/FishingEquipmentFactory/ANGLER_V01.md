# Project Precision: wędkarz V0.1, ciało

**Zaakceptowane przez użytkownika 2026-12-09** („Akceptuję, V0.2”). Stan na 2026-12-09. Bez ubrania, włosów, oczu i tekstur (glina). W grze jeszcze go nie ma (to V0.4). Numery etapów po dopisaniu detalu fotorealistycznego jako V0.3 (2026-12-09): gra V0.4, animacje V0.5.

## Jak powstaje

```
python -I tools/angler_factory/body.py tools/angler_factory/specs/angler_v01.json X:/Gra/angler-factory-builds/v01
python -I tools/angler_factory/qa.py X:/Gra/angler-factory-builds/v01/angler_v01.glb --fit-pelvis
python -I tools/assets/rig_qa.py X:/Gra/angler-factory-builds/v01/angler_v01.glb --out .../rig_qa --no-render
bash /x/Gra/heavy-queue/run.sh "..." python -I tools/angler_factory/render.py .../angler_v01.glb .../render --compare assets/models/anglers/spinning_retrieve.glb
```

Generator działa w czystym numpy (poniżej sekundy), deterministycznie: ten sam spec daje te same bajty.

- **Źródło**: siatka bazowa MakeHuman hm08, makrocele (płeć, wiek, mięśnie, masa, wzrost, proporcje, rasa), rig `game_engine` i jego wagi z repozytorium MPFB2 (`X:\Gra\angler-factory-src\mpfb2`, commit 3dd4b20). `LICENSE.md` MPFB, sekcja C: siatka bazowa, cele, rigi i dane JSON siatki to zasoby **CC0**. Kod MPFB (GPL) nie jest uruchamiany ani kopiowany. Kombinacje makrocelów liczy własny kod według schematu MakeHumana (płeć × wiek × mięśnie × masa, × wzrost, × proporcje, rasa × płeć × wiek). W tym buildzie składa się na nie 26 plików celów, wagi zapisuje `measure.json`.
- **Spec** (`specs/angler_v01.json`, każda liczba ma status (W) albo (S)): mężczyzna ok. 40 lat (wiek 0,62 w skali MakeHumana), mięśnie 0,56, masa 0,58, wzrost 1,78 m (W), proporcje 0,55. To wybory projektowe, nie pomiar konkretnej osoby.
- **Szkielet**: 65 kości gry z `anims_male.glb` (te same nazwy, rodzice i obroty spoczynkowe), stawy przesunięte do tego ciała, więc obecne 23 animacje grają bez zmian.
  - Kończyny są obracane z A-pozy MakeHumana do T-pozy gry: każda kość na kierunek od stawu do stawu dziecka.
  - Tułów, szyja, głowa i obojczyki zostają w kształcie modelowanym. Oba rigi rozmieszczają te stawy według innych konwencji (kierunek miednica→spine_01 różni się o ok. 40°). Pierwsza wersja wyrównywała je mimo to i zginała siatkę w pasie o 37° w jedną i z powrotem w drugą stronę.
- **Wiązanie w pozie modelowanej**: macierze wiązania są cofnięte o obrót każdego stawu, więc animacja odkształca siatkę raz, prosto z pozy modelowanej. Nie przechodzi już przez zapieczoną T-pozę.
- **Wagi**: wagi `game_engine` MPFB, wygładzone laplasjanem 15 razy (współczynnik 0,5), cztery najsilniejsze na wierzchołek. Liczbę przebiegów wybrało QA (tabela niżej).

## Pomiary (`measure.json`)

| wielkość | wartość | próg |
|---|---|---|
| wzrost (podeszwa–czubek głowy) | 1,780 m | 1,78 ± 0,005 (W) ✔ |
| rozpiętość ramion w T-pozie | 1,823 m (1,024 wzrostu) | 0,98–1,08 (W) ✔ |
| symetria L/P (każdy wierzchołek vs lustro) | 0,000 mm | ≤ 1 mm (W) ✔ |
| rozstaw stawów barkowych / biodrowych | 0,374 / 0,222 m | raport |
| ramię / przedramię | 0,263 / 0,258 m | raport |
| udo / podudzie | 0,453 / 0,444 m | raport |
| długość stopy | 0,268 m | raport |
| siatka | 14 517 wierzchołków (UV), 26 756 trójkątów | raport |

Te długości wynikają z celów MakeHumana dla tych suwaków, a nie z tabel antropometrycznych. Nie podaję ich jako „typowych dla populacji”.

## QA w animacjach gry (`qa.py`, 23 animacje × 12 klatek)

Odniesienie to `mh_male_worker`, mieszkaniec, który jest już w grze (skóra + ubranie + buty), sprawdzany tą samą metodą. Wysokość miednicy dopasowana tak samo u obu (`pelvis_scale`: podeszwy w Idle_Loop na ziemi; nasz 1,0398, jego 1,037).

| | wędkarz V0.1 | mieszkaniec (odniesienie) |
|---|---|---|
| rozciągnięte trójkąty, Idle_Loop | 0,01 % | 0,43 % |
| rozciągnięte, Walk_Loop | 0,07 % | 0,52 % |
| rozciągnięte, Sitting_Idle_Loop | 0,49 % | 0,73 % |
| rozciągnięte, Crouch_Idle_Loop | 1,19 % | 1,45 % |
| rozciągnięte, Farm_Harvest | **1,25 %** | 1,17 % |
| ramiona w tułowiu, najgłębiej (wszystkie pozy) | 5,1 / 7,5 mm (L/P) | ok. 40–48 mm |
| przedramię w przedramieniu (FoldArms) | 31,8 mm | 44,7 mm |
| dłonie w udach (Sitting_Idle) | 49–50 mm | 45,7 mm |
| podeszwy w stojących animacjach | −6,5 … +18,2 mm | −9,2 … +20,4 mm |
| wierzchołki odrzucone > 0,6 m od szkieletu | 0 | 0 |

**Progi własne (W), co nie przeszło:**

- rozciągnięcia ≤ 0,5 % albo nie więcej niż odniesienie: **Farm_Harvest 1,25 % vs 1,17 %** (głęboki skłon, pachwiny). Pozostałe 22 animacje są poniżej odniesienia.
- podeszwy w stojących animacjach −5…+20 mm: **Yes −6,5 mm** (odniesienie −5,2 mm; animacja sama lekko ugina kolana).
- podeszwy w każdej animacji ±15 mm od odniesienia: **Crouch_Idle_Loop +46…+50 mm vs +31…+34 mm**. Wspólne `pelvis_scale` skaluje wysokość miednicy proporcjonalnie, co w przysiadzie unosi postać. W grze w Unity nie ma jeszcze dopasowania miednicy (Godot miał `PelvisFit`). Wejdzie w V0.4.

Objętość ciała spada w pozach przez skinning liniowy (LBS): Idle −2,8 %, Walk −4,0 %, siad −8,5 %, przysiad −12,4 %. Najwięcej traci odcinek lędźwiowy. Unity skinuje liniowo, a szkielet gry ma tylko trzy kręgi. Lepsze wyniki dadzą dopiero korekty (blend shapes) w V0.5. Te liczby są tylko raportowane, bez progu.

`rig_qa.py` (istniejące narzędzie): mesh, rig, alignment, weights, animation, collision: wszystko **ok**. Grip pominięty: brak siatki „Arms”, chwyt wraca w V0.5.

## Rendery (glina, siatka 10 cm, Cycles, `render.py`)

- `renders/angler_v0.1_body.jpg`: przód, bok, tył w pozie modelowanej, do tego T-poza szkieletu.
- `renders/angler_v0.1_poses_vs_villager.jpg`: 9 klatek animacji gry. Górny rząd to wędkarz, dolny mieszkaniec `mh_male_worker` w tych samych klatkach.
  - Postawa (pochylenie, ugięte kolana) pochodzi z animacji Quaternius i jest taka sama u obu. Tułów od miednicy do szyi: u wędkarza 9,4°, u mieszkańca 13,4° w przód. Kolana u obu 23,6°.
- `renders/angler_v0.1_vs_meshy.jpg`: obok obecne ciało gracza z gry (Meshy `anglers/spinning_retrieve`, bez wędki i kołowrotka). Ma 1,90 m w pozie, z czapką i podeszwami butów.

## Poprawki narzędzi przy okazji

- `rig_qa.py` przyjmuje teraz ścieżkę do dowolnego `.glb` obok `.json`.
- Znalezisko: `rig_qa.py` skaluje `pelvis_scale` w osi Y translacji miednicy, a w tych plikach korzeń obraca osie (pion to Z). Jego test podeszew przesuwał więc postać w przód zamiast w górę. `qa.py` skaluje oś pionową. W `rig_qa.py` tego nie zmieniałem.

## Czego V0.1 jeszcze nie ma (uczciwie)

- ubrania, włosów, brwi, oczu, zębów, tekstur skóry (V0.2);
- subdywizji i LOD (V0.4); oczodoły i usta są otwarte jak w siatce bazowej MakeHumana;
- kanału chwytu dłoni na rękojeści (V0.5, potrzebuje póz wędkarskich);
- dopasowania miednicy w grze (V0.4).

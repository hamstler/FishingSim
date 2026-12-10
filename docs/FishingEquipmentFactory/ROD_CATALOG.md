# Katalog wędek Project Precision (V0.4)

70 serii, 198 wędek (każda seria w 2–3 długościach). 27 serii to wędki, które gra już sprzedaje (`tools/tackle/generate_tackle.py`, ROD_SERIES + EXTRA_ROD_SERIES): katalog daje im geometrię i gięcie z fabryki, ich identyfikatory, marki, modele i długości zostają bez zmian. 43 serie są nowe i wypełniają luki, które pokazało badanie rynku (ROD_MARKET_STUDY.md). Marki są wymyślone (Ostoja, Kaminari, Borealis, Ironwood, Hokuto, Fjordline). Liczby to typowe zakresy rynku, żadna wędka nie przepisuje danych realnego produktu.

Oznaczenia jak w CAD_STANDARDS.md: (D) dane wejściowe, (S) z normy lub zwyczaju rynku, (P) przyjęte przez nas, (W) wyliczone przez model.

## Pliki

- `tools/equipment_factory/catalog/rod_series.py`: tabela serii. Każda seria ma długości, ciężar wyrzutu albo krzywą testową, żyłkę, akcję, moc, włókno, typ szczytu (rurka, pełny, szczytówka), rękojeść, przelotki, liczbę części albo „tele”, kolory i opis PL (D/P).
- `tools/equipment_factory/cad/rod_bend.py`: model gięcia blanku. Duże ugięcia (elastica), rozwiązanie blanku dla zadanej krzywej testowej i akcji, raport gięcia, sztywności przegubów dla gry (W).
- `tools/equipment_factory/cad/rod_catalog.py`: z serii robi specy `specs/catalog/rod_<seria>_<cm>.json` (198 plików), indeks `catalog/rod_catalog.json`, wykresy gięcia (`--charts DIR`) i tabelę poniżej. Pracuje równolegle, ~30 s.
- `tools/equipment_factory/cad/rod_catalog_build.py OUT [--jobs 4] id… | all`: buduje wędki przez `rod_build.py … --no-master`. Robi GLB gry z LOD-ami i `<id>.json`, bez osobnych brył części. Pomija wędkę, której GLB jest nowszy od specu.
- `tools/equipment_factory/cad/rod_lineup.py` + `rod_lineup_label.py`: zestawienia GLB gry obok siebie w skali 1:1 (Blender, headless, przez kolejkę), z podpisami.

## Gięcie (rod_bend.py)

- **Blank** to rurka o średnicy d(t) = d_szczyt + (d_dolnik − d_szczyt)·(1 − t)^q, gdzie t idzie od dolnika (0) do szczytu (1). Ścianka jest proporcjonalna do średnicy (`WALL_RATIO` włókna), przy szczycie ma minimum 0,42 mm. Opcjonalnie: pełny szczyt (350 mm) albo szczytówka (osobny, liniowy, pełny pręt z włókna szklanego). Moduły: szkło 32, kompozyt 62, węgiel 105, IM7 120, IM8 135, HM 150, jesion 11 GPa (S, wartości typowe dla blanków, nie dla samego włókna). EI = E·π/64·(D⁴ − (D − 2w)⁴).
- **Ugięcie** liczymy jako elastica dużych ugięć z ciężarem na szczycie. Całkowanie idzie od wolnego końca: dM/ds = −F·cos θ, dθ/ds = M/EI. Kąt na szczycie dobieramy bisekcją tak, żeby przy rękojeści θ = 0. Rękojeść (580 mm, rama gry) się nie ugina.
- **Krzywa testowa** (TC) to ciężar, przy którym szczyt pochyla się o 80°. Martwy ciężar dochodzi do 90° tylko asymptotycznie, więc rynkowe „90°” to w modelu 80° (P). Kalibracja: benchmark rod_spin_270_bench (2,70 m, 10–30 g, 12,4/1,7 mm) daje 0,905 lb przy q = 1.
- **Akcja** to udział obrotu przypadający na górną 1/3 blanku przy 10 % krzywej testowej, czyli w zakresie liniowym. Tak czyta się akcję przy lekkim obciążeniu. Progi: ExtraFast ≥ 0,76, Fast ≥ 0,68, ModerateFast ≥ 0,595, Moderate ≥ 0,505, niżej Slow. Cele: 0,80 / 0,72 / 0,64 / 0,55 / 0,46 (P).
- **Rozwiązanie blanku** (`solve_blank`):
  1. Średnica szczytu to udział akcji z 1,7 mm benchmarku, skalowany samopodobnie (k⁴ ~ TC·L²) i ograniczony zakresem rodziny.
  2. Dla wykładnika zbieżności q szukamy średnicy dolnika, przy której TC się zgadza.
  3. Blank musi przejść przez rdzeń gwintu uchwytu (17,4 mm, 352 mm od dolnika). Jeśli zabraknie średnicy, ścianka grubieje do 16 % średnicy.
  4. q szukamy na siatce 0,45–2,6 i doprecyzowujemy tak, żeby górna 1/3 dawała udział akcji.
- **Szczytówki** feederów i pickerów: moc blanku liczymy z najsztywniejszą szczytówką, którą potem dopasowujemy osobno (pręt ze szkła). Akcję mierzymy na blanku bez szczytówki, bo inaczej każdy feeder wyszedłby ExtraFast. Raport podaje też udział ze szczytówką (`top_third_share_with_quiver`) i jej ocenę w oz.
- **Ocena a model.** Rynek ocenia wędki ciężarem wyrzutu, a TC (lb) ≈ 0,85 × CW max (oz) (S). Wędki szklane, drewniane i kompozytowe są oceniane tak samo hojnie, ale gną się bardziej. Model celuje więc w ich TC × 0,6 (szkło, jesion) i × 0,8 (kompozyt) (P). Bez tego jesionowa spławikówka wychodziła na pełny pręt 22 mm.

**Wynik: wszystkie 198 wędek osiąga zadaną krzywą testową (`test_curve_reached` 1,0) i zmierzoną akcję równą deklarowanej.** Największy dolnik ma 17,9 mm (surf, sum), czyli mniej niż rdzeń gwintu. Najcięższy blank kompozytowy to sztywny surf, ~290 g.

## Gra (blok `game` w specu i w indeksie)

Pola RodData:
- Kind;
- Length;
- MaxLoad = 1,1 × górna żyłka (lb) × 0,4536 kg;
- Action = (0,80 − udział)/0,38, czyli 0 szybka … 1 wolna, jak w RodBendModel;
- ShockAbsorb (z ugięcia przy TC);
- CastMult;
- BlankColor, BlankFinish, WhipColor, TipColor, FoamGrip.

Do tego **JointStiffness**: 10 sztywności przegubów (N·m/rad), czyli EI/długość sekcji w środku każdej z 10 sekcji gry. RodBendModel może ich użyć zamiast swojego profilu z Action (na razie gra ich nie czyta, podpięcie czeka na zgodę).

## Kategorie poza grą

Castingi, muchówki i podlodówki gra obsługuje innymi metodami, a fabryka nie ma dla nich generatora (rod_cast.py, rod_fly.py). Szczegóły w ROD_MARKET_STUDY.md.

## Budowa i zestawienia

Zbudowane są wszystkie 198 wędek: `X:\Gra\equipment-factory-builds\rod_catalog\<id>\`, czyli `<id>.glb`, `_lod1..3.glb` i `<id>.json` z blokami `bend` i `game_rod_data`.
- Od V0.4.1 wszystkie poziomy mieszczą się w budżetach. Hero ma 57,6–80 tys. trójkątów, LOD1 ≤ 20 tys., LOD2 ≤ 6 tys., LOD3 ≤ 1,5 tys., łącznie 423 MB GLB hero.
- Dalekie przelotki długich wędek są grubiej siatkowane (`budget_fit` w `<id>.json`, PERFORMANCE_REPORT.md V0.4.1).
- Arkusze zestawień: `renders/rod_catalog_v0.4_*.jpg` (VISUAL_QA.md, V0.4).
- Od V0.5 wszystkie GLB mają UV, tangenty i tekstury z `OUT/textures` (MATERIAL_LIBRARY.md). Od V0.5.1 rękojeści korkowe mają gatunek korka według klasy blanku (flor, standard, aglomerat) i akcent z tyłu (gumokorek w karpiówkach, burl w pstrągówkach); `look.cork` w specu. GLB hero razem 705 MB. Zbliżenia materiałów: `renders/rod_materials_v0.5_*.jpg`.

Odtworzenie:
```
python -I cad/rod_catalog.py --charts DIR
python -I cad/rod_textures.py OUT/textures   # wspólne tekstury (budowa bierze je sama)
bash cad/rod_catalog_build.sh OUT 10 5 3      # 3 strumienie kolejki; IDS_FILE=lista FORCE=1 dla wybranych
bash cad/rod_lineup_all.sh OUT OUT/lineups
python -I cad/rod_catalog_stats.py OUT
python -I cad/rod_uv.py OUT OUT/textures       # UV i tekstury na gotowych GLB, bez przebudowy
python -I cad/rod_material_qa.py OUT OUT/material_qa.json
```

## Tabela

<!-- rod_catalog.py: tabela (generowana) -->

| Seria | Kategoria | Długości (m) | Cz. | Ciężar wyrzutu / TC | Żyłka (lb) | Akcja (zmierzona) | Moc | Włókno | Średnica dolnik/szczyt (mm) | Masa blanku (g) | Przelotki | W grze |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Kaminari Raiden (`raiden`) | spinning | 2.1, 2.4, 2.7 | 2 | 7–25 g | 6–14 | Fast (Fast) | M | carbon_im7 | 10.9/1.22 … 12.6/1.44 | 41 … 70 | 7 … 8 | tak |
| Hokuto Hikari UL (`hikari`) | ultralekki spinning | 1.8, 2, 2.2 | 2 | 1–7 g | 2–6 | Fast (Fast) | UL | carbon_im8 | 7.5/0.82 … 7.8/0.91 | 17 … 23 | 7 … 8 | tak |
| Ironwood Hammerhead (`hammerhead`) | ciężki spinning | 1.9, 2.2, 2.5 | 2 | 19–55 g | 15–30 | Fast (Fast) | H | carbon | 13.1/1.40 … 14.9/1.66 | 52 … 89 | 7 … 7 | tak |
| Borealis Nordlys Feeder (`nordlys`) | feeder | 3, 3.6, 3.9 | 3 | 30–70 g, szczytówka 1.0 oz | 6–12 | ModerateFast (ModerateFast) | M | carbon | 13.2/1.10 … 15.8/1.10 | 87 … 165 | 10 … 11 | tak |
| Ostoja Picker Plus (`picker_plus`) | lekki gruntowy | 2.4, 2.7, 3 | 2 | 9–25 g, szczytówka 0.8 oz | 3–8 | Moderate (Moderate) | L | composite | 9.1/0.90 … 10.5/0.90 | 44 … 77 | 9 … 10 | tak |
| Ironwood Silurus Pro (`silurus_pro`) | sumowy | 2.7, 3, 3.3 | 2 | 95–290 g | 30–65 | ModerateFast (ModerateFast) | XH | composite | 16.1/2.50 … 17.7/2.81 | 151 … 227 | 7 … 8 | tak |
| Borealis Fjell Match (`fjell_match`) | odległościówka | 3.9, 4.2, 4.5 | 3 | 5–19 g | 2–8 | ModerateFast (ModerateFast) | L | carbon_im7 | 10.4/1.70 … 11.0/1.70 | 73 … 96 | 13 … 14 | tak |
| Fjordline Bologna (`bologna`) | bolonka | 3.6, 4, 4.5 | tele | 5–25 g | 2–8 | ModerateFast (ModerateFast) | L | carbon | 11.2/1.80 … 12.0/1.80 | 78 … 114 | 5 … 6 | tak |
| Ostoja Jesion (`jesion`) | drewniana spławikówka | 2.4, 3, 3.6 | 2 | 5–19 g | 3–8 | Slow (Slow) | L | ash | 9.2/2.60 … 10.3/2.60 | 50 … 105 | 7 … 9 | tak |
| Ostoja Karp Classic (`karp_classic`) | karpiówka | 3, 3.6, 3.9 | 2 | 2.75 lb | 10–15 | Moderate (Moderate) | 2.75 lb | carbon | 14.8/3.06 … 15.4/3.40 | 107 … 162 | 5 … 6 | tak |
| Kaminari Koi (`koi`) | karpiówka | 3, 3.6, 3.9 | 2 | 3.25 lb | 12–18 | ModerateFast (ModerateFast) | 3.25 lb | carbon_im7 | 15.4/2.55 … 16.8/2.91 | 115 … 183 | 5 … 6 | tak |
| Borealis Polar Carp (`polar_carp`) | karpiówka | 3, 3.6, 3.9 | 2 | 3.50 lb | 12–20 | Fast (Fast) | 3.5 lb | carbon_hm | 15.2/1.84 … 16.8/2.10 | 110 … 179 | 5 … 6 | tak |
| Kaminari Kage Finesse (`kage`) | finesse | 1.9, 2.1, 2.3 | 2 | 2–12 g | 4–8 | ExtraFast (ExtraFast) | L | carbon_hm | 9.7/0.80 … 9.9/0.80 | 29 … 37 | 7 … 8 | tak |
| Kaminari Tsunami Jerk (`tsunami`) | jerkowy | 1.8, 2, 2.2 | 1 | 40–115 g | 40–80 | Fast (Fast) | XH | carbon | 16.3/1.80 … 16.3/1.80 | 71 … 92 | 6 … 7 | tak |
| Hokuto Yuki Trout (`yuki`) | pstrągowy | 1.7, 1.9, 2.1 | 2 | 1–6 g | 2–5 | Slow (Slow) | UL | glass | 6.1/1.43 … 6.4/1.59 | 20 … 27 | 7 … 8 | tak |
| Hokuto Sakura ML (`sakura`) | spinning średni | 2.1, 2.3, 2.5 | 2 | 5–20 g | 4–10 | ModerateFast (ModerateFast) | ML | carbon | 10.9/1.62 … 11.2/1.77 | 39 … 50 | 7 … 8 | tak |
| Ironwood Grizzly (`grizzly`) | bardzo ciężki spinning | 2.4, 2.7, 3 | 2 | 60–195 g | 50–80 | ModerateFast (ModerateFast) | XH | carbon | 14.4/2.26 … 15.6/2.56 | 79 … 119 | 7 … 8 | tak |
| Borealis Method Feeder (`method`) | method feeder | 3, 3.3, 3.6 | 3 | 18–55 g, szczytówka 0.9 oz | 6–12 | ModerateFast (ModerateFast) | M | carbon | 12.4/1.10 … 13.8/1.10 | 77 … 115 | 10 … 11 | tak |
| Ostoja Rzeczny Feeder (`river_feeder`) | feeder rzeczny | 3.6, 3.9, 4.2 | 3 | 75–135 g, szczytówka 1.5 oz | 8–15 | ModerateFast (ModerateFast) | H | carbon | 16.5/1.10 … 17.7/1.10 | 166 … 232 | 11 … 11 | tak |
| Ironwood Barbel Specimen (`barbel`) | specimen | 3.3, 3.6, 3.9 | 2 | 2.00 lb | 8–15 | Moderate (Moderate) | 2 lb | carbon | 14.0/2.96 … 13.8/3.00 | 107 … 133 | 7 … 7 | tak |
| Ostoja Teleskop (`telescope`) | teleskop | 3, 4, 5 | tele | 5–18 g | 3–8 | Slow (Slow) | L | glass | 8.4/2.18 … 10.5/2.40 | 70 … 190 | 5 … 7 | tak |
| Borealis Waggler Pro (`waggler`) | waggler | 3.6, 3.9, 4.2 | 3 | 6–19 g | 3–8 | Fast (Fast) | L | carbon_im7 | 10.9/1.30 … 11.9/1.42 | 73 … 100 | 12 … 14 | tak |
| Fjordline Lagoon (`lagoon`) | spławikowa | 3.3, 3.9, 4.5 | 3 | 5–17 g | 3–8 | ModerateFast (ModerateFast) | L | carbon | 10.3/1.70 … 11.1/1.70 | 58 … 98 | 12 … 14 | tak |
| Fjordline Sztorm Bolo (`sztorm`) | długa bolonka | 4.5, 5, 6 | tele | 10–30 g | 4–10 | ModerateFast (ModerateFast) | M | carbon | 12.4/1.80 … 13.8/1.80 | 122 … 205 | 6 … 8 | tak |
| Ostoja Stalker (`stalker`) | podchodówka | 2.7, 3, 3.3 | 2 | 3.00 lb | 10–18 | ModerateFast (ModerateFast) | 3 lb | carbon | 14.6/2.37 … 15.6/2.62 | 94 … 134 | 5 … 5 | tak |
| Kaminari Dragon Spod (`dragon`) | spodówka | 3.6, 3.9, 4.2 | 2 | 5.00 lb | 15–25 | Fast (Fast) | 5 lb | carbon_im7 | 17.8/2.20 … 17.8/2.26 | 185 … 286 | 6 … 6 | tak |
| Borealis Aurora (`aurora`) | karpiówka | 3.3, 3.6, 3.9 | 2 | 3.00 lb | 12–18 | ModerateFast (ModerateFast) | 3 lb | carbon_im8 | 15.4/2.62 … 16.3/2.85 | 126 … 169 | 5 … 6 | tak |
| Hokuto Mizu Area (`mizu_area`) | trout area | 1.8, 1.9, 2 | 2 | 0.5–3 g | 2–4 | Fast (Fast) | XUL | carbon_im8 | 6.2/0.70 … 6.2/0.70 | 12 … 13 | 8 … 8 | nowa |
| Hokuto Kawa Stream (`kawa_stream`) | strumieniowy | 1.8, 2, 2.2 | 2 | 2–10 g | 3–6 | Moderate (Moderate) | L | composite | 8.4/1.49 … 8.1/1.60 | 26 … 32 | 7 … 8 | nowa |
| Kaminari Shiro Drop Shot (`shiro_drop`) | drop shot | 2.1, 2.25, 2.4 | 2 | 3–14 g | 4–10 | ExtraFast (ExtraFast) | ML | carbon_hm | 10.0/0.80 … 10.2/0.80 | 34 … 41 | 8 … 8 | nowa |
| Kaminari Kurogane Jig (`kurogane_jig`) | jigowy | 2.4, 2.55, 2.7 | 2 | 10–35 g | 8–15 | ExtraFast (ExtraFast) | MH | carbon_hm | 12.4/0.90 … 13.1/0.90 | 62 … 77 | 8 … 8 | nowa |
| Kaminari Raijin Bigbait (`raijin_bigbait`) | bigbait | 2.3, 2.5 | 2 | 40–120 g | 30–60 | Fast (Fast) | XH | carbon_im7 | 15.9/1.80 … 16.4/1.87 | 92 … 107 | 7 … 7 | nowa |
| Ironwood Tracker (`tracker`) | spinning średnio-ciężki | 2.4, 2.7, 3 | 2 | 13–40 g | 10–20 | Fast (Fast) | MH | carbon | 12.9/1.44 … 14.4/1.66 | 65 … 102 | 7 … 8 | nowa |
| Ironwood Zander Vertical (`zander_vertical`) | pionowy z łodzi | 1.8, 1.95, 2.1 | 1 | 7–25 g | 8–15 | ExtraFast (ExtraFast) | M | carbon_hm | 11.2/0.90 … 11.8/0.90 | 36 … 48 | 7 … 7 | nowa |
| Ostoja Kleń (`klen`) | rzeczny spinning | 2.4, 2.7 | 2 | 5–20 g | 4–10 | Moderate (Moderate) | ML | composite | 10.1/2.05 … 10.4/2.18 | 54 … 67 | 8 … 8 | nowa |
| Ostoja Wierzba (`wierzba`) | szklany spinning | 2.1, 2.4, 2.7 | 2 | 9–40 g | 6–14 | Slow (Slow) | M | glass | 10.2/2.55 … 10.8/2.60 | 70 … 106 | 7 … 8 | nowa |
| Borealis Sølv (`solv`) | spinning uniwersalny | 2.1, 2.4, 2.7 | 2 | 7–25 g | 6–12 | Fast (Fast) | M | carbon_im8 | 10.8/1.22 … 12.2/1.44 | 40 … 65 | 7 … 8 | nowa |
| Borealis Havørn Sea Trout (`havorn`) | trociowy | 2.7, 3, 3.3 | 2 | 10–40 g | 10–20 | ModerateFast (ModerateFast) | M | carbon_im7 | 12.9/2.09 … 13.7/2.31 | 71 … 100 | 8 … 9 | nowa |
| Fjordline Skerry (`skerry`) | morski spinning | 2.7, 3 | 2 | 30–90 g | 20–40 | Fast (Fast) | H | carbon | 16.1/1.81 … 16.7/1.91 | 112 … 136 | 8 … 8 | nowa |
| Fjordline Pilk Boat (`pilk`) | łodziowy | 1.8, 2.1, 2.4 | 2 | 75–240 g | 30–50 | ModerateFast (ModerateFast) | XH | composite | 15.3/2.19 … 16.7/2.58 | 86 … 145 | 6 … 7 | nowa |
| Borealis Polarlys Light (`polarlys`) | lekki spinning | 2, 2.2, 2.4 | 2 | 3–15 g | 4–8 | ModerateFast (ModerateFast) | L | carbon_im8 | 10.4/1.47 … 10.4/1.61 | 31 … 39 | 8 … 8 | nowa |
| Ironwood Esox (`esox`) | szczupakowy | 2.4, 2.7 | 2 | 20–80 g | 20–40 | Fast (Fast) | XH | carbon_im7 | 15.0/1.71 … 15.7/1.82 | 86 … 107 | 7 … 8 | nowa |
| Ostoja Teleskop Spin (`tele_spin`) | teleskopowy spinning | 2.1, 2.4, 2.7 | tele | 9–30 g | 6–12 | Moderate (Moderate) | M | composite | 11.0/2.12 … 11.5/2.41 | 54 … 82 | 7 … 8 | nowa |
| Hokuto Kaze Perch (`kaze`) | okoniowy | 1.95, 2.1, 2.25 | 2 | 2–8 g | 3–6 | Fast (Fast) | UL | carbon_im7 | 8.1/0.90 … 8.3/0.95 | 22 … 27 | 7 … 8 | nowa |
| Ostoja Leszcz Feeder (`leszcz_feeder`) | feeder | 3.3, 3.6, 3.9 | 3 | 35–90 g, szczytówka 1.5 oz | 6–12 | Moderate (Moderate) | M | composite | 13.2/1.10 … 14.2/1.10 | 135 … 193 | 10 … 11 | nowa |
| Borealis Fjern Distance Feeder (`fjern`) | feeder dystansowy | 3.9, 4.2, 4.5 | 3 | 55–135 g, szczytówka 1.4 oz | 8–15 | Fast (Fast) | H | carbon_im8 | 16.8/1.10 … 17.6/1.10 | 183 … 329 | 11 … 12 | nowa |
| Kaminari Shin Picker (`shin_picker`) | picker | 2.4, 2.7, 3 | 2 | 5–25 g, szczytówka 0.5 oz | 3–8 | ModerateFast (ModerateFast) | L | carbon_im7 | 10.0/0.90 … 11.5/0.90 | 38 … 64 | 9 … 10 | nowa |
| Fjordline Harbour Commercial (`harbour`) | feeder komercyjny | 3, 3.3 | 2 | 14–40 g, szczytówka 0.7 oz | 6–10 | ModerateFast (ModerateFast) | ML | carbon | 11.5/1.10 … 12.5/1.10 | 66 … 86 | 10 … 10 | nowa |
| Ironwood Heavy River (`heavy_river`) | feeder rzeczny ciężki | 3.9, 4.2, 4.5 | 3 | 90–185 g, szczytówka 1.9 oz | 10–18 | ModerateFast (ModerateFast) | XH | carbon | 17.6/1.10 … 17.4/1.10 | 212 … 375 | 11 … 12 | nowa |
| Hokuto Tsuki Light Feeder (`tsuki`) | lekki feeder | 3, 3.3, 3.6 | 3 | 18–45 g, szczytówka 0.7 oz | 4–10 | Moderate (Moderate) | ML | carbon | 11.8/1.10 … 12.9/1.10 | 68 … 102 | 10 … 11 | nowa |
| Ostoja Węgorz Ledger (`wegorz`) | gruntowy specimen | 3, 3.3, 3.6 | 2 | 1.75 lb | 8–15 | Moderate (Moderate) | 1.75 lb | composite | 12.2/2.58 … 13.1/2.83 | 103 … 144 | 6 … 7 | nowa |
| Borealis Suvi Tench (`suvi_tench`) | linowy | 3.3, 3.6 | 2 | 1.50 lb | 6–12 | Moderate (Moderate) | 1.5 lb | carbon_im7 | 13.2/2.75 … 13.5/2.88 | 92 … 106 | 7 … 7 | nowa |
| Ironwood Wels Ledger (`wels_ledger`) | sumowy gruntowy | 3, 3.3, 3.6 | 2 | 5.00 lb | 40–80 | ModerateFast (ModerateFast) | 5 lb | composite | 17.1/2.69 … 17.9/2.94 | 191 … 280 | 8 … 9 | nowa |
| Ostoja Gruntówka Klasyczna (`gruntowka`) | gruntowy | 2.7, 3, 3.3 | 2 | 19–55 g | 6–14 | Moderate (Moderate) | M | glass | 11.3/2.22 … 12.9/2.56 | 106 … 168 | 8 … 9 | nowa |
| Ostoja Karp Junior (`karp_junior`) | karpiówka | 3, 3.3, 3.6 | 2 | 2.75 lb | 10–15 | Moderate (Moderate) | 2.75 lb | composite | 13.7/2.89 … 14.6/3.17 | 129 … 180 | 5 … 6 | nowa |
| Ironwood Marker (`marker`) | markerówka | 3.6, 3.9 | 2 | 3.50 lb | 15–25 | Fast (Fast) | 3.5 lb | carbon_im7 | 16.8/2.20 … 17.1/2.20 | 162 … 184 | 6 … 6 | nowa |
| Fjordline Nordkapp Long Range (`nordkapp`) | karpiówka dystansowa | 3.9, 4.2 | 2 | 3.75 lb | 15–20 | Fast (Fast) | 3.75 lb | carbon_hm | 17.1/2.13 … 17.7/2.21 | 185 … 215 | 6 … 6 | nowa |
| Hokuto Kinu Carp (`kinu`) | lekka karpiówka | 3, 3.3, 3.6 | 2 | 2.50 lb | 8–15 | Moderate (Moderate) | 2.5 lb | carbon_im7 | 15.0/2.98 … 15.3/3.27 | 103 … 137 | 5 … 6 | nowa |
| Borealis Isbre (`isbre`) | karpiówka | 3.6, 3.9 | 2 | 3.25 lb | 12–18 | ModerateFast (ModerateFast) | 3.25 lb | carbon_im8 | 16.1/2.79 … 16.6/2.91 | 152 … 176 | 6 … 6 | nowa |
| Ironwood Esox Deadbait (`esox_deadbait`) | szczupakowa gruntowa | 3.6, 3.9 | 2 | 3.00 lb | 15–25 | ModerateFast (ModerateFast) | 3 lb | carbon | 16.1/2.74 … 16.6/2.85 | 157 … 182 | 6 … 6 | nowa |
| Kaminari Karpik Stalker (`karpik`) | podchodówka | 2.4, 2.7, 3 | 2 | 2.75 lb | 10–15 | ModerateFast (ModerateFast) | 2.75 lb | carbon_im7 | 14.0/2.19 … 14.8/2.44 | 73 … 106 | 5 … 5 | nowa |
| Ostoja Rakieta Spod (`rakieta`) | spodówka | 3.6, 3.9 | 2 | 4.50 lb | 15–25 | Fast (Fast) | 4.5 lb | composite | 17.9/2.20 … 17.7/2.20 | 291 … 344 | 6 … 6 | nowa |
| Kaminari Sora Pellet Waggler (`sora_match`) | pellet waggler | 3.6, 3.9, 4.2 | 3 | 8–25 g | 4–10 | Fast (Fast) | M | carbon_hm | 11.2/1.39 … 12.0/1.51 | 75 … 101 | 12 … 14 | nowa |
| Ostoja Rzeczna Odległościówka (`rzeczna_odl`) | odległościówka | 3.9, 4.2, 4.5 | 3 | 10–30 g | 3–8 | ModerateFast (ModerateFast) | ML | composite | 12.0/1.70 … 12.7/1.70 | 127 … 165 | 13 … 14 | nowa |
| Hokuto Hane Light Bolo (`hane_bolo`) | lekka bolonka | 4, 5, 6 | tele | 3–14 g | 2–6 | Fast (Fast) | UL | carbon_im8 | 10.4/1.27 … 12.8/1.61 | 74 … 165 | 6 … 8 | nowa |
| Fjordline Tide Bolo (`tide_bolo`) | długa bolonka | 6, 7, 8 | tele | 10–30 g | 4–10 | ModerateFast (ModerateFast) | M | carbon_im7 | 13.4/1.80 … 15.3/1.80 | 194 … 337 | 8 … 10 | nowa |
| Borealis Strøm Trotting (`strom`) | przepływanka | 3.9, 4.2, 4.5 | 3 | 3–12 g | 2–6 | Moderate (Moderate) | UL | carbon | 8.5/1.70 … 8.9/1.70 | 53 … 69 | 13 … 14 | nowa |
| Kaminari Tsuri Tele Float (`tsuri_tele`) | teleskop spławikowy | 3, 3.6, 4.2 | tele | 5–19 g | 3–8 | ModerateFast (ModerateFast) | L | carbon | 10.2/1.68 … 11.8/2.01 | 51 … 98 | 5 … 6 | nowa |
| Ironwood Surf Titan (`surf_titan`) | surf | 4.2, 4.5 | 3 | 100–245 g | 15–30 | Fast (Fast) | XH | carbon_im7 | 17.7/2.34 … 17.6/2.45 | 340 … 386 | 7 … 8 | nowa |
| Borealis Kyst Surf (`kyst_surf`) | surf | 3.9, 4.2, 4.5 | 3 | 80–175 g | 12–25 | ModerateFast (ModerateFast) | H | carbon | 17.1/2.93 … 17.8/3.19 | 193 … 287 | 7 … 8 | nowa |

<!-- koniec tabeli -->

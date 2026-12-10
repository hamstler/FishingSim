# Studium rynku wędek (katalog serii V1)

Data: 2026-12-09. Cel: zebrać **typowe zakresy** parametrów wędek z kategorii, jakie sprzedają sklepy wędkarskie, i na ich podstawie zaprojektować ~70 własnych serii (`tools/equipment_factory/catalog/rod_series.py`).

## Zasady

- Bierzemy tylko zakresy typowe dla kategorii: długości, ciężary wyrzutu, krzywe testowe, liczbę składów, liczbę i średnice przelotek, rodzaj rękojeści.
- Nie przenosimy danych konkretnego modelu (nazwa, kolorystyka, rozmieszczenie przelotek, cena). Wszystkie serie mają własne nazwy i jedną z sześciu wymyślonych marek: Ostoja, Kaminari, Borealis, Ironwood, Hokuto, Fjordline.
- Oznaczenia jak w pozostałych dokumentach:
  - (S) zakres typowy z rynku;
  - (P) wybór generatora;
  - (W) wyprowadzone z modelu fizycznego;
  - (D) wymiar z rysunku. Takich tu nie ma.

## Źródła przejrzane (tylko do zakresów)

- Tabele mocy i akcji (UL…XH):
  - [sportsmans.com](https://www.sportsmans.com/fishing-rod-action-chart)
  - [fishusa.com](https://www.fishusa.com/learn/rod-power-vs-action/)
  - [norrik.com](https://norrik.com/fishing-rod-weight-chart/)
  - [Kentucky Afield](https://fw.ky.gov/Kentucky-Afield/Pages/Kentucky-Afield-Outdoors--Power-vs-Action.aspx)
  - [wired2fish](https://www.wired2fish.com/fishing-tips/fishing-rods-understanding-lengths-powers-and-actions)
- Feedery (długość, ciężar wyrzutu, szczytówki w oz):
  - [anglingdirect.co.uk](https://anglingdirect.co.uk/preston-ascension-feeder-fishing-rod)
  - [fishmatrix.co.uk](https://www.fishmatrix.co.uk/es/product/matrix-aquos-ultra-d-feeder-rods)
  - [decathlon.co.uk](https://www.decathlon.co.uk/p/sensitiv-5-heavy-feeder-fishing-rod-3-60m/_/R-p-195932)
  - [fish.shimano.com](https://fish.shimano.com/en-GB/product/rods/coarse/feeder/p-aero-x3-coarse.html)
- Karpiówki (krzywa testowa, przelotka 40/50 mm, spod/marker):
  - [kordatackle.com](https://kordatackle.com/knowledge/a-complete-guide-to-fishing-rods-for-carp)
  - [bigcarptackle.com](https://bigcarptackle.com/blogs/news/beginners-guide-to-carp-rods)
  - [anglingdirect.co.uk](https://anglingdirect.co.uk/discover-carp-rod)
  - [gooutdoors.co.uk](https://www.gooutdoors.co.uk/products/westlake-3k-carp-rod-12ft-3lb-black-511159)
- Match, waggler i bolonki:
  - [fishmatrix.co.uk](https://www.fishmatrix.co.uk/home/product/matrix-ethos-xr-w-13ft-waggler-rod)
  - [en.daiwa.de](https://en.daiwa.de/ninja_x_bolo--9098m1.html)
  - [baltijoszvynas.lt](https://baltijoszvynas.lt/en/1597095/delphin-bolonex-400cm-30g)
  - [ultimateangling.com](https://ultimateangling.com/ie/fishing-rods/ultimate-supreme-bolognese-rod)
  - [knfishing.com](https://knfishing.com/en-us/e-shop/rods/mikado-mft-bolognese-rod-600m-25g)
- Surf:
  - [fish.shimano.com](https://fish.shimano.com/en-GB/product/rods/surfcasting/p-beastmaster-k-surf-3pc.html)
  - [uttings.co.uk](https://www.uttings.co.uk/c1724-beachcaster-rods)
- Trout area:
  - [fish.shimano.com](https://fish.shimano.com/pl-PL/product/rods/troutrods/area/p-technium-as-trout-area.html)
  - [konger.com](https://konger.com/en/kamatsu/12581-trout-area-marksman-spin-180cm-1-3g-wedka-kamatsu-5901393259141.html)
- Muchówki:
  - [tridentflyfishing.com](https://tridentflyfishing.com/blog/line-weight-chart/)
  - [ECHO two hand chart](https://cdn.shopify.com/s/files/1/0022/3854/5969/files/2019_ECHO_Two_Hand_Line_Recommendations.pdf)
- Podział kategorii w polskich sklepach:
  - [decathlon.pl](https://www.decathlon.pl/c/htc/jakie-sa-rodzaje-wedek-klasyfikacja-sprzetu-wedkarskiego_05c53eb4-7c62-414c-9d33-a75746e2a8dd)
  - [sportano.pl](https://sportano.pl/wedkarstwo?p=3)
- Pomiar gięcia:
  - [Common Cents System](https://common-cents.info/): ERN to moc, AA to kąt akcji.
  - Zbieżność blanków i grubość ścianki: [patent US4464856](https://patents.google.com/patent/US4464856), arkusze producentów blanków.

## Kategorie i typowe zakresy (S)

Tabela kategorii:

| Kategoria | Długość | Ciężar wyrzutu / moc | Linka | Składy | Przelotki | Rękojeść |
|---|---|---|---|---|---|---|
| Trout area | 1,8–2,0 m | 0,5–4,5 g (XUL) | 2–4 lb | 2 | 8–10, małe (stripper 12–16 mm), niskie | krótki, smukły korek |
| Ultralight / stream | 1,8–2,2 m | 1–8 g | 2–6 lb | 2 | 7–9, stripper 16–20 | korek dzielony |
| Drop shot / finezja | 2,1–2,4 m | 3–15 g | 4–10 lb | 2 | 8–10 | korek lub EVA, szczytówka pełna lub cienka |
| Spinning L/ML | 2,1–2,7 m | 3–21 g | 4–10 lb | 2 | 7–9, stripper 20–25 | korek dzielony |
| Spinning M (uniwersalny) | 2,4–2,7 m | 7–35 g | 6–14 lb | 2 | 8, stripper 25 | korek dzielony |
| Jig (sandacz) | 2,4–2,7 m | 10–40 g | 8–15 lb | 2 | 8–9 | dzielony, krótki przód |
| Spinning MH/H, szczupak | 2,4–3,0 m | 15–60 g | 10–25 lb | 2 | 8, stripper 25–30 | EVA |
| Jerk / bigbait | 1,8–2,4 m | 30–150 g | 30–80 lb plecionki | 1–2 | 7–8, mocne dwunożne | EVA |
| Morski spinning / troć | 2,7–3,3 m | 10–60 g | 10–25 lb | 2 | 8–9, stripper 25–30 | EVA, długa |
| Pilker / łodziowy | 1,8–2,4 m | 80–300 g | 20–50 lb | 1–2 | 6–8, dwunożne | EVA |
| Sumowy | 2,7–3,3 m | 100–400 g | 40–100 lb | 2 | 7–8, ciężkie | EVA |
| Picker | 2,4–3,0 m | do 20–40 g | 3–8 lb | 2 + 2–3 szczytówki | 9–11 | korek lub EVA |
| Feeder lekki/średni | 3,0–3,6 m | 30–80 g, szczytówki 0,5–2 oz | 4–10 lb | 3 + 3 szczytówki | 10–12, stripper 20–25 | długi, EVA lub korek |
| Feeder ciężki / rzeczny | 3,6–4,5 m | 80–200 g, szczytówki 2–5 oz | 8–15 lb | 3 + 3 szczytówki | 10–12, stripper 25–30 | długi, EVA |
| Method feeder | 2,7–3,6 m | 30–80 g | 6–12 lb | 2–3 | 9–10 | EVA |
| Karpiówka podchodowa | 2,4–3,0 m (8–10 ft) | 2,75–3,5 lb | 10–15 lb | 1–2 | 5–6, stripper 40 mm | skrócona EVA |
| Karpiówka | 3,6–3,9 m (12–13 ft) | 2,75–3,5 lb (3 lb uniwersalna) | 12–18 lb | 2 | 5–6, stripper 50 mm | skrócona lub pełna, shrink/EVA |
| Spod / marker | 3,6–3,9 m | 4–5 lb | 15–20 lb, plecionka | 2 | 5–6, stripper 50 mm | pełna |
| Odległościówka / match / waggler | 3,6–4,5 m (12–15 ft) | do 15–30 g | 2–8 lb | 3 | 12–14 małych, wysokie stopki | smukły korek |
| Bolonka (teleskop) | 4–8 m | 5–30 g | 2–8 lb | 4–8 teleskopowych | 7–9, wysokie stopki | krótki EVA/korek |
| Teleskop spławikowy | 3–5 m | 5–30 g | 2–8 lb | 3–5 teleskopowych | 5–7 | brak lub krótki |
| Surf | 3,9–4,5 m | 80–250 g | 15–30 lb + przypon strzałowy | 3 | 6–8, stripper 40–50 mm | długa EVA/shrink |
| Casting (multiplikator) | 1,8–2,3 m (6'–7'6") | 7–60 g | 8–25 lb | 1–2 | przelotki na górze, spust | spust (trigger) |
| Muchówka | 2,4–3,0 m (8–10 ft), dwuręczne 3,6–4,5 m | linka #3–#10 | — | 4 | wężykowe + 1–2 stripper | uchwyt na końcu, korek |
| Podlodowa | 0,3–1,0 m | — | — | 1 | 2–4 | korek/EVA, czasem z kołowrotkiem w rękojeści |

Uwagi z rynku:
- **Akcja** mówi, gdzie wędka się gnie. Przy szybkiej pracuje górna 1/3, przy średniej górna połowa, przy wolnej (parabolicznej) prawie cały blank. **Moc** to obciążenie i ciężar wyrzutu. Producenci podają je różnie, nie ma wspólnej normy (patrz CCS).
- **Krzywa testowa** (karp, surf, wędki brytyjskie) to obciążenie, które zgina szczytówkę o 90° względem rękojeści. Reguła rynkowa: optymalny ciężar wyrzutu w oz ≈ krzywa testowa w lb.
- **Feeder:** ciężar wyrzutu rośnie z długością, od 30–40 g przy 3,0–3,4 m do 120–150 g przy 3,9–4,2 m. Szczytówki w komplecie są w oz.
- **Karp:** przelotka 40 mm na 10 ft, 50 mm na 12 ft i na spod/marker. Wędki 3,5–3,75 lb służą do dalekich rzutów.
- **Bolonki:** 5–7 m, 5–7 składów teleskopowych, długość transportowa ~1,3–1,45 m, masa 240–530 g.

## Gry nie obejmują (na razie)

Kategorie poza grą:
- **Casting:** wymaga multiplikatora, przelotek na górze blanku i uchwytu ze spustem.
- **Muchówka:** wymaga uchwytu na końcu rękojeści, przelotek wężykowych i linki muchowej.
- **Podlodowa.**

W Fishfold są tylko kołowrotki o stałej szpuli. `RodRig` zakłada kołowrotek pod blankiem, a `RodKind` zna Float, Spinning, Bottom i Carp. Te kategorie są tu opisane dla kompletności. Katalog V1 ich nie zawiera: potrzebują własnych modułów (`cad/rod_cast.py`, `cad/rod_fly.py`) i zmian w grze. Kategorie z kołowrotkiem o stałej szpuli, łącznie z teleskopami, buduje `cad/rod_spin.py`.

## Co z tego wynika dla katalogu (P)

- 70 serii:
  - 39 serii już istniejących w grze (`tools/tackle/generate_tackle.py`, te same identyfikatory, kolory blanku i omotek z `NATURAL`);
  - 31 nowych, uzupełniających luki: trout area, drop shot, jig, troć, morski, pilker, bigbait, sandacz z łodzi, cięższe feedery, marker, dalekie karpiówki, match pod pellet waggler, lekka i długa bolonka, surf.
- Każda seria ma 2–4 długości z rynku (S). Moc i ciężar wyrzutu skalują się z długością tak, jak na rynku: dłuższy feeder dźwiga więcej, dłuższy spinning ma nieco wyższą górną granicę.
- Gięcie liczy model belki (patrz `ROD_CATALOG.md`, część „Gięcie”):
  - profil średnicy i ścianki blanku oraz moduł włókna (W);
  - z nich sztywność EI(s), krzywa testowa, kąt akcji, krzywe ugięcia przy 25/50/100 % krzywej testowej;
  - sztywności 10 przegubów `RodBendModel` i parametry `RodData` (`Action`, `MaxLoad`).

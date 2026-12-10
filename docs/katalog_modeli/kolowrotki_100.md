# Katalog 100 kołowrotków: wzorce, rozmiary i odniesienia graficzne

Stan: 2026-12-09. Podstawa do modelowania w fabryce `tools/equipment_factory` (Project Precision). Dane w [kolowrotki_100.csv](kolowrotki_100.csv): jeden wiersz na rozmiar.

## Zasady

- **Wzorzec, nie licencja.** Prawdziwe modele służą wyłącznie jako źródło wymiarów, proporcji i budowy. W grze każdy kołowrotek nosi zmyśloną markę (Ostoja, Kaminari, Borealis, Ironwood, Hokuto, Fjordline) i własną nazwę (kolumna `nazwa_w_grze`). Nazwa nie może przypominać znaku towarowego. Nie kopiujemy też logo, napisów, charakterystycznych grafik ani kolorystyki serii.
- **Liczby tylko ze źródła.** Każda liczba pochodzi ze strony producenta albo sklepu podanej w kolumnie `zrodlo`; wymiary szpuli mają osobną kolumnę `zrodlo_wymiarow`. Wszystkie strony odczytano 2026-12-09 (`data_odczytu`). Czego nie podano, oznacza „brak”. Jedyna wartość wyliczona to kolumna `srednica_nawoju_szac_mm`, opisana niżej.
- **Bez kołowrotków muchowych i morskich.** Wyjątki to mocne spinningi i multiplikatory sumowe oraz trollingowe, używane w wodach śródlądowych (sum, szczupak, troć jeziorowa, Wielkie Jeziora).
- **Zdjęcia.**
  - Do `X:\Gra\FishingSim\build\reel_refs\<id>\` (poza repozytorium) pobrano tylko zdjęcia na wolnych licencjach z Wikimedia Commons. Każde ma obok plik `*.LICENSE.txt` z autorem, licencją i adresem.
  - Zdjęcia producentów i sklepów są tylko linkowane: link do strony produktu jest w kolumnie `zrodlo`.
  - Zdjęcia CC BY i CC BY-SA wymagają podania autora, gdyby kiedykolwiek miały trafić gdziekolwiek poza warsztat. Do gry nie trafiają.

## Liczby

| | |
|---|---|
| modele (wzorce) | 100 |
| rozmiary (wiersze CSV) | 291 |
| rozmiary z pełnym kompletem podstawowym (przełożenie, nawój na obrót korbki, masa, hamulec, łożyska, pojemność żyłki) | 191 |
| rozmiary z kompletem i średnicą szpuli od producenta | 83 |
| modele z pełnymi danymi we wszystkich rozmiarach | 58 |
| modele, dla których producent podaje średnicę szpuli lub skok | 27 |
| zdjęcia na wolnych licencjach pobrane lokalnie | 53, przypisane do 30 wzorców (CC BY-SA 4.0 26, CC BY-SA 3.0 9, CC0 8, Public domain 4, CC BY 4.0 4, CC BY 3.0 2) |

Braki według pola (liczba rozmiarów z „brak”): przelozenie 2, nawoj_cm_na_obrot 67, masa_g 24, hamulec_max_kg 23, lozyska 24, zylka_mm_m 19, srednica_szpuli_mm 192.

Skąd biorą się braki:
- Producenci z USA (Abu Garcia, Penn, Zebco, Lew's, Pflueger) podają masę w uncjach, a często nie podają jej wcale. Nie podają też nawoju na obrót korbki (zwykle tylko IPT; nie przeliczałem go, jeśli nie był podany). Pojemności podają w lb/yd. Te pojemności przeliczono (1 lb = 0,4536 kg, 1 yd = 0,9144 m, 1 oz = 28,35 g); „8 lb-251 m” oznacza żyłkę o wytrzymałości 8 lb.
- Wymiary szpuli podają:
  - Shimano Japonia: średnica i skok szpuli, a dla multiplikatorów średnica i szerokość;
  - Daiwa Europa: średnica wargi szpuli („spool lip”);
  - Daiwa DE: skok szpul big pit;
  - Okuma: katalog centerpinów i Convector;
  - FishUSA: centerpiny Raven i Okuma Sheffield.
- Wymiary gabarytowe korpusu (`wymiary_mm`) praktycznie nigdzie nie są publikowane. Trzeba je mierzyć ze zdjęć, z warga szpuli jako skalą.

### Szacunek średnicy nawoju

`srednica_nawoju_szac_mm` = nawój na obrót korbki [cm] × 10 / (π × przełożenie). To średnia średnica pełnego nawoju, na którym producent mierzy nawój. Jest bliska średnicy wargi szpuli.

Sprawdzenie na danych Shimano, które podają obie liczby:

| Model | Szacunek | Producent |
|---|---|---|
| Stella C2500S | 43,7 mm | 44 mm |
| Stella 4000 | 52,3 mm | 52 mm |
| Curado DC 200 | 34,8 mm | 35 mm |

Rozbieżność jest poniżej 1 mm. Szacunku można więc użyć jako `spool.lip_radius × 2`, gdy producent nie podaje średnicy. Szacunek nie dotyczy centerpinów (przełożenie 1:1) ani spincastów: ich nawój mierzy się na stożku pod osłoną.

## Typy i ich budowa

| Kod | Typ | Co go wyróżnia na modelu |
|---|---|---|
| SPIN_FD | spinningowy, przedni hamulec | pokrętło hamulca na czole szpuli, korpus z pokrywą, stopka na nóżce, rotor z kabłąkiem |
| SPIN_FD_UL / SPIN_HD | ultralekki / mocny | ta sama architektura; skala 500–1000 albo 6000–8000, grubsza nóżka i korbka z gałką T |
| SPIN_RD | tylny hamulec | szpula bez pokrętła (krótka, z kapturkiem), pokrętło hamulca z tyłu korpusu, zwykle dłuższy tył |
| FREESPOOL_FD / _RD, SPIN_FREE | wolny bieg | dźwignia lub przełącznik z tyłu korpusu, drugie pokrętło (hamulec wolnego biegu) na tyle |
| BIGPIT / BIGPIT_FS | big pit | szpula stożkowa, bardzo długa (skok 35–45 mm), średnica 60–80 mm, często wolny skok i ślimak, korbka z dużą gałką |
| FEEDER_MATCH / FEEDER_DIST | feeder, match | korpus 3000–5000 z płytką szpulą o długim skoku, często dwie szpule, czasem szybki hamulec (QD) |
| BC_LP / _BFS / _BIG | multiplikator niskoprofilowy | asymetryczny korpus „palmowy”, szpula w poprzek wędki, prowadnik linki (levelwind), gwiazda hamulca przy korbce, płytka z hamulcem odśrodkowym lub magnetycznym, kciukowy przycisk sprzęgła |
| BC_ROUND / _CAT | multiplikator okrągły | dwa okrągłe boki na słupkach, szpula 33–60 mm, pokrętło nastawy, często klik |
| TROLL_LC* | trolling z licznikiem | jak multiplikator okrągły albo LP, z licznikiem linki na górze ramy, przełącznik klika |
| SPINCAST | spincast | zamknięta kopułka z otworem, przycisk zwalniający z tyłu, pokrętło hamulca, nóżka nad wędką |
| UNDERSPIN | underspin | spincast pod wędką: spust zamiast przycisku, zwykle mniejszy |
| CENTERPIN | centerpin | szprychowy bęben 100–120 mm na osi, bez przekładni, dwie gałki na bębnie, płytka z zapadką klika |
| ICE_INLINE / ICE_SPIN / ICE_STRAIGHT | podlodowe | inline: bęben w osi wędki, mała korbka lub dźwignia, zwalniacz; mini spinning 300–500; prosty bęben na stopce |

## Tabela modeli

Zakresy z kolumny CSV. „dane: pełne” znaczy, że każdy rozmiar ma przełożenie, nawój, masę, hamulec, łożyska i pojemność żyłki.

### Spinningowe z przednim hamulcem (23)

| id | typ | wzorzec (tylko wymiary i kształt) | nazwa w grze | rozmiary | przełożenie | masa g | hamulec kg | śr. szpuli mm (producent) | dane | zdjęcia wolne |
|---|---|---|---|---|---|---|---|---|---|---|
| R001 | SPIN_FD | [Shimano Stella FK](https://fish.shimano.com/en-GB/product/reels/spinning/frontdrag/a075f00003e22p2qaa.html) | Hokuto Szczyt | 1000, C2500S, 2500 / 2500S, C3000, 4000, C5000 | 5.1–6.4 | 165–260 | 3–11 | 44–52 | pełne | 1 |
| R002 | SPIN_FD | [Shimano Vanquish FC](https://fish.shimano.com/en-GB/product/reels/spinning/frontdrag/a075f00003slvm7qac.html) | Hokuto Pióro | C2000S, C2500S, 2500S, C3000, 4000, C5000 | 5.1–6.4 | 145–220 | 3–11 | 43–52 | pełne | 0 |
| R003 | SPIN_FD | [Shimano Stradic FM](https://fish.shimano.com/en-GB/product/reels/spinning/frontdrag/a075f00003slvodqas.html) | Kaminari Burza | 1000, C2000S, C2500S, 2500, C3000, 4000, C5000 | 5.1–6.4 | 185–290 | 3–11 | 43–52 | pełne | 1 |
| R004 | SPIN_FD | [Shimano Twin Power FE](https://fish.shimano.com/en-GB/product/reels/spinning/frontdrag/a075f00003slw5kqac.html) | Kaminari Grom | C2000S, 2500 / 2500S, C3000, 4000, C5000 | 4.4–6.4 | 175–265 | 3–11 | 43–52 | pełne | 1 |
| R005 | SPIN_FD | [Shimano Vanford FA](https://fish.shimano.com/en-GB/product/reels/spinning/frontdrag/a075f00003slwfsqac.html) | Hokuto Wiatr | 500, C2000S, C2500S, 2500, C3000, 3000MHG, 4000, C5000 | 5.1–6.4 | 140–225 | 2.5–11 | 43–52 | pełne | 1 |
| R006 | SPIN_FD | [Shimano Sahara FJ](https://fish.shimano.com/en-GB/product/reels/spinning/frontdrag/a075f00003iili7qam.html) | Borealis Wydma | 500, 1000, C2000, 2500, C3000, 4000, C5000 | 4.7–6.2 | 170–305 | 3–11 | 39.5–54 | pełne | 1 |
| R007 | SPIN_FD | [Shimano FX FC](https://fish.shimano.com/en-GB/product/reels/spinning/frontdrag/a075f00003hspk0qan.html) | Ostoja Wierzba | 1000, 2000, 2500, C3000, 4000 | 5–6.2 | 205–320 | 3–8.5 | 39–50 | pełne | 1 |
| R008 | SPIN_FD | [Shimano Miravel FA](https://fish.shimano.com/en-GB/product/reels/spinning/frontdrag/a075f000042oo94qac.html) | Borealis Mgła | 1000, C2000S, 2500, C3000, 4000, C5000 | 4.7–6.2 | 170–270 | 3–11 | 42–54 | pełne | 1 |
| R009 | SPIN_FD_UL | [Shimano Cardiff XR](https://fish.shimano.com/en-GB/product/reels/spinning/frontdrag/a075f00003u1dmbqaa.html) | Fjordline Pstrąg C2000S | C2000S | 5.1–6.1 | 155 | 3 | brak | pełne | 1 |
| R030 | SPIN_FD | [Shimano Ultegra FD](https://fish.shimano.com/en-GB/product/reels/spinning/frontdrag/a075f00003slwxfqas.html) | Borealis Fala | 1000, C2000S, C2500SHG, 2500, C3000, 4000, C5000 | 5.1–6.4 | 180–275 | 3–11 | 43–52 | pełne | 1 |
| R040 | SPIN_FD | [Daiwa Exist LT (2022)](https://www.daiwa.com/scandinavia/product/cspjjtv) | Hokuto Kryształ | LT2000D-P, LT2500 / PC LT2500D, LT3000, LT4000, LT5000D-C | 4.9–6.2 | 155–210 | 5–10 | 42–54 | pełne | 0 |
| R041 | SPIN_FD | [Daiwa Certate LT (2024)](https://www.daiwa.com/scandinavia/product/0agdp0i) | Kaminari Kowadło | LT2000-H, LT2500, LT3000D-C, LT4000D-C, LT5000D | 5.2–6.2 | 170–290 | 5–12 | 42–54 | pełne | 0 |
| R042 | SPIN_FD | [Daiwa Fuego LT (2023)](https://www.daiwa.com/scandinavia/product/59r90ko) | Borealis Płomyk | LT1000D, LT2000D, LT2500, LT3000D-C, LT4000D-C, LT5000D-C, LT6000D | 5.1–6.2 | 175–315 | 5–12 | 40–57 | pełne | 0 |
| R043 | SPIN_FD | [Daiwa Ninja LT (2023)](https://www.daiwa.com/scandinavia/product/orgnpq0) | Ostoja Cień | LT1000, LT2000, LT2500, LT3000-C, LT4000-C, LT5000-C, LT6000 | 5.1–6.2 | 205–365 | 5–12 | 40–57 | pełne | 0 |
| R044 | SPIN_HD | [Daiwa BG MQ (2020)](https://www.daiwa.com/scandinavia/product/qo2ifvq) | Ironwood Głaz | 4000D-XH, 5000D-H, 6000D-H, 8000-H | 5.7–6.2 | 285–635 | 12–15 | brak | pełne | 4 |
| R069 | SPIN_FD | [Abu Garcia Revo SX Spinning](https://www.abugarcia.com/products/revo-sx-spinning-reel-1573507) | Kaminari Sokół SP | 10, 20, 30, 40 | 6.2 | 201–227 | 5 | brak | częściowe | 0 |
| R070 | SPIN_FD | [Okuma Ceymar A](https://www.okumafishing.com/en/product/Ceymar-A-Spinning-Reel.html) | Ostoja Jesion | 500, 2000, 2500, 3000, 4000, 6000, 8000 | 4.5–6.2 | 186–628 | 3–16 | brak | pełne | 0 |
| R071 | SPIN_FD | [Okuma Inspira ISX](https://www.okumafishing.com/en/product/Inspira-ISX-Spinning-Reel.html) | Borealis Sosna | C2000, 2500, 3000, 4000, C5000 | 5.2–6 | 202–285 | 5–11 | brak | pełne | 0 |
| R081 | SPIN_HD | [Penn Battle IV](https://www.pennfishing.com/products/battle-iv-spinning-reel-1624423) | Ironwood Bitwa | 1000, 2000, 2500, 3000, 4000, 5000, 6000, 8000 | 4.7–7 | brak | 4.5–13.6 | brak | częściowe | 0 |
| R087 | SPIN_FD | [Shimano Sedona FJ](https://fish.shimano.com/en-GB/product/reels/spinning/frontdrag/a075f00003s9eq8qai.html) | Ostoja Brzoza | 500, 1000, C2000S, 2500, C3000, 4000, C5000 | 4.7–6.2 | 170–310 | 3–11 | brak | pełne | 0 |
| R089 | SPIN_FD | [Pflueger President XT](https://www.fishusa.com/Pflueger-President-XT-Spinning-Reel/) | Borealis Prezes | 20, 25, 30, 35, 40 | 5.2–6.2 | brak | 2.7–6.4 | brak | częściowe | 1 |
| R095 | SPIN_FD | [Daiwa Laguna LT](https://www.fishusa.com/Daiwa-Laguna-LT-Spinning-Reel/) | Hokuto Laguna | LT1000, LT2000, LT2500, LT3000-C, LT4000-C, LT5000-C | 5.2–5.3 | 221–289 | 5–12 | brak | częściowe | 0 |
| R096 | SPIN_FD | [Lew's HyperMag G2](https://www.fishusa.com/Lews-HyperMag-Spinning-Reel/) | Kaminari Magnes | 100, 200, 300, 300SS | 5.2–7 | 164–198 | 3.6–9.1 | brak | częściowe | 0 |

### Spinningowe z tylnym hamulcem (5)

| id | typ | wzorzec (tylko wymiary i kształt) | nazwa w grze | rozmiary | przełożenie | masa g | hamulec kg | śr. szpuli mm (producent) | dane | zdjęcia wolne |
|---|---|---|---|---|---|---|---|---|---|---|
| R010 | SPIN_RD | [Shimano Sahara RD](https://fish.shimano.com/en-GB/product/reels/spinning/reardrag/a075f00002g52yjqai.html) | Borealis Wydma RD | 1000, 2500, 3000S, 4000 | 5.1–6.2 | 255–375 | 2–3 | brak | pełne | 1 |
| R011 | SPIN_RD | [Shimano Catana RC](https://fish.shimano.com/en-GB/product/reels/spinning/reardrag/a075f00002g52dyqaa.html) | Ostoja Topola RD | 1000, 2500, 3000S, 4000 | 5.1–5.2 | 270–370 | 2–3 | brak | pełne | 0 |
| R012 | SPIN_RD | [Shimano Stradic GTM-RC](https://fish.shimano.com/en-GB/product/reels/spinning/reardrag/a075f00002vnparqai.html) | Kaminari Burza RD | 2500, 3000S, 4000S | 5.8–6 | 315–390 | 2.5–3 | brak | pełne | 0 |
| R013 | SPIN_RD | [Shimano Super GT-RD](https://fish.shimano.com/en-GB/product/reels/spinning/reardrag/a075f00002g530wqaa.html) | Ironwood Wał RD | 2500, 4000 | 4.8–5 | 290–355 | 2.5–3 | brak | pełne | 0 |
| R088 | SPIN_RD | [Shimano Sienna RE](https://fish.shimano.com/en-GB/product/reels/spinning/reardrag/a075f00002g52g5qaa.html) | Ostoja Olcha RD | 1000, 2500, 4000 | 5.1–5.2 | 270–365 | 2–3 | brak | pełne | 0 |

### Wolny bieg (baitrunner, baitfeeder) (13)

| id | typ | wzorzec (tylko wymiary i kształt) | nazwa w grze | rozmiary | przełożenie | masa g | hamulec kg | śr. szpuli mm (producent) | dane | zdjęcia wolne |
|---|---|---|---|---|---|---|---|---|---|---|
| R015 | FREESPOOL_FD | [Shimano Baitrunner D](https://fish.shimano.com/en-GB/product/reels/freespool/frontdrag/a075f00002k2fizqa2.html) | Ironwood Klasyk | 4000, 6000, 8000, 12000 | 4.4–4.8 | 383–850 | 7–9 | brak | częściowe | 1 |
| R016 | FREESPOOL_FD | [Shimano Baitrunner OC](https://fish.shimano.com/en-GB/product/reels/freespool/frontdrag/a075f00002vnrerqaa.html) | Ostoja Karp OC | 4000, 6000, 8000 | 4.8 | 380–590 | 7–9 | brak | pełne | 3 |
| R017 | FREESPOOL_FD | [Shimano Baitrunner X-Aero FB](https://fish.shimano.com/en-GB/product/reels/freespool/frontdrag/a075f00003zigkjqaz.html) | Fjordline Bieg FB 4000 | 4000 | 4.8 | 420 | 8 | brak | pełne | 1 |
| R018 | FREESPOOL_FD | [Shimano Baitrunner DL-FB](https://fish.shimano.com/en-GB/product/reels/freespool/frontdrag/a075f00002k2fcsqam.html) | Borealis Luz FB | 2500, 4000 | 4.8 | 360–415 | 3–6 | brak | pełne | 8 |
| R019 | FREESPOOL_FD | [Shimano Baitrunner ST-FB](https://fish.shimano.com/en-GB/product/reels/freespool/frontdrag/a075f00002vnrqtqai.html) | Ostoja Luz FB | 2500, 4000 | 4.8 | 310–355 | 3–6 | brak | pełne | 0 |
| R020 | FREESPOOL_RD | [Shimano Baitrunner X-Aero RA](https://fish.shimano.com/en-GB/product/reels/freespool/reardrag/a075f00002k2fgsqam.html) | Fjordline Bieg RA | 6000, 8000, 10000 | 4.6 | 580–615 | 5 | brak | pełne | 0 |
| R021 | FREESPOOL_RD | [Shimano Baitrunner XT-RB](https://fish.shimano.com/en-GB/product/reels/freespool/reardrag/a075f00002vnrloqai.html) | Borealis Luz RB | 6000, 10000 | 4.6 | 610 | 6 | brak | pełne | 0 |
| R051 | FREESPOOL_FD | [Daiwa Black Widow BR LT (2019)](https://www.daiwa.com/scandinavia/product/699jog5) | Ostoja Pająk BR | LT2500, LT3000-C, LT4000-C, LT5000-C | 5.2 | 295–320 | 10 | brak | pełne | 0 |
| R056 | FREESPOOL_FD | [Daiwa Emcast BR LT (2024)](https://en.daiwa.de/24_emcast_br_lt--9063m1.html) | Borealis Bieg LT | 2500, 3000, 4000-C, 5000-C | 5.2 | 260–290 | 10–12 | brak | pełne | 0 |
| R057 | FREESPOOL_FD | [Daiwa Emblem BR](https://en.daiwa.de/emblem_br--8792m1.html) | Kaminari Bieg | 10000, 14000 | 4.7 | 615–640 | 10 | brak | pełne | 0 |
| R073 | FREESPOOL_FD | [Okuma Aventa Baitfeeder](https://www.okumafishing.com/en/product/Aventa-Baitfeeder-Spinning-Reel.html) | Ostoja Bieg | 5000, 6000, 8000, 10000 | 4.8 | 527–778 | 12–15 | brak | pełne | 0 |
| R082 | FREESPOOL_FD | [Penn Fierce V Live Liner](https://www.pennfishing.com/products/fierce-v-live-liner-spinning-reel-1656714) | Ironwood Bieg LL | 2500, 4000, 6000, 8000 | 5.3–6.2 | 343–893 | 5.4–13.6 | brak | częściowe | 0 |
| R094 | SPIN_FREE | [Okuma Avenger ABF Baitfeeder](https://www.fishusa.com/Okuma-Avenger-ABF-Spinning-Reel/) | Fjordline Wolny Bieg | ABF-500, ABF-1000, ABF-3000, ABF-4000, ABF-6000, ABF-8000 | 4.5–5 | 190–505 | 2.7–11.8 | brak | częściowe | 0 |

### Big pit (12)

| id | typ | wzorzec (tylko wymiary i kształt) | nazwa w grze | rozmiary | przełożenie | masa g | hamulec kg | śr. szpuli mm (producent) | dane | zdjęcia wolne |
|---|---|---|---|---|---|---|---|---|---|---|
| R014 | BIGPIT_FS | [Shimano Baitrunner CI4+ XTB LC](https://fish.shimano.com/en-GB/product/reels/freespool/frontdrag/a075f000031utfdqag.html) | Ironwood Leniwiec CI | Medium (MBTR), Big (BBTR) | 4.6–5.3 | 510–640 | 15–20 | brak | pełne | 0 |
| R022 | BIGPIT | [Shimano Aero Technium MgS 14000 XTD](https://fish.shimano.com/en-GB/product/reels/bigpit_carp/a075f00003yfkrgqav_t.html) | Hokuto Dal 14000 | 14000 | 4.3 | 510 | 20 | brak | pełne | 5 |
| R023 | BIGPIT | [Shimano Power Aero 14000 XTC](https://fish.shimano.com/en-GB/product/reels/bigpit_carp/a075f00003tn0nnqay_t.html) | Kaminari Dal 14000 | 14000 | 4.3 | 525 | 20 | brak | pełne | 0 |
| R024 | BIGPIT | [Shimano Ultegra XTE](https://fish.shimano.com/en-GB/product/reels/bigpit_carp/a075f00003iin43qae_t.html) | Borealis Dal | 14000, Spod | 4.3–5.2 | 585–635 | 20 | brak | pełne | 0 |
| R025 | BIGPIT | [Shimano Speedmaster 14000 XTD](https://fish.shimano.com/en-GB/product/reels/bigpit_carp/a075f00003tn1utqai_t.html) | Ironwood Dal 14000 | 14000 | 4.3 | 590 | 20 | brak | pełne | 0 |
| R026 | BIGPIT | [Shimano Aerlex 14000 XTC](https://fish.shimano.com/en-GB/product/reels/bigpit_carp/a075f00003tn6leqaa_t.html) | Ostoja Dal 14000 | 14000 | 4.3 | 630 | 20 | brak | pełne | 0 |
| R027 | BIGPIT | [Shimano Beastmaster 14000 XC](https://fish.shimano.com/en-GB/product/reels/bigpit_carp/a075f00003tn6yoqaa.html) | Ostoja Dal Lite 14000 | 14000 | 4.3 | 680 | 20 | brak | pełne | 0 |
| R052 | BIGPIT | [Daiwa Basia 45 SCW QD (2019)](https://en.daiwa.de/19_basia_45_scw_qd--8258m1.html) | Hokuto Rozlewisko 45-5000C | 45-5000C / LD | 4.9 | 515 | 15 | brak | pełne | 0 |
| R053 | BIGPIT | [Daiwa Emblem 45 SCW QD (2023)](https://en.daiwa.de/23_emblem_45_scw_qd--8999m1.html) | Kaminari Rozlewisko 45 | 45 SCW | 4.9 | 620 | 15 | brak | pełne | 0 |
| R054 | BIGPIT | [Daiwa Crosscast 45 SCW QD (2024)](https://en.daiwa.de/24_crosscast_45_scw_qd--9149m1.html) | Borealis Rozlewisko 5000C | 5000C / 5000LD | 4.9 | 600 | 15 | brak | pełne | 0 |
| R055 | BIGPIT | [Daiwa Crosscast 35 SCW LD QD (2020)](https://en.daiwa.de/20_crosscast_35_scw_ld_qd--8272m1.html) | Borealis Rozlewisko 35 35-5000LD | 35-5000LD | 4.9 | 625 | 15 | brak | pełne | 0 |
| R074 | BIGPIT | [Okuma Distance DTA](https://www.okumafishing.com/en/product/Distance-Dta-Spinning-Reel.html) | Ostoja Rozlewisko 60 | 60 | 4.5 | 570 | 12 | brak | pełne | 0 |

### Feeder i match (8)

| id | typ | wzorzec (tylko wymiary i kształt) | nazwa w grze | rozmiary | przełożenie | masa g | hamulec kg | śr. szpuli mm (producent) | dane | zdjęcia wolne |
|---|---|---|---|---|---|---|---|---|---|---|
| R028 | FEEDER_MATCH | [Shimano Aero XR](https://fish.shimano.com/en-GB/product/reels/spinning/frontdrag/a075f00003iimvnqae.html) | Fjordline Strzała | C3000, 4000, C5000 | 4.7–5 | 210–250 | 9–11 | brak | pełne | 1 |
| R029 | FEEDER_MATCH | [Shimano Aero](https://fish.shimano.com/en-GB/product/reels/spinning/frontdrag/a075f00003oyoioqa4.html) | Fjordline Nurt | C3000, 4000, C5000 | 4.7–5 | 230–280 | 9–11 | brak | pełne | 0 |
| R058 | FEEDER_MATCH | [Daiwa TDR Match & Feeder QD (2024)](https://en.daiwa.de/24_tdr_match_feeder_qd--8939m1.html) | Fjordline Wyścig | 2508QD, 3012QD (+DH), 4012QD | 4.7–4.9 | 250 | 10–12 | brak | 1/3 rozm. pełnych | 1 |
| R059 | FEEDER_MATCH | [Daiwa N'Zon LT (2025)](https://en.daiwa.de/25_nzon_lt--9369m1.html) | Fjordline Koszyk | 4000-C, 5000S-CP, 6000SS-P | 4.7–5.2 | 290–390 | 12 | brak | pełne | 0 |
| R060 | FEEDER_MATCH | [Daiwa Ninja Match & Feeder LT (2023)](https://en.daiwa.de/23_ninja_match_feeder_lt--8918m1.html) | Ostoja Koszyk | 3000-C, 4000-C, 6000SS | 5.1–5.3 | 260–390 | 10–12 | brak | pełne | 0 |
| R061 | FEEDER_DIST | [Daiwa N'Zon Plus Distance 25 QD (2024)](https://en.daiwa.de/24_nzon_plus_distance_25_qd--9150m1.html) | Fjordline Daleki Rzut 25QD | 25QD | 4.7 | 450 | 12 | brak | pełne | 0 |
| R062 | FEEDER_MATCH | [Daiwa Tournament QD (2026)](https://en.daiwa.de/26_tournament_qd--9546m1.html) | Hokuto Spławik | 3010, 4010 | 4.7–4.9 | 285–385 | 12 | brak | pełne | 0 |
| R072 | FEEDER_MATCH | [Okuma Custom Black Feeder](https://www.okumafishing.com/en/product/Custom-Black-Feeder-reel.html) | Ironwood Koszyk | 40F, 55F | 4.5–5 | 291–437 | 8–15 | brak | pełne | 0 |

### Multiplikatory niskoprofilowe (13)

| id | typ | wzorzec (tylko wymiary i kształt) | nazwa w grze | rozmiary | przełożenie | masa g | hamulec kg | śr. szpuli mm (producent) | dane | zdjęcia wolne |
|---|---|---|---|---|---|---|---|---|---|---|
| R034 | BC_LP | [Shimano Curado DC](https://fish.shimano.com/en-GB/product/reels/baitcasting/lowprofile/a075f00003nrfpoqau.html) | Kaminari Iskra DC 200 | 200 / 201 | 7.4–8.5 | 230 | 5–5.5 | 35 | częściowe | 1 |
| R035 | BC_LP | [Shimano SLX A](https://fish.shimano.com/en-GB/product/reels/baitcasting/lowprofile/a075f000042pnchqac.html) | Borealis Kamień 70 70 | 70 / 71 | 6.3–8.2 | 190–195 | 5.5 | 32 | częściowe | 3 |
| R036 | BC_LP | [Shimano Bantam](https://fish.shimano.com/en-GB/product/reels/baitcasting/lowprofile/a075f00003ihbm1qai.html) | Hokuto Kogut 150 | 150 / 151 | 6.2–8.1 | 215–225 | 5 | 35 | częściowe | 0 |
| R037 | BC_LP_BFS | [Shimano Aldebaran BFS](https://fish.shimano.com/en-GB/product/reels/baitcasting/lowprofile/a075f00003t47foqab.html) | Hokuto Ważka BFS BFS | BFS (HG / XG) | 7.8–8.9 | 130 | 3.5 | 29 | częściowe | 0 |
| R038 | BC_LP_BIG | [Shimano Tranx B](https://fish.shimano.com/en-GB/product/reels/baitcasting/lowprofile/a075f000042pntmqac.html) | Ironwood Szczupak 300 300 | 300 / 301 | 5.8–7.6 | 335–345 | 8–10 | brak | częściowe | 0 |
| R046 | BC_LP | [Daiwa Steez SV TW (2024)](https://www.daiwa.com/scandinavia/product/1yctxba) | Hokuto Jaskółka 100 | 100 (H / HL) | 7.8 | 160 | 5 | 32 | pełne | 0 |
| R047 | BC_LP | [Daiwa Zillion TW HD (2022)](https://www.daiwa.com/scandinavia/product/ncg6itl) | Kaminari Huragan 1000 | 1000 (H / HL) | 7.1 | 200 | 6 | 34 | pełne | 0 |
| R048 | BC_LP | [Daiwa Fuego CT](https://www.daiwa.com/scandinavia/product/aath73z) | Borealis Płomyk CT 100 | 100 (H / HL) | 6.3 | 215 | 6 | brak | pełne | 0 |
| R066 | BC_LP | [Abu Garcia Revo SX Low Profile](https://www.abugarcia.com/products/revo-sx-low-profile-reel-1573498) | Kaminari Sokół LP | LP (SX / SX-HS) | 6.7–7.3 | brak | 11.3 | brak | częściowe | 1 |
| R067 | BC_LP_BIG | [Abu Garcia Beast Low Profile (200/300/400)](https://www.abugarcia.com/products/beast-200-low-profile-reel-1641516) | Ironwood Bestia | 200LP, 300LP, 400LP | 4.8–7.5 | brak | 11.3–14.1 | brak | częściowe | 0 |
| R068 | BC_LP | [Abu Garcia Max Pro Low Profile](https://www.abugarcia.com/products/max-pro-low-profile-reel-1641555) | Ostoja Sokolik LP | LP | 7.5 | 214 | 9.1 | brak | częściowe | 0 |
| R075 | BC_LP_BIG | [Okuma Komodo SS](https://www.okumafishing.com/en/product/new-komodo-ss-baitcast-reel.html) | Ironwood Waran 300 | 300 (A / HA) | 6.4–7.2 | 335 | 13 | brak | pełne | 0 |
| R090 | BC_LP | [Lew's Accel DB](https://www.fishusa.com/Lews-Accel-DB-Casting-Reel/) | Ostoja Akcelerator ACD1 | ACD1 (H / SH) | 6.8–7.5 | brak | 6.8 | brak | częściowe | 0 |

### Multiplikatory okrągłe i sumowe (7)

| id | typ | wzorzec (tylko wymiary i kształt) | nazwa w grze | rozmiary | przełożenie | masa g | hamulec kg | śr. szpuli mm (producent) | dane | zdjęcia wolne |
|---|---|---|---|---|---|---|---|---|---|---|
| R031 | BC_ROUND | [Shimano Calcutta Conquest A](https://fish.shimano.com/en-GB/product/reels/baitcasting/roundprofile/a075f00003t47fjqab.html) | Hokuto Bęben | 200 / 201, 100 / 101 | 4.8–7.4 | 220–235 | 4–6 | 33–38 | częściowe | 1 |
| R032 | BC_ROUND | [Shimano Calcutta Conquest MD](https://fish.shimano.com/en-GB/product/reels/baitcasting/roundprofile/a075f00003rgoobqa0.html) | Hokuto Bęben MD | 301 XG, 401 XG | 7.5 | 360–365 | 8 | 43 | częściowe | 0 |
| R033 | BC_ROUND | [Shimano Cardiff A](https://fish.shimano.com/en-GB/product/reels/baitcasting/roundprofile/a071000002xm0reaad.html) | Fjordline Bęben | 300 / 301, 400 / 401 | 5.2–5.8 | 252–337 | 4.5–5 | brak | częściowe | 0 |
| R045 | BC_ROUND | [Daiwa Ryoga 150 (2026)](https://www.daiwa.com/scandinavia/product/975fdd6) | Kaminari Bęben 150 150 | 150 (H / HL) | 7.3 | 290 | 6 | 36 | częściowe | 0 |
| R063 | BC_ROUND | [Abu Garcia Ambassadeur C3](https://www.abugarcia.com/products/ambassadeur-c3-round-reel-1656741) | Fjordline Okrąglak | 5500, 6500 | 5.3 | 268–296 | 6.8 | brak | częściowe | 2 |
| R064 | BC_ROUND_CAT | [Abu Garcia Ambassadeur 7000 C](https://www.abugarcia.com/products/ambassadeur-7000-c-round-1347791) | Ironwood Sumiak 7000 | 7000 / 7001 | 4.1 | 3–7000 | 9.1 | brak | częściowe | 2 |
| R093 | BC_ROUND_CAT | [Abu Garcia Ambassadeur Catfish Pro](https://www.fishusa.com/Abu-Garcia-Ambassadeur-Catfish-Pro-Round-Casting-Reel/) | Ironwood Sumiak Pro 6500 | 6500 Catfish Pro | brak | 324 | 6.8 | brak | częściowe | 0 |

### Trollingowe z licznikiem (6)

| id | typ | wzorzec (tylko wymiary i kształt) | nazwa w grze | rozmiary | przełożenie | masa g | hamulec kg | śr. szpuli mm (producent) | dane | zdjęcia wolne |
|---|---|---|---|---|---|---|---|---|---|---|
| R039 | TROLL_LC | [Shimano Tekota A](https://fish.shimano.com/en-GB/product/reels/multiplier/stardrag/a0710000021tuh4aac.html) | Ironwood Licznik | 301 HG LC, 500 HG LC, 600 / 601 HG LC | 6.3–6.6 | 340–485 | 9–11 | brak | 1/3 rozm. pełnych | 0 |
| R049 | TROLL_LC | [Daiwa Accudepth LC](https://www.daiwa.com/scandinavia/product/bzkkbuf) | Fjordline Głębina | 20 LC, 40 LC | 4.2 | 445–480 | 7 | brak | pełne | 0 |
| R065 | TROLL_LC | [Abu Garcia Ambassadeur C1 Line Counter](https://www.abugarcia.com/products/ambassadeur-c1-line-counter-reel-1656690) | Ostoja Licznik | 5500LC, 6500LC | 5.1 | 300 | brak | brak | częściowe | 0 |
| R076 | TROLL_LC | [Okuma Convector B Levelwind](https://www.okumafishing.com/en/product/Convector-B-Levelwind-Reel.html) | Borealis Licznik | 20, 30, 45, 55 | 4–5.1 | 405–905 | 8–10 | 39.15–71.1 | pełne | 0 |
| R092 | TROLL_LC_LP | [Okuma Coldwater SS 354D (A)](https://www.fishusa.com/Okuma-Coldwater-SS-A-Low-Profile-Line-Counter-Trolling-Reel/) | Ironwood Licznik LP 354D | 354D | brak | 363 | 11.8 | brak | częściowe | 0 |
| R099 | TROLL_LC_ROUND | [Okuma Magda Pro DXT](https://www.fishusa.com/Okuma-Magda-Pro-DXT-Line-Counter-Reels/) | Ironwood Głębinomierz | 15, 20, 30, 45 | 4–5.1 | 357–493 | 6.8–8.2 | brak | częściowe | 0 |

### Spincast i underspin (6)

| id | typ | wzorzec (tylko wymiary i kształt) | nazwa w grze | rozmiary | przełożenie | masa g | hamulec kg | śr. szpuli mm (producent) | dane | zdjęcia wolne |
|---|---|---|---|---|---|---|---|---|---|---|
| R050 | SPINCAST | [Daiwa Silvercast](https://www.daiwa.com/scandinavia/product/25voccn) | Ostoja Puszka | 80, 100, 120 | 4.3 | 260–330 | brak | brak | częściowe | 0 |
| R077 | SPINCAST | [Zebco 202 / 404 / 606 / 808 (rodzina)](https://www.zebco.com/en/shop/reels/spincast-8ae78137/404bkreel) | Ostoja Bączek | 202 (rozm. 30), 404 (rozm. 40), 606 (rozm. 60), 808 (rozm. 80) | 2.6–3 | 176–544 | brak | brak | częściowe | 0 |
| R078 | SPINCAST | [Zebco 33 (Gold / Max)](https://www.zebco.com/en/shop/reels/spincast-8ae78137/33greel) | Borealis Bączek | 33 Gold (rozm. 30), 33 Max (rozm. 60) | 2.6–4.1 | 272–352 | brak | brak | częściowe | 1 |
| R079 | SPINCAST | [Zebco Bullet MG](https://www.zebco.com/en/shop/reels/spincast-8ae78137/bullmgreel) | Kaminari Pocisk 30 | 30 | 5.1 | 309 | brak | brak | częściowe | 0 |
| R080 | UNDERSPIN | [Zebco 33 Micro Trigger](https://www.zebco.com/en/shop/reels/trigger-19d063c7/33mtreel) | Ostoja Spust 10 | 10 | 4.3 | 170 | brak | brak | częściowe | 2 |
| R098 | SPINCAST | [Pflueger Trion Spincast](https://www.fishusa.com/Pflueger-Trion-Spincasting-Reel/) | Ostoja Kapsel | 6, 10 | 3.4–3.8 | 210–289 | 2.7–4.5 | brak | częściowe | 0 |

### Centerpin (3)

| id | typ | wzorzec (tylko wymiary i kształt) | nazwa w grze | rozmiary | przełożenie | masa g | hamulec kg | śr. szpuli mm (producent) | dane | zdjęcia wolne |
|---|---|---|---|---|---|---|---|---|---|---|
| R083 | CENTERPIN | [Okuma Raw II (1002 / 463)](https://www.okumafishing.com/Templates/att/Rawii-Float-Mooching-Reel.pdf?lng=en) | Fjordline Kołowrot | 1002 (spławik), 463 (mooching) | 1 | 233–482 | brak | 114–116 | częściowe | 2 |
| R084 | CENTERPIN | [Raven Matrix](https://www.fishusa.com/Raven-Matrix-Center-Pin-Reels/) | Borealis Kołowrot | 4 3/8 in (standard), 4 3/4 in (fully ported), 5 1/8 in (XL) | 1 | 224–232 | brak | 111–130 | częściowe | 1 |
| R100 | CENTERPIN | [Okuma Sheffield S-1002](https://www.fishusa.com/Okuma-Sheffield-S-1002-Center-Pin-Reel/) | Fjordline Nurt S-1002 | S-1002 | 1 | 232 | brak | 114 | częściowe | 2 |

### Podlodowe (4)

| id | typ | wzorzec (tylko wymiary i kształt) | nazwa w grze | rozmiary | przełożenie | masa g | hamulec kg | śr. szpuli mm (producent) | dane | zdjęcia wolne |
|---|---|---|---|---|---|---|---|---|---|---|
| R085 | ICE_INLINE | [13 Fishing FreeFall Ghost / Carbon](https://www.fishusa.com/13-Fishing-FreeFall-Ghost-Inline-Reel/) | Kaminari Przerębel | Ghost 2.5, Carbon 2.5 | 2.5 | 172–187 | 3 | brak | częściowe | 0 |
| R086 | ICE_INLINE | [13 Fishing Descent Aluminum](https://www.fishusa.com/13-Fishing-Descent-Aluminum-Inline-Reel/) | Ironwood Przerębel 2.7 | 2.7 | 2.7 | 201 | 2 | brak | częściowe | 0 |
| R091 | ICE_STRAIGHT | [HT Enterprises Little Jigger R-10B](https://www.fishusa.com/HT-Enterprises-Little-Jigger-Ice-Reel/) | Ostoja Bębenek R-10B | R-10B | 1 | brak | brak | 76 | częściowe | 0 |
| R097 | ICE_SPIN | [Eagle Claw CRYO Series](https://www.fishusa.com/Eagle-Claw-CRYO-Series-Spinning-Reel/) | Borealis Szron | S5, S8, S15 | 5.1–6.2 | brak | brak | brak | częściowe | 0 |

## Uwagi do modelowania (generator V0.4)

Generator `cad/reel_front.py` ze specyfikacją `tools/equipment_factory/specs/reel_spin_3000_v04.json` buduje tylko architekturę spinningową z przednim hamulcem. Mapowanie danych katalogu na pola specyfikacji (mm, oś szpuli +Y, stopka +Z, korbka po −X):

| Dane katalogu | Pole V0.4 | Uwagi |
|---|---|---|
| `przelozenie` | `gear.ratio` | wprost; przy kilku wersjach (PG/HG/XG) jeden korpus, wybór wariantu |
| `srednica_szpuli_mm` (albo szacunek) | `spool.lip_radius` = D/2, `spool.rear_lip_radius` ≈ +0,8, `rotor.cup_radius` ≈ lip + 0,6, `rotor.arm_radius` ≈ lip + 5 | dla klasy 3000 D 47–48 mm: zgodne z obecnym 24,0 |
| `skok_lub_szerokosc_mm` | `gear.oscillation_stroke` i `spool.winding_width` (≈ skok + 0–2 mm) | Shimano 2500/C3000 17 mm, 4000 19 mm; Daiwa big pit 35–45 mm |
| `zylka_mm_m` | sprawdzenie objętości: π/4 × (D² − d_rdzenia²) × szerokość ≈ Σ π/4 × średnica_żyłki² × długość | z tego wychodzi `spool.core_radius` (płytka czy głęboka szpula) |
| `masa_g` | brak pola; kontrola: objętość brył × gęstość (Al/Mg/CI4+/grafit) | odchyłka > 25 % = zły wymiar korpusu |
| `hamulec_max_kg` | brak pola; wpływa na `drag_knob.radius` i `drag_knob.height` (większy hamulec = więcej podkładek) | w grze: `ReelData.DragMax` |
| rozmiar (1000…C5000) | skala korpusu: `body.width`, `body.housing.*`, `stem.foot_*` | wspólny korpus dla par rozmiarów (2500/C3000, 4000/C5000), różnią się tylko szpulą |
| korbka | `crank.arm_length` 40–52 mm, `crank.knob_length` | Shimano podaje długość korbki w części modeli (uwagi) |

Części wspólne, które warto zrobić raz i parametryzować:
- **Kabłąk z rolką i rotor.** Wspólne dla wszystkich SPIN_*, FREESPOOL_*, BIGPIT, FEEDER i ICE_SPIN. Zależą od `spool.lip_radius` i od skoku.
- **Stopka i nóżka.** Wspólne dla spinningów, big pitów, wolnego biegu i spincastów (ich nóżka stoi nad wędką). Długość stopki rośnie z rozmiarem: 1000 około 45 mm, 4000 około 55 mm, 14000 około 65 mm.
- **Korbka.** Ramię, gałka (kulka, T, gruszka EVA) i mocowanie. Wspólna dla wszystkich z przekładnią. W multiplikatorach korbka jest podwójna (power handle) albo pojedyncza.
- **Pokrętło hamulca z żebrami.** Przednie (FD), tylne (RD i wolny bieg) i gwiazda (multiplikatory).
- **Bęben szpuli multiplikatora.** Wspólny dla BC_LP, BC_ROUND, TROLL. Parametry: średnica i szerokość z danych Shimano JP.

Czego generatorowi brakuje (kolejność według liczby modeli w katalogu):
1. **Wolny bieg (13 modeli).** Dźwignia i przełącznik na tyle korpusu, pokrętło hamulca wolnego biegu. Korpus FD zostaje.
2. **Big pit (12).** Szpula stożkowa o długim skoku, ślimakowy posuw (wolny skok), duży rotor. Nowe pola: `spool.cone_angle`, `spool.length` około 40 mm. Wymiary: Daiwa DE (skok 35 i 45 mm), Shimano 14000.
3. **Multiplikator niskoprofilowy (13).** Nowa architektura: rama, boczna płyta, levelwind, gwiazda, kciukowy przycisk. Wymiary szpuli Shimano JP: 29–43 mm średnicy, 19–30,5 mm szerokości.
4. **Feeder i match (8).** Bez nowej architektury: szpula płytka i długa, ewentualnie pokrętło QD.
5. **Multiplikator okrągły, sumowy i trollingowy (13).** Okrągłe boki na słupkach, licznik linki jako osobna bryła.
6. **Tylny hamulec (7 z RD wolnego biegu).** Szpula bez pokrętła, z kapturkiem; pokrętło na tyle.
7. **Spincast i underspin (6).** Kopułka, przycisk lub spust, nóżka nad lub pod wędką.
8. **Centerpin (3).** Bęben szprychowy na osi, płytka tylna, zapadka. Wymiary: Okuma Raw II 114 i 116 mm, Raven Matrix 3 średnice, Okuma Sheffield 114 mm.
9. **Podlodowe (4).** Inline (bęben w osi), prosty bęben; ICE_SPIN to zwykły SPIN_FD w skali 500.

## Odniesienia graficzne

### Pobrane lokalnie (wolne licencje, Wikimedia Commons)

Leżą w `X:\Gra\FishingSim\build\reel_refs\<id>\` (nie w repozytorium). Każdy plik ma obok `<plik>.LICENSE.txt`. Większe zdjęcia zmniejszono do 2048 px. Zdjęcie przypisano do wzorca tego samego typu, czasem tej samej rodziny. Rzadko jest to dokładnie ten sam model: opis na Commons jest w pliku licencji.

| plik (build/reel_refs/) | typ | widok | licencja | autor | strona na Commons |
|---|---|---|---|---|---|
| R089/Fishing-spinning-reel.JPG | SPIN_FD | bok, kabłąk, korbka | CC BY 3.0 | Jonathan Ewen & Stephen Ewen | https://commons.wikimedia.org/wiki/File:Fishing-spinning-reel.JPG |
| R004/Twinpower_C3000.jpg | SPIN_FD | bok | Public domain | Musky~jawiki | https://commons.wikimedia.org/wiki/File:Twinpower_C3000.jpg |
| R044/Daiwa_frearm_2500_1.jpg | SPIN_FD | kabłąk otwarty, szpula | CC0 | JaredMcKenzie | https://commons.wikimedia.org/wiki/File:Daiwa_frearm_2500_1.jpg |
| R044/Daiwa_frearm_2500_2.jpg | SPIN_FD | szpula, nawijanie | CC0 | JaredMcKenzie | https://commons.wikimedia.org/wiki/File:Daiwa_frearm_2500_2.jpg |
| R044/Daiwa_frearm_2500_3.jpg | SPIN_FD | kabłąk otwarty, rolka | CC0 | JaredMcKenzie | https://commons.wikimedia.org/wiki/File:Daiwa_frearm_2500_3.jpg |
| R044/Daiwa_frearm_2500_4.jpg | SPIN_FD | kabłąk otwarty | CC0 | JaredMcKenzie | https://commons.wikimedia.org/wiki/File:Daiwa_frearm_2500_4.jpg |
| R007/Spinning_fishing_reel_without_line.jpg | SPIN_FD | pusta szpula, rdzeń | CC0 | JaredMcKenzie | https://commons.wikimedia.org/wiki/File:Spinning_fishing_reel_without_line.jpg |
| R003/Fishing_reel_2025_G1.jpg | SPIN_FD | szpula z plecionką | CC BY 4.0 | George Chernilevsky | https://commons.wikimedia.org/wiki/File:Fishing_reel_2025_G1.jpg |
| R001/Fishing_reel-sm_Inkscape.png | SPIN_FD | schemat części (opisany) | CC BY-SA 3.0 | Original photo: Jan Tik. Vectorized version: Chabacano | https://commons.wikimedia.org/wiki/File:Fishing_reel-sm_Inkscape.png |
| R008/Haspelsnelle.jpg | SPIN_FD | bok | CC BY-SA 3.0 | Thoger (Thoger) | https://commons.wikimedia.org/wiki/File:Haspelsnelle.jpg |
| R009/Stationaerrolle.jpg | SPIN_FD | bok | CC BY-SA 3.0 | Frank-Christian Baum | https://commons.wikimedia.org/wiki/File:Stationaerrolle.jpg |
| R005/spinningowe_katushki.jpg | SPIN_FD | kilka kołowrotków | CC BY-SA 3.0 | Andshel | https://commons.wikimedia.org/wiki/File:%D0%A1%D0%BF%D0%B8%D0%BD%D0%BD%D0%B8%D0%BD%D0%B3%D0%BE%D0%B2%D1%8B%D0%B5_%D0%BA%D0%B0%D1%82%D1%83%D1%88%D0%BA%D0%B8.jpg |
| R030/Two_spinning_fishing_reels_on_pier.JPG | SPIN_FD | na wędce | Public domain | Juliancolton | https://commons.wikimedia.org/wiki/File:Two_spinning_fishing_reels_on_pier.JPG |
| R006/Fishing_reels.JPG | SPIN_FD | ekspozycja targowa | CC BY-SA 3.0 | Micki | https://commons.wikimedia.org/wiki/File:Fishing_reels.JPG |
| R028/Fishing_reel_Marimer_Shina_6600_near_Kralice_pond_near_Horn_Lhotice_Kralice_nad_Oslavou_T_eb_District.jpg | SPIN_FD | na wędce | CC BY 3.0 | Frettie | https://commons.wikimedia.org/wiki/File:Fishing_reel_Marimer_Shina_6600_near_Kralice_pond_near_Horn%C3%AD_Lhotice,_Kralice_nad_Oslavou,_T%C5%99eb%C3%AD%C4%8D_District.jpg |
| R018/Morpheus_BR_4000_01.jpg | FREESPOOL_FD | bok, dźwignia wolnego biegu | CC BY-SA 4.0 | Pohled 111 | https://commons.wikimedia.org/wiki/File:Morpheus_BR_4000_01.jpg |
| R018/Morpheus_BR_4000_02.jpg | FREESPOOL_FD | bok | CC BY-SA 4.0 | Pohled 111 | https://commons.wikimedia.org/wiki/File:Morpheus_BR_4000_02.jpg |
| R018/_ada_navij_k_s_bojovou_brzdou_Morpheus_BR_4_000_Mivardi_obr.01.jpg | FREESPOOL_FD | bok | CC BY-SA 4.0 | Pohled 111 | https://commons.wikimedia.org/wiki/File:%C5%98ada_navij%C3%A1k%C5%AF_s_bojovou_brzdou_Morpheus_BR_4_000_Mivardi_obr.01.jpg |
| R018/_ada_navij_k_s_bojovou_brzdou_Morpheus_BR_4_000_-_Mivardi_obr.02.jpg | FREESPOOL_FD | bok | CC BY-SA 4.0 | Pohled 111 | https://commons.wikimedia.org/wiki/File:%C5%98ada_navij%C3%A1k%C5%AF_s_bojovou_brzdou_Morpheus_BR_4_000_-_Mivardi_obr.02.jpg |
| R018/Vnit_n_st_navij_ku_Morpheus_BR_4000_01.jpg | FREESPOOL_FD | wnętrze: przekładnia | CC BY-SA 4.0 | Pohled 111 | https://commons.wikimedia.org/wiki/File:Vnit%C5%99n%C3%AD_%C4%8D%C3%A1st_navij%C3%A1ku_Morpheus_BR_4000_01.jpg |
| R018/Vnit_n_st_navij_ku_Morpheus_BR_4000_05.jpg | FREESPOOL_FD | wnętrze: przekładnia, oscylacja | CC BY-SA 4.0 | Pohled 111 | https://commons.wikimedia.org/wiki/File:Vnit%C5%99n%C3%AD_%C4%8D%C3%A1st_navij%C3%A1ku_Morpheus_BR_4000_05.jpg |
| R018/Vnit_n_st_navij_ku_Morpheus_BR_4000_09.jpg | FREESPOOL_FD | wnętrze | CC BY-SA 4.0 | Pohled 111 | https://commons.wikimedia.org/wiki/File:Vnit%C5%99n%C3%AD_%C4%8D%C3%A1st_navij%C3%A1ku_Morpheus_BR_4000_09.jpg |
| R018/Vnit_n_st_navij_ku_Morpheus_BR_4000_12.jpg | FREESPOOL_FD | wnętrze | CC BY-SA 4.0 | Pohled 111 | https://commons.wikimedia.org/wiki/File:Vnit%C5%99n%C3%AD_%C4%8D%C3%A1st_navij%C3%A1ku_Morpheus_BR_4000_12.jpg |
| R016/Sigma_6000_BR_obr.01.jpg | FREESPOOL_FD | bok, wolny bieg | CC BY-SA 4.0 | Pohled 111 | https://commons.wikimedia.org/wiki/File:Sigma_6000_BR_obr.01.jpg |
| R016/Sigma_6000_BR_obr.02.jpg | FREESPOOL_FD | bok | CC BY-SA 4.0 | Pohled 111 | https://commons.wikimedia.org/wiki/File:Sigma_6000_BR_obr.02.jpg |
| R016/Sigma_6000_BR_obr.03.jpg | FREESPOOL_FD | tył, pokrętło wolnego biegu | CC BY-SA 4.0 | Pohled 111 | https://commons.wikimedia.org/wiki/File:Sigma_6000_BR_obr.03.jpg |
| R015/_ada_navij_k_s_bojovou_brzdou_Herkules_BR_3_000_Mivardi.jpg | FREESPOOL_FD | bok | CC BY-SA 4.0 | Pohled 111 | https://commons.wikimedia.org/wiki/File:%C5%98ada_navij%C3%A1k%C5%AF_s_bojovou_brzdou_Herkules_BR_3_000_Mivardi.jpg |
| R022/Delphin_Navij_k_Mamut_10_000_obr.01.jpg | BIGPIT | bok, szpula stożkowa | CC BY-SA 4.0 | Pohled 111 | https://commons.wikimedia.org/wiki/File:Delphin_Navij%C3%A1k_Mamut_10_000_obr.01.jpg |
| R022/Delphin_Navij_k_Mamut_10_000_obr.02.jpg | BIGPIT | bok | CC BY-SA 4.0 | Pohled 111 | https://commons.wikimedia.org/wiki/File:Delphin_Navij%C3%A1k_Mamut_10_000_obr.02.jpg |
| R022/Delphin_Navij_k_Mamut_10_000_obr.03.jpg | BIGPIT | przód, szpula | CC BY-SA 4.0 | Pohled 111 | https://commons.wikimedia.org/wiki/File:Delphin_Navij%C3%A1k_Mamut_10_000_obr.03.jpg |
| R022/Delphin_Navij_k_Mamut_10_000_obr.04.jpg | BIGPIT | tył | CC BY-SA 4.0 | Pohled 111 | https://commons.wikimedia.org/wiki/File:Delphin_Navij%C3%A1k_Mamut_10_000_obr.04.jpg |
| R022/Delphin_Navij_k_Mamut_10_000_obr.05.jpg | BIGPIT | korbka | CC BY-SA 4.0 | Pohled 111 | https://commons.wikimedia.org/wiki/File:Delphin_Navij%C3%A1k_Mamut_10_000_obr.05.jpg |
| R017/Moulinet_carpe.JPG | FREESPOOL_FD | na wędce karpiowej, dźwignia wolnego biegu | Public domain | Epop | https://commons.wikimedia.org/wiki/File:Moulinet_carpe.JPG |
| R058/feeder_reel.JPG | FEEDER_MATCH | kołowrotek na wędce gruntowej | CC BY-SA 3.0 | Andshel | https://commons.wikimedia.org/wiki/File:%D0%A1%D0%B8%D0%B3%D0%BD%D0%B0%D0%BB%D0%B8%D0%B7%D0%B0%D1%82%D0%BE%D1%80_%D0%BF%D0%BE%D0%BA%D0%BB%D0%B5%D0%B2%D0%BA%D0%B8_%D0%BD%D0%B0_%D0%B4%D0%BE%D0%BD%D0%BD%D0%BE%D0%B9_%D1%83%D0%B4%D0%BE%D1%87%D0%BA%D0%B5.JPG |
| R063/Abu_Garcia_Ambassadeur_baitcasting_reel.jpg | BC_ROUND | bok, okrągły multiplikator | CC0 | Petey21 | https://commons.wikimedia.org/wiki/File:Abu_Garcia_Ambassadeur_baitcasting_reel.jpg |
| R063/Ambassadeur_UC4600C.jpg | BC_ROUND | bok | Public domain |  | https://commons.wikimedia.org/wiki/File:Ambassadeur_UC4600C.jpg |
| R064/Multisnelle.jpg | BC_ROUND | bok | CC BY-SA 3.0 | Thoger (Thoger) | https://commons.wikimedia.org/wiki/File:Multisnelle.jpg |
| R064/1965_fishing_reeel_ABU_3000_Svaengsta_Sweden.jpg | BC_ROUND | bok | CC BY 4.0 | R. Henrik Nilsson | https://commons.wikimedia.org/wiki/File:1965_fishing_reeel_ABU_3000_Svaengsta_Sweden.jpg |
| R031/Shimano_Corsair_CS_400_fishing_reel_20200613_001.jpg | BC_ROUND | bok | CC0 | Mikko J. Putkonen (Methem) | https://commons.wikimedia.org/wiki/File:Shimano_Corsair_CS_400_fishing_reel_20200613_001.jpg |
| R066/Baitcaster.jpeg | BC_LP | bok, góra | CC BY-SA 3.0 | User:xxrevsxx | https://commons.wikimedia.org/wiki/File:Baitcaster.jpeg |
| R035/Baitcast_prut_a_navij_k_01.jpg | BC_LP | na wędce | CC BY-SA 4.0 | Pohled 111 | https://commons.wikimedia.org/wiki/File:Baitcast_prut_a_navij%C3%A1k_01.jpg |
| R035/Baitcast_prut_a_navij_k_02.jpg | BC_LP | na wędce, góra | CC BY-SA 4.0 | Pohled 111 | https://commons.wikimedia.org/wiki/File:Baitcast_prut_a_navij%C3%A1k_02.jpg |
| R035/Baitcast_prut_a_navij_k_03.jpg | BC_LP | na wędce | CC BY-SA 4.0 | Pohled 111 | https://commons.wikimedia.org/wiki/File:Baitcast_prut_a_navij%C3%A1k_03.jpg |
| R034/Reelseatimage.jpg | BC_LP | uchwyt kołowrotka (detal) | CC BY-SA 4.0 | Drakedm09 | https://commons.wikimedia.org/wiki/File:Reelseatimage.jpg |
| R078/Abu_Garcia_Abumatic_spincast_reel.jpg | SPINCAST | bok, osłona | CC0 | Petey21 | https://commons.wikimedia.org/wiki/File:Abu_Garcia_Abumatic_spincast_reel.jpg |
| R080/Underspin_reel_2.jpg | UNDERSPIN | bok, spust | CC BY-SA 4.0 | Smartiejl | https://commons.wikimedia.org/wiki/File:Underspin_reel_2.jpg |
| R080/Underspin_reel.jpg | UNDERSPIN | bok | CC BY-SA 4.0 | Smartiejl | https://commons.wikimedia.org/wiki/File:Underspin_reel.jpg |
| R083/The_Leeds_Centre-Pin_reel.jpg | CENTERPIN | front, szprychy | CC BY-SA 4.0 | Northmetpit | https://commons.wikimedia.org/wiki/File:The_Leeds_Centre-Pin_reel.jpg |
| R084/EARLY-MODEL-ADCOCK-STANTON-NOTTINGHAM-4-3-422-CENTRE-PIN-REEL-045_copy.jpg | CENTERPIN | front | CC BY-SA 4.0 | Adcockstanton | https://commons.wikimedia.org/wiki/File:EARLY-MODEL-ADCOCK-STANTON-NOTTINGHAM-4-3-422-CENTRE-PIN-REEL-045_copy.jpg |
| R083/Old_fishingreel_from_England.jpg | CENTERPIN | front | CC BY-SA 3.0 | Peter van der Sluijs | https://commons.wikimedia.org/wiki/File:Old_fishingreel_from_England.jpg |
| R100/Fishing_reel_Nevskaya_2026_G1.jpg | CENTERPIN | front, bęben z żyłką | CC BY 4.0 | George Chernilevsky | https://commons.wikimedia.org/wiki/File:Fishing_reel_Nevskaya_2026_G1.jpg |
| R100/Fishing_reel_Nevskaya_2026_G2.jpg | CENTERPIN | tył | CC BY 4.0 | George Chernilevsky | https://commons.wikimedia.org/wiki/File:Fishing_reel_Nevskaya_2026_G2.jpg |
| R010/Ryb_sk_navij_ky_SSR_70_a_80_l_ta_01.jpg | SPIN_RD | kilka starych kołowrotków | CC BY-SA 4.0 | Pohled 111 | https://commons.wikimedia.org/wiki/File:Ryb%C3%A1%C5%99sk%C3%A9_navij%C3%A1ky_%C4%8CSSR_70_a_80_l%C3%A9ta_01.jpg |

Wcześniejsze zdjęcia z Commons (Daiwa Freams 2500 1–4 CC0, Fishing reel 2025 G1 CC BY 4.0, Twinpower C3000 PD i inne) opisuje [REFERENCE_STUDY.md](../FishingEquipmentFactory/REFERENCE_STUDY.md). Leżą też w `X:\Gra\equipment-factory-builds\_refs\commons\`.

Na Commons nie ma wolnych zdjęć, w kadrze nadającym się do modelowania, dla:
- kołowrotków podlodowych inline,
- big pitów z bliska poza Delphin Mamut,
- multiplikatorów trollingowych z licznikiem,
- spincastów Zebco.

Dla tych typów zostają zdjęcia producentów (tylko link).

### Tylko linki (zdjęcia producentów i sklepów)

Każdy wiersz CSV ma w kolumnie `zrodlo` stronę produktu z galerią zdjęć (bok, przód, góra; detale korbki, kabłąka i hamulca). Najwięcej widoków dają:
- Shimano en-GB (galeria 5–8 ujęć, w tym detal kabłąka i hamulca);
- Daiwa DE (ujęcia 1920 px);
- Okuma (3 ujęcia);
- FishUSA (zdjęcia boczne, nieraz góra multiplikatora).

Tych zdjęć nie pobieramy: prawa należą do producentów. W `build/reel_refs/SOURCES.md` zostały zdjęcia producentów pobrane 2026-12-08 przez wcześniejszą sesję (Daiwa, Fox, Okuma). Ich status prawny jest opisany w tamtym pliku.

## Pliki

- `docs/katalog_modeli/kolowrotki_100.csv`: separator `;`, UTF-8. Kolumny:
  - `id`, `typ`, `typ_opis`, `wzorzec`, `rozmiar`;
  - `przelozenie`, `nawoj_cm_na_obrot`, `masa_g`, `hamulec_max_kg`, `lozyska`;
  - `zylka_mm_m` (średnica mm – metry, lub lb – m dla danych US), `plecionka` (PE lub lb – m);
  - `srednica_szpuli_mm`, `skok_lub_szerokosc_mm` („szer.” oznacza szerokość szpuli multiplikatora lub centerpina), `wymiary_mm`, `srednica_nawoju_szac_mm`;
  - `nazwa_w_grze`, `zrodlo`, `zrodlo_wymiarow`, `data_odczytu`, `uwagi`.
- Kilka wartości w jednej komórce („5.1 / 5.8 / 6.4”) to warianty przełożenia tego samego korpusu, w kolejności z tabeli producenta; nawój podano w tej samej kolejności.

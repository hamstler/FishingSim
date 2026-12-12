# Wędkarz: reguły anatomiczne ruchu (wykluczenia dla fabryki klipów i gry)

Spisane 2026-12-11 na prośbę użytkownika („poszukaj anatomii ruchu kości, żeby wykluczyć pewne zachowania ruchu
kończyn”). Źródła na końcu. Liczby to zakresy **czynne** dorosłego mężczyzny, zaokrąglone do pełnych stopni.

Przyjmij je w `anim_qa.py` jako limity FAIL, zanim zmierzysz klipy. Nie dopasowuj ich do wyników. Każde odejście od
liczby z tabeli trzeba opisać i podać jego powód (np. „rzut: łokieć do 1200°/s, bo …”).

## A. Zakresy ruchu stawów (twarde granice)

Reguła ogólna: w pozach stałych (trzymanie, czekanie, hol) staw nie przekracza **85 % zakresu**. Dłuższe trzymanie
stawu przy granicy ruchu jest niewygodne, a ludzie go unikają. Pełny zakres dopuszczamy tylko w ruchach szybkich (rzut,
zacięcie).

| staw | ruch | zakres | uwagi |
|---|---|---|---|
| łokieć | zgięcie | 0–145° | |
| łokieć | przeprost | maks. 5° | nigdy zgięcie w drugą stronę |
| łokieć | odchylenie boczne (poza płaszczyzną zawiasu) | ≤ 3° | to zawias; skręt idzie w przedramię, nie w łokieć |
| przedramię | pronacja / supinacja od „kciuk w górę” | 0–80° / 0–80° | skręt rozłożony na kość przedramienia (twist), nie na nadgarstek |
| nadgarstek | zgięcie dłoniowe / grzbietowe | 0–70° / 0–65° | |
| nadgarstek | odchylenie promieniowe / łokciowe | 0–20° / 0–35° | w rzucie do 40° łokciowego (dobrzy rzucający używają go późno) |
| bark | zgięcie (unoszenie w przód) | 0–165° | populacyjna średnia czynna ~160° |
| bark | odwodzenie | 0–165° | |
| bark | wyprost (ramię w tył) | 0–50° | |
| bark | rotacja zewnętrzna / wewnętrzna | 0–90° / 0–70° | |
| bark | przywodzenie poziome (ramię w poprzek ciała) | 0–130° | |
| palce MCP | zgięcie / przeprost | 0–90° / 0–20° | odwodzenie ±20° |
| palce PIP | zgięcie | 0–105° | czysty zawias: 0° bocznie, 0° skrętu |
| palce DIP | zgięcie | 0–80° | czysty zawias; bez nacisku DIP ≈ ⅔ PIP |
| kciuk CMC | zgięcie / odwodzenie | 0–50° / 0–70° | |
| kciuk MCP / IP | zgięcie | 0–55° / 0–80° | |
| kolano | zgięcie w staniu (trzymanie, hol) | 5–25° | przeprost maks. 5°; głęboko tylko przy lądowaniu ryby |
| kolano | zgięcie najgłębsze (lądowanie, wymach) | ≤ 60° | czysty zawias, bez skrętu |

## B. Zawiasy: tylko jedna oś

Łokieć, palce (PIP, DIP) i kolano to zawiasy. W każdej klatce sprawdzić, że kość dziecka zgina się w płaszczyźnie
zawiasu. Odchylenie z tej płaszczyzny ≤ 3° (palce ≤ 5°, bo pod naciskiem na rękojeść lekko się uginają). Skręt
przedramienia zapisuj w kościach `lowerarm_twist`, nie w samym łokciu.

## C. Łokieć w ruchu

1. **Ułożenie łokcia (swivel, obrót płaszczyzny ramienia wokół osi bark–nadgarstek).** Ludzie bez polecenia sięgają
   do tego samego miejsca prawie zawsze tym samym ułożeniem łokcia, z małym rozrzutem. Stąd:
   - łokieć wisi **pod** linią bark–nadgarstek i lekko na zewnątrz. Nad tę linię wchodzi tylko wtedy, gdy dłoń jest
     nad barkiem (zamach w rzucie);
   - łokieć nie wchodzi w tułów i nie wskazuje do środka ciała. Prawy nie przechodzi na lewą stronę mostka.
2. **Ciągłość.** Ułożenie łokcia zmienia się płynnie:
   - zmiana kąta swivel na klatkę (30 fps) ≤ **4°** w ruchach wolnych (dłoń < 0,5 m/s) i ≤ **12°** w szybkich;
   - zmiana znaku kierunku łokcia względem ciała (przeskok na drugą stronę) = FAIL zawsze.
3. **Łokieć nie wyprzedza dłoni.** Łokieć jest w środku łańcucha, więc zwykle porusza się wolniej niż dłoń.
   - Limit: prędkość łokcia ≤ 1,2 × prędkość nadgarstka + 0,1 m/s.
   - Wyjątek: początek zamachu w rzucie, bo bark rusza pierwszy. Taki wyjątek opisać w specu klipu.
4. **Prędkości kątowe.** Rzut spinningowy jest dużo wolniejszy niż rzut piłką baseballową (łokieć ~2450°/s, rotacja
   barku 5000–7500°/s).
   - W rzucie i zacięciu łokieć ≤ **1200°/s**, a rotacja barku ≤ **1500°/s**.
   - W pozostałych klipach łokieć ≤ **250°/s**.

## D. Gładkość (model minimum jerk)

Ręka człowieka porusza się gładko: prędkość dłoni od startu do celu ma kształt dzwonu, a ruch minimalizuje szarpnięcie
(pochodną przyspieszenia). Stąd:
- szarpnięcie dłoni, łokcia i kolana liczone z trzeciej różnicy. FAIL, gdy w klatce przekracza **4×** medianę klipu
  i nie wypada w chwili zdarzenia (chwyt, wyrzut, zacięcie). Klatki zdarzeń są w `clips.json` `events`;
- przejścia między pozami w kluczach: profil prędkości z jednym szczytem, a nie „schodek, stop, schodek”.

## E. Kolejność w rzucie (od bliższego do dalszego)

W rzucie wędką szczyty prędkości kątowej idą kolejno: **rotacja wewnętrzna barku → wyprost łokcia → nadgarstek
(odchylenie łokciowe)**. Badania rzutu muchowego pokazały to w każdej długości rzutu, a lepsi rzucający dokładają
nadgarstek późno.
- Sprawdzić kolejność szczytów w klipach `cast_*`: szczyt nadgarstka nie może poprzedzać szczytu łokcia.
- Ruch zaczyna się od nóg i tułowia (przeniesienie ciężaru), więc miednica rusza przed barkiem.

## F. Bark i obojczyk (rytm łopatkowo-ramienny)

Przy unoszeniu ramienia powyżej ~30° łopatka i obojczyk dokładają około ⅓ ruchu (stosunek ~2:1, zmienny w całym
łuku). W szkielecie gry odpowiada temu `clavicle_l/r`.
- Gdy ramię idzie nad głowę (zamach w rzucie), obojczyk się unosi. Na nieruchomym obojczyku ramię wygląda na
  wyrwane z barku.
- Limit: obrót obojczyka w górę od 10 do 40 % uniesienia ramienia powyżej 30°.

## G. Dłonie na sprzęcie

- Palce zginają się w kolejności MCP → PIP → DIP, a każdy palec owija rękojeść.
- Opuszki na powierzchni sprzętu, czyli 0–1,5 mm od niej, bez przenikania (to już sprawdza QA).
- Palce wolne od chwytu zostają w pozycji spoczynkowej: MCP ~30°, PIP ~40°, DIP ~25°. Nie mogą być proste ani
  rozczapierzone.
- Kciuk prawej dłoni leży na górze rękojeści albo wzdłuż niej, nie w powietrzu.

## H. Ocena Codexa

Codex dostaje:
- nieruchome klatki póz;
- dla każdego klipu pasek co drugiej klatki wokół najgorszego momentu według reguł C i D, z dwóch stron;
- tę listę reguł do zaznaczania naruszeń.

Ocena „ruch łokcia” musi wynosić co najmniej 8/10.

## I. Wysokość trzymanej wędki

Dopisane 2026-12-12 po pytaniu użytkownika o zdjęcia z gry 54: „czemu nadal te łokcie są tak wysoko?”. Wzorzec
użytkownika (wędkarz obracany co 15° i reguła z 11.12):
- kołowrotek i prawa dłoń przy prawym biodrze lub pasie, wędka skierowana przed siebie, dolnik pod przedramieniem;
- prawy łokieć przy boku;
- lewy łokieć nisko przy ciele, lewa dłoń sięga gałki od dołu.

Reguły C1 i H tego nie łapały. C1 mierzy łokieć względem linii bark–nadgarstek, więc przy dłoniach na wysokości
klatki piersiowej łokieć „przechodzi”, choć jest wysoko. Codex oceniał ruch łokcia, a nie jego wysokość.

Obowiązuje w klipach trzymania, zwijania i holu (`hold_idle`, `reel_loop`, `bail_close_crank`, `drag_tighten`,
`drag_loosen`, `fight_hold`, `fight_pump`). Nie dotyczy rzutów, przygotowania rzutu, zacięcia ani lądowania ryby.
- **Łokcie:** co najmniej **15 cm poniżej barku**, oba.
- **Kołowrotek** (jego stopka na uchwycie):
  - przy trzymaniu i zwijaniu najwyżej **15 cm nad miednicą**, czyli na wysokości pasa;
  - w holu najwyżej **30 cm nad miednicą**: wędka uniesiona do ryby, kołowrotek przy brzuchu.
- **Prawa dłoń w grze:** gra zapisuje stawy, a nie kołowrotek, więc mierzy się prawą dłoń. Dłoń leży ok. 13 cm nad
  stopką kołowrotka, stąd limity **28 cm** (trzymanie i zwijanie) i **43 cm** (hol) nad miednicą.

Te same limity sprawdza `anim_qa.py` w klipach i `game_trace.py` w śladzie z gry: pierwsza osoba i wędkarz NPC,
klatki, w których klip gra sam.

## Źródła

- [CDC: Joint Range of Motion Study (Soucie i in., Haemophilia 2011)](https://archive.cdc.gov/www_cdc_gov/ncbddd/jointrom/index.html)
- [Physiopedia: Range of Motion Normative Values](https://www.physio-pedia.com:443/Range_of_Motion_Normative_Values)
- [Zakresy ruchu barku, AAOS i duże kohorty (BMC Musculoskeletal Disorders 2020)](https://link.springer.com/article/10.1186/s12891-020-03665-9)
- [Czynny zakres ruchu barku, 6635 osób (JSES International 2023)](https://doaj.org/article/f89108d7c5c64d3194df530c9422a842)
- [Zakresy ruchu palców, zestawienie (PMC4372184, tab. 3)](https://pmc.ncbi.nlm.nih.gov/articles/PMC4372184/table/tbl3)
- [Li, Kim, Milutinović, Rosen: redundancja ramienia i stałe ułożenie łokcia](https://users.wpi.edu/~zli11/papers/C2012_ICRA_Rosen_KinematicRedundancy.pdf)
- [Rosen: synteza redundancji ramienia (swivel angle)](https://users.wpi.edu/~zli11/papers/B2013_Rosen_SynthesizingRedundancy.pdf)
- [Chen & Li 2022: przewidywanie postawy kończyny górnej, IK](https://cambridge.org/core/services/aop-cambridge-core/content/view/7ACD0EE648A2C9210540D813590802ED/S0263574722000789a.pdf/determining-human-upper-limb-postures-with-a-developed-inverse-kinematic-method.pdf)
- [Flash & Hogan 1985: model minimum jerk (J Neurosci)](https://pmc.ncbi.nlm.nih.gov/articles/PMC6565116)
- [Todorov 1998: ograniczenia modelu minimum jerk](https://homes.cs.washington.edu/%7Etodorov/papers/TodorovJNeurophys98.pdf)
- [Kinematyka rzutu muchowego: kolejność bark → łokieć → nadgarstek (Montana State)](https://scholarworks.montana.edu/handle/1/813)
- [Analiza 3D rzutu muchowego (ISBS)](https://ojs.ub.uni-konstanz.de/cpa/article/view/2932)
- [Prędkości kątowe w rzucie nad głową (PMC11565691)](https://pmc.ncbi.nlm.nih.gov/articles/PMC11565691)
- [Rytm łopatkowo-ramienny (Physiopedia)](https://www.physio-pedia.com/Scapulohumeral_Rhythm?lang=en)
- [Autodesk: swivel angle w solverze IK i przeskoki łokcia](https://help.autodesk.com/cloudhelp/2015/ENU/3DSMax/files/GUID-FABCED32-D76C-4CDB-AAB1-225736FE0EF3.htm)

# Wędkarz V0.6: macierz pokrycia kontroli

Spisane 2026-12-12 na polecenie użytkownika („kontrola ma sprawdzać dokładnie wszystko”). Wysokie łokcie w grze przeszły QA i
Codexa, bo nikt nie mierzył wysokości. Ta macierz pilnuje, żeby nie było więcej takich ślepych plam.

**Jak czytać tabelę:**
- Wiersz to aspekt animacji.
- Kolumny:
  - **Fabryka (automat):** `anim_qa.py`, `anim_motion.py` (reguły A–I) i `anim_posture.py` (P, K, M, T).
  - **Gra (automat):** `game_trace.py` na śladach z gry `elbow_trace_fp.csv` i `elbow_trace_npc.csv`: reguły A, C, D, I i G1–G6.
  - **Codex:** `game_codex.py`. Dostaje zdjęcia gracza z gry w 3. osobie (przód, 3/4, bok, tył) nad wzorcem użytkownika w tych samych
    kątach oraz widok z pierwszej osoby. Ma 15 obowiązkowych pytań Q1–Q15. Ocena to średnia z 2 przebiegów. Do tego dochodzą
    dotychczasowe przeglądy fabryczne A–E.
- Kolumna **NIE SPRAWDZANE** ma być pusta.

**Limity:**
- Są w specu: `qa`, `qa.motion` (z `qa.motion.height`), `qa.posture` i `qa.game`.
- Zapisano je z wzorca (`referencja_postawa_wedkarza`, reguły z 11.12 i ANATOMIA_REGULY_RUCHU.md), zanim zmierzono klipy.
- Wyjątki z pierwszego uruchomienia są opisane w polach `*_status`:
  - głowa przy kręceniu hamulcem patrzy na pokrętło;
  - wolna ręka w lądowaniu sięga po rybę;
  - palec na żyłce mierzony kanałem chwytu, nie odcinkiem żyłki.

**Cel V0.6:** 0 FAIL we wszystkich kolumnach automatu i każde pytanie Codexa ≥ 8/10.

## Postawa względem wzorca

| aspekt | fabryka (automat) | gra (automat) | Codex | nie sprawdzane |
|---|---|---|---|---|
| łokcie L/P: ramię od pionu i łokieć przy boku tułowia (od 2026-12-12 zamiast „≥ 15 cm pod barkiem”, które przepuszczało ramię odwiedzione o 41–51°) | I (ramię ≤ 35° od pionu, łokieć ≤ 12 cm od boku tułowia: trzymanie, zwijanie, hol, pompowanie, hamulec, `bail_close_crank`, zacięcie do 0,12 s; `anim_motion.arm_hang`) | I (to samo na ciele „dla świata” i NPC) | Q1 (ujęcia 0° i 90° obok wzorca, z tabelą zmierzonych kątów) | |
| dłoń i kołowrotek względem biodra, pasa i mostka | I (kołowrotek ≤ 15 / 30 cm nad miednicą), P9 (kołowrotek 20–55 cm przed miednicą) | I (prawa dłoń ≤ 28 / 43 cm), G1 | Q2 | |
| kąt i kierunek wędki | P1 (pochylenie: trzymanie 0–35°, hol 20–80°), P2 (odchylenie w bok ≤ 30°) | G6 (pochylenie w grze) | Q3 | |
| dolnik pod przedramieniem | P3 (dolnik ≤ 8 cm od przedramienia) | G1 (poza = klip) | Q4 | |
| uniesienie barków | P4 (≤ 3 / 5 cm), F (udział obojczyka) | G1 | Q5 | |
| pochylenie tułowia | P5 (w przód: trzymanie −5…20°, hol −25…20°; w bok ≤ 10°) | G1 | Q6 | |
| głowa, szyja, kierunek patrzenia | P6 (pochylenie głowy, patrzenie wzdłuż wędki ≤ 35°) | – | Q7 | |
| rozstaw stóp | P7 (0,30–0,70 m, w przód i tył 0,25–0,60 m), poślizg stóp, podeszwy | – | Q8 | |
| kolana | A (zgięcie 5–25° w pozach stałych, ≤ 60°), zasięg nóg | – | Q8 | |
| przenoszenie ciężaru | P8 (biodra między stopami: 0,15–0,85) | – | Q9 | |
| wolna ręka luźno przy udzie | P10, G (wolne palce) | – | Q10 | |

## Anatomia (reguły A–G, bez zmian)

| aspekt | fabryka (automat) | gra (automat) | Codex | nie sprawdzane |
|---|---|---|---|---|
| zakresy stawów | A (łokieć, przedramię, nadgarstek, bark, palce, kciuk, kolano) | A (zgięcie łokcia) | fabryka A–C, Q13 | |
| płaszczyzna zawiasu | B | (IK w grze to zawias dwukostny) | fabryka A–C | |
| łokieć C1–C4 | C1–C4 | C1–C4 | fabryka E (ruch łokcia), Q1 | |
| szarpnięcia | D | D (w obrębie pozy), G2 (przejścia) | fabryka E | |
| kolejność w rzucie | E | – | fabryka E (rzuty) | |
| palce | G (wolne palce, kciuk na sprzęcie) | – | fabryka D (dłonie), Q11 | |

## Kontakty i przenikania

| aspekt | fabryka (automat) | gra (automat) | Codex | nie sprawdzane |
|---|---|---|---|---|
| dłoń na rękojeści | szczelina dłoni na siedzisku, dłoń w wędce lub kołowrotku | G1 | Q11, fabryka D | |
| palce na gałce, opozycja kciuka | uchwyt gałki (kciuk, wskazujący), K3 (kąt kciuk–wskazujący ≥ 90°), dłoń w częściach ruchomych | G1 | Q11, fabryka D | |
| kciuk na górze rękojeści | K1 (≤ 60° od góry), G (kciuk na sprzęcie) | – | Q11 | |
| nóżka kołowrotka między środkowym a serdecznym | K2 | – | Q11, fabryka D | |
| palce w korpusie, rotorze, kabłąku | dłoń w wędce lub kołowrotku (wszystkie części), dłoń w częściach ruchomych | – | Q12 | |
| przedramię a kabłąk | przedramię w kołowrotku (drut kabłąka) | – | Q12 | |
| ręce w tułowiu i udach | ręka w tułowiu, ręka w udzie / noga w nodze (nowe) | – | Q12 | |
| rękaw w ciele | ręka w tułowiu (powierzchnie zewnętrzne); warstwy pod kamizelką tylko do wglądu | – | Q12 | |
| wędka lub żyłka przez ciało lub nogi | wędka w postaci, K4 (żyłka od szczytówki) | – | Q12 | |
| wędka w ziemi | K5 (≥ 5 cm nad ziemią) | – | Q12 | |

## Mechanika kołowrotka

| aspekt | fabryka (automat) | gra (automat) | Codex | nie sprawdzane |
|---|---|---|---|---|
| montaż: stopka kołowrotka na ReelMount wędki (≤ 1 mm) i kołowrotek obrócony jak wędka (≤ 0,5°), w każdej klatce każdego klipu i przejścia (od 2026-12-12, użytkownik zobaczył kołowrotek poza wędką) | ten sam montaż w klipach (anim_core.place_on: tylko przesunięcie) | M0 na każdym ciele gracza i NPC (`AnglerMotion.GearError`: mierzone są części na ekranie, nie węzły klipu); brak kolumn = FAIL | zbliżenia z boku z punktami (`gear_points.py`) | |
| korbka na HandlePivot (≤ 1 mm), obrót tylko wokół osi korbki (≤ 0,5°), gałka KnobPivot na swoim okręgu (≤ 1 mm) | osie z modelu kołowrotka | M0 | zbliżenia z boku z punktami | |
| kabłąk na BailPivot (≤ 1 mm), obrót tylko wokół osi kabłąka na rotorze (≤ 0,5°) | osie z modelu kołowrotka | M0 | zbliżenia z boku z punktami | |
| jedna wędka na ciele: wędka z FPP (przy kamerze) rysowana tylko w kamerze gracza | – | zbliżenia „szerokie” (1,4 m) każdego ciała: druga wędka w pobliżu widoczna | Q12 (zdjęcia gry) | |
| korba tylko do przodu | M1 (wszystkie klipy) | G1, G3 (klip z fabryki) | fabryka B | |
| kabłąk otwarty lub zamknięty zgodnie ze zdarzeniami | M2 | G3 | fabryka B | |
| palec podbiera żyłkę przed rzutem | M4 (palec przy rolce przy `line_picked`, kształt „hold” do wypuszczenia, „release” po nim) | – | fabryka B | |
| pokrętło hamulca w dobrą stronę | M3 | G3 | fabryka A | |
| rotor zgodny z korbą | M5 (przełożenie modelu), rotor w GLB z tego samego kanału | – | fabryka B | |

## Czas i zdarzenia

| aspekt | fabryka (automat) | gra (automat) | Codex | nie sprawdzane |
|---|---|---|---|---|
| czasy zdarzeń | T1 (`release`, `hook_set`, `grab`), M2 (`bail_open`, `bail_closed`), M4 (`line_picked`) | – | fabryka E | |
| szwy pętli | T2, D na szwie | D | fabryka E | |
| spoczynek na początku i końcu klipów jednorazowych | T3 | G2 | – | |

## Siatka

| aspekt | fabryka (automat) | gra (automat) | Codex | nie sprawdzane |
|---|---|---|---|---|
| rozciągnięcia i rozdarcia skóry | rozciągnięcie (cała postać ≤ 1 %), regiony (nowe, ≤ Idle_Loop + 2 %) | – | Q13 | |
| deformacja dłoni, nadgarstka, łokcia, barku | regiony dłoń, przedramię, ramię, bark: rozdarte i zapadnięte | – | Q13, fabryka D | |

## Gra a fabryka

Gracz ma dwa ciała (od 2026-12-12). Ciało „dla świata” (`AnglerMotion.CreatePlayerWorld`) gra klipy 1:1 na własnej wędce, jak wędkarz NPC. Rysuje się w każdej kamerze poza kamerą gracza, a w niej zostaje tylko jego cień. Ciało FPP (`CreatePlayer`) trzyma wędkę gry tam, gdzie kadruje ją widok, rysuje się tylko w kamerze gracza i nie rzuca cienia. Przyczyna: w klipie kołowrotek siedzi 0,45 m pod oczami, czyli 48° pod środkiem kadru, a połowa wysokości kadru to 35°. Postawę (I, G1, G6) ocenia się więc na ciele „dla świata”, a ciało FPP sprawdza się pod kątem kadru (G5) i anatomii (A, C, D).

| aspekt | fabryka (automat) | gra (automat) | Codex | nie sprawdzane |
|---|---|---|---|---|
| poza w grze = klip (bez offsetów IK, bez podnoszenia wędki) | – | G1 (dłonie i łokcie ≤ 5 cm), G6, I na ciele gracza „dla świata” (`elbow_trace_world.csv`) i NPC | Q1–Q4 (zdjęcia gry) | |
| widok FPP (kadr, ręce w kadrze, kamera nie w ciele) | – | G5 | Q14 | |
| przejścia między klipami bez skoków | – | G2 | – | |
| każdy stan gry przez swój klip | – | G3, G4 (każda poza w śladach) | – | |

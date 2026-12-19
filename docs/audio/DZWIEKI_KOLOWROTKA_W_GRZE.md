# Dźwięki kołowrotka w grze (2026-12-13)

Prawdziwe nagrania kołowrotka, rzutu i plusków zastąpiły w grze syntezę i część starego zestawu. Źródła, licencje i
wybór opisuje `DZWIEKI_KOLOWROTKA_ZRODLA.md`. Autorzy i przypisania CC BY są w `assets/sounds/CREDITS.md` i w
`unity/Assets/StreamingAssets/CREDITS_DZWIEKI.txt` (ten plik trafia do buildu).

## Jak powstają pliki

```
blender -b --factory-startup --python tools/audio/build_sounds.py -- X:\Gra\audio-sources\kolowrotek_2026-12-13 unity/Assets/Resources/Sounds --only reel
```

Pobrane nagrania leżą poza repozytorium (`<id>_<autor>.ogg`). Skrypt ma tabele `REEL_SOUNDS`, `SWISHES`, `PLOPS`,
`KNOB`, `TICKS` i funkcję `build_reel`. Bez `--only reel` buduje cały zestaw, a zestaw kołowrotka dokłada, jeśli
podano `--reel-dir DIR`.

Każdy plik przechodzi te kroki:

1. **Wycięcie fragmentu.** Fragmenty wybrano z analizy: widma, obwiedni 5 ms, wykrytych transjentów i okresu
   kliknięć z autokorelacji.
2. **Kanał.** `M` = średnia kanałów. Wszystkie źródła mają kanały zgodne w fazie, z wyjątkiem 408252 (zob. niżej).
3. **Filtr górnoprzepustowy.** Wartości w Hz są w tabeli. Filtr usuwa szum wiatru, dudnienie mikrofonu i, w
   loop_line_spool, buczenie poniżej 800 Hz.
4. **Odszumianie** tam, gdzie tło było słyszalne (kolumna „szum”). Działa jako odejmowanie widmowe STFT 2048/512 z
   profilu ciszy podanego w nagraniu: siła 1,6, podłoga 0,12, wygładzona bramka. Sygnał jest dopełniany zerami z obu
   stron, żeby koniec nie zanikał.
5. **Pętle.**
   - `loop_matched` szuka końca w ostatnich 0,3 s, którego obwiednia 5 ms najlepiej pasuje do początku, i skleja go
     przenikaniem o stałej mocy (`xf` w s).
   - Kontrola szwu: skok obwiedni na szwie mieści się w wewnętrznym p90 pętli, ×3 bez słyszalnego trzasku. Wyjątek
     to crank_slow: 28,2 dB przy p90 25,7. To rzadkie, pojedyncze tyknięcia, więc skok jest naturalny dla tej
     faktury, a widmo na szwie jest czyste.
6. **Normalizacja.** Pętle dostają −24 dBFS RMS, jak reszta pętli gry. Jednorazowe dostają −3 dBFS szczytu z
   miękkim limiterem od −1 dBFS, jak reszta `sfx_`.
7. **Zapis.** Pliki są zapisywane jako OGG Vorbis i importowane przez `unity/Assets/Editor/SoundImport.cs`:
   `loop_` jako CompressedInMemory, `sfx_` jako DecompressOnLoad.

## Pliki

| plik | źródło (licencja) | fragment [s] | hp | szum | pętla | użycie w grze (`Sound.cs`) |
|---|---|---|---|---|---|---|
| loop_reel_crank_slow | 716634 AudioPapkin (CC0) | 8,0–11,6 | 200 | – | xf 0,2 | korba ≤ ~1,1 obr./s; nagranie ~36 tyknięć/s ≈ 0,8 obr./s (`CrankSlowTurns`); pitch = obroty/0,8 (0,6–1,5) |
| loop_reel_crank_fast | 716635 AudioPapkin (CC0) | 0,02–1,46 | 200 | – | xf 0,15 | korba ≥ ~1,9 obr./s; ~110 tyknięć/s ≈ 2,4 obr./s (`CrankFastTurns`); pitch = obroty/2,4 (0,7–1,4); między 1,1 a 1,9 przenikanie |
| loop_reel_drag_slow | 789553 Omiranda14 (**CC BY 4.0**) | 0,4–4,5 | 150 | – | xf 0,2 | hamulec 30–80 klików/s (`DragSlowRate` 45); poniżej ~30/s grają pojedyncze ziarna syntezy z sfx_drag_ticks |
| loop_reel_drag_mid | 486167 Ruben_Uitenweerde (**CC BY 3.0**) | 23,7–25,4 | 300 | profil 19,0–21,5 | xf 0,25 | hamulec spinningowy ~118/s (`DragMidRate`), przenikanie 80–115 i 160–210 klików/s |
| loop_reel_drag_fast | 507070 paulprit (CC0) | 1,0–3,6 | 150 | – | xf 0,25 | szybki odjazd ~200/s (`DragFastRate`); głośność rośnie z tempem (0,7→1 między 130 a 500/s) |
| loop_line_spool | 95564 j1987 (CC0) | 5,7–7,0 | 800 | – | xf 0,2 | żyłka schodzi ze szpuli w locie zestawu; loop_line_out zostaje na zwijanie przez przelotki |
| sfx_bail_open | 486167 Ruben_Uitenweerde (**CC BY 3.0**) | 13,70–13,98 | 300 | profil 19,0–21,5 | – | otwarcie kabłąka (rzut, F); głośność 0,55 |
| sfx_bail_close | 486167 Ruben_Uitenweerde (**CC BY 3.0**) | 22,08–22,42 | 300 | profil 19,0–21,5 | – | zamknięcie kabłąka; głośność 0,7 |
| sfx_drag_knob_1..6 | 789552 Omiranda14 (**CC BY 4.0**) | 6 najgłośniejszych zatrzasków z 0,6–5,0 (0,70; 1,25; 2,70; 3,05; 4,10; 4,40), po 0,16 s | 300 | – | – | klik pokrętła hamulca co ≥ 0,045 zmiany nastawy (kółko myszy = 0,05), najwyżej co 40 ms; pitch 1,04 dokręcanie, 0,97 luzowanie; głośność 0,5 |
| sfx_drag_ticks | 789553 Omiranda14 (**CC BY 4.0**) | 12 pojedynczych klików z 0,4–4,5, po 20 ms (`TICK_SECONDS`), 12 ms ciszy przed każdym, wygaszanie wykładnicze | 150 | – | – | ziarna dla syntezy wolnego terkotu; liczba ziaren = długość/0,02, czyli 12 (kod miał wcześniej na sztywno 11) |
| sfx_rod_swish_1..5 | 371313 Mrthenoronha (CC0) | 2,55–3,15; 3,85–4,5; 5,1–5,85; 14,55–15,2; 15,88–16,4 | 120 | – | – | rzut (głośność 0,45 + 0,55 × siła, pitch 0,9–1,12) i zacięcie (1,0, pitch 1,15); losowe bez powtórzeń |
| sfx_float_plop_1..5 | 682165 HenKonen (CC0) | 8,6–8,95; 9,44–9,78; 3,38–3,75; 6,25–6,58; 7,22–7,56 | 80 | – | – | wpadnięcie spławika (1,0) + sfx_bobber_hit (0,3) |
| sfx_lure_splash | 849752 JoelMcDaniel (CC0) | 0–0,68 | 70 | – | – | wpadnięcie przynęty spinningowej (1,0) |
| sfx_feeder_splash | 404829 nilbul (CC0) | 0–0,87 | 50 | – | – | wpadnięcie koszyka zanętowego (1,0) |
| sfx_line_creak | 450849 kyles (CC0) | 0,45–1,25 | 300 | – | – | napięta żyłka w holu przy obciążeniu > 70 % wytrzymałości, co 1,2–3,4 s, głośność 0,2–0,5 rosnąca z obciążeniem |

Głośności pętli w kodzie: korba slow/fast 0,3 (stara 0,32), hamulec slow 0,42, mid 0,5, fast 0,5 (stary 0,5),
szpula 0,32. Pozostałe wartości wejścia i wyjścia warstw są takie jak przy starych pętlach. Na korbie i hamulcu warstwy
przenikają się z pierwiastkiem udziału, czyli przy stałej mocy. Pitch korby spada o 8 % pod pełnym obciążeniem.

## Zapasy (synteza i stare pliki)

Gdy nie ma nowego pliku, gra wraca do tego, co grało wcześniej:

- **Korba i hamulec.** Bez par slow/fast lub slow/mid/fast gra ładuje stare `loop_reel_crank` i `loop_reel_drag`.
- **Kabłąk.** Bez `sfx_bail_*` gra syntezowany klik `OneShot.Bail`.
- **Pluski.** Bez nowych plusków gra stary `sfx_plop` (koszyk z pitch 0,62).
- **Świsty.** Bez `sfx_rod_swish_1..5` gra stary `sfx_rod_swish`.
- **Żyłka w locie.** Bez `loop_line_spool` gra `loop_line_out`.
- **Ziarna terkotu.** Ich liczbę gra liczy z długości pliku.
- **Pomost.** `amb_pier` używa `amb_hull` jako zapasu.

## Wymienione stare pliki

Oba stare pliki pochodziły od craigsmith. Według opisu autora jego nagrania to kopie efektów z bibliotek studiów
filmowych z lat 1930–1960, więc ich pochodzenie jest niepewne.

- **sfx_drag_ticks** (482762 craigsmith) zastąpiony kliknięciami z 789553.
- **amb_pier** (438839 craigsmith) usunięty. Pomost gra `amb_hull` (637945 kyles, CC0, woda uderzająca o drewno),
  z głośnością i zasięgiem pomostu (0,75; 2,5–90 m).

## Nieużyte nagrania z zestawu

| id | dlaczego |
|---|---|
| 408252 (170129, CC0) | Kanały w niemal przeciwnej fazie (korelacja L/P −0,64). Dudnienie wiatru jest ok. 18 dB nad dźwiękiem kołowrotka. |
| 507076 (paulprit, CC0) | Wolny terkot muchówki, ~61/s. Ten zakres pokrywa 789553, który brzmi czyściej. |
| 507074 (paulprit, CC0) | Średni terkot muchówki, 77→118/s. Tempo się zmienia, więc nie da się z niego zrobić równej pętli. Średni zakres gra 486167 (kołowrotek spinningowy, jak w grze). |
| 507089 (paulprit, CC0) | ~24 klików/s, ciche (−37 dB RMS). To zakres, w którym i tak grają pojedyncze ziarna syntezy. |
| 789551 (Omiranda14, CC BY 4.0) | Nieregularny mechanizm (tempo 44–74/s, opis nie mówi, który mechanizm). Nie pasuje ani do korby, ani do hamulca. |
| 249409 (rsths13, CC BY 3.0) | Dominuje dudnienie. Kołowrotek jest ok. −50 dB. |
| 102828 (juskiddink, CC BY 4.0) | Łódź i wiatr. Brak czystych fragmentów kołowrotka. |

## Czego brakuje

- **Antyrewers.** Gra nie ma takiej mechaniki, a w zestawie nie było czystego nagrania przełącznika. Nic nie
  podpięto.
- **Ekran napisów.** W grze go nie ma. Przypisania CC BY są w `assets/sounds/CREDITS.md` i jadą z buildem jako
  `StreamingAssets/CREDITS_DZWIEKI.txt`. Gdy powstanie ekran autorów, trzeba tam dodać te trzy pozycje.

## Głośność względem reszty gry

Pomiar plików: szczyt i RMS z okien 50 ms głośniejszych niż −50 dBFS. „W grze” to RMS + 20·log10(głośność w kodzie)
przy pełnej sile czy obciążeniu, przed tłumieniem odległością.

| dźwięk | plik: szczyt / RMS [dBFS] | w grze [dB] | poprzednik w grze [dB] |
|---|---|---|---|
| korba slow / fast | −1,5 / −24,3; −9,2 / −24,1 | −34,8 / −34,6 | loop_reel_crank −24,0 × 0,32 → −33,9 |
| hamulec slow / mid / fast | −3,3 / −24,4; −5,2 / −24,4; −7,8 / −24,5 | −31,9 (×0,7 przy wolnym → −35) / −30,4 / −30,5 | loop_reel_drag −24,3 × 0,5 → −30,3 |
| żyłka w locie | −1,5 / −24,3 | −34,2 | loop_line_out −24,1 × 0,35 → −33,2 |
| świst rzutu (5 wersji, średnio) | −3,1 / −24,5 | −24,5 (+ sfx_cast_throw −21,2) | sfx_rod_swish −17,2 × 0,85 → −18,6 |
| świst zacięcia | jw. | −24,5 | sfx_rod_swish × 0,75 → −19,7 |
| spławik + bobber_hit | −3,1 / −26,7 | −25,0 łącznie | sfx_plop × 0,85 + bobber_hit × 0,35 → −23,3 |
| przynęta | −3,2 / −27,0 | −27,0 | sfx_plop × 0,85 → −24,9 |
| koszyk | −2,9 / −29,0 (0,86 s, długi ogon) | −29,0 | sfx_plop × 1,0 (pitch 0,62) → −23,5 |
| kabłąk otw. / zamk. | −3,3 / −26,9; −3,5 / −27,2 | −32,1 / −30,3 | synteza `OneShot.Bail` |
| pokrętło hamulca | −3,5 / −23,6 | −29,6 | brak (nowy dźwięk) |
| skrzyp żyłki | −3,3 / −30,4 | −44 … −36 | brak (nowy) |
| dla porównania: kroki, wiosła, ryby (pliki) | −3 / −20 … −30 | zależnie od kroku i odległości | – |
| dla porównania: tło jeziora, ptaki | −24 … −27 RMS | ≈ −35 … −33 | – |

Wnioski:

- **Pętle** stoją dokładnie tam, gdzie stare: ±1 dB.
- **Świsty** są o 5–6 dB cichsze niż stary świst. Stary był krótkim, gęstym „wziuuu” z bambusa. Nowe to prawdziwe
  zamachy wędką z dłuższym, miękkim ogonem. Głośność w kodzie podniesiono (rzut 0,45–1, zacięcie 1,0), ale szczyt jest
  już przy −3 dBFS, więc wyżej nie da się bez przesterowania. Uderzenie rzutu daje nadal `sfx_cast_throw`.
- **Pluski** są o 2–5 dB cichsze w RMS. Koszyk ma długi ogon, który zaniża średnią, a jego uderzenie ma ten sam
  szczyt. Pluski są mniejsze i bardziej naturalne niż jeden wspólny „plop”.
- **Mechanika** (kabłąk, pokrętło, skrzyp) gra wyraźnie pod tłem. Tak brzmi z bliska prawdziwy kołowrotek.

Poziomy w grze z testu smoke (Listen, szczyt RMS z `AudioListener.GetOutputData`) są w sekcji niżej.

## Test (smoke `sound`)

`FISHSIM_SMOKE=1 FISHSIM_SMOKE_ONLY=sound` (`unity/Assets/Scripts/Game/Smoke.Sound.cs`). `Sound.LogEvents` zapisuje
każde zdarzenie (`SOUND nazwa (#n, t s)`) oraz start i stop każdej pętli. Po holu `ReelSet` sprawdza po kolei:

1. **Korba.** Przemiata 0,25→3,5 obr./s. Obie pętle muszą osiągnąć ≥ 0,5.
2. **Hamulec.** Przemiata 15→320 klików/s. Ziarna i wszystkie trzy pętle muszą osiągnąć ≥ 0,3.
3. **Pokrętło hamulca.** 12 kroków.
4. **Wpadnięcia.** Trzy (koszyk, spławik, przynęta).
5. **Skrzyp żyłki.**
6. **Kabłąk.** Otwarty i zamknięty ręcznie.

Na koniec test wymaga, żeby zagrał każdy nowy prefiks `sfx_` i każda z 6 nowych pętli.

### Wynik 2026-12-13 (build Windows, RTX 3080, `SMOKE OK (sound)`)

Wszystkie nowe pliki zagrały w teście. W logu jest 297 linii `SOUND`.

| przebieg | najwyższy poziom |
|---|---|
| przemiatanie korby | slow 0,89, fast 1,00 |
| przemiatanie hamulca | ziarna 1,00, slow 0,70, mid 0,71, fast 0,86 |
| loop_line_spool w locie | 1,00 |

Jednorazowe:

- kabłąk: otwarty 2, zamknięty 2 (w rzutach i ręcznie)
- pokrętło: wszystkie 6 wersji, 14 klików
- świsty 1–2, spławik 2–3 + bobber_hit, przynęta, koszyk
- skrzyp żyłki: 3

Wyjście miksu (`AudioListener`, RMS / szczyt, w południe przy bezchmurnym niebie):

| stan | wyjście [dB] |
|---|---|
| sama cisza tła (wiatr 0,34) | −28,7 / −11,1 |
| korba 0,7 obr./s (slow 0,84) | −26,1 / −9,0 |
| korba 2,6 obr./s (fast 1,0) | −26,1 / −8,9 |
| hamulec 20 klików/s (ziarna syntezy) | −26,3 / −4,2 |
| hamulec 45/s (slow 0,45) | −30,9 / −11,8 |
| hamulec 118/s (mid 0,70) | −33,9 / −18,0 |
| hamulec 230/s (fast 0,75) | −29,3 / −13,3 |
| dla porównania: wiosłowanie | −30,6 / −10,5 |

Tło w tym czasie cichło, bo wiatr spadł z 0,34 do 0,11. Z tego powodu pomiary hamulca wychodzą poniżej pierwszego
pomiaru ciszy.

Korba i hamulec grają na poziomie wiosłowania i tła jeziora: słychać je, ale nie zagłuszają otoczenia. Ziarna
syntezy przy wolnym terkocie mają najwyższe szczyty (−4 dB), bo to suche, pojedyncze kliknięcia. Tak samo było przed
zmianą.

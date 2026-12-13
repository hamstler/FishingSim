# Dźwięki kołowrotka i wędkowania: przegląd źródeł (Fishfold)

Przegląd z 2026-12-13. Nic nie zostało pobrane, nie założono żadnego konta i niczego nie kupiono.
Dane każdego nagrania (licencja, format, próbkowanie, długość, rozmiar oryginału, opis, tagi, ocena
słuchaczy) odczytano z jego strony na freesound.org. **Nagrań nie odsłuchano.** Ocena jakości (1–5) to
szacunek z opisu, sprzętu nagrywającego, formatu i ocen słuchaczy Freesound. Przed włączeniem do gry
każde nagranie trzeba odsłuchać.

Licencje (pełne teksty):

- **CC0 1.0** (domena publiczna, bez obowiązku podawania autora): https://creativecommons.org/publicdomain/zero/1.0/legalcode
- **CC BY 3.0** (wymaga podania autora): https://creativecommons.org/licenses/by/3.0/legalcode
- **CC BY 4.0** (wymaga podania autora): https://creativecommons.org/licenses/by/4.0/legalcode

Pozycje CC BY oznaczono w tabelach jako **⚠ CC BY**: w napisach końcowych i w `assets/sounds/CREDITS.md`
trzeba podać tytuł, autora, link i licencję. Licencje NC (bez użytku komercyjnego) i ND odrzucono już w
filtrze wyszukiwania.

Skąd pobierać: oryginały (WAV/FLAC/AIFF) są na Freesound dostępne tylko po zalogowaniu. Bez konta są
dostępne publiczne podglądy HQ (OGG Vorbis ok. 250 kb/s, pełna długość, adres
`https://cdn.freesound.org/previews/<id/1000>/<id>_<id-użytkownika>-hq.ogg`). Tak pobrano dźwięki, które gra
ma dziś. Do pętli i dalszej obróbki lepsze są oryginały, ale konto musiałby założyć sam użytkownik.

## Pobrane (2026-12-13, za zgodą użytkownika)

Cały rekomendowany zestaw (13 plików CC0 i 6 CC BY) pobrano jako publiczne podglądy HQ z `cdn.freesound.org`.
Konta nie zakładano. Pliki leżą poza repozytorium w `X:\Gra\audio-sources\kolowrotek_2026-12-13\` pod nazwami
`<id>_<autor>.ogg`, jak oczekuje `tools/audio/build_sounds.py`. Każdy plik to poprawny OGG Vorbis o długości
zgodnej ze stroną dźwięku. Razem 10,25 MB. 2026-12-13 12 z nich trafiło do gry (27 plików, opis w `DZWIEKI_KOLOWROTKA_W_GRZE.md`), autorzy CC BY są w
`assets/sounds/CREDITS.md` i `unity/Assets/StreamingAssets/CREDITS_DZWIEKI.txt`.

| Plik | Licencja | Kanały, próbkowanie | Długość | Rozmiar |
|---|---|---|---|---|
| 408252_170129.ogg | CC0 1.0 | 2 ch, 48 kHz | 86,00 s | 2362 KB |
| 716634_AudioPapkin.ogg | CC0 1.0 | 2 ch, 44,1 kHz | 40,85 s | 1214 KB |
| 716635_AudioPapkin.ogg | CC0 1.0 | 2 ch, 44,1 kHz | 3,93 s | 95 KB |
| 95564_j1987.ogg | CC0 1.0 | 2 ch, 44,1 kHz | 18,31 s | 558 KB |
| 507076_paulprit.ogg | CC0 1.0 | 2 ch, 48 kHz | 6,53 s | 197 KB |
| 507074_paulprit.ogg | CC0 1.0 | 2 ch, 48 kHz | 5,49 s | 202 KB |
| 507070_paulprit.ogg | CC0 1.0 | 2 ch, 48 kHz | 4,68 s | 150 KB |
| 507089_paulprit.ogg | CC0 1.0 | 2 ch, 48 kHz | 7,41 s | 160 KB |
| 371313_Mrthenoronha.ogg | CC0 1.0 | 2 ch, 44,1 kHz | 20,50 s | 505 KB |
| 849752_JoelMcDaniel.ogg | CC0 1.0 | 2 ch, 48 kHz | 0,68 s | 19 KB |
| 404829_nilbul.ogg | CC0 1.0 | 2 ch, 44,1 kHz | 0,87 s | 24 KB |
| 682165_HenKonen.ogg | CC0 1.0 | 2 ch, 48 kHz | 11,18 s | 329 KB |
| 450849_kyles.ogg | CC0 1.0 | 1 ch, 48 kHz | 1,42 s | 25 KB |
| 486167_Ruben_Uitenweerde.ogg | ⚠ CC BY 3.0 | 1 ch, 48 kHz | 27,24 s | 387 KB |
| 249409_rsths13.ogg | ⚠ CC BY 3.0 | 2 ch, 48 kHz | 7,84 s | 151 KB |
| 102828_juskiddink.ogg | ⚠ CC BY 4.0 | 2 ch, 44,1 kHz | 124,79 s | 2889 KB |
| 789551_Omiranda14.ogg | ⚠ CC BY 4.0 | 2 ch, 48 kHz | 11,30 s | 322 KB |
| 789552_Omiranda14.ogg | ⚠ CC BY 4.0 | 2 ch, 48 kHz | 19,46 s | 509 KB |
| 789553_Omiranda14.ogg | ⚠ CC BY 4.0 | 2 ch, 48 kHz | 9,84 s | 402 KB |

Tekst przypisania dla pozycji CC BY (wzór): „Fishing reel” by Ruben_Uitenweerde, https://freesound.org/s/486167/,
CC BY 3.0. Tak samo: „FishingReel.WAV” by rsths13 (249409, CC BY 3.0), „Lake fishing.wav” by juskiddink (102828,
CC BY 4.0), „FieldRecording_FishingReelMechanism_1/2/3” by Omiranda14 (789551–789553, CC BY 4.0).

---

## Rekomendowany zestaw

Pozycje z dopiskiem „w grze” już są w `unity/Assets/Resources/Sounds/` (z sesji z 2026-12-08). Zostają, a
rekomendacja je uzupełnia. Nowe pliki do pobrania są pogrubione.

| Dźwięk | Najlepszy kandydat | Zapas / warianty | Licencja |
|---|---|---|---|
| Zwijanie, wolno / średnio / szybko (pętla) | **408252** „fishing reel.wav” (170129): 86 s kołowrotka spinningowego w różnych tempach, Zoom H6, 48 kHz/24 bit | 509902 tosha73 (w grze, `loop_reel_crank`); **716634 / 716635** AudioPapkin, stary kołowrotek wolno / szybko | CC0 |
| Zwijanie, prawdziwy spinning markowy | **249409** „FishingReel.WAV” (rsths13): Shimano Symetre | **102828** juskiddink: rzut błystką Mepps z łodzi i zwijanie, 125 s | ⚠ CC BY 3.0 / 4.0 |
| Żyłka schodzi ze szpuli przy rzucie | 725425 mwchristian95 (w grze, `loop_line_out`) | 464697 BranndyBottle (w grze); **95564** j1987 „Whirr of a fishing reel”, 18 s (też na wolny bieg) | CC0 |
| Żyłka ściągana przez rybę / terkot hamulca, spinning | **486167** „Fishing reel” (Ruben_Uitenweerde): zwijanie i hamulec puszczający przy szarpnięciu, 27 s, 48 kHz/24 bit | (brak CC0 ze spinningu) | ⚠ CC BY 3.0 |
| Terkot hamulca wolno / średnio / szybko (CC0) | **507076** wolno, **507074** średnio, **507070** szybko (Hardy Angel, paulprit) | 507099 (w grze, `loop_reel_drag`); **507089** Einarrson wolno; 563556 (w grze) | CC0 |
| Kliknięcia pokrętła hamulca | **brak** | własne nagranie lub synteza | – |
| Kabłąk: otwarcie / zamknięcie | **brak osobnego nagrania** | wyciąć z 509902 (sesja z 12-08 słyszała tam klik); sprawdzić **789551–789553** Omiranda14 „Reel Mechanism” | CC0 / ⚠ CC BY 4.0 |
| Przełącznik antyrewersu | **brak** | jak wyżej: 789551–789553, inaczej własne nagranie | ⚠ CC BY 4.0 |
| Świst wędki | **371313** Mrthenoronha: wiele zamachów bambusową wędką, 20,5 s | 725426 mwchristian95 (pobrany, nieużyty); 60006 qubodup (w grze); 60030/60011 qubodup | CC0 |
| Plusk przynęty / ciężarka | **849752** JoelMcDaniel: prawdziwa przynęta z ciężarkiem uderza w wodę | 853279 el_boss (w grze, `sfx_plop`); **682165** HenKonen, kamyki do stawu (spławik, drobne) | CC0 |
| Plusk koszyka zanętowego (cięższy) | **404829** nilbul, średni kamień w wodę | 178736 jc144940 kamienie w rzece | CC0 |
| Wolny bieg (baitrunner) | **95564** j1987 (szum szpuli, ocena 4,7 z 42) | 266876 Frk_Yde „Amb7000” (multiplikator, słaba jakość) | CC0 |
| Żyłka trąca przelotki | **brak** | **450849** kyles, tarcie żyłki nylonowej (warstwa); synteza | CC0 |

**Rozmiar nowych plików** (oryginały / podglądy HQ OGG):

- CC0, 13 plików (408252, 716634, 716635, 95564, 507076, 507074, 507070, 507089, 371313, 849752, 404829,
  682165, 450849): oryginały ok. 52,8 MB, podglądy ok. 6,4 MB (208 s).
- CC BY, 6 plików (486167, 249409, 102828, 789551, 789552, 789553): oryginały ok. 41,7 MB, podglądy ok.
  6,2 MB (200 s).
- **Razem: ok. 94,5 MB oryginałów albo ok. 12,6 MB podglądów.** Po przycięciu w grze zostanie ok. 3–5 MB OGG.

Jeśli gra ma zostać w 100 % na CC0, wystarczy część CC0. Wtedy hamulec spinningowy daje kołowrotek muchowy
(Hardy, Einarrson): zapadka muchówki terkocze grubiej i głośniej niż przedni hamulec spinningu.

**Braki i propozycje:**

1. **Kliknięcia pokrętła hamulca, klik kabłąka, przełącznik antyrewersu:** w żadnej darmowej bibliotece o
   jasnej licencji nie ma ich jako osobnych nagrań. Najlepiej nagrać je samemu: telefon lub dyktafon z bliska
   (5–10 cm), cichy pokój, prawdziwy kołowrotek. Każdy ruch po 10–20 razy, w obu kierunkach. Nagranie własne
   nie wymaga licencji. Zastępczo: wyciąć kliki z 509902 (CC0) albo z 789551–789553 (CC BY, do odsłuchu), a
   ostatecznie zostawić syntezę z `Synth.cs` (gra ma dziś syntetyczny klik kabłąka).
2. **Terkot przedniego hamulca spinningu na CC0:** brak. Do wyboru: 486167 (CC BY 3.0), muchówka CC0 albo
   własne nagranie (ciągnąć żyłkę ręką przy różnych ustawieniach hamulca: wolno, średnio, szybko).
3. **Żyłka w przelotkach:** brak nagrań. Synteza (szum filtrowany pasmowo, głośność i wysokość od prędkości
   żyłki) z warstwą 450849.
4. **Wolny bieg baitrunnera:** brak pewnego nagrania. 95564 jest najbliżej (do odsłuchu). Inaczej własne
   nagranie albo pętla z 507089 (wolny terkot) przyciszona i przefiltrowana.

**Do wymiany w grze (ryzyko pochodzenia):** 482762 „R18-19-Fishing Reel Spins.wav” (craigsmith), w grze
jako `sfx_drag_ticks`, ma opis, według którego to kopie hollywoodzkich efektów optycznych i magnetycznych z lat
1930–1960, przeniesione na taśmę przez USC Cinema i zdigitalizowane przez autora. Autor wystawił je jako CC0,
ale nagrania pochodzą z bibliotek studiów filmowych, a zasada projektu każe odrzucać pliki z filmów.
Tak samo opisano 438839 „G54-04-Pier Lap.wav” (w grze jako `amb_pier`, spoza tematu kołowrotka) i 480840
„R23-38-Oar Splash.wav” (pobrany, nieużyty). Proponuję zastąpić 482762 kliknięciami zapadki wyciętymi z
507089 lub 507076, a 438839 nagraniem 637945 kyles (już w grze jako `amb_hull`) lub innym CC0.

---

## Pełna tabela kandydatów

Kolumny: dźwięk, strona, autor, licencja, długość, format i próbkowanie (rozmiar oryginału), jakość 1–5
(szacunek, bez odsłuchu), uwaga. „r 4,7/42” = średnia ocena słuchaczy Freesound i liczba ocen.

### Zwijanie (korbka, rotor)

| Dźwięk | Strona | Autor | Licencja | Dł. | Format | Jak. | Uwaga |
|---|---|---|---|---|---|---|---|
| zwijanie, różne tempa | https://freesound.org/s/408252/ | 170129 | CC0 1.0 | 86,0 s | WAV 48 kHz/24 bit, stereo (23,6 MB) | 4 | Zoom H6; tagi „spinning, cast, lake”, ale też „bicycle”: sprawdzić odsłuchem. Długie: można wyciąć pętle wolno/średnio/szybko z jednego kołowrotka. r 4,1/13 |
| zwijanie, spinning | https://freesound.org/s/509902/ | tosha73 | CC0 1.0 | 33,5 s | WAV 48 kHz/24 bit, stereo (9,2 MB) | 5 | **w grze** (`loop_reel_crank`). Kliki szpuli, prawdopodobnie też kabłąk. r 4,9/30 |
| zwijanie wolno, stary kołowrotek | https://freesound.org/s/716634/ | AudioPapkin | CC0 1.0 | 40,8 s | WAV 44,1 kHz/16 bit, stereo (6,9 MB) | 4 | Zoom H6, REAPER; tagi „spinning, old”. Długie: dobre na pętlę. r 4,9/8 |
| zwijanie szybko, stary kołowrotek | https://freesound.org/s/716635/ | AudioPapkin | CC0 1.0 | 3,9 s | WAV 44,1 kHz/16 bit, stereo (0,7 MB) | 4 | para do 716634. r 5,0/6 |
| zwijanie | https://freesound.org/s/118973/ | esperri | CC0 1.0 | 9,1 s | AIFF 48 kHz/16 bit, 6 kanałów (5,0 MB) | 3 | pobrany 12-08, nieużyty. Plik 6-kanałowy (trzeba zmiksować). r 4,5/31 |
| zwijanie | https://freesound.org/s/466205/ | Harrisando | CC0 1.0 | 6,9 s | WAV 48 kHz/16 bit, stereo (1,3 MB) | 3 | r 3,7/7 |
| zwijanie zrywami | https://freesound.org/s/708225/ | Mythmazter | CC0 1.0 | 6,8 s | WAV 48 kHz/24 bit, stereo (1,9 MB) | 3 | kołowrotek na wędce, zrywy jak przy holu, nagranie w plenerze. Bez ocen |
| zwijanie | https://freesound.org/s/725424/ | mwchristian95 | CC0 1.0 | 2,7 s | WAV 44,1 kHz/16 bit, stereo (0,5 MB) | 3 | krótkie, na pętlę za mało. Bez ocen |
| zwijanie | https://freesound.org/s/755837/ | Sami_Zadoud | CC0 1.0 | 18,5 s | WAV 44,1 kHz/16 bit, stereo (3,1 MB) | 3 | r 4,7/3 |
| kręcenie kołowrotkiem | https://freesound.org/s/347840/ | fennelliott | CC0 1.0 | 12,7 s | WAV 44 kHz/16 bit, stereo (2,1 MB) | 3 | tag „spinning”. r 4,3/9 |
| zwijanie, rzeka | https://freesound.org/s/563595/ | caitlynbananas | CC0 1.0 | 60,0 s | MP3 48 kHz 192 kb/s, stereo (1,4 MB) | 2 | MP3, w tle rzeka. r 4,7/3 |
| zwijanie muchówki wolno | https://freesound.org/s/507078/ | paulprit | CC0 1.0 | 6,9 s | WAV 48 kHz/32 bit, stereo (2,5 MB) | 4 | Hardy Angel (muchówka z zapadką). Też 507077 (5,3 s). r 4,3/25 |
| zwijanie muchówki średnio | https://freesound.org/s/507072/ | paulprit | CC0 1.0 | 7,8 s | WAV 48 kHz/32 bit, stereo (2,9 MB) | 4 | też 507071 (5,1 s) |
| zwijanie muchówki szybko | https://freesound.org/s/507068/ | paulprit | CC0 1.0 | 2,3 s | WAV 48 kHz/32 bit, stereo (0,9 MB) | 4 | też 507069 (4,2 s), 507067 (5,6 s) |
| zwijanie muchówki wolno / średnio / szybko | https://freesound.org/s/507088/ | paulprit | CC0 1.0 | 15,7 s | WAV 48 kHz/32 bit, stereo (5,7 MB) | 4 | Einarrson Envictus; średnio 507086 (12,3 s), szybko 507081 (10,0 s) |
| zwijanie, Shimano Symetre (spinning) | https://freesound.org/s/249409/ | rsths13 | ⚠ CC BY 3.0 | 7,8 s | WAV 48 kHz/24 bit, stereo (2,2 MB) | 4 | prawdziwy, markowy kołowrotek spinningowy. r 3,8/4 |
| rzut błystką i zwijanie z łodzi | https://freesound.org/s/102828/ | juskiddink | ⚠ CC BY 4.0 | 124,8 s | WAV 44,1 kHz/16 bit, stereo (21,0 MB) | 4 | Finlandia, jezioro, błystka Mepps; cała sekwencja: rzut, plusk, zwijanie, woda. r 4,6/24 |
| zwijanie starego kołowrotka | https://freesound.org/s/706974/ | the_Carlos | ⚠ CC BY 4.0 | 11,5 s | WAV 44,1 kHz/24 bit, mono (1,5 MB) | 4 | r 5,0/13 |
| zwijanie, gruba żyłka | https://freesound.org/s/328060/ | GuntherDorksen | ⚠ CC BY 3.0 | 9,9 s | WAV 48 kHz/24 bit, stereo (2,7 MB) | 3 | mikrofon Rode przy kołowrotku, garaż. Ciężki kołowrotek (morski?). r 4,5/14 |
| kołowrotek w akcji | https://freesound.org/s/440956/ | l_q | ⚠ CC BY 3.0 | 5,2 s | WAV 44,1 kHz/32 bit, stereo (1,8 MB) | 3 | Tascam DR-100. r 4,3/4 |
| metalowy kołowrotek, różne tempa | https://freesound.org/s/706958/ | Viking_001 | ⚠ CC BY 4.0 | 22,7 s | WAV 48 kHz/24 bit, stereo (6,3 MB) | 3 | klikający metalowy mechanizm. r 5,0/4 |
| muchówka Orvis, zwijanie | https://freesound.org/s/641696/ | TheFlyFishingFilmmaker | ⚠ CC BY 4.0 | 31,3 s | WAV 44,1 kHz/16 bit, stereo (5,3 MB) | 4 | Orvis Battenkill. r 4,4/22 |
| spinning: rzut i zwijanie (1970) | https://freesound.org/s/249652/ | YleArkisto (Yle) | ⚠ CC BY 4.0 | 60,8 s | WAV 48 kHz/24 bit, stereo (17,6 MB) | 2 | archiwum fińskiego radia, taśma Nagra z 1970 r.: szum taśmy, zabytkowy kołowrotek |
| zwijanie (telefon) | https://freesound.org/s/843848/ | designerschoice | ⚠ CC BY 4.0 | 24,2 s | WAV 44,1 kHz/16 bit, stereo (4,1 MB) | 2 | nagrane telefonem |

### Szpula: żyłka schodzi przy rzucie, wolny bieg

| Dźwięk | Strona | Autor | Licencja | Dł. | Format | Jak. | Uwaga |
|---|---|---|---|---|---|---|---|
| rzut: szpula i plusk | https://freesound.org/s/725425/ | mwchristian95 | CC0 1.0 | 3,7 s | WAV 44,1 kHz/16 bit, stereo (0,6 MB) | 4 | **w grze** (`loop_line_out`); plener, staw |
| rzut i spławik | https://freesound.org/s/464697/ | BranndyBottle | CC0 1.0 | 1,2 s | WAV 44,1 kHz/16 bit, stereo (0,2 MB) | 3 | **w grze** (`sfx_cast_throw`, `sfx_bobber_hit`). r 4,5/15 |
| szum kołowrotka | https://freesound.org/s/95564/ | j1987 | CC0 1.0 | 18,3 s | WAV 44,1 kHz/16 bit, stereo (3,1 MB) | 4 | tagi „whirr, click, roll”; kandydat na schodzenie żyłki i wolny bieg (do odsłuchu). r 4,7/42 |
| „Fish On”, Ambassadeur 7000 | https://freesound.org/s/266876/ | Frk_Yde | CC0 1.0 | 12,1 s | MP3 48 kHz 96 kb/s, mono (0,15 MB) | 2 | multiplikator z grzechotką (nazwa pliku Amb7000); niski bitrate MP3 |
| rzut wędką nad rzeką | https://freesound.org/s/563594/ | caitlynbananas | CC0 1.0 | 60,0 s | MP3 48 kHz 192 kb/s, stereo (1,4 MB) | 2 | MP3, w tle rzeka |
| wyciąganie żyłki z muchówki | https://freesound.org/s/641702/ | TheFlyFishingFilmmaker | ⚠ CC BY 4.0 | 4,1 s | WAV 44,1 kHz/16 bit, stereo (0,7 MB) | 3 | żyłka ciągnięta ręką z kołowrotka Orvis |

### Hamulec (terkot przy odjeździe ryby)

| Dźwięk | Strona | Autor | Licencja | Dł. | Format | Jak. | Uwaga |
|---|---|---|---|---|---|---|---|
| zwijanie + hamulec spinningu | https://freesound.org/s/486167/ | Ruben_Uitenweerde | ⚠ CC BY 3.0 | 27,2 s | WAV 48 kHz/24 bit, mono (3,7 MB) | 4 | jedyny znaleziony prawdziwy hamulec puszczający przy szarpnięciu żyłki (opis: „the break giving resistance”); Zoom H6 XY. r 4,7/7 |
| hamulec muchówki, szybki odjazd | https://freesound.org/s/507099/ | paulprit | CC0 1.0 | 9,1 s | WAV 48 kHz/32 bit, stereo (3,3 MB) | 4 | **w grze** (`loop_reel_drag`); plener, słychać tło. Warianty: 507098 (8,4 s), 507096 (8,9 s), 507097 (4,0 s), 507095 (3,6 s). r 4,7/18 |
| hamulec muchówki wolno | https://freesound.org/s/507076/ | paulprit | CC0 1.0 | 6,5 s | WAV 48 kHz/32 bit, stereo (2,4 MB) | 4 | Hardy Angel; też 507075 (8,4 s, r 5,0/4). r 4,4/5 |
| hamulec muchówki średnio | https://freesound.org/s/507074/ | paulprit | CC0 1.0 | 5,5 s | WAV 48 kHz/32 bit, stereo (2,0 MB) | 4 | też 507073 (5,6 s). r 4,7/3 |
| hamulec muchówki szybko | https://freesound.org/s/507070/ | paulprit | CC0 1.0 | 4,7 s | WAV 48 kHz/32 bit, stereo (1,7 MB) | 4 | r 5,0/8 |
| hamulec muchówki wolno | https://freesound.org/s/507089/ | paulprit | CC0 1.0 | 7,4 s | WAV 48 kHz/32 bit, stereo (2,7 MB) | 4 | Einarrson Envictus; też 507085, 507084; średnio 507080, 507087; szybko 507083, 507082. r 5,0/3 |
| szarpnięcie ryby, muchówka | https://freesound.org/s/563556/ | paulprit | CC0 1.0 | 3,4 s | WAV 48 kHz/16 bit, stereo (0,7 MB) | 4 | **w grze** (`sfx_drag_burst`); prawdziwa ryba (steelhead). r 4,6/5 |
| zapadka kołowrotka, zrywy | https://freesound.org/s/482762/ | craigsmith | CC0 1.0 (deklarowana) | 6,8 s | WAV 48 kHz/24 bit, mono (3,7 MB) | 2 | **w grze** (`sfx_drag_ticks`). **Ryzyko pochodzenia:** kopia efektu z bibliotek studiów filmowych (lata 1930–1960, przeniesiona przez USC Cinema). Proponuję wymienić |

### Mechanizm: kabłąk, antyrewers, pokrętło hamulca

| Dźwięk | Strona | Autor | Licencja | Dł. | Format | Jak. | Uwaga |
|---|---|---|---|---|---|---|---|
| mechanizm kołowrotka 1 | https://freesound.org/s/789551/ | Omiranda14 | ⚠ CC BY 4.0 | 11,3 s | WAV 48 kHz/32 bit, stereo (4,1 MB) | 3 | paczka nagrań terenowych do gier wędkarskich (Hiszpania, prawdziwy wędkarz). Opis nie mówi, który mechanizm: do odsłuchu pod kątem kabłąka i antyrewersu |
| mechanizm kołowrotka 2 | https://freesound.org/s/789552/ | Omiranda14 | ⚠ CC BY 4.0 | 19,5 s | WAV 48 kHz/32 bit, stereo (7,1 MB) | 3 | „tylko oczyszczone” |
| mechanizm kołowrotka 3 | https://freesound.org/s/789553/ | Omiranda14 | ⚠ CC BY 4.0 | 9,8 s | WAV 48 kHz/32 bit, stereo (3,6 MB) | 3 | r 4,8/9 |

Osobnych nagrań kliknięć pokrętła hamulca, kabłąka ani przełącznika antyrewersu na licencji CC0 lub CC BY nie
znaleziono (Freesound, OpenGameArt, Pixabay). Takie nagrania są w płatnych bibliotekach (np. Artlist), których
licencje tu nie pasują.

### Świst wędki (zamach, rzut)

| Dźwięk | Strona | Autor | Licencja | Dł. | Format | Jak. | Uwaga |
|---|---|---|---|---|---|---|---|
| zamachy bambusową wędką | https://freesound.org/s/371313/ | Mrthenoronha | CC0 1.0 | 20,5 s | WAV 44,1 kHz/32 bit, stereo (6,9 MB) | 4 | wiele zamachów, czyli wiele wariantów z jednego pliku. r 4,8/16 |
| rzut wędką, świst | https://freesound.org/s/725426/ | mwchristian95 | CC0 1.0 | 1,5 s | WAV 44,1 kHz/16 bit, stereo (0,3 MB) | 4 | prawdziwa wędka; pobrany 12-08, nieużyty. r 4,6/10 |
| świst bambusowym kijem | https://freesound.org/s/60006/ | qubodup | CC0 1.0 | 0,4 s | – | 3 | **w grze** (`sfx_rod_swish`) |
| świst bambusem | https://freesound.org/s/60030/ | qubodup | CC0 1.0 | 0,4 s | FLAC 44,1 kHz/24 bit, stereo (74 KB) | 3 | Zoom H2; bardzo popularny (r 4,3/245) |
| świst bambusem | https://freesound.org/s/60011/ | qubodup | CC0 1.0 | 0,7 s | FLAC 44,1 kHz/24 bit, stereo (122 KB) | 3 | r 4,6/24 |
| świst kija | https://freesound.org/s/802462/ | Sadiquecat | CC0 1.0 | 0,6 s | WAV 192 kHz/24 bit, mono (0,3 MB) | 4 | Tascam FR-AV2 + Rode NT5; seria 802449–802470 (kilkanaście wariantów, też „airy” 802467) |
| rzut muchówką | https://freesound.org/s/529665/ | paulprit | CC0 1.0 | 2,1 s | WAV 48 kHz/16 bit, stereo (0,4 MB) | 3 | sznur muchowy zatrzymany przy kołowrotku. r 4,7/7 |
| wędka (Caña de pescar) | https://freesound.org/s/468861/ | ChristianAnd | CC0 1.0 | 1,5 s | WAV 44,1 kHz/16 bit, stereo (0,3 MB) | 1 | słabo oceniany (r 2,4/9) |
| rzuty muchówką | https://freesound.org/s/641698/ | TheFlyFishingFilmmaker | ⚠ CC BY 4.0 | 8,5 s | WAV 44,1 kHz/16 bit, stereo (1,4 MB) | 3 | krótkie rzuty; wolne: 641700 (15,8 s) |
| wędka na plaży | https://freesound.org/s/231962/ | INS_Ribera_Baixa | ⚠ CC BY 3.0 | 3,1 s | WAV 44,1 kHz/16 bit, stereo (0,5 MB) | 1 | słabo oceniany (r 1,3/16) |

### Plusk spławika, przynęty, zestawu

| Dźwięk | Strona | Autor | Licencja | Dł. | Format | Jak. | Uwaga |
|---|---|---|---|---|---|---|---|
| przynęta z ciężarkiem w wodę | https://freesound.org/s/849752/ | JoelMcDaniel | CC0 1.0 | 0,7 s | WAV 48 kHz/16 bit, stereo (128 KB) | 4 | autor nagrał to specjalnie: prawdziwa przynęta. Bez ocen |
| plusk przynęty (gra) | https://freesound.org/s/853279/ | el_boss | CC0 1.0 | 0,4 s | WAV 44,1 kHz/16 bit, stereo (66 KB) | 3 | **w grze** (`sfx_plop`); „uproszczony” plusk do gry. Dłuższy: 853278 (2,1 s). r 5,0/5 |
| kamień w wodę | https://freesound.org/s/404829/ | nilbul | CC0 1.0 | 0,9 s | WAV 44,1 kHz/16 bit, stereo (151 KB) | 4 | Sony PCM-M10, plener; na koszyk zanętowy. r 4,8/37 |
| kamienie w rzekę | https://freesound.org/s/178736/ | jc144940 | CC0 1.0 | 4,7 s | AIFF 44,1 kHz/16 bit, stereo (0,8 MB) | 3 | spokojna rzeka, rano; kilka plusków. r 4,1/11 |
| kamyki do stawu | https://freesound.org/s/682165/ | HenKonen | CC0 1.0 | 11,2 s | WAV 48 kHz/16 bit, stereo (2,3 MB) | 3 | drobne „blup”: spławik, lekka przynęta |
| plusk (element) | https://freesound.org/s/530359/ | danielpodlovics | CC0 1.0 | 0,3 s | WAV 44,1 kHz/16 bit, stereo (57 KB) | 3 | czysty element do warstw. r 5,0/24 |

### Żyłka (tarcie, przelotki) i dodatki

| Dźwięk | Strona | Autor | Licencja | Dł. | Format | Jak. | Uwaga |
|---|---|---|---|---|---|---|---|
| tarcie żyłki nylonowej | https://freesound.org/s/450849/ | kyles | CC0 1.0 | 1,4 s | WAV 48 kHz/24 bit, mono (208 KB) | 3 | napięta żyłka, tarcie; cichy, „works at low level”. FLAC tego samego: 637732. r 4,4/14 |
| haczyk (manipulacja) | https://freesound.org/s/789549/ | Omiranda14 | ⚠ CC BY 4.0 | 9,5 s | WAV 48 kHz/32 bit, stereo (3,5 MB) | 3 | też 789550 (20,2 s); opcjonalnie |
| dzwonek sygnalizatora | https://freesound.org/s/789548/ | Omiranda14 | ⚠ CC BY 4.0 | 18,7 s | WAV 48 kHz/32 bit, stereo | 3 | gra ma dziś dzwonek syntezowany; opcjonalnie |
| zaciąganie żyłki muchowej | https://freesound.org/s/641691/ | TheFlyFishingFilmmaker | ⚠ CC BY 4.0 | 7,9 s | WAV 44,1 kHz/16 bit, stereo (1,3 MB) | 2 | muchowe, mało przydatne w spinningu |

### Odrzucone lub tylko w ostateczności

| Nagranie | Licencja | Dlaczego |
|---|---|---|
| https://freesound.org/s/831928/ (1bob) „Fishing reel winding” | CC0 | nie kołowrotek: grzechotka klucza |
| https://freesound.org/s/464701/ (BranndyBottle) „reeling.wav” | CC0 | nie kołowrotek: nakręcane zabawki |
| https://freesound.org/s/853287/ (el_boss) „Casting Fishing Rod…” | CC0 | składanka innych plików CC0, nie oryginalne nagranie |
| https://freesound.org/s/866245/ (canberries4) „big_cast_or_snap” | CC0 | syntetyczny (FL Studio) |
| https://freesound.org/s/872594/ (heyheytheree) „Fishing cast” | CC BY | syntetyczny, wygenerowany kodem |
| https://freesound.org/s/460345/ (byjoshberry) piasta BMX | CC BY 4.0 | rower, tylko „brzmi jak kołowrotek” |
| https://freesound.org/s/482762/, /438839/, /480840/ (craigsmith) | CC0 (deklarowana) | kopie efektów z bibliotek studiów filmowych (USC Cinema): ryzyko praw. 482762 i 438839 są w grze, do wymiany |
| https://opengameart.org/node/87279 „Fisheefects”, reel.wav (Memoraphile @ You're Perfect Studio) | CC0 / CC BY 4.0 / OGA-BY 3.0 do wyboru | licencja dobra (CC0), ale efekty z game jamu, pochodzenie i jakość nieznane; tylko w ostateczności |
| ElevenLabs (elevenlabs.io/sound-effects) | wymaga przypisania, generowane AI | niejasne prawa do treści generowanej |
| Artlist, Motion Array, Storyblocks, AudioJungle, Unity Asset Store | płatne licencje | poza zakresem (zakaz zakupów, licencje płatne) |

### Inne źródła sprawdzone

- **Pixabay** (https://pixabay.com/sound-effects/search/fishing%20reel/): ok. 560 wyników, ale prawie wszystkie
  pasujące to kopie tych samych plików CC0 z Freesound (konto „freesound_community”). Jedyne nowe: „Fishing
  reel” AudioPapkin (0:41, https://pixabay.com/sound-effects/film-special-effects-fishing-reel-302355/) i
  „Fishing rod whoosh” (spinopel). Licencja Pixabay Content License
  (https://pixabay.com/service/license-summary/) pozwala na użycie komercyjne bez przypisania, ale nie jest
  CC0 i zakazuje rozpowszechniania pliku samodzielnie. Lepiej brać oryginały z Freesound.
- **Sonniss GDC Game Audio Bundle** (licencja: użytek komercyjny bez opłat i bez przypisania, zakaz
  odsprzedaży samych plików): w omówieniach paczek 2015–2026 nie znalazłem nagrań kołowrotka ani wędkowania.
  Spisy plików liczą setki pozycji i nie zostały przejrzane plik po pliku; paczki trzeba by pobrać, żeby to
  potwierdzić.
- **OpenGameArt**: poza „Fisheefects” brak nagrań kołowrotka.
- **BBC Sound Effects**: licencja RemArc tylko do użytku niekomercyjnego, odrzucone.

Źródła wyszukiwania: freesound.org (filtr licencji „Creative Commons 0” i „Attribution”; frazy: fishing reel,
spinning reel, reel drag, fishing drag, fishing line, reel bail, reel click, baitcaster, baitrunner, fishing
cast, fishing rod, rod swish, whoosh stick, lure, lure splash, bobber, plop water, pebble water, fly reel, reel
crank, nazwy marek Shimano/Daiwa/Penn/Abu Garcia/Okuma/Mitchell), opengameart.org, pixabay.com, omówienia
paczek Sonniss na bedroomproducersblog.com i rekkerd.org.

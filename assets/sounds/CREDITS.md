# Dźwięki z freesound.org

Nagrania są na licencji **CC0 1.0** („Creative Commons 0”, domena publiczna) albo **CC BY 3.0 / 4.0** (uznanie
autorstwa). CC0 pozwala na każde użycie, także komercyjne, bez opłat i bez podawania autora. CC BY też pozwala na użycie
komercyjne, ale wymaga podania autora, tytułu, źródła i licencji (sekcja „Wymagane przypisania” niżej; ten sam tekst
jedzie z grą w `unity/Assets/StreamingAssets/CREDITS_DZWIEKI.txt`). Licencje sprawdzono na stronach nagrań 2026-12-08
(pierwszy zestaw) i 2026-12-13 (zestaw kołowrotka). Autorom CC0 też dziękujemy.

## Wymagane przypisania (CC BY)

- „Fishing reel” by Ruben_Uitenweerde, https://freesound.org/s/486167/, licencja CC BY 3.0
  (https://creativecommons.org/licenses/by/3.0/). W grze: loop_reel_drag_mid, sfx_bail_open, sfx_bail_close. Zmiany:
  wycięte fragmenty, odszumione, filtrowane, znormalizowane, zapętlone.
- „FieldRecording_FishingReelMechanism_2” by Omiranda14, https://freesound.org/s/789552/, licencja CC BY 4.0
  (https://creativecommons.org/licenses/by/4.0/). W grze: sfx_drag_knob_1..6. Zmiany: wycięte pojedyncze kliknięcia,
  filtrowane, znormalizowane.
- „FieldRecording_FishingReelMechanism_3” by Omiranda14, https://freesound.org/s/789553/, licencja CC BY 4.0
  (https://creativecommons.org/licenses/by/4.0/). W grze: loop_reel_drag_slow, sfx_drag_ticks. Zmiany: wycięte
  fragmenty i pojedyncze kliknięcia, filtrowane, znormalizowane, zapętlone.

Pobrane na CC BY, ale nieużyte w grze (przypisanie niewymagane, podajemy dla porządku): „FishingReel.WAV” by rsths13
(https://freesound.org/s/249409/, CC BY 3.0), „Lake fishing.wav” by juskiddink (https://freesound.org/s/102828/,
CC BY 4.0), „FieldRecording_FishingReelMechanism_1” by Omiranda14 (https://freesound.org/s/789551/, CC BY 4.0).
Powody w `docs/audio/DZWIEKI_KOLOWROTKA_W_GRZE.md`.

Pobrano publiczne podglądy HQ (OGG Vorbis, pełna długość) z `cdn.freesound.org` za zgodą właściciela projektu.
Oryginały wymagają konta freesound, którego nie zakładano. Same pobrane nagrania nie są w repozytorium.
`tools/audio/build_sounds.py` tnie je, filtruje, normalizuje i zapisuje gotowe pliki gry w
`unity/Assets/Resources/Sounds/`: 95 plików OGG, ~13 MB (68 z pierwszego zestawu po usunięciu amb_pier, 27 nowych z zestawu
kołowrotka; sfx_drag_ticks przebudowany z nowego źródła). Skrypt uruchamia Python z Blendera w trybie `-b`. Plik
źródłowy w folderze pobrań nazywa się `<id>_<autor>.ogg`.

| id | nazwa na freesound | autor | licencja | pliki w grze | źródło |
|---|---|---|---|---|---|
| 509902 | Spinning reel.wav | tosha73 | CC0 1.0 | loop_reel_crank (korba, 1,37 obrotu/s; zapas, gdy brak loop_reel_crank_slow/fast) | https://freesound.org/s/509902/ |
| 507099 | Fly Fishing Reel Running_5.wav | paulprit | CC0 1.0 | loop_reel_drag (hamulec; zapas, gdy brak loop_reel_drag_slow/mid/fast) | https://freesound.org/s/507099/ |
| 563556 | Fly Reel Fish Pulling Saricione | paulprit | CC0 1.0 | sfx_drag_burst (pierwszy zryw) | https://freesound.org/s/563556/ |
| 725425 | Fishing Reel Cast W/ Splash | mwchristian95 | CC0 1.0 | loop_line_out (żyłka w przelotkach przy zwijaniu; w locie zapas, gdy brak loop_line_spool) | https://freesound.org/s/725425/ |
| 60006 | Swoosh Metal Rod Swing Sound made with Bamboo Stick | qubodup | CC0 1.0 | sfx_rod_swish (zapas, gdy brak sfx_rod_swish_1..5) | https://freesound.org/s/60006/ |
| 464697 | fishingreel_throw.wav | BranndyBottle | CC0 1.0 | sfx_cast_throw, sfx_bobber_hit | https://freesound.org/s/464697/ |
| 853279 | Fishing Lure Plop Water - Game SFX (2 or 2) | el_boss | CC0 1.0 | sfx_plop (przynęta, spławik, koszyk) | https://freesound.org/s/853279/ |
| 568819 | 200906 Water waves lapping, lake, gentle, close, PEC 9am.flac | TRP | CC0 1.0 | amb_shore (fale przy najbliższym brzegu) | https://freesound.org/s/568819/ |
| 614299 | Gentle waves on a lake | TheFlyFishingFilmmaker | CC0 1.0 | amb_lake (szum jeziora) | https://freesound.org/s/614299/ |
| 637945 | water lake waves light gentle lap at boats on beach.flac | kyles | CC0 1.0 | amb_hull (woda o burtę łodzi; od 2026-12-13 też woda pod pomostem) | https://freesound.org/s/637945/ |
| 745273 | Bird ambience. Coniferous forest dawn chorus. | SamsterBirdies | CC0 1.0 | amb_birds_dawn (chór o świcie) | https://freesound.org/s/745273/ |
| 613995 | Forest_Summer_Day_Quiet_Calm_Birds_Insects_Atmo_Nowind_Finland_June_Warm.wav | Villehardt | CC0 1.0 | amb_birds_day (ptaki i owady w dzień) | https://freesound.org/s/613995/ |
| 123911 | wind-thru-trees.AIF | alienistcog | CC0 1.0 | amb_wind_trees | https://freesound.org/s/123911/ |
| 844604 | Wind in the reed | Funkelfang | CC0 1.0 | amb_wind_reeds | https://freesound.org/s/844604/ |
| 233404 | Frösche_frogs_Moorende_20130531.wav | oliver1206 | CC0 1.0 | amb_frogs (chór żab) | https://freesound.org/s/233404/ |
| 532235 | Frog Croaking (UK Common Frog) | shaunhillyard | CC0 1.0 | sfx_frog_1..6 (pojedyncze żaby wzdłuż brzegu) | https://freesound.org/s/532235/ |
| 181362 | Crickets calling at night, UK | chris_dagorne | CC0 1.0 | amb_crickets | https://freesound.org/s/181362/ |
| 200273 | Rain light 2 (rural) | jmbphilmes | CC0 1.0 | amb_rain | https://freesound.org/s/200273/ |
| 678435 | Soft Rain in Forest Raindrops fall on leaves | Borgory | CC0 1.0 | amb_rain_leaves | https://freesound.org/s/678435/ |
| 347562 | Distant Thunder Clap_Gentle.wav | mikala_oidua | CC0 1.0 | sfx_thunder_1 | https://freesound.org/s/347562/ |
| 581125 | Distant Thunder 4 | Fission9 | CC0 1.0 | sfx_thunder_2 | https://freesound.org/s/581125/ |
| 486557 | thunder.rumble.ogg | xUMR | CC0 1.0 | sfx_thunder_3 | https://freesound.org/s/486557/ |
| 521587 | Hiking Boot Footsteps on Grass | Fission9 | CC0 1.0 | sfx_step_grass_1..6 | https://freesound.org/s/521587/ |
| 521588 | Hiking Boot Footsteps on Gravel | Fission9 | CC0 1.0 | sfx_step_gravel_1..4 (ścieżki, piasek, brzeg) | https://freesound.org/s/521588/ |
| 521589 | Hiking Boot Footsteps on Wooden Planks | Fission9 | CC0 1.0 | sfx_step_wood_1..6 (pomost, mostki) | https://freesound.org/s/521589/ |
| 521590 | Hiking Boot Footsteps on Stone | Fission9 | CC0 1.0 | sfx_step_stone_1..6 (skały) | https://freesound.org/s/521590/ |
| 588307 | rowing boat from inside.wav | Fenodyrie | CC0 1.0 | sfx_oar_1..8 (pióro wiosła, dulki) | https://freesound.org/s/588307/ |
| 507091 | Fish Jumping Splash 2.wav | paulprit | CC0 1.0 | sfx_fish_1..3, sfx_fish_jump | https://freesound.org/s/507091/ |
| 507092 | Fish Jumping Splash 1.wav | paulprit | CC0 1.0 | sfx_fish_4 | https://freesound.org/s/507092/ |
| 507093 | Fish Splashing Release 2.wav | paulprit | CC0 1.0 | sfx_fish_5, sfx_fish_6 | https://freesound.org/s/507093/ |
| 581580 | Fish Being Netted on River.wav | paulprit | CC0 1.0 | sfx_net (podbierak) | https://freesound.org/s/581580/ |
| 62487 | 1103campfire1.wav | moxobna | CC0 1.0 | amb_fire (ognisko) | https://freesound.org/s/62487/ |

Usunięte 2026-12-13 (ryzyko pochodzenia: według opisu autora to kopie efektów z bibliotek studiów filmowych z lat
1930–1960, przeniesione przez USC Cinema): 482762 „R18-19-Fishing Reel Spins.wav” (craigsmith, był sfx_drag_ticks,
teraz kliknięcia z 789553) i 438839 „G54-04-Pier Lap.wav” (craigsmith, był amb_pier, teraz pomost gra amb_hull).

## Zestaw kołowrotka (2026-12-13)

Pobrane z `cdn.freesound.org` (podglądy HQ, bez konta) do `X:\Gra\audio-sources\kolowrotek_2026-12-13\`, przycięte i
obrobione przez `tools/audio/build_sounds.py -- DIR OUT --only reel`. Opis każdego pliku (fragment, obróbka, użycie):
`docs/audio/DZWIEKI_KOLOWROTKA_W_GRZE.md`.

| id | nagranie (tytuł na freesound przy CC BY, przy CC0 opis z przeglądu źródeł) | autor | licencja | pliki w grze | źródło |
|---|---|---|---|---|---|
| 716634 | stary kołowrotek spinningowy, zwijanie wolno | AudioPapkin | CC0 1.0 | loop_reel_crank_slow (korba wolno, ~0,8 obrotu/s) | https://freesound.org/s/716634/ |
| 716635 | ten sam kołowrotek, zwijanie szybko | AudioPapkin | CC0 1.0 | loop_reel_crank_fast (korba szybko, ~2,4 obrotu/s) | https://freesound.org/s/716635/ |
| 789553 | „FieldRecording_FishingReelMechanism_3” | Omiranda14 | ⚠ CC BY 4.0 | loop_reel_drag_slow, sfx_drag_ticks | https://freesound.org/s/789553/ |
| 486167 | „Fishing reel” | Ruben_Uitenweerde | ⚠ CC BY 3.0 | loop_reel_drag_mid, sfx_bail_open, sfx_bail_close | https://freesound.org/s/486167/ |
| 507070 | hamulec muchówki Hardy Angel, szybko | paulprit | CC0 1.0 | loop_reel_drag_fast | https://freesound.org/s/507070/ |
| 789552 | „FieldRecording_FishingReelMechanism_2” | Omiranda14 | ⚠ CC BY 4.0 | sfx_drag_knob_1..6 | https://freesound.org/s/789552/ |
| 95564 | „Whirr of a fishing reel” | j1987 | CC0 1.0 | loop_line_spool (żyłka schodzi ze szpuli w locie) | https://freesound.org/s/95564/ |
| 371313 | zamachy bambusową wędką | Mrthenoronha | CC0 1.0 | sfx_rod_swish_1..5 (rzut, zacięcie) | https://freesound.org/s/371313/ |
| 849752 | przynęta z ciężarkiem uderza w wodę | JoelMcDaniel | CC0 1.0 | sfx_lure_splash (przynęta spinningowa) | https://freesound.org/s/849752/ |
| 404829 | średni kamień wrzucony do wody | nilbul | CC0 1.0 | sfx_feeder_splash (koszyk zanętowy) | https://freesound.org/s/404829/ |
| 682165 | kamyki wrzucane do stawu | HenKonen | CC0 1.0 | sfx_float_plop_1..5 (spławik) | https://freesound.org/s/682165/ |
| 450849 | tarcie napiętej żyłki nylonowej | kyles | CC0 1.0 | sfx_line_creak (napięta żyłka w holu) | https://freesound.org/s/450849/ |

Pobrane w tym zestawie, ale nieużyte: 408252 (170129, CC0), 507074, 507076, 507089 (paulprit, CC0), 249409 (rsths13,
CC BY 3.0), 102828 (juskiddink, CC BY 4.0), 789551 (Omiranda14, CC BY 4.0). Powody w opisie zestawu.

## Wcześniej pobrane, nieużyte

Pobrane, ale nieużyte: 118973 „FishingRod Winding.aif” (esperri), 725426 „Fishing Rod Cast - Swoosh”
(mwchristian95), 480840 „R23-38-Oar Splash.wav” (craigsmith). Wszystkie trzy są na CC0 1.0.

Syntezowane w kodzie (`Core/Audio/Synth.cs`): zerwanie żyłki, klik kabłąka (tylko zapas, gdy brak sfx_bail_*), monety, dzwonek sygnalizatora, kliknięcia
interfejsu, kopanie, siatka na owady, rozpalanie ognia, bąbelki zupy, gwar i młotek we wsi.

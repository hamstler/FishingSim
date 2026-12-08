# Dźwięki z freesound.org

Wszystkie nagrania są na licencji **CC0 1.0** („Creative Commons 0”, domena publiczna). Wolno ich używać w każdym
celu, także komercyjnym, bez opłat i bez obowiązku podawania autora. Licencję każdego nagrania sprawdzono na jego
stronie 2026-12-08. Mimo braku obowiązku dziękujemy autorom.

Pobrano publiczne podglądy HQ (OGG Vorbis, pełna długość) z `cdn.freesound.org` za zgodą właściciela projektu.
Oryginały wymagają konta freesound, którego nie zakładano. Same pobrane nagrania nie są w repozytorium.
`tools/audio/build_sounds.py` tnie je, filtruje, normalizuje i zapisuje gotowe pliki gry w
`unity/Assets/Resources/Sounds/`: 69 plików OGG, ~13 MB. Skrypt uruchamia Python z Blendera w trybie `-b`. Plik
źródłowy w folderze pobrań nazywa się `<id>_<autor>.ogg`.

| id | nazwa na freesound | autor | licencja | pliki w grze | źródło |
|---|---|---|---|---|---|
| 509902 | Spinning reel.wav | tosha73 | CC0 1.0 | loop_reel_crank (korba, 1,37 obrotu/s) | https://freesound.org/s/509902/ |
| 507099 | Fly Fishing Reel Running_5.wav | paulprit | CC0 1.0 | loop_reel_drag (hamulec przy szybkim odjeździe) | https://freesound.org/s/507099/ |
| 563556 | Fly Reel Fish Pulling Saricione | paulprit | CC0 1.0 | sfx_drag_burst (pierwszy zryw) | https://freesound.org/s/563556/ |
| 482762 | R18-19-Fishing Reel Spins.wav | craigsmith | CC0 1.0 | sfx_drag_ticks (pojedyncze kliknięcia zapadki) | https://freesound.org/s/482762/ |
| 725425 | Fishing Reel Cast W/ Splash | mwchristian95 | CC0 1.0 | loop_line_out (żyłka ze szpuli, w przelotkach) | https://freesound.org/s/725425/ |
| 60006 | Swoosh Metal Rod Swing Sound made with Bamboo Stick | qubodup | CC0 1.0 | sfx_rod_swish (rzut, zacięcie) | https://freesound.org/s/60006/ |
| 464697 | fishingreel_throw.wav | BranndyBottle | CC0 1.0 | sfx_cast_throw, sfx_bobber_hit | https://freesound.org/s/464697/ |
| 853279 | Fishing Lure Plop Water - Game SFX (2 or 2) | el_boss | CC0 1.0 | sfx_plop (przynęta, spławik, koszyk) | https://freesound.org/s/853279/ |
| 568819 | 200906 Water waves lapping, lake, gentle, close, PEC 9am.flac | TRP | CC0 1.0 | amb_shore (fale przy najbliższym brzegu) | https://freesound.org/s/568819/ |
| 614299 | Gentle waves on a lake | TheFlyFishingFilmmaker | CC0 1.0 | amb_lake (szum jeziora) | https://freesound.org/s/614299/ |
| 438839 | G54-04-Pier Lap.wav | craigsmith | CC0 1.0 | amb_pier (woda pod pomostem) | https://freesound.org/s/438839/ |
| 637945 | water lake waves light gentle lap at boats on beach.flac | kyles | CC0 1.0 | amb_hull (woda o burtę łodzi) | https://freesound.org/s/637945/ |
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

Pobrane, ale nieużyte: 118973 „FishingRod Winding.aif” (esperri), 725426 „Fishing Rod Cast - Swoosh”
(mwchristian95), 480840 „R23-38-Oar Splash.wav” (craigsmith). Wszystkie trzy są na CC0 1.0.

Syntezowane w kodzie (`Core/Audio/Synth.cs`): klik kabłąka, zerwanie żyłki, monety, dzwonek sygnalizatora, kliknięcia
interfejsu, kopanie, siatka na owady, rozpalanie ognia, bąbelki zupy, gwar i młotek we wsi.

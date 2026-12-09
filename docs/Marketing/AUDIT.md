# Marketing Video Factory — audit of what the game really shows (2026-12-09)

Basis: the Unity game in `unity/` (branch graphics-overhaul at 8091dae, HDRP 17.6, Unity 6000.6.4f1). Every video in
`tools/marketing/campaign.py` uses only what is listed as **works** here. Footage is recorded from the built game by
`FishingSim.Game.Marketing.VideoDirector` (FISHSIM_MARKETING), which drives the same entry points as the smoke test.

## Works (used in the campaign)

| Feature | Where in code | Used in |
|---|---|---|
| Real cast (power, swing, bail opens, flight on the line's physics, landing splash) | `Fishing.SmokeThrow` → `Cast()` | A02, D04 |
| Spool level follows the line still on it (`SetSpoolFill`, capacity by reel size and line diameter) | `Fishing.SpoolLeft`, `SpoolCapacity` | A01 (pilot), F05 |
| Rotor, bail and crank on the Meshy reel models turn with reeling | `ReelMount`, `GripArms` | A01, E02 |
| Fight model: fish position/heading/stamina, drag gives line, tension, rod bend from the load | `FightModel`, `RodBendModel` | A03, A04, D01 (pilot), D03 |
| Bite model and float bite styles (pluck, lift, dive) | `Fishing` bite clock, `BiteModel` | C05 |
| Landed fish held to the camera, wet → dry with time out of water | `Fishing.SmokeLand`, `FishSwim.Wetness` | C03, C04, F04 |
| Underwater view, fish agents (shoals, cover, bottom avoidance) | `Swimmers`, water shader | A05, C01, F02 |
| Day cycle, golden hour, blue hour, night, moon, village lights | `DayCycle`, `HdLook` | B01 (pilot), B05, E03, E04 |
| Weather: clear, cloudy, rain with rings, lightning and thunder | `DayCycle.SetWeatherNow`, `Sound.OnLightning` | B03, E01 |
| Dawn mist | `DayCycle` fog | B02 |
| Rowing boat (stroke by stroke, rides the waves) | `Boat.SmokeRow`, `Waves.HeightAt` | D05, E05 |
| Ten fisheries | `Lake.LocationPaths` | B04 |
| Graphics presets Very Low … Photorealistic | `Settings.Quality` | F03 |
| Game sound (rain, birds, frogs, reel, drag clicks, oars) | `Sound` | all (no music) |

## Missing or partial → substitution (stated in the video's note and description)

| Wished in the brief | State | Substitute |
|---|---|---|
| Spool filled from empty to full with new line | no respooling animation | spool level falling with the cast and rising while reeling (A01) |
| Model versions / construction details of rods and reels | the procedural factory models are on other branches, not in the game | real before/after screenshots of the HDRP overhaul (F01, F02, F04) and the graphics presets (F03) |
| External shots of the angler | the first-person body has no head; the angler is not drawn from outside | first-person shots and free cameras round the tackle, the float, the fish or the boat; landscape takes hide the rod (`hideAngler`) |
| Guaranteed fish jump | jumps are random in the fight (`Jumps.ThrowChance`) | surface thrashing in slow motion; QA notes whether a leap happened (C02) |
| Natural bite in a fixed time | bite timer is random | the director shortens the timer (`SmokeBiteNow`); if no bite shows by mid-take the planned fish is hooked — said in the description (C05) |
| Steam wishlist CTA | no Steam page | other CTAs only |

## Disclosed scripting

- Fish in fight takes are hooked by the recording script (`SmokeHook`) and line breaks are disabled while filming
  (`FightModel.Unbreakable`); the fight itself is the unmodified model. This is written in each affected description.
- Timelapses speed up the game clock (`DayCycle.Hour` per frame), slow motion slows `Time.timeScale` and renders every
  frame (`Time.captureFramerate`): no interpolation.
- Every segment carries an on-screen label: IN-GAME · GAMEPLAY, IN-GAME · GAMEPLAY · FREE CAMERA, IN-GAME · CINEMATIC CAMERA,
  IN-GAME · SLOW MOTION, IN-GAME · TIMELAPSE or DEV SCREENSHOT.

## Tools chosen (and why not the brief's list)

- Unity Recorder, Cinemachine and Timeline are not in the project (packages: HDRP, glTFast, Newtonsoft). The game
  builds its world at run time from StreamingAssets, so recording happens in the built player, where the Recorder does
  not run. Instead: a run-time director (camera styles, springs, collision pull-in, DOF focus) and an offline frame
  capture (`Time.captureFramerate`, AsyncGPUReadback, raw frames piped to FFmpeg, `AudioRenderer` for sound). The
  event schedule is a JSON timeline per video (`Marketing/Campaign_01/Timelines`).
- FFmpeg (BtbN build n9.1, win64 GPL, SHA-256 checked against the release's checksums) for encoding, editing, captions
  (libass), loudness (EBU R128) and QA; installed to X:/Gra/tools/ffmpeg with the owner's consent on 2026-12-09.
- Blender was not needed.

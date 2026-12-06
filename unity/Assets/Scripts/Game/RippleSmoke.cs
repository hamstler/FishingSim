using System;
using System.Collections;
using UnityEngine;

namespace FishingSim.Game
{
    /// <summary>
    /// FISHSIM_SMOKE_RIPPLES=1: the water's motion close up. A real cast of the float (its landing rings), a bite (the
    /// float's dips), a fish's splash, a hooked fish near the surface, the rowboat rowed away (bow wave, wake, oars);
    /// every shot twice, with the dynamic ripples drawn (ripples_*_on) and hidden (ripples_*_off). Then the wind waves
    /// close up in a calm and in a strong wind, and the cost: frame times of the lake view with and without the
    /// ripples' simulation (vsync off). Prints the wave spectrum of the map.
    /// </summary>
    public static class RippleSmoke
    {
        public static bool Enabled => Environment.GetEnvironmentVariable("FISHSIM_SMOKE_RIPPLES") == "1";

        private static void Save(Texture2D shot, string name)
        {
            string? dir = Environment.GetEnvironmentVariable("FISHSIM_SMOKE_DIR");
            if (string.IsNullOrEmpty(dir))
                return;
            System.IO.Directory.CreateDirectory(dir);
            System.IO.File.WriteAllBytes(System.IO.Path.Combine(dir, name + ".png"), shot.EncodeToPNG());
            Debug.Log($"SMOKE PNG {name}");
        }

        /// <summary>Both shots of this moment from `eye` towards `at`: with the ripples and without.</summary>
        private static IEnumerator Pair(Player player, string name, Vector3 eye, Vector3 at)
        {
            var cam = player.Camera.transform;
            // the player puts the camera back in its LateUpdate: hold it still for the shots (the rod hangs on the
            // camera: hidden for the close-ups)
            player.enabled = false;
            _rod?.ShowRod(false);
            var st = WaterRipples.Stats();
            Debug.Log($"SMOKE ripples {name}: max height {st.Height * 1000f:0.0} mm, max slope {st.Slope:0.000}, square at {st.Origin}");
            foreach (bool hidden in new[] { false, true })
            {
                WaterRipples.HiddenForShot = hidden;
                cam.SetPositionAndRotation(eye, Quaternion.LookRotation(at - eye));
                yield return null;
                yield return new WaitForEndOfFrame();
                var shot = ScreenCapture.CaptureScreenshotAsTexture();
                Save(shot, name + (hidden ? "_off" : "_on"));
                UnityEngine.Object.Destroy(shot);
            }
            WaterRipples.HiddenForShot = false;
            player.enabled = true;
            _rod?.ShowRod(_rodShown);
        }

        private static Fishing? _rod;
        private static bool _rodShown = true;

        private static System.Action? _each;

        private static IEnumerator Wait(float seconds)
        {
            float t = 0f;
            while (t < seconds)
            {
                t += Time.deltaTime;
                _each?.Invoke();
                yield return null;
            }
        }

        private static Vector3 Beside(Vector3 target, Vector3 from, float back, float up)
        {
            var d = target - from;
            d.y = 0f;
            d = d.sqrMagnitude > 1e-4f ? d.normalized : Vector3.forward;
            return new Vector3(target.x, 0f, target.z) - d * back + Vector3.up * up;
        }

        public static IEnumerator Run(Fishing rod, Player player, DayCycle day, Boat boat)
        {
            bool ok = true;
            _rod = rod;
            Settings.Quality = int.TryParse(Environment.GetEnvironmentVariable("FISHSIM_SMOKE_QUALITY"), out int q) ? Mathf.Clamp(q, 0, 4) : 3;
            Settings.Apply(player.Camera);
            day.SetWeatherNow(Core.Weather.Clear);
            day.Hour = 11f;
            day.Apply();
            GameRoot.HideHud = true;
            // a light air: rings show on calm water (FISHSIM_SMOKE_WIND overrides)
            float airs = float.TryParse(Environment.GetEnvironmentVariable("FISHSIM_SMOKE_WIND"), System.Globalization.NumberStyles.Float, System.Globalization.CultureInfo.InvariantCulture, out float wv) ? wv : 0.08f;
            void Calm()
            {
                Waves.Wind = airs;
                day.Water?.SetFloat("_Wind", airs);
            }
            Calm();
            _each = Calm;
            if (GameObject.Find("Village") is { } village)
                village.SetActive(false);
            if (GameObject.Find("People") is { } people)
                people.SetActive(false);
            Debug.Log($"SMOKE waves: wind {Waves.Wind:0.00} ({Waves.WindSpeed:0.0} m/s), open fetch {Waves.OpenFetch:0} m, peak {Waves.PeakLength:0.00} m, Hs {Waves.SignificantHeight * 100f:0.0} cm, ripples {WaterRipples.ResolutionFor(Settings.Quality)} px");
            // the CPU and the shader agree: the float's height samples (logged; the shader side is checked by eye)
            for (int i = 0; i < 3; i++)
            {
                float x = -3f + i * 3f, z = -12f - i * 4f;
                var site = Waves.SiteAt(x, z);
                Debug.Log($"SMOKE wave site ({x:0},{z:0}): depth {site.x:0.00} m, fetch {site.y:0} m, height {Waves.HeightAt(x, z) * 100f:0.0} cm");
            }

            // 1. a real cast of the float from the pier's end: the landing's rings
            player.Place(new Vector3(0f, WorldView.PierDeck, 4.5f), 180f);
            player.Look(180f, 6f);
            rod.ShowRod(true);
            yield return Wait(0.5f);
            rod.SmokeCharge = true;
            yield return Wait(0.6f);
            rod.SmokeCharge = false;
            float waited = 0f;
            while (rod.State is RodState.Idle or RodState.Charging or RodState.Flying && waited < 10f)
            {
                waited += Time.deltaTime;
                yield return null;
            }
            if (rod.State != RodState.Waiting)
            {
                Debug.Log($"SMOKE ripples: the cast ended in {rod.State}, placing the float instead");
                rod.Reset();
                rod.SmokeCast(player.transform.position + player.transform.forward * 11f);
                WaterRipples.Splash(rod.SmokeEndTackleAt, 0.14f, 0.006f);
            }
            var fl = rod.SmokeEndTackleAt;
            var eye = player.Camera.transform.position;
            Debug.Log($"SMOKE ripples: float at {fl}, {Vector3.Distance(eye, fl):0.0} m out");
            var closeEye = Beside(fl, eye, 3.2f, 0.8f);
            yield return Wait(0.45f);
            yield return Pair(player, "ripples_1_cast", closeEye, new Vector3(fl.x, 0f, fl.z));
            yield return Wait(1.2f);
            yield return Pair(player, "ripples_2_cast_late", closeEye, new Vector3(fl.x, 0f, fl.z));

            // 2. a bite: the float dips and bobs
            rod.SmokeBiteNow();
            waited = 0f;
            while (rod.State is not (RodState.Nibble or RodState.Bite) && waited < 30f)
            {
                if (rod.State == RodState.Waiting)
                    rod.SmokeBiteNow();
                waited += Time.deltaTime;
                yield return null;
            }
            yield return Wait(0.5f);
            fl = rod.SmokeEndTackleAt;
            yield return Pair(player, "ripples_3_bite", closeEye, new Vector3(fl.x, 0f, fl.z));
            Debug.Log($"SMOKE ripples: bite state {rod.State}");

            // 3. a hooked fish fought to the pier: its swirls near the surface
            if (rod.State is RodState.Nibble or RodState.Bite)
            {
                while (rod.State != RodState.Bite && waited < 40f)
                {
                    waited += Time.deltaTime;
                    yield return null;
                }
                rod.SmokeStrike();
                rod.SmokeReel = true;
                float t = 0f;
                while (rod.State == RodState.Fight && t < 8f)
                {
                    t += Time.deltaTime;
                    yield return null;
                }
                if (rod.State == RodState.Fight && GameObject.Find("HookedFish") is { } fish)
                {
                    var fp = fish.transform.position;
                    yield return Pair(player, "ripples_4_fight", Beside(fp, eye, 4f, 0.9f), new Vector3(fp.x, 0f, fp.z));
                }
                Debug.Log($"SMOKE ripples: fight {t:0.0} s, {rod.State}, distance {rod.Fight?.Distance ?? -1f:0.0} m");
                rod.SmokeReel = false;
            }
            rod.Reset();
            yield return Wait(0.3f);

            // 4. a fish's splash (a rise / a leap falling back) 9 m off the pier
            var splashAt = new Vector3(1.5f, 0f, -7f);
            var se = new Vector3(-2.5f, 1.0f, -3.2f);
            yield return Pair(player, "ripples_5_fish_before", se, splashAt);
            WaterRipples.Splash(splashAt, 0.3f, 0.035f);
            yield return Wait(0.6f);
            yield return Pair(player, "ripples_6_fish_splash", se, splashAt);
            yield return Wait(1.4f);
            yield return Pair(player, "ripples_7_fish_late", se, splashAt);

            // 5. the rowboat rowed off the mooring for 6 s, seen from behind and above
            rod.ShowRod(false);
            _rodShown = false;
            boat.ResetToMooring();
            boat.Board();
            player.Riding = boat;
            Boat.SmokeRow = 1f;
            Boat.SmokeTurn = 0f;
            yield return Wait(10f);
            var bp = boat.transform.position;
            var fwd = boat.transform.forward;
            fwd.y = 0f;
            fwd.Normalize();
            Debug.Log($"SMOKE ripples: boat at {bp}, speed {boat.Speed:0.00} m/s");
            var side = Vector3.Cross(Vector3.up, fwd);
            yield return Pair(player, "ripples_8_boat", new Vector3(bp.x, 0f, bp.z) + fwd * 1f + side * 5f + Vector3.up * 2.6f, new Vector3(bp.x, 0f, bp.z) - fwd * 3f);
            yield return Pair(player, "ripples_9_oars", new Vector3(bp.x, 0f, bp.z) + fwd * 2.5f + side * 4f + Vector3.up * 0.9f, new Vector3(bp.x, 0f, bp.z) + side * 1.4f);
            Boat.SmokeRow = 0f;
            Boat.SmokeTurn = 0f;
            player.Riding = null;
            boat.ResetToMooring();
            player.Place(new Vector3(0f, WorldView.PierDeck, 4.5f), 180f);

            _each = null;
            // 6. the wind waves close up: calm, the usual breeze, a strong wind (the spectrum follows the wind)
            foreach (var (name, wind) in new[] { ("calm", 0.05f), ("breeze", 0.3f), ("strong", 0.95f) })
            {
                for (float t = 0f; t < 1.5f; t += Time.deltaTime)
                {
                    Waves.Wind = wind;
                    day.Water?.SetFloat("_Wind", wind);
                    yield return null;
                }
                var pe = new Vector3(0f, WorldView.PierDeck + 1.7f, -3.8f);
                var cam = player.Camera.transform;
                player.enabled = false;
                cam.SetPositionAndRotation(pe, Quaternion.LookRotation(new Vector3(0f, 0f, -16f) - pe));
                yield return null;
                cam.SetPositionAndRotation(pe, Quaternion.LookRotation(new Vector3(0f, 0f, -16f) - pe));
                yield return new WaitForEndOfFrame();
                player.enabled = true;
                var shot = ScreenCapture.CaptureScreenshotAsTexture();
                Save(shot, "waves_" + name);
                UnityEngine.Object.Destroy(shot);
                Debug.Log($"SMOKE waves {name}: {Waves.WindSpeed:0.0} m/s, peak {Waves.PeakLength:0.00} m, Hs {Waves.SignificantHeight * 100f:0.0} cm, crest {Waves.Amplitude * 100f:0.0} cm");
            }

            day.Apply();

            // 7. the cost: the lake view from the pier, frame times with and without the simulation (vsync off)
            int keepVsync = QualitySettings.vSyncCount, keepRate = Application.targetFrameRate;
            QualitySettings.vSyncCount = 0;
            Application.targetFrameRate = -1;
            player.Place(new Vector3(0f, WorldView.PierDeck, -2f), 180f);
            player.Look(180f, 1f);
            Screen.SetResolution(1920, 1080, FullScreenMode.Windowed);
            yield return Wait(1f);
            Renderer? water = null;
            foreach (var r in UnityEngine.Object.FindObjectsByType<MeshRenderer>(FindObjectsSortMode.None))
                if (r.sharedMaterial != null && r.sharedMaterial.shader.name == "FS/Water")
                    water = r;
            for (int round = 0; round < 3; round++)
                foreach (int mode in new[] { 0, 1, 2 })
                {
                    // 0 everything, 1 no ripple simulation, 2 no water at all (what the whole lake costs)
                    bool off = mode >= 1;
                    WaterRipples.Disabled = off;
                    if (water != null)
                        water.enabled = mode < 2;
                    yield return Wait(1f);
                    var cpu = new System.Collections.Generic.List<float>();
                    double gpu = 0;
                    int gpuN = 0;
                    var timings = new FrameTiming[1];
                    for (int f = 0; f < 240; f++)
                    {
                        // a splash every half second keeps the simulation busy
                        if (!off && f % 30 == 0)
                            WaterRipples.Splash(new Vector3(UnityEngine.Random.Range(-4f, 4f), 0f, UnityEngine.Random.Range(-14f, -6f)), 0.2f, 0.02f);
                        // the window is capped at the screen's refresh: draw the view 4 more times a frame, so the frame time
                        // is the GPU's (5 views) and the water's share shows
                        for (int extra = 0; extra < 4; extra++)
                            player.Camera.Render();
                        yield return null;
                        cpu.Add(Time.unscaledDeltaTime * 1000f / 5f);
                        FrameTimingManager.CaptureFrameTimings();
                        if (FrameTimingManager.GetLatestTimings(1, timings) > 0 && timings[0].gpuFrameTime > 0)
                        {
                            gpu += timings[0].gpuFrameTime;
                            gpuN++;
                        }
                    }
                    cpu.Sort();
                    float mean = 0f;
                    foreach (float c in cpu)
                        mean += c;
                    mean /= cpu.Count;
                    Debug.Log($"SMOKE ripples cost round {round} {(mode == 0 ? "ripples on " : mode == 1 ? "ripples off" : "no water   ")} {Screen.width}x{Screen.height}: one view {mean:0.00} ms mean, {cpu[cpu.Count / 2]:0.00} median, gpu {(gpuN > 0 ? (gpu / gpuN).ToString("0.00") : "n/a")} ms");
                }
            WaterRipples.Disabled = false;
            if (water != null)
                water.enabled = true;
            QualitySettings.vSyncCount = keepVsync;
            Application.targetFrameRate = keepRate;
            GameRoot.HideHud = false;
            Debug.Log(ok ? "SMOKE OK (ripples)" : "SMOKE FAIL (ripples)");
        }
    }
}

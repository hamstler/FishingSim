using System;
using System.Collections;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.HighDefinition;

namespace FishingSim.Game
{
    /// <summary>
    /// FISHSIM_SMOKE_ONLY=waterfix (also in the full run): the water fixes of 0.22.3 (the user: the waves inside the
    /// rowboat; the lake's mirror with holes and steps, broken under the rod).
    /// <list type="bullet">
    /// <item>The hull check: a test camera over the moored boat in a strong wind renders the scene with and without the
    /// water layer (fixed exposure, no temporal effects); at points on the water's surface inside the hull the two must
    /// agree (no water drawn there), beside the hull they must differ (the water is drawn). The same with
    /// WaterExcluder.Disabled is logged as the old state. SMOKE hull ... lines, a failure fails the run.</item>
    /// <item>Before / after shots from the same places (WaterLook.Legacy: the old mirror and HDRP's SSR on the water):
    /// the boat from the side and from above in waves, the lake with the far hills in its mirror from the pier, the
    /// first-person rod over the water; noon and dusk: waterfix_*_before / _after.</item>
    /// <item>The cost: GPU frame time at the pier per Reflections level, old and new, and a timestamp per level for the
    /// video memory sampled from outside (SMOKE waterfix vram ... lines).</item>
    /// </list>
    /// </summary>
    public sealed partial class Smoke
    {
        private bool _waterFixOk = true;
        private const int TestLayer = 28;
        private static readonly float[] Across = { 0f, 0.25f, 0.5f, 0.7f };

        private IEnumerator WaterFix()
        {
            WatchdogSeconds = Mathf.Max(WatchdogSeconds, Time.realtimeSinceStartup + 900f);
            var cam = Player.Camera;
            int oldQuality = Settings.Quality, oldReflections = Settings.Reflections, oldFps = Settings.Fps;
            bool oldVSync = Settings.VSync;
            if (Settings.Quality < 3)
                Settings.Quality = 3;
            Settings.Apply(cam);
            Day.SetWeatherNow(Core.Weather.Clear);
            Day.Hour = 12f;
            Day.Apply();
            GameRoot.HideHud = true;
            Debug.Log($"SMOKE waterfix: hulls {WaterExcluder.Count}, {FindFirstObjectByType<WaterLook>()?.ProbeState()}");
            var boat = FindFirstObjectByType<Boat>();
            if (boat == null || WaterExcluder.Count == 0)
            {
                Debug.Log($"SMOKE FAIL hull: {(boat == null ? "no boat" : "the boat's hull is not registered (WaterExcluder)")}");
                _waterFixOk = false;
            }
            else
                yield return HullCheck(boat);
            yield return WaterFixShots(boat);
            yield return WaterFixCost();
            WaterLook.Legacy = false;
            WaterExcluder.Disabled = false;
            Settings.Quality = oldQuality;
            Settings.Reflections = oldReflections;
            Settings.VSync = oldVSync;
            Settings.Fps = oldFps;
            Settings.Apply(cam);
            Day.SetWeatherNow(Core.Weather.Clear);
            Day.Hour = 12f;
            Day.Apply();
            GameRoot.HideHud = false;
            Rod.ShowRod(true);
            Player.enabled = true;
            Player.Place(Player.World.Lake.StartPoint, 180f);
            Debug.Log(_waterFixOk ? "SMOKE waterfix ok" : "SMOKE FAIL waterfix");
            _partFailed |= !_waterFixOk;
        }

        private void HoldWind(float wind)
        {
            Waves.Wind = wind;
            Day.Water?.SetFloat("_Wind", wind);
        }

        private void SetLegacy(bool legacy)
        {
            WaterLook.Legacy = legacy;
            WaterExcluder.Disabled = legacy;
            Settings.Apply(Player.Camera);
        }

        // ------------------------------------------------------------------ the hull check

        private IEnumerator HullCheck(Boat boat)
        {
            var hull = boat.transform.Find("Hull");
            if (hull == null || !WaterExcluder.Extent(hull, out float zMin, out float length, out float yMin, out float height))
            {
                Debug.Log("SMOKE FAIL hull: no hull frame");
                _waterFixOk = false;
                yield break;
            }
            boat.ResetToMooring();
            Rod.ShowRod(false);
            // a fixed exposure for both renders (one camera's automatic exposure moves between them)
            var volGo = new GameObject("HullCheckExposure") { layer = TestLayer };
            var vol = volGo.AddComponent<Volume>();
            vol.isGlobal = true;
            vol.priority = 200f;
            var profile = ScriptableObject.CreateInstance<VolumeProfile>();
            var exposure = profile.Add<Exposure>(true);
            exposure.mode.Override(ExposureMode.Fixed);
            float ev = 12f;
            exposure.fixedExposure.Override(ev);
            profile.Add<Bloom>(true).intensity.Override(0f);
            vol.sharedProfile = profile;
            var rt = new RenderTexture(960, 720, 24, RenderTextureFormat.ARGB32, RenderTextureReadWrite.Linear) { name = "HullCheck" };
            var go = new GameObject("HullCheckCamera");
            var test = go.AddComponent<Camera>();
            test.targetTexture = rt;
            test.fieldOfView = 60f;
            test.nearClipPlane = 0.05f;
            test.farClipPlane = 2000f;
            test.enabled = false;
            var hd = HdLook.Camera(test);
            hd.antialiasing = HDAdditionalCameraData.AntialiasingMode.None;
            hd.volumeLayerMask = ~(1 << HdLook.StudioLayer);
            // nothing temporal or noisy: the two renders must match wherever the water is not drawn
            var overrides = hd.renderingPathCustomFrameSettingsOverrideMask;
            foreach (var f in new[] { FrameSettingsField.SSAO, FrameSettingsField.SSR, FrameSettingsField.TransparentSSR,
                         FrameSettingsField.SSGI, FrameSettingsField.ContactShadows, FrameSettingsField.Volumetrics,
                         FrameSettingsField.VolumetricClouds, FrameSettingsField.MotionVectors })
            {
                overrides.mask[(uint)f] = true;
                hd.renderingPathCustomFrameSettings.SetEnabled(f, false);
            }
            hd.renderingPathCustomFrameSettingsOverrideMask = overrides;
            hd.customRenderingSettings = true;
            var a = new Texture2D(rt.width, rt.height, TextureFormat.RGBA32, false, true);
            var b = new Texture2D(rt.width, rt.height, TextureFormat.RGBA32, false, true);
            int all = ~0, noWater = ~(1 << WaterLook.WaterLayer);

            // probe points over the hull's middle 80 %: across at 0-0.7 of the half-width at the water's height (inside: the
            // gaps between the floorboards and beside them), and 0.3 m beyond it (outside); on the surface as the waves
            // put it there now
            bool Probe(bool inside, int i, int n, int side, out Vector3 world, float across = 0.7f)
            {
                float z = zMin + length * (0.1f + 0.8f * (i + 0.5f) / n);
                world = default;
                var local = new Vector3(0f, yMin + 0.1f, z);
                var w = hull.TransformPoint(local);
                for (int k = 0; k < 3; k++)
                {
                    w.y = Waves.HeightAt(w.x, w.z);
                    local = hull.InverseTransformPoint(w);
                    float half = WaterExcluder.HalfWidth(hull, local.z, local.y) + WaterExcluder.Inset;
                    if (half <= 0.05f)
                        return false;
                    local.x = side * (inside ? across * (half - WaterExcluder.Inset) : half + 0.3f);
                    w = hull.TransformPoint(local);
                }
                w.y = Waves.HeightAt(w.x, w.z);
                world = w;
                return true;
            }

            float Diff(Texture2D x, Texture2D y, Vector2 px)
            {
                int u = Mathf.RoundToInt(px.x), v = Mathf.RoundToInt(px.y);
                var c1 = x.GetPixel(u, v);
                var c2 = y.GetPixel(u, v);
                return Mathf.Max(Mathf.Abs(c1.r - c2.r), Mathf.Max(Mathf.Abs(c1.g - c2.g), Mathf.Abs(c1.b - c2.b)));
            }

            void Render(int mask, Texture2D into)
            {
                test.cullingMask = mask;
                test.Render();
                var was = RenderTexture.active;
                RenderTexture.active = rt;
                into.ReadPixels(new Rect(0, 0, rt.width, rt.height), 0, 0, false);
                into.Apply(false);
                RenderTexture.active = was;
            }

            var bp = boat.transform.position;
            var fwd = boat.transform.forward;
            var right = boat.transform.right;
            var views = new (string Name, Vector3 Eye)[]
            {
                ("top", bp + Vector3.up * 3.2f - fwd * 0.3f),
                ("side", bp + right * 2.6f + Vector3.up * 1.9f),
                ("bow", bp + fwd * 3.2f + right * 1.2f + Vector3.up * 1.6f),
            };
            const float threshold = 0.025f;
            foreach (bool legacy in new[] { true, false })
            {
                WaterExcluder.Disabled = legacy;
                foreach (float wind in new[] { 0.3f, 0.95f })
                {
                    for (float t = 0f; t < 1.5f; t += Time.unscaledDeltaTime)
                    {
                        HoldWind(wind);
                        yield return null;
                    }
                    for (int frame = 0; frame < 3; frame++)
                    {
                        for (int f = 0; f < 12; f++)
                        {
                            HoldWind(wind);
                            yield return null;
                        }
                        foreach (var (name, eye) in views)
                        {
                            go.transform.position = eye;
                            go.transform.LookAt(boat.transform.position + Vector3.up * 0.1f);
                            // the exposure brought to a mid grey on the scene without the water (fixed for both renders)
                            for (int k = 0; k < 3; k++)
                            {
                                Render(noWater, b);
                                float mean = MeanLuminance(b);
                                if (mean < 1e-4f || Mathf.Abs(Mathf.Log(mean / 0.18f, 2f)) < 0.3f)
                                    break;
                                ev = Mathf.Clamp(ev + Mathf.Log(mean / 0.18f, 2f), 4f, 18f);
                                exposure.fixedExposure.Override(ev);
                            }
                            // twice each (the first fills the camera's histories), then compare
                            Render(all, a);
                            Render(noWater, b);
                            Render(all, a);
                            Render(noWater, b);
                            int inN = 0, inWater = 0, outN = 0, outWater = 0;
                            float worstIn = 0f;
                            // beside the hull only on the camera's side (the far side's water is behind the hull)
                            int near = Vector3.Dot(eye - hull.position, hull.right) >= 0f ? 1 : -1;
                            for (int side = -1; side <= 1; side += 2)
                                for (int i = 0; i < 12; i++)
                                {
                                    foreach (float across in Across)
                                    {
                                        if (!Probe(true, i, 12, side, out var p, across))
                                            continue;
                                        var s = test.WorldToScreenPoint(p);
                                        if (s.z > 0f && s.x > 2 && s.y > 2 && s.x < rt.width - 3 && s.y < rt.height - 3 && Visible(test, p))
                                        {
                                            float d = Diff(a, b, s);
                                            inN++;
                                            worstIn = Mathf.Max(worstIn, d);
                                            if (d > threshold)
                                                inWater++;
                                        }
                                    }
                                    if (side == near && Probe(false, i, 12, side, out var q))
                                    {
                                        var s = test.WorldToScreenPoint(q);
                                        if (s.z > 0f && s.x > 2 && s.y > 2 && s.x < rt.width - 3 && s.y < rt.height - 3 && Visible(test, q))
                                        {
                                            outN++;
                                            if (Diff(a, b, s) > threshold)
                                                outWater++;
                                        }
                                    }
                                }
                            bool fine = legacy || inN >= 24 && inWater == 0 && outN >= 4 && outWater * 2 >= outN;
                            Debug.Log($"SMOKE hull {(legacy ? "before" : "after")} wind {wind:0.00} frame {frame} view {name} (EV {ev:0.0}): water drawn inside the hull at {inWater} of {inN} points (worst difference {worstIn:0.000}), beside it at {outWater} of {outN}{(legacy ? " (the old state, not judged)" : fine ? " ok" : " FAIL")}");
                            if (!fine)
                                _waterFixOk = false;
                            if (frame == 0 && wind > 0.9f)
                            {
                                var copy = new Texture2D(rt.width, rt.height, TextureFormat.RGBA32, false, true);
                                copy.SetPixels32(a.GetPixels32());
                                copy.Apply(false);
                                SaveFull(copy, $"waterfix_hullcheck_{name}_{(legacy ? "before" : "after")}");
                                Destroy(copy);
                            }
                        }
                    }
                }
            }
            WaterExcluder.Disabled = false;
            Destroy(a);
            Destroy(b);
            test.targetTexture = null;
            Destroy(go);
            rt.Release();
            Destroy(rt);
            Destroy(volGo);
            Destroy(profile);
        }

        private static float MeanLuminance(Texture2D t)
        {
            var px = t.GetPixels32();
            double sum = 0;
            int n = 0;
            for (int i = 0; i < px.Length; i += 97)
            {
                sum += (0.2126 * px[i].r + 0.7152 * px[i].g + 0.0722 * px[i].b) / 255.0;
                n++;
            }
            return n > 0 ? (float)(sum / n) : 0f;
        }

        /// <summary>The point is not hidden by something in front of it (the thwarts, the hull's side seen from low).</summary>
        private static bool Visible(Camera cam, Vector3 p)
        {
            var o = cam.transform.position;
            var d = p - o;
            return !Physics.Raycast(o, d.normalized, d.magnitude - 0.05f, ~(1 << WaterLook.WaterLayer), QueryTriggerInteraction.Ignore);
        }

        // ------------------------------------------------------------------ before / after shots

        private IEnumerator WaterFixShots(Boat? boat)
        {
            var cam = Player.Camera;
            var lake = Player.World.Lake;
            // the pier's end and the way over the most water (the far hills stand behind it)
            var pierEnd = new Vector3(0f, WorldView.PierDeck, -4f);
            float bestYaw = 180f, bestReach = 0f;
            for (int a = 0; a < 72; a++)
            {
                float yaw = a * 5f;
                var dir = new Vector3(Mathf.Sin(yaw * Mathf.Deg2Rad), 0f, Mathf.Cos(yaw * Mathf.Deg2Rad));
                float reach = 0f;
                for (float d = 4f; d < 1500f; d += 4f)
                {
                    var p = pierEnd + dir * d;
                    if (lake.HeightAt(p.x, p.z) > -0.05f)
                        break;
                    reach = d;
                }
                if (reach > bestReach)
                {
                    bestReach = reach;
                    bestYaw = yaw;
                }
            }
            Debug.Log($"SMOKE waterfix: the lake view from the pier's end yaw {bestYaw:0}, {bestReach:0} m of water");
            int baseReflections = Settings.Reflections;
            foreach (var (hourName, hour) in new[] { ("noon", 12f), ("dusk", 19.6f) })
            {
                Day.Hour = hour;
                Day.Apply();
                foreach (bool legacy in new[] { true, false })
                {
                    string tag = legacy ? "before" : "after";
                    // the lake's mirror, at the preset's level and at Low (the user's holes: SSR alone below High)
                    foreach (int refl in new[] { baseReflections, 1 })
                    {
                        Settings.Reflections = refl;
                        SetLegacy(legacy);
                        Player.enabled = true;
                        Rod.ShowRod(true);
                        Player.Place(pierEnd, bestYaw);
                        Player.Look(bestYaw, 9f);
                        for (int i = 0; i < 45; i++)
                        {
                            HoldWind(0.12f);
                            yield return null;
                        }
                        yield return new WaitForEndOfFrame();
                        var shot = ScreenCapture.CaptureScreenshotAsTexture();
                        SaveFull(shot, $"waterfix_lake_r{refl}_{hourName}_{tag}");
                        Destroy(shot);
                    }
                    Settings.Reflections = baseReflections;
                    SetLegacy(legacy);
                    // the first-person rod held out over the water, looking down at its mirror
                    Player.Place(pierEnd, bestYaw);
                    Player.Look(bestYaw + 20f, 28f);
                    for (int i = 0; i < 40; i++)
                    {
                        HoldWind(0.12f);
                        yield return null;
                    }
                    yield return new WaitForEndOfFrame();
                    var rodShot = ScreenCapture.CaptureScreenshotAsTexture();
                    SaveFull(rodShot, $"waterfix_rod_{hourName}_{tag}");
                    Destroy(rodShot);
                    if (boat == null)
                        continue;
                    // the boat in waves: from the side and from above
                    boat.ResetToMooring();
                    Rod.ShowRod(false);
                    Player.enabled = false;
                    foreach (var (view, eyeFrom) in new (string, Func<Vector3>)[]
                             {
                                 ("side", () => boat.transform.position + boat.transform.right * 3.6f + Vector3.up * 1.3f),
                                 ("top", () => boat.transform.position + Vector3.up * 3.4f + boat.transform.right * 0.8f),
                             })
                    {
                        for (int i = 0; i < 60; i++)
                        {
                            HoldWind(0.95f);
                            cam.transform.position = eyeFrom();
                            cam.transform.LookAt(boat.transform.position + Vector3.up * 0.15f);
                            yield return null;
                        }
                        yield return new WaitForEndOfFrame();
                        var shot = ScreenCapture.CaptureScreenshotAsTexture();
                        SaveFull(shot, $"waterfix_boat_{view}_{hourName}_{tag}");
                        Destroy(shot);
                    }
                    Player.enabled = true;
                }
            }
            SetLegacy(false);
            Day.Hour = 12f;
            Day.Apply();
        }

        // ------------------------------------------------------------------ the cost

        private IEnumerator WaterFixCost()
        {
            var pierEnd = new Vector3(0f, WorldView.PierDeck, -4f);
            Rod.ShowRod(true);
            Player.enabled = true;
            Player.Place(pierEnd, 180f);
            Player.Look(180f, 9f);
            Settings.VSync = false;
            Settings.Fps = 5;       // unlimited
            var timing = new FrameTiming[1];
            var look = FindFirstObjectByType<WaterLook>();
            foreach (var (legacy, level) in new[] { (true, 1), (false, 1), (false, 0), (false, 2), (true, 2), (false, 3), (true, 3), (false, 4), (true, 4) })
            {
                Settings.Reflections = level;
                SetLegacy(legacy);
                Debug.Log($"SMOKE waterfix vram start {(legacy ? "before" : "after")} reflections {level} at {DateTime.Now:HH:mm:ss.fff}");
                float sum = 0f;
                int frames = 0, timed = 0;
                double gpu = 0;
                for (int i = 0; i < 260; i++)
                {
                    HoldWind(0.2f);
                    yield return null;
                    if (i < 60)
                        continue;
                    sum += Time.unscaledDeltaTime;
                    frames++;
                    FrameTimingManager.CaptureFrameTimings();
                    if (FrameTimingManager.GetLatestTimings(1, timing) > 0 && timing[0].gpuFrameTime > 0)
                    {
                        gpu += timing[0].gpuFrameTime;
                        timed++;
                    }
                }
                // hold a little for the memory sampler
                for (float t = 0f; t < 4f; t += Time.unscaledDeltaTime)
                    yield return null;
                Debug.Log($"SMOKE waterfix vram end {(legacy ? "before" : "after")} reflections {level} at {DateTime.Now:HH:mm:ss.fff}");
                Debug.Log($"SMOKE waterfix perf {(legacy ? "before" : "after")} reflections {level}: {sum / Mathf.Max(frames, 1) * 1000f:0.00} ms avg, GPU {(timed > 0 ? gpu / timed : -1):0.00} ms; {look?.ProbeState()}");
            }
        }
    }
}

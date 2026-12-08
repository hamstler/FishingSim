using System;
using System.Collections;
using System.Collections.Generic;
using System.Text;
using UnityEngine;

namespace FishingSim.Game
{
    /// <summary>
    /// FISHSIM_SMOKE_ONLY=quality (docs/GraphicsOverhaul, stage 7): the settings screens (gui_settings_*), then every
    /// graphics preset on two views (the angler's view from the pier over the water, the panorama from the pier towards
    /// the land, forest and village) at a clear afternoon: a picture each (quality_&lt;preset&gt;_&lt;view&gt;.png) and
    /// the average and worst frame of 300 frames with VSync and the frame limit off. A preset with other textures or
    /// plants reloads the map first (they are made at the load). Then High and Ultra again at 67 % 3D resolution through
    /// the upscaler. The table goes to the log (SMOKE quality ...) and to quality_table.md in FISHSIM_SMOKE_DIR.
    /// FISHSIM_QUALITY_PRESETS=0,3,5 measures only these presets; FISHSIM_QUALITY_FRAMES the frames per view.
    /// </summary>
    public sealed partial class Smoke
    {
        private IEnumerator QualityShots()
        {
            WatchdogSeconds = 3600f;
            int keepQuality = Settings.Quality, keepScale = Settings.RenderScale, keepView = Settings.View;
            Settings.View = 2;

            // the settings screens (each tab at High, the graphics and lighting tabs at Photorealistic too)
            foreach (var (preset, suffix) in new[] { (3, ""), (5, "_photo") })
            {
                Settings.Quality = preset;
                Settings.RenderScale = 0;
                Settings.Apply(Player.Camera);
                for (int tab = 0; tab < (suffix.Length == 0 ? 4 : 2); tab++)
                {
                    GameRoot.SettingsShotTab = tab;
                    for (int i = 0; i < 3; i++)
                        yield return null;
                    yield return new WaitForEndOfFrame();
                    var g = ScreenCapture.CaptureScreenshotAsTexture();
                    SaveFull(g, $"gui_settings_{new[] { "graphics", "lighting", "effects", "screen" }[tab]}{suffix}");
                    Destroy(g);
                }
            }
            GameRoot.SettingsShotTab = -1;

            int keepVsync = QualitySettings.vSyncCount, keepRate = Application.targetFrameRate;
            int frames = int.TryParse(Environment.GetEnvironmentVariable("FISHSIM_QUALITY_FRAMES"), out int f) ? Mathf.Max(30, f) : 300;
            var presets = new List<(int Quality, int Scale)>();
            string? only = Environment.GetEnvironmentVariable("FISHSIM_QUALITY_PRESETS");
            if (!string.IsNullOrEmpty(only))
                foreach (var part in only.Split(','))
                {
                    if (int.TryParse(part.Trim(), out int q))
                        presets.Add((Mathf.Clamp(q, 0, Settings.MaxQuality), 0));
                }
            else
            {
                for (int q = 0; q <= Settings.MaxQuality; q++)
                    presets.Add((q, 0));
                presets.Add((3, 3));   // High at 67 % through the upscaler
                presets.Add((4, 3));   // Ultra at 67 %
            }
            var views = new (string Name, string Label, Vector3 At, float Yaw, float Pitch, bool Rod)[]
            {
                ("pier", "pomost", new Vector3(0f, WorldView.PierDeck, -2f), 180f, -8f, true),
                ("panorama", "panorama", new Vector3(0f, WorldView.PierDeck, -2f), 150f, 2f, false),
                ("land", "ląd", new Vector3(0f, WorldView.PierDeck, 3f), 0f, 4f, false),
            };
            var rows = new List<string>();
            var details = new List<string>();
            var results = new Dictionary<string, (float Avg, float Worst, float Gpu, float Cpu)>();
            var timing = new FrameTiming[1];
            int mapIndex = CurrentMapIndex();
            int loadedTextures = Settings.Textures, loadedPlants = Settings.Plants;
            Debug.Log($"SMOKE quality gpu {SystemInfo.graphicsDeviceName} ({SystemInfo.graphicsMemorySize} MB, {SystemInfo.graphicsDeviceType}), " +
                      $"screen {Screen.width}x{Screen.height}, upscaler {HdLook.Upscaler} (DLSS {UnityEngine.Rendering.HighDefinition.HDDynamicResolutionPlatformCapabilities.DLSSDetected}, " +
                      $"FSR2 {UnityEngine.Rendering.HighDefinition.HDDynamicResolutionPlatformCapabilities.FSR2Detected}), display {Screen.currentResolution.refreshRateRatio.value:0} Hz, " +
                      $"frame timing {FrameTimingManager.IsFeatureEnabled()}, first-start pick " +
                      $"{Settings.QualityNames[Settings.FirstStart(SystemInfo.graphicsDeviceName, SystemInfo.graphicsMemorySize).Quality]}");
            foreach (var (quality, scale) in presets)
            {
                Settings.Quality = quality;
                Settings.RenderScale = scale;
                Settings.View = 2;
                Settings.Apply(Player.Camera);
                if (mapIndex >= 0 && (Settings.Textures != loadedTextures || Settings.Plants != loadedPlants))
                {
                    // textures and plants are made when a map loads
                    float t0 = Time.realtimeSinceStartup;
                    LoadMap(mapIndex);
                    yield return null;
                    yield return null;
                    while (!Ready() && Time.realtimeSinceStartup - t0 < 300f)
                        yield return null;
                    loadedTextures = Settings.Textures;
                    loadedPlants = Settings.Plants;
                    Debug.Log($"SMOKE quality reload for {Settings.QualityNames[quality]}: {Time.realtimeSinceStartup - t0:0.0} s");
                    Settings.Apply(Player.Camera);
                }
                QualitySettings.vSyncCount = 0;
                Application.targetFrameRate = -1;
                Day.SetWeatherNow(Core.Weather.Clear);
                Day.Hour = 14f;
                Day.Apply();
                yield return null;
                yield return null;
                Day.SetWeatherNow(Core.Weather.Clear);
                GameRoot.HideHud = true;
                string name = Settings.QualityNames[quality] + (scale > 0 ? $" {Settings.RenderScales[scale]} % {HdLook.Upscaler}" : "");
                string file = $"quality_{quality}{(scale > 0 ? "_" + Settings.RenderScales[scale] : "")}";
                foreach (var view in views)
                {
                    Rod.ShowRod(view.Rod);
                    Player.Place(view.At, view.Yaw);
                    Player.Look(view.Yaw, view.Pitch);
                    // settle: streaming, the exposure, TAA history, the clouds' and the fog's accumulation
                    float settle = Time.realtimeSinceStartup;
                    for (int i = 0; i < 90 || Time.realtimeSinceStartup - settle < 2.5f; i++)
                        yield return null;
                    yield return new WaitForEndOfFrame();
                    var shot = ScreenCapture.CaptureScreenshotAsTexture();
                    SaveFull(shot, $"{file}_{view.Name}");
                    Destroy(shot);
                    for (int i = 0; i < 20; i++)
                        yield return null;
                    var times = new float[frames];
                    double gpuSum = 0, cpuSum = 0;
                    int timed = 0;
                    float last = Time.realtimeSinceStartup;
                    for (int i = 0; i < frames; i++)
                    {
                        yield return null;
                        float now = Time.realtimeSinceStartup;
                        times[i] = (now - last) * 1000f;
                        last = now;
                        // the GPU's time and the CPU's (main or render thread, the longer) a few frames back
                        FrameTimingManager.CaptureFrameTimings();
                        if (FrameTimingManager.GetLatestTimings(1, timing) > 0 && timing[0].gpuFrameTime > 0)
                        {
                            gpuSum += timing[0].gpuFrameTime;
                            cpuSum += Math.Max(timing[0].cpuMainThreadFrameTime, timing[0].cpuRenderThreadFrameTime);
                            timed++;
                        }
                    }
                    float sum = 0f, worst = 0f;
                    foreach (float t in times)
                    {
                        sum += t;
                        worst = Mathf.Max(worst, t);
                    }
                    Array.Sort(times);
                    float avg = sum / frames, p99 = times[Mathf.Min(frames - 1, (int)(frames * 0.99f))];
                    float gpu = timed > 0 ? (float)(gpuSum / timed) : -1f, cpu = timed > 0 ? (float)(cpuSum / timed) : -1f;
                    results[$"{file}_{view.Name}"] = (avg, worst, gpu, cpu);
                    Debug.Log($"SMOKE quality {name} / {view.Name}: avg {avg:0.00} ms ({1000f / avg:0} FPS), 99 % {p99:0.00} ms, worst {worst:0.00} ms, GPU {gpu:0.00} ms, CPU {cpu:0.00} ms ({timed} timed)");
                }
                var row = new StringBuilder($"| {name} |");
                foreach (var view in views)
                {
                    var r = results[$"{file}_{view.Name}"];
                    row.Append($" {r.Avg:0.0} ms ({1000f / r.Avg:0} FPS) | {r.Worst:0.0} | {(r.Gpu > 0 ? r.Gpu.ToString("0.0") : "?")} |");
                }
                rows.Add(row.ToString());
                details.Add($"- {name}: {Detail()}");
            }
            GameRoot.HideHud = false;
            Rod.ShowRod(true);
            QualitySettings.vSyncCount = keepVsync;
            Application.targetFrameRate = keepRate;

            var md = new StringBuilder();
            md.AppendLine($"GPU: {SystemInfo.graphicsDeviceName} ({SystemInfo.graphicsMemorySize} MB, {SystemInfo.graphicsDeviceType}), CPU: {SystemInfo.processorType}, " +
                          $"ekran {Screen.width}x{Screen.height}, upscaler: {HdLook.Upscaler}, mapa {(mapIndex >= 0 ? System.IO.Path.GetFileNameWithoutExtension(Lake.LocationPaths[mapIndex]) : "?")}, " +
                          $"bezchmurnie 14:00, {frames} klatek na widok, VSync i limit FPS wyłączone.");
            md.AppendLine();
            md.AppendLine("Czasy w ms: średnia klatka (FPS), najgorsza klatka, średni czas GPU.");
            md.AppendLine();
            md.AppendLine("| Preset | Pomost | najgorsza | GPU | Panorama | najgorsza | GPU | Ląd (las, wieś) | najgorsza | GPU |");
            md.AppendLine("|---|---|---|---|---|---|---|---|---|---|");
            foreach (var row in rows)
                md.AppendLine(row);
            md.AppendLine();
            foreach (var d in details)
                md.AppendLine(d);
            Debug.Log("SMOKE quality table\n" + md);
            string? dir = Environment.GetEnvironmentVariable("FISHSIM_SMOKE_DIR");
            if (!string.IsNullOrEmpty(dir))
                System.IO.File.WriteAllText(System.IO.Path.Combine(dir, "quality_table.md"), md.ToString());

            Settings.Quality = keepQuality;
            Settings.RenderScale = keepScale;
            Settings.View = keepView;
            Settings.Apply(Player.Camera);

            static string Detail() =>
                $"tekstury {Settings.TextureNames[Settings.Textures]}, cienie {Settings.ShadowNames[Settings.Shadows]} ({Settings.ShadowResolution} px, {Settings.ShadowDistance:0} m, {Settings.ShadowCascades} kask.), " +
                $"AA {Settings.AANames[Settings.AntiAliasing]}, AO {Settings.AONames[Settings.AO]}, SSGI {Settings.GiNames[Settings.GI]}, SSR {Settings.ReflectionNames[Settings.Reflections]}, " +
                $"kontakt. {Settings.ContactNames[Settings.ContactShadows]}, mgła wol. {(Settings.VolumetricFog ? Settings.LevelNames[Settings.FogQuality] : "wył.")}, chmury {Settings.LevelNames[Settings.Clouds]}, " +
                $"LOD {Settings.LodBias:0.0}, rośliny {Settings.PlantNames[Settings.Plants]}";
        }

        /// <summary>The loaded map's index in Lake.LocationPaths (-1 when unknown).</summary>
        private int CurrentMapIndex()
        {
            string id = System.IO.Path.GetFileNameWithoutExtension(Player.World.Lake.Location.ResourcePath);
            for (int i = 0; i < Lake.LocationPaths.Length; i++)
                if (System.IO.Path.GetFileNameWithoutExtension(Lake.LocationPaths[i]) == id)
                    return i;
            return -1;
        }
    }
}

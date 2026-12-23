#nullable enable
using System;
using System.Collections;
using System.Collections.Generic;
using System.Linq;
using System.Text;
using Unity.Profiling;
using Unity.Profiling.LowLevel;
using Unity.Profiling.LowLevel.Unsafe;
using UnityEngine;
using UnityEngine.Experimental.Rendering;
using UnityEngine.Rendering;
using UnityEngine.Rendering.HighDefinition;

namespace FishingSim.Game
{
    /// <summary>
    /// FISHSIM_SMOKE_ONLY=perfhd: where the frame goes (the user: 14 FPS on the photorealistic build, 60 wanted), at the
    /// pier on a clear afternoon with the seven anglers, at the window's size (run it once per screen size).
    /// <list type="bullet">
    /// <item>Per preset (FISHSIM_PERF_PRESETS, default 3,4,5 = High (the RTX 3080's first start), Ultra, Photorealistic)
    /// and view (the angler's view over the water with the rod, the land with the village and forest, the shore with
    /// the anglers): frame time (avg, 99 %, worst), the GPU's and the CPU's own times (FrameTimingManager), draw counts,
    /// GC allocations, the card's memory (DXGI: in use, the budget, spilled into RAM) and a picture
    /// (perf_&lt;w&gt;x&lt;h&gt;_&lt;preset&gt;_&lt;view&gt;.png).</item>
    /// <item>A development build adds HDRP's own GPU time per pass (its ProfilingSamplers, as the Rendering Debugger's
    /// stats show them) and the CPU's per player-loop step and script (ProfilerRecorder markers).</item>
    /// <item>The A/B list (FISHSIM_PERF_AB, default 3,5): each effect or part of the world off in turn on the water view
    /// with the baseline measured between them: what each costs in ms of the frame and of the GPU.</item>
    /// <item>The textures and meshes in memory by format and the biggest ones (what fills the card).</item>
    /// </list>
    /// Everything goes to the log (SMOKE perfhd ...) and to perf_&lt;w&gt;x&lt;h&gt;.md in FISHSIM_SMOKE_DIR.
    /// FISHSIM_PERF_FRAMES: frames per measurement (240).
    /// </summary>
    public sealed partial class Smoke
    {
        private readonly StringBuilder _perfMd = new();
        private readonly FrameTiming[] _perfTiming = new FrameTiming[1];

#if UNITY_STANDALONE_WIN || UNITY_EDITOR_WIN
        [System.Runtime.InteropServices.StructLayout(System.Runtime.InteropServices.LayoutKind.Sequential)]
        private struct MemoryCounters
        {
            public uint Size, PageFaultCount;
            public UIntPtr PeakWorkingSet, WorkingSet, PeakPaged, Paged, PeakNonPaged, NonPaged, PageFile, PeakPageFile;
        }

        [System.Runtime.InteropServices.DllImport("psapi.dll")]
        private static extern bool GetProcessMemoryInfo(IntPtr process, ref MemoryCounters counters, uint bytes);
#endif
        private static string WorkingSetMiB()
        {
#if UNITY_STANDALONE_WIN || UNITY_EDITOR_WIN
            var counters=new MemoryCounters { Size=(uint)System.Runtime.InteropServices.Marshal.SizeOf<MemoryCounters>() };
            // Current-process pseudo handle, valid without opening or closing a handle.
            if (GetProcessMemoryInfo(new IntPtr(-1),ref counters,counters.Size) && counters.WorkingSet.ToUInt64()>0)
                return (counters.WorkingSet.ToUInt64()/1048576).ToString();
#endif
            using var process=System.Diagnostics.Process.GetCurrentProcess();
            long rss=process.WorkingSet64;
            return rss>0 ? (rss/1048576).ToString() : "n/d";
        }

        private struct PerfSample
        {
            public float Low1, Avg, P99, Worst, Gpu, CpuMain, CpuRender;
            public double Batches, SetPass, Draws, Tris, Casters, Skinned, GcKb;
            public int Timed;

            public override string ToString() =>
                $"avg {Avg:0.00} ms ({1000f / Mathf.Max(Avg, 0.01f):0} FPS), 99% {P99:0.0}, worst {Worst:0.0}, GPU {Gpu:0.00}, CPU main {CpuMain:0.00}, render thread {CpuRender:0.00}, " +
                $"batches {Batches:0}, setpass {SetPass:0}, draws {Draws:0}, tris {Tris / 1e6:0.00} M, shadow casters {Casters:0}, skinned {Skinned:0}, GC {GcKb:0.0} KB/frame";
        }

        private sealed class PerfRecorders : IDisposable
        {
            public readonly ProfilerRecorder Batches, SetPass, Draws, Tris, Casters, Skinned, Gc;

            public PerfRecorders()
            {
                Batches = ProfilerRecorder.StartNew(ProfilerCategory.Render, "Batches Count");
                SetPass = ProfilerRecorder.StartNew(ProfilerCategory.Render, "SetPass Calls Count");
                Draws = ProfilerRecorder.StartNew(ProfilerCategory.Render, "Draw Calls Count");
                Tris = ProfilerRecorder.StartNew(ProfilerCategory.Render, "Triangles Count");
                Casters = ProfilerRecorder.StartNew(ProfilerCategory.Render, "Shadow Casters Count");
                Skinned = ProfilerRecorder.StartNew(ProfilerCategory.Render, "Visible Skinned Meshes Count");
                Gc = ProfilerRecorder.StartNew(ProfilerCategory.Memory, "GC Allocated In Frame");
            }

            public void Dispose()
            {
                Batches.Dispose(); SetPass.Dispose(); Draws.Dispose(); Tris.Dispose(); Casters.Dispose(); Skinned.Dispose(); Gc.Dispose();
            }
        }

        private PerfRecorders? _perfRec;

        /// <summary>Measures <paramref name="frames"/> frames (after <paramref name="settle"/>); <paramref name="each"/> runs every frame.</summary>
        private IEnumerator PerfMeasure(int frames, int settle, Action<PerfSample> done, Action? each = null)
        {
            for (int i = 0; i < settle; i++)
            {
                each?.Invoke();
                yield return null;
            }
            var times = new float[frames];
            var s = new PerfSample();
            double gpu = 0, main = 0, render = 0;
            var rec = _perfRec!;
            float last = Time.realtimeSinceStartup;
            for (int i = 0; i < frames; i++)
            {
                each?.Invoke();
                yield return null;
                float now = Time.realtimeSinceStartup;
                times[i] = (now - last) * 1000f;
                last = now;
                FrameTimingManager.CaptureFrameTimings();
                if (FrameTimingManager.GetLatestTimings(1, _perfTiming) > 0 && _perfTiming[0].gpuFrameTime > 0)
                {
                    gpu += _perfTiming[0].gpuFrameTime;
                    main += _perfTiming[0].cpuMainThreadFrameTime;
                    render += _perfTiming[0].cpuRenderThreadFrameTime;
                    s.Timed++;
                }
                s.Batches += rec.Batches.LastValue;
                s.SetPass += rec.SetPass.LastValue;
                s.Draws += rec.Draws.LastValue;
                s.Tris += rec.Tris.LastValue;
                s.Casters += rec.Casters.LastValue;
                s.Skinned += rec.Skinned.LastValue;
                s.GcKb += rec.Gc.LastValue / 1024.0;
            }
            float sum = 0f, worst = 0f;
            foreach (float t in times)
            {
                sum += t;
                worst = Mathf.Max(worst, t);
            }
            Array.Sort(times);
            s.Avg = sum / frames;
            s.P99 = times[Mathf.Min(frames - 1, (int)(frames * 0.99f))];
            int tail=Mathf.Max(1,Mathf.CeilToInt(frames*.01f));
            double tailMs=0;
            for(int i=frames-tail;i<frames;i++) tailMs+=times[i];
            s.Low1=(float)(tail*1000.0/System.Math.Max(tailMs,.001));
            s.Worst = worst;
            if (s.Timed > 0)
            {
                s.Gpu = (float)(gpu / s.Timed);
                s.CpuMain = (float)(main / s.Timed);
                s.CpuRender = (float)(render / s.Timed);
            }
            else
                s.Gpu = s.CpuMain = s.CpuRender = -1f;
            s.Batches /= frames; s.SetPass /= frames; s.Draws /= frames; s.Tris /= frames; s.Casters /= frames; s.Skinned /= frames; s.GcKb /= frames;
            done(s);
        }

        private void PerfLog(string line)
        {
            Debug.Log("SMOKE perfhd " + line);
        }

        private string PerfRes => $"{Screen.width}x{Screen.height}";

        private IEnumerator PerfHd()
        {
            WatchdogSeconds = Mathf.Max(WatchdogSeconds, Time.realtimeSinceStartup + 7200f);
            int frames = int.TryParse(Environment.GetEnvironmentVariable("FISHSIM_PERF_FRAMES"), out int f) ? Mathf.Max(60, f) : 240;
            var presets = Ints("FISHSIM_PERF_PRESETS", new[] { 3, 4, 5 });
            var abPresets = Ints("FISHSIM_PERF_AB", new[] { 3, 5 });
            bool views = Environment.GetEnvironmentVariable("FISHSIM_PERF_VIEWS") != "0";
            var cam = Player.Camera;
            int keepQuality = Settings.Quality, keepScale = Settings.RenderScale, keepView = Settings.View;
            _perfRec = new PerfRecorders();
            _perfMd.Clear();
            _perfMd.AppendLine($"# Wydajność {PerfRes} ({(Debug.isDebugBuild ? "build deweloperski" : "build wydaniowy")})");
            _perfMd.AppendLine();
            _perfMd.AppendLine($"GPU {SystemInfo.graphicsDeviceName} ({SystemInfo.graphicsMemorySize} MB, {SystemInfo.graphicsDeviceType}), CPU {SystemInfo.processorType}, " +
                               $"RAM {SystemInfo.systemMemorySize} MB, ekran {PerfRes}, upscaler {HdLook.Upscaler}, first start -> " +
                               $"{Settings.QualityNames[Settings.FirstStart(SystemInfo.graphicsDeviceName, SystemInfo.graphicsMemorySize).Quality]}, " +
                               $"wędkarzy NPC {FindFirstObjectByType<Anglers>()?.Players.Count ?? 0}; {VideoMemory.Adapter}");
            _perfMd.AppendLine();
            PerfLog($"start {PerfRes}, dev build {Debug.isDebugBuild}, frame timing {FrameTimingManager.IsFeatureEnabled()}, {VideoMemory.Describe()}");

            var perfViews = new (string Name, Vector3 At, float Yaw, float Pitch, bool Rod)[]
            {
                ("woda", new Vector3(0f, WorldView.PierDeck, -2f), 180f, -8f, true),
                ("ląd", new Vector3(0f, WorldView.PierDeck, 3f), 0f, 4f, false),
                ("brzeg", new Vector3(0f, WorldView.PierDeck, -2f), 150f, 2f, false),
            };
            int mapIndex = CurrentMapIndex();
            int loadedTextures = Settings.Textures, loadedPlants = Settings.Plants;
            var table = new List<string>();
            var abSections = new List<string>();
            foreach (int preset in presets.Union(abPresets).Distinct())
            {
                Settings.Quality = preset;
                Settings.RenderScale = Settings.PresetRenderScale(preset);
                Settings.View = 2;
                Settings.Apply(cam);
                if (mapIndex >= 0 && (Settings.Textures != loadedTextures || Settings.Plants != loadedPlants))
                {
                    float t0 = Time.realtimeSinceStartup;
                    LoadMap(mapIndex);
                    yield return null;
                    yield return null;
                    while (!Ready() && Time.realtimeSinceStartup - t0 < 400f)
                        yield return null;
                    loadedTextures = Settings.Textures;
                    loadedPlants = Settings.Plants;
                    PerfLog($"reload for {Settings.QualityNames[preset]}: {Time.realtimeSinceStartup - t0:0.0} s");
                    Settings.Apply(cam);
                }
                PerfDay();
                yield return null;
                yield return null;
                PerfDay();
                GameRoot.HideHud = false;
                // a little time for the loaded pictures to settle on the card
                for (int i = 0; i < 120; i++)
                    yield return null;
                PerfLog($"preset {Settings.QualityNames[preset]} {VideoMemory.Describe()}");
                PerfMemory(preset);
                if (presets.Contains(preset) && views)
                    foreach (var view in perfViews)
                    {
                        PerfPlace(view.At, view.Yaw, view.Pitch, view.Rod);
                        float settle = Time.realtimeSinceStartup;
                        for (int i = 0; i < 90 || Time.realtimeSinceStartup - settle < 3f; i++)
                            yield return null;
                        yield return new WaitForEndOfFrame();
                        var shot = ScreenCapture.CaptureScreenshotAsTexture();
                        SaveFull(shot, $"perf_{PerfRes}_{preset}_{Ascii(view.Name)}");
                        Destroy(shot);
                        PerfSample s = default;
                        var passes = PerfPassesBegin();
                        var markers = PerfMarkersBegin();
                        yield return PerfMeasure(frames, 20, r => s = r, () => { PerfPassesTick(passes); PerfMarkersTick(markers); });
                        string vram = VideoMemory.Query(out var local, out var nonLocal)
                            ? $"{local.CurrentUsage / 1048576.0:0} / {local.Budget / 1048576.0:0} / {nonLocal.CurrentUsage / 1048576.0:0}" : "?";
                        string rss=WorkingSetMiB();
                        PerfLog($"{Settings.QualityNames[preset]} / {view.Name}: {s}; low1 {s.Low1:0.0} FPS, RAM {rss} MiB; {VideoMemory.Describe()}");
                        table.Add($"| {Settings.QualityNames[preset]} | {view.Name} | {s.Avg:0.0} ({1000f / s.Avg:0}) | {s.P99:0.0} | {s.Worst:0.0} | {s.Gpu:0.0} | {s.CpuMain:0.0} | {s.CpuRender:0.0} | {s.Low1:0.0} | {rss} | {(s.Draws>0?s.Draws.ToString("0"):"n/d")} | {s.Tris / 1e6:0.0} M | {vram} |");
                        PerfPassesEnd(passes, $"{Settings.QualityNames[preset]} / {view.Name}");
                        PerfMarkersEnd(markers, $"{Settings.QualityNames[preset]} / {view.Name}");
                        PerfCensus($"{Settings.QualityNames[preset]} / {view.Name}");
                        // the forest's instanced batches drawn in one frame (each camera's: the mirror's too)
                        Forest.Stats = new Dictionary<string, (long, long, bool)>();
                        Forest.StatsCallsBy = new Dictionary<string, int>();
                        Forest.StatsCalls = Forest.StatsBatches = 0;
                        yield return null;
                        yield return null;
                        long fi = 0, ft = 0;
                        foreach (var st in Forest.Stats.Values) { fi += st.Item1; ft += st.Item2; }
                        _perfMd.AppendLine($"Las (instancje rysowane w 2 klatkach): {fi} instancji, {ft / 2e6:0.0} M trójkątów na klatkę. Największe: " +
                                           string.Join("; ", Forest.Stats.OrderByDescending(kv => kv.Value.Item2).Take(14).Select(kv => $"{kv.Key} {kv.Value.Item1 / 2} szt. {kv.Value.Item2 / 2e6:0.00} M{(kv.Value.Item3 ? " cień" : "")}")));
                        _perfMd.AppendLine();
                        PerfLog($"forest {Settings.QualityNames[preset]} / {view.Name}: {fi / 2} instances, {ft / 2e6:0.0} M tris per frame, {Forest.StatsBatches / 2} batches, {Forest.StatsCalls / 2} DrawMeshInstanced calls per frame");
                        _perfMd.AppendLine($"Wywołań DrawMeshInstanced na klatkę: {Forest.StatsCalls / 2} (porcji komórek: {Forest.StatsBatches / 2}); każde idzie do każdej kamery i każdego przebiegu. Najwięcej: " +
                                           string.Join("; ", Forest.StatsCallsBy.OrderByDescending(kv => kv.Value).Take(12).Select(kv => $"{kv.Key} {kv.Value / 2}")));
                        Forest.StatsCallsBy = null;
                        _perfMd.AppendLine();
                        Forest.Stats = null;
                    }
                if (presets.Contains(preset) && Environment.GetEnvironmentVariable("FISHSIM_PERF_COMPARE") is { Length: > 0 } compare)
                {
                    string? cmpViews = Environment.GetEnvironmentVariable("FISHSIM_PERF_COMPARE_VIEWS");
                    foreach (var view in perfViews)
                        if (string.IsNullOrEmpty(cmpViews) || cmpViews.Split(',').Contains(view.Name) || cmpViews.Split(',').Contains(Ascii(view.Name)))
                            yield return PerfCompare(preset, compare.Split(','), view.Name, view.At, view.Yaw, view.Pitch, view.Rod);
                }
                if (abPresets.Contains(preset))
                {
                    string abViews = Environment.GetEnvironmentVariable("FISHSIM_PERF_AB_VIEWS") is { Length: > 0 } av ? av : "woda,ląd";
                    foreach (var view in perfViews)
                    {
                        if (!abViews.Split(',').Contains(view.Name) && !abViews.Split(',').Contains(Ascii(view.Name)))
                            continue;
                        var section = new StringBuilder();
                        yield return PerfAb(preset, frames, section, view.Name, view.At, view.Yaw, view.Pitch, view.Rod);
                        abSections.Add(section.ToString());
                    }
                }
            }
            _perfMd.AppendLine("| Preset | Widok | klatka ms (FPS) | 99 % | najgorsza | GPU ms | CPU main | CPU render | 1% low FPS | RAM MiB | draws | trójkąty | VRAM / budżet / w RAM (MB) |");
            _perfMd.AppendLine("|---|---|---|---|---|---|---|---|---|---|---|---|---|");
            foreach (var row in table)
                _perfMd.AppendLine(row);
            _perfMd.AppendLine();
            foreach (var s in abSections)
                _perfMd.Append(s);
            PerfLog("table\n" + _perfMd);
            string? dir = Environment.GetEnvironmentVariable("FISHSIM_SMOKE_DIR");
            if (!string.IsNullOrEmpty(dir))
            {
                System.IO.Directory.CreateDirectory(dir);
                System.IO.File.WriteAllText(System.IO.Path.Combine(dir, $"perf_{PerfRes}{(Debug.isDebugBuild ? "_dev" : "")}.md"), _perfMd.ToString());
            }
            _perfRec.Dispose();
            _perfRec = null;
            Settings.Quality = keepQuality;
            Settings.RenderScale = keepScale;
            Settings.View = keepView;
            Settings.Apply(cam);
            Rod.ShowRod(true);

            static List<int> Ints(string name, int[] fallback)
            {
                var list = new List<int>();
                string? v = Environment.GetEnvironmentVariable(name);
                if (string.IsNullOrEmpty(v))
                    return fallback.ToList();
                foreach (var part in v.Split(','))
                    if (int.TryParse(part.Trim(), out int n))
                        list.Add(Mathf.Clamp(n, 0, Settings.MaxQuality));
                return list;
            }
        }

        private static string Ascii(string s) => s.Replace("ą", "a").Replace("ę", "e").Replace("ó", "o").Replace("ł", "l").Replace("ś", "s").Replace("ż", "z").Replace("ź", "z").Replace("ć", "c").Replace("ń", "n");

        /// <summary>A clear afternoon, no frame limit (each frame as fast as it goes).</summary>
        private void PerfDay()
        {
            Day.SetWeatherNow(Core.Weather.Clear);
            Day.Hour = 14f;
            Day.Apply();
            QualitySettings.vSyncCount = 0;
            Application.targetFrameRate = -1;
        }

        private void PerfPlace(Vector3 at, float yaw, float pitch, bool rod)
        {
            Rod.ShowRod(rod);
            Player.Place(at, yaw);
            Player.Look(yaw, pitch);
        }

        // ------------------------------------------------------------------ the A/B list

        private IEnumerator PerfAb(int preset, int frames, StringBuilder md, string viewName, Vector3 at, float yaw, float pitch, bool rod)
        {
            var cam = Player.Camera;
            var hd = cam.GetComponent<HDAdditionalCameraData>();
            PerfPlace(at, yaw, pitch, rod);
            for (int i = 0; i < 90; i++)
                yield return null;
            var forest = FindFirstObjectByType<Forest>();
            var probe = FindFirstObjectByType<PlanarReflectionProbe>();
            var anglers = FindFirstObjectByType<Anglers>();
            var village = FindFirstObjectByType<Village>();
            var people = FindFirstObjectByType<People>();
            var swimmers = FindFirstObjectByType<Swimmers>();
            var gulls = FindFirstObjectByType<Gulls>();
            var mayflies = FindFirstObjectByType<Mayflies>();
            // the ground (one mesh, or its tiles: every mesh named Terrain)
            var terrains = new List<Renderer>();
            var terrainMats = new Dictionary<Renderer, Material>();
            foreach (var mf in FindObjectsByType<MeshFilter>(FindObjectsSortMode.None))
                if (mf.sharedMesh != null && mf.sharedMesh.name == "Terrain" && mf.TryGetComponent<Renderer>(out var tr))
                    terrains.Add(tr);
            int mask = cam.cullingMask;
            var sunHd = RenderSettings.sun != null ? HdLook.Light(RenderSettings.sun) : null;
            int sunRes = Settings.ShadowResolution;
            var keepStagger = HdLook.StaggerOverride;

            // renderers under a root switched off (the scripts and animation keep running: the GPU's share of it)
            var hidden = new List<Renderer>();
            void Hide(Component? root)
            {
                if (root == null)
                    return;
                foreach (var r in root.GetComponentsInChildren<Renderer>())
                    if (r.enabled)
                    {
                        r.enabled = false;
                        hidden.Add(r);
                    }
            }
            void HideAnglers()
            {
                if (anglers == null)
                    return;
                Hide(anglers);
                foreach (var a in anglers.Players)
                    if (a.Line != null)
                        Hide(a.Line);
            }
            void Show()
            {
                foreach (var r in hidden)
                    if (r != null)
                        r.enabled = true;
                hidden.Clear();
            }
            void Reapply()
            {
                Settings.Apply(cam);
                HdLook.Camera(cam);
                PerfDay();
            }
            void SetFrame(FrameSettingsField field, bool on)
            {
                var m = hd.renderingPathCustomFrameSettingsOverrideMask;
                m.mask[(uint)field] = !on;
                hd.renderingPathCustomFrameSettingsOverrideMask = m;
                hd.renderingPathCustomFrameSettings.SetEnabled(field, on);
                hd.customRenderingSettings = true;
            }

            var steps = new List<(string Name, Action On, Action Off)>
            {
                // the optimisations of this pass, each switched back to 0.22.3's way (pictures of both: "jak 0.22.3")
                ("lustro jeziora także bez wody w kadrze (jak 0.22.3)", () => WaterLook.MirrorAlways = true, () => WaterLook.MirrorAlways = false),
                ("las: dalekie komórki osobno (bez łączenia w grupy, jak 0.22.3)", () => Forest.MergeFar = false, () => Forest.MergeFar = true),
                ("las: pełne modele drzew w lustrze (jak 0.22.3)", () => Forest.MirrorLite = false, () => Forest.MirrorLite = true),
                ("cienie: wszystkie kaskady co klatkę (jak 0.22.3)", () => HdLook.StaggerOverride = false, () => HdLook.StaggerOverride = keepStagger),
                ("cienie: dalsze kaskady co 2./4. klatkę (porównanie)", () => HdLook.StaggerOverride = true, () => HdLook.StaggerOverride = keepStagger),
                ("cienie słońca wyłączone", () => { Settings.Shadows = 0; Reapply(); }, () => { Settings.Quality = preset; Reapply(); }),
                ($"mapa cieni słońca {sunRes} -> 2048", () => { sunHd?.SetShadowResolution(2048); }, () => { sunHd?.SetShadowResolution(Mathf.Max(sunRes, 1)); }),
                ("cienie kontaktowe wyłączone", () => HdLook.Contact.active = false, () => Reapply()),
                ("mgła wolumetryczna wyłączona", () => HdLook.Fog.enableVolumetricFog.Override(false), () => Reapply()),
                ("chmury wolumetryczne wyłączone", () => HdLook.Clouds.enable.Override(false), () => HdLook.Clouds.enable.Override(true)),
                ("SSAO wyłączone", () => HdLook.Ao.active = false, () => Reapply()),
                ("SSGI wyłączone", () => { HdLook.Ssgi.active = false; HdLook.Ssgi.enable.Override(false); }, () => Reapply()),
                ("SSR wyłączone", () => HdLook.Ssr.active = false, () => Reapply()),
                ("sonda planarna (lustro jeziora) wyłączona", () => { if (probe != null) probe.enabled = false; }, () => { if (probe != null) probe.enabled = true; }),
                ("lustro: bez mgły wolumetrycznej", () => ProbeFrame(probe, FrameSettingsField.Volumetrics, false), () => ProbeFrame(probe, FrameSettingsField.Volumetrics, null)),
                ("lustro: bez chmur wolumetrycznych", () => ProbeFrame(probe, FrameSettingsField.VolumetricClouds, false), () => ProbeFrame(probe, FrameSettingsField.VolumetricClouds, null)),
                ("lustro: bez SSS i przezroczystych", () => { ProbeFrame(probe, FrameSettingsField.SubsurfaceScattering, false); ProbeFrame(probe, FrameSettingsField.TransparentObjects, false); },
                    () => { ProbeFrame(probe, FrameSettingsField.SubsurfaceScattering, null); ProbeFrame(probe, FrameSettingsField.TransparentObjects, null); }),
                ("lustro: rozdzielczość 1024", () => ProbeRes(probe, PlanarReflectionAtlasResolution.Resolution1024), () => ProbeRes(probe, null)),
                ("woda ukryta", () => cam.cullingMask = mask & ~(1 << WaterLook.WaterLayer), () => cam.cullingMask = mask),
                ("bloom wyłączony", () => HdLook.Bloom.active = false, () => Reapply()),
                ("TAA -> bez AA", () => hd.antialiasing = HDAdditionalCameraData.AntialiasingMode.None, () => Reapply()),
                ("cały postprocess wyłączony", () => SetFrame(FrameSettingsField.Postprocess, false), () => { SetFrame(FrameSettingsField.Postprocess, true); Reapply(); }),
                ("LOD bias -> 1", () => QualitySettings.lodBias = 1f, () => Reapply()),
                ("las i trawa wyłączone", () => { if (forest != null) forest.enabled = false; }, () => { if (forest != null) forest.enabled = true; }),
                ("las: bez dalekich komórek (poziom far/mid)", () => Forest.DebugNoFar = true, () => Forest.DebugNoFar = false),
                ("las: bez bliskich modeli Meshy", () => Forest.DebugNoModels = true, () => Forest.DebugNoModels = false),
                ("las: bez cieni drzew", () => Forest.DebugNoShadows = true, () => Forest.DebugNoShadows = false),
                ("las: tylko w kamerze gracza (nie w lustrze)", () => Forest.DebugMainOnly = true, () => Forest.DebugMainOnly = false),
                ("tylko trawa wyłączona", () => Forest.DebugNoGrass = true, () => Forest.DebugNoGrass = false),
                ("tło i horyzont (warstwy 26, 27) wyłączone", () => cam.cullingMask = mask & ~(1 << Backdrop.Layer) & ~(1 << Forest.HorizonLayer), () => cam.cullingMask = mask),
                ("teren ukryty", () => { foreach (var t in terrains) if (t.enabled) { t.enabled = false; hidden.Add(t); } }, Show),
                ("wieś (budynki) ukryta", () => Hide(village), Show),
                ("ludzie we wsi ukryci", () => Hide(people), Show),
                ("7 wędkarzy ukrytych (animacja trwa)", HideAnglers, Show),
                ("ryby, mewy, jętki ukryte", () => { Hide(swimmers); Hide(gulls); Hide(mayflies); }, Show),
                ("rozdzielczość 3D 100 % (natywna, jak 0.22.3)", () => { Settings.RenderScale = 0; HdLook.Camera(cam); }, () => { Settings.RenderScale = Settings.PresetRenderScale(preset); Settings.Apply(cam); HdLook.Camera(cam); }),
                ("rozdzielczość 3D 67 % (" + HdLook.Upscaler + ")", () => { Settings.RenderScale = 3; HdLook.Camera(cam); }, () => { Settings.RenderScale = Settings.PresetRenderScale(preset); Settings.Apply(cam); HdLook.Camera(cam); }),
                ("rozdzielczość 3D 77 % (" + HdLook.Upscaler + ")", () => { Settings.RenderScale = 2; HdLook.Camera(cam); }, () => { Settings.RenderScale = Settings.PresetRenderScale(preset); Settings.Apply(cam); HdLook.Camera(cam); }),
                ("rozdzielczość 3D 58 % (" + HdLook.Upscaler + ")", () => { Settings.RenderScale = 4; HdLook.Camera(cam); }, () => { Settings.RenderScale = Settings.PresetRenderScale(preset); Settings.Apply(cam); HdLook.Camera(cam); }),
                ("teren: bez rzucania cieni", () => { foreach (var t in terrains) t.shadowCastingMode = ShadowCastingMode.Off; }, () => { foreach (var t in terrains) t.shadowCastingMode = ShadowCastingMode.On; }),
                ("teren: prosty materiał HDRP/Lit (koszt shadera)", () => { foreach (var t in terrains) { terrainMats[t] = t.sharedMaterial; t.sharedMaterial = PlainLit(); } }, () => { foreach (var t in terrains) if (terrainMats.TryGetValue(t, out var m)) t.sharedMaterial = m; }),
                ("7 wędkarzy wyłączonych (bez animacji)", () => anglers?.gameObject.SetActive(false), () => anglers?.gameObject.SetActive(true)),
            };
            if (Settings.FogQuality >= 2 || Settings.Quality >= 4)
                steps.AddRange(new (string, Action, Action)[]
                {
                    ("mgła: jakość jak na Wysokiej (1)", () => { Settings.FogQuality = 1; Reapply(); PerfLog("fog " + PerfFogState()); }, () => { Settings.Quality = preset; Reapply(); }),
                    ("mgła: jakość jak na Ultra (2)", () => { Settings.FogQuality = 2; Reapply(); PerfLog("fog " + PerfFogState()); }, () => { Settings.Quality = preset; Reapply(); }),
                    ("mgła: odszumianie tylko gaussowskie", () => HdLook.Fog.denoisingMode.Override(FogDenoisingMode.Gaussian), () => Reapply()),
                    ("mgła: bez odszumiania", () => HdLook.Fog.denoisingMode.Override(FogDenoisingMode.None), () => Reapply()),
                    ("mgła: zasięg wolumetryczny 64 m", () => HdLook.Fog.depthExtent.Override(64f), () => Reapply()),
                    ("mgła: tylko światło kierunkowe", () => HdLook.Fog.directionalLightsOnly.Override(true), () => { HdLook.Fog.directionalLightsOnly.Override(false); Reapply(); }),
                    ("chmury: kroki jak Ultra (64/8)", () => { Settings.Clouds = 2; Reapply(); }, () => { Settings.Quality = preset; Reapply(); }),
                    ("AO: wysoka zamiast maksymalnej", () => { Settings.AO = Mathf.Min(Settings.AO, 2); Reapply(); }, () => { Settings.Quality = preset; Reapply(); }),
                    ("SSGI: normalne zamiast wysokiego", () => { Settings.GI = Mathf.Min(Settings.GI, 1); Reapply(); }, () => { Settings.Quality = preset; Reapply(); }),
                    ("cienie: zasięg 160 m (jak Ultra)", () => { Settings.Shadows = Mathf.Min(Settings.Shadows, 4); Reapply(); }, () => { Settings.Quality = preset; Reapply(); }),
                    ("odbicia: jak Ultra (3)", () => { Settings.Reflections = Mathf.Min(Settings.Reflections, 3); Reapply(); }, () => { Settings.Quality = preset; Reapply(); }),
                    ("TAA jakość średnia", () => hd.TAAQuality = HDAdditionalCameraData.TAAQualityLevel.Medium, () => Reapply()),
                });
            // last: HDRP keeps the other grid's buffers pooled after the switch back (the baselines after it ran 4-9 ms
            // slower on Fotorealistyczna in the first run)
            steps.Add(("mgła: siatka wokseli z rozdzielczości ekranu (jak 0.22.3)", () => { HdLook.FogGridFromScreen = true; Reapply(); PerfLog("fog " + PerfFogState()); }, () => { HdLook.FogGridFromScreen = false; Reapply(); }));
            PerfLog($"fog {Settings.QualityNames[preset]}: {PerfFogState()}");
            md.AppendLine($"## A/B: {Settings.QualityNames[preset]}, {PerfRes}, widok: {viewName}");
            md.AppendLine();
            md.AppendLine("Każdy element wyłączony osobno; różnica do pomiaru bazowego (średnia z pomiarów bazowych przed i po). Ujemna = tyle ms oszczędza wyłączenie.");
            md.AppendLine();
            md.AppendLine("| Wyłączone | klatka ms | Δ klatka | GPU ms | Δ GPU | CPU main | Δ CPU | batches | trójkąty |");
            md.AppendLine("|---|---|---|---|---|---|---|---|---|");
            PerfSample base0 = default;
            yield return PerfMeasure(frames, 30, r => base0 = r);
            PerfLog($"ab {Settings.QualityNames[preset]} {viewName} baseline: {base0}; {PerfUpscale(cam)}; fog {PerfFogState()}");
            md.AppendLine($"| (nic: pomiar bazowy) | {base0.Avg:0.00} | | {base0.Gpu:0.00} | | {base0.CpuMain:0.00} | | {base0.Batches:0} | {base0.Tris / 1e6:0.00} M |");
            var baseRuns = new List<PerfSample> { base0 };
            PerfSample prevBase = base0;
            // FISHSIM_PERF_AB_ONLY: only the steps whose names hold one of these comma-separated pieces
            string[]? only = Environment.GetEnvironmentVariable("FISHSIM_PERF_AB_ONLY") is { Length: > 0 } o ? o.Split(',') : null;
            bool paired = Environment.GetEnvironmentVariable("FISHSIM_PERF_AB_PAIRED") == "1";
            for (int k = 0; k < steps.Count; k++)
            {
                var (name, on, off) = steps[k];
                if (name.StartsWith("SSGI") && Settings.GI == 0)
                    continue;
                if (only != null && !only.Any(piece => name.Contains(piece)))
                    continue;
                // paired (FISHSIM_PERF_AB_PAIRED=1): a baseline right before and right after each step (the card's clock
                // wandered by up to 8 ms over a run on Fotorealistyczna)
                PerfSample pre = default;
                if (paired)
                {
                    yield return PerfMeasure(frames / 2, 30, r => pre = r);
                    baseRuns.Add(pre);
                }
                PerfSample s = default;
                bool failed = false;
                try
                {
                    on();
                }
                catch (Exception e)
                {
                    PerfLog($"ab {name}: {e.GetType().Name} {e.Message}");
                    failed = true;
                }
                if (!failed)
                    yield return PerfMeasure(frames, 45, r => s = r);
                if (!failed && name.StartsWith("rozdzielczość 3D"))
                    PerfLog($"ab {name}: {PerfUpscale(cam)}");
                // an optimisation's switch ("... jak 0.22.3"): the same view with the old way and, after it is restored,
                // with the new one, for a picture-by-picture comparison
                bool compare = !failed && (name.Contains("jak 0.22.3") || name.Contains("porównanie"));
                if (compare)
                {
                    yield return new WaitForEndOfFrame();
                    var shotOld = ScreenCapture.CaptureScreenshotAsTexture();
                    SaveFull(shotOld, $"perf_ab_{PerfRes}_{preset}_{Ascii(viewName)}_{k}_{(name.Contains("porównanie") ? "eksperyment" : "stary")}");
                    Destroy(shotOld);
                }
                try
                {
                    off();
                }
                catch (Exception e)
                {
                    PerfLog($"ab {name} (restore): {e.GetType().Name} {e.Message}");
                }
                if (failed)
                    continue;
                if (name.StartsWith("rozdzielczość 3D"))
                {
                    yield return null;
                    yield return null;
                    PerfLog($"ab {name} restored: {PerfUpscale(cam)}; fog {PerfFogState()}");
                }
                if (compare)
                {
                    for (int i = 0; i < 10; i++)
                        yield return null;
                    yield return new WaitForEndOfFrame();
                    var shotNew = ScreenCapture.CaptureScreenshotAsTexture();
                    SaveFull(shotNew, $"perf_ab_{PerfRes}_{preset}_{Ascii(viewName)}_{k}_{(name.Contains("porównanie") ? "obecny" : "nowy")}");
                    Destroy(shotNew);
                }
                // the baseline again every few steps (the times wander as the card warms up)
                if (paired)
                {
                    PerfSample post = default;
                    for (int i = 0; i < 20; i++)
                        yield return null;
                    yield return PerfMeasure(frames / 2, 30, r => post = r);
                    baseRuns.Add(post);
                    prevBase = new PerfSample { Avg = (pre.Avg + post.Avg) * 0.5f, Gpu = (pre.Gpu + post.Gpu) * 0.5f, CpuMain = (pre.CpuMain + post.CpuMain) * 0.5f };
                    base0 = prevBase;
                }
                else if (k % 4 == 3 || k == steps.Count - 1)
                {
                    PerfSample b = default;
                    yield return PerfMeasure(frames, 45, r => b = r);
                    baseRuns.Add(b);
                    PerfLog($"ab {Settings.QualityNames[preset]} baseline again: {b}");
                    prevBase = b;
                }
                else
                    for (int i = 0; i < 20; i++)
                        yield return null;
                float bAvg = (prevBase.Avg + base0.Avg) * 0.5f, bGpu = (prevBase.Gpu + base0.Gpu) * 0.5f, bCpu = (prevBase.CpuMain + base0.CpuMain) * 0.5f;
                PerfLog($"ab {Settings.QualityNames[preset]} {viewName} {name}: {s}; d frame {s.Avg - bAvg:+0.00;-0.00} ms, d GPU {s.Gpu - bGpu:+0.00;-0.00} ms");
                md.AppendLine($"| {name} | {s.Avg:0.00} | {s.Avg - bAvg:+0.00;-0.00} | {s.Gpu:0.00} | {s.Gpu - bGpu:+0.00;-0.00} | {s.CpuMain:0.00} | {s.CpuMain - bCpu:+0.00;-0.00} | {s.Batches:0} | {s.Tris / 1e6:0.00} M |");
            }
            md.AppendLine();
            md.AppendLine($"Pomiary bazowe w trakcie: {string.Join(", ", baseRuns.Select(b => $"{b.Avg:0.0} ms / GPU {b.Gpu:0.0}"))}");
            md.AppendLine();
            Settings.Quality = preset;
            Settings.RenderScale = Settings.PresetRenderScale(preset);
            Reapply();
        }

        /// <summary>
        /// Pictures for judging a change by eye (FISHSIM_PERF_COMPARE=dlss,dlss77,fog,shadow2048,stagger,mirror): the same
        /// view with the change and without, a still after it settles and a run of 10 frames as the view turns 0.5 degree
        /// a frame (TAA and DLSS ghosting, fog and shadow noise show only in motion), and the frame time of each.
        /// </summary>
        private IEnumerator PerfCompare(int preset, string[] names, string viewName, Vector3 at, float yaw, float pitch, bool rod)
        {
            var cam = Player.Camera;
            var sunHd = RenderSettings.sun != null ? HdLook.Light(RenderSettings.sun) : null;
            int sunRes = Settings.ShadowResolution;
            var keepStagger = HdLook.StaggerOverride;
            // the clock stands still (the sun's shadows moved by 3 game minutes between "a" and "b")
            float keepScale = Day.TimeScale;
            Day.TimeScale = 0f;
            // FISHSIM_PERF_FREEZE=1: the whole world stands (Time.timeScale 0: clouds, waves, grass and leaves, the water's
            // ripples) and the wind is 0, so "a" and "b" are the same frame and differ only by the change
            bool freeze = Environment.GetEnvironmentVariable("FISHSIM_PERF_FREEZE") == "1";
            float keepTime = Time.timeScale, keepWind = Day.Wind, keepSlices = HdLook.FotoSliceShare;
            // FISHSIM_PERF_UNFROZEN: comparisons run with the world moving (the cascades drawn every other frame show only then)
            string[] thawed = (Environment.GetEnvironmentVariable("FISHSIM_PERF_UNFROZEN") ?? "").Split(',');
            if (freeze)
            {
                Day.SetWindForTest(0f);
                Time.timeScale = 0f;
            }
            var probe = FindFirstObjectByType<PlanarReflectionProbe>();
            bool keepFog = HdLook.FotoFogLight, keepMirror = WaterLook.MirrorFull;
            void Reapply()
            {
                Settings.Apply(cam);
                HdLook.Camera(cam);
                PerfDay();
            }
            foreach (string name in names)
            {
                // the old way ("a") and the new or the change ("b")
                (Action Old, Action New)? change = name switch
                {
                    "dlss" => (() => { Settings.RenderScale = 0; HdLook.Camera(cam); }, () => { Settings.RenderScale = 3; HdLook.Camera(cam); }),
                    "dlss77" => (() => { Settings.RenderScale = 0; HdLook.Camera(cam); }, () => { Settings.RenderScale = 2; HdLook.Camera(cam); }),
                    "dlss58" => (() => { Settings.RenderScale = 0; HdLook.Camera(cam); }, () => { Settings.RenderScale = 4; HdLook.Camera(cam); }),
                    "fog" => (() => Reapply(), () => HdLook.Fog.denoisingMode.Override(FogDenoisingMode.Gaussian)),
                    "shadow2048" => (() => sunHd?.SetShadowResolution(Mathf.Max(sunRes, 1)), () => sunHd?.SetShadowResolution(2048)),
                    "stagger" => (() => HdLook.StaggerOverride = false, () => HdLook.StaggerOverride = true),
                    "mirror" => (() => Forest.MirrorLite = false, () => Forest.MirrorLite = true),
                    // the fog's grid with fewer slices along the view (the depth's voxels longer, the screen grid kept)
                    "fogslices" => (() => Reapply(), () => FogSlices(0.6f)),
                    // the screen-space GI at half resolution, with fewer ray steps; the ambient occlusion at half resolution
                    // the noise floor: twice the same settings (what differs between two captures of one frozen frame)
                    "same" => (() => { Reapply(); HdLook.Ssgi.fullResolutionSS.Override(true); }, () => { Reapply(); HdLook.Ssgi.fullResolutionSS.Override(true); }),
                    "ssgihalf" => (() => { Reapply(); HdLook.Ssgi.fullResolutionSS.Override(true); }, () => { Reapply(); HdLook.Ssgi.fullResolutionSS.Override(false); }),
                    "ssgisteps" => (() => Reapply(), () => HdLook.Ssgi.maxRaySteps = 32),
                    "aohalf" => (() => Reapply(), () => HdLook.Ao.fullResolution = false),
                    "aosteps" => (() => Reapply(), () => HdLook.Ao.stepCount = 16),
                    // round 3: what the land view's frame is made of (upper bounds: the part switched off) and the candidates
                    "ssroff" => (() => Reapply(), () => HdLook.Ssr.active = false),
                    "contactoff" => (() => Reapply(), () => HdLook.Contact.enable.Override(false)),
                    "volfogoff" => (() => Reapply(), () => HdLook.Fog.enableVolumetricFog.Override(false)),
                    "shforest" => (() => Forest.DebugNoShadows = false, () => Forest.DebugNoShadows = true),
                    _ when name.StartsWith("shk:") => (() => Forest.DebugNoShadowKey = null, () => Forest.DebugNoShadowKey = name.Substring(4)),
                    "same2" => (() => Reapply(), () => Reapply()),
                    // round 3 together: round 2's Fotorealistyczna ("a") and with round 3's three changes ("b")
                    "final3" => (() => { HdLook.StaggerSecondOverride = false; HdLook.FotoSliceShare = 0.6f; Reapply(); },
                        () => { HdLook.StaggerSecondOverride = null; HdLook.FotoSliceShare = keepSlices; Reapply(); }),
                    "fogslices75" => (() => Reapply(), () => FogSlices(0.75f)),
                    "shpeople" => (() => ShadowsBack(), () => ShadowsOff(r => r.transform.root.name == "People")),
                    "shprops" => (() => ShadowsBack(), () => ShadowsOff(r => r.transform.root.name is "Village" or "Camp")),
                    "shterrain" => (() => ShadowsBack(), () => ShadowsOff(r => r.transform.root.name == "World")),
                    "prepass" => (() => CamFrame(cam, FrameSettingsField.DepthPrepassWithDeferredRendering, null),
                        () => CamFrame(cam, FrameSettingsField.DepthPrepassWithDeferredRendering, !CamFrameOn(cam, FrameSettingsField.DepthPrepassWithDeferredRendering))),
                    "stagger1" => (() => HdLook.StaggerSecondOverride = false, () => HdLook.StaggerSecondOverride = true),
                    "lightao" => (() => Reapply(), () => { HdLook.Ao.fullResolution = false; HdLook.Ssgi.maxRaySteps = 32; }),
                    // Fotorealistyczna as 0.22.3 had it (native, the fog's "Both" with every slice, the 2048 mirror) and as now
                    "final" => (() => { HdLook.FotoFogLight = false; WaterLook.MirrorFull = true; Settings.RenderScale = 0; Reapply(); },
                        () => { HdLook.FotoFogLight = keepFog; WaterLook.MirrorFull = keepMirror; Settings.RenderScale = Settings.PresetRenderScale(preset); Reapply(); }),
                    // the lake mirror at 1024 (as on Ultra) and without the volumetric fog in the mirrored view
                    "mirror1024" => (() => ProbeRes(probe, null), () => ProbeRes(probe, PlanarReflectionAtlasResolution.Resolution1024)),
                    "mirrorfog" => (() => ProbeFrame(probe, FrameSettingsField.Volumetrics, null), () => ProbeFrame(probe, FrameSettingsField.Volumetrics, false)),
                    // what the steps give together: DLSS Quality with the Gaussian fog, then also the 2048 shadow map
                    "dlssfog" => (() => { Settings.RenderScale = 0; Reapply(); },
                        () => { Settings.RenderScale = 3; HdLook.Camera(cam); HdLook.Fog.denoisingMode.Override(FogDenoisingMode.Gaussian); }),
                    "dlssslices" => (() => { Settings.RenderScale = 0; Reapply(); },
                        () => { Settings.RenderScale = 3; HdLook.Camera(cam); FogSlices(0.6f); }),
                    "all" => (() => { Settings.RenderScale = 0; Reapply(); sunHd?.SetShadowResolution(Mathf.Max(sunRes, 1)); },
                        () => { Settings.RenderScale = 3; HdLook.Camera(cam); HdLook.Fog.denoisingMode.Override(FogDenoisingMode.Gaussian); sunHd?.SetShadowResolution(2048); }),
                    _ => null,
                };
                if (change == null)
                    continue;
                if (freeze)
                {
                    bool thaw = thawed.Contains(name);
                    Day.SetWindForTest(thaw ? keepWind : 0f);
                    Time.timeScale = thaw ? keepTime : 0f;
                }
                for (int pass = 0; pass < 2; pass++)
                {
                    if (pass == 0)
                        change.Value.Old();
                    else
                        change.Value.New();
                    PerfPlace(at, yaw, pitch, rod);
                    PerfDay();
                    for (int i = 0; i < 120; i++)
                        yield return null;
                    PerfSample s = default;
                    yield return PerfMeasure(120, 10, r => s = r);
                    string tag = $"cmp_{PerfRes}_{preset}_{Ascii(viewName)}_{name.Replace(":", "_").Replace("/", "")}_{(pass == 0 ? "a" : "b")}";
                    yield return new WaitForEndOfFrame();
                    var still = ScreenCapture.CaptureScreenshotAsTexture();
                    SaveFull(still, tag);
                    Destroy(still);
                    for (int f = 0; f < 10; f++)
                    {
                        Player.Look(yaw + 0.5f * (f + 1), pitch);
                        yield return new WaitForEndOfFrame();
                        var shot = ScreenCapture.CaptureScreenshotAsTexture();
                        SaveFull(shot, $"{tag}_ruch{f}");
                        Destroy(shot);
                    }
                    if (name == "prepass")
                        PerfLog($"compare {name} {(pass == 0 ? "old" : "new")}: depth prepass with deferred {CamFrameOn(cam, FrameSettingsField.DepthPrepassWithDeferredRendering)}");
                    PerfLog($"compare {Settings.QualityNames[preset]} / {viewName} {name} {(pass == 0 ? "old" : "new")}: {s}" + (name.StartsWith("dlss") ? "; " + PerfUpscale(cam) : ""));
                }
                HdLook.StaggerOverride = keepStagger;
                HdLook.StaggerSecondOverride = null;
                Forest.DebugNoShadows = false;
                Forest.DebugNoShadowKey = null;
                HdLook.FotoSliceShare = keepSlices;
                ShadowsBack();
                CamFrame(cam, FrameSettingsField.DepthPrepassWithDeferredRendering, null);
                Forest.MirrorLite = true;
                ProbeRes(probe, null);
                ProbeFrame(probe, FrameSettingsField.Volumetrics, null);
                HdLook.FotoFogLight = keepFog;
                WaterLook.MirrorFull = keepMirror;
                Settings.Quality = preset;
                Settings.RenderScale = Settings.PresetRenderScale(preset);
                Reapply();
            }
            HdLook.StaggerOverride = keepStagger;
            Forest.MirrorLite = true;
            Settings.Quality = preset;
            Settings.RenderScale = Settings.PresetRenderScale(preset);
            Reapply();
            Day.TimeScale = keepScale;
            Time.timeScale = keepTime;
        }

        /// <summary>The volumetric fog's slices along the view times <paramref name="share"/> (the grid set by hand).</summary>
        private void FogSlices(float share)
        {
            var fog = HdLook.Fog;
            int slices = fog.volumeSliceCount.value;
            if (fog.fogControlMode != FogControl.Manual)
            {
                // Balance: HDRP's own formula for the slices (HDRenderPipeline.ComputeVolumetricFogSliceCountAndScreenFraction)
                const float minPercent = 6.25f, maxPercent = 50f;
                float budget = fog.volumetricFogBudget, ratio = fog.resolutionDepthRatio;
                fog.screenResolutionPercentage.Override(Mathf.Lerp(minPercent, (1f - ratio) * (maxPercent - minPercent) + minPercent, budget));
                slices = (int)Mathf.Lerp(1f, Mathf.Max(1f, ratio * 512f), budget);
                fog.quality.Override(3);
                fog.fogControlMode = FogControl.Manual;
            }
            fog.volumeSliceCount.Override(Mathf.Max(16, Mathf.RoundToInt(slices * share)));
            PerfLog($"fog grid: {fog.screenResolutionPercentage.value:0.0} % of the screen, {fog.volumeSliceCount.value} slices (were {slices})");
        }

        private readonly List<(Renderer R, ShadowCastingMode Mode)> _shadowKeep = new();

        /// <summary>Round 3: the renderers chosen stop casting shadows (ShadowsBack restores them).</summary>
        private void ShadowsOff(Func<Renderer, bool> which)
        {
            int n = 0;
            foreach (var r in FindObjectsByType<Renderer>(FindObjectsSortMode.None))
                if (r.shadowCastingMode != ShadowCastingMode.Off && which(r))
                {
                    _shadowKeep.Add((r, r.shadowCastingMode));
                    r.shadowCastingMode = ShadowCastingMode.Off;
                    n++;
                }
            PerfLog($"shadows off on {n} renderers");
        }

        private void ShadowsBack()
        {
            foreach (var (r, mode) in _shadowKeep)
                if (r != null)
                    r.shadowCastingMode = mode;
            _shadowKeep.Clear();
        }

        private static readonly Dictionary<FrameSettingsField, (bool Custom, bool Overridden, bool On)> _camFrameKeep = new();

        /// <summary>Round 3: a frame setting of the main camera on/off, or back to the game's own (null).</summary>
        private static void CamFrame(UnityEngine.Camera cam, FrameSettingsField field, bool? on)
        {
            if (!cam.TryGetComponent<HDAdditionalCameraData>(out var hd))
                return;
            if (!_camFrameKeep.ContainsKey(field))
            {
                if (!on.HasValue)
                    return;
                _camFrameKeep[field] = (hd.customRenderingSettings, hd.renderingPathCustomFrameSettingsOverrideMask.mask[(uint)field],
                    hd.renderingPathCustomFrameSettings.IsEnabled(field));
            }
            var keep = _camFrameKeep[field];
            var mask = hd.renderingPathCustomFrameSettingsOverrideMask;
            mask.mask[(uint)field] = on.HasValue || keep.Overridden;
            hd.renderingPathCustomFrameSettingsOverrideMask = mask;
            hd.renderingPathCustomFrameSettings.SetEnabled(field, on ?? keep.On);
            hd.customRenderingSettings = on.HasValue || keep.Custom;
            if (!on.HasValue)
                _camFrameKeep.Remove(field);
        }

        private static bool CamFrameOn(UnityEngine.Camera cam, FrameSettingsField field) =>
            HDCamera.GetOrCreate(cam).frameSettings.IsEnabled(field);

        /// <summary>A frame setting of the lake's mirror on (true), off (false) or back to the game's own (null).</summary>
        private static void ProbeFrame(PlanarReflectionProbe? probe, FrameSettingsField field, bool? on)
        {
            if (probe == null)
                return;
            if (!_probeFrameKeep.ContainsKey(field))
                _probeFrameKeep[field] = (probe.frameSettingsOverrideMask.mask[(uint)field], probe.frameSettings.IsEnabled(field));
            var keep = _probeFrameKeep[field];
            probe.frameSettingsOverrideMask.mask[(uint)field] = on.HasValue || keep.Overridden;
            probe.frameSettings.SetEnabled(field, on ?? keep.On);
        }

        private static readonly Dictionary<FrameSettingsField, (bool Overridden, bool On)> _probeFrameKeep = new();
        private static PlanarReflectionAtlasResolution? _probeResKeep;

        /// <summary>The lake mirror's resolution (null: back to the game's own).</summary>
        private static void ProbeRes(PlanarReflectionProbe? probe, PlanarReflectionAtlasResolution? res)
        {
            if (probe == null)
                return;
            ref var rs = ref probe.settingsRaw;
            _probeResKeep ??= rs.resolutionScalable.@override;
            rs.resolutionScalable.@override = res ?? _probeResKeep.Value;
        }

        private static Material? _plainLit;

        /// <summary>A plain grey HDRP/Lit material (the A/B's cheap ground: what the ground's own shader costs).</summary>
        private static Material PlainLit()
        {
            if (_plainLit == null)
            {
                _plainLit = new Material(Shader.Find("HDRP/Lit")) { name = "PerfPlainLit" };
                _plainLit.SetColor("_BaseColor", new Color(0.35f, 0.33f, 0.28f));
            }
            return _plainLit;
        }

        /// <summary>What the camera really renders at: HDRP's render size, the dynamic resolution scale, and which upscaler
        /// it ran (DLSS / FSR 2 flags on the camera's data).</summary>
        private static string PerfUpscale(Camera cam)
        {
            try
            {
                var hdCam = HDCamera.GetOrCreate(cam);
                var hd = cam.GetComponent<HDAdditionalCameraData>();
                bool Flag(string field) => typeof(HDAdditionalCameraData).GetField(field, System.Reflection.BindingFlags.Instance | System.Reflection.BindingFlags.NonPublic | System.Reflection.BindingFlags.Public)?.GetValue(hd) is true;
                return $"render {hdCam.actualWidth}x{hdCam.actualHeight} of {cam.pixelWidth}x{cam.pixelHeight}, scale {DynamicResolutionHandler.instance.GetCurrentScale():0.000}, " +
                       $"allow {hd.allowDynamicResolution}, DLSS detected {HDDynamicResolutionPlatformCapabilities.DLSSDetected}, camera DLSS {Flag("cameraCanRenderDLSS")}, FSR2 {Flag("cameraCanRenderFSR2")}, " +
                       $"DLSS quality {hd.deepLearningSuperSamplingQuality}, filter {DynamicResolutionHandler.instance.filter}, hw {DynamicResolutionHandler.instance.HardwareDynamicResIsEnabled()}";
            }
            catch (Exception e)
            {
                return "? " + e.Message;
            }
        }

        /// <summary>The volumetric fog as the camera's volume stack really has it (the profile's values only count where
        /// their override is on) and the voxel grid it makes at this screen size.</summary>
        private string PerfFogState()
        {
            try
            {
                var cam = Player.Camera;
                var hd = cam.GetComponent<HDAdditionalCameraData>();
                var stack = VolumeManager.instance.CreateStack();
                VolumeManager.instance.Update(stack, cam.transform, hd != null ? hd.volumeLayerMask : (LayerMask)~0);
                var fog = stack.GetComponent<Fog>();
                float ratio = fog.resolutionDepthRatio, budget = fog.volumetricFogBudget;
                float maxSs = (1f - ratio) * (50f - 6.25f) + 6.25f;
                float ss = fog.fogControlMode == FogControl.Balance ? Mathf.Lerp(6.25f, maxSs, budget) : fog.screenResolutionPercentage.value;
                int slices = fog.fogControlMode == FogControl.Balance ? (int)Mathf.Lerp(1f, Mathf.Max(1f, ratio * 512f), budget) : fog.volumeSliceCount.value;
                int w = Mathf.RoundToInt(Screen.width * ss * 0.01f), h = Mathf.RoundToInt(Screen.height * ss * 0.01f);
                string state = $"volumetric {fog.enableVolumetricFog.value}, quality {fog.quality.value}, mode {fog.fogControlMode}, budget {budget:0.000}, ratio {ratio:0.000}, " +
                               $"depth extent {fog.depthExtent.value:0}, denoise {fog.denoisingMode.value}, directional only {fog.directionalLightsOnly.value} -> {w}x{h}x{slices} = {w * (long)h * slices / 1e6:0.0} M voxels" +
                               $" (profile budget {HdLook.Fog.volumetricFogBudget:0.00}, override {HdLook.Fog.volumetricFogBudgetOverrideState})";
                VolumeManager.instance.DestroyStack(stack);
                return state;
            }
            catch (Exception e)
            {
                return "? " + e.Message;
            }
        }

        // ------------------------------------------------------------------ what the camera draws

        /// <summary>The renderers seen this frame (by any camera, the shadow maps' too) by their owner, with the triangles
        /// of the mesh each draws (its LOD's), and the forest's instanced batches.</summary>
        private void PerfCensus(string what)
        {
            var seen = new Dictionary<string, (int Count, long Tris, int Shadow)>();
            long total = 0;
            void Add(Renderer r, Mesh? mesh)
            {
                if (mesh == null || !r.enabled || !r.isVisible)
                    return;
                long t = 0;
                for (int sm = 0; sm < mesh.subMeshCount; sm++)
                    t += mesh.GetIndexCount(sm) / 3;
                var tr = r.transform;
                string root = tr.root.name;
                // one level under the root (the building, the angler, the prop) names the owner
                var under = tr;
                while (under.parent != null && under.parent != tr.root)
                    under = under.parent;
                string key = root + "/" + (under == tr.root ? r.name : under.name);
                if (key.Length > 70)
                    key = key.Substring(0, 70);
                seen.TryGetValue(key, out var v);
                seen[key] = (v.Count + 1, v.Tris + t, v.Shadow + (r.shadowCastingMode != ShadowCastingMode.Off ? 1 : 0));
                total += t;
            }
            foreach (var r in FindObjectsByType<MeshRenderer>(FindObjectsSortMode.None))
                Add(r, r.TryGetComponent<MeshFilter>(out var mf) ? mf.sharedMesh : null);
            foreach (var r in FindObjectsByType<SkinnedMeshRenderer>(FindObjectsSortMode.None))
                Add(r, r.sharedMesh);
            _perfMd.AppendLine($"### Co jest rysowane: {what} ({PerfRes})");
            _perfMd.AppendLine();
            _perfMd.AppendLine($"Renderery widoczne w tej klatce (dla dowolnej kamery i cieni): {total / 1e6:0.00} M trójkątów jednej siatki (bez instancji lasu). Największe:");
            _perfMd.AppendLine();
            _perfMd.AppendLine("| Właściciel | renderery | trójkąty | rzucają cień |");
            _perfMd.AppendLine("|---|---|---|---|");
            foreach (var (key, v) in seen.OrderByDescending(kv => kv.Value.Tris).Take(25))
            {
                _perfMd.AppendLine($"| {key} | {v.Count} | {v.Tris / 1e6:0.000} M | {v.Shadow} |");
                PerfLog($"census {what}: {key} {v.Count} renderers, {v.Tris / 1e6:0.000} M tris, {v.Shadow} shadow");
            }
            _perfMd.AppendLine();
            int point = 0, pointVol = 0, pointShadow = 0, dir = 0;
            foreach (var l in FindObjectsByType<Light>(FindObjectsSortMode.None))
            {
                if (!l.isActiveAndEnabled)
                    continue;
                if (l.type == LightType.Directional) { dir++; continue; }
                point++;
                var ld = l.GetComponent<HDAdditionalLightData>();
                if (ld != null && ld.affectsVolumetric) pointVol++;
                if (l.shadows != LightShadows.None) pointShadow++;
            }
            _perfMd.AppendLine($"Światła włączone: kierunkowe {dir}, punktowe/reflektory {point} (z mgłą wolumetryczną {pointVol}, z cieniem {pointShadow}).");
            _perfMd.AppendLine();
            var look = FindFirstObjectByType<WaterLook>();
            PerfLog($"lights {what}: directional {dir}, local {point} (volumetric {pointVol}, shadows {pointShadow}); lake mirror drawn {look?.MirrorLive} (water seen {look?.SeenWater})");
            _perfMd.AppendLine($"Lustro jeziora rysowane w tej klatce: {(look == null ? "?" : look.MirrorLive ? "tak" : "nie (żadnej wody w kadrze)")}.");
            _perfMd.AppendLine();
            _perfMd.AppendLine($"Wszystkie grupy: {seen.Count}; skinned widocznych: {FindObjectsByType<SkinnedMeshRenderer>(FindObjectsSortMode.None).Count(r => r.isVisible)}");
            _perfMd.AppendLine();
        }

        // ------------------------------------------------------------------ memory

        private void PerfMemory(int preset)
        {
            var byFormat = new Dictionary<string, (int Count, long Bytes)>();
            var byKind = new Dictionary<string, (int Count, long Bytes)>();
            var all = new List<(string Name, long Bytes, string What)>();
            long total = 0;
            foreach (var t in Resources.FindObjectsOfTypeAll<Texture>())
            {
                long bytes = TextureBytes(t);
                if (bytes <= 0)
                    continue;
                total += bytes;
                string format = t is RenderTexture rt ? "RT " + rt.graphicsFormat : t.graphicsFormat.ToString();
                byFormat.TryGetValue(format, out var v);
                byFormat[format] = (v.Count + 1, v.Bytes + bytes);
                string kind = t is RenderTexture ? "render targets"
                    : GraphicsFormatUtility.IsCompressedFormat(t.graphicsFormat) ? "compressed pictures"
                    : "uncompressed pictures";
                byKind.TryGetValue(kind, out var k);
                byKind[kind] = (k.Count + 1, k.Bytes + bytes);
                all.Add((t.name, bytes, $"{t.GetType().Name} {t.width}x{t.height} {format}{(t.mipmapCount > 1 ? $" mips {t.mipmapCount}" : "")}"));
            }
            long meshBytes = 0;
            int meshes = 0;
            var bigMeshes = new List<(string, long)>();
            foreach (var m in Resources.FindObjectsOfTypeAll<Mesh>())
            {
                long b = 0;
                for (int s = 0; s < m.vertexBufferCount; s++)
                    b += (long)m.vertexCount * m.GetVertexBufferStride(s);
                for (int s = 0; s < m.subMeshCount; s++)
                    b += (long)m.GetIndexCount(s) * (m.indexFormat == IndexFormat.UInt32 ? 4 : 2);
                meshBytes += b;
                meshes++;
                bigMeshes.Add((m.name, b));
            }
            string q = Settings.QualityNames[preset];
            PerfLog($"memory {q}: textures {total / 1048576.0:0} MB in {all.Count}, meshes {meshBytes / 1048576.0:0} MB in {meshes}; {VideoMemory.Describe()}");
            _perfMd.AppendLine($"## Pamięć: {q} ({PerfRes})");
            _perfMd.AppendLine();
            _perfMd.AppendLine($"{VideoMemory.Describe()}. Tekstury (szacunek z formatu i mipmap) {total / 1048576.0:0} MB w {all.Count}; siatki {meshBytes / 1048576.0:0} MB w {meshes}.");
            _perfMd.AppendLine();
            foreach (var (kind, v) in byKind.OrderByDescending(kv => kv.Value.Bytes))
                _perfMd.AppendLine($"- {kind}: {v.Bytes / 1048576.0:0} MB ({v.Count})");
            _perfMd.AppendLine();
            _perfMd.AppendLine("Formaty: " + string.Join(", ", byFormat.OrderByDescending(kv => kv.Value.Bytes).Take(14).Select(kv => $"{kv.Key} {kv.Value.Bytes / 1048576.0:0} MB ({kv.Value.Count})")));
            _perfMd.AppendLine();
            _perfMd.AppendLine("Największe tekstury: " + string.Join("; ", all.OrderByDescending(a => a.Bytes).Take(30).Select(a => $"{a.Name} {a.Bytes / 1048576.0:0.0} MB ({a.What})")));
            _perfMd.AppendLine();
            // the same picture many times over (each model copy's own): by name, size and format
            var groups = all.GroupBy(a => a.Name + " " + a.What).Select(g => (Key: g.Key, Count: g.Count(), Bytes: g.Sum(x => x.Bytes)))
                .OrderByDescending(g => g.Bytes).Take(40).ToList();
            _perfMd.AppendLine("Grupy (nazwa, rozmiar, format: ile kopii, razem): " + string.Join("; ", groups.Select(g => $"{g.Key}: {g.Count}x, {g.Bytes / 1048576.0:0} MB")));
            _perfMd.AppendLine();
            foreach (var g in groups)
                PerfLog($"texgroup {q}: {g.Key}: {g.Count}x, {g.Bytes / 1048576.0:0} MB");
            // which materials hold the biggest uncompressed pictures (whose they are)
            var owners = new Dictionary<Texture, string>();
            foreach (var r in Resources.FindObjectsOfTypeAll<Renderer>())
                foreach (var m in r.sharedMaterials)
                {
                    if (m == null)
                        continue;
                    foreach (int id in m.GetTexturePropertyNameIDs())
                        if (m.GetTexture(id) is { } tx && !owners.ContainsKey(tx))
                            owners[tx] = $"{r.transform.root.name}/{r.name} ({m.name})";
                }
            int shown = 0;
            foreach (var t in Resources.FindObjectsOfTypeAll<Texture2D>().OrderByDescending(t => TextureBytes(t)))
            {
                if (GraphicsFormatUtility.IsCompressedFormat(t.graphicsFormat) || shown >= 25)
                    continue;
                shown++;
                PerfLog($"texowner {q}: {t.name} {t.width}x{t.height} {t.graphicsFormat} readable {t.isReadable} -> {(owners.TryGetValue(t, out var o) ? o : "(no renderer)")}");
            }
            // by the name's prefix (factory:, model ids...): who owns the memory
            var byOwner = new Dictionary<string, (int, long)>();
            foreach (var (name, bytes, what) in all)
            {
                string owner = what.StartsWith("RenderTexture") ? "(render targets)" : name.Length == 0 ? "(no name)" : name.Split(':', '/', '_', ' ')[0];
                byOwner.TryGetValue(owner, out var o);
                byOwner[owner] = (o.Item1 + 1, o.Item2 + bytes);
            }
            _perfMd.AppendLine("Według nazwy: " + string.Join(", ", byOwner.OrderByDescending(kv => kv.Value.Item2).Take(24).Select(kv => $"{kv.Key} {kv.Value.Item2 / 1048576.0:0} MB ({kv.Value.Item1})")));
            _perfMd.AppendLine();
            _perfMd.AppendLine("Największe siatki: " + string.Join("; ", bigMeshes.OrderByDescending(m => m.Item2).Take(12).Select(m => $"{m.Item1} {m.Item2 / 1048576.0:0.0} MB")));
            _perfMd.AppendLine();
        }

        private static long TextureBytes(Texture t)
        {
            static long Chain(GraphicsFormat f, int w, int h, int mips)
            {
                if (f == GraphicsFormat.None)
                    return 0;
                long s = 0;
                for (int i = 0; i < Math.Max(1, mips); i++)
                    s += GraphicsFormatUtility.ComputeMipmapSize(Math.Max(1, w >> i), Math.Max(1, h >> i), f);
                return s;
            }
            try
            {
                switch (t)
                {
                    case RenderTexture rt:
                        if (!rt.IsCreated())
                            return 0;
                        long one = Chain(rt.graphicsFormat, rt.width, rt.height, rt.useMipMap ? rt.mipmapCount : 1);
                        int slices = rt.dimension == TextureDimension.Cube ? 6 : Math.Max(1, rt.volumeDepth);
                        long depth = rt.depthStencilFormat != GraphicsFormat.None ? (long)rt.width * rt.height * 4 : 0;
                        return one * slices * Math.Max(1, rt.antiAliasing) + depth * Math.Max(1, rt.antiAliasing);
                    case Texture2D t2:
                        return Chain(t2.graphicsFormat, t2.width, t2.height, t2.mipmapCount);
                    case Texture2DArray a:
                        return Chain(a.graphicsFormat, a.width, a.height, a.mipmapCount) * a.depth;
                    case Cubemap c:
                        return Chain(c.graphicsFormat, c.width, c.width, c.mipmapCount) * 6;
                    case CubemapArray ca:
                        return Chain(ca.graphicsFormat, ca.width, ca.width, ca.mipmapCount) * 6 * ca.cubemapCount;
                    case Texture3D t3:
                        return Chain(t3.graphicsFormat, t3.width, t3.height, t3.mipmapCount) * t3.depth;
                }
            }
            catch (Exception)
            {
                // a format GraphicsFormatUtility cannot size
            }
            return 0;
        }

        // ------------------------------------------------------------------ HDRP's passes (development builds)

        private sealed class PassTimes
        {
            public readonly List<(string Name, ProfilingSampler Sampler)> Samplers = new();
            public double[] Gpu = Array.Empty<double>(), Cpu = Array.Empty<double>();
            public int Frames;
        }

        private static List<(string, ProfilingSampler)>? _hdSamplers;

        private static List<(string, ProfilingSampler)> HdSamplers()
        {
            if (_hdSamplers != null)
                return _hdSamplers;
            _hdSamplers = new List<(string, ProfilingSampler)>();
            try
            {
                var get = typeof(ProfilingSampler).GetMethods().First(m => m.Name == "Get" && m.IsGenericMethodDefinition);
                foreach (var typeName in new[] { "UnityEngine.Rendering.HighDefinition.HDProfileId" })
                {
                    var idType = typeof(HDRenderPipeline).Assembly.GetType(typeName);
                    if (idType == null)
                        continue;
                    var typed = get.MakeGenericMethod(idType);
                    foreach (var v in Enum.GetValues(idType))
                        if (typed.Invoke(null, new[] { v }) is ProfilingSampler s)
                            _hdSamplers.Add((v.ToString(), s));
                }
            }
            catch (Exception e)
            {
                Debug.Log($"SMOKE perfhd: HDRP's samplers not found ({e.Message})");
            }
            return _hdSamplers;
        }

        private static PassTimes? PerfPassesBegin()
        {
            if (!Debug.isDebugBuild)
                return null;
            var p = new PassTimes();
            foreach (var (name, s) in HdSamplers())
            {
                s.enableRecording = true;
                p.Samplers.Add((name, s));
            }
            p.Gpu = new double[p.Samplers.Count];
            p.Cpu = new double[p.Samplers.Count];
            return p;
        }

        private static void PerfPassesTick(PassTimes? p)
        {
            if (p == null)
                return;
            for (int i = 0; i < p.Samplers.Count; i++)
            {
                p.Gpu[i] += p.Samplers[i].Sampler.gpuElapsedTime;
                p.Cpu[i] += p.Samplers[i].Sampler.cpuElapsedTime;
            }
            p.Frames++;
        }

        private void PerfPassesEnd(PassTimes? p, string what)
        {
            if (p == null || p.Frames == 0)
                return;
            var rows = new List<(string Name, double Gpu, double Cpu)>();
            for (int i = 0; i < p.Samplers.Count; i++)
            {
                p.Samplers[i].Sampler.enableRecording = false;
                double g = p.Gpu[i] / p.Frames, c = p.Cpu[i] / p.Frames;
                if (g > 0.05 || c > 0.1)
                    rows.Add((p.Samplers[i].Name, g, c));
            }
            _perfMd.AppendLine($"### Przebiegi HDRP na GPU: {what} ({PerfRes})");
            _perfMd.AppendLine();
            _perfMd.AppendLine("Czasy zagnieżdżone (np. cienie zawierają kaskady), więc nie sumują się do całej klatki.");
            _perfMd.AppendLine();
            _perfMd.AppendLine("| Przebieg | GPU ms | CPU ms |");
            _perfMd.AppendLine("|---|---|---|");
            foreach (var r in rows.OrderByDescending(r => r.Gpu).Take(45))
            {
                _perfMd.AppendLine($"| {r.Name} | {r.Gpu:0.00} | {r.Cpu:0.00} |");
                PerfLog($"pass {what}: {r.Name} GPU {r.Gpu:0.00} ms, CPU {r.Cpu:0.00} ms");
            }
            _perfMd.AppendLine();
        }

        // ------------------------------------------------------------------ CPU markers (development builds)

        private sealed class MarkerTimes
        {
            public readonly List<(string Name, ProfilerRecorder Rec)> Recs = new();
            public double[] Sum = Array.Empty<double>();
            public int Frames;
        }

        private static readonly string[] CpuMarkerPrefixes =
        {
            "PlayerLoop", "Update.", "PreLateUpdate.", "PostLateUpdate.", "FixedUpdate.", "PreUpdate.", "EarlyUpdate.",
            "Gfx.", "CullScriptable", "Culling", "GC.", "MeshSkinning", "Animator", "Physics.", "Director.", "Inl_HDRenderPipeline",
            "HDRenderPipeline", "RenderGraph", "SRPBatcher", "BatchRenderer", "Camera.", "GUI.", "UIEvents", "Canvas.",
        };

        private static MarkerTimes? PerfMarkersBegin()
        {
            if (!Debug.isDebugBuild)
                return null;
            var m = new MarkerTimes();
            var handles = new List<ProfilerRecorderHandle>();
            ProfilerRecorderHandle.GetAvailable(handles);
            foreach (var h in handles)
            {
                var d = ProfilerRecorderHandle.GetDescription(h);
                if (d.UnitType != ProfilerMarkerDataUnit.TimeNanoseconds)
                    continue;
                string name = d.Name;
                bool want = name.Contains("[Invoke]") || name.Contains("Coroutine");
                foreach (var p in CpuMarkerPrefixes)
                    want |= name.StartsWith(p, StringComparison.Ordinal);
                if (!want)
                    continue;
                m.Recs.Add((name, ProfilerRecorder.StartNew(d.Category, name)));
                if (m.Recs.Count >= 600)
                    break;
            }
            m.Sum = new double[m.Recs.Count];
            return m;
        }

        private static void PerfMarkersTick(MarkerTimes? m)
        {
            if (m == null)
                return;
            for (int i = 0; i < m.Recs.Count; i++)
                m.Sum[i] += m.Recs[i].Rec.LastValue * 1e-6;
            m.Frames++;
        }

        private void PerfMarkersEnd(MarkerTimes? m, string what)
        {
            if (m == null || m.Frames == 0)
                return;
            var rows = new List<(string, double)>();
            for (int i = 0; i < m.Recs.Count; i++)
            {
                double ms = m.Sum[i] / m.Frames;
                if (ms > 0.05)
                    rows.Add((m.Recs[i].Name, ms));
                m.Recs[i].Rec.Dispose();
            }
            _perfMd.AppendLine($"### CPU (wątek główny i renderujący, znaczniki): {what} ({PerfRes})");
            _perfMd.AppendLine();
            _perfMd.AppendLine("Czasy zagnieżdżone (PlayerLoop zawiera resztę).");
            _perfMd.AppendLine();
            _perfMd.AppendLine("| Znacznik | ms na klatkę |");
            _perfMd.AppendLine("|---|---|");
            foreach (var (name, ms) in rows.OrderByDescending(r => r.Item2).Take(60))
            {
                _perfMd.AppendLine($"| {name} | {ms:0.00} |");
                PerfLog($"cpu {what}: {name} {ms:0.00} ms");
            }
            _perfMd.AppendLine();
        }
    }
}

using System;
using System.Collections;
using System.Collections.Generic;
using FishingSim.Data;
using UnityEngine;

namespace FishingSim.Game
{
    /// <summary>
    /// FISHSIM_SMOKE_ONLY=gear (Project Precision in the shop, 2026-12-13): every rod and reel the shop sells, taken into
    /// the hands one by one in first person at a clear noon (the items' own models: AnglerMotion.ItemModels). For each:
    /// the model is a factory one and its file loads, its LODs (reels: the LODGroup's levels), its size (a rod from the
    /// butt to the tip against RodData.Length, a reel at its real size, scale 1), the crank on the LEFT as the angler
    /// sees it, and the grip (the right fingertips on the handle, the left pinch on the knob, in mm). The models no one
    /// holds are released after each item (ModelLibrary.Sweep), the memory logged every 20 items. Reels are tried on the
    /// starter rod, rods with the starter reel. SMOKE gear lines, gear_report.txt in FISHSIM_SMOKE_DIR, gear_1p_* pictures
    /// of the first three of each; FISHSIM_SMOKE_GEAR=rods|reels (both by default), FISHSIM_SMOKE_GEAR_MAX=N per kind,
    /// FISHSIM_SMOKE_GEAR_GRIP_MM (0.5): the grip's limit.
    /// </summary>
    public sealed partial class Smoke
    {
        private IEnumerator GearCheck()
        {
            string which = Environment.GetEnvironmentVariable("FISHSIM_SMOKE_GEAR") ?? "all";
            int max = int.TryParse(Environment.GetEnvironmentVariable("FISHSIM_SMOKE_GEAR_MAX"), out int m) ? Mathf.Max(1, m) : int.MaxValue;
            float gripLimit = float.TryParse(Environment.GetEnvironmentVariable("FISHSIM_SMOKE_GEAR_GRIP_MM"),
                System.Globalization.NumberStyles.Float, System.Globalization.CultureInfo.InvariantCulture, out float g) ? g : 0.5f;
            var report = new List<string>();
            int failed = 0, checkedItems = 0;
            GameRoot.HideHud = true;
            Day.SetWeatherNow(Core.Weather.Clear);
            Day.Hour = 12f;
            Day.Apply();
            Player.Place(Player.World.Lake.StartPoint, 180f);
            Player.Look(180f, 22f);
            AnglerMotion.ItemModels = true;
            string keepRod = Rod.Profile.Rod, keepReel = Rod.Profile.Reel;
            var keep = new HashSet<string>(StringComparer.Ordinal);
            long memoryStart = UnityEngine.Profiling.Profiler.GetTotalAllocatedMemoryLong();

            void Note(string line, bool bad)
            {
                Debug.Log((bad ? "SMOKE FAIL gear " : "SMOKE gear ") + line);
                report.Add((bad ? "FAIL " : "ok   ") + line);
                if (bad)
                    failed++;
            }

            var items = new List<(TackleItem Item, bool IsRod)>();
            if (which is "all" or "reels")
            {
                int n = 0;
                foreach (var reel in Tackle.Reels)
                    if (n++ < max)
                        items.Add((reel, false));
            }
            if (which is "all" or "rods")
            {
                int n = 0;
                foreach (var rod in Tackle.Rods)
                    if (n++ < max)
                        items.Add((rod, true));
            }
            int shotsRods = 0, shotsReels = 0;
            foreach (var (item, isRod) in items)
            {
                checkedItems++;
                Rod.Profile.Rod = isRod ? item.ItemId : StarterRod;
                Rod.Profile.Reel = isRod ? RetiredGear.StarterReel : item.ItemId;
                string modelId = isRod ? ShownGear.Rod((RodData)item) : ShownGear.Reel((ReelData)item);
                string own = isRod ? ((RodData)item).Model : ((ReelData)item).Model;
                if (!(isRod ? FactoryRod.Is(modelId) : FactoryReel.Is(modelId)) || modelId != own)
                {
                    Note($"{item.ItemId}: model {own} shown as {modelId} (not its own factory model)", true);
                    continue;
                }
                float until = Time.realtimeSinceStartup + 60f;
                ModelLibrary.Start(modelId);
                while (!ModelLibrary.Settled(modelId) && Time.realtimeSinceStartup < until)
                    yield return null;
                if (!ModelLibrary.Has(modelId))
                {
                    Note($"{item.ItemId}: {modelId} did not load", true);
                    continue;
                }
                // the other half of the pair (the starter's) too
                string other = isRod ? ShownGear.Reel(Tackle.Reel(Rod.Profile.Reel)) : ShownGear.Rod(Tackle.Rod(Rod.Profile.Rod));
                ModelLibrary.Start(other);
                while (!ModelLibrary.Settled(other) && Time.realtimeSinceStartup < until)
                    yield return null;
                Rod.ApplyTackle();
                while ((isRod ? Rod.ShownRodId : Rod.ShownReelId) != modelId && Time.realtimeSinceStartup < until)
                {
                    Rod.ApplyTackle();
                    yield return null;
                }
                // the hands settle on the new gear
                for (int i = 0; i < 24; i++)
                    yield return null;
                var parts = new List<string>();
                bool bad = false;
                if (isRod)
                {
                    var rod = (RodData)item;
                    float? butt = FactoryRod.ButtY(modelId);
                    float tip = Rod.TipRestLocal.y;
                    float length = butt is { } b ? tip - b : -1f;
                    float want = rod.Length > 0f ? rod.Length : Fishing.DefaultRodLength;
                    bool lengthOk = butt != null && Mathf.Abs(length - want) <= 0.03f;
                    parts.Add($"length {length:0.000} m (item {want:0.00}){(lengthOk ? "" : " WRONG")}");
                    bad |= !lengthOk;
                    int guides = CountNamed(Rod.Frame!, "LineGuidePoint");
                    parts.Add($"{guides} guide points");
                    bad |= guides < 3;
                    parts.Add(FactoryRod.GripPoint(modelId) != null && FactoryRod.ReelMount(modelId) != null ? "grip+seat points" : "NO grip/seat points");
                    bad |= FactoryRod.GripPoint(modelId) == null || FactoryRod.ReelMount(modelId) == null;
                    parts.Add($"triangles {Triangles(Rod.Frame!) - Triangles(Rod.ReelModelRoot)} (rig without the reel), LODs none (one mesh)");
                }
                else
                {
                    var root = Rod.ReelModelRoot;
                    var lod = root.GetComponentInChildren<LODGroup>();
                    int levels = lod != null ? lod.lodCount : 0;
                    parts.Add($"LODs {levels}");
                    bad |= levels < 2;
                    var model = root.childCount > 0 ? root.GetChild(0) : root;
                    float scale = model.lossyScale.x / Mathf.Max(root.lossyScale.x, 1e-6f);
                    parts.Add($"scale {scale:0.000}");
                    bad |= Mathf.Abs(scale - 1f) > 0.002f;
                    var bounds = new Bounds(root.position, Vector3.zero);
                    bool first = true;
                    foreach (var r in root.GetComponentsInChildren<Renderer>())
                        if (r.enabled && r.gameObject.activeInHierarchy)
                        {
                            if (first) { bounds = r.bounds; first = false; }
                            else bounds.Encapsulate(r.bounds);
                        }
                    parts.Add($"size {bounds.size.x * 1000f:0}x{bounds.size.y * 1000f:0}x{bounds.size.z * 1000f:0} mm");
                    if (ModelLibrary.Find(root, "Crank") is { } crank && crank.GetComponentInChildren<Renderer>() is { } kr)
                    {
                        var right = Vector3.ProjectOnPlane(Player.Camera.transform.right, Vector3.up).normalized;
                        float side = Vector3.Dot(kr.bounds.center - bounds.center, right);
                        parts.Add($"crank {(side < 0f ? "LEFT" : "RIGHT")} ({side * 1000f:0} mm)");
                        bad |= side >= 0f;
                    }
                    else
                    {
                        parts.Add("NO crank");
                        bad = true;
                    }
                }
                if (AnglerMotion.PlayerFirst is { } body)
                {
                    var (tipGap, touching, thumb, pinchIndex, pinchThumb) = body.GripNumbers();
                    // the gaps are signed (below 0: the pad pressed into the surface): the right fingers that close on
                    // the handle and the left index's pad on the knob must lie within the limit of the surface
                    bool gripOk = touching >= 1 && Mathf.Abs(tipGap) <= gripLimit && Mathf.Abs(pinchIndex) <= gripLimit;
                    parts.Add($"grip: right tip {tipGap:0.00} mm ({touching} touching), thumb {thumb:0.0} mm, left pinch index {pinchIndex:0.00} / thumb {pinchThumb:0.0} mm, knob {body.KnobGapMm:0.0} mm, handle {body.RodGripGapMm:0.0} mm{(gripOk ? "" : " OVER " + gripLimit.ToString("0.0", System.Globalization.CultureInfo.InvariantCulture))}");
                    bad |= !gripOk;
                }
                else
                {
                    parts.Add("no first-person body");
                    bad = true;
                }
                Note($"{item.ItemId} ({modelId}): {string.Join(", ", parts)}", bad);
                if (isRod ? shotsRods++ < 3 : shotsReels++ < 3)
                {
                    yield return new WaitForEndOfFrame();
                    var shot = ScreenCapture.CaptureScreenshotAsTexture();
                    SaveFull(shot, "gear_1p_" + item.ItemId);
                    Destroy(shot);
                }
                // only the pair in hand and the anglers' gear stay loaded
                keep.Clear();
                keep.Add(Rod.ShownRodId);
                keep.Add(Rod.ShownReelId);
                foreach (var id in AnglerMotion.ModelIds)
                    keep.Add(id);
                ModelLibrary.Sweep(keep, 0f);
                if (checkedItems % 20 == 0)
                    Debug.Log($"SMOKE gear memory after {checkedItems}: {UnityEngine.Profiling.Profiler.GetTotalAllocatedMemoryLong() / 1048576} MB allocated " +
                              $"(start {memoryStart / 1048576} MB), factory models loaded {ModelLibrary.LoadedReleasable}, released so far {ModelLibrary.Released}");
            }
            Rod.Profile.Rod = keepRod;
            Rod.Profile.Reel = keepReel;
            AnglerMotion.ItemModels = false;
            Rod.ApplyTackle();
            GameRoot.HideHud = false;
            string summary = $"{checkedItems} items, {failed} failed; memory {memoryStart / 1048576} -> {UnityEngine.Profiling.Profiler.GetTotalAllocatedMemoryLong() / 1048576} MB, " +
                             $"factory models still loaded {ModelLibrary.LoadedReleasable}, released {ModelLibrary.Released}";
            Debug.Log("SMOKE gear summary: " + summary);
            report.Insert(0, summary);
            if (Environment.GetEnvironmentVariable("FISHSIM_SMOKE_DIR") is { Length: > 0 } dir)
                System.IO.File.WriteAllLines(System.IO.Path.Combine(dir, "gear_report.txt"), report);
            if (failed > 0)
                _partFailed = true;
        }

        /// <summary>
        /// FISHSIM_SMOKE_ONLY=gearcast: three sets of the factory's gear bought as the shop buys (money spent, the item
        /// owned and put on), then a real cast with each (SmokeThrow: the flight and the landing): a float rod with a
        /// small spinning reel and a worm, a spinning rod with a spinner, a feeder rod with a feeder reel. Pictures from the
        /// angler's eyes and from behind (key C) once the end tackle lies in the water: gearcast_&lt;n&gt;_1p/_3p.
        /// </summary>
        private IEnumerator GearCast()
        {
            var sets = new[]
            {
                ("s_bologna_400", "fr_r001_hokuto_szczyt_1000", "worm"),
                ("s_esox_270", "fr_r081_ironwood_bitwa_1000", "l_spinner_headed_12_srebrna"),
                ("s_barbel_360", "fr_r028_fjordline_strzala_4000", "worm"),
            };
            GameRoot.HideHud = false;
            InventoryForShot(-1);   // run after other parts the inventory panel stood over every shot
            Day.SetWeatherNow(Core.Weather.Clear);
            Day.Hour = 11f;
            Day.Apply();
            var profile = Rod.Profile;
            profile.Money = 100000;
            int n = 0;
            foreach (var (rodId, reelId, baitId) in sets)
            {
                n++;
                var start = Player.World.Lake.StartPoint;
                Player.Place(start, 180f);
                Player.Look(180f, 4f);
                int spent = 0;
                foreach (var id in new[] { rodId, reelId, baitId })
                {
                    TackleItem? item = Tackle.Rod(id);
                    item ??= Tackle.Reel(id);
                    item ??= Tackle.Bait(id);
                    if (item != null && !profile.Owned.Contains(id))
                    {
                        profile.Spend(item.Price);
                        profile.Owned.Add(id);
                        spent += item.Price;
                    }
                }
                profile.Rod = rodId;
                profile.Reel = reelId;
                profile.Bait = baitId;
                if (!profile.Baits.ContainsKey(baitId))
                    profile.Baits[baitId] = 20;
                string rodModel = ShownGear.Rod(Tackle.Rod(rodId)), reelModel = ShownGear.Reel(Tackle.Reel(reelId));
                ModelLibrary.Start(rodModel);
                ModelLibrary.Start(reelModel);
                float until = Time.realtimeSinceStartup + 60f;
                Rod.ApplyTackle();
                while ((Rod.ShownRodId != rodModel || Rod.ShownReelId != reelModel) && Time.realtimeSinceStartup < until)
                {
                    Rod.ApplyTackle();
                    yield return null;
                }
                for (int i = 0; i < 20; i++)
                    yield return null;
                Rod.SmokeThrow(0.75f);
                until = Time.realtimeSinceStartup + 20f;
                while (Rod.State is RodState.Flying or RodState.Charging && Time.realtimeSinceStartup < until)
                    yield return null;
                for (int i = 0; i < 40; i++)
                    yield return null;
                bool cast = Rod.State is RodState.Waiting or RodState.Nibble or RodState.Bite;
                Debug.Log($"SMOKE gearcast {n}: {rodId} ({rodModel}) + {reelId} ({reelModel}) + {baitId}, {spent} zł spent, " +
                          $"method {Rod.Method}, state {Rod.State}, line out {Rod.LineOut:0.0} m{(cast ? "" : " FAIL: the cast did not land")}");
                if (!cast || Rod.ShownRodId != rodModel || Rod.ShownReelId != reelModel)
                    _partFailed = true;
                yield return new WaitForEndOfFrame();
                var first = ScreenCapture.CaptureScreenshotAsTexture();
                SaveFull(first, $"gearcast_{n}_1p");
                Destroy(first);
                Player.ThirdPersonAllowed = true; Player.SetThirdPerson(true);
                for (int i = 0; i < 40; i++)
                    yield return null;
                yield return new WaitForEndOfFrame();
                var third = ScreenCapture.CaptureScreenshotAsTexture();
                SaveFull(third, $"gearcast_{n}_3p");
                Destroy(third);
                Player.SetThirdPerson(false);
                Rod.Reset();
                for (int i = 0; i < 10; i++)
                    yield return null;
            }
        }

        /// <summary>The starter kit's rod (Profile's default), the reels' test rod.</summary>
        private const string StarterRod = "s_jesion_240";

        private static int CountNamed(Transform root, string prefix)
        {
            int n = 0;
            foreach (var t in root.GetComponentsInChildren<Transform>(true))
                if (t.name.StartsWith(prefix, StringComparison.Ordinal))
                    n++;
            return n;
        }

        private static int Triangles(Transform root)
        {
            long n = 0;
            foreach (var f in root.GetComponentsInChildren<MeshFilter>())
                if (f.sharedMesh is { } mesh && f.GetComponent<Renderer>() is { enabled: true })
                    for (int s = 0; s < mesh.subMeshCount; s++)
                        n += mesh.GetIndexCount(s) / 3;
            return (int)n;
        }
    }
}

using System;
using System.Collections;
using System.Collections.Generic;
using System.Linq;
using FishingSim.Data;
using FishingSim.Core.Methods;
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
        private IEnumerator AssemblyReview()
        {
            var root = FindAnyObjectByType<GameRoot>();
            var p = Rod.Profile;
            var saved = p.ForkForRod();
            var owned = new HashSet<string>(p.Owned);
            var belt = (Profile.QuickGear?[])p.Belt.Clone();
            var savedBaits = new Dictionary<string,int>(p.Baits);
            var savedKits = new Dictionary<string,Profile.QuickGear>(p.Assemblies);
            var balance = p.Money;
            bool ok = true;
            Day.SetWeatherNow(Core.Weather.Clear);
            Day.Hour=12f;
            Day.Apply();
            var start=Player.World.Lake.StartPoint;
            Player.Place(start,180f);
            Player.Look(180f,8f);
            Rod.Reset();
            GameRoot.HideHud=false;
            IEnumerator Capture(string name)
            {
                for (int j=0;j<5;j++) yield return null;
                yield return new WaitForEndOfFrame();
                var shot=ScreenCapture.CaptureScreenshotAsTexture();
                SaveFull(shot,name);
                Destroy(shot);
            }

            var blank=Tackle.Rod("s_kinu_300")!;
            const string reel="fr_r001_hokuto_szczyt_c2500s", line="g_zylka_040_przezroczysta", hook="h_ironwood_worm_2";
            var spin=Tackle.Rod("s_esox_270")!;
            var soft=Tackle.Baits.First(b=>b.AffinityAs=="softbait");
            var wob=Tackle.Baits.First(b=>b.AffinityAs=="wobbler");
            foreach (var item in new TackleItem[] { blank, spin, Tackle.Reel(reel)!, Tackle.Line(line)!, Tackle.Hook(hook)!,
                Tackle.Leader("przypon_wlosie")!, soft,wob })
                root.StorePurchase(item,false);
            ok &= p.Rod==saved.Rod && p.Reel==saved.Reel && p.Line==saved.Line && p.Hook==saved.Hook && p.Bait==saved.Bait;
            Debug.Log($"SMOKE assembly purchase unchanged {ok}, leaders {Tackle.Leaders.Count}");
            root.OpenInventory();
            yield return Capture("inventory_rods");
            root.BeginAssembly(spin);
            ok &= !root.SaveAssembly(false);
            yield return Capture("methods_spin");
            root.ChooseMethod(RigMode.DropShot);
            ok &= !root.SaveAssembly(false) && root.PickPart(reel) && root.PickPart(line) && !root.PickPart("brak")
                && root.PickPart("przypon_wlosie") && !root.PickPart(wob.ItemId) && !root.PickPart("worm");
            yield return Capture("drop_parts");
            ok &= root.PickPart(soft.ItemId) && root.SaveAssembly(false) && p.Rod==saved.Rod;
            Debug.Log($"SMOKE assembly drop shot {ok}");
            if (p.Assemblies.TryGetValue(spin.ItemId,out var drop))
            {
                root.SmokeHudPanel(0);
                root.BindSlot(7,drop);
                root.UseSlot(7);
                Rod.SmokeNoBites=true;
                Rod.SmokeCast(start+Player.transform.forward*18);
                float maxError=0f, minDepth=float.PositiveInfinity, maxDepth=0f;
                for (int j=0;j<90;j++)
                {
                    Rod.SmokeReel=j>=50;
                    yield return new WaitForEndOfFrame();
                    var pos=Rod.BobberPoint;
                    float actual=Mathf.Clamp(Waves.HeightAt(pos.x,pos.z,Time.time)-pos.y,0f,Rod.DepthHere);
                    minDepth=Mathf.Min(minDepth,actual);
                    maxDepth=Mathf.Max(maxDepth,actual);
                    maxError=Mathf.Max(maxError,Mathf.Abs(actual-Rod.SmokeLayerDepth));
                }
                Rod.SmokeReel=false;
                ok &= p.Mode==RigMode.DropShot && maxError < .001f && maxDepth-minDepth>.01f;
                Debug.Log($"SMOKE drop layer error {maxError*1000:F3} mm, depth {minDepth:F3}..{maxDepth:F3} m, mode {p.Mode}");
                Rod.Reset();
            }
            root.OpenInventory();
            root.BeginAssembly(blank);
            yield return Capture("methods_carp");
            root.ChooseMethod(RigMode.Ledger);
            ok &= !root.SaveAssembly(false) && root.PickPart(reel) && root.PickPart(line);
            yield return Capture("leader_choice");
            ok &= root.PickPart("brak") && !root.PickPart(hook) && root.PickPart("hak5") && root.PickPart("worm");
            yield return Capture("carp_parts");
            bool built=root.SaveAssembly(true);
            ok &= built && p.Rod==blank.ItemId && p.Assemblies.Count >= 2 && Rod.Missing()==null;
            Debug.Log($"SMOKE assembly carp {ok} saved {built}, rod {p.Rod}, missing {Rod.Missing()}");
            if (built)
            {
                Rod.SmokeNoBites=true;
                for (int k=0;k<45;k++) yield return null;
                yield return Capture("kinu_ready");
                // Reproduce the reported combination as well as the new compatible one.
                p.Hook=hook;
                p.Mode=RigMode.None;
                Rod.ApplyTackle();
                Rod.SmokeCast(start+Player.transform.forward*18);
                float worst=0;
                for (int j=0;j<90;j++)
                {
                    Rod.SmokeLift=j<40;
                    yield return new WaitForEndOfFrame();
                    float miss=Rod.SmokeTipGap();
                    worst=Mathf.Max(worst,miss);
                    ok &= miss>=0 && miss<1f;
                }
                Rod.SmokeLift=true;
                yield return new WaitForSeconds(1.2f);
                float first=float.PositiveInfinity, sixth=float.PositiveInfinity;
                for (int j=0;j<60;j++)
                {
                    yield return new WaitForEndOfFrame();
                    first=Mathf.Min(first,Rod.SmokeExitDrop(1));
                    sixth=Mathf.Min(sixth,Rod.SmokeExitDrop(6));
                }
                ok &= first>0 && sixth>0;
                Debug.Log($"SMOKE lifted line minimum drop 60 frames first {first*1000:F2} mm, sixth {sixth*1000:F2} mm");
                yield return Capture("kinu_lift");
                Rod.SmokeLift=false;
                yield return new WaitForSeconds(1f);
                yield return Capture("kinu_line");
                Debug.Log($"SMOKE assembly Kinu 90 frames max gap {worst:F4} mm, ok {ok}");
            }
            Rod.SmokeNoBites=false;
            Rod.SmokeLift=false;
            Rod.Reset();
            p.Owned=owned;
            p.Baits=savedBaits;
            p.Assemblies=savedKits;
            p.Belt=belt;
            p.Money=balance;
            p.Rod=saved.Rod; p.Reel=saved.Reel; p.Line=saved.Line; p.Hook=saved.Hook;
            p.Bait=saved.Bait; p.Mode=saved.Mode; p.Leader=saved.Leader;
            Rod.ApplyTackle();
            _partFailed |= !ok;
        }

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
            // Each run must leave the starting rig available to the following tests.
            var before = profile.ForkForRod();
            var ownedBefore = new HashSet<string>(profile.Owned);
            var baitsBefore = new Dictionary<string,int>(profile.Baits);
            bool allowThird = Player.ThirdPersonAllowed;
            profile.Mode = RigMode.None;
            profile.Leader = "";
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
                var bait = Tackle.Bait(baitId);
                string lureNote = "";
                if (bait is { Kind: BaitKind.Lure })
                {
                    string want = FactoryLure.ModelOf(bait) ?? "";
                    lureNote = $", lure model {(Rod.SmokeLureShown.Length > 0 ? Rod.SmokeLureShown : "none")}"
                               + (Rod.SmokeLure is { } l ? $" at {Vector3.Distance(l.transform.position, Rod.BobberPoint) * 100f:0.0} cm from the line's end" : "");
                    if (want.Length > 0 && !Rod.SmokeLureShown.StartsWith(want, StringComparison.Ordinal))
                    {
                        lureNote += " FAIL: the factory lure is not drawn";
                        _partFailed = true;
                    }
                }
                Debug.Log($"SMOKE gearcast {n}: {rodId} ({rodModel}) + {reelId} ({reelModel}) + {baitId}, {spent} zł spent, " +
                          $"method {Rod.Method}, state {Rod.State}, line out {Rod.LineOut:0.0} m{lureNote}{(cast ? "" : " FAIL: the cast did not land")}");
                if (!cast || Rod.ShownRodId != rodModel || Rod.ShownReelId != reelModel)
                    _partFailed = true;
                yield return new WaitForEndOfFrame();
                var first = ScreenCapture.CaptureScreenshotAsTexture();
                SaveFull(first, $"gearcast_{n}_1p");
                Destroy(first);
                // the factory lure up close: a second camera 30 cm from it, over the water, looking down at it
                if (Rod.SmokeLure is { } shownLure && Camera.main is { } main)
                {
                    var rt = new RenderTexture(1600, 900, 24);
                    var go = new GameObject("SmokeLureCam");
                    var cam = go.AddComponent<Camera>();
                    cam.CopyFrom(main);
                    cam.nearClipPlane = 0.01f;
                    cam.fieldOfView = 28f;
                    cam.targetTexture = rt;
                    for (int i = 0; i < 30; i++)
                    {
                        var at = shownLure.transform.position;
                        var back = Vector3.ProjectOnPlane(at - main.transform.position, Vector3.up).normalized;
                        go.transform.position = at - back * 0.22f + Vector3.up * 0.2f;
                        go.transform.LookAt(at);
                        yield return null;
                    }
                    yield return new WaitForEndOfFrame();
                    var keep = RenderTexture.active;
                    RenderTexture.active = rt;
                    var close = new Texture2D(rt.width, rt.height, TextureFormat.RGB24, false);
                    close.ReadPixels(new Rect(0, 0, rt.width, rt.height), 0, 0);
                    close.Apply();
                    RenderTexture.active = keep;
                    SaveFull(close, $"gearcast_{n}_lure");
                    Destroy(close);
                    Destroy(go);
                    rt.Release();
                    Destroy(rt);
                }
                Player.ThirdPersonAllowed = true; Player.SetThirdPerson(true);
                for (int i = 0; i < 40; i++)
                    yield return null;
                yield return new WaitForEndOfFrame();
                int extra=0;
                foreach (var mesh in Rod.RodRoot!.GetComponentsInChildren<Renderer>())
                    if (mesh.enabled && !mesh.forceRenderingOff) extra++;
                float discrepancy = Mathf.Abs(Rod.SpoolCapacity-Rod.SpoolLeft-Rod.LineOut);
                Debug.Log($"SMOKE camera {rodId}, FPP meshes visible in TPP {extra}, spool delta {discrepancy:F4} m");
                _partFailed |= extra != 0 || discrepancy > .001f;
                var third = ScreenCapture.CaptureScreenshotAsTexture();
                SaveFull(third, $"gearcast_{n}_3p");
                Destroy(third);
                Player.SetThirdPerson(false);
                Rod.SmokeNoBites=true;
                float initialSlack=Rod.Slack;
                Rod.SmokeReel=true;
                float deadline=Time.time+12f;
                int tightFrames=0;
                while (Time.time<deadline && Rod.State==RodState.Waiting && tightFrames<15)
                {
                    yield return new WaitForEndOfFrame();
                    tightFrames=Rod.Slack<.001f && Rod.SmokeLineBow()<.05f ? tightFrames+1 : 0;
                }
                Debug.Log($"SMOKE takeup {rodId} slack {initialSlack:F3} -> {Rod.Slack:F5} m, bow {Rod.SmokeLineBow():F4} m, tight frames {tightFrames}");
                _partFailed |= tightFrames<15;
                var tightShot=ScreenCapture.CaptureScreenshotAsTexture();
                SaveFull(tightShot,$"tight_{n}");
                Destroy(tightShot);
                Rod.SmokeReel=false;
                Rod.SmokeNoBites=false;
                Rod.Reset();
                for (int i = 0; i < 10; i++)
                    yield return null;
            }
            Player.ThirdPersonAllowed = allowThird;
            profile.Money = before.Money;
            profile.Owned = ownedBefore;
            profile.Baits = baitsBefore;
            profile.Rod = before.Rod;
            profile.Reel = before.Reel;
            profile.Hook = before.Hook;
            profile.Line = before.Line;
            profile.Bait = before.Bait;
            profile.Mode = before.Mode;
            profile.Leader = before.Leader;
            Rod.ApplyTackle();
        }

        /// <summary>
        /// FISHSIM_SMOKE_ONLY=lures (Project Precision's lures, stage 2): every lure the shop sells. Each with a factory
        /// model (BaitData.Model) is loaded with its four levels and dressed in its colourway (FactoryLure.Spawn): the
        /// LODGroup's levels, every level's triangles, the colourway's pictures on the baked parts, the length along the
        /// nose against BaitData.SizeCm, the line tie and the body's centre. The lures without a model (flies) are listed.
        /// Released after each (ModelLibrary.Sweep), memory logged every 20. A picture of the first lures of each
        /// family in a row before the camera (lures_row_*). SMOKE lures lines, lures_report.txt; FISHSIM_SMOKE_LURES_MAX.
        /// </summary>
        private IEnumerator LureCheck()
        {
            int max = int.TryParse(Environment.GetEnvironmentVariable("FISHSIM_SMOKE_LURES_MAX"), out int m) ? Mathf.Max(1, m) : int.MaxValue;
            var report = new List<string>();
            int failed = 0, checkedItems = 0, without = 0;
            GameRoot.HideHud = true;
            Day.SetWeatherNow(Core.Weather.Clear);
            Day.Hour = 12f;
            Day.Apply();
            Player.Place(Player.World.Lake.StartPoint, 180f);
            Player.Look(180f, 0f);
            long memoryStart = UnityEngine.Profiling.Profiler.GetTotalAllocatedMemoryLong();
            var keep = new HashSet<string>(StringComparer.Ordinal);
            var shown = new List<GameObject>();
            var families = new HashSet<string>(StringComparer.Ordinal);

            void Note(string line, bool bad)
            {
                Debug.Log((bad ? "SMOKE FAIL lures " : "SMOKE lures ") + line);
                report.Add((bad ? "FAIL " : "ok   ") + line);
                if (bad)
                    failed++;
            }

            foreach (var bait in Tackle.Baits)
            {
                if (bait.Kind != BaitKind.Lure || checkedItems >= max)
                    continue;
                checkedItems++;
                string? id = FactoryLure.ModelOf(bait);
                if (id == null)
                {
                    without++;
                    report.Add($"--   {bait.ItemId}: no factory model ({(string.IsNullOrEmpty(bait.Model) ? "none set" : bait.Model + " missing")})");
                    continue;
                }
                // one retry: a level that never settled is asked for again (one run lost a hero once, cause unknown)
                float started = Time.realtimeSinceStartup;
                for (int attempt = 0; attempt < 2 && !FactoryLure.Ready(id); attempt++)
                {
                    FactoryLure.Start(id);
                    float until = Time.realtimeSinceStartup + (attempt == 0 ? 45f : 30f);
                    while (!FactoryLure.Ready(id) && Time.realtimeSinceStartup < until)
                        yield return null;
                    if (!FactoryLure.Ready(id))
                        Debug.Log($"SMOKE lures {bait.ItemId}: not ready after {Time.realtimeSinceStartup - started:0} s ("
                                  + string.Join(", ", FactoryLure.Levels(id).Select(l => $"{l} has {ModelLibrary.Has(l)} settled {ModelLibrary.Settled(l)}")) + ")");
                }
                var lure = FactoryLure.Spawn(id, bait.Colourway, null);
                if (lure == null)
                {
                    Note($"{bait.ItemId} ({id}): did not load in {Time.realtimeSinceStartup - started:0} s", true);
                    continue;
                }
                var parts = new List<string>();
                bool bad = false;
                var group = lure.GetComponent<LODGroup>();
                int levels = group != null ? group.lodCount : 0;
                int wanted = FactoryLure.LodCountOf(id);
                var map = FactoryLure.MapOf(id);
                parts.Add($"LODs {levels}" + (wanted < 4 ? $" (lod_map {string.Join("", map)})" : ""));
                bad |= levels != wanted;
                var tris = new List<string>();
                for (int l = 0; l < lure.transform.childCount; l++)
                    tris.Add(Triangles(lure.transform.GetChild(l)).ToString());
                parts.Add($"triangles {string.Join("/", tris)}");
                // the colourway: its pictures on the baked parts (the json's folder in the texture's name)
                if (!string.IsNullOrEmpty(bait.Colourway))
                {
                    int dressed = 0, baked = 0;
                    foreach (var r in lure.transform.GetChild(0).GetComponentsInChildren<Renderer>(true))
                        foreach (var mat in r.sharedMaterials)
                            if (mat != null && mat.name.Contains("#"))
                            {
                                baked++;
                                foreach (var prop in new[] { "baseColorTexture", "_BaseColorMap", "_BaseMap" })
                                    if (mat.HasProperty(prop) && mat.GetTexture(prop) is { } t && t.name.Contains("/" + bait.Colourway + "/"))
                                    {
                                        dressed++;
                                        break;
                                    }
                            }
                    parts.Add($"colourway {bait.Colourway} ({dressed} pictured of {baked} dressed materials)");
                }
                // the length (the hero's longest side) against the item's size; the nose along it towards the tie
                var size = FactoryLure.BoundsOf(lure).size;
                float lengthCm = Mathf.Max(size.x, Mathf.Max(size.y, size.z)) * 100f;
                float ratio = bait.SizeCm > 0f ? lengthCm / bait.SizeCm : 1f;
                parts.Add($"length {lengthCm:0.0} cm (item {bait.SizeCm:0.#} cm, x{ratio:0.00}), nose {FactoryLure.NoseOf(lure)}");
                bad |= ratio < 0.5f || ratio > 2.2f;
                bool tie = ModelLibrary.Find(lure.transform, "pt_LineTie") != null;
                parts.Add(tie ? "line tie" : "NO line tie");
                bad |= !tie;
                Note($"{bait.ItemId} ({id}): {string.Join(", ", parts)}", bad);
                // the first of each family into the row picture
                string family = string.IsNullOrEmpty(bait.AffinityAs) ? bait.Shape : bait.AffinityAs + "/" + bait.Shape;
                if (shown.Count < 24 && families.Add(family))
                {
                    lure.name = bait.ItemId;
                    shown.Add(lure);
                }
                else
                    Destroy(lure);
                yield return null;
                // the lures kept for the row picture stay (a model with a live copy is never released)
                keep.Clear();
                ModelLibrary.Sweep(keep, 0f);
                if (checkedItems % 20 == 0)
                    Debug.Log($"SMOKE lures memory after {checkedItems}: {UnityEngine.Profiling.Profiler.GetTotalAllocatedMemoryLong() / 1048576} MB allocated " +
                              $"(start {memoryStart / 1048576} MB), factory models loaded {ModelLibrary.LoadedReleasable}, released so far {ModelLibrary.Released}");
            }
            // the row: up to 12 lures a picture, 0.55 m before the eyes, each laid along the camera's right
            var cam = Player.Camera.transform;
            for (int page = 0; page * 12 < shown.Count; page++)
            {
                for (int i = 0; i < shown.Count; i++)
                    shown[i].SetActive(i / 12 == page);
                for (int i = page * 12; i < Mathf.Min(shown.Count, page * 12 + 12); i++)
                {
                    int k = i - page * 12;
                    var lure = shown[i];
                    var nose = FactoryLure.NoseOf(lure);
                    lure.transform.rotation = Quaternion.LookRotation(cam.right, cam.up) * Quaternion.Inverse(Quaternion.LookRotation(nose, Vector3.up));
                    var offset = lure.transform.rotation * FactoryLure.BoundsOf(lure).center;
                    lure.transform.position = cam.position + cam.forward * 0.36f + cam.right * ((k % 4 - 1.5f) * 0.095f) + cam.up * ((1 - k / 4) * 0.06f + 0.02f) - offset;
                }
                for (int f = 0; f < 30; f++)
                    yield return null;
                yield return new WaitForEndOfFrame();
                var shot = ScreenCapture.CaptureScreenshotAsTexture();
                SaveFull(shot, "lures_row_" + page);
                Destroy(shot);
                var names = new List<string>();
                for (int i = page * 12; i < Mathf.Min(shown.Count, page * 12 + 12); i++)
                    names.Add(shown[i].name);
                Debug.Log($"SMOKE lures row {page}: {string.Join(", ", names)}");
            }
            foreach (var s in shown)
                Destroy(s);
            yield return null;
            keep.Clear();
            ModelLibrary.Sweep(keep, 0f);
            GameRoot.HideHud = false;
            string summary = $"{checkedItems} lures, {checkedItems - without} on factory models, {failed} failed, {without} without a model; memory " +
                             $"{memoryStart / 1048576} -> {UnityEngine.Profiling.Profiler.GetTotalAllocatedMemoryLong() / 1048576} MB, factory models still loaded " +
                             $"{ModelLibrary.LoadedReleasable}, released {ModelLibrary.Released}";
            Debug.Log("SMOKE lures summary: " + summary);
            report.Insert(0, summary);
            if (Environment.GetEnvironmentVariable("FISHSIM_SMOKE_DIR") is { Length: > 0 } dir)
                System.IO.File.WriteAllLines(System.IO.Path.Combine(dir, "lures_report.txt"), report);
            if (failed > 0)
                _partFailed = true;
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

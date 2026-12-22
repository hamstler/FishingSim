using System.Collections;
using UnityEngine;

namespace FishingSim.Game
{
    /// <summary>
    /// FISHSIM_SMOKE_ONLY=rig: the float rig and the hooked fish's leap. A float cast out over deep water: the rig from
    /// the side above the surface and under the water (the line through the float, taut to the shot and the hook at
    /// the depth setting), the same while the float is drawn in (the rig trails), a fish on (the float to its mouth),
    /// then two leaps frame by frame (on its side, nose first) with the fish's pitch and roll logged: SMOKE rig lines,
    /// rig_* and leap_* pictures, a failure when the rig is not taut or the leap stays flat.
    /// </summary>
    public sealed partial class Smoke
    {
        private IEnumerator RestShots()
        {
            var profile = Rod.Profile;
            string rod = profile.Rod, hook = profile.Hook, bait = profile.Bait;
            var start = Player.World.Lake.StartPoint;
            Day.SetWeatherNow(Core.Weather.Clear);
            Day.Hour = 12f;
            Day.Apply();
            Player.Place(start,180f);
            Player.Look(180f,8f);
            Rod.Reset();
            for (int j = 0; j < 20; j++) yield return null;
            var ahead = Player.transform.forward;
            bool ok = true;
            var root = FindAnyObjectByType<GameRoot>();
            var ids = new[] { rod, "s_bologna_400", "s_barbel_360" };
            int[] keys = { 0, 4, 8 };
            string[] reels = { profile.Reel, "fr_r001_hokuto_szczyt_1000", "fr_r028_fjordline_strzala_4000" };
            var saved = (Profile.QuickGear?[])profile.Belt.Clone();
            var owned = new System.Collections.Generic.HashSet<string>(profile.Owned);
            for (int i = 0; i < 3; i++)
            {
                profile.Owned.Add(ids[i]);
                profile.Owned.Add(reels[i]);
                if (i == 1)
                {
                    root.BindSlot(6,new Profile.QuickGear { Rod=ids[i], Reel=reels[0], Line=profile.Line, Hook=hook, Bait=bait });
                    root.UseSlot(6);
                    bool rejected = Rod.HandsEmpty && !Rod.RodVisible && Rod.ReelRest(reels[0]) == 0;
                    ok &= rejected;
                    Debug.Log($"SMOKE shared reel rejected {rejected}");
                }
                ok &= root.BindSlot(keys[i], new Profile.QuickGear { Rod=ids[i], Reel=reels[i], Line=profile.Line, Hook=hook, Bait=bait });
                Controls.Simulate(Act.Pick1 + keys[i],true);
                yield return null;
                Controls.Simulate(Act.Pick1 + keys[i],false);
                yield return null;
                ok &= Rod.RodVisible && Rod.Profile.Rod == ids[i] && profile.Reel == reels[i];
                Rod.SmokeNoBites = i != 1;
                Rod.FloatDepth = .8f + i * .4f;
                Rod.SmokeCast(start + ahead * (12+i) + Player.transform.right * ((i-1)*3));
                if (i == 1) Rod.SmokeBiteNow();
                Controls.Simulate(Act.Rest,true);
                yield return null;
                Controls.Simulate(Act.Rest,false);
                yield return null;
                Debug.Log($"SMOKE belt key {keys[i]+1}, rod {Rod.Profile.Rod}, parked {Rod.FindRest(ids[i])}, empty {Rod.HandsEmpty}");
                ok &= Rod.FindRest(ids[i]) == i && Rod.HandsEmpty && !Rod.RodVisible && !Rod.ParkRod()
                    && !root.BindSlot(2, new Profile.QuickGear { Rod=ids[i] });
                if (i == 0)
                {
                    bool allow = Player.ThirdPersonAllowed;
                    Player.ThirdPersonAllowed = true;
                    Player.SetThirdPerson(true);
                    for (int f=0; f<12; f++) yield return null;
                    yield return new WaitForEndOfFrame();
                    var body = ScreenCapture.CaptureScreenshotAsTexture();
                    SaveFull(body,"empty_body");
                    Destroy(body);
                    Player.SetThirdPerson(false);
                    Player.ThirdPersonAllowed = allow;
                }
            }
            ok &= !Rod.ParkRod() && Rod.Missing() != null && !Rod.RodVisible;
            Player.Place(start - ahead * 2.4f,180f);
            Player.Look(180f,14f);
            GameRoot.HideHud = false;
            for (int j = 0; j < 500 && Rod.RestStatus(1) != "BRANIE!"; j++) yield return null;
            yield return new WaitForEndOfFrame();
            var shot = ScreenCapture.CaptureScreenshotAsTexture();
            SaveFull(shot,"three_rests");
            Destroy(shot);
            Debug.Log($"SMOKE rests full {ok}, {Rod.RestStatus(0)} / {Rod.RestStatus(1)} / {Rod.RestStatus(2)}");
            Player.Place(start,180f);
            Player.Look(180f,8f);
            Controls.Simulate(Act.Pick5,true);
            yield return null;
            Controls.Simulate(Act.Pick5,false);
            yield return null;
            Controls.SimulateNone();
            ok &= Rod.Profile.Rod == ids[1] && Rod.State == RodState.Bite && Rod.RodVisible
                  && Mathf.Abs(Rod.FloatDepth - 1.2f) < .001f && Vector3.Distance(Rod.BobberPoint,start + ahead * 13f) < 3f;
            root.UseSlot(0);
            ok &= Rod.Profile.Rod == rod && Mathf.Abs(Rod.FloatDepth - .8f) < .001f && Rod.RestStatus(1) == "BRANIE!";
            ok &= profile.Reel==reels[0] && Rod.ReelRest(reels[0]) < 0 && Rod.ReelRest(reels[1]) == 1;
            Debug.Log($"SMOKE rests transfer {ok}");
            Rod.ClearRests();
            profile.Belt = saved;
            profile.Owned = owned;
            Rod.Reset();
            Rod.FloatDepth = 1.2f;
            profile.Rod = "s_esox_270";
            profile.Hook = "";
            Rod.ApplyTackle();
            ok &= Rod.Missing() != null;
            profile.Bait = "l_spinner_headed_12_srebrna";
            Rod.ApplyTackle();
            ok &= Rod.Missing() == null;
            Rod.SmokeCast(start + ahead * 15f);
            Rod.SmokeLift = true;
            for (int j = 0; j < 90; j++) yield return null;
            yield return new WaitForEndOfFrame();
            shot = ScreenCapture.CaptureScreenshotAsTexture();
            SaveFull(shot,"spin_lift");
            Destroy(shot);
            Debug.Log($"SMOKE rests compatibility {ok}, lift {Rod.ArmLiftShown}, missing {Rod.Missing()}");
            ok &= Rod.Lifting && Rod.ArmLiftShown < -40f;
            Rod.SmokeLift = false;
            Rod.SmokeNoBites = false;
            for (int j = 0; j < 30 && Rod.State == RodState.Waiting; j++)
            {
                Rod.SmokeBiteNow();
                yield return null;
            }
            ok &= Rod.State == RodState.Fight;
            var swim = FindAnyObjectByType<Swimmers>();
            if (swim != null)
            {
                var (count,nearest) = swim.SmokeShoreDistance();
                Debug.Log($"SMOKE shoreline {count} fish, nearest {nearest:F2} m");
                ok &= count > 0 && nearest > 4f;
            }
            Debug.Log($"SMOKE rests auto {Rod.State}, result {ok}");
            _partFailed |= !ok;
            Rod.Reset();
            bool reset = Rod.Fight == null && Rod.LineOut == 0f && Rod.SpoolLeft == Rod.SpoolCapacity;
            Debug.Log($"SMOKE post fight clean {reset}");
            _partFailed |= !reset;
            profile.Rod = rod;
            profile.Hook = hook;
            profile.Bait = bait;
            Rod.ApplyTackle();
        }

        private IEnumerator RigShots()
        {
            bool ok = true;
            var lake = Player.World.Lake;
            GameRoot.HideHud = true;
            Day.SetWeatherNow(Core.Weather.Clear);
            Day.Hour = 12f;
            Day.Apply();
            var start = lake.StartPoint;
            Player.Place(start, 180f);
            Player.Look(180f, 8f);
            for (int i = 0; i < 10; i++)
                yield return null;
            Rod.ApplyTackle();
            if (!Rod.SmokeTackleReady || Rod.Method != FishingSim.Core.Methods.FishingMethod.Float)
            {
                Debug.Log($"SMOKE FAIL (rig): tackle ready {Rod.SmokeTackleReady}, method {Rod.Method} (a float rod is needed)");
                _partFailed = true;
                yield break;
            }
            if (Rod.Profile.EquipmentTrial)
            {
                int balance = Rod.Profile.Money;
                int count = Rod.Profile.BaitCount(Rod.Profile.Bait);
                Rod.Profile.Spend(25000);
                Rod.Profile.UseBait();
                bool trial = balance == Rod.Profile.Money && count == Rod.Profile.BaitCount(Rod.Profile.Bait)
                    && Rod.Profile.Level == Core.Career.MaxLevel && Profile.SavePath == null;
                Debug.Log($"SMOKE equipment trial {trial}, balance {Rod.Profile.Money}, bait {count}");
                ok &= trial;
            }
            Rod.Reset();
            Rod.ShowRod(true);
            float settleUntil = Time.realtimeSinceStartup + 2.4f;
            while (Time.realtimeSinceStartup < settleUntil) yield return null;
            yield return new WaitForEndOfFrame();
            if (Rod.TipPoint is { } tip)
            {
                var eye = Rod.SmokeFloatEye;
                var bait = Rod.SmokeRigHook;
                Debug.Log($"SMOKE hanging: tip {tip}, float {eye}, hook {bait}, depth {Rod.FloatDepth}");
                var screen = Player.Camera.WorldToViewportPoint(bait);
                Debug.Log($"SMOKE hook in frame {screen:F3}: {Rod.SmokeRigModels}");
                ok &= Rod.LineShown != null && tip.y > eye.y + .15f && eye.y > bait.y + .06f
                    && screen.z > 0f && screen.x > 0f && screen.x < 1f && screen.y > 0f && screen.y < 1f;
            }
            else ok = false;
            var ready = ScreenCapture.CaptureScreenshotAsTexture();
            SaveFull(ready, "rig_ready");
            Destroy(ready);
            // a spot ahead 8-20 m out with at least 1.8 m of water
            var ahead = Player.transform.forward;
            var spot = start + ahead * 12f;
            for (float d = 8f; d < 20f; d += 0.5f)
            {
                var p = start + ahead * d;
                if (-lake.HeightAt(p.x, p.z) >= 1.8f)
                {
                    spot = p;
                    break;
                }
            }
            float depth = -lake.HeightAt(spot.x, spot.z);
            float keepDepth = Rod.FloatDepth;
            Rod.FloatDepth = Mathf.Clamp(depth - 0.35f, 0.4f, 1.2f);
            Rod.SmokeNoBites = true;
            Rod.SmokeCast(spot);
            Debug.Log($"SMOKE rig: cast to {spot} ({depth:0.00} m of water), float depth {Rod.FloatDepth:0.00} m");

            // a camera of its own; tagged the main one while it films, so the underwater pass follows it
            var cam = new GameObject("RigCamera").AddComponent<Camera>();
            cam.depth = Player.Camera.depth + 1f;
            cam.cullingMask = Player.Camera.cullingMask;
            cam.nearClipPlane = 0.01f;
            cam.fieldOfView = 45f;
            cam.allowHDR = true;
            cam.depthTextureMode |= DepthTextureMode.Depth;
            cam.gameObject.AddComponent<PostFx>();
            string playerTag = Player.Camera.tag;
            Player.Camera.tag = "Untagged";
            cam.tag = "MainCamera";

            IEnumerator Snap(string name, System.Func<(Vector3 From, Vector3 At)> view, int frames)
            {
                for (int i = 0; i < frames; i++)
                {
                    var (from, at) = view();
                    cam.transform.SetPositionAndRotation(from, Quaternion.LookRotation(at - from, Vector3.up));
                    yield return null;
                }
                var (f, a) = view();
                cam.transform.SetPositionAndRotation(f, Quaternion.LookRotation(a - f, Vector3.up));
                yield return new WaitForEndOfFrame();
                var shot = ScreenCapture.CaptureScreenshotAsTexture();
                SaveFull(shot, name);
                Destroy(shot);
            }

            // the rig settles: the shot sinks the hook until the line under the float is taut
            yield return new WaitForSecondsRealtime(6f);
            var side = Vector3.Cross(Vector3.up, ahead).normalized;
            (float Taut, float Slant, Vector3 Hook) Measure()
            {
                var eye = Rod.SmokeFloatEye;
                var hook = Rod.SmokeRigHook;
                var leader = hook - eye;
                return (leader.magnitude, Vector3.Angle(Vector3.down, leader), hook);
            }
            var (taut, slant, hookAt) = Measure();
            Debug.Log($"SMOKE rig still: eye {Rod.SmokeFloatEye}, hook {hookAt}, line under the float {taut:0.000} m of {Rod.FloatDepth:0.00}, {slant:0.0} deg off vertical, on the bottom {Rod.SmokeRigOnBottom}");
            if (Mathf.Abs(taut - Rod.FloatDepth) > 0.03f || slant > 12f)
            {
                Debug.Log("SMOKE rig: the hook does not hang taut under the float");
                ok = false;
            }
            (Vector3, Vector3) Above() => (Rod.SmokeFloatEye + side * 1.6f + Vector3.up * 0.35f - ahead * 0.3f, Rod.SmokeFloatEye + Vector3.down * 0.35f);
            (Vector3, Vector3) Under() => ((Rod.SmokeFloatEye + Rod.SmokeRigHook) * 0.5f + side * (1.0f + 0.8f * Rod.FloatDepth) - ahead * 0.2f,
                (Rod.SmokeFloatEye + Rod.SmokeRigHook) * 0.5f);
            (Vector3, Vector3) HookClose() => (Rod.SmokeRigHook + side * 0.18f + Vector3.up * 0.05f, Rod.SmokeRigHook + Vector3.up * 0.04f);
            (Vector3, Vector3) Bank() => (Player.Camera.transform.position + side * 0.6f + Vector3.down * 0.3f, Rod.SmokeFloatEye);
            yield return Snap("rig_side_above", Above, 20);
            yield return Snap("rig_under", Under, 30);
            yield return Snap("rig_hook_close", HookClose, 12);
            yield return Snap("rig_from_bank", Bank, 12);

            // drawn in: the float comes towards the angler, the shot and the hook trail behind it
            Rod.SmokeReel = true;
            yield return new WaitForSecondsRealtime(1.2f);
            (taut, slant, hookAt) = Measure();
            Debug.Log($"SMOKE rig drawn: line under the float {taut:0.000} m, {slant:0.0} deg off vertical (trailing)");
            yield return Snap("rig_under_drawn", Under, 6);
            Rod.SmokeReel = false;
            if (taut < Rod.FloatDepth - 0.05f && !Rod.SmokeRigOnBottom)
            {
                Debug.Log("SMOKE rig: the line under the drawn float went slack");
                ok = false;
            }
            yield return new WaitForSecondsRealtime(2.5f);

            // a fish on: the line runs from the tip to the float and on, taut, to the fish's mouth
            if (Rod.State is RodState.Waiting or RodState.Nibble or RodState.Bite)
            {
                Rod.SmokeHook("Okoń", 0.6f);
                if (Rod.Fight is { } fight)
                    fight.Unbreakable = true;
                yield return new WaitForSecondsRealtime(1.2f);
                if (Rod.State == RodState.Fight)
                {
                    var eye = Rod.SmokeFloatEye;
                    var mouth = Rod.SmokeRigHook;
                    float surface = Waves.HeightAt(eye.x, eye.z, Time.time);
                    Debug.Log($"SMOKE rig fight: float eye {eye} ({eye.y - surface:0.00} m to the surface), mouth {mouth}, float to mouth {(mouth - eye).magnitude:0.000} m of {Rod.FloatDepth:0.00}, line bow {Rod.SmokeLineBow() * 100f:0.0} cm");
                    if ((mouth - eye).magnitude > Rod.FloatDepth + 0.05f)
                        ok = false;
                    var fish = Rod.FishAt;
                    yield return Snap("rig_fight_side", () => ((eye + fish) * 0.5f + side * 2.2f + Vector3.up * 0.3f, (Rod.SmokeFloatEye + Rod.FishAt) * 0.5f), 10);
                    yield return Snap("rig_fight_under", () => ((Rod.SmokeFloatEye + Rod.FishAt) * 0.5f + side * 1.6f + Vector3.down * 0.5f, (Rod.SmokeFloatEye + Rod.FishAt) * 0.5f), 20);

                    // the leaps frame by frame: the fish's pitch (+ nose up), roll and height over the water
                    foreach (bool onSide in new[] { true, false })
                    {
                        Rod.SmokeLeap(onSide);
                        HdLook.SnapExposure(12);
                        var leap = Rod.SmokeLeapShape;
                        if (leap.Duration <= 0f)
                        {
                            Debug.Log("SMOKE rig: no leap");
                            ok = false;
                            break;
                        }
                        string kind = onSide ? "side" : "nose";
                        float most = -90f, last = 0f, lastRoll = 0f;
                        const int steps = 14;
                        for (int k = 0; k <= steps; k++)
                        {
                            float t = leap.Duration * k / steps;
                            Rod.SmokeLeapHold = t;
                            for (int i = 0; i < 3; i++)
                                yield return null;
                            var (pitch, roll, height) = Rod.SmokeFishAttitude();
                            Debug.Log($"SMOKE leap {kind} {k:00} t {t:0.00} s: pitch {pitch:0} deg, roll {roll:0} deg, height {height:0.00} m");
                            if (height > 0.05f)
                                most = Mathf.Max(most, pitch);
                            if (t <= leap.Entry)
                            {
                                last = pitch;
                                lastRoll = roll;
                            }
                            // seen from the side of its flight, a little off, from as far as the leap is high
                            var at = Rod.FishAt;
                            var heading = Rod.SmokeFishHeading;
                            var across = Vector3.Cross(Vector3.up, heading).normalized;
                            float water = Waves.HeightAt(at.x, at.z, Time.time);
                            var from = new Vector3(at.x, water + 0.3f, at.z) + across * 3.2f - heading * 0.6f;
                            var look = new Vector3(at.x, water + 0.3f, at.z);
                            yield return Snap($"leap_{kind}_{k:00}", () => (from, look), k == 0 ? 14 : 2);
                        }
                        Debug.Log($"SMOKE leap {kind}: steepest nose up in the air {most:0} deg, at the re-entry pitch {last:0} roll {lastRoll:0}");
                        if (most < 45f || (onSide ? Mathf.Abs(lastRoll) < 50f : last > -40f))
                        {
                            Debug.Log($"SMOKE leap {kind}: the fish does not leap nose up and fall " + (onSide ? "on its side" : "nose first"));
                            ok = false;
                        }
                        Rod.SmokeLeapHold = null;
                        yield return new WaitForSecondsRealtime(leap.Duration + 0.3f);
                    }
                }
                else
                {
                    Debug.Log($"SMOKE rig: the fight ended at once ({Rod.State})");
                    ok = false;
                }
            }
            else
            {
                Debug.Log($"SMOKE rig: the float is not fishing ({Rod.State})");
                ok = false;
            }
            Rod.SmokeLeapHold = null;
            Rod.SmokeNoBites = false;
            Rod.Reset();
            Rod.FloatDepth = keepDepth;
            cam.tag = "Untagged";
            Player.Camera.tag = playerTag;
            Destroy(cam.gameObject);
            Debug.Log(ok ? "SMOKE OK (rig)" : "SMOKE FAIL (rig)");
            _partFailed |= !ok;
        }

        /// <summary>
        /// FISHSIM_SMOKE_ONLY=hooks: the hook items' factory models (assets/models/hooks). The shop's hook tab (the first
        /// hook, then a camouflage curved shank with its 3D preview), then a float cast out and close-ups under the water
        /// of several hooks with their baits: hook_<id>_<bait>. A failure when a hook model does not load or the bait
        /// model's own hook still shows beside it.
        /// </summary>
        private IEnumerator HookShots()
        {
            bool ok = true;
            Settings.Quality = 3;
            Settings.Apply(Player.Camera);
            GameRoot.ShopAtCounterForShot = true;
            foreach (var (item, shot) in new[] { ((string?)null, "gui_shop_hooks"), ("h_hokuto_curve_6", "gui_shop_hook_curve"),
                         ("h_ironwood_worm_2_0", "gui_shop_hook_worm") })
            {
                GameRoot.ShopShotItem = item;
                GameRoot.ShopShotTab = 3;
                yield return new WaitForSecondsRealtime(1.5f);
                for (int i = 0; i < 8; i++)
                    yield return null;
                yield return new WaitForEndOfFrame();
                var g = ScreenCapture.CaptureScreenshotAsTexture();
                SaveFull(g, shot);
                Destroy(g);
            }
            GameRoot.ShopShotTab = -1;
            GameRoot.ShopShotItem = null;
            GameRoot.ShopAtCounterForShot = false;

            var lake = Player.World.Lake;
            GameRoot.HideHud = true;
            Day.SetWeatherNow(Core.Weather.Clear);
            Day.Hour = 12f;
            Day.Apply();
            var start = lake.StartPoint;
            Player.Place(start, 180f);
            Player.Look(180f, 8f);
            for (int i = 0; i < 10; i++)
                yield return null;
            Rod.ApplyTackle();
            var ahead = Player.transform.forward;
            var spot = start + ahead * 12f;
            for (float d = 8f; d < 20f; d += 0.5f)
            {
                var p = start + ahead * d;
                if (-lake.HeightAt(p.x, p.z) >= 1.8f)
                {
                    spot = p;
                    break;
                }
            }
            float keepDepth = Rod.FloatDepth;
            string keepHook = Rod.Profile.Hook, keepBait = Rod.Profile.Bait;
            Rod.FloatDepth = Mathf.Clamp(-lake.HeightAt(spot.x, spot.z) - 0.35f, 0.4f, 1.2f);
            Rod.SmokeNoBites = true;
            Rod.SmokeCast(spot);
            var cam = new GameObject("HookCamera").AddComponent<Camera>();
            cam.depth = Player.Camera.depth + 1f;
            cam.cullingMask = Player.Camera.cullingMask;
            cam.nearClipPlane = 0.005f;
            cam.fieldOfView = 40f;
            cam.allowHDR = true;
            cam.depthTextureMode |= DepthTextureMode.Depth;
            cam.gameObject.AddComponent<PostFx>();
            string playerTag = Player.Camera.tag;
            Player.Camera.tag = "Untagged";
            cam.tag = "MainCamera";
            yield return new WaitForSecondsRealtime(6f);
            var side = Vector3.Cross(Vector3.up, ahead).normalized;
            // the last three: one hook new, half worn and worn out (stage C: its bend opens by the morph target "open")
            foreach (var (hook, bait, bent) in new[] { ("hak5", "worm", 0f), ("h_hokuto_curve_6", "boilie", 0f), ("h_ironwood_worm_2_0", "worm", 0f),
                         ("h_ostoja_krysztal_14", "maggot", 0f), ("h_fjordline_chinu_10", "corn", 0f), ("h_kaminari_feeder_12", "boilie", 0f), ("hak5", "rosowka", 0f), ("h_borealis_aberdeen_8", "rosowka", 0f),
                         ("hak5", "maggot", 0f), ("h_fjordline_chinu_10", "insect", 0f), ("h_kaminari_match_12", "jetka", 0f), ("h_hokuto_iseama_6", "chrabaszcz", 0f), ("h_fjordline_sode_16", "ochotka", 0f), ("h_borealis_aberdeen_8", "bread", 0f),
                         ("h_targ_okragly_10", "boilie", 0f), ("h_targ_okragly_10", "boilie", 0.5f), ("h_targ_okragly_10", "boilie", 1f) })
            {
                Rod.Profile.Owned.Add(hook);
                Rod.Profile.Hook = hook;
                Rod.Profile.HookBent[hook] = bent;
                if (bait.Length > 0)
                {
                    Rod.Profile.Baits[bait] = 20;
                    Rod.Profile.Bait = bait;
                }
                Rod.ApplyTackle();
                float waited = 0f;
                while (!Rod.SmokeRigSettled && waited < 10f)
                {
                    waited += Time.unscaledDeltaTime;
                    yield return null;
                }
                for (int i = 0; i < 6; i++)
                    yield return null;
                string models = Rod.SmokeRigModels;
                Debug.Log($"SMOKE hooks {hook} + {bait}: {models}");
                if (!models.StartsWith($"hook model hooks/{hook} ") || models.Contains("its own hook shown"))
                {
                    Debug.Log($"SMOKE hooks: {hook} not drawn from its model, or the bait's own hook shows too");
                    ok = false;
                }
                // living baits move by the factory's motion data (free parts in the water)
                if (bait is "worm" or "rosowka" or "maggot" or "ochotka" && models.Contains("moving meshes 0"))
                {
                    Debug.Log($"SMOKE hooks: {bait} has no moving mesh (motion data TEXCOORD_1 not read)");
                    ok = false;
                }
                // a factory hook: what the wire holds is carried onto its wire, nearer to it than the old shift by the bend
                // (not the baits on a hair: they hang from the bend)
                if (hook.StartsWith("h_") && bait is not ("boilie" or "kulka_czosnkowa" or "kulka_plywajaca"))
                {
                    var gap = System.Text.RegularExpressions.Regex.Match(models, @"held part (-?[0-9.]+) -> (-?[0-9.]+) mm");
                    if (!gap.Success)
                    {
                        Debug.Log($"SMOKE hooks: {bait} on {hook} is not fitted to the hook wire");
                        ok = false;
                    }
                    else if (float.Parse(gap.Groups[2].Value, System.Globalization.CultureInfo.InvariantCulture)
                             > float.Parse(gap.Groups[1].Value, System.Globalization.CultureInfo.InvariantCulture) + 0.1f)
                    {
                        Debug.Log($"SMOKE hooks: {bait} on {hook} lies farther from the wire after the fit ({gap.Value})");
                        ok = false;
                    }
                }
                // a see-through part (the mayfly's wings) under the water must be drawn opaque: the underwater pass and
                // the refraction see only opaque depth, and the transparent wing vanished there
                if (models.Contains("see-through parts see-through"))
                {
                    Debug.Log($"SMOKE hooks: {bait}'s see-through parts stay transparent under the water");
                    ok = false;
                }
                if (!models.Contains($"opened {100f * bent:0}%"))
                {
                    Debug.Log($"SMOKE hooks: {hook} worn {bent:0.0} is not opened by {100f * bent:0}%");
                    ok = false;
                }
                float size = Mathf.Max(0.02f, (Tackle.Hook(hook)?.RealSize ?? 10) > 0 ? 0.045f : 0.09f);
                for (int i = 0; i < 12; i++)
                {
                    var at = Rod.SmokeRigHook + Vector3.down * size * 0.25f;
                    var from = at + side * size * 1.3f + ahead * size * 0.25f;
                    cam.transform.SetPositionAndRotation(from, Quaternion.LookRotation(at - from, Vector3.up));
                    yield return null;
                }
                yield return new WaitForEndOfFrame();
                var shot = ScreenCapture.CaptureScreenshotAsTexture();
                SaveFull(shot, bent > 0f ? $"hook_{hook}_{Rod.Profile.Bait}_worn{100f * bent:0}" : $"hook_{hook}_{Rod.Profile.Bait}");
                Rod.Profile.HookBent.Remove(hook);
                Destroy(shot);
            }
            // the bait models in the air on the bank (the same camera, beside the angler): a fault in the model or its
            // material shows here too, the underwater light does not; and the materials as glTFast made them
            var shelf = Player.Camera.transform.position + ahead * 0.6f + Vector3.down * 0.25f;
            foreach (string id in new[] { "worm", "rosowka", "maggot", "corn", "boilie", "insect", "jetka", "chrabaszcz", "ochotka", "bread" })
            {
                string mid = "baits/" + id;
                ModelLibrary.Start(mid);
                float waited = 0f;
                while (!ModelLibrary.Settled(mid) && waited < 10f)
                {
                    waited += Time.unscaledDeltaTime;
                    yield return null;
                }
                var go = ModelLibrary.Spawn(mid);
                if (go == null)
                    continue;
                go.transform.SetPositionAndRotation(shelf, Quaternion.identity);
                foreach (var r in go.GetComponentsInChildren<Renderer>(true))
                {
                    var m = r.sharedMaterial;
                    if (m == null)
                        continue;
                    string Tex(string prop) => m.HasProperty(prop) && m.GetTexture(prop) is { } t ? $"{t.name} {t.width}" : "-";
                    float F(string prop) => m.HasProperty(prop) ? m.GetFloat(prop) : float.NaN;
                    Debug.Log($"SMOKE hooks material {id}/{r.name}: shader {m.shader.name}, base {(m.HasProperty("_BaseColor") ? m.GetColor("_BaseColor") : Color.clear)}, "
                        + $"map {Tex("_BaseColorMap")}, mask {Tex("_MaskMap")}, normal {Tex("_NormalMap")}, smooth {F("_Smoothness"):0.00} "
                        + $"({F("_SmoothnessRemapMin"):0.00}-{F("_SmoothnessRemapMax"):0.00}), metal {F("_Metallic"):0.00}, "
                        + $"emissive {(m.HasProperty("_EmissiveColor") ? m.GetColor("_EmissiveColor") : Color.clear)}, keywords {string.Join(" ", m.shaderKeywords)}");
                }
                var b = new Bounds(shelf, Vector3.zero);
                foreach (var r in go.GetComponentsInChildren<Renderer>())
                    b.Encapsulate(r.bounds);
                float reach = Mathf.Max(b.extents.magnitude, 0.004f);
                for (int i = 0; i < 10; i++)
                {
                    var from = b.center + side * reach * 3.2f + Vector3.up * reach * 0.6f;
                    cam.transform.SetPositionAndRotation(from, Quaternion.LookRotation(b.center - from, Vector3.up));
                    yield return null;
                }
                yield return new WaitForEndOfFrame();
                var air = ScreenCapture.CaptureScreenshotAsTexture();
                SaveFull(air, $"bait_air_{id}");
                Destroy(air);
                Destroy(go);
            }

            Rod.SmokeNoBites = false;
            Rod.Reset();
            Rod.FloatDepth = keepDepth;
            Rod.Profile.Hook = keepHook;
            Rod.Profile.Bait = keepBait;
            Rod.ApplyTackle();
            cam.tag = "Untagged";
            Player.Camera.tag = playerTag;
            Destroy(cam.gameObject);
            Debug.Log(ok ? "SMOKE OK (hooks)" : "SMOKE FAIL (hooks)");
            _partFailed |= !ok;
        }
    }
}

using System.Collections;
using System.IO;
using FishingSim.Core.Methods;
using UnityEngine;

namespace FishingSim.Game
{
    /// <summary>
    /// FISHSIM_SMOKE_ONLY=hud (and the end of the full run): the interface package of 0.23. Rebinding a key (the swap,
    /// the refusals, saved and read back), the cast bar (0 to 100 % and standing, RMB cancels, the release casts with the
    /// power held), the tackle icons against the rod's own state (depth at the end tackle, bottom or not, the spool, the
    /// line clip stopping a cast, the condition colours), the minimap (its painting rate, the angler and the float where
    /// the geometry puts them, the float on water), no HUD part over the reel or the left hand in the angler's view, and
    /// the pictures of the HUD in the default and a moved layout at 1920x1080 and 2560x1440.
    /// </summary>
    public sealed partial class Smoke
    {
        private bool _hudFailed;

        private void HudFail(string why)
        {
            Debug.Log($"SMOKE FAIL hud: {why}");
            _hudFailed = true;
        }

        private IEnumerator HudShot(string name, int frames = 4)
        {
            for (int i = 0; i < frames; i++)
                yield return null;
            yield return new WaitForEndOfFrame();
            var shot = ScreenCapture.CaptureScreenshotAsTexture();
            SaveFull(shot, name);
            Debug.Log($"SMOKE hud shot {name} {shot.width}x{shot.height}");
            Destroy(shot);
        }

        private static IEnumerator Seconds(float s)
        {
            float until = Time.realtimeSinceStartup + s;
            while (Time.realtimeSinceStartup < until)
                yield return null;
        }

        private IEnumerator HudResolution(int width, int height)
        {
            // 2560x1440 is the desktop itself here: borderless full screen; smaller sizes in a window
            var mode = width >= Display.main.systemWidth && height >= Display.main.systemHeight ? FullScreenMode.FullScreenWindow : FullScreenMode.Windowed;
            UnityEngine.Screen.SetResolution(width, height, mode);
            for (int i = 0; i < 40 && (UnityEngine.Screen.width != width || UnityEngine.Screen.height != height); i++)
                yield return null;
            for (int i = 0; i < 6; i++)
                yield return null;
            Debug.Log($"SMOKE hud resolution {UnityEngine.Screen.width}x{UnityEngine.Screen.height} (asked {width}x{height}, {mode})");
        }

        private IEnumerator HudCheck()
        {
            WatchdogSeconds += 420f;
            _hudFailed = false;
            var root = FindAnyObjectByType<GameRoot>();
            if (root == null)
            {
                HudFail("no GameRoot");
                yield break;
            }
            GameRoot.HideHud = false;
            Controls.SimulateNone();

            // ---------------------------------------------------------------- 1. a key rebound, saved and read back
            string dir = Path.Combine(Application.temporaryCachePath, "smoke_hud");
            Directory.CreateDirectory(dir);
            Controls.FilePath = Path.Combine(dir, "controls.cfg");
            if (File.Exists(Controls.FilePath)) File.Delete(Controls.FilePath);
            Controls.ResetAll();
            bool bound = Controls.Rebind(Act.Bail, KeyCode.G, out string swap);
            bool mouse = Controls.Rebind(Act.Sharpen, KeyCode.Mouse3, out _);
            bool refusedLocked = !Controls.Rebind(Act.Pause, KeyCode.P, out _);
            bool refusedReserved = !Controls.Rebind(Act.Shop, KeyCode.F1, out _);
            // the catch's keys may share with the play's (E: use / to the keepnet): no swap across moments
            bool catchShared = Controls.KeyOf(Act.Keep) == Controls.KeyOf(Act.Interact);
            string clashes = Controls.Clashes();
            Controls.Load();            // read back from the file
            bool readBack = Controls.KeyOf(Act.Bail) == KeyCode.G && Controls.KeyOf(Act.Dig) == KeyCode.F
                            && Controls.KeyOf(Act.Sharpen) == KeyCode.Mouse3;
            bool helpShows = root.ControlsHelpText().Contains("<b>G</b> – kabłąk") && root.ControlsHelpText().Contains("<b>Mysz 4</b> – ostrzenie");
            Debug.Log($"SMOKE hud keys: bail->G {bound} ({swap}), sharpen->Mouse4 {mouse}, pause locked {refusedLocked}, F1 reserved {refusedReserved}, " +
                      $"catch shares E {catchShared}, clashes '{clashes}', read back {readBack} (bail {Controls.KeyOf(Act.Bail)}, dig {Controls.KeyOf(Act.Dig)}), F1 card {helpShows}");
            if (!bound || !mouse || !refusedLocked || !refusedReserved || !catchShared || clashes.Length > 0 || !readBack || !helpShows)
                HudFail("rebinding keys");
            Controls.ResetAll();
            File.Delete(Controls.FilePath);
            Controls.FilePath = null;
            Controls.Load();
            if (Controls.KeyOf(Act.Bail) != KeyCode.F || Controls.KeyOf(Act.Cast) != KeyCode.Mouse0)
                HudFail("defaults after the reset");

            // ---------------------------------------------------------------- the angler at the pier, 1920x1080
            yield return HudResolution(1920, 1080);
            HudLayout.ResetAll();
            root.SmokeHudPanel(0);
            Rod.Reset();
            Rod.SmokeClip(null);
            Day.SetWeatherNow(Core.Weather.Clear);
            Day.Hour = 11f;
            Day.Apply();
            var lake = Player.World.Lake;
            Player.Place(lake.StartPoint, 180f);
            Player.Look(180f, 0f);
            Rod.FloatDepth = 1.2f;
            yield return Seconds(0.6f);

            // ---------------------------------------------------------------- 2. the cast bar: 0 -> 100 %, stands, RMB cancels
            if (Rod.State != RodState.Idle || Rod.Blocked || Cursor.lockState != CursorLockMode.Locked)
                Debug.Log($"SMOKE hud cast: before the charge state {Rod.State}, blocked {Rod.Blocked}, cursor {Cursor.lockState}");
            Controls.Simulate(Act.Cast, true);
            float last = 0f, full = -1f, start = Time.realtimeSinceStartup;
            bool rising = true, charged = false;
            int frames = 0;
            while (Time.realtimeSinceStartup - start < 4f)
            {
                yield return null;
                if (Rod.State != RodState.Charging)
                {
                    if (frames > 2) break;
                    continue;
                }
                charged = true;
                frames++;
                float p = Rod.CastPower;
                if (p < last - 1e-4f) rising = false;
                if (p >= 0.999f && full < 0f) full = Time.realtimeSinceStartup - start;
                last = p;
                if (full >= 0f && Time.realtimeSinceStartup - start > full + 1.2f)
                    break;          // stood at 100 % for over a second
            }
            bool stood = full >= 0f && last >= 0.999f && Rod.State == RodState.Charging;
            Debug.Log($"SMOKE hud cast bar: charging {charged}, {frames} frames, only rising {rising}, full after {full:0.00} s, stays {stood} ({last:0.000})");
            if (!charged || !rising || !stood)
                HudFail("the cast bar must fill 0 -> 100 % and stand there");
            yield return HudShot("hud_cast_full");
            int cancelled = Rod.CastCancelled;
            Controls.Simulate(Act.Lift, true);
            for (int i = 0; i < 10 && Rod.State == RodState.Charging; i++)
                yield return null;
            Controls.Simulate(Act.Lift, false);
            Controls.Simulate(Act.Cast, false);
            yield return Seconds(0.8f);
            bool cancelOk = Rod.State == RodState.Idle && Rod.CastCancelled == cancelled + 1 && Rod.CastPower == 0f;
            Debug.Log($"SMOKE hud cast cancel: state {Rod.State}, cancelled {Rod.CastCancelled - cancelled}, power {Rod.CastPower:0.00}");
            if (!cancelOk)
                HudFail("RMB must cancel the cast (no cast, back to the hold)");
            // a release at about 60 %: the cast goes with that power
            Controls.Simulate(Act.Cast, true);
            start = Time.realtimeSinceStartup;
            while (Rod.CastPower < 0.6f && Time.realtimeSinceStartup - start < 4f)
                yield return null;
            float released = Rod.CastPower;
            Controls.Simulate(Act.Cast, false);
            float powerAtCast = -1f;
            start = Time.realtimeSinceStartup;
            while (Rod.State is RodState.Charging or RodState.Flying && Time.realtimeSinceStartup - start < 8f)
            {
                if (Rod.State == RodState.Flying && powerAtCast < 0f)
                    powerAtCast = Rod.CastPower;
                yield return null;
            }
            Debug.Log($"SMOKE hud cast release: power {released:0.00}, at the cast {powerAtCast:0.00}, state {Rod.State}, line out {Rod.LineOut:0.0} m");
            if (Rod.State != RodState.Waiting || Mathf.Abs(powerAtCast - released) > 0.06f || Rod.LineOut < 4f)
                HudFail("releasing LMB must cast with the power held");
            if (Rod.State != RodState.Waiting)
            {
                // the rest needs the end tackle in the water
                Rod.SmokeCast(Player.transform.position + Vector3.back * 18f);
                yield return null;
            }

            // ---------------------------------------------------------------- 3. the icons against the rod's state
            yield return Seconds(0.5f);
            var at = Rod.SmokeEndTackleAt;
            var rd = root.ReadTackle();
            float depth = lake.DepthAt(at.x, at.z);
            bool depthOk = rd.InWater && Mathf.Abs(rd.Depth - depth) < 0.35f;
            bool spoolOk = Mathf.Abs(rd.SpoolLeft - (rd.SpoolCapacity - Rod.LineOut)) < 0.05f
                           && rd.SpoolLow == rd.SpoolLeft < Mathf.Max(rd.SpoolCapacity * 0.2f, 30f) && rd.SpoolCapacity > 10f;
            Debug.Log($"SMOKE hud icons: in water {rd.InWater}, depth {rd.Depth:0.00} (lake {depth:0.00}), spool {rd.SpoolLeft:0.0}/{rd.SpoolCapacity:0.0} m (line out {Rod.LineOut:0.0}), low {rd.SpoolLow}");
            if (!depthOk) HudFail("the ground icon's depth");
            if (!spoolOk) HudFail("the spool icon's metres");
            if (Rod.Method == FishingMethod.Float && depth > 0.9f)
            {
                Rod.FloatDepth = Mathf.Min(depth + 0.8f, 6f);
                // the shot sinks the hook about a third of a metre a second: wait until it lies (at most 15 s)
                float sinkUntil = Time.time + 15f;
                while (!root.ReadTackle().OnBottom && Time.time < sinkUntil)
                    yield return null;
                yield return Seconds(0.5f);
                bool down = root.ReadTackle().OnBottom;
                yield return HudShot("hud_bottom_on");
                Rod.FloatDepth = Mathf.Max(0.3f, depth * 0.4f);
                yield return Seconds(3f);
                var up = root.ReadTackle();
                Debug.Log($"SMOKE hud ground: float set {depth + 0.8f:0.0} m -> on bottom {down}; set {Rod.FloatDepth:0.0} m -> on bottom {up.OnBottom}, {up.OverBottom:0.00} m over it");
                if (!down || up.OnBottom || Mathf.Abs(up.OverBottom - (depth - Rod.FloatDepth)) > 0.35f)
                    HudFail("the ground icon (bottom or not)");
                Rod.FloatDepth = 1.2f;
            }
            else
                Debug.Log($"SMOKE hud ground: method {Rod.Method}, depth {depth:0.0} m, on bottom {rd.OnBottom} (float test skipped)");
            // the condition colours from the profile's wear
            var prof = Rod.Profile;
            string line = prof.Line, hook = prof.Hook;
            float wear0 = prof.WearOf(line), twist0 = prof.TwistOf(line), dull0 = prof.DullOf(hook), bent0 = prof.BentOf(hook);
            prof.LineWear[line] = 0.3f;
            prof.LineTwist[line] = 0f;
            prof.HookDull[hook] = 0.6f;
            prof.HookBent[hook] = 0f;
            rd = root.ReadTackle();
            Color g = GameRoot.HealthColour(1f), y = GameRoot.HealthColour(0.5f), red = GameRoot.HealthColour(0f);
            bool colours = g.g > g.r && red.r > red.g * 1.8f && y.r > 0.8f && y.g > 0.6f && y.b < 0.4f;
            bool gearOk = Mathf.Abs(rd.Line - 0.5f) < 0.01f && rd.Hook < 0.01f && rd.Rod > 0.95f && rd.Reel > 0.999f && colours;
            Debug.Log($"SMOKE hud gear: rod {rd.Rod:0.00}, reel {rd.Reel:0.00}, line {rd.Line:0.00} (wear 0.3), hook {rd.Hook:0.00} (dull 0.6), colours {colours}");
            if (!gearOk) HudFail("the tackle's condition");
            yield return HudShot("hud_icons_worn");
            prof.LineWear[line] = wear0;
            prof.LineTwist[line] = twist0;
            prof.HookDull[hook] = dull0;
            prof.HookBent[hook] = bent0;

            // ---------------------------------------------------------------- 4. the line clip stops the next cast
            float outNow = Rod.LineOut;
            Controls.Simulate(Act.Clip, true);
            yield return null;
            yield return null;
            Controls.Simulate(Act.Clip, false);
            yield return null;
            rd = root.ReadTackle();
            bool clipped = Rod.ClipOn && Mathf.Abs(Rod.ClipDistance - outNow) < 0.5f && rd.ClipOn && Mathf.Abs(rd.ClipAt - Rod.ClipDistance) < 0.01f;
            Rod.Reset();
            yield return Seconds(0.3f);
            Rod.SmokeThrow(1f);
            start = Time.realtimeSinceStartup;
            while (Rod.State == RodState.Flying && Time.realtimeSinceStartup - start < 8f)
                yield return null;
            var landed = Rod.SmokeEndTackleAt;
            float reach = new Vector2(landed.x - Player.transform.position.x, landed.z - Player.transform.position.z).magnitude;
            Debug.Log($"SMOKE hud clip: clipped at {Rod.ClipDistance:0.0} m (line out was {outNow:0.0}) {clipped}; full cast stopped {Rod.StoppedByClip}, state {Rod.State}, line out {Rod.LineOut:0.0} m, {reach:0.0} m from the angler");
            if (!clipped || !Rod.StoppedByClip || Rod.State != RodState.Waiting || Rod.LineOut > Rod.ClipDistance + 0.05f)
                HudFail("the line clip");
            yield return Seconds(0.4f);

            // ---------------------------------------------------------------- 5. the minimap
            var mm = root.MinimapNow;
            if (mm == null || mm.Texture == null)
                HudFail("no minimap");
            else
            {
                int f0 = mm.Frames;
                yield return Seconds(1f);
                int rate = mm.Frames - f0;
                var pos = Player.transform.position;
                var area = root.HudRect(HudItem.Minimap);
                at = Rod.SmokeEndTackleAt;
                // where the float must be: straight-ahead distance up, sideways distance right, by the picture's pose
                float yaw = mm.ShownYaw * Mathf.Deg2Rad;
                var rel = new Vector2(at.x - mm.ShownAt.x, at.z - mm.ShownAt.y);
                float along = rel.x * Mathf.Sin(yaw) + rel.y * Mathf.Cos(yaw), side = rel.x * Mathf.Cos(yaw) - rel.y * Mathf.Sin(yaw);
                float k = area.width * 0.5f / mm.ShownRadius;
                var expect = new Vector2(area.center.x + side * k, area.center.y - along * k);
                var drawn = root.MinimapFloatAt;
                float miss = drawn is { } d ? (d - expect).magnitude : float.PositiveInfinity;
                bool posOk = new Vector2(pos.x - mm.ShownAt.x, pos.z - mm.ShownAt.y).magnitude < 0.6f
                             && Mathf.Abs(Mathf.DeltaAngle(mm.ShownYaw, 180f)) < 4f;
                // the picture's pixel under the float shows the chart's colour of that very place (a mirrored or turned
                // map would show another place's), and that place is water
                int fpx = Mathf.Clamp((int)((side / mm.ShownRadius + 1f) * 0.5f * Minimap.Size), 0, Minimap.Size - 1);
                int fpy = Mathf.Clamp((int)((along / mm.ShownRadius + 1f) * 0.5f * Minimap.Size), 0, Minimap.Size - 1);
                var px = mm.Texture.GetPixel(fpx, fpy);
                var under = mm.WorldAt(fpx, fpy);
                Color chartThere = mm.SourceAt(under.x, under.y);
                bool sameColour = Mathf.Abs(px.r - chartThere.r) < 0.03f && Mathf.Abs(px.g - chartThere.g) < 0.03f
                                  && Mathf.Abs(px.b - chartThere.b) < 0.03f && px.a > 0.5f;
                bool onWater = sameColour && lake.HeightAt(under.x, under.y) < 0f && (under - new Vector2(at.x, at.z)).magnitude < 0.6f;
                int anglers = 0;
                foreach (var (seat, _) in FindAnyObjectByType<Anglers>()?.Spots ?? new System.Collections.Generic.List<(Vector3, Vector3)>())
                    if (new Vector2(seat.x - pos.x, seat.z - pos.z).magnitude < mm.ShownRadius) anglers++;
                Debug.Log($"SMOKE hud minimap: {rate} pictures/s, centre ({mm.ShownAt.x:0.0}, {mm.ShownAt.y:0.0}) vs angler ({pos.x:0.0}, {pos.z:0.0}), yaw {mm.ShownYaw:0} " +
                          $"(view 180), float {along:0.0} m ahead {side:0.0} m right drawn {miss:0.0} px from where it belongs, above the middle {(drawn?.y ?? 0f) < area.center.y}, " +
                          $"its pixel {px} chart there {chartThere} same {sameColour}, water {onWater}, anglers within reach {anglers}");
                if (rate < 8) HudFail($"the minimap paints {rate} pictures a second");
                if (!posOk) HudFail("the minimap's centre or turn");
                if (miss > Mathf.Max(3f, area.width * 0.02f) || drawn?.y >= area.center.y) HudFail("the float's place on the minimap");
                if (!onWater) HudFail("the float is not on water in the minimap's picture");
                Player.Look(90f, 0f);
                // the next picture is painted with the new heading (a busy PC can take a few frames: up to 3 s)
                float turnUntil = Time.realtimeSinceStartup + 3f;
                while (Mathf.Abs(Mathf.DeltaAngle(mm.ShownYaw, 90f)) > 4f && Time.realtimeSinceStartup < turnUntil)
                    yield return null;
                if (Mathf.Abs(Mathf.DeltaAngle(mm.ShownYaw, 90f)) > 4f)
                    HudFail($"the minimap did not turn with the view ({mm.ShownYaw:0} for 90)");
                Player.Look(180f, 0f);
                yield return Seconds(0.4f);
            }

            // ---------------------------------------------------------------- 6. no HUD over the reel or the left hand, the pictures
            foreach (var (w, h) in new[] { (1920, 1080), (2560, 1440) })
            {
                yield return HudResolution(w, h);
                HudLayout.ResetAll();
                Player.Look(180f, 0f);
                yield return Seconds(0.6f);
                HudOverlap(root, $"{w} waiting");
                yield return HudShot($"hud_default_{w}");
                // a moved layout: the minimap and the icons on the left, the clock top right, the bars further left
                HudLayout.SetOffset(HudItem.Minimap, new Vector2(-0.84f, 0.12f));
                HudLayout.SetOffset(HudItem.Status, new Vector2(-0.82f, 0.12f));
                HudLayout.SetOffset(HudItem.Gear, new Vector2(-0.82f, 0.12f));
                HudLayout.SetOffset(HudItem.Clock, new Vector2(0.62f, 0f));
                HudLayout.SetOffset(HudItem.Bars, new Vector2(-0.14f, -0.02f));
                HudLayout.SetOffset(HudItem.Drag, new Vector2(-0.14f, -0.02f));
                HudLayout.SetOffset(HudItem.Tackle, new Vector2(0f, -0.1f));
                yield return Seconds(0.2f);
                HudOverlap(root, $"{w} custom");
                yield return HudShot($"hud_custom_{w}");
                var moved = root.HudRect(HudItem.Minimap);
                if (moved.x > w * 0.2f || moved.x < 0f || moved.yMax > h)
                    HudFail($"the moved minimap at {moved} ({w}x{h})");
                if (w == 1920)
                {
                    root.SmokeHudPanel(1);
                    yield return HudShot("hud_editor_1920");
                    root.SmokeHudPanel(0);
                    GameRoot.SettingsShotTab = 4;
                    yield return HudShot("gui_settings_controls");
                    GameRoot.SettingsShotTab = 5;
                    yield return HudShot("gui_settings_interface");
                    GameRoot.SettingsShotTab = -1;
                    root.SmokeHudPanel(2);
                    yield return HudShot("gui_help");
                    root.SmokeHudPanel(0);
                }
                HudLayout.ResetAll();
            }
            // in the fight (the hands on the crank) at 1920x1080
            yield return HudResolution(1920, 1080);
            if (Rod.State != RodState.Waiting)
                Rod.SmokeCast(Player.transform.position + Vector3.back * 16f);
            Rod.SmokeHook("Płoć", 0.4f);
            Rod.SmokeReel = true;
            yield return Seconds(1f);
            HudOverlap(root, "1920 fight");
            yield return HudShot("hud_fight_1920");
            Rod.SmokeReel = false;
            Rod.Reset();
            Rod.SmokeClip(null);
            Controls.SimulateNone();
            root.SmokeHudPanel(0);
            yield return HudResolution(1600, 900);
            Debug.Log(_hudFailed ? "SMOKE hud: FAILED" : "SMOKE hud: all checks passed");
        }

        /// <summary>No HUD part (default layout) over the reel or the angler's left hand as the eye's camera sees them.</summary>
        private void HudOverlap(GameRoot root, string when)
        {
            var cam = Player.Camera;
            var body = AnglerMotion.PlayerFirst;
            // (name, point, its half thickness in metres: the arm's samples are as wide as the sleeve round them)
            var points = new System.Collections.Generic.List<(string, Vector3, float)> { ("reel foot", Rod.ReelFootPoint, 0f) };
            if (body != null)
            {
                if (body.ReelPoint is { } reel) points.Add(("reel", reel, 0f));
                if (body.LeftHandPoint is { } hand) points.Add(("left hand", hand, 0f));
                if (body.LeftKnucklePoint is { } knuckle) points.Add(("left knuckles", knuckle, 0f));
                // the right hand, forearm and the sleeve up to the elbow and on along the upper arm
                var handR = ModelLibrary.Find(body.transform, "hand_r");
                var elbowR = ModelLibrary.Find(body.transform, "lowerarm_r");
                var shoulderR = ModelLibrary.Find(body.transform, "upperarm_r");
                if (handR != null && elbowR != null)
                {
                    points.Add(("right hand", handR.position, 0.045f));
                    for (int k = 1; k <= 4; k++)
                        points.Add(($"right forearm {k * 25}%", Vector3.Lerp(handR.position, elbowR.position, k * 0.25f), 0.06f));
                    if (shoulderR != null)
                        points.Add(("right sleeve above the elbow", Vector3.Lerp(elbowR.position, shoulderR.position, 0.35f), 0.07f));
                }
                else
                    HudFail($"no right arm bones for the overlap check ({when})");
            }
            float margin = 26f * UnityEngine.Screen.height / 1080f;
            var report = new System.Text.StringBuilder();
            foreach (var (name, p, thick) in points)
            {
                var sp = cam.WorldToScreenPoint(p);
                if (sp.z <= 0f)
                    continue;
                var gp = new Vector2(sp.x, UnityEngine.Screen.height - sp.y);
                // the part's own width on the screen joins the margin
                var side = cam.WorldToScreenPoint(p + cam.transform.right * thick);
                float reach = margin + Mathf.Abs(side.x - sp.x);
                if (gp.x < -reach || gp.y < -reach || gp.x > UnityEngine.Screen.width + reach || gp.y > UnityEngine.Screen.height + reach)
                    continue;
                report.Append($"{name} ({gp.x:0}, {gp.y:0}) ");
                for (int i = 0; i < HudLayout.Count; i++)
                {
                    var r = root.HudRect((HudItem)i);
                    var grown = new Rect(r.x - reach, r.y - reach, r.width + 2f * reach, r.height + 2f * reach);
                    if (grown.Contains(gp))
                        HudFail($"{(HudItem)i} at {r} covers the {name} at {gp} ({when})");
                }
            }
            Debug.Log($"SMOKE hud overlap {when}: {report}");
        }
    }
}

using System;
using System.Collections;
using System.Linq;
using UnityEngine;

namespace FishingSim.Game
{
    /// <summary>
    /// FISHSIM_SMOKE_ONLY=angler: the factory angler (AnglerMotion, stage V0.4). First person at a clear noon: holding,
    /// a cast (charging, the stroke, the follow-through; also from beside the angler, head shown), reeling (a sequence
    /// of frames from the angler's eyes and from beside the reel: angler_reel_seq_*), the strike and the fight; then an
    /// angler by the water from the side through his own cycle (angler_npc_*); last the cost: 200 frames with the body
    /// and without it (CPU and GPU ms). The deviations (gear offset, IK residuals in mm) go to the log every second.
    /// </summary>
    public sealed partial class Smoke
    {
        /// <summary>FISHSIM_SMOKE_EARLY=1: the angler's hands read as before r48, after the frame's Updates and before its
        /// LateUpdates (the first-person rod already placed, the hands still the last frame's); otherwise where the frame
        /// is drawn, after every LateUpdate (Dostęp, 2026-12-14: every first-person hand measurement, to compare).</summary>
        private static readonly bool EarlyRead = Environment.GetEnvironmentVariable("FISHSIM_SMOKE_EARLY") == "1";
        private static readonly WaitForEndOfFrame EndOfFrame = new();

        /// <summary>The next reading of the hands: the next frame's end, or (EarlyRead) the next frame after its Updates.
        /// Always one frame on first (a WaitForEndOfFrame yielded at a frame's end came back in that same frame: the
        /// waits counted each frame twice, r48: the charge at 0.69 after "1.5 s").</summary>
        private static IEnumerator NextReading()
        {
            yield return null;
            if (!EarlyRead)
                yield return EndOfFrame;
        }

        // FISHSIM_FP_FILM=1 with the angler smoke: fixed-rate capture after IK and sleeve corrections.
        private IEnumerator FilmHands(AnglerMotion body)
        {
            bool detail = Environment.GetEnvironmentVariable("FISHSIM_SLEEVE_4K") == "1";
            RenderTexture? target = null;
            var camera = Player.Camera;
            var original = camera.targetTexture;
            bool sweep = Environment.GetEnvironmentVariable("FISHSIM_SWEEP") == "1";
            float yaw = Player.transform.eulerAngles.y;
            float pitch = Mathf.DeltaAngle(0f, camera.transform.localEulerAngles.x);
            int rate = Time.captureFramerate;
            Time.captureFramerate = 30;
            Rod.SmokeNoBites = true;
            bool fought = false, wound = false, held = false;
            float peakWrist = 0f;
            bool hide = GameRoot.HideHud;
            GameRoot.HideHud = true;
            try
            {
                if (detail)
                {
                    target = new RenderTexture(3840, 2160, 24, RenderTextureFormat.ARGB32);
                    target.Create();
                    camera.targetTexture = target;
                }
                int loaded = 0, contacts = 0, airborne = 0;
                float finger = 0f;
                float maxContact = 0f, maxStep = 0f, maxGuide = 0f;
                Vector3 priorAxis = default;
                float maxMiss = 0f, maxBow = 0f, maxRoll = 0f;
                for (int i = 0; i < 330; i++)
                {
                    if (sweep)
                    {
                        float look = i switch
                        {
                            < 85 => pitch,
                            < 116 => Mathf.Lerp(pitch, -80f, (i - 85) / 30f),
                            < 143 => -80f,
                            < 184 => Mathf.Lerp(-80f, 80f, (i - 143) / 40f),
                            < 218 => 80f,
                            < 259 => Mathf.Lerp(80f, -80f, (i - 218) / 40f),
                            < 285 => -80f,
                            _ => Mathf.Lerp(-80f, 80f, (i - 285) / 35f)
                        };
                        Player.Look(yaw, look);
                    }
                    Rod.SmokeCharge = i >= 18 && i < 59;
                    Rod.SmokeReel = i >= 123 && i < 185 || i >= 224 && i < 253 || i >= 287;
                    Rod.SmokeLift = i >= 201 && i < 223 || i >= 255 && i < 285;
                    if (i == 190) Rod.SmokeHook("Szczupak", 2.5f);
                    yield return null;
                    yield return EndOfFrame;
                    var l = Player.Camera.WorldToViewportPoint(body.LeftHandPoint ?? Vector3.zero);
                    var r = Player.Camera.WorldToViewportPoint(body.RightHandPoint ?? Vector3.zero);
                    Debug.Log($"FPFRAME {i} {Rod.State} L {l:F3} R {r:F3} wrist {body.WristLoad:F3} butt {body.ButtContact:F2} knob {body.LeftOnKnob} lift {Rod.ArmLiftShown:F1}");
                    if (Rod.Frame is { } frame && Rod.TipPoint is { } tip)
                    {
                        var cam = camera.transform;
                        var root = cam.InverseTransformPoint(frame.position);
                        var dir = cam.InverseTransformDirection(frame.up);
                        var end = cam.InverseTransformPoint(tip);
                        var wrist = frame.InverseTransformPoint(body.LeftHandPoint ?? frame.position);
                        var crank = frame.InverseTransformPoint(Rod.GripLeft.position);
                        if (Rod.State == RodState.Charging && !Rod.Swinging)
                        {
                            if (priorAxis != Vector3.zero)
                                maxStep = Mathf.Max(maxStep, Vector3.Angle(priorAxis, dir));
                            priorAxis = dir;
                            maxGuide = Mathf.Max(maxGuide, Rod.InRodGuideMissMm(null, true));
                        }
                        if (body.LeftOnKnob && body.ButtContact <= 0f && Rod.State == RodState.Flying)
                        {
                            airborne++;
                            finger = Mathf.Max(finger, body.KnobGapMm);
                            if (body.ViewContactError < 0f || body.KnobGapMm < 0f) _partFailed = true;
                        }
                        if (body.ViewContactError >= 0f && Mathf.Abs(Mathf.DeltaAngle(0f, cam.localEulerAngles.x)) >= Player.BootsPitch - 1f)
                        {
                            maxContact = Mathf.Max(maxContact, body.ViewContactError);
                            contacts++;
                        }
                        Debug.Log(FormattableString.Invariant($"FPTRACE {i} {Mathf.DeltaAngle(0f, cam.localEulerAngles.x):F2} {root.x:F6} {root.y:F6} {root.z:F6} {dir.x:F6} {dir.y:F6} {dir.z:F6} {end.x:F6} {end.y:F6} {end.z:F6} {body.KnobGapMm:F2} {Vector3.Distance(wrist, crank):F6} {Rod.InRodGuideMissMm(null, true):F4} {body.ViewContactError:F4}"));
                    }
                    peakWrist = Mathf.Max(peakWrist, body.WristLoad);
                    maxRoll = Mathf.Max(maxRoll, body.SleeveStep);
                    if (Rod.SmokeTaut)
                    {
                        loaded++;
                        float miss = Rod.InRodGuideMissMm(null, ownView: true);
                        maxMiss = Mathf.Max(maxMiss, miss < 0f ? float.PositiveInfinity : miss);
                        maxBow = Mathf.Max(maxBow, Rod.SmokeLineBow() - Rod.SmokeSagLimit);
                    }
                    held |= Rod.State == RodState.Charging && body.ButtContact >= .99f;
                    fought |= Rod.State == RodState.Fight && Rod.Lifting;
                    wound |= Rod.Reeling && body.LeftOnKnob;
                    Texture2D image;
                    if (target != null)
                    {
                        if (i is not (10 or 22 or 36 or 44 or 58 or 62 or 69 or 105 or 128 or 158 or 182 or 203 or 214 or 227 or 242 or 274 or 304)) continue;
                        var previous = RenderTexture.active;
                        RenderTexture.active = target;
                        image = new Texture2D(target.width, target.height, TextureFormat.RGB24, false);
                        image.ReadPixels(new Rect(0, 0, target.width, target.height), 0, 0);
                        image.Apply(false);
                        RenderTexture.active = previous;
                    }
                    else image = ScreenCapture.CaptureScreenshotAsTexture();
                    if (image == null) { _partFailed = true; yield break; }
                    SaveFull(image, $"hands_{i:000}");
                    Destroy(image);
                }
                Debug.Log($"SMOKE cast step {maxStep:F3} deg, guide miss {maxGuide:F3} mm, extreme contacts {contacts}, anchor error {maxContact:F3} mm");
                Debug.Log($"SMOKE airborne {airborne}, nearest distal joint {finger:F2} mm");
                if (sweep && (airborne < 5 || finger > 28f)) _partFailed = true;
                if (!(maxStep > 0f && maxStep < 5f && maxGuide < 1f) || sweep && (contacts < 60 || !(maxContact <= 1f)))
                    _partFailed = true;
                Debug.Log($"SMOKE line loaded {loaded}, guide miss {maxMiss:F3} mm, excess bow {maxBow * 1000f:F3} mm, sleeve roll per frame {maxRoll:F2} deg");
                if (!(loaded > 0 && maxMiss <= 1f && maxBow <= .002f && maxRoll <= 2f))
                    _partFailed = true;
                if (!held || !wound || !fought || !(peakWrist <= .75f))
                {
                    _partFailed = true;
                    Debug.Log($"SMOKE FAIL hands: butt {held}, crank {wound}, fight {fought}, peak wrist {peakWrist:F2}");
                }
            }
            finally
            {
                if (target != null)
                {
                    camera.targetTexture = original;
                    target.Release();
                    Destroy(target);
                }
                Rod.SmokeCharge = Rod.SmokeLift = Rod.SmokeReel = Rod.SmokeNoBites = false;
                GameRoot.HideHud = hide;
                if (sweep) Player.Look(yaw, pitch);
                Time.captureFramerate = rate;
                Rod.Reset();
            }
        }

        private IEnumerator AnglerShots()
        {
            float since = Time.realtimeSinceStartup;
            AnglerMotion? body = null;
            while (Time.realtimeSinceStartup - since < 120f)
            {
                body = GameObject.Find("AnglerBody")?.GetComponent<AnglerMotion>();
                if (body != null && ModelLibrary.Has(Rod.WantedRodModel) && ModelLibrary.Has(Rod.WantedReelModel))
                    break;
                yield return null;
            }
            if (body == null)
            {
                Debug.Log($"SMOKE FAIL angler: no factory body (present {AnglerMotion.Present}, ready {AnglerMotion.Ready})");
                _partFailed = true;
                yield break;
            }
            AnglerMotion.SmokeLog = true;
            // the elbow trace: the first person's frames from here to the anglers by the water
            AnglerMotion.TraceFirstPerson = true;
            Rod.ApplyTackle();
            Day.SetWeatherNow(Core.Weather.Clear);
            Day.Hour = 12f;
            Day.Apply();
            Player.Place(Player.World.Lake.StartPoint, 180f);
            Player.Look(180f, 22f);
            for (int i = 0; i < 30; i++)
                yield return null;
            if (Environment.GetEnvironmentVariable("FISHSIM_FP_FILM") == "1")
            {
                yield return FilmHands(body);
                yield break;
            }
            yield return AnglerShot("angler_fp_hold");
            Debug.Log($"SMOKE angler hold: {body.Report()}");
            Debug.Log("SMOKE " + body.Diagnose());
            // looking down at the water before the feet (the user's picture of the arm over the rod)
            Player.Look(180f, 45f);
            for (int i = 0; i < 30; i++)
                yield return null;
            yield return AnglerShot("angler_fp_hold_down");
            Debug.Log($"SMOKE angler hold down: {body.Report()}");
            Player.Look(180f, 22f);
            for (int i = 0; i < 10; i++)
                yield return null;
            // FISHSIM_FP_LIVE=<json>: the first-person hold tuned live (AnglerMotion.LiveTune, plus yaw/pitch of the view,
            // quit): whenever the file changes the grip is searched again and live_NNN.png + .txt are written beside it
            string? live = System.Environment.GetEnvironmentVariable("FISHSIM_FP_LIVE");
            if (!string.IsNullOrEmpty(live))
                yield return AnglerLive(body, live!);
            // FISHSIM_ANGLER_FP_ONLY=1: only the first-person holds (tuning the framing without the rest)
            if (System.Environment.GetEnvironmentVariable("FISHSIM_ANGLER_FP_ONLY") == "1")
                yield break;

            // a side camera beside the angler (his right, chest high), the head shown for it
            var side = new GameObject("AnglerSideCam").AddComponent<Camera>();
            side.depth = Player.Camera.depth + 1f;
            side.cullingMask = Player.Camera.cullingMask;
            side.nearClipPlane = 0.05f;
            side.fieldOfView = 45f;
            side.allowHDR = true;
            side.depthTextureMode |= DepthTextureMode.Depth;
            side.gameObject.AddComponent<PostFx>();
            side.enabled = false;
            // FISHSIM_GEAR_ONLY=1: only the gear's close-ups (no side/around shots); FISHSIM_GEAR_BEFORE=1: the game's rod
            // drawn in every camera as before game round 56 (the before/after of the reel off its rod)
            bool gearOnly = System.Environment.GetEnvironmentVariable("FISHSIM_GEAR_ONLY") == "1";
            AnglerMotion.GameRodEverywhere = System.Environment.GetEnvironmentVariable("FISHSIM_GEAR_BEFORE") == "1";
            IEnumerator Side(string name, float distance = 3.2f)
            {
                if (gearOnly)
                    yield break;
                var p = Player.transform;
                var chest = p.position + Vector3.up * 1.15f;
                var from = chest + p.right * distance + p.forward * 0.8f + Vector3.up * 0.2f;
                side.transform.SetPositionAndRotation(from, Quaternion.LookRotation(chest + p.forward * 0.4f - from, Vector3.up));
                AnglerMotion.HideHead = false;
                side.enabled = true;
                yield return null;
                yield return new WaitForEndOfFrame();
                var t = ScreenCapture.CaptureScreenshotAsTexture();
                SaveFull(t, name);
                Destroy(t);
                side.enabled = false;
                AnglerMotion.HideHead = true;
            }
            // the extended control (2026-12-12): the player's body round about (front, 3/4 front right, right side, back)
            // for the review of the posture against the user's reference; NAME_000/045/090/180
            IEnumerator Around(string name, float distance = 3.2f)
            {
                if (gearOnly)
                    yield break;
                var p = Player.transform;
                var chest = p.position + Vector3.up * 1.15f;
                AnglerMotion.HideHead = false;
                side.enabled = true;
                foreach (int deg in new[] { 0, 45, 90, 180 })
                {
                    var dir = Quaternion.AngleAxis(deg, Vector3.up) * p.forward;
                    var from = chest + dir * distance + Vector3.up * 0.2f;
                    side.transform.SetPositionAndRotation(from, Quaternion.LookRotation(chest + p.forward * 0.3f - from, Vector3.up));
                    // a few frames still: the camera's jump between the angles blurred the first frame (game round 55)
                    for (int k = 0; k < 4; k++)
                        yield return null;
                    yield return new WaitForEndOfFrame();
                    var t = ScreenCapture.CaptureScreenshotAsTexture();
                    SaveFull(t, $"{name}_{deg:000}");
                    Destroy(t);
                }
                side.enabled = false;
                AnglerMotion.HideHead = true;
            }
            // the gear's close-ups (game round 56, the coordinator: the user saw the reel off its rod): from the crank's side,
            // square to the rod, the seat in the middle, close (0.55 m) and wide (1.4 m: a second rod nearby shows), the
            // world's body (what every other camera sees) and the first-person body with the game's rod (as the player
            // sees it); NAME_<body>_<close|wide>.png and .json with the drawing's points on the screen, labelled by
            // tools/angler_factory/gear_points.py
            var gearCam = new GameObject("AnglerGearCam").AddComponent<Camera>();
            gearCam.depth = Player.Camera.depth + 3f;
            gearCam.cullingMask = Player.Camera.cullingMask;
            gearCam.nearClipPlane = 0.02f;
            gearCam.fieldOfView = 40f;
            gearCam.allowHDR = true;
            gearCam.depthTextureMode |= DepthTextureMode.Depth;
            gearCam.gameObject.AddComponent<PostFx>();
            gearCam.enabled = false;
            IEnumerator GearClose(string name)
            {
                foreach (var who in new[] { AnglerMotion.PlayerWorld, body })
                {
                    if (who == null || who.GearRod is not { } rodT)
                    {
                        Debug.Log($"SMOKE angler mount {name}: {(who == null ? "no body" : "no factory gear")}");
                        continue;
                    }
                    string tag = who == body ? "fp" : "world";
                    AnglerMotion.AlsoOwnCamera = who == body ? gearCam : null;
                    AnglerMotion.HideHead = false;
                    foreach (var (view, dist) in new[] { ("close", 0.55f), ("wide", 1.4f), ("bare", 0.55f) })
                    {
                        // bare: the gear alone (both player bodies' skin and clothes off for the shot)
                        bool bare = view == "bare";
                        body.ShowBody(!bare);
                        AnglerMotion.PlayerWorld?.ShowBody(!bare);
                        // a few frames still before each shot (no motion blur from the camera's jump)
                        for (int k = 0; k < 4; k++)
                        {
                            var pts0 = who.GearPoints();
                            var seat = pts0.Count > 0 ? pts0.Find(x => x.Name == "ReelMount").At : rodT.position;
                            var from = seat + rodT.right * dist;
                            gearCam.transform.SetPositionAndRotation(from, Quaternion.LookRotation(seat - from, rodT.forward));
                            gearCam.enabled = true;
                            yield return null;
                        }
                        yield return new WaitForEndOfFrame();
                        var t = ScreenCapture.CaptureScreenshotAsTexture();
                        string file = $"{name}_{tag}_{view}";
                        SaveFull(t, file);
                        var sb = new System.Text.StringBuilder("{\"size\": [").Append(t.width).Append(", ").Append(t.height).Append("], \"points\": {");
                        var ci = System.Globalization.CultureInfo.InvariantCulture;
                        bool first = true;
                        foreach (var (n, at) in who.GearPoints())
                        {
                            var sp = gearCam.WorldToScreenPoint(at);
                            float sx = sp.x * t.width / gearCam.pixelWidth, sy = t.height - sp.y * t.height / gearCam.pixelHeight;
                            sb.Append(first ? "" : ", ").Append('"').Append(n).Append("\": [").Append(sx.ToString("0.0", ci)).Append(", ")
                              .Append(sy.ToString("0.0", ci)).Append(", ").Append(sp.z.ToString("0.000", ci)).Append(']');
                            first = false;
                        }
                        sb.Append("}, \"report\": \"").Append(who.MountReport()).Append("\"}");
                        string? dir = System.Environment.GetEnvironmentVariable("FISHSIM_SMOKE_DIR");
                        if (!string.IsNullOrEmpty(dir))
                            System.IO.File.WriteAllText(System.IO.Path.Combine(dir, file + ".json"), sb.ToString());
                        Destroy(t);
                    }
                    gearCam.enabled = false;
                    body.ShowBody(true);
                    AnglerMotion.PlayerWorld?.ShowBody(true);
                    AnglerMotion.AlsoOwnCamera = null;
                    AnglerMotion.HideHead = true;
                    Debug.Log($"SMOKE angler mount {name} {tag}: {who.MountReport()}");
                }
            }
            yield return Side("angler_side_hold");
            yield return Around("angler_around_hold");
            yield return GearClose("gear_hold");

            // FISHSIM_NPC_LIVE=<json>: an angler by the water held at any moment of any clip, seen from anywhere (NpcLive);
            // the rest of the smoke is skipped
            string? npcLive = System.Environment.GetEnvironmentVariable("FISHSIM_NPC_LIVE");
            if (!string.IsNullOrEmpty(npcLive))
            {
                if (FindFirstObjectByType<Anglers>()?.GetComponentInChildren<AnglerMotion>() is { } liveNpc)
                    yield return NpcLive(liveNpc, side, npcLive!);
                else
                    Debug.Log("SMOKE angler live npc: no factory angler by the water");
                yield break;
            }

            // the cast: charging, the stroke, the follow-through
            Rod.Reset();
            Rod.SmokeCharge = true;
            float held = 0f;
            while (held < 0.35f) { held += Time.deltaTime; yield return null; }
            yield return AnglerShot("angler_cast_0_charge");
            while (held < 0.8f) { held += Time.deltaTime; yield return null; }
            yield return Side("angler_cast_1_back_side");
            yield return Around("angler_around_cast_back");
            yield return GearClose("gear_cast_back");
            Debug.Log($"SMOKE angler cast back: power {Rod.CastPower:0.00}, {body.Report()}");
            Rod.SmokeCharge = false;
            float w = 0f;
            while (!Rod.Swinging && w < 4f) { w += Time.deltaTime; yield return null; }
            yield return AnglerShot("angler_cast_2_stroke");
            w = 0f;
            while (w < 0.25f) { w += Time.deltaTime; yield return null; }
            yield return Side("angler_cast_3_follow_side");
            w = 0f;
            while (w < 0.6f) { w += Time.deltaTime; yield return null; }
            yield return AnglerShot("angler_cast_4_after");
            Debug.Log($"SMOKE angler cast: state {Rod.State}, pose {body.Current}, line {Rod.LineOut:0.0} m");
            w = 0f;
            while (Rod.State is RodState.Charging or RodState.Flying && w < 6f) { w += Time.deltaTime; yield return null; }
            for (int i = 0; i < 20; i++)
                yield return null;
            yield return AnglerShot("angler_cast_5_bail");
            Rod.Reset();

            // reeling: the crank and the hand frame by frame (the clip's time follows the game's knob)
            Player.Place(Player.World.Lake.StartPoint, 180f);
            Player.Look(180f, 22f);
            Rod.SmokeCast(Player.transform.position + Player.transform.forward * 16f);
            for (int i = 0; i < 10; i++)
                yield return null;
            Rod.SmokeReel = true;
            for (int i = 0; i < 20; i++)
                yield return null;
            var eye = Player.Camera.transform;
            var close = new GameObject("AnglerReelCam").AddComponent<Camera>();
            close.depth = Player.Camera.depth + 2f;
            close.cullingMask = Player.Camera.cullingMask;
            close.nearClipPlane = 0.01f;
            close.fieldOfView = 40f;
            close.allowHDR = true;
            close.depthTextureMode |= DepthTextureMode.Depth;
            close.gameObject.AddComponent<PostFx>();
            close.enabled = false;
            for (int k = 0; k < 12; k++)
            {
                float step = 0f;
                while (step < 0.08f) { step += Time.deltaTime; yield return null; }
                yield return AnglerShot($"angler_reel_seq_{k:00}");
                if (k % 3 == 0)
                {
                    // like the factory's close-ups: from the angler's left and a little ahead, at both hands
                    var left = Rod.GripLeft.position;
                    var hands = Vector3.Lerp(left, Rod.GripRight.position, 0.4f);
                    var from = hands - eye.right * 0.38f + eye.forward * 0.22f + eye.up * 0.02f;
                    close.transform.SetPositionAndRotation(from, Quaternion.LookRotation(hands - from, eye.up));
                    close.enabled = true;
                    yield return null;
                    yield return new WaitForEndOfFrame();
                    var c = ScreenCapture.CaptureScreenshotAsTexture();
                    SaveFull(c, $"angler_reel_close_{k / 3}");
                    Destroy(c);
                    close.enabled = false;
                }
            }
            Debug.Log($"SMOKE angler reel: {body.Report()}, crank {Rod.CrankTurns:0.00} turns/s, {Rod.MetresPerTurn:0.000} m a turn");
            yield return Side("angler_reel_side");
            yield return Around("angler_around_reel");
            Rod.SmokeReel = true;
            for (int k = 0; k < 3; k++)
            {
                float step = 0f;
                while (step < 0.11f) { step += Time.deltaTime; yield return null; }
                yield return GearClose($"gear_reel_{k}");
            }

            // the strike and the fight
            Rod.SmokeReel = false;
            Rod.SmokeBiteNow();
            w = 0f;
            while (Rod.State != RodState.Bite && w < 40f)
            {
                if (Rod.State == RodState.Waiting)
                    Rod.SmokeBiteNow();
                w += Time.unscaledDeltaTime;
                yield return null;
            }
            if (Rod.State == RodState.Bite)
            {
                Rod.SmokeStrike();
                for (int i = 0; i < 4; i++)
                    yield return null;
                yield return AnglerShot("angler_fight_0_strike");
                w = 0f;
                while (w < 1.2f) { w += Time.deltaTime; yield return null; }
                yield return AnglerShot("angler_fight_1_hold");
                Rod.SmokeReel = true;
                w = 0f;
                while (w < 1f && Rod.State == RodState.Fight) { w += Time.deltaTime; yield return null; }
                yield return AnglerShot("angler_fight_2_reel");
                yield return Side("angler_fight_side");
                yield return Around("angler_around_fight");
                yield return GearClose("gear_fight");
                Debug.Log($"SMOKE angler fight: pose {body.Current}, {body.Report()}");
                Rod.SmokeReel = false;
            }
            else
                Debug.Log($"SMOKE angler: no bite for the fight ({Rod.State})");
            Rod.Reset();

            // an angler by the water from the side through his cycle
            var npc = FindFirstObjectByType<Anglers>()?.GetComponentInChildren<AnglerMotion>();
            if (npc != null)
            {
                var root = npc.transform;
                var chest = root.position + Vector3.up * 1.1f;
                var from = chest + root.right * 3.4f + root.forward * 1.2f + Vector3.up * 0.15f;
                side.transform.SetPositionAndRotation(from, Quaternion.LookRotation(chest + root.forward * 0.6f - from, Vector3.up));
                // the player out of the picture: behind the camera
                var away = from + (from - chest).normalized * 6f;
                Player.Place(new Vector3(away.x, 0f, away.z), 0f);
                side.enabled = true;
                yield return null;
                Debug.Log("SMOKE " + npc.Audit());
                Debug.Log("SMOKE angler gear: " + npc.GearReport() + "; " + Rod.GearReport());
                // the cast on cue, then the cycle: a picture every half second (a short sequence); the elbow trace
                // follows him (his clips and their crossfades) instead of the first person
                AnglerMotion.TraceFirstPerson = false;
                AnglerMotion.TraceNpc = npc;
                npc.Begin(AnglerMotion.Pose.CastPrep);
                for (int k = 0; k < 28; k++)
                {
                    float step = 0f;
                    while (step < 0.5f) { step += Time.deltaTime; yield return null; }
                    yield return new WaitForEndOfFrame();
                    var t = ScreenCapture.CaptureScreenshotAsTexture();
                    SaveFull(t, $"angler_npc_side_{k:00}_{npc.Current}");
                    Destroy(t);
                    if (k % 7 == 0)
                        Debug.Log("SMOKE " + npc.Diagnose());
                    if (k % 2 == 0)
                        Debug.Log($"SMOKE angler npc {k:00} {npc.Current}: " + npc.GripReport());
                }
                // close up from the front three-quarters (the hands on the rod and the reel)
                {
                    var hands = root.position + Vector3.up * 1.05f + root.forward * 0.25f;
                    var at = hands + root.forward * 1.1f + root.right * 0.7f + Vector3.up * 0.25f;
                    side.transform.SetPositionAndRotation(at, Quaternion.LookRotation(hands - at, Vector3.up));
                    side.fieldOfView = 35f;
                    npc.Begin(AnglerMotion.Pose.Reel);
                    float step = 0f;
                    while (step < 1f) { step += Time.deltaTime; yield return null; }
                    yield return new WaitForEndOfFrame();
                    var t = ScreenCapture.CaptureScreenshotAsTexture();
                    SaveFull(t, "angler_npc_hands");
                    Destroy(t);
                    // the grip through the retrieve: a still camera close to the hands from his right-front, then his left-front
                    for (int view = 0; view < 2; view++)
                    {
                        float sign = view == 0 ? 1f : -1f;
                        var aim = root.position + Vector3.up * 1.0f + root.forward * 0.35f;
                        var cam = aim + root.forward * 0.55f + root.right * (0.42f * sign) + Vector3.up * 0.12f;
                        side.transform.SetPositionAndRotation(cam, Quaternion.LookRotation(aim - cam, Vector3.up));
                        side.fieldOfView = 34f;
                        for (int k = 0; k < 6; k++)
                        {
                            float wait = 0f;
                            while (wait < 0.35f) { wait += Time.deltaTime; yield return null; }
                            yield return new WaitForEndOfFrame();
                            t = ScreenCapture.CaptureScreenshotAsTexture();
                            SaveFull(t, $"angler_npc_grip_{(view == 0 ? "prawa" : "lewa")}_{k:00}");
                            Destroy(t);
                            if (k % 3 == 0)
                                Debug.Log($"SMOKE angler grip {view} {k}: " + npc.GripReport());
                        }
                    }
                    // each hand close: the right round the handle from the angler's right, the left on the knob from his left
                    foreach (var (bone, sideSign, shot) in new[] { ("hand_r", 1f, "angler_npc_hand_right"), ("hand_l", -1f, "angler_npc_hand_left") })
                        if (ModelLibrary.Find(npc.transform, bone) is { } hb)
                        {
                            float still = 0f;
                            while (still < 0.6f)
                            {
                                var aim = hb.position + root.forward * 0.05f;
                                var cam = aim + root.right * (0.32f * sideSign) + root.forward * 0.16f + Vector3.up * 0.1f;
                                side.transform.SetPositionAndRotation(cam, Quaternion.LookRotation(aim - cam, Vector3.up));
                                side.fieldOfView = 32f;
                                still += Time.deltaTime;
                                yield return null;
                            }
                            yield return new WaitForEndOfFrame();
                            t = ScreenCapture.CaptureScreenshotAsTexture();
                            SaveFull(t, shot);
                            Destroy(t);
                            Debug.Log($"SMOKE angler {shot}: " + npc.GripReport());
                        }
                    // as the user's drawing: the right hand from his right, square to the handle; the left from in front of the
                    // reel looking back, from behind his left shoulder and square to the knob's axis from the rod's tip side, level
                    // (the drawing's side view of the left hand: the thumb on the knob, the index under it)
                    for (int view = 0; view < 4; view++)
                    {
                        float still = 0f;
                        while (still < 0.6f)
                        {
                            var hv = npc.HandleView;
                            var outer = Vector3.Cross(hv.Axis, hv.Up).normalized;
                            if (Vector3.Dot(outer, root.right) < 0f)
                                outer = -outer;
                            Vector3 aim, cam;
                            if (view == 0)
                            {
                                aim = hv.At + hv.Up * 0.025f;
                                cam = aim + outer * 0.42f;
                            }
                            else if (view == 1)
                            {
                                aim = hv.Knob;
                                cam = aim + hv.Axis * 0.36f - outer * 0.07f - hv.Up * 0.05f;
                            }
                            else if (view == 2)
                            {
                                aim = hv.Knob;
                                cam = aim - hv.Axis * 0.2f - outer * 0.22f + hv.Up * 0.2f;
                            }
                            else
                            {
                                aim = hv.Knob;
                                var across = Vector3.Cross(hv.KnobAxis, Vector3.up).normalized;
                                if (Vector3.Dot(across, hv.Axis) < 0f)
                                    across = -across;
                                cam = aim + across * 0.3f - Vector3.up * 0.02f;
                            }
                            side.transform.SetPositionAndRotation(cam, Quaternion.LookRotation(aim - cam, view == 3 ? Vector3.up : hv.Up));
                            side.fieldOfView = 34f;
                            still += Time.deltaTime;
                            yield return null;
                        }
                        yield return new WaitForEndOfFrame();
                        t = ScreenCapture.CaptureScreenshotAsTexture();
                        var shot = view == 0 ? "angler_npc_rysunek_prawa" : view == 1 ? "angler_npc_rysunek_lewa_przod"
                            : view == 2 ? "angler_npc_rysunek_lewa_gora" : "angler_npc_rysunek_lewa_bok";
                        SaveFull(t, shot);
                        Destroy(t);
                        Debug.Log($"SMOKE angler {shot}: " + npc.GripReport());
                    }
                    // the face: eyes (iris, cornea), brows, hair cards, skin
                    if (ModelLibrary.Find(npc.transform, "Head") is { } head)
                    {
                        var face = head.position + root.up * 0.07f;
                        // the camera still for half a second (a jump in one frame drew HDRP's motion blur over the face)
                        float still = 0f;
                        while (still < 0.6f)
                        {
                            face = head.position + root.up * 0.07f;
                            var cam = face + root.forward * 0.7f + root.right * 0.22f + root.up * 0.02f;
                            side.transform.SetPositionAndRotation(cam, Quaternion.LookRotation(face - cam, Vector3.up));
                            side.fieldOfView = 30f;
                            still += Time.deltaTime;
                            yield return null;
                        }
                        yield return new WaitForEndOfFrame();
                        t = ScreenCapture.CaptureScreenshotAsTexture();
                        SaveFull(t, "angler_npc_face");
                        Destroy(t);
                    }
                    side.fieldOfView = 45f;
                }
                // the trace ends before the poses are held still
                AnglerMotion.TraceNpc = null;
                AnglerMotion.TraceFirstPerson = false;
                if (System.Environment.GetEnvironmentVariable("FISHSIM_SMOKE_DIR") is { Length: > 0 } traceDir)
                    AnglerMotion.WriteTraces(traceDir);
                // FISHSIM_ANGLER_TURN=1: every pose held still and seen from eight sides (0 = in front of him, 90 = his
                // right, 180 = behind, 270 = his left), the whole figure, for the review of each pose
                if (System.Environment.GetEnvironmentVariable("FISHSIM_ANGLER_TURN") == "1")
                {
                    Player.Place(root.position - root.forward * 30f + root.right * 10f, 0f);
                    var poses = new (string Name, AnglerMotion.Pose Pose, string Clip, float U, string? Mark)[]
                    {
                        ("01_trzymanie", AnglerMotion.Pose.Hold, "hold_idle", 0.5f, null),
                        ("02_przygotowanie_rzutu", AnglerMotion.Pose.CastPrep, "cast_prep", 0.8f, null),
                        ("03_zamach_w_tyl", AnglerMotion.Pose.Cast, "cast_overhead_p70", 0.5f, "back"),
                        ("04_wypuszczenie", AnglerMotion.Pose.Cast, "cast_overhead_p70", 0.5f, "release"),
                        ("05_wymach", AnglerMotion.Pose.Cast, "cast_overhead_p70", 0f, "reach"),
                        ("05b_koniec_rzutu", AnglerMotion.Pose.Cast, "cast_overhead_p70", 0.97f, null),
                        ("06_zamkniecie_kablaka", AnglerMotion.Pose.BailCloseCrank, "bail_close_crank", 0.5f, null),
                        ("07_zwijanie", AnglerMotion.Pose.Reel, "reel_loop", 0.25f, null),
                        ("08_zaciecie", AnglerMotion.Pose.Strike, "strike", 0.5f, "pump"),
                        ("09_hol_trzymanie", AnglerMotion.Pose.FightHold, "fight_hold", 0.5f, null),
                        ("10_hol_pompowanie", AnglerMotion.Pose.FightPump, "fight_pump", 0.5f, "pump"),
                        ("11_ladowanie_ryby", AnglerMotion.Pose.Land, "land_hand", 0.6f, "grab"),
                        ("12_hamulec_dokrecanie", AnglerMotion.Pose.DragTighten, "drag_tighten", 0.5f, "drag_turned"),
                        ("13_hamulec_luzowanie", AnglerMotion.Pose.DragLoosen, "drag_loosen", 0.5f, "drag_turned"),
                    };
                    side.fieldOfView = 42f;
                    foreach (var (poseName, pose, clip, u, mark) in poses)
                    {
                        float heldAt;
                        if (mark == "reach")
                        {
                            // the follow-through: the moment after the release when the right hand is farthest forward
                            float release = npc.Still(pose, clip, 0f, "release"), length = npc.Still(pose, clip, 1f);
                            var handR = System.Array.Find(root.GetComponentsInChildren<Transform>(), t => t.name == "hand_r");
                            float bestU = 0.97f, best = float.MinValue;
                            for (float t = release; handR != null && length > 0f && t <= length; t += 0.05f)
                            {
                                npc.Still(pose, clip, t / length);
                                yield return null;
                                yield return new WaitForEndOfFrame();
                                float ahead = Vector3.Dot(handR.position - root.position, root.forward);
                                if (ahead > best) { best = ahead; bestU = t / length; }
                            }
                            heldAt = npc.Still(pose, clip, bestU);
                            Debug.Log($"SMOKE angler turn {poseName}: the right hand {best:0.00} m ahead at its farthest");
                        }
                        else
                            heldAt = npc.Still(pose, clip, u, mark);
                        Debug.Log($"SMOKE angler turn {poseName}: {clip} held at {heldAt:0.00} s");
                        for (int angle = 0; angle < 360; angle += 45)
                        {
                            float still = 0f;
                            while (still < 0.6f)
                            {
                                var aim = root.position + Vector3.up * 1.0f + root.forward * 0.25f;
                                float a = angle * Mathf.Deg2Rad;
                                var cam = aim + (root.forward * Mathf.Cos(a) + root.right * Mathf.Sin(a)) * 3.8f + Vector3.up * 0.15f;
                                // never under the ground (the bank rises behind him)
                                if (Physics.Raycast(cam + Vector3.up * 30f, Vector3.down, out var hit, 60f) && cam.y < hit.point.y + 0.6f)
                                    cam.y = hit.point.y + 0.6f;
                                side.transform.SetPositionAndRotation(cam, Quaternion.LookRotation(aim - cam, Vector3.up));
                                still += Time.deltaTime;
                                yield return null;
                            }
                            yield return new WaitForEndOfFrame();
                            var turnShot = ScreenCapture.CaptureScreenshotAsTexture();
                            SaveFull(turnShot, $"angler_turn_{poseName}_{angle:000}");
                            Destroy(turnShot);
                        }
                        // both hands close up: the right from his right front, the left from his left front, a little above
                        foreach (var (handName, sign) in new[] { ("hand_r", 1f), ("hand_l", -1f) })
                        {
                            var hand = System.Array.Find(root.GetComponentsInChildren<Transform>(), t => t.name == handName);
                            if (hand == null)
                                continue;
                            side.fieldOfView = 30f;
                            float still = 0f;
                            while (still < 0.6f)
                            {
                                var aim = hand.position + hand.up * 0.04f;
                                var cam = aim + (root.forward * 0.75f + root.right * (0.55f * sign) + Vector3.up * 0.35f).normalized * 0.5f;
                                side.transform.SetPositionAndRotation(cam, Quaternion.LookRotation(aim - cam, Vector3.up));
                                still += Time.deltaTime;
                                yield return null;
                            }
                            yield return new WaitForEndOfFrame();
                            var handShot = ScreenCapture.CaptureScreenshotAsTexture();
                            SaveFull(handShot, $"angler_turn_{poseName}_{(handName == "hand_r" ? "dlon_prawa" : "dlon_lewa")}");
                            Destroy(handShot);
                            side.fieldOfView = 42f;
                        }
                        Debug.Log($"SMOKE angler turn {poseName}: " + npc.GripReport());
                    }
                    npc.Still(AnglerMotion.Pose.Hold, null);
                    side.fieldOfView = 45f;
                }
                // the levels of detail
                if (npc.GetComponent<LODGroup>() is { } group)
                {
                    var lods = group.GetLODs();
                    for (int i = 0; i < lods.Length; i++)
                    {
                        long tris = 0;
                        foreach (var r in lods[i].renderers)
                            if (r is SkinnedMeshRenderer s && s.sharedMesh != null)
                                for (int sm = 0; sm < s.sharedMesh.subMeshCount; sm++) tris += s.sharedMesh.GetIndexCount(sm) / 3;
                            else if (r != null && r.TryGetComponent<MeshFilter>(out var mf) && mf.sharedMesh != null)
                                for (int sm = 0; sm < mf.sharedMesh.subMeshCount; sm++) tris += mf.sharedMesh.GetIndexCount(sm) / 3;
                        Debug.Log($"SMOKE angler lod {i}: {lods[i].renderers.Length} renderers, {tris} triangles, to {lods[i].screenRelativeTransitionHeight:0.000} of the screen");
                    }
                }
                side.enabled = false;
            }
            else
            {
                Debug.Log("SMOKE FAIL angler: no factory angler by the water");
                _partFailed = true;
            }
            Destroy(side.gameObject);
            Destroy(close.gameObject);

            // the cost: the first-person body on and off (VSync and the frame limit off)
            Player.Place(Player.World.Lake.StartPoint, 180f);
            Player.Look(180f, 22f);
            int keepVsync = QualitySettings.vSyncCount, keepRate = Application.targetFrameRate;
            QualitySettings.vSyncCount = 0;
            Application.targetFrameRate = -1;
            var timing = new FrameTiming[1];
            foreach (bool on in new[] { true, false, true })
            {
                body.gameObject.SetActive(on);
                for (int i = 0; i < 30; i++)
                    yield return null;
                double cpu = 0, gpu = 0;
                int frames = 0, timed = 0;
                float worst = 0f, t0 = Time.realtimeSinceStartup, last = t0;
                for (int i = 0; i < 200; i++)
                {
                    yield return null;
                    float now = Time.realtimeSinceStartup;
                    worst = Mathf.Max(worst, now - last);
                    last = now;
                    frames++;
                    FrameTimingManager.CaptureFrameTimings();
                    if (FrameTimingManager.GetLatestTimings(1, timing) > 0 && timing[0].gpuFrameTime > 0)
                    {
                        gpu += timing[0].gpuFrameTime;
                        cpu += timing[0].cpuMainThreadFrameTime;
                        timed++;
                    }
                }
                float avg = (Time.realtimeSinceStartup - t0) / frames * 1000f;
                Debug.Log($"SMOKE angler perf body {(on ? "on" : "off")}: {avg:0.00} ms a frame ({1000f / avg:0} FPS), worst {worst * 1000f:0.0} ms, " +
                          $"CPU main {(timed > 0 ? cpu / timed : -1):0.00} ms, GPU {(timed > 0 ? gpu / timed : -1):0.00} ms");
            }
            QualitySettings.vSyncCount = keepVsync;
            Application.targetFrameRate = keepRate;
            AnglerMotion.SmokeLog = false;
        }

        private IEnumerator AnglerLive(AnglerMotion body, string path)
        {
            string dir = System.IO.Path.GetDirectoryName(path) ?? ".";
            Debug.Log($"SMOKE angler live: watching {path} (40 min at most)");
            var last = DateTime.MinValue;
            float until = Time.realtimeSinceStartup + 40f * 60f, yaw = 180f, pitch = 22f;
            int n = 0;
            while (Time.realtimeSinceStartup < until)
            {
                var stamp = System.IO.File.Exists(path) ? System.IO.File.GetLastWriteTimeUtc(path) : DateTime.MinValue;
                if (stamp != last && stamp != DateTime.MinValue)
                {
                    last = stamp;
                    Newtonsoft.Json.Linq.JObject? j = null;
                    try
                    {
                        j = Newtonsoft.Json.Linq.JObject.Parse(System.IO.File.ReadAllText(path));
                    }
                    catch (Exception e)
                    {
                        Debug.Log($"SMOKE angler live: unreadable {path}: {e.Message}");
                    }
                    if (j != null)
                    {
                        if (j.Value<bool?>("quit") == true)
                            break;
                        yaw = j.Value<float?>("yaw") ?? yaw;
                        pitch = j.Value<float?>("pitch") ?? pitch;
                        string set = AnglerMotion.LiveTune(j);
                        Player.Look(yaw, pitch);
                        GripArms.SeatOnScreen = AnglerMotion.FirstPersonSeat;
                        GripArms.FrameOnly(Player.Camera, Rod);
                        body.Regrip();
                        for (int i = 0; i < 25; i++)
                            yield return null;
                        string name = $"live_{n:000}";
                        yield return AnglerShot(name);
                        // "side": the same moment from the angler's right (the head shown), like the smoke's side shots
                        if (j.Value<bool?>("side") == true)
                        {
                            var cam = new GameObject("AnglerLiveSide").AddComponent<Camera>();
                            cam.depth = Player.Camera.depth + 1f;
                            cam.cullingMask = Player.Camera.cullingMask;
                            cam.nearClipPlane = 0.05f;
                            cam.fieldOfView = 45f;
                            cam.allowHDR = true;
                            cam.depthTextureMode |= DepthTextureMode.Depth;
                            cam.gameObject.AddComponent<PostFx>();
                            var p = Player.transform;
                            var chest = p.position + Vector3.up * 1.15f;
                            var from = chest + p.right * 3.2f + p.forward * 0.8f + Vector3.up * 0.2f;
                            cam.transform.SetPositionAndRotation(from, Quaternion.LookRotation(chest + p.forward * 0.4f - from, Vector3.up));
                            AnglerMotion.HideHead = false;
                            yield return null;
                            yield return AnglerShot(name + "_side");
                            AnglerMotion.HideHead = true;
                            Destroy(cam.gameObject);
                        }
                        System.IO.File.WriteAllText(System.IO.Path.Combine(dir, name + ".txt"), $"yaw {yaw} pitch {pitch} {set}\n{body.HeightReport()}\n{body.Report()}\n");
                        Debug.Log($"SMOKE angler live {name}: yaw {yaw} pitch {pitch} {set}");
                        n++;
                    }
                }
                yield return new WaitForSecondsRealtime(0.3f);
            }
            Debug.Log($"SMOKE angler live: done after {n} pictures");
        }

        /// <summary>
        /// The live review of an angler by the water: whenever <paramref name="path"/> changes it is read (fields keep
        /// their last value): clip, t (s) or u (0..1 of the clip) or mark (back, release, pump or one of the clip's
        /// events; "" clears it), yaw (deg round him: 0 in front, 90 his right, 180 behind), dist (m from the aim), up
        /// (m over the aim), aim (body, head, hand_r, hand_l), fov, quit. The pose is held, the camera set, and
        /// npc_NNN.png + .txt (the moment, the camera, GripReport) are written beside the file.
        /// </summary>
        private IEnumerator NpcLive(AnglerMotion npc, Camera side, string path)
        {
            string dir = System.IO.Path.GetDirectoryName(path) ?? ".";
            var root = npc.transform;
            var bones = root.GetComponentsInChildren<Transform>(true);
            Transform? Bone(string n) => System.Array.Find(bones, b => b.name == n);
            // "female": true/false picks the first angler with that body (the solver session's before/after shots)
            void Pick(bool female)
            {
                if (npc.IsFemale == female)
                    return;
                foreach (var other in FindFirstObjectByType<Anglers>()!.GetComponentsInChildren<AnglerMotion>())
                    if (other.IsFemale == female)
                    {
                        npc.Still(AnglerMotion.Pose.Hold, null);
                        npc = other;
                        root = npc.transform;
                        bones = root.GetComponentsInChildren<Transform>(true);
                        Player.Place(root.position - root.forward * 30f + root.right * 10f, 0f);
                        Debug.Log($"SMOKE angler live npc: now {root.name} ({(female ? "female" : "male")} body)");
                        return;
                    }
                Debug.Log($"SMOKE angler live npc: no {(female ? "female" : "male")} angler by the water");
            }
            Player.Place(root.position - root.forward * 30f + root.right * 10f, 0f);
            AnglerMotion.HideHead = false;
            side.enabled = true;
            Debug.Log($"SMOKE angler live npc: watching {path} (40 min at most)");
            string clip = "hold_idle", aim = "body", mark = "";
            float u = 0.5f, yaw = 45f, dist = 3.8f, up = 0.15f, fov = 42f;
            float? at = null;
            var last = DateTime.MinValue;
            float until = Time.realtimeSinceStartup + 40f * 60f;
            int n = 0;
            while (Time.realtimeSinceStartup < until)
            {
                var stamp = System.IO.File.Exists(path) ? System.IO.File.GetLastWriteTimeUtc(path) : DateTime.MinValue;
                if (stamp == last || stamp == DateTime.MinValue)
                {
                    yield return new WaitForSecondsRealtime(0.3f);
                    continue;
                }
                last = stamp;
                Newtonsoft.Json.Linq.JObject? j = null;
                try
                {
                    j = Newtonsoft.Json.Linq.JObject.Parse(System.IO.File.ReadAllText(path));
                }
                catch (Exception e)
                {
                    Debug.Log($"SMOKE angler live npc: unreadable {path}: {e.Message}");
                }
                if (j == null)
                    continue;
                if (j.Value<bool?>("quit") == true)
                    break;
                if (j.Value<bool?>("female") is bool fem)
                    Pick(fem);
                // "hour": the time of day for the shot (18.6 golden hour, 12 noon); "weather": clear, cloudy or rain
                if (j.Value<float?>("hour") is float hour)
                    Day.Hour = hour;
                if (j.Value<string?>("weather") is { } weather)
                    Day.SetWeatherNow(weather switch { "cloudy" => Core.Weather.Cloudy, "rain" => Core.Weather.Rain, _ => Core.Weather.Clear });
                clip = j.Value<string?>("clip") ?? clip;
                aim = j.Value<string?>("aim") ?? aim;
                mark = j.Value<string?>("mark") ?? mark;
                if (j["t"] != null) { at = j.Value<float>("t"); }
                if (j["u"] != null) { u = j.Value<float>("u"); at = null; }
                yaw = j.Value<float?>("yaw") ?? yaw;
                dist = j.Value<float?>("dist") ?? dist;
                up = j.Value<float?>("up") ?? up;
                fov = j.Value<float?>("fov") ?? fov;
                var pose = clip switch
                {
                    "cast_prep" => AnglerMotion.Pose.CastPrep,
                    "bail_close_crank" => AnglerMotion.Pose.BailCloseCrank,
                    "reel_loop" => AnglerMotion.Pose.Reel,
                    "strike" => AnglerMotion.Pose.Strike,
                    "fight_hold" => AnglerMotion.Pose.FightHold,
                    "fight_pump" => AnglerMotion.Pose.FightPump,
                    "land_hand" => AnglerMotion.Pose.Land,
                    "drag_tighten" => AnglerMotion.Pose.DragTighten,
                    "drag_loosen" => AnglerMotion.Pose.DragLoosen,
                    _ when clip.StartsWith("cast_", StringComparison.Ordinal) => AnglerMotion.Pose.Cast,
                    _ => AnglerMotion.Pose.Hold,
                };
                float held;
                if (at is { } seconds)
                {
                    float length = npc.Still(pose, clip, 1f);
                    held = npc.Still(pose, clip, length > 0f ? Mathf.Clamp01(seconds / length) : 0f);
                }
                else
                    held = npc.Still(pose, clip, u, mark.Length > 0 ? mark : null);
                if (held < 0f)
                {
                    Debug.Log($"SMOKE angler live npc: no clip {clip}");
                    continue;
                }
                side.fieldOfView = fov;
                float still = 0f;
                while (still < 0.6f)
                {
                    var target = aim switch
                    {
                        "head" => (Bone("Head")?.position ?? root.position + Vector3.up * 1.55f) + Vector3.up * 0.05f,
                        "hand_r" or "hand_l" when Bone(aim) is { } hand => hand.position + hand.up * 0.04f,
                        _ => root.position + Vector3.up * 1.0f + root.forward * 0.25f,
                    };
                    float a = yaw * Mathf.Deg2Rad;
                    var cam = target + (root.forward * Mathf.Cos(a) + root.right * Mathf.Sin(a)) * dist + Vector3.up * up;
                    if (Physics.Raycast(cam + Vector3.up * 30f, Vector3.down, out var hit, 60f) && cam.y < hit.point.y + 0.3f)
                        cam.y = hit.point.y + 0.3f;
                    side.transform.SetPositionAndRotation(cam, Quaternion.LookRotation(target - cam, Vector3.up));
                    still += Time.deltaTime;
                    yield return null;
                }
                string name = $"npc_{n:000}";
                yield return AnglerShot(name);
                string head = $"clip {clip} t {held:0.000} s{(at == null && mark.Length > 0 ? " mark " + mark : "")} yaw {yaw} dist {dist} up {up} aim {aim} fov {fov}";
                System.IO.File.WriteAllText(System.IO.Path.Combine(dir, name + ".txt"), $"{head}\n{npc.GripReport()}\n");
                Debug.Log($"SMOKE angler live npc {name}: {head}");
                n++;
            }
            npc.Still(AnglerMotion.Pose.Hold, null);
            side.enabled = false;
            Debug.Log($"SMOKE angler live npc: done after {n} pictures");
        }

        /// <summary>
        /// FISHSIM_SMOKE_ONLY=view3 (version 0.22): the view from behind the angler (key C, Player.SetThirdPerson) through
        /// play: the hold in first and third person, then in third person the cast, the reeling and the fight, and the
        /// fight again from the eyes. Writes view_*.png and fails if the camera behind does not take over the frame.
        /// </summary>
        /// <summary>
        /// The anglers by the water (the user on 0.22.3: seven, a multiplayer session's look): seven on dry level bank 25 m
        /// and more apart, none in another's or the village's solids, both bodies, three methods, every one's own rod;
        /// two minutes of their fishing: poses gone through, rigs out and in, the line through every guide, both wrists
        /// within 60 % of their range, their code time and triangles; pictures of a few close up and from afar.
        /// </summary>
        /// <summary>The left arm through a stretch of cranking on the knob (the user on 0.22.3: the motion from the
        /// shoulder, the elbow, wrist and fingers nearly still, the back of the hand to the sky): the largest swing of the
        /// elbow's angle and of the wrist's flexion and deviation within one stretch, the back's widest tilt from the sky
        /// and the hand's drift on the knob.</summary>
        private sealed class CrankWatch
        {
            public string Name = "";
            private bool _in;
            private float _eLo, _eHi, _fLo, _fHi, _dLo, _dHi, _turned, _lastPhase;
            public float ElbowSwing, FlexSwing, DevSwing, BackTilt, Drift, Lowest = 9f, Clavicle, RawDev, ReachSwing, RollRateHi;
            private float _rollHi, _bLo = float.MaxValue, _bHi;
            private float _rLo, _rHi, _dtSum, _useAcross, _useUp;
            private int _n;
            private readonly System.Text.StringBuilder _turnFrames = new();
            public int Frames, Stretches, LongFrames;
            // the pose's crossfades into and out of reeling (FightHold <-> Reel), measured apart (Dostęp's (a)): the elbow
            // smooth, at most TransitionSpeed deg/s and never turning back through the fade
            private const float TransitionSpeed = 120f, TransitionBack = 1f;
            private bool _tIn;
            private float _tLast, _tSpeed, _tExtreme, _tDir;
            private int _tBacks;
            private readonly System.Text.StringBuilder _tFrames = new();
            public float TransitionMaxSpeed;
            public int Transitions, TransitionReversals;

            public void Note(AnglerMotion m, bool cranking)
            {
                // read at the frame's end, what changed since the last reading changed in this frame (its time); read
                // before the LateUpdates (EarlyRead), it changed in the last frame, so over that frame's time
                _dtChangeBefore = _dtChange;
                _dtChange = !EarlyRead ? Time.deltaTime : _dtPrev > 0f ? _dtPrev : Time.deltaTime;
                _dtPrev = Time.deltaTime;
                // a long frame and the one after it (the catch-up) apart: measured on their own (Hitch*: the game's speeds
                // in deg/s must stay the same through a hitch, Dostęp 2026-12-14) and left out of the steady figures
                bool longFrame = _dtChange > 0.05f || _dtChangeBefore > 0.05f;
                NoteTransition(m, longFrame);
                NoteEntry(m, longFrame);
                // FISHSIM_SMOKE_HITCH: a 100 ms frame every 20 frames while reeling (the entries and the turns; not the
                // cast's charge: the game's time runs at most 50 ms a frame, so hitches there slowed the charge, r41h)
                if (HitchEvery > 0 && cranking && Time.frameCount % HitchEvery == 0)
                    System.Threading.Thread.Sleep(100);
                NoteCrankPath(m);
                // a turn counts only in the settled reeling pose (no crossfade in it) and without the screenshots' long
                // frames (110-120 ms: the crank went 50 deg in one): a long frame still turns the crank but is left out of
                // the turn's figures, and counted
                if (!cranking || !m.LeftOnKnob || m.KeyKnob == null || m.Current != AnglerMotion.Pose.Reel || m.PoseFade > 0.001f)
                {
                    Close();
                    return;
                }
                var (fl, dv) = m.LeftWrist;
                if (!_in)
                {
                    _in = true;
                    _eLo = _eHi = m.LeftElbowBend;
                    _rLo = _rHi = m.LeftReach;
                    _fLo = _fHi = fl;
                    _dLo = _dHi = dv;
                    _turned = 0f;
                    _lastPhase = m.CrankPhase;
                    _n = 0;
                    _dtSum = 0f;
                    _useAcross = _useUp = 0f;
                    _turnFrames.Clear();
                }
                if (longFrame)
                {
                    LongFrames++;
                    _turned += Mathf.Abs(Mathf.DeltaAngle(_lastPhase, m.CrankPhase));
                    _lastPhase = m.CrankPhase;
                    return;
                }
                Frames++;
                _n++;
                _dtSum += Time.deltaTime;
                if (_turnFrames.Length < 8000)
                    _turnFrames.Append($"\n  phase {m.CrankPhase:0} elbow {m.LeftElbowBend:0.0} wrist {fl:0.0}/{dv:0.0} back {m.BackTilt:0.0} roll {m.KeyRollNow:0.0} dt {Time.deltaTime * 1000f:0} ms {m.RestInfo}");
                _useAcross = Mathf.Max(_useAcross, m.ClavicleUse.x);
                _useUp = Mathf.Max(_useUp, m.ClavicleUse.y);
                Clavicle = Mathf.Max(Clavicle, m.ClavicleShift.magnitude);
                RawDev = Mathf.Max(RawDev, Mathf.Abs(m.ReachDeviation));
                _rollHi = Mathf.Max(_rollHi, m.KeyRollRate);
                _bLo = Mathf.Min(_bLo, m.BackTilt); _bHi = Mathf.Max(_bHi, m.BackTilt);
                _rLo = Mathf.Min(_rLo, m.LeftReach); _rHi = Mathf.Max(_rHi, m.LeftReach);
                _eLo = Mathf.Min(_eLo, m.LeftElbowBend); _eHi = Mathf.Max(_eHi, m.LeftElbowBend);
                _fLo = Mathf.Min(_fLo, fl); _fHi = Mathf.Max(_fHi, fl);
                _dLo = Mathf.Min(_dLo, dv); _dHi = Mathf.Max(_dHi, dv);
                _turned += Mathf.Abs(Mathf.DeltaAngle(_lastPhase, m.CrankPhase));
                _lastPhase = m.CrankPhase;
                // measured per whole turn of the crank (the user's rule): the slower changes of the pose between turns
                // (a spinning angler's rod rising and falling through the retrieve) are not the crank's
                if (_turned >= 360f)
                {
                    Close();
                    Note(m, cranking);
                    return;
                }
                BackTilt = Mathf.Max(BackTilt, m.BackTilt);
                Drift = Mathf.Max(Drift, m.KeyState.DriftMm);
                Lowest = Mathf.Min(Lowest, m.LeftElbow.Drop);
            }

            public void Close()
            {
                // a stretch counts once the crank went a whole turn round in it
                if (_in && _turned >= 350f)
                {
                    Stretches++;
                    ElbowSwing = Mathf.Max(ElbowSwing, _eHi - _eLo);
                    // each turn on its own (the spread between runs on the same build: Dostęp on view3 r17/r19/r19b)
                    RollRateHi = Mathf.Max(RollRateHi, _rollHi);
                    Debug.Log($"SMOKE crank turn {Name} {Stretches}: elbow {_eLo:0.0}..{_eHi:0.0} deg (swing {_eHi - _eLo:0.0}), reach {(_rHi - _rLo) * 1000f:0} mm, " +
                              $"the hand's turn on the knob up to {_rollHi:0} deg/s, the back of the hand {_bLo:0}..{_bHi:0} deg from the sky, " +
                              $"wrist flexion {_fHi - _fLo:0.0} deviation {_dHi - _dLo:0.0} deg, {_n} frames, {(_n > 0 ? _dtSum / _n * 1000f : 0f):0.0} ms a frame, " +
                              $"clavicle room used across {_useAcross * 100f:0} % up/down {_useUp * 100f:0} %" +
                              (_eHi - _eLo > 5f || _fHi - _fLo > 5f || _dHi - _dLo > 5f || _bHi > 20f ? _turnFrames.ToString() : ""));
                    ReachSwing = Mathf.Max(ReachSwing, _rHi - _rLo);
                    FlexSwing = Mathf.Max(FlexSwing, _fHi - _fLo);
                    DevSwing = Mathf.Max(DevSwing, _dHi - _dLo);
                }
                _in = false;
                (_rollHi, _bLo, _bHi) = (0f, float.MaxValue, 0f);
            }

            private void NoteTransition(AnglerMotion m, bool longFrame)
            {
                // (only between holding the fight and reeling, Dostęp's (a); the hand's way from the rest onto the knob is
                // the rest's own)
                bool fading = m.Current is AnglerMotion.Pose.Reel or AnglerMotion.Pose.FightHold
                              && m.PreviousPose is AnglerMotion.Pose.Reel or AnglerMotion.Pose.FightHold && m.PoseFade > 0.001f && m.LeftOnKnob;
                float e = m.LeftElbowBend;
                if (!fading)
                {
                    if (_tIn)
                        EndTransition(m);
                    return;
                }
                if (!_tIn)
                {
                    _tIn = true;
                    _tLast = _tExtreme = e;
                    _tSpeed = 0f;
                    _tDir = 0f;
                    _tBacks = 0;
                    _tFrames.Clear();
                    _tFrames.Append($"\n  elbow {e:0.0} dt {Time.deltaTime * 1000f:0} ms {m.RestInfo}");
                    return;
                }
                float dt = _dtChange;
                if (_tFrames.Length < 6000)
                    _tFrames.Append($"\n  elbow {e:0.0} dt {dt * 1000f:0} ms {m.RestInfo}");
                if (!longFrame && dt > 1e-4f)
                    _tSpeed = Mathf.Max(_tSpeed, Mathf.Abs(e - _tLast) / dt);
                // a turn back counts once the elbow went TransitionBack deg against its way from the furthest it got
                if (_tDir == 0f)
                {
                    if (Mathf.Abs(e - _tExtreme) > TransitionBack)
                    {
                        _tDir = Mathf.Sign(e - _tExtreme);
                        _tExtreme = e;
                    }
                }
                else if ((e - _tExtreme) * _tDir > 0f)
                    _tExtreme = e;
                else if (Mathf.Abs(e - _tExtreme) > TransitionBack)
                {
                    _tBacks++;
                    _tDir = -_tDir;
                    _tExtreme = e;
                }
                _tLast = e;
            }

            // the left hand from its rest onto the knob as the reeling starts (Hold -> Reel: Dostęp, seen at every retrieve):
            // the elbow and the wrist at most TransitionSpeed deg/s, the elbow never turning back, the hand on the rod at
            // most EntryStep a 0.05 s (6 cm), until the pose has settled with the hand on the knob (at most 1.5 s)
            private const float EntryStep = 0.06f;
            private bool _eIn;
            private float _eT, _eLast, _eExt, _eDir, _eElbow, _eWrist, _eHand;
            private (float F, float D) _eWristLast;
            private Vector3 _eHandLast;
            private int _eBacks;
            private readonly string?[] _ePre = new string?[4];
            private float _dtPrev, _dtChange, _dtChangeBefore;
            private float _eElbowH, _eWristH;
            public float EntryElbowHitch, EntryWristHitch;
            public int EntryHitchFrames;
            private int _eHitchN;
            public static readonly int HitchEvery = System.Environment.GetEnvironmentVariable("FISHSIM_SMOKE_HITCH") == "1" ? 20 : 0;
            private int _ePreAt;
            private readonly System.Text.StringBuilder _eFrames = new();
            public int Entries, EntryReversals;
            public float EntryElbow, EntryWrist, EntryHand;

            private void NoteEntry(AnglerMotion m, bool longFrame)
            {
                // the key close-up switches the old pinch on for its "before" shot: not the game's entry (r34's 1601 deg/s)
                if (AnglerMotion.OldPinch)
                {
                    _eIn = false;
                    System.Array.Clear(_ePre, 0, _ePre.Length);
                    return;
                }
                bool start = m.Current == AnglerMotion.Pose.Reel && m.PreviousPose == AnglerMotion.Pose.Hold && m.PoseFade > 0.9f;
                if (!_eIn)
                {
                    // the frames before the entry (the wrist's jump came in its first frame)
                    string line = $"\n  {(start ? "start" : "before")} elbow {m.LeftElbowBend:0.0} wrist {m.LeftWrist.Flex:0}/{m.LeftWrist.Dev:0} hand {m.LeftHandOnRod * 1000f} dt {Time.deltaTime * 1000f:0} ms {m.RestInfo}";
                    _ePre[_ePreAt++ % _ePre.Length] = line;
                    if (!start)
                        return;
                    _eIn = true;
                    _eT = 0f;
                    _eLast = _eExt = m.LeftElbowBend;
                    _eDir = 0f;
                    _eBacks = 0;
                    _eElbow = _eWrist = _eHand = 0f;
                    _eElbowH = _eWristH = 0f;
                    _eHitchN = 0;
                    _eWristLast = (m.LeftWrist.Flex, m.LeftWrist.Dev);
                    _eHandLast = m.LeftHandOnRod;
                    _eFrames.Clear();
                    for (int k = 0; k < _ePre.Length; k++)
                        if (_ePre[(_ePreAt + k) % _ePre.Length] is { } pre)
                            _eFrames.Append(pre);
                    System.Array.Clear(_ePre, 0, _ePre.Length);
                    return;
                }
                float dt = _dtChange;
                _eT += dt;
                float e = m.LeftElbowBend;
                var w = m.LeftWrist;
                var h = m.LeftHandOnRod;
                if (!longFrame && dt > 1e-4f)
                {
                    _eElbow = Mathf.Max(_eElbow, Mathf.Abs(e - _eLast) / dt);
                    _eWrist = Mathf.Max(_eWrist, Mathf.Max(Mathf.Abs(w.Flex - _eWristLast.F), Mathf.Abs(w.Dev - _eWristLast.D)) / dt);
                    _eHand = Mathf.Max(_eHand, Vector3.Distance(h, _eHandLast) / dt * 0.05f);
                }
                else if (dt > 1e-4f)
                {
                    _eHitchN++;
                    _eElbowH = Mathf.Max(_eElbowH, Mathf.Abs(e - _eLast) / dt);
                    _eWristH = Mathf.Max(_eWristH, Mathf.Max(Mathf.Abs(w.Flex - _eWristLast.F), Mathf.Abs(w.Dev - _eWristLast.D)) / dt);
                }
                if (_eFrames.Length < 6000)
                    _eFrames.Append($"\n  elbow {e:0.0} wrist {w.Flex:0}/{w.Dev:0} hand {h * 1000f} dt {dt * 1000f:0} ms {m.RestInfo}");
                if (_eDir == 0f)
                {
                    if (Mathf.Abs(e - _eExt) > TransitionBack)
                    {
                        _eDir = Mathf.Sign(e - _eExt);
                        _eExt = e;
                    }
                }
                else if ((e - _eExt) * _eDir > 0f)
                    _eExt = e;
                else if (Mathf.Abs(e - _eExt) > TransitionBack)
                {
                    _eBacks++;
                    _eDir = -_eDir;
                    _eExt = e;
                }
                _eLast = e;
                _eWristLast = (w.Flex, w.Dev);
                _eHandLast = h;
                bool settled = m.Current == AnglerMotion.Pose.Reel && m.PoseFade <= 0.001f && m.LeftOnKnob;
                if (settled || _eT > 1.5f || m.Current != AnglerMotion.Pose.Reel)
                {
                    _eIn = false;
                    Entries++;
                    EntryElbow = Mathf.Max(EntryElbow, _eElbow);
                    EntryWrist = Mathf.Max(EntryWrist, _eWrist);
                    EntryElbowHitch = Mathf.Max(EntryElbowHitch, _eElbowH);
                    EntryWristHitch = Mathf.Max(EntryWristHitch, _eWristH);
                    EntryHitchFrames += _eHitchN;
                    EntryHand = Mathf.Max(EntryHand, _eHand);
                    EntryReversals += _eBacks;
                    bool bad = _eElbow > TransitionSpeed || _eWrist > TransitionSpeed || _eHand > EntryStep || _eBacks > 0;
                    bad |= _eHitchN > 0 && HitchBad(_eElbowH, _eElbow, _eWristH, _eWrist);
                    Debug.Log($"SMOKE crank entry {Name} {Entries} Hold into Reel: elbow at most {_eElbow:0} deg/s, wrist {_eWrist:0} deg/s, the hand on the rod " +
                              $"{_eHand * 1000f:0} mm a 0.05 s, elbow turned back {_eBacks} times, {_eT:0.00} s; through {_eHitchN} long or catch-up frames " +
                              $"elbow {_eElbowH:0}, wrist {_eWristH:0} deg/s" + (bad ? _eFrames.ToString() : ""));
                }
            }

            // the knob's way round (Dostęp): one continuous state of the game, forwards only, turning only while reeling;
            // every frame with the hand on the knob, crossfades included
            private float _cpLast = float.NaN, _cpSign, _cpGame;
            private int _cpFrame = -10;
            public int CrankBack, CrankJumps, CrankIdleTurns;
            public float CrankWorstStep;
            private string _cpWhere = "";

            private void NoteCrankPath(AnglerMotion m)
            {
                if (m.KeyKnob == null || m.Rod == null)
                {
                    _cpLast = float.NaN;
                    return;
                }
                float ph = m.CrankPhase;
                bool fresh = Time.frameCount - _cpFrame > 1;
                _cpFrame = Time.frameCount;
                float game = m.Rod.CrankAngle * Mathf.Rad2Deg;
                if (float.IsNaN(_cpLast) || fresh)
                {
                    _cpLast = ph;
                    _cpGame = game;
                    return;
                }
                float d = Mathf.DeltaAngle(_cpLast, ph);
                float gd = game - _cpGame;
                _cpLast = ph;
                _cpGame = game;
                bool turning = m.Rod.CrankTurning;
                if (turning && _cpSign == 0f && Mathf.Abs(d) > 1f)
                    _cpSign = Mathf.Sign(d);
                // the knob shown moves as far as the game's crank this frame (2 deg of slack for the knob's measurement)
                float most = Mathf.Abs(gd) + 2f;
                string at = $"{m.Current} fade {m.PoseFade:0.00} turning {turning}";
                if (Mathf.Abs(d) > most)
                {
                    CrankJumps++;
                    if (Mathf.Abs(d) > CrankWorstStep) { CrankWorstStep = Mathf.Abs(d); _cpWhere = at; }
                }
                else if (_cpSign != 0f && d * _cpSign < -0.5f)
                {
                    CrankBack++;
                    if (Mathf.Abs(d) > CrankWorstStep) { CrankWorstStep = Mathf.Abs(d); _cpWhere = at; }
                }
                else if (!turning && Mathf.Abs(d) > 0.5f)
                    CrankIdleTurns++;
            }

            private void EndTransition(AnglerMotion m)
            {
                _tIn = false;
                Transitions++;
                TransitionMaxSpeed = Mathf.Max(TransitionMaxSpeed, _tSpeed);
                TransitionReversals += _tBacks;
                Debug.Log($"SMOKE crank transition {Name} {Transitions} {m.PreviousPose} into {m.Current}: elbow at most {_tSpeed:0} deg/s, turned back {_tBacks} times" +
                          (_tSpeed > TransitionSpeed || _tBacks > 0 ? _tFrames.ToString() : ""));
            }

            public string Report() =>
                $"{Name}: {Stretches} whole turns in {Frames} frames, elbow swings {ElbowSwing:0.0} deg, wrist flexion {FlexSwing:0.0} / deviation {DevSwing:0.0} deg, " +
                $"the back of the hand at most {BackTilt:0} deg from the sky, the hand's turn on the knob up to {RollRateHi:0} deg/s, drift on the knob {Drift:0.0} mm, elbow at least {Lowest * 100f:0} cm under the shoulder, " +
                $"the clavicle carried the shoulder up to {Clavicle * 100f:0.0} cm (the hand left its mean distance by up to {RawDev * 100f:0.0} cm; " +
                $"after the clavicle the shoulder-to-hand distance still varies {ReachSwing * 100f:0.0} cm a turn); {LongFrames} frames over 50 ms left out; " +
                $"{Transitions} crossfades FightHold/Reel, the elbow at most {TransitionMaxSpeed:0} deg/s, turned back {TransitionReversals} times; " +
                $"the knob: {CrankJumps} jumps, {CrankBack} steps back, {CrankIdleTurns} frames turning without reeling (worst step {CrankWorstStep:0} deg, {_cpWhere}); " +
                $"{Entries} entries from the rest onto the knob, the elbow at most {EntryElbow:0} deg/s, the wrist {EntryWrist:0} deg/s, the hand {EntryHand * 1000f:0} mm a 0.05 s, turned back {EntryReversals} times; through {EntryHitchFrames} long or catch-up frames the elbow {EntryElbowHitch:0}, the wrist {EntryWristHitch:0} deg/s" + (HitchEvery > 0 ? $" (a 100 ms hitch every {HitchEvery} frames)" : "");

            // through a hitch the speed in deg/s as without (Dostęp: within 20 %; a speed under the goal passes)
            private static bool HitchBad(float elbowH, float elbow, float wristH, float wrist) =>
                elbowH > Mathf.Max(TransitionSpeed, 1.2f * elbow) || wristH > Mathf.Max(TransitionSpeed, 1.2f * wrist);

            public string? Failure()
            {
                if (Stretches == 0) return $"{Name}: no whole crank turn measured";
                if (ElbowSwing > 5f) return $"{Name}: the elbow swings {ElbowSwing:0.0} deg through a crank turn (goal 5)";
                if (FlexSwing > 5f || DevSwing > 5f) return $"{Name}: the wrist swings {Mathf.Max(FlexSwing, DevSwing):0.0} deg through a crank turn (goal 5)";
                if (BackTilt > 20f) return $"{Name}: the back of the hand {BackTilt:0} deg from the sky (goal 20)";
                if (Drift > 1f) return $"{Name}: the hand drifts {Drift:0.0} mm on the knob (goal 1)";
                if (TransitionMaxSpeed > TransitionSpeed) return $"{Name}: the elbow moves {TransitionMaxSpeed:0} deg/s through the crossfade FightHold/Reel (goal {TransitionSpeed:0})";
                if (CrankJumps > 0 || CrankBack > 0) return $"{Name}: the knob jumped {CrankJumps} times and went back {CrankBack} times (worst {CrankWorstStep:0} deg in a frame, {_cpWhere}; goal: forwards and continuous)";
                if (CrankIdleTurns > 0) return $"{Name}: the knob turned in {CrankIdleTurns} frames while the player did not reel (goal 0)";
                if (EntryElbow > TransitionSpeed || EntryWrist > TransitionSpeed) return $"{Name}: from the rest onto the knob the elbow {EntryElbow:0} / the wrist {EntryWrist:0} deg/s (goal {TransitionSpeed:0})";
                if (EntryHitchFrames > 0 && HitchBad(EntryElbowHitch, EntryElbow, EntryWristHitch, EntryWrist))
                    return $"{Name}: from the rest onto the knob through long frames and their catch-up the elbow {EntryElbowHitch:0} / the wrist {EntryWristHitch:0} deg/s, without {EntryElbow:0} / {EntryWrist:0} (goal: the same within 20 % or under {TransitionSpeed:0})";
                if (EntryHand > EntryStep) return $"{Name}: from the rest onto the knob the hand moves {EntryHand * 1000f:0} mm in 0.05 s (goal {EntryStep * 1000f:0})";
                if (EntryReversals > 0) return $"{Name}: from the rest onto the knob the elbow turns back {EntryReversals} times (goal 0)";
                if (TransitionReversals > 0) return $"{Name}: the elbow turns back {TransitionReversals} times through the crossfades FightHold/Reel (goal 0)";
                return null;
            }
        }

        /// <summary>What holds the GPU's memory, estimated from the objects alive (textures by size and format with their
        /// mips, render targets, meshes' buffers): totals and the largest, grouped by name.</summary>
        private static void LogGpuMemory()
        {
            long tex = 0, rts = 0, meshes = 0;
            var byName = new System.Collections.Generic.Dictionary<string, (long Bytes, int Count)>();
            void Add(string what, long bytes)
            {
                var v = byName.TryGetValue(what, out var o) ? o : (0L, 0);
                byName[what] = (v.Item1 + bytes, v.Item2 + 1);
            }
            foreach (var t in Resources.FindObjectsOfTypeAll<Texture>())
            {
                long b;
                if (t is RenderTexture rt)
                {
                    b = (long)rt.width * rt.height * Mathf.Max(1, rt.volumeDepth) *
                        (long)Mathf.Max(1, (int)UnityEngine.Experimental.Rendering.GraphicsFormatUtility.GetBlockSize(rt.graphicsFormat)) * (rt.useMipMap ? 4 : 3) / 3;
                    b += (long)rt.width * rt.height * (rt.depthStencilFormat != UnityEngine.Experimental.Rendering.GraphicsFormat.None ? 4 : 0);
                    rts += b;
                    Add("RT " + (string.IsNullOrEmpty(rt.name) ? $"{rt.width}x{rt.height}" : rt.name), b);
                    continue;
                }
                int depth = t is Texture2DArray a ? a.depth : t is Texture3D t3 ? t3.depth : t is Cubemap ? 6 : 1;
                b = (long)UnityEngine.Experimental.Rendering.GraphicsFormatUtility.ComputeMipChainSize(t.width, t.height, t.graphicsFormat, t.mipmapCount) * depth;
                tex += b;
                string n = string.IsNullOrEmpty(t.name) ? $"(unnamed {t.width}x{t.height} {t.graphicsFormat})" : t.name;
                Add(n.Length > 40 ? n.Substring(0, 40) : n, b);
            }
            foreach (var m in Resources.FindObjectsOfTypeAll<Mesh>())
            {
                long b = 0;
                for (int s = 0; s < m.vertexBufferCount; s++)
                    b += (long)m.GetVertexBufferStride(s) * m.vertexCount;
                for (int s = 0; s < m.subMeshCount; s++)
                    b += (long)m.GetIndexCount(s) * (m.indexFormat == UnityEngine.Rendering.IndexFormat.UInt32 ? 4 : 2);
                meshes += b;
            }
            var top = new System.Collections.Generic.List<(string, long, int)>();
            foreach (var (k, v) in byName) top.Add((k, v.Bytes, v.Count));
            top.Sort((x, y) => y.Item2.CompareTo(x.Item2));
            var sb = new System.Text.StringBuilder();
            for (int i = 0; i < Mathf.Min(25, top.Count); i++)
                sb.Append($"{top[i].Item1} {top[i].Item2 / 1048576} MB x{top[i].Item3}; ");
            // whose are the copies of one picture name (the anglers' bodies' "image_3" came 10 times with them, 3 without)
            var owners = new System.Collections.Generic.Dictionary<Texture, string>();
            foreach (var r in Resources.FindObjectsOfTypeAll<Renderer>())
                foreach (var m in r.sharedMaterials)
                    if (m != null && m.HasProperty("_MainTex") && m.GetTexture("_MainTex") is { } mt && mt.name == "image_3" && !owners.ContainsKey(mt))
                    {
                        var t = r.transform;
                        string path = t.name;
                        for (int up = 0; up < 4 && t.parent != null; up++) { t = t.parent; path = t.name + "/" + path; }
                        owners[mt] = path;
                    }
            var ow = new System.Text.StringBuilder();
            foreach (var t in Resources.FindObjectsOfTypeAll<Texture2D>())
                if (t.name == "image_3")
                    ow.Append($"{t.width} {(owners.TryGetValue(t, out var o) ? o : "no renderer")}; ");
            Debug.Log($"SMOKE gpu memory image_3 copies: {ow}");
            // every texture alive, for a diff between runs (with and without the anglers)
            if (System.Environment.GetEnvironmentVariable("FISHSIM_SMOKE_DIR") is { Length: > 0 } dumpDir)
            {
                var lines = new System.Collections.Generic.List<string>();
                // who uses each texture: every texture property of every material on every renderer (path, material)
                var users = new System.Collections.Generic.Dictionary<Texture, string>();
                var ids = new System.Collections.Generic.List<int>();
                foreach (var r in Resources.FindObjectsOfTypeAll<Renderer>())
                    foreach (var m in r.sharedMaterials)
                    {
                        if (m == null) continue;
                        m.GetTexturePropertyNameIDs(ids);
                        foreach (var id in ids)
                            if (m.GetTexture(id) is { } ut && !users.ContainsKey(ut))
                            {
                                var tr = r.transform;
                                string path = tr.name;
                                for (int up = 0; up < 6 && tr.parent != null; up++) { tr = tr.parent; path = tr.name + "/" + path; }
                                users[ut] = $"{path} [{m.name}]";
                            }
                    }
                foreach (var m in Resources.FindObjectsOfTypeAll<Material>())
                {
                    m.GetTexturePropertyNameIDs(ids);
                    foreach (var id in ids)
                        if (m.GetTexture(id) is { } ut && !users.ContainsKey(ut))
                            users[ut] = $"material only [{m.name}]";
                }
                foreach (var t in Resources.FindObjectsOfTypeAll<Texture2D>())
                    lines.Add($"{t.name}\t{t.width}x{t.height}\t{t.graphicsFormat}\t{t.mipmapCount}\t{(t.isReadable ? "readable" : "-")}\t{(users.TryGetValue(t, out var u) ? u : "unused")}");
                foreach (var m in Resources.FindObjectsOfTypeAll<Mesh>())
                    lines.Add($"MESH {m.name}\t{m.vertexCount}\t{(m.isReadable ? "readable" : "-")}\t{UnityEngine.Profiling.Profiler.GetRuntimeMemorySizeLong(m) / 1024} KB");
                lines.Sort();
                System.IO.File.WriteAllLines(System.IO.Path.Combine(dumpDir, $"textures_{(Anglers.None ? 0 : 7)}.txt"), lines);
            }
            Debug.Log($"SMOKE gpu memory (estimated): textures {tex / 1048576} MB, render targets {rts / 1048576} MB, meshes {meshes / 1048576} MB; largest: {sb}");
        }

        private static bool ElbowPose(AnglerMotion.Pose p) =>
            p is AnglerMotion.Pose.Hold or AnglerMotion.Pose.Reel or AnglerMotion.Pose.BailCloseCrank or AnglerMotion.Pose.FightHold
                or AnglerMotion.Pose.DragTighten or AnglerMotion.Pose.DragLoosen;

        private IEnumerator SessionAnglers()
        {
            float since = Time.realtimeSinceStartup;
            Anglers? group = null;
            while (Time.realtimeSinceStartup - since < 90f && ((group = FindFirstObjectByType<Anglers>()) == null || group.Players.Count == 0) && !Anglers.None)
                yield return null;
            // a minute for the memory to settle (sampled from outside: the process API reads 0 in the player), the same
            // with and without the anglers
            float settle = Time.realtimeSinceStartup;
            while (Time.realtimeSinceStartup - settle < 60f)
                yield return null;
            System.GC.Collect();
            Debug.Log($"SMOKE anglers memory mark at {System.DateTime.Now:HH:mm:ss}");
            yield return null;
            using (var proc = System.Diagnostics.Process.GetCurrentProcess())
                Debug.Log($"SMOKE anglers memory with {(Anglers.None ? 0 : group?.Players.Count ?? 0)} anglers: process {proc.WorkingSet64 / 1048576} MB (private {proc.PrivateMemorySize64 / 1048576} MB), " +
                          $"Unity allocated {UnityEngine.Profiling.Profiler.GetTotalAllocatedMemoryLong() / 1048576} MB, graphics driver {UnityEngine.Profiling.Profiler.GetAllocatedMemoryForGraphicsDriver() / 1048576} MB");
            LogGpuMemory();
            if (Anglers.None)
                yield break;
            bool failed = false;
            void Fail(string what)
            {
                Debug.Log($"SMOKE FAIL anglers: {what}");
                failed = true;
            }
            if (group == null || group.Players.Count == 0)
            {
                Fail($"no session anglers (present {AnglerMotion.Present}, both bodies {AnglerMotion.BothBodies})");
                _partFailed = true;
                yield break;
            }
            var lake = Player.World.Lake;
            var ps = group.Players;
            if (ps.Count != Anglers.Count)
                Fail($"{ps.Count} anglers by the water, {Anglers.Count} wanted");
            int women = 0;
            var methods = new System.Collections.Generic.HashSet<AnglerMotion.Method>();
            var rods = new System.Collections.Generic.HashSet<string>();
            float nearestPair = float.MaxValue;
            for (int i = 0; i < ps.Count; i++)
            {
                var a = ps[i];
                var at = a.Root.position;
                if (a.Motion.IsFemale) women++;
                methods.Add(a.Motion.Fishes);
                rods.Add(a.Motion.RodModel);
                float depth = lake.DepthAt(at.x, at.z);
                bool walk = lake.IsWalkable(at.x, at.z);
                float nearest = float.MaxValue;
                for (int j = 0; j < ps.Count; j++)
                    if (j != i)
                        nearest = Mathf.Min(nearest, Vector3.Distance(at, ps[j].Root.position));
                nearestPair = Mathf.Min(nearestPair, nearest);
                // the village's and the world's solids (the anglers' own entries are theirs)
                float clash = float.MaxValue;
                foreach (var (sAt, sR) in Player.Solids)
                {
                    float d = Vector2.Distance(new Vector2(sAt.x, sAt.z), new Vector2(at.x, at.z));
                    if (d < 0.05f)
                        continue;
                    clash = Mathf.Min(clash, d - sR - 0.45f);
                }
                Debug.Log($"SMOKE anglers {a.Name}: {(a.Motion.IsFemale ? "woman" : "man")}, {a.Motion.Fishes}, {a.Motion.RodModel} + {a.Motion.ReelModel}, " +
                          $"at {at.x:0.0}, {at.z:0.0} ({at.y:0.00} m up, depth {depth:0.00}, walkable {walk}), height x{a.Root.localScale.y:0.00}, " +
                          $"nearest angler {nearest:0} m, nearest solid {clash:0.00} m clear, cast {a.CastDistance:0} m");
                if (depth > 0f || !walk)
                    Fail($"{a.Name} stands in the water or off the walkable bank");
                // the hair, brows and lashes of each body (0.22.3: the woman showed her painted scalp only)
                foreach (var r in a.Root.GetComponentsInChildren<Renderer>(true))
                {
                    string rn = r.gameObject.name;
                    if (!(rn.StartsWith("Hair") || rn.StartsWith("Brows")) || (a.Motion.IsFemale ? false : !rn.StartsWith("Hair")))
                        continue;
                    var mesh = r is SkinnedMeshRenderer sk ? sk.sharedMesh : null;
                    var mat = r.sharedMaterial;
                    string tex = mat == null ? "no material" : string.Join(" ", new[] { "_BaseColorMap", "_MainTex", "_BaseMap" }
                        .Where(n => mat.HasProperty(n)).Select(n => $"{n}={(mat.GetTexture(n) == null ? "null" : mat.GetTexture(n).name)}"));
                    var root = r is SkinnedMeshRenderer sk2 && sk2.rootBone != null ? sk2.rootBone.name : "-";
                    Debug.Log($"SMOKE anglers {a.Name} {rn}: enabled {r.enabled}, active {r.gameObject.activeInHierarchy}, shadows {r.shadowCastingMode}, forced off {r.forceRenderingOff}, " +
                              $"layer {r.gameObject.layer}, rendering layers {r.renderingLayerMask}, visible {r.isVisible}, texture alpha {(mat != null && mat.HasProperty("_MainTex") && mat.GetTexture("_MainTex") is Texture2D hairTex ? $"{hairTex.width}x{hairTex.height} {hairTex.graphicsFormat}" : "-")}, " +
                              $"tint {(mat != null && mat.HasProperty("_Color") ? mat.GetColor("_Color").ToString() : "-")}, cut {(mat != null && mat.HasProperty("_Cutoff") ? mat.GetFloat("_Cutoff").ToString("0.00") : "-")}, " +
                              $"alpha test {(mat != null && mat.IsKeywordEnabled("_ALPHATEST_ON"))}, queue {(mat == null ? 0 : mat.renderQueue)}, mesh {(mesh == null ? "null" : mesh.vertexCount.ToString())}, " +
                              $"shader {(mat == null ? "-" : mat.shader.name)}, {tex}, cutoff {(mat != null && mat.HasProperty("_AlphaCutoff") ? mat.GetFloat("_AlphaCutoff").ToString("0.00") : "-")}, " +
                              $"root bone {root}, bounds centre {r.bounds.center - a.Root.position} size {r.bounds.size}");
                }
                if (clash < 0f)
                    Fail($"{a.Name} stands inside a solid ({clash:0.00} m)");
            }
            if (ps.Count > 1 && nearestPair < 25f)
                Fail($"two anglers {nearestPair:0} m apart (25 m wanted)");
            if (women == 0 || women == ps.Count || methods.Count < 3 || rods.Count < ps.Count)
                Fail($"not varied: {women} women of {ps.Count}, {methods.Count} methods, {rods.Count} rods");
            Debug.Log($"SMOKE anglers: {ps.Count} by the water, {women} women, {methods.Count} methods, {rods.Count} rods, nearest two {nearestPair:0} m apart");

            // their fishing for two minutes
            var poses = new System.Collections.Generic.HashSet<AnglerMotion.Pose>[ps.Count];
            var outs = new int[ps.Count];
            var wasIn = new bool[ps.Count];
            float worstMiss = 0f, worstWrist = 0f;
            int endFrames = 0;
            (float Depth, string At) shallowEnd = (99f, "");
            string worstWristAt = "-";
            for (int i = 0; i < ps.Count; i++)
            {
                poses[i] = new System.Collections.Generic.HashSet<AnglerMotion.Pose>();
                wasIn[i] = ps[i].Motion.LineIn;
            }
            double ms0 = AnglerMotion.NpcMs;
            int frames0 = AnglerMotion.NpcFrames;
            int catches0 = 0;
            foreach (var a in ps) catches0 += a.Catches;
            static float Rom((float Flex, float Dev) w) =>
                Mathf.Max(Mathf.Max(w.Flex, 0f) / 70f, Mathf.Max(-w.Flex, 0f) / 60f, Mathf.Max(w.Dev, 0f) / 20f, Mathf.Max(-w.Dev, 0f) / 35f);
            // the camera close to the first one, so its hands are worked every frame (far anglers skip frames)
            var cam = Player.Camera;
            var watched = ps[0];
            Player.enabled = false;
            var cranks = new CrankWatch[ps.Count];
            for (int i = 0; i < ps.Count; i++)
                cranks[i] = new CrankWatch { Name = ps[i].Name + " cranking" };
            var perPose = new System.Collections.Generic.SortedDictionary<string, (float, float, float, float)>();
            var headOver = new float[2];
            int elbowFrames = 0;
            (float Drop, string At) lowestDrop = (9f, "");
            (float Angle, string At) widestArm = (0f, "");
            float seatLo = 9f, seatHi = 0f, pitchLo = 90f, pitchHi = -90f;
            float t0 = Time.realtimeSinceStartup;
            int frameNo = 0, clothN = 0;
            float clothMm = 0f, clothFarMm = 0f;
            string clothAt = "none", clothFarAt = "none";
            var clothSeen = new System.Collections.Generic.Dictionary<AnglerMotion, int>();
            while (Time.realtimeSinceStartup - t0 < 120f)
            {
                frameNo++;
                // each angler watched in turn (17 s each): their hands are worked out in full only near the camera
                watched = ps[(int)((Time.realtimeSinceStartup - t0) / 17f) % ps.Count];
                var r = watched.Root;
                cam.transform.position = r.position + r.right * -3.5f + r.forward * 1.5f + Vector3.up * 1.6f;
                cam.transform.LookAt(r.position + Vector3.up * 1.2f + r.forward * 0.8f);
                yield return new WaitForEndOfFrame();
                for (int i = 0; i < ps.Count; i++)
                {
                    var m = ps[i].Motion;
                    poses[i].Add(m.PoseNow);
                    if (wasIn[i] && !m.LineIn) outs[i]++;
                    wasIn[i] = m.LineIn;
                }
                // every angler's line ends on the water (Dostęp on 0.22.3: a second white line seemed to run into the grass)
                for (int i = 0; i < ps.Count; i++)
                    if (ps[i].InWater)
                    {
                        endFrames++;
                        var e = ps[i].End;
                        float depth = lake.DepthAt(e.x, e.z);
                        if (depth < shallowEnd.Depth)
                            shallowEnd = (depth, $"{ps[i].Name} {ps[i].Motion.PoseNow} at ({e.x:0.0}, {e.z:0.0}), {Vector3.Distance(e, ps[i].Shore):0.0} m from its shore point");
                    }
                var w = watched.Motion;
                if (watched.Line.gameObject.activeSelf && w.ClipGuides.Count > 0)
                    worstMiss = Mathf.Max(worstMiss, watched.Line.WorstMiss(w.ClipGuides));
                // elbows and the rod's height in every angler's holding, reeling, waiting, fight hold and drag (not the
                // cast, the strike, the pump or the landing: the rod is lifted there)
                for (int i = 0; i < ps.Count; i++)
                {
                    var m = ps[i].Motion;
                    cranks[i].Note(m, m.isActiveAndEnabled && m.PoseNow == AnglerMotion.Pose.Reel && !m.NpcSkipping);
                    if ((frameNo + i) % 15 == 0 && m.isActiveAndEnabled && !m.NpcSkipping)
                        m.MeasureClothNext = true;
                    if (m.ClothMeasuredFrame > (clothSeen.TryGetValue(m, out var seenAt) ? seenAt : -1))
                    {
                        clothSeen[m] = m.ClothMeasuredFrame;
                        // measured as the frame was drawn (after every pose step and the give); the angler nearest the
                        // camera gives (within 8 m): judged there; the others (LOD1 clothes drawn further off, no give)
                        // only reported
                        var (mm, where) = m.ClothMeasured;
                        if (m.ClothMeasuredGive)
                        {
                            clothN++;
                            if (mm > clothMm)
                            {
                                clothMm = mm;
                                clothAt = $"{ps[i].Name} {where}, pose {m.PoseNow}; the give: {m.GiveInfo}";
                            }
                        }
                        else if (mm > clothFarMm)
                        {
                            clothFarMm = mm;
                            clothFarAt = $"{ps[i].Name} {m.CamDistance:0.0} m from the camera, {where}, pose {m.PoseNow}";
                        }
                    }
                    if (!m.isActiveAndEnabled || !ElbowPose(m.PoseNow) || m.LeftElbow == default)
                        continue;
                    elbowFrames++;
                    foreach (var (side, el) in new[] { ("left", m.LeftElbow), ("right", m.RightElbow) })
                    {
                        if (el.Drop < lowestDrop.Drop)
                            lowestDrop = (el.Drop, $"{ps[i].Name} {side} {m.PoseNow}");
                        if (el.Angle > widestArm.Angle)
                            widestArm = (el.Angle, $"{ps[i].Name} {side} {m.PoseNow}");
                    }
                    {
                        var key = $"{(m.IsFemale ? "woman" : "man")} {m.PoseNow}";
                        float sh = m.SeatHeight / ps[i].Root.lossyScale.y;
                        var v = perPose.TryGetValue(key, out var o) ? o : (9f, 0f, 90f, -90f);
                        perPose[key] = (Mathf.Min(v.Item1, sh), Mathf.Max(v.Item2, sh), Mathf.Min(v.Item3, m.RodPitch), Mathf.Max(v.Item4, m.RodPitch));
                        headOver[m.IsFemale ? 1 : 0] = m.HeadOverFeet / ps[i].Root.lossyScale.y;
                    }
                    seatLo = Mathf.Min(seatLo, m.SeatHeight / ps[i].Root.lossyScale.y);
                    seatHi = Mathf.Max(seatHi, m.SeatHeight / ps[i].Root.lossyScale.y);
                    pitchLo = Mathf.Min(pitchLo, m.RodPitch);
                    pitchHi = Mathf.Max(pitchHi, m.RodPitch);
                }
                foreach (var (side, wr) in new[] { ("right", w.RightWrist), ("left", w.LeftWrist) })
                    if (Rom(wr) > worstWrist && !(wr.Flex == 0f && wr.Dev == 0f))
                    {
                        worstWrist = Rom(wr);
                        worstWristAt = $"{side} flexion {wr.Flex:0}, deviation {wr.Dev:0} deg, {w.PoseNow}";
                    }
            }
            int catches = -catches0;
            foreach (var a in ps) catches += a.Catches;
            int frames = AnglerMotion.NpcFrames - frames0;
            double msPerFrame = frames > 0 ? (AnglerMotion.NpcMs - ms0) / frames : 0;
            for (int i = 0; i < ps.Count; i++)
            {
                Debug.Log($"SMOKE anglers {ps[i].Name} in two minutes: {poses[i].Count} poses ({string.Join(", ", poses[i])}), {outs[i]} casts");
                if (poses[i].Count < 3)
                    Fail($"{ps[i].Name} went through only {poses[i].Count} poses in two minutes");
            }
            // their triangles (the LOD each camera distance shows is Unity's; the full models counted here)
            long tris = 0;
            foreach (var a in ps)
                foreach (var r in a.Root.GetComponentInChildren<LODGroup>() is { } lg ? lg.GetLODs()[0].renderers : a.Root.GetComponentsInChildren<Renderer>())
                {
                    if (r == null || !r.enabled || !r.gameObject.activeInHierarchy)
                        continue;
                    var mesh = r is SkinnedMeshRenderer sk ? sk.sharedMesh : r.GetComponent<MeshFilter>()?.sharedMesh;
                    if (mesh != null)
                        for (int k = 0; k < mesh.subMeshCount; k++)
                            tris += mesh.GetIndexCount(k) / 3;
                }
            Debug.Log($"SMOKE anglers clothes and rod further off (no give, their LOD1 clothes drawn): deepest {clothFarMm:0.0} mm ({clothFarAt})");
            Debug.Log($"SMOKE anglers clothes and rod: {clothN} angler-frames measured near the camera (all poses), deepest {clothMm:0.0} mm into the rod ({clothAt}); " +
                      $"the sleeves' give costs {(AnglerMotion.GiveFrames > 0 ? AnglerMotion.GiveMs / AnglerMotion.GiveFrames : 0):0.000} ms a frame, shapes sent in {AnglerMotion.GiveSends * 100f / Mathf.Max(1, AnglerMotion.GiveFrames):0} % of frames " +
                      $"(holding and waiting {AnglerMotion.GiveMsState[0] / Mathf.Max(1, AnglerMotion.GiveFramesState[0]):0.000} ms in {AnglerMotion.GiveFramesState[0]} frames, " +
                      $"the fight {AnglerMotion.GiveMsState[1] / Mathf.Max(1, AnglerMotion.GiveFramesState[1]):0.000} ms in {AnglerMotion.GiveFramesState[1]}, " +
                      $"the cast {AnglerMotion.GiveMsState[2] / Mathf.Max(1, AnglerMotion.GiveFramesState[2]):0.000} ms in {AnglerMotion.GiveFramesState[2]}) (all bodies: " +
                      $"first person {AnglerMotion.GiveMsBy[0] / Mathf.Max(1, AnglerMotion.GiveFrames):0.000}, world body {AnglerMotion.GiveMsBy[1] / Mathf.Max(1, AnglerMotion.GiveFrames):0.000}, " +
                      $"the anglers {AnglerMotion.GiveMsBy[2] / Mathf.Max(1, AnglerMotion.GiveFrames):0.000})");
            if (clothMm > 0.5f)
                Fail($"the clothes {clothMm:0.0} mm inside the rod ({clothAt}); the goal is none");
            Debug.Log($"SMOKE anglers fishing: {catches} fish landed, line through the watched angler's guides worst {worstMiss * 1000f:0.0} mm, " +
                      $"wrists worst {worstWrist * 100f:0} % of the range ({worstWristAt}), their code {msPerFrame:0.000} ms a frame (all seven), " +
                      $"{tris / 1000} k triangles at their finest level (LODs further off; {AnglerMotion.LodDropped} parts of the finest level left out)");
            if (worstMiss > 0.001f)
                Fail($"the line misses a guide by {worstMiss * 1000f:0.0} mm");
            Debug.Log($"SMOKE anglers line ends: {endFrames} angler-frames with the rig out, shallowest water under the line's end {shallowEnd.Depth:0.00} m ({shallowEnd.At})");
            if (endFrames == 0 || shallowEnd.Depth < 0.05f)
                Fail($"an angler's line ends off the water: {shallowEnd.Depth:0.00} m deep ({shallowEnd.At}, {endFrames} frames)");
            if (worstWrist > 0.6f)
                Fail($"a wrist at {worstWrist * 100f:0} % of its range ({worstWristAt})");
            Debug.Log($"SMOKE anglers elbows in {elbowFrames} angler-frames of holding, reeling, waiting, fight hold and drag: lowest elbow " +
                      $"{lowestDrop.Drop * 100f:0} cm under its shoulder ({lowestDrop.At}), widest upper arm {widestArm.Angle:0} deg from the vertical " +
                      $"({widestArm.At}); the reel seat {seatLo:0.00}..{seatHi:0.00} m under the head bone (body scale taken out), the rod {pitchLo:0}..{pitchHi:0} deg up");
            foreach (var (key, v) in perPose)
            {
                float head = headOver[key.StartsWith("woman") ? 1 : 0];
                Debug.Log($"SMOKE anglers rod {key}: the reel seat {v.Item1:0.00}..{v.Item2:0.00} m under the head bone ({head - v.Item2:0.00}..{head - v.Item1:0.00} m over the feet, " +
                          $"the head bone {head:0.00} m), the rod {v.Item3:0}..{v.Item4:0} deg up");
            }
            if (elbowFrames == 0)
                Fail("no angler frame to measure the elbows in");
            int cranked = 0;
            foreach (var cw in cranks)
            {
                cw.Close();
                Debug.Log("SMOKE anglers crank " + cw.Report());
                if (cw.Stretches == 0)
                    continue;
                cranked++;
                if (cw.Failure() is { } why)
                    Fail(why);
            }
            if (cranked == 0)
                Fail("no angler went a whole crank turn round to measure");
            if (lowestDrop.Drop < 0.15f)
                Fail($"an elbow only {lowestDrop.Drop * 100f:0} cm under its shoulder ({lowestDrop.At}); the goal is at least 15 cm");
            if (widestArm.Angle > 45f)
                Fail($"an upper arm {widestArm.Angle:0} deg from the vertical ({widestArm.At}); the goal is at most 45 deg");

            // pictures: two close up, one from afar along the shore, names over them (the player's own hands and rod
            // under the camera hidden meanwhile)
            var hidden = new System.Collections.Generic.List<GameObject>();
            foreach (Transform c in cam.transform)
                if (c.gameObject.activeSelf)
                {
                    c.gameObject.SetActive(false);
                    hidden.Add(c.gameObject);
                }
            if (AnglerMotion.PlayerWorld is { } pw && pw.gameObject.activeSelf)
            {
                pw.gameObject.SetActive(false);
                hidden.Add(pw.gameObject);
            }
            // the player's own rod with its lines (the line inside the rod is not under the camera: hiding the camera's
            // children left it drawn from the hidden rod across every picture, Dostęp on 0.22.3)
            Rod.ShowRod(false);
            Debug.Log($"SMOKE anglers pictures: the player's lines drawn {Rod.SmokeLinesShown}");
            if (Rod.SmokeLinesShown)
                Fail("the player's line is drawn over the anglers' pictures with the rod hidden");
            IEnumerator Shot(string name, Vector3 eye, Vector3 target)
            {
                for (int i = 0; i < 20; i++)
                {
                    cam.transform.position = eye;
                    cam.transform.LookAt(target);
                    yield return null;
                }
                yield return new WaitForEndOfFrame();
                var shot = ScreenCapture.CaptureScreenshotAsTexture();
                SaveFull(shot, name);
                Destroy(shot);
            }
            for (int i = 0; i < Mathf.Min(3, ps.Count); i++)
            {
                var r = ps[i].Root;
                yield return Shot($"anglers_near_{i}", r.position + r.right * -3.2f + r.forward * 1.6f + Vector3.up * 1.6f, r.position + Vector3.up * 1.1f + r.forward * 1.2f);
                yield return Shot($"anglers_side_{i}", r.position + r.right * 4.5f + Vector3.up * 1.4f, r.position + Vector3.up * 1.2f + r.forward * 2f);
            }
            // the first woman's head close up (0.22.3: her hair did not show): as it is, then the hair on a plain lit
            // material with the same picture (the hair shader or its material?), then every head part forced on
            foreach (var a in ps)
            {
                if (!a.Motion.IsFemale)
                    continue;
                var r = a.Root;
                var head = r.position + Vector3.up * 1.5f * r.localScale.y;
                var eye = head + r.forward * 0.9f + r.right * 0.5f + Vector3.up * 0.05f;
                yield return Shot("anglers_woman_head", eye, head);
                yield return Shot("anglers_woman_head_back", head - r.forward * 0.9f - r.right * 0.4f + Vector3.up * 0.1f, head);
                yield return Shot("anglers_woman_head_side", head - r.right * 0.8f + Vector3.up * 0.02f, head);
                yield return Shot("anglers_woman_head_far", head - r.right * 3f - r.forward * 1.5f + Vector3.up * 0.2f, head);
                var lit = Shader.Find("FS/LitTex");
                foreach (var hr in r.GetComponentsInChildren<Renderer>(true))
                    if (hr.gameObject.name.StartsWith("Hair") && lit != null)
                    {
                        var plain = new Material(lit);
                        if (hr.sharedMaterial != null && hr.sharedMaterial.HasProperty("_MainTex"))
                            plain.SetTexture("_MainTex", hr.sharedMaterial.GetTexture("_MainTex"));
                        hr.sharedMaterial = HdLook.Ready(plain);
                        hr.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.On;
                        hr.forceRenderingOff = false;
                        hr.enabled = true;
                    }
                yield return Shot("anglers_woman_head_plain", eye, head);
                if (r.GetComponentInChildren<LODGroup>() is { } lg)
                {
                    lg.ForceLOD(0);
                    yield return Shot("anglers_woman_head_lod0", eye, head);
                    lg.ForceLOD(-1);
                }
                break;
            }
            // the crank turned round in four phases from the side and the front (an angler reeling, held still at each)
            for (int i = 0; i < ps.Count; i++)
            {
                var r = ps[i].Root;
                var m = ps[i].Motion;
                cam.transform.position = r.position + r.right * -2.2f + Vector3.up * 1.3f;
                cam.transform.LookAt(r.position + Vector3.up * 1.1f);
                float waitFrom = Time.realtimeSinceStartup;
                while (Time.realtimeSinceStartup - waitFrom < 40f && !(m.PoseNow == AnglerMotion.Pose.Reel && m.KeyKnob != null))
                    yield return null;
                if (m.KeyKnob == null)
                    continue;
                foreach (float phase in new[] { 0f, 90f, 180f, 270f })
                {
                    float from = Time.realtimeSinceStartup;
                    while (Time.realtimeSinceStartup - from < 6f && Mathf.Abs(Mathf.DeltaAngle(m.CrankPhase, phase)) > 14f)
                        yield return null;
                    if (m.KeyKnob is not Vector3 knob)
                        break;
                    Time.timeScale = 0f;
                    var side = knob - r.right * 0.75f + Vector3.up * 0.15f;
                    var front = knob + r.forward * 0.9f + Vector3.up * 0.2f - r.right * 0.2f;
                    yield return Shot($"anglers_crank_{i}_{phase:0}_side", side, knob + r.right * 0.15f);
                    yield return Shot($"anglers_crank_{i}_{phase:0}_front", front, knob + r.right * 0.15f - r.forward * 0.15f);
                    Debug.Log($"SMOKE anglers crank shots {ps[i].Name} at {m.CrankPhase:0} deg: elbow {m.LeftElbowBend:0} deg, wrist {m.LeftWrist.Flex:0}/{m.LeftWrist.Dev:0} deg, back of the hand {m.BackTilt:0} deg from the sky");
                    Time.timeScale = 1f;
                }
                Time.timeScale = 1f;
                break;
            }
            if (ps.Count > 1)
            {
                var a0 = ps[0].Root.position;
                var a1 = ps[1].Root.position;
                var mid = (a0 + a1) * 0.5f;
                var outward = (ps[0].ToWater + ps[1].ToWater).normalized;
                yield return Shot("anglers_far", mid + outward * 25f + Vector3.up * 6f, mid + Vector3.up * 1f);
                yield return Shot("anglers_names", a0 - ps[0].ToWater * 14f + Vector3.up * 2.2f, a0 + Vector3.up * 1.5f);
            }
            foreach (var g in hidden)
                g.SetActive(true);
            Rod.ShowRod(true);
            Player.enabled = true;
            Player.Place(lake.StartPoint, 180f);
            if (failed)
                _partFailed = true;
        }

        private IEnumerator ViewShots()
        {
            // the player has no view from behind any more (the user on 0.22.3): the game's switch refuses it and the F1
            // card does not offer it; the views of the world body below (the body the anglers by the water wear) turn
            // it on for the smoke alone
            Player.ThirdPersonAllowed = false;
            Player.SetThirdPerson(true);
            bool thirdRefused = !Player.ThirdPerson;
            bool helpClean = !GameRoot.HelpText.Contains("trzeciej") && !GameRoot.HelpText.Contains("<b>C</b>");
            Debug.Log($"SMOKE view3 no third person for the player: switch refused {thirdRefused}, F1 card without it {helpClean}");
            if (!thirdRefused || !helpClean)
                Fail("the player can still reach the view from behind (or the F1 card offers it)");
            Player.SetThirdPerson(false);
            Player.ThirdPersonAllowed = true;
            float since = Time.realtimeSinceStartup;
            while (Time.realtimeSinceStartup - since < 120f && (AnglerMotion.PlayerWorld == null
                   || !ModelLibrary.Has(Rod.WantedRodModel) || !ModelLibrary.Has(Rod.WantedReelModel)))
                yield return null;
            var world = AnglerMotion.PlayerWorld;
            var first = AnglerMotion.PlayerFirst;
            if (world == null || first == null)
            {
                Debug.Log($"SMOKE FAIL view3: no player bodies (world {world != null}, first {first != null}, present {AnglerMotion.Present}, ready {AnglerMotion.Ready})");
                _partFailed = true;
                yield break;
            }
            void Fail(string what)
            {
                Debug.Log("SMOKE FAIL view3: " + what);
                _partFailed = true;
            }
            // the right hand's grip on the rod through every pose and change the views go through (the user on 0.22.1:
            // the hand holding the rod stays still on it in every animation): drift from the grip, first person and world
            var gripWatch = new float[4];
            bool gripWatching = true;
            // the left hand's key pinch on the knob (the user's choice on 0.22.1), first person [0] and world [1]: the
            // thumb's and the index finger's contact (mm), the other fingers' clearance, the wrist, held frames
            var keyFrames = new int[2];
            var keyLo = new[] { new float[4], new float[4] };
            var keyHi = new[] { new float[4], new float[4] };
            for (int b = 0; b < 2; b++)
                for (int q = 0; q < 4; q++)
                {
                    keyLo[b][q] = float.MaxValue;
                    keyHi[b][q] = float.MinValue;
                }
            var keyOther = new[] { float.MaxValue, float.MaxValue };
            first.KeyReset();
            world.KeyReset();
            IEnumerator WatchGrip()
            {
                while (gripWatching)
                {
                    yield return new WaitForEndOfFrame();
                    for (int b = 0; b < 2; b++)
                    {
                        var body = b == 0 ? first : world;
                        if (b == 1 && !world.gameObject.activeInHierarchy)
                            continue;
                        var ks = body.KeyState;
                        if (!ks.Held || AnglerMotion.OldPinch)
                            continue;
                        keyFrames[b]++;
                        var vals = new[] { ks.Thumb, ks.Index, ks.Flex, ks.Dev };
                        for (int q = 0; q < 4; q++)
                        {
                            keyLo[b][q] = Mathf.Min(keyLo[b][q], vals[q]);
                            keyHi[b][q] = Mathf.Max(keyHi[b][q], vals[q]);
                        }
                        keyOther[b] = Mathf.Min(keyOther[b], ks.Other);
                    }
                    var (fm, fd) = first.GripDrift();
                    var (wm, wd) = world.GripDrift();
                    if (fm >= 0f) { gripWatch[0] = Mathf.Max(gripWatch[0], fm); gripWatch[1] = Mathf.Max(gripWatch[1], fd); }
                    if (wm >= 0f && world.gameObject.activeInHierarchy) { gripWatch[2] = Mathf.Max(gripWatch[2], wm); gripWatch[3] = Mathf.Max(gripWatch[3], wd); }
                }
            }
            var watcher = StartCoroutine(WatchGrip());
            IEnumerator Wait(float seconds)
            {
                float w = 0f;
                while (w < seconds) { w += Time.deltaTime; yield return NextReading(); }
            }
            // in a camera's frame, with a margin (the viewport's 0-1 square, in front of the camera)
            static bool InFrame(Camera cam, Vector3? p, float margin = 0.02f)
            {
                if (p is not { } q)
                    return false;
                var v = cam.WorldToViewportPoint(q);
                return v.z > 0.05f && v.x > margin && v.x < 1f - margin && v.y > margin && v.y < 1f - margin;
            }
            static string Vp(Camera cam, Vector3? p) => p is { } q ? cam.WorldToViewportPoint(q).ToString("0.00") : "none";

            // the line each frame as the scene's main camera draws it: does it leave that camera's rod's tip?
            float worstGap = 0f, worstGuide = 0f, guideLoad = 0f;
            int lineFrames = 0, twinWrong = 0, guideFrames = 0;
            bool watching = false;
            void OnCam(UnityEngine.Rendering.ScriptableRenderContext ctx, Camera cam)
            {
                if (!watching || cam != Camera.main || Rod.LineShown is not { } shown)
                    return;
                bool third = Player.ThirdPerson;
                var tip = third ? world.TipPoint : Rod.TipPoint;
                if (tip is not { } t)
                    return;
                lineFrames++;
                worstGap = Mathf.Max(worstGap, Vector3.Distance(shown.Start, t));
                // the line inside the rod through every guide of the rod this camera sees (Codex on 0.22.1: in TPP it ran
                // straight from the reel to the tip, off the bent blank)
                float miss = Rod.InRodGuideMissMm(world.ClipGuides);
                if (miss >= 0f)
                {
                    guideFrames++;
                    worstGuide = Mathf.Max(worstGuide, miss);
                    guideLoad = Mathf.Max(guideLoad, Rod.BendLoad() / Mathf.Max(Rod.EffectiveLimit, 0.01f));
                }
                if (shown.Twin != third)
                    twinWrong++;
            }
            IEnumerator CheckLine(string where)
            {
                worstGap = worstGuide = guideLoad = 0f;
                lineFrames = twinWrong = guideFrames = 0;
                watching = true;
                for (int i = 0; i < 12; i++)
                    yield return null;
                watching = false;
                Debug.Log($"SMOKE view3 line {where}: start {worstGap * 1000f:0.0} mm from the tip the camera sees (worst of {lineFrames} frames), wrong rod {twinWrong}; " +
                          $"the line inside the rod at most {worstGuide:0.00} mm from a guide's middle ({guideFrames} frames, load up to {guideLoad * 100f:0} % of the limit)");
                if (guideFrames == 0 || worstGuide > 1f)
                    Fail($"the line inside the rod in {where} misses a guide by {worstGuide:0.0} mm ({guideFrames} frames)");
                if (lineFrames == 0 || worstGap > 0.02f || twinWrong > 0)
                    Fail($"the line in {where} leaves {worstGap * 1000f:0} mm from the visible tip ({lineFrames} frames, wrong rod {twinWrong})");
            }
            // the right wrist through the cast in first person (the user on 0.22.2: the whole arm casts, the wrist stays in
            // the middle of its range with the fixed grip): flexion / deviation each frame against the rest's
            var wristLo = new Vector2(999f, 999f);
            var wristHi = new Vector2(-999f, -999f);
            Vector2 wristRest = default;
            float wristLift = 0f, wristShare = 0f, wristPinMost = 0f;
            string wristWorst = "";
            bool wristWatch = false;
            // the left wrist through the whole view check in the body the camera shows, on the knob (the game's key pinch)
            // and off it (the clip's hand), against the clip factory's ROM (flexion 70, extension 60, radial 20, ulnar 35)
            var leftWorst = new float[4];
            var leftWorstAt = new string[4];
            var leftFrames = new int[4];
            static float RomShare(float fl, float dv) => Mathf.Max(Mathf.Max(fl, 0f) / 70f, Mathf.Max(-fl, 0f) / 60f, Mathf.Max(dv, 0f) / 20f, Mathf.Max(-dv, 0f) / 35f);
            // the player's elbows (first person and the world body) in holding, reeling, waiting and the fight's hold
            var elbowLow = new (float Drop, string At)[2] { (9f, ""), (9f, "") };
            var elbowWide = new (float Angle, string At)[2] { (0f, ""), (0f, "") };
            var elbowFramesP = new int[2];
            float pSeatLo = 9f, pSeatHi = 0f, pPitchLo = 90f, pPitchHi = -90f;
            var crankFirst = new CrankWatch { Name = "first person cranking" };
            var crankWorld = new CrankWatch { Name = "world body cranking" };
            // the clothes against the rod (the user on 0.22.3: the shirt through the rod lifting it), every 6th frame
            var clothWorst = new (float Mm, string At)[2] { (0f, "none"), (0f, "none") };
            var clothFrames = new int[2];
            int clothTick = 0;
            void NoteElbows()
            {
                if (++clothTick % 6 == 0)
                {
                    int ck = Player.ThirdPerson ? 1 : 0;
                    var b = ck == 1 ? world : first;
                    if (b != null && Rod.RodVisible)
                    {
                        var (mm, where) = b.ClothThroughRod();
                        clothFrames[ck]++;
                        if (mm > clothWorst[ck].Mm)
                            clothWorst[ck] = (mm, $"{where}, rod {Rod.State}, pose {b.PoseNow}, lift {Rod.ArmLiftShown:0}, butt gap {b.ButtGap * 1000f:0} mm");
                    }
                }
                if (first != null) crankFirst.Note(first, Rod.SmokeReel && !Player.ThirdPerson);
                if (world != null) crankWorld.Note(world, Rod.SmokeReel && Player.ThirdPerson);
                bool tp = Player.ThirdPerson;
                var body = tp ? world : first;
                if (body == null || body.LeftElbow == default) return;
                var st = Rod.State.ToString();
                if (!(st is "Idle" or "Waiting" or "Nibble" or "Bite" or "Reeling" or "Retrieving") && !(st == "Fighting" && Rod.ArmLiftShown > -10f))
                    return;
                int k = tp ? 1 : 0;
                elbowFramesP[k]++;
                foreach (var (side, el) in new[] { ("left", body.LeftElbow), ("right", body.RightElbow) })
                {
                    if (el.Drop < elbowLow[k].Drop) elbowLow[k] = (el.Drop, $"{side}, rod {st}");
                    if (el.Angle > elbowWide[k].Angle) elbowWide[k] = (el.Angle, $"{side}, rod {st}");
                }
                if (!tp)
                {
                    float seat = body.SeatHeight;
                    pSeatLo = Mathf.Min(pSeatLo, seat); pSeatHi = Mathf.Max(pSeatHi, seat);
                    pPitchLo = Mathf.Min(pPitchLo, body.RodPitch); pPitchHi = Mathf.Max(pPitchHi, body.RodPitch);
                }
            }
            void NoteLeft()
            {
                bool tp = Player.ThirdPerson;
                var body = tp ? world : first;
                if (body == null) return;
                int k = (tp ? 2 : 0) + (body.LeftOnKnob ? 0 : 1);
                var (fl, dv) = body.LeftWrist;
                if (fl == 0f && dv == 0f) return;
                leftFrames[k]++;
                float sh = RomShare(fl, dv);
                if (sh > leftWorst[k])
                {
                    leftWorst[k] = sh;
                    leftWorstAt[k] = $"flexion {fl:0}, deviation {dv:0} deg, rod {Rod.State}";
                }
            }
            IEnumerator WatchWrist()
            {
                while (true)
                {
                    yield return NextReading();
                    NoteLeft();
                    NoteElbows();
                    if (!wristWatch)
                        continue;
                    var (fl, dv) = first.RightWrist;
                    wristLo = Vector2.Min(wristLo, new Vector2(fl, dv));
                    wristHi = Vector2.Max(wristHi, new Vector2(fl, dv));
                    wristLift = Mathf.Min(wristLift, Rod.ArmLiftShown);
                    wristPinMost = Mathf.Max(wristPinMost, first.WristPinDeg);
                    // the share of its range (the clip factory's limits: flexion 70, extension 60, radial 20, ulnar 35)
                    float sh = Mathf.Max(Mathf.Max(fl, 0f) / 70f, Mathf.Max(-fl, 0f) / 60f, Mathf.Max(dv, 0f) / 20f, Mathf.Max(-dv, 0f) / 35f);
                    if (sh > wristShare)
                    {
                        wristShare = sh;
                        wristWorst = $"flexion {fl:0}, deviation {dv:0} deg, rod {Rod.State}, lift {Rod.ArmLiftShown:0}, pose {first.PoseNow}, " +
                            $"elbow {first.RightElbow.Drop * 100f:0} cm under the shoulder / {first.RightElbow.Angle:0} deg, swivel {first.RightSwivel:0} deg, " +
                            $"wrist pin turned the rod {first.WristPinDeg:0.0} deg (most in this check {wristPinMost:0.0})";
                    }
                }
            }
            var wristWatcher = StartCoroutine(WatchWrist());
            void WristReport(string where)
            {
                Debug.Log($"SMOKE view3 1p right wrist {where}: flexion {wristLo.x:0}..{wristHi.x:0} deg, deviation {wristLo.y:0}..{wristHi.y:0} deg " +
                          $"(at rest {wristRest.x:0} / {wristRest.y:0}; the rod lifted up to {-wristLift:0} deg, the wrist at most {Fishing.LiftWristLimit:0} deg of it)");
                // the wrist's range of motion (the clip factory's QA limits: flexion 70, extension 60, radial 20, ulnar 35)
                Debug.Log($"SMOKE view3 1p right wrist {where}: worst {wristShare * 100f:0} % of its range ({wristWorst})");
                if (wristLo.x < -60f || wristHi.x > 70f || wristLo.y < -35f || wristHi.y > 20f)
                    Fail($"first person, {where}: the right wrist left its range (flexion {wristLo.x:0}..{wristHi.x:0}, deviation {wristLo.y:0}..{wristHi.y:0} deg)");
                // the user's rule (point 16 on 0.22.2): the wrist in the middle of its range, at most 60 % of it
                else if (wristShare > 0.6f)
                    Fail($"first person, {where}: the right wrist at {wristShare * 100f:0} % of its range ({wristWorst}); the goal is at most 60 %");
                wristShare = 0f;
                wristPinMost = 0f;
                wristLo = new Vector2(999f, 999f);
                wristHi = new Vector2(-999f, -999f);
                wristLift = 0f;
            }
            UnityEngine.Rendering.RenderPipelineManager.beginCameraRendering += OnCam;
            try
            {
                Rod.ApplyTackle();
                Day.SetWeatherNow(Core.Weather.Clear);
                Day.Hour = 12f;
                Day.Apply();
                Rod.Reset();
                Player.Place(Player.World.Lake.StartPoint, 180f);
                Player.Look(180f, 8f);
                for (int i = 0; i < 30; i++)
                    yield return null;
                yield return AnglerShot("view_1p_hold");
                yield return HandZoomShot("view_1p_hold_hand", first);
                // Where the left hand may leave the frame (the user on 0.22.2: "Lewa może znikać poza kadr przy rzucie"):
                // only in the cast's charge, swing and follow-through, where it holds the butt as in third person; holding,
                // waiting, reeling, the fight and the drag keep both hands in the frame, and after the follow-through the
                // bail's close brings the left hand back to the knob
                var eye0 = Player.Camera;
                if (!InFrame(eye0, first.RightHandPoint) || !InFrame(eye0, first.LeftKnucklePoint))
                    Fail($"first person holding: a hand out of the frame (right {Vp(eye0, first.RightHandPoint)}, left {Vp(eye0, first.LeftKnucklePoint)})");

                // 1. first person, charging to full: the hands and the reel stay in the frame; the power holds at full
                wristRest = new Vector2(first.RightWrist.Flex, first.RightWrist.Dev);
                wristWatch = true;
                Rod.SmokeCharge = true;
                yield return Wait(1.5f);
                var eye = Player.Camera;
                // (the right hand only: the left holds the butt and may be under the frame in the cast's phases)
                bool handsIn = InFrame(eye, first.RightHandPoint);
                Debug.Log($"SMOKE view3 1p charge: power {Rod.CastPower:0.00}, right hand {Vp(eye, first.RightHandPoint)}, left {Vp(eye, first.LeftHandPoint)}");
                yield return AnglerShot("view_1p_charge_full");
                yield return Wait(0.6f);
                if (!handsIn)
                    Fail("first person at a full charge: the right hand left the frame");
                if (Rod.CastPower < 0.99f)
                    Fail($"the cast power not full after 2.1 s held ({Rod.CastPower:0.00}; it builds with the game's time, at most 50 ms a frame)");
                Rod.SmokeCharge = false;
                float ws = 0f;
                while (!Rod.Swinging && ws < 4f) { ws += Time.deltaTime; yield return null; }
                yield return Wait(0.06f);
                yield return AnglerShot("view_1p_cast_swing");
                float w0 = 0f, rightOut = 0f;
                while (Rod.State is RodState.Charging or RodState.Flying && w0 < 8f)
                {
                    // the swing and the follow-through: the right hand stays in the frame
                    yield return NextReading();
                    if (!InFrame(eye, first.RightHandPoint))
                        rightOut += Time.deltaTime;
                    w0 += Time.deltaTime;
                }
                if (rightOut > 0.1f)
                    Fail($"first person in the swing and the follow-through: the right hand out of the frame for {rightOut:0.00} s");
                yield return Wait(0.5f);
                wristWatch = false;
                WristReport("through the charge, the swing and the follow-through");
                Debug.Log($"SMOKE view3 1p cast: state {Rod.State}, line {Rod.LineOut:0.0} m");
                yield return CheckLine("first person after the cast");
                // the bail closed: the left hand back on the knob and in the frame
                if (!InFrame(eye, first.LeftKnucklePoint) || !InFrame(eye, first.RightHandPoint))
                    Fail($"first person after the bail closed: a hand out of the frame (right {Vp(eye, first.RightHandPoint)}, left {Vp(eye, first.LeftKnucklePoint)})");
                yield return AnglerShot("view_1p_waiting");

                // 2. the left hand on the knob while waiting, also after reeling stopped at any angle
                Rod.SmokeReel = true;
                yield return Wait(0.37f);
                Rod.SmokeReel = false;
                float stopped = Rod.CrankAngle;
                yield return Wait(1.6f);
                // the hand at its pinch on the knob (the key pinch holds the wrist lower, under the reel: the user's photographs)
                bool leftIn = InFrame(eye, first.LeftKnucklePoint);
                Debug.Log($"SMOKE view3 1p waiting: crank {stopped:0.00} -> {Rod.CrankAngle:0.00} rad, left hand {Vp(eye, first.LeftHandPoint)} (pinch {Vp(eye, first.LeftKnucklePoint)}), fingers {first.KnobGapMm:0} mm from the knob");
                yield return AnglerShot("view_1p_waiting_knob");
                yield return HandZoomShot("view_1p_waiting_hand", first);
                yield return KeyShot("view_1p_key_hold", first);
                Rod.SmokeReel = true;
                yield return Wait(0.3f);
                yield return KeyShot("view_1p_key_reel", first);
                yield return CrankShots("view_1p_crank", first);
                Rod.SmokeReel = false;
                yield return Wait(0.3f);
                if (!leftIn || first.KnobGapMm > 45f)
                    Fail($"first person waiting: the left hand off the knob or out of the frame ({first.KnobGapMm:0} mm)");

                // 2b. at rest the fingers stand still on the handle and the knob (the user on 0.22.1: they trembled):
                // the fingertips over 3 s, the right hand's in the rod's frame, the left hand's from the knob
                var tips = new Vector3[14];
                var firstTips = new Vector3[14];
                int tipCount = 0, rightCount = first.RightTipCount;
                var tipMost = new float[16];
                float worstTip = 0f, worstSleeve = 0f;
                var sleeve = new System.Collections.Generic.List<Vector3>();
                var sleeve0 = new System.Collections.Generic.List<Vector3>();
                var armStart = new Vector3[3];
                var armDrift = new float[3];
                yield return Wait(0.6f);
                float infoAt = 0f;
                for (float t3 = 0f; t3 < 3f; t3 += Time.deltaTime)
                {
                    if (t3 >= infoAt)
                    {
                        infoAt += 0.5f;
                        Debug.Log($"SMOKE view3 1p rest at {t3:0.0} s: {first.RestInfo}");
                    }
                    // the right sleeve in the camera's frame (the user on 0.22.1: the shirt trembled in the corner)
                    first.SleevePoints(sleeve);
                    var camT = Camera.main != null ? Camera.main.transform : null;
                    if (camT != null)
                        foreach (var (bn, k) in new[] { ("upperarm_r", 0), ("lowerarm_r", 1), ("clavicle_r", 2) })
                            if (first.Bone(bn) is { } bt)
                            {
                                var lp = camT.InverseTransformPoint(bt.position);
                                if (sleeve0.Count == 0)
                                    armStart[k] = lp;
                                else
                                    armDrift[k] = Mathf.Max(armDrift[k], Vector3.Distance(lp, armStart[k]));
                            }
                    if (sleeve0.Count == 0)
                        sleeve0.AddRange(sleeve);
                    else
                        for (int i = 0; i < Mathf.Min(sleeve.Count, sleeve0.Count); i++)
                            worstSleeve = Mathf.Max(worstSleeve, Vector3.Distance(sleeve[i], sleeve0[i]));
                    var frame = Rod.Frame!;
                    var knobNow = Rod.GripLeft.position;
                    int n = first.FingerTips(tips);
                    for (int i = 0; i < n; i++)
                    {
                        var local = Quaternion.Inverse(frame.rotation) * (tips[i] - (i < rightCount ? frame.position : knobNow));
                        if (tipCount == 0)
                            firstTips[i] = local;
                        else
                        {
                            float d = Vector3.Distance(local, firstTips[i]);
                            tipMost[i] = Mathf.Max(tipMost[i], d);
                            worstTip = Mathf.Max(worstTip, d);
                        }
                    }
                    tipCount = n;
                    yield return null;
                }
                // each point (right: index, middle, ring, little, thumb, wrist against the rod; left the same against the knob)
                var tipEach = new System.Text.StringBuilder();
                for (int i = 0; i < tipCount; i++)
                    tipEach.Append(i == rightCount ? " | left" : i == 0 ? "right" : "").Append(' ').Append((tipMost[i] * 1000f).ToString("0.00"));
                Debug.Log($"SMOKE view3 1p rest points (mm): {tipEach}; rod state {Rod.State}, left on the knob {first.LeftOnKnob}");
                Debug.Log($"SMOKE view3 1p rest: fingertips and wrists moved at most {worstTip * 1000f:0.000} mm on the gear in 3 s ({tipCount} points), the right sleeve {worstSleeve * 1000f:0.000} mm in the view ({sleeve0.Count} vertices); shoulder joint {armDrift[0] * 1000f:0.00}, elbow {armDrift[1] * 1000f:0.00}, clavicle {armDrift[2] * 1000f:0.00} mm");
                if (sleeve0.Count == 0 || worstSleeve > 0.0002f)
                    Fail($"first person at rest: the right sleeve moves {worstSleeve * 1000f:0.00} mm (limit 0.2 mm, {sleeve0.Count} vertices)");
                // 2c. no stretched skin on the hands in the grip (the user on 0.22.1: sharp triangles between the fingers)
                {
                    var (n, worstEdge, report) = first.HandStretch();
                    var (nw, worstW, reportW) = world.HandStretch();
                    Debug.Log($"SMOKE view3 1p hand skin: {n} edges over 1.8x (worst x{worstEdge:0.00}) {report} | world body {nw} (worst x{worstW:0.00}) {reportW} | wrist band under the cuff: first person {first.WristStretched}, world {world.WristStretched} edges over 1.8x");
                    if (n != 0 || nw != 0)
                        Fail($"the hands' skin stretched in the grip: first person {n}, world body {nw} edges over 1.8x");
                    // the coarser levels of the bodies never drawn over the full hands in the player's view
                    Debug.Log($"SMOKE view3 1p levels of detail drawn in the view: first person {first.LodShownInView}, world body without a LOD group {world.LodShownInView}, world LOD group {(world.GetComponent<LODGroup>() is { } lg ? lg.lodCount : 0)} levels");
                    if (first.LodShownInView != 0 || world.LodShownInView != 0 || world.GetComponent<LODGroup>() == null)
                        Fail($"coarse body levels drawn with the full ones (first person {first.LodShownInView}, world {world.LodShownInView})");
                }
                if (tipCount == 0 || worstTip > 0.0002f)
                    Fail($"first person at rest: the fingertips or wrists move {worstTip * 1000f:0.00} mm on the gear (limit 0.2 mm)");

                // 3. third person: the camera over the right shoulder, the hands and the reel in its frame, the line from
                // the world body's tip
                Player.SetThirdPerson(true);
                yield return Wait(0.5f);
                var third = Player.ThirdCamera;
                bool took = third != null && third.enabled && !Player.Camera.enabled && Camera.main == third;
                Debug.Log($"SMOKE view3: third person {(took ? "on" : "NOT on")}, camera {third?.transform.position}, eyes {Player.Camera.transform.position}");
                if (!took || third == null)
                {
                    Fail("third person did not take over");
                    yield break;
                }
                bool framed = InFrame(third, world.RightHandPoint) && InFrame(third, world.LeftHandPoint) && InFrame(third, world.ReelPoint);
                Debug.Log($"SMOKE view3 3p frame: right hand {Vp(third, world.RightHandPoint)}, left {Vp(third, world.LeftHandPoint)}, reel {Vp(third, world.ReelPoint)}");
                if (!framed)
                    Fail("third person: the hands or the reel out of the frame");
                yield return CheckLine("third person waiting");
                yield return AnglerShot("view_3p_waiting");
                yield return KeyShot("view_3p_key_hold", world);
                Rod.SmokeReel = true;
                yield return Wait(0.3f);
                yield return KeyShot("view_3p_key_reel", world);
                Rod.SmokeReel = false;
                yield return Wait(0.3f);
                // the camera goes round the angler; he stays turned to his float
                float bodyYaw = Player.transform.eulerAngles.y;
                var orbit = Player.Orbit;
                Player.SetOrbit(orbit.x + 70f, orbit.y);
                yield return Wait(0.6f);
                float turned = Mathf.Abs(Mathf.DeltaAngle(bodyYaw, Player.transform.eulerAngles.y));
                Debug.Log($"SMOKE view3 3p orbit: camera +70 deg, the body turned {turned:0.0} deg");
                if (turned > 1f)
                    Fail($"the orbit turned the angler while he fishes ({turned:0} deg)");
                yield return AnglerShot("view_3p_orbit");
                Player.SetOrbit(orbit.x, orbit.y);
                yield return Wait(0.4f);

                // 4. the fight in third person, then back to first person in it
                Rod.SmokeBiteNow();
                float w = 0f;
                while (Rod.State != RodState.Bite && w < 40f)
                {
                    if (Rod.State == RodState.Waiting)
                        Rod.SmokeBiteNow();
                    w += Time.unscaledDeltaTime;
                    yield return null;
                }
                if (Rod.State == RodState.Bite)
                {
                    Rod.SmokeStrike();
                    yield return Wait(1f);
                    yield return CheckLine("third person in the fight");
                    yield return AnglerShot("view_3p_fight");
                    Rod.SmokeReel = true;
                    w = 0f;
                    while (w < 1f && Rod.State == RodState.Fight) { w += Time.deltaTime; yield return null; }
                    yield return AnglerShot("view_3p_fight_reel");
                    Player.SetThirdPerson(false);
                    yield return Wait(0.3f);
                    bool back = Player.Camera.enabled && Camera.main == Player.Camera && !third.enabled;
                    Debug.Log($"SMOKE view3: back to first person {(back ? "ok" : "FAILED")}, state {Rod.State}");
                    if (!back)
                        Fail("first person did not come back");
                    if (Rod.State == RodState.Fight)
                    {
                        yield return CheckLine("first person in the fight");
                        // reeling in the fight: both hands in the frame through a whole turn of the crank (the left may leave
                        // it only in the cast); the left hand's knuckles dip lowest as the knob passes under, so the turn is
                        // measured: how many frames they are out and how far below the frame's edge they go
                        var eyeF = Player.Camera;
                        int seenF = 0, rightOutF = 0, leftOutF = 0;
                        float lowestLeft = 1f;
                        for (float tf = 0f; tf < 1.2f && Rod.State == RodState.Fight; tf += Time.deltaTime)
                        {
                            seenF++;
                            if (!InFrame(eyeF, first.RightHandPoint)) rightOutF++;
                            if (!InFrame(eyeF, first.LeftKnucklePoint)) leftOutF++;
                            if (first.LeftKnucklePoint is { } lk) lowestLeft = Mathf.Min(lowestLeft, eyeF.WorldToViewportPoint(lk).y);
                            yield return null;
                        }
                        Debug.Log($"SMOKE view3 1p fight framing: {seenF} frames reeling, right hand out {rightOutF}, left knuckles out {leftOutF}, lowest at {lowestLeft:0.00} of the height");
                        if (rightOutF > 0 || leftOutF > seenF / 4 || lowestLeft < -0.06f)
                            Fail($"first person in the fight: a hand out of the frame (right out {rightOutF}/{seenF} frames, left {leftOutF}/{seenF}, lowest {lowestLeft:0.00})");
                    }
                    // the line through the guides with the blank unbent, half and fully loaded, in both views (not reeling:
                    // the fish reeled in through the sweep was landed before its last loads, smoke d)
                    Rod.SmokeReel = false;
                    foreach (float share in new[] { 0f, 0.5f, 1f })
                    {
                        Rod.SmokeLoadKg = share * Rod.EffectiveLimit;
                        foreach (bool tp in new[] { false, true })
                        {
                            Player.SetThirdPerson(tp);
                            yield return Wait(0.6f);
                            yield return CheckLine($"{(tp ? "third" : "first")} person at {share * 100f:0} % load");
                        }
                    }
                    Rod.SmokeLoadKg = null;
                    Player.SetThirdPerson(false);
                    Rod.SmokeReel = true;
                    yield return Wait(0.3f);
                    yield return AnglerShot("view_1p_fight_reel");
                    yield return HandZoomShot("view_1p_fight_hand", first);
                    Rod.SmokeReel = false;
                    // the pump: the rod lifted by the whole arm, the wrist as at rest but for its share
                    if (Rod.State == RodState.Fight)
                    {
                        wristWatch = true;
                        Rod.SmokeLift = true;
                        yield return Wait(1.2f);
                        yield return AnglerShot("view_1p_fight_lift");
                        Rod.SmokeLift = false;
                        yield return Wait(0.6f);
                        wristWatch = false;
                        WristReport("lifting the rod in the fight and lowering it");
                    }
                }
                else
                    Fail($"no bite for the fight ({Rod.State})");

                // 5. walking in third person: the legs step (forward, back, running)
                Rod.Reset();
                Player.Place(Player.World.Lake.StartPoint, 0f);
                Player.SetThirdPerson(true);
                yield return Wait(0.5f);
                var thigh = world.Bone("thigh_l");
                var calf = world.Bone("calf_l");
                IEnumerator WalkTest(string name, Vector3 local, float speed)
                {
                    float swing = 0f, bend = 0f, t = 0f, gap = 0f;
                    var stand = thigh != null ? thigh.localRotation : Quaternion.identity;
                    var standCalf = calf != null ? calf.localRotation : Quaternion.identity;
                    bool shot = false;
                    while (t < 1.8f)
                    {
                        float dt = Mathf.Min(Time.deltaTime, 0.05f);
                        Player.Walk(Player.transform.rotation * local * (speed * dt), dt);
                        t += Time.deltaTime;
                        yield return null;
                        if (thigh != null)
                            swing = Mathf.Max(swing, Quaternion.Angle(stand, thigh.localRotation));
                        if (calf != null)
                            bend = Mathf.Max(bend, Quaternion.Angle(standCalf, calf.localRotation));
                        gap = Mathf.Max(gap, world.RodGripGapMm);
                        if (!shot && t > 1.1f)
                        {
                            shot = true;
                            yield return AnglerShot("view_3p_" + name);
                        }
                    }
                    Debug.Log($"SMOKE view3 {name}: thigh swung {swing:0} deg, knee {bend:0} deg, walk weight {world.GaitWeight:0.00}, the rod's handle {gap:0.0} mm from the hand at most");
                    if (world.RodGripGapMm < 0f || gap > 5f)
                        Fail($"{name}: the rod does not go with the right hand ({gap:0.0} mm, limit 5)");
                    if (swing < 12f || world.GaitWeight < 0.9f)
                        Fail($"{name}: the legs do not step (thigh {swing:0} deg, weight {world.GaitWeight:0.00})");
                    yield return Wait(0.6f);
                }
                yield return WalkTest("walk", Vector3.forward, 2.3f);
                yield return WalkTest("walk_back", Vector3.back, 2.3f);
                yield return WalkTest("run", Vector3.forward, 4.6f);
                yield return Wait(0.6f);
                Debug.Log($"SMOKE view3 stand: walk weight {world.GaitWeight:0.00}");
                if (world.GaitWeight > 0.05f)
                    Fail("the walk stays on the legs after stopping");

                // 5b. walking and running in first person, looking ahead, half down and down (the user's play test of
                // 0.22.5: the vest or another part of the model came into the picture while moving); the clothes nearer
                // the camera than Player.NearCut are not drawn
                Player.SetThirdPerson(false);
                foreach (var (pitch, speed, label) in new[] { (0f, 2.3f, "walk_ahead"), (0f, 4.6f, "run_ahead"), (45f, 4.6f, "run_half_down"), (75f, 2.3f, "walk_down") })
                {
                    Player.Place(Player.World.Lake.StartPoint, 0f);
                    Player.Look(0f, pitch);
                    yield return Wait(0.3f);
                    float nearest = float.MaxValue, ft = 0f;
                    bool fpShot = false;
                    while (ft < 1.4f)
                    {
                        float dt = Mathf.Min(Time.deltaTime, 0.05f);
                        Player.Walk(Player.transform.rotation * Vector3.forward * (speed * dt), dt);
                        ft += Time.deltaTime;
                        yield return null;
                        nearest = Mathf.Min(nearest, first.ClothDepthFrom(Player.Camera, Player.NearCut));
                        if (!fpShot && ft > 0.9f)
                        {
                            fpShot = true;
                            yield return AnglerShot("view_1p_" + label);
                        }
                    }
                    Debug.Log($"SMOKE view3 1p {label}: the nearest drawn clothes in the picture {(nearest < 100f ? $"{nearest * 100f:0.0} cm" : "none")} from the camera (cut at {Player.NearCut * 100f:0} cm)");
                }
                // back to the view behind for the steps after (they were written for it)
                Player.SetThirdPerson(true);

                // 6. the cast from behind: the preparation shows while the button is held, the stroke after it
                Rod.Reset();
                Player.Place(Player.World.Lake.StartPoint, 180f);
                Player.Look(180f, 8f);
                yield return Wait(0.6f);
                // since 0.22.6 the angler stands in the hold while the power is chosen; the preparation and the stroke play
                // whole after the release (the user's play test of 0.22.5)
                Rod.SmokeCharge = true;
                yield return Wait(0.8f);
                var poseEarly = world.Current;
                yield return AnglerShot("view_3p_charge_hold");
                Rod.SmokeCharge = false;
                yield return Wait(0.3f);
                var poseRelease = world.Current;
                yield return AnglerShot("view_3p_charge_prep");
                // the preparation plays at the left hand's pace (at most 6 cm a 0.05 s frame on the rod: Dostęp on the
                // review of 0.22.3), about 2-2.5 s: the back pose is looked for once it ends, within 3.5 s of the release
                float prepFor = 0.3f;
                while (world.Current == AnglerMotion.Pose.CastPrep && prepFor < 3.5f) { prepFor += Time.deltaTime; yield return null; }
                Debug.Log($"SMOKE view3 3p cast: the preparation after the release took {prepFor:0.00} s");
                var poseLate = world.Current;
                Debug.Log($"SMOKE view3 3p charge: {poseEarly} held at 0.8 s, {poseRelease} 0.3 s after the release, {poseLate} after it, power {Rod.CastPower:0.00}");
                if (poseEarly != AnglerMotion.Pose.Hold || poseRelease != AnglerMotion.Pose.CastPrep || poseLate != AnglerMotion.Pose.Cast)
                    Fail($"the cast: not the hold while charging, then the preparation and the stroke after the release ({poseEarly}, {poseRelease}, {poseLate})");
                w = 0f;
                while (!Rod.Swinging && w < 4f) { w += Time.deltaTime; yield return null; }
                yield return Wait(0.12f);
                yield return AnglerShot("view_3p_cast_stroke");
                Debug.Log($"SMOKE view3 motion blur: {(HdLook.MotionBlurOff ? "off" : "ON")}");
                if (!HdLook.MotionBlurOff)
                    Fail("the world's motion blur is on");
                w = 0f;
                while (Rod.State is RodState.Charging or RodState.Flying && w < 8f) { w += Time.deltaTime; yield return null; }
                yield return Wait(0.4f);
                Debug.Log($"SMOKE view3 3p cast: state {Rod.State}, line {Rod.LineOut:0.0} m");
                yield return CheckLine("third person after the cast");
                yield return AnglerShot("view_3p_cast_landed");
                // the float's window (0.22.6): shown while a float is in the water
                if (FindFirstObjectByType<FloatPreview>() is { } preview)
                {
                    Player.SetThirdPerson(false);
                    yield return Wait(0.5f);
                    Debug.Log($"SMOKE view3 float preview: method {Rod.Method}, rod {Rod.State}, showing {preview.Showing}, picture {(preview.Texture != null ? "drawn" : "none")}");
                    if (Rod.Method == Core.Methods.FishingMethod.Float && Rod.State == RodState.Waiting && preview.Texture == null)
                        Fail("the float's window is not shown with the float in the water");
                    yield return AnglerShot("view_1p_float_preview");
                    // the window's cost: the mean frame time over 2 s with it and without it
                    if (preview.Showing)
                    {
                        float MeanMs(int frames, float sum) => sum / frames * 1000f;
                        float onSum = 0f, offSum = 0f;
                        for (int f = 0; f < 120; f++) { yield return null; onSum += Time.unscaledDeltaTime; }
                        Settings.FloatPreview = false;
                        for (int f = 0; f < 10; f++) yield return null;
                        for (int f = 0; f < 120; f++) { yield return null; offSum += Time.unscaledDeltaTime; }
                        Settings.FloatPreview = true;
                        Debug.Log($"SMOKE view3 float preview cost: {MeanMs(120, onSum):0.00} ms a frame with the window ({1000f / MeanMs(120, onSum):0} FPS), {MeanMs(120, offSum):0.00} ms without ({1000f / MeanMs(120, offSum):0} FPS), quality {Settings.Quality}");
                    }
                    // the rod swung three times with the bail shut (0.22.6, the user's play test of 0.22.5: the line came off
                    // the spool as if the bail were open): the line keeps its length, the float comes towards the rod
                    float unlock = 0f;
                    while (Rod.CastLocked && unlock < 3f) { unlock += Time.deltaTime; yield return null; }
                    if (Rod.State == RodState.Waiting && !Rod.BailOpen)
                    {
                        float len0 = Rod.LineOut, grew = 0f;
                        var flat0 = Rod.BobberPoint - Player.transform.position;
                        flat0.y = 0f;
                        Rod.SmokeDrawn = 0f;
                        for (int sw = 0; sw < 3 && Rod.State == RodState.Waiting; sw++)
                            for (int f = 0; f < 16; f++)
                            {
                                Player.SmokeLook = f < 8 ? new Vector2(6f, -3f) : new Vector2(-6f, 3f);
                                yield return null;
                                grew = Mathf.Max(grew, Rod.LineOut - len0);
                            }
                        Player.SmokeLook = Vector2.zero;
                        yield return Wait(0.3f);
                        grew = Mathf.Max(grew, Rod.LineOut - len0);
                        var flat1 = Rod.BobberPoint - Player.transform.position;
                        flat1.y = 0f;
                        Debug.Log($"SMOKE view3 rod swung 3x, bail shut: line {len0:0.00} -> {Rod.LineOut:0.00} m (grew at most {grew * 100f:0.0} cm), float {flat0.magnitude:0.00} -> {flat1.magnitude:0.00} m from the angler, drawn in {Rod.SmokeDrawn:0.00} m, rod {Rod.State}");
                        if (grew > 0.02f || flat1.magnitude > flat0.magnitude - 0.02f)
                            Fail($"the rod swung with the bail shut: the line grew {grew * 100f:0.0} cm (goal at most 2), the float {flat0.magnitude - flat1.magnitude:0.00} m nearer (goal: nearer)");
                    }
                    Player.SetThirdPerson(true);
                }

                // 7. a short cast by the boat and the pier is wound in (the user's play test: stuck at 5.7 m)
                Rod.Reset();
                yield return Wait(0.3f);
                Rod.SmokeCharge = true;
                yield return Wait(0.32f);
                Rod.SmokeCharge = false;
                w = 0f;
                while (Rod.State is RodState.Charging or RodState.Flying && w < 8f) { w += Time.deltaTime; yield return null; }
                yield return Wait(0.5f);
                float outAt = Rod.LineOut;
                var bobberAt = Rod.BobberPoint;
                yield return AnglerShot("view_3p_short_cast");
                Rod.SmokeReel = true;
                w = 0f;
                float least = outAt;
                while (w < 14f && Rod.State == RodState.Waiting) { w += Time.deltaTime; least = Mathf.Min(least, Rod.LineOut); yield return null; }
                Rod.SmokeReel = false;
                Debug.Log($"SMOKE view3 short cast: {outAt:0.0} m out (float at {bobberAt}), after {w:0.0} s of reeling {Rod.State}, least {least:0.0} m");
                if (Rod.State == RodState.Waiting)
                    Fail($"the short cast does not come in ({outAt:0.0} -> {least:0.0} m in {w:0} s)");

                // 7b. a fast turn and C back and forth (Codex on 0.22.1: maybe a 12 s stand-still turning towards the camp and
                // pressing C): the longest frame
                Rod.Reset();
                Player.SetThirdPerson(false);
                yield return Wait(0.5f);
                GameRoot.WorstFrame = 0f;
                float turnStart = Player.transform.eulerAngles.y;
                for (float tw = 0f; tw < 0.6f; tw += Time.deltaTime)
                {
                    Player.Look(turnStart + 360f * tw / 0.6f, 4f);
                    yield return null;
                }
                for (int c = 0; c < 4; c++)
                {
                    Player.SetThirdPerson(c % 2 == 0);
                    Player.Look(turnStart + 90f * (c + 1), 4f);
                    yield return Wait(0.4f);
                }
                Player.SetThirdPerson(false);
                yield return Wait(0.5f);
                Debug.Log($"SMOKE view3 fast turn and C: the longest frame {GameRoot.WorstFrame * 1000f:0} ms");
                if (GameRoot.WorstFrame > 1.5f)
                    Fail($"a fast turn with C stood still {GameRoot.WorstFrame:0.0} s");

                // 8. the F1 card: a bite under it lets the bait go untouched (Codex on 0.22.1: 9 worms, 8 after the card)
                Player.SetThirdPerson(false);
                Rod.Reset();
                Player.Place(Player.World.Lake.StartPoint, 180f);
                yield return Wait(0.3f);
                Rod.SmokeCast(Player.transform.position + Player.transform.forward * 9f);
                yield return Wait(0.6f);
                if (Rod.State == RodState.Waiting)
                {
                    int baitsBefore = Rod.Profile.BaitCount(Rod.Profile.Bait);
                    Help(true);
                    yield return null;
                    Rod.SmokeBiteNow();
                    var seen = RodState.Waiting;
                    for (float hw = 0f; hw < 4f; hw += Time.deltaTime)
                    {
                        if (Rod.State != RodState.Waiting)
                            seen = Rod.State;
                        yield return null;
                    }
                    Help(false);
                    yield return Wait(0.3f);
                    int baitsAfter = Rod.Profile.BaitCount(Rod.Profile.Bait);
                    Debug.Log($"SMOKE view3 bite under the F1 card: state {seen} while the card was open, baits {baitsBefore} -> {baitsAfter}, now {Rod.State}");
                    if (seen != RodState.Waiting || baitsAfter != baitsBefore)
                        Fail($"a bite under the F1 card ({seen}, baits {baitsBefore} -> {baitsAfter})");
                }
                else
                    Fail($"no float in the water for the F1 card's bite test ({Rod.State})");
                Rod.Reset();
                Help(true);
                for (int i = 0; i < 10; i++)
                    yield return null;
                yield return AnglerShot("view_help");
                Help(false);
                gripWatching = false;
                for (int b = 0; b < 2; b++)
                {
                    var body = b == 0 ? first : world;
                    var ks = body.KeyState;
                    string who = b == 0 ? "first person" : "world body";
                    Debug.Log($"SMOKE view3 key pinch {who}: {keyFrames[b]} held frames (nearest other: {body.KeyOtherWho}), thumb {keyLo[b][0]:0.00}..{keyHi[b][0]:0.00} mm, " +
                              $"index side {keyLo[b][1]:0.00}..{keyHi[b][1]:0.00} mm, other fingers at least {keyOther[b]:0.00} mm, " +
                              $"wrist flexion {keyLo[b][2]:0}..{keyHi[b][2]:0} deg, deviation {keyLo[b][3]:0}..{keyHi[b][3]:0} deg, " +
                              $"drift on the knob {ks.DriftMm:0.000} mm {ks.DriftDeg:0.000} deg");
                    if (keyFrames[b] == 0)
                    {
                        Fail($"{who}: the left hand never held the knob in the key pinch");
                        continue;
                    }
                    if (keyLo[b][0] < -0.3f || keyHi[b][0] > 1f || keyLo[b][1] < -0.3f || keyHi[b][1] > 1f)
                        Fail($"{who}: the key pinch's contact off (thumb {keyLo[b][0]:0.0}..{keyHi[b][0]:0.0}, index {keyLo[b][1]:0.0}..{keyHi[b][1]:0.0} mm; limit 0..1 mm)");
                    if (keyOther[b] < -0.3f)
                        Fail($"{who}: a finger inside the knob ({keyOther[b]:0.0} mm)");
                    if (keyLo[b][2] < -60f || keyHi[b][2] > 70f || keyLo[b][3] < -35f || keyHi[b][3] > 20f)
                        Fail($"{who}: the left wrist out of its range (flexion {keyLo[b][2]:0}..{keyHi[b][2]:0}, deviation {keyLo[b][3]:0}..{keyHi[b][3]:0} deg)");
                    if (ks.DriftMm > 1f || ks.DriftDeg > 1f)
                        Fail($"{who}: the left hand moves on the knob ({ks.DriftMm:0.00} mm, {ks.DriftDeg:0.00} deg)");
                }
                Debug.Log($"SMOKE view3 right grip on the rod through every pose and change: first person {gripWatch[0]:0.000} mm {gripWatch[1]:0.000} deg, world body {gripWatch[2]:0.000} mm {gripWatch[3]:0.000} deg (limit 1 mm, 1 deg)");
                if (gripWatch[0] > 1f || gripWatch[1] > 1f || gripWatch[2] > 1f || gripWatch[3] > 1f)
                    Fail("the right hand moves on the rod between the animations");
            }
            finally
            {
                gripWatching = false;
                StopCoroutine(watcher);
                UnityEngine.Rendering.RenderPipelineManager.beginCameraRendering -= OnCam;
                StopCoroutine(wristWatcher);
                string[] leftNames = { "first person on the knob", "first person off the knob", "third person on the knob", "third person off the knob" };
                for (int k = 0; k < 4; k++)
                {
                    Debug.Log($"SMOKE view3 left wrist {leftNames[k]}: {leftFrames[k]} frames, worst {leftWorst[k] * 100f:0} % of its range ({leftWorstAt[k] ?? "-"})");
                    if (leftWorst[k] > 0.6f)
                        Fail($"the left wrist {leftNames[k]} at {leftWorst[k] * 100f:0} % of its range ({leftWorstAt[k]}); the goal is 60 %");
                }
                foreach (var cw in new[] { crankFirst, crankWorld })
                {
                    cw.Close();
                    Debug.Log("SMOKE view3 crank " + cw.Report());
                    if (cw.Failure() is { } why)
                        Fail(why);
                }
                string[] clothNames = { "first person", "world body" };
                for (int k = 0; k < 2; k++)
                {
                    Debug.Log($"SMOKE view3 clothes and rod {clothNames[k]}: {clothFrames[k]} frames measured, deepest {clothWorst[k].Mm:0.0} mm into the rod ({clothWorst[k].At})");
                    if (clothWorst[k].Mm > 0.5f)
                        Fail($"{clothNames[k]}: the clothes {clothWorst[k].Mm:0.0} mm inside the rod ({clothWorst[k].At}); the goal is none");
                }
                string[] elbowNames = { "first person", "world body" };
                for (int k = 0; k < 2; k++)
                {
                    Debug.Log($"SMOKE view3 elbows {elbowNames[k]} (holding, reeling, waiting, fight hold): {elbowFramesP[k]} frames, lowest elbow " +
                              $"{elbowLow[k].Drop * 100f:0} cm under its shoulder ({elbowLow[k].At}), widest upper arm {elbowWide[k].Angle:0} deg from the vertical ({elbowWide[k].At})" +
                              (k == 0 ? $"; the reel seat {pSeatLo:0.00}..{pSeatHi:0.00} m under the head bone, the rod {pPitchLo:0}..{pPitchHi:0} deg up" : ""));
                    // the first person's frame (the user's choice on 0.22.3, "zostaw A") holds the arms higher: measured
                    // and reported there, the rule binds the world body and the anglers by the water
                    if (k == 0)
                        continue;
                    if (elbowFramesP[k] > 0 && elbowLow[k].Drop < 0.15f)
                        Fail($"{elbowNames[k]}: an elbow only {elbowLow[k].Drop * 100f:0} cm under its shoulder ({elbowLow[k].At}); the goal is at least 15 cm");
                    if (elbowFramesP[k] > 0 && elbowWide[k].Angle > 45f)
                        Fail($"{elbowNames[k]}: an upper arm {elbowWide[k].Angle:0} deg from the vertical ({elbowWide[k].At}); the goal is at most 45 deg");
                }
                Rod.SmokeCharge = Rod.SmokeReel = false;
                Player.SetThirdPerson(false);
            }
            Rod.Reset();
        }

        /// <summary>
        /// The right hand of <paramref name="body"/> enlarged <paramref name="zoom"/> times from the camera that draws it,
        /// without moving it (an off-centre frustum round the fingertips), and the body's skinning dumped beside the shot.
        /// </summary>
        private static IEnumerator HandZoomShot(string name, AnglerMotion body, float zoom = 4f)
        {
            var cam = Camera.main;
            string? dir = Environment.GetEnvironmentVariable("FISHSIM_SMOKE_DIR");
            if (cam == null)
                yield break;
            var tips = new Vector3[12];
            int n = Mathf.Min(body.FingerTips(tips), body.RightTipCount);
            if (n == 0)
                yield break;
            var mid = Vector3.zero;
            for (int i = 0; i < n; i++)
                mid += tips[i] / n;
            var vp = cam.WorldToViewportPoint(mid);
            float near = cam.nearClipPlane, h = near * Mathf.Tan(cam.fieldOfView * 0.5f * Mathf.Deg2Rad), w = h * cam.aspect;
            float cx = (vp.x * 2f - 1f) * w, cy = (vp.y * 2f - 1f) * h;
            cam.projectionMatrix = Matrix4x4.Frustum(cx - w / zoom, cx + w / zoom, cy - h / zoom, cy + h / zoom, near, cam.farClipPlane);
            for (int f = 0; f < 12; f++)
                yield return null;
            yield return AnglerShot(name);
            // the skinning dumped with the camera as the shot saw it (the same frame: the hands rest still)
            if (!string.IsNullOrEmpty(dir))
            {
                System.IO.Directory.CreateDirectory(dir);
                body.DumpSkin(System.IO.Path.Combine(dir, $"skin_pose_{name}.json"), !_skinMeshDumped.Contains(body.FirstPerson));
                _skinMeshDumped.Add(body.FirstPerson);
            }
            cam.ResetProjectionMatrix();
            yield return null;
        }

        private static readonly System.Collections.Generic.HashSet<bool> _skinMeshDumped = new();

        /// <summary>
        /// The left hand on the knob from close ahead on its left (the framing of the user's photograph), first with the
        /// old fingertip pinch (name_before) then with the key pinch (name): <paramref name="body"/>'s knob; the first
        /// person's body is drawn in that camera too (AnglerMotion.AlsoOwnCamera).
        /// </summary>
        private IEnumerator KeyShot(string name, AnglerMotion body)
        {
            var main = Camera.main;
            if (main == null)
                yield break;
            var cam = new GameObject("KeyCloseUp").AddComponent<Camera>();
            cam.depth = main.depth + 5f;
            cam.cullingMask = main.cullingMask;
            cam.nearClipPlane = 0.01f;
            cam.fieldOfView = 30f;
            cam.allowHDR = true;
            if (body.FirstPerson)
                AnglerMotion.AlsoOwnCamera = cam;
            foreach (bool old in new[] { true, false })
            {
                AnglerMotion.OldPinch = old;
                for (int f = 0; f < 4; f++)
                {
                    yield return null;
                    var knob = body.KeyKnob ?? (body.FirstPerson ? Rod.GripLeft.position : body.LeftHandPoint ?? Rod.GripLeft.position);
                    var from = knob - Player.transform.right * 0.2f + Player.transform.forward * 0.26f + Vector3.up * 0.08f;
                    cam.transform.SetPositionAndRotation(from, Quaternion.LookRotation(knob - from, Vector3.up));
                }
                yield return AnglerShot(old ? name + "_before" : name);
            }
            // the key pinch also from the knob's end (out along the crank's axis) and from above
            var k0 = body.KeyKnob ?? Rod.GripLeft.position;
            foreach (var (view, from) in new[] { ("_end", k0 - Player.transform.right * 0.3f + Vector3.up * 0.03f), ("_top", k0 + Vector3.up * 0.3f + Player.transform.forward * 0.04f) })
            {
                cam.transform.SetPositionAndRotation(from, Quaternion.LookRotation(k0 - from, view == "_top" ? Player.transform.forward : Vector3.up));
                for (int f = 0; f < 3; f++)
                    yield return null;
                yield return AnglerShot(name + view);
            }
            AnglerMotion.OldPinch = false;
            AnglerMotion.AlsoOwnCamera = null;
            Destroy(cam.gameObject);
            yield return null;
        }

        /// <summary>The crank turned round in four phases (0/90/180/270 deg from the reel's up), each from the side (out
        /// along the crank's axis) and the front: the crank turned by the smoke's reeling and stopped at each.</summary>
        private IEnumerator CrankShots(string name, AnglerMotion body)
        {
            var main = Camera.main;
            if (main == null)
                yield break;
            var cam = new GameObject("CrankCloseUp").AddComponent<Camera>();
            cam.depth = main.depth + 5f;
            cam.cullingMask = main.cullingMask;
            cam.nearClipPlane = 0.01f;
            cam.fieldOfView = 40f;
            cam.allowHDR = true;
            if (body.FirstPerson)
                AnglerMotion.AlsoOwnCamera = cam;
            var right = Player.transform.right;
            var fwd = Player.transform.forward;
            foreach (float phase in new[] { 0f, 90f, 180f, 270f })
            {
                Rod.SmokeReel = true;
                float from = Time.realtimeSinceStartup;
                while (Time.realtimeSinceStartup - from < 6f && Mathf.Abs(Mathf.DeltaAngle(body.CrankPhase, phase)) > 12f)
                    yield return null;
                Rod.SmokeReel = false;
                for (int f = 0; f < 3; f++)
                    yield return null;
                if (body.KeyKnob is not Vector3 knob)
                    continue;
                foreach (var (view, eye, look) in new[]
                         {
                             ("side", knob - right * 0.75f + Vector3.up * 0.15f, knob + right * 0.15f),
                             ("front", knob + fwd * 0.9f + Vector3.up * 0.2f - right * 0.2f, knob + right * 0.15f - fwd * 0.15f),
                         })
                {
                    cam.transform.SetPositionAndRotation(eye, Quaternion.LookRotation(look - eye, Vector3.up));
                    for (int f = 0; f < 2; f++)
                        yield return null;
                    yield return AnglerShot($"{name}_{phase:0}_{view}");
                }
                Debug.Log($"SMOKE view3 crank shots {name} at {body.CrankPhase:0} deg: elbow {body.LeftElbowBend:0} deg, wrist {body.LeftWrist.Flex:0}/{body.LeftWrist.Dev:0} deg, back of the hand {body.BackTilt:0} deg from the sky");
            }
            Rod.SmokeReel = true;
            AnglerMotion.AlsoOwnCamera = null;
            Destroy(cam.gameObject);
            yield return null;
        }

        /// <summary>
        /// The first person's framing for the user to choose (0.22.3; nothing in the game changes): A = the game's view
        /// holding and reeling; B = the world body's own eyes (its elbows low, the reel seat about 1.1 m up), the camera
        /// level, 15 and 25 degrees down. Saved as A_hold, A_reel, B_hold_p0/m15/m25, B_reel_p0/m15/m25.
        /// </summary>
        private IEnumerator FramingShots()
        {
            float since = Time.realtimeSinceStartup;
            while (Time.realtimeSinceStartup - since < 120f && (AnglerMotion.PlayerWorld == null || AnglerMotion.PlayerFirst == null
                   || !ModelLibrary.Has(Rod.WantedRodModel) || !ModelLibrary.Has(Rod.WantedReelModel)))
                yield return null;
            var world = AnglerMotion.PlayerWorld;
            if (world == null || AnglerMotion.PlayerFirst == null)
            {
                Debug.Log("SMOKE FAIL framing: no player bodies");
                _partFailed = true;
                yield break;
            }
            IEnumerator Wait(float seconds)
            {
                float t0 = Time.time;
                while (Time.time - t0 < seconds)
                    yield return null;
            }
            Rod.ApplyTackle();
            Day.SetWeatherNow(Core.Weather.Clear);
            Day.Hour = 12f;
            Day.Apply();
            Rod.Reset();
            Player.Place(Player.World.Lake.StartPoint, 180f);
            Player.Look(180f, 8f);
            yield return Wait(1.5f);
            yield return AnglerShot("A_hold");
            // reeling needs the line out: a cast 16 m ahead first, the bail closed
            Rod.SmokeCast(Player.transform.position + Player.transform.forward * 16f);
            for (float w = 0f; w < 12f && Rod.State != RodState.Waiting; w += Time.deltaTime)
                yield return null;
            yield return Wait(1.5f);
            Debug.Log($"SMOKE framing cast: state {Rod.State}, line {Rod.LineOut:0.0} m");
            Rod.SmokeReel = true;
            yield return Wait(1.2f);
            yield return AnglerShot("A_reel");
            Rod.SmokeReel = false;
            yield return Wait(0.5f);

            Player.ThirdPersonAllowed = true;
            Player.SetThirdPerson(true);
            yield return Wait(0.8f);
            var cam = new GameObject("FramingCam").AddComponent<Camera>();
            cam.depth = Player.Camera.depth + 2f;
            cam.cullingMask = Player.Camera.cullingMask;
            cam.nearClipPlane = 0.03f;
            cam.fieldOfView = Player.Camera.fieldOfView;
            cam.allowHDR = true;
            cam.depthTextureMode |= DepthTextureMode.Depth;
            cam.gameObject.AddComponent<PostFx>();
            world.SmokeCollapseHead(true);
            try
            {
                foreach (bool reel in new[] { false, true })
                {
                    Rod.SmokeReel = reel;
                    yield return Wait(1f);
                    foreach (int pitch in new[] { 0, 15, 25 })
                    {
                        for (int i = 0; i < 30; i++)
                        {
                            var body = world.transform;
                            var head = world.HeadBone.position;
                            var flat = Vector3.ProjectOnPlane(body.forward, Vector3.up).normalized;
                            // the eyes: some 9 cm before the head's joint and 7 cm over it
                            cam.transform.SetPositionAndRotation(head + flat * 0.09f + Vector3.up * 0.07f,
                                Quaternion.LookRotation(flat, Vector3.up) * Quaternion.Euler(pitch, 0f, 0f));
                            yield return null;
                        }
                        string name = $"B_{(reel ? "reel" : "hold")}_{(pitch == 0 ? "p0" : "m" + pitch)}";
                        yield return AnglerShot(name);
                        var r = world.RightHandPoint is { } rp ? cam.WorldToViewportPoint(rp) : Vector3.zero;
                        var l = world.LeftHandPoint is { } lp ? cam.WorldToViewportPoint(lp) : Vector3.zero;
                        bool InView(Vector3 v) => v.z > 0f && v.x > 0f && v.x < 1f && v.y > 0f && v.y < 1f;
                        Debug.Log($"SMOKE framing {name}: right hand {(InView(r) ? "in" : "out of")} the frame ({r.x:0.00}, {r.y:0.00}), left {(InView(l) ? "in" : "out of")} ({l.x:0.00}, {l.y:0.00}); " +
                                  $"elbows left {world.LeftElbow.Drop * 100f:0} cm / {world.LeftElbow.Angle:0} deg, right {world.RightElbow.Drop * 100f:0} cm / {world.RightElbow.Angle:0} deg; " +
                                  $"the reel seat {world.SeatHeight:0.00} m under the head bone ({world.HeadOverFeet - world.SeatHeight:0.00} m over the feet), rod {world.RodPitch:0} deg");
                    }
                }
            }
            finally
            {
                Rod.SmokeReel = false;
                world.SmokeCollapseHead(false);
                Destroy(cam.gameObject);
                Player.SetThirdPerson(false);
            }
            Debug.Log("SMOKE framing: done");
        }

        private static IEnumerator AnglerShot(string name)
        {
            yield return new WaitForEndOfFrame();
            var t = ScreenCapture.CaptureScreenshotAsTexture();
            SaveFull(t, name);
            Destroy(t);
        }
    }
}

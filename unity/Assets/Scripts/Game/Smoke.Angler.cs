using System;
using System.Collections;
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
            while (!Rod.Swinging && w < 0.5f) { w += Time.deltaTime; yield return null; }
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
        private IEnumerator ViewShots()
        {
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
                while (w < seconds) { w += Time.deltaTime; yield return null; }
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
            float worstGap = 0f;
            int lineFrames = 0, twinWrong = 0;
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
                if (shown.Twin != third)
                    twinWrong++;
            }
            IEnumerator CheckLine(string where)
            {
                worstGap = 0f;
                lineFrames = twinWrong = 0;
                watching = true;
                for (int i = 0; i < 12; i++)
                    yield return null;
                watching = false;
                Debug.Log($"SMOKE view3 line {where}: start {worstGap * 1000f:0.0} mm from the tip the camera sees (worst of {lineFrames} frames), wrong rod {twinWrong}");
                if (lineFrames == 0 || worstGap > 0.02f || twinWrong > 0)
                    Fail($"the line in {where} leaves {worstGap * 1000f:0} mm from the visible tip ({lineFrames} frames, wrong rod {twinWrong})");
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

                // 1. first person, charging to full: the hands and the reel stay in the frame; the power holds at full
                Rod.SmokeCharge = true;
                yield return Wait(1.5f);
                var eye = Player.Camera;
                bool handsIn = InFrame(eye, first.RightHandPoint) && InFrame(eye, first.LeftHandPoint, 0f);
                Debug.Log($"SMOKE view3 1p charge: power {Rod.CastPower:0.00}, right hand {Vp(eye, first.RightHandPoint)}, left {Vp(eye, first.LeftHandPoint)}");
                yield return AnglerShot("view_1p_charge_full");
                yield return Wait(0.6f);
                if (!handsIn)
                    Fail("first person at a full charge: a hand left the frame");
                if (Rod.CastPower < 0.99f)
                    Fail($"the cast power fell back while held ({Rod.CastPower:0.00} after 2.1 s)");
                Rod.SmokeCharge = false;
                float ws = 0f;
                while (!Rod.Swinging && ws < 0.5f) { ws += Time.deltaTime; yield return null; }
                yield return Wait(0.06f);
                yield return AnglerShot("view_1p_cast_swing");
                float w0 = 0f;
                while (Rod.State is RodState.Charging or RodState.Flying && w0 < 8f) { w0 += Time.deltaTime; yield return null; }
                yield return Wait(0.5f);
                Debug.Log($"SMOKE view3 1p cast: state {Rod.State}, line {Rod.LineOut:0.0} m");
                yield return CheckLine("first person after the cast");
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
                Rod.SmokeReel = false;
                yield return Wait(0.3f);
                if (!leftIn || first.KnobGapMm > 45f)
                    Fail($"first person waiting: the left hand off the knob or out of the frame ({first.KnobGapMm:0} mm)");

                // 2b. at rest the fingers stand still on the handle and the knob (the user on 0.22.1: they trembled):
                // the fingertips over 3 s, the right hand's in the rod's frame, the left hand's from the knob
                var tips = new Vector3[14];
                var firstTips = new Vector3[14];
                int tipCount = 0, rightCount = first.RightTipCount;
                float worstTip = 0f, worstSleeve = 0f;
                var sleeve = new System.Collections.Generic.List<Vector3>();
                var sleeve0 = new System.Collections.Generic.List<Vector3>();
                var armStart = new Vector3[3];
                var armDrift = new float[3];
                yield return Wait(0.6f);
                for (float t3 = 0f; t3 < 3f; t3 += Time.deltaTime)
                {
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
                            worstTip = Mathf.Max(worstTip, Vector3.Distance(local, firstTips[i]));
                    }
                    tipCount = n;
                    yield return null;
                }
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
                        yield return CheckLine("first person in the fight");
                    yield return AnglerShot("view_1p_fight_reel");
                    yield return HandZoomShot("view_1p_fight_hand", first);
                    Rod.SmokeReel = false;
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

                // 6. the cast from behind: the preparation shows while the button is held, the stroke after it
                Rod.Reset();
                Player.Place(Player.World.Lake.StartPoint, 180f);
                Player.Look(180f, 8f);
                yield return Wait(0.6f);
                Rod.SmokeCharge = true;
                yield return Wait(0.5f);
                var poseEarly = world.Current;
                yield return AnglerShot("view_3p_charge_prep");
                yield return Wait(1.4f);
                var poseLate = world.Current;
                yield return AnglerShot("view_3p_charge_back");
                Debug.Log($"SMOKE view3 3p charge: {poseEarly} at 0.5 s, {poseLate} at 1.9 s, power {Rod.CastPower:0.00}");
                if (poseEarly != AnglerMotion.Pose.CastPrep || poseLate != AnglerMotion.Pose.Cast)
                    Fail($"the cast's preparation does not show while charging ({poseEarly}, {poseLate})");
                Rod.SmokeCharge = false;
                w = 0f;
                while (!Rod.Swinging && w < 0.5f) { w += Time.deltaTime; yield return null; }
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

                // 8. the F1 card
                Player.SetThirdPerson(false);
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

        private static IEnumerator AnglerShot(string name)
        {
            yield return new WaitForEndOfFrame();
            var t = ScreenCapture.CaptureScreenshotAsTexture();
            SaveFull(t, name);
            Destroy(t);
        }
    }
}

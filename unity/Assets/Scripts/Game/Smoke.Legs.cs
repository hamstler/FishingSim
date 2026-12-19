using System.Collections;
using UnityEngine;

namespace FishingSim.Game
{
    /// <summary>
    /// FISHSIM_SMOKE_ONLY=legs,leftcast: the review Dostęp asked for on 0.22.3 (the user's questions), pictures and numbers only
    /// (no pass or fail of their own).
    /// <list type="bullet">
    /// <item>legs: the first-person camera looking down at the body: pitch 0, 30, 50, 70 and 80 deg (the game's mouse
    /// stops at 80) standing with the rod, waiting with the line out, walking (W) and running (Shift+W), and a quick look
    /// from 0 to 80 deg in 0.5 s, ten frames of 0.05 s. Each frame: the nearest drawn vertex of the body (part, bone), the
    /// vertices inside the near plane, the rod's and the reel's distance, what is hidden, the feet and legs in the frame
    /// and their height over the ground. Pictures legs_*.</item>
    /// <item>leftcast: the cast frame by frame every 0.05 s of game time (charge, swing, release, flight, back to the
    /// hold), in first person and on the world body from the side and from the front: the left wrist from the reel's
    /// foot, from the knob, on the knob or not, in the frame or not, its jump from the last frame, the fingers' clearance
    /// from the rod and the reel, the bail. Pictures leftcast_*.</item>
    /// </list>
    /// </summary>
    public sealed partial class Smoke
    {
        private void Fail(string what)
        {
            Debug.Log($"SMOKE FAIL {what}");
            _partFailed = true;
        }

        private static IEnumerator ReviewWait(float seconds)
        {
            for (float t = 0f; t < seconds; t += Time.deltaTime)
                yield return null;
        }

        private IEnumerator LegsReview()
        {
            var first = AnglerMotion.PlayerFirst;
            var lake = Player.World.Lake;
            if (first == null)
            {
                Debug.Log("SMOKE legs: no first-person body");
                yield break;
            }
            Day.SetWeatherNow(Core.Weather.Clear);
            Day.Hour = 12f;
            Day.Apply();
            var cam = Player.Camera;
            string Legs()
            {
                System.Func<float, float, float> ground = (x, z) => lake.HeightAt(x, z);
                return $"{first.BoneInView(cam, "foot_l", ground)}, {first.BoneInView(cam, "foot_r", ground)}, {first.BoneInView(cam, "ball_l", ground)}, " +
                       $"{first.BoneInView(cam, "calf_l", ground)}, {first.BoneInView(cam, "thigh_l", ground)}";
            }
            var world = AnglerMotion.PlayerWorld;
            string Soles()
            {
                var (fl, fr) = first.SoleGaps();
                var (wl, wr) = world != null ? world.SoleGaps() : (float.NaN, float.NaN);
                return $"soles over the ground: first-person body left {fl:0} right {fr:0} mm, world body left {wl:0} right {wr:0} mm";
            }
            // the soles' goal (Dostęp): the standing foot -1..+2 cm from the terrain, no foot deeper than 1 cm
            var soleFailed = new System.Collections.Generic.HashSet<string>();
            void SolesCheck(string what, bool walking, string? once = null)
            {
                // Dostęp's goal is for the world body and the anglers (the first-person body only lifts a foot out of the
                // ground: it keeps the rod where the view frames it); its soles are in the report
                foreach (var (name, body) in new[] { ("world", world) })
                {
                    if (body == null)
                        continue;
                    var (l, r) = body.SoleGaps();
                    if (float.IsNaN(l) || float.IsNaN(r))
                        continue;
                    float low = Mathf.Min(l, r), high = Mathf.Max(l, r);
                    if ((low < -10f || low > 20f || !walking && (high < -10f || high > 20f)) && (once == null || soleFailed.Add(once + name)))
                        Fail($"legs {what}: the {name} body's soles {l:0} / {r:0} mm over the ground (goal -10..20 mm{(walking ? " for the standing foot" : "")})");
                }
            }
            void Report(string what)
            {
                var (nearest, inside, report) = first.NearCamera(cam);
                var (seen, inFrame) = first.BootsVisible(cam);
                Debug.Log($"SMOKE legs {what}: camera pitch {cam.transform.eulerAngles.x:0} deg, rod {Rod.State}, pose {first.Current}; {report}; {Legs()}; " +
                          $"boots: {seen} of {inFrame} sampled points in the frame seen (left boot {first.BootsVisible(cam, -1).Seen}, right {first.BootsVisible(cam, 1).Seen}); {Soles()}");
            }
            void BootsCheck(string what)
            {
                var (seen, inFrame) = first.BootsVisible(cam);
                if (seen == 0)
                    Fail($"legs {what}: no part of the boots seen ({inFrame} sampled points in the frame; goal: both feet seen)");
            }
            float[] pitches = { 0f, 30f, 50f, 70f, 80f };
            // 1. standing with the rod, 2. waiting with the line out
            Rod.Reset();
            Player.Place(lake.StartPoint, 180f);
            Player.Look(180f, 0f);
            yield return ReviewWait(1.2f);
            foreach (var p in pitches)
            {
                Player.Look(180f, p);
                yield return ReviewWait(0.5f);
                yield return new WaitForEndOfFrame();
                Report($"standing p{p:0}");
                SolesCheck($"standing p{p:0}", false);
                if (p >= 70f)
                    BootsCheck($"standing p{p:0}");
                yield return AnglerShot($"legs_stand_p{p:0}");
            }
            Player.Look(180f, 8f);
            Rod.SmokeCharge = true;
            yield return ReviewWait(0.8f);
            Rod.SmokeCharge = false;
            float t = 0f;
            while (Rod.State != RodState.Waiting && t < 6f) { t += Time.deltaTime; yield return null; }
            yield return ReviewWait(1.5f);
            foreach (var p in pitches)
            {
                Player.Look(180f, p);
                yield return ReviewWait(0.5f);
                yield return new WaitForEndOfFrame();
                Report($"waiting p{p:0}");
                SolesCheck($"waiting p{p:0}", false);
                if (p >= 70f)
                    BootsCheck($"waiting p{p:0}");
                yield return AnglerShot($"legs_wait_p{p:0}");
            }
            // 3. walking and 4. running (the rod reeled in first; away from the water, from the start each time)
            Rod.Reset();
            foreach (var (name, run) in new[] { ("walk", false), ("run", true) })
                foreach (var p in pitches)
                {
                    Player.Place(lake.StartPoint, 0f);
                    Player.Look(0f, p);
                    yield return ReviewWait(0.3f);
                    Controls.Simulate(Act.Forward, true);
                    Controls.Simulate(Act.Run, run);
                    float lowL = 9f, highL = -9f;
                    for (float w = 0f; w < 1.4f; w += Time.deltaTime)
                    {
                        Player.Look(0f, p);
                        if (first.Bone("foot_l") is { } fl)
                        {
                            float h = fl.position.y - lake.HeightAt(fl.position.x, fl.position.z);
                            lowL = Mathf.Min(lowL, h);
                            highL = Mathf.Max(highL, h);
                        }
                        // the soles every frame after the first 0.4 s (the gait has come in), at the frame's end: the
                        // first-person body hangs under the player, who has stepped on before the bodies' LateUpdate
                        yield return new WaitForEndOfFrame();
                        if (w > 0.4f && p == 0f)
                            SolesCheck($"{name} at {w:0.00} s", true, name);
                        yield return null;
                    }
                    Report($"{name} p{p:0} (left foot {lowL * 100f:0.0}..{highL * 100f:0.0} cm over the ground through 1.4 s)");
                    yield return AnglerShot($"legs_{name}_p{p:0}");
                    Controls.SimulateNone();
                    yield return ReviewWait(0.3f);
                }
            // 5. a quick look down, 0 to 80 deg in 0.5 s: ten frames of 0.05 s
            Player.Place(lake.StartPoint, 180f);
            Player.Look(180f, 0f);
            yield return ReviewWait(1f);
            Time.captureDeltaTime = 0.05f;
            try
            {
                for (int k = 1; k <= 10; k++)
                {
                    Player.Look(180f, 80f * k / 10f);
                    yield return null;
                    Report($"quick look frame {k} ({k * 0.05f:0.00} s)");
                    yield return AnglerShot($"legs_quick_{k:00}");
                }
            }
            finally
            {
                Time.captureDeltaTime = 0f;
            }
            Player.Look(180f, 8f);
            Debug.Log("SMOKE legs: done");
        }

        private IEnumerator LeftCastReview()
        {
            var first = AnglerMotion.PlayerFirst;
            var world = AnglerMotion.PlayerWorld;
            var lake = Player.World.Lake;
            if (first == null || world == null)
            {
                Debug.Log("SMOKE leftcast: no player bodies");
                yield break;
            }
            Day.SetWeatherNow(Core.Weather.Clear);
            Day.Hour = 12f;
            Day.Apply();
            Player.ThirdPersonAllowed = true;
            foreach (var (view, body) in new[] { ("1p", first), ("side", world), ("front", world) })
            {
                Rod.Reset();
                Player.SetThirdPerson(view != "1p");
                Player.Place(lake.StartPoint, 180f);
                Player.Look(180f, 8f);
                yield return ReviewWait(1.5f);
                // the world body from its side and its front: a camera of the smoke's own over the game's (the orbit behind
                // would turn the body with it while the cast charges)
                Camera cam = Player.Camera;
                Camera? own = null;
                if (view != "1p")
                {
                    own = new GameObject("LeftCastCam").AddComponent<Camera>();
                    own.depth = Player.Camera.depth + 2f;
                    own.cullingMask = Player.Camera.cullingMask;
                    own.nearClipPlane = 0.03f;
                    own.fieldOfView = 40f;
                    own.allowHDR = true;
                    own.depthTextureMode |= DepthTextureMode.Depth;
                    own.gameObject.AddComponent<PostFx>();
                    var root = Player.transform;
                    var at = root.position + Vector3.up * 1.25f;
                    var from = view == "side" ? at - root.right * 3.2f + Vector3.up * 0.2f : at + root.forward * 3.4f + Vector3.up * 0.2f;
                    own.transform.position = from;
                    own.transform.LookAt(at);
                    cam = own;
                }
                Vector3? last = null, lastOnRod = null;
                // the left hand's way from the bail to the butt (0.22.6): its largest step and whether it ever went away
                float glideJump = 0f, glideLeft = float.NaN, glideBack = 0f;
                int glideFrames = 0;
                string glideJumpAt = "", glideBackAt = "";
                float worldJump = 0f;
                string worldAt = "";
                float worstJump = 0f, rodGap = float.MaxValue, reelGap = float.MaxValue, buttWorst = 0f, bailAtOpen = float.NaN;
                string worstAt = "", rodAt = "", reelAt = "", buttAt = "";
                bool wasOpen = false, swung = false;
                int buttFrames = 0;
                float sleeveNear = float.MaxValue;
                string sleeveAt = "-";
                int k = 0;
                Time.captureDeltaTime = 0.05f;
                try
                {
                    // the charge (1 s), the release, the swing, the flight and the way back to holding (up to 4 s)
                    // after the release the smoke moves the mouse and walks (0.22.6: the cast runs whole, nothing moves the
                    // angler until the bail is shut)
                    Rod.SmokeCharge = true;
                    Vector3 lockedAt = Vector3.zero;
                    float lockedYaw = 0f;
                    bool locking = false;
                    for (; k < 180; k++)
                    {
                        if (k == 20)
                        {
                            Rod.SmokeCharge = false;
                            Player.SmokeLook = new Vector2(3f, 1.5f);
                            Player.SmokeMove = Vector3.forward;
                            lockedAt = Player.transform.position;
                            lockedYaw = Player.transform.eulerAngles.y;
                            locking = true;
                        }
                        yield return null;
                        if (locking)
                        {
                            float drift = Vector3.Distance(Player.transform.position, lockedAt) * 100f, turn = Mathf.Abs(Mathf.DeltaAngle(Player.transform.eulerAngles.y, lockedYaw));
                            if (drift > 1f || turn > 0.5f)
                            {
                                if (Rod.CastLocked)
                                    Fail($"leftcast {view}: the mouse or the keys moved the angler in the cast ({drift:0.0} cm, {turn:0.0} deg at frame {k}, rod {Rod.State})");
                                Debug.Log($"SMOKE leftcast {view}: the lock ended at frame {k} ({k * 0.05f:0.00} s, rod {Rod.State}, bail open {Rod.BailOpen})");
                                locking = false;
                                Player.SmokeLook = Vector2.zero;
                                Player.SmokeMove = Vector3.zero;
                                Player.Place(lockedAt, 180f);
                                Player.Look(180f, 8f);
                            }
                        }
                        // measured where the frame is drawn (after every LateUpdate), as its picture: read after the
                        // Updates only, the first-person rod (placed in Update) had moved on while the hand was the last
                        // frame's, 100-200 mm a frame through the stroke (leftcast 1p r41-r46: "off the butt" while the
                        // picture showed the hand on it; the world body's clip rod moves after the reading, so it read true)
                        if (!EarlyRead)
                            yield return EndOfFrame;
                        var (wrist, report) = body.LeftInCast(cam);
                        if (view == "1p")
                        {
                            float sleeve = body.ClothDepthFrom(cam);
                            report += $", clothes from the camera {sleeve * 100f:0.0} cm";
                            if (sleeve < sleeveNear)
                                (sleeveNear, sleeveAt) = (sleeve, $"frame {k} ({k * 0.05f:0.00} s, rod {Rod.State}, pose {body.Current})");
                        }
                        // the hand's own path: in the rod's frame (the reel's foot), the swing's own speed left out (the
                        // butt it holds moves at 2-4 m/s through the stroke); the world's jump is reported beside it
                        float moved = last is Vector3 l ? Vector3.Distance(wrist, l) * 1000f : 0f;
                        float jump = lastOnRod is Vector3 lr ? Vector3.Distance(body.CastWristOnRod, lr) : 0f;
                        last = wrist;
                        lastOnRod = body.CastWristOnRod;
                        if (moved > worldJump)
                            (worldJump, worldAt) = (moved, $"frame {k} ({k * 0.05f:0.00} s, rod {Rod.State})");
                        if (body.Gliding)
                        {
                            glideFrames++;
                            if (glideFrames > 1 && jump > glideJump)
                                (glideJump, glideJumpAt) = (jump, $"frame {k}");
                            if (!float.IsNaN(glideLeft) && body.GlideLeftMm > glideLeft + 1f && body.GlideLeftMm - glideLeft > glideBack)
                                (glideBack, glideBackAt) = (body.GlideLeftMm - glideLeft, $"frame {k}");
                            glideLeft = body.GlideLeftMm;
                        }
                        if (jump > worstJump)
                        {
                            worstJump = jump;
                            worstAt = $"frame {k} ({k * 0.05f:0.00} s, rod {Rod.State})";
                        }
                        Debug.Log($"SMOKE leftcast {view} frame {k:000} {k * 0.05f:0.00} s rod {Rod.State}: {report}, moved {jump:0} mm on the rod since the last frame ({jump / 50f:0.00} m/s), {moved:0} mm in the world");
                        string at = $"frame {k} ({k * 0.05f:0.00} s, rod {Rod.State}, pose {body.Current})";
                        if (!float.IsNaN(body.CastRodGap) && body.CastRodGap < rodGap) (rodGap, rodAt) = (body.CastRodGap, at);
                        if (!float.IsNaN(body.CastReelGap) && body.CastReelGap < reelGap) (reelGap, reelAt) = (body.CastReelGap, at);
                        // the bail's opening: where the left index was in that frame
                        // the bail this body shows: the game's on the first-person rod, the clip reel's on the world body
                        bool open = body.FirstPerson ? Rod.BailOpen : body.ShownBailOpen;
                        if (open && !wasOpen && float.IsNaN(bailAtOpen))
                            bailAtOpen = body.CastBailGap;
                        wasOpen = open;
                        // the swing and the flight: the hand on the butt (the stroke's lever)
                        swung |= Rod.Swinging;
                        if (swung && Rod.State is RodState.Charging or RodState.Flying && !float.IsNaN(body.CastButtGap))
                        {
                            buttFrames++;
                            if (body.CastButtGap > buttWorst) (buttWorst, buttAt) = (body.CastButtGap, at);
                        }
                        if (EarlyRead)
                            yield return EndOfFrame;
                        var shot = ScreenCapture.CaptureScreenshotAsTexture();
                        SaveFull(shot, $"leftcast_{view}_{k:000}");
                        Destroy(shot);
                        if (k > 40 && Rod.State == RodState.Waiting && body.Current == AnglerMotion.Pose.Hold && body.LeftOnKnob)
                            break;
                    }
                }
                finally
                {
                    Time.captureDeltaTime = 0f;
                    Rod.SmokeCharge = false;
                    Player.SmokeLook = Vector2.zero;
                    Player.SmokeMove = Vector3.zero;
                    if (own != null)
                        Destroy(own.gameObject);
                }
                if (view == "1p")
                {
                    Debug.Log($"SMOKE leftcast 1p glide: {glideFrames} frames from the bail to the butt, the largest step {glideJump:0} mm on the rod ({glideJumpAt}), " +
                              $"{(glideBack > 0f ? $"went away from the grip by {glideBack:0.0} mm ({glideBackAt})" : "the distance to the grip only shrank")}, {glideLeft:0} mm left at the end");
                    if (glideFrames == 0 || glideJump > 40f || glideBack > 0f)
                        Fail($"leftcast 1p: the left hand's way from the bail to the butt ({glideFrames} frames, step up to {glideJump:0} mm, the goal at most 40; away {glideBack:0.0} mm, the goal 0)");
                }
                if (view == "1p")
                    Debug.Log($"SMOKE leftcast 1p clothes: nearest {sleeveNear * 100f:0.0} cm in front of the camera at {sleeveAt} (the reel's own limit 25 cm)");
                Debug.Log($"SMOKE leftcast {view}: {k + 1} frames, the largest jump of the left wrist on the rod {worstJump:0} mm in one frame of 0.05 s ({worstJump / 50f:0.00} m/s) at {worstAt}; " +
                          $"in the world {worldJump:0} mm at {worldAt} (with the rod's own swing)");
                Debug.Log($"SMOKE leftcast {view}: fingers from the rod at least {rodGap:0.0} mm ({rodAt}), from the reel {reelGap:0.0} mm ({reelAt}); " +
                    $"through the swing and the flight ({buttFrames} frames) the nearest finger at most {buttWorst:0.0} mm from the butt ({buttAt}); " +
                    $"the bail opened with the index tip {bailAtOpen:0.0} mm from it");
                // Dostęp's goals for the cast (the review of 0.22.3): a smooth path, no finger inside the gear, the butt held
                // through the stroke, the bail opened by the hand
                if (worstJump > 60f)
                    Fail($"leftcast {view}: the left wrist jumps {worstJump:0} mm on the rod in a 0.05 s frame at {worstAt} (goal at most 60)");
                if (rodGap < 0f)
                    Fail($"leftcast {view}: a left finger {-rodGap:0.0} mm inside the rod at {rodAt} (goal 0)");
                if (reelGap < 0f)
                    Fail($"leftcast {view}: a left finger {-reelGap:0.0} mm inside the reel at {reelAt} (goal 0)");
                if (buttFrames == 0 || buttWorst > 10f)
                    Fail($"leftcast {view}: through the swing the left hand {(buttFrames == 0 ? "was never measured on" : $"{buttWorst:0.0} mm off")} the butt (goal at most 10 mm)");
                if (float.IsNaN(bailAtOpen) || bailAtOpen > 20f)
                    Fail($"leftcast {view}: the bail opened with the left index {(float.IsNaN(bailAtOpen) ? "not measured" : $"{bailAtOpen:0} mm")} from it (goal: touching, at most 20 mm)");
            }
            Player.SetThirdPerson(false);
            Rod.Reset();
            Debug.Log("SMOKE leftcast: done");
        }
    }
}

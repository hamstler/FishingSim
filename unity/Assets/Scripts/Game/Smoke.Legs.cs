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
            void Report(string what)
            {
                var (nearest, inside, report) = first.NearCamera(cam);
                Debug.Log($"SMOKE legs {what}: camera pitch {cam.transform.eulerAngles.x:0} deg, rod {Rod.State}, pose {first.Current}; {report}; {Legs()}");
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
                Report($"standing p{p:0}");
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
                Report($"waiting p{p:0}");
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
                Vector3? last = null;
                float worstJump = 0f;
                string worstAt = "";
                int k = 0;
                Time.captureDeltaTime = 0.05f;
                try
                {
                    // the charge (1 s), the release, the swing, the flight and the way back to holding (up to 4 s)
                    Rod.SmokeCharge = true;
                    for (; k < 120; k++)
                    {
                        if (k == 20)
                            Rod.SmokeCharge = false;
                        yield return null;
                        var (wrist, report) = body.LeftInCast(cam);
                        float jump = last is Vector3 l ? Vector3.Distance(wrist, l) * 1000f : 0f;
                        last = wrist;
                        if (jump > worstJump)
                        {
                            worstJump = jump;
                            worstAt = $"frame {k} ({k * 0.05f:0.00} s, rod {Rod.State})";
                        }
                        Debug.Log($"SMOKE leftcast {view} frame {k:000} {k * 0.05f:0.00} s rod {Rod.State}: {report}, moved {jump:0} mm since the last frame ({jump / 50f:0.00} m/s)");
                        yield return AnglerShot($"leftcast_{view}_{k:000}");
                        if (k > 40 && Rod.State == RodState.Waiting && body.Current == AnglerMotion.Pose.Hold && body.LeftOnKnob)
                            break;
                    }
                }
                finally
                {
                    Time.captureDeltaTime = 0f;
                    Rod.SmokeCharge = false;
                    if (own != null)
                        Destroy(own.gameObject);
                }
                Debug.Log($"SMOKE leftcast {view}: {k + 1} frames, the largest jump of the left wrist {worstJump:0} mm in one frame of 0.05 s ({worstJump / 50f:0.00} m/s) at {worstAt}");
            }
            Player.SetThirdPerson(false);
            Rod.Reset();
            Debug.Log("SMOKE leftcast: done");
        }
    }
}

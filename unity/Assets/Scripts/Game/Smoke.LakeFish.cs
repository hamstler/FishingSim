using System;
using System.Collections;
using UnityEngine;

namespace FishingSim.Game
{
    /// <summary>
    /// FISHSIM_SMOKE_ONLY=lakefish: the lake's fish (Swimmers) at a clear noon from the pier's end, from the bank over
    /// the shallows and from the boat over 1-2 m of water. At each spot, after 12 s for the fish to come and go: the
    /// average and worst frame of 300 frames (VSync and the frame limit off), how many fish are shown (average, most),
    /// how many swim within sight range of the angler, and an audit of every shown fish's model against the lake bed
    /// and the surface (its vertices: how far into the ground, how far out of the water). A picture of each view
    /// (lakefish_&lt;spot&gt;.png) and a close look from above at the shown fish nearest the bed
    /// (lakefish_&lt;spot&gt;_close.png). Last the boat 80 m or more from the pier (boat_far: the schools come to the
    /// angler). FISHSIM_LAKEFISH_FRAMES sets the measured frames.
    /// </summary>
    public sealed partial class Smoke
    {
        private IEnumerator LakeFishShots()
        {
            var lake = Player.World.Lake;
            var swim = FindFirstObjectByType<Swimmers>();
            if (swim == null)
            {
                Debug.Log("SMOKE FAIL lakefish: no Swimmers");
                _partFailed = true;
                yield break;
            }
            int frames = int.TryParse(Environment.GetEnvironmentVariable("FISHSIM_LAKEFISH_FRAMES"), out int f) ? Math.Max(30, f) : 300;
            int keepVsync = QualitySettings.vSyncCount, keepRate = Application.targetFrameRate;
            QualitySettings.vSyncCount = 0;
            Application.targetFrameRate = -1;
            Day.SetWeatherNow(Core.Weather.Clear);
            Day.Murk = 0f;
            Day.Hour = 12.5f;
            Day.Apply();
            yield return null;
            yield return null;
            Day.SetWeatherNow(Core.Weather.Clear);
            GameRoot.HideHud = true;
            Rod.ShowRod(false);

            // the bank: the shore point nearest the pier with dry ground 0.1-0.6 m up and 0.5 m of water 5 m out
            Vector3 bank = Vector3.zero, toWater = Vector3.back;
            bool foundBank = false;
            for (float r = 14f; r < 140f && !foundBank; r += 3f)
                for (int a = 0; a < 72 && !foundBank; a++)
                {
                    float yaw = a * 5f * Mathf.Deg2Rad;
                    var p = new Vector3(Mathf.Sin(yaw) * r, 0f, Mathf.Cos(yaw) * r);
                    float h = lake.HeightAt(p.x, p.z);
                    if (h < 0.1f || h > 0.6f || !lake.IsWalkable(p.x, p.z))
                        continue;
                    for (int b = 0; b < 24; b++)
                    {
                        float by = b * 15f * Mathf.Deg2Rad;
                        var dir = new Vector3(Mathf.Sin(by), 0f, Mathf.Cos(by));
                        if (lake.DepthAt(p.x + dir.x * 5f, p.z + dir.z * 5f) > 0.5f && lake.DepthAt(p.x + dir.x * 2f, p.z + dir.z * 2f) > 0.05f)
                        {
                            bank = new Vector3(p.x, h, p.z);
                            toWater = dir;
                            foundBank = true;
                            break;
                        }
                    }
                }
            // the boat: out from the bank along the same line until 1.2 m of water (most fish there have the bed close)
            var boatAt = bank + toWater * 8f;
            for (float d = 4f; d < 60f; d += 0.5f)
            {
                var p = bank + toWater * d;
                if (lake.DepthAt(p.x, p.z) >= 1.2f)
                {
                    boatAt = new Vector3(p.x, 0f, p.z);
                    break;
                }
            }
            boatAt.y = 0f;
            // far out: the boat over 1-2 m of water 80 m or more from the pier (the schools must come to the angler)
            var farAt = Vector3.zero;
            bool foundFar = false;
            for (float r = 80f; r < 200f && !foundFar; r += 5f)
                for (int a = 0; a < 72 && !foundFar; a++)
                {
                    float yaw = a * 5f * Mathf.Deg2Rad;
                    var p = new Vector3(Mathf.Sin(yaw) * r, 0f, Mathf.Cos(yaw) * r);
                    float d = lake.DepthAt(p.x, p.z);
                    if (d >= 1f && d <= 2f && lake.DepthAt(p.x + 3f, p.z) > 0.8f && lake.DepthAt(p.x - 3f, p.z) > 0.8f)
                    {
                        farAt = p;
                        foundFar = true;
                    }
                }
            float waterYaw = Mathf.Atan2(toWater.x, toWater.z) * Mathf.Rad2Deg;
            Debug.Log($"SMOKE lakefish spots: bank {(foundBank ? bank.ToString() : "none")} facing {waterYaw:0}, boat {boatAt} ({lake.DepthAt(boatAt.x, boatAt.z):0.00} m), " +
                      $"far {(foundFar ? $"{farAt} ({lake.DepthAt(farAt.x, farAt.z):0.00} m)" : "none")}");

            var spots = new (string Name, Vector3 At, float Yaw, float Pitch, bool Boat)[]
            {
                ("pier", new Vector3(0f, WorldView.PierDeck, -3.6f), 180f, 32f, false),
                ("bank", bank, waterYaw, 34f, false),
                ("boat", boatAt, waterYaw + 150f, 38f, true),
                ("boat_far", farAt, 200f, 38f, true),
            };
            var timing = new FrameTiming[1];
            foreach (var spot in spots)
            {
                if ((spot.Name == "bank" && !foundBank) || (spot.Name == "boat_far" && !foundFar))
                    continue;
                if (spot.Boat)
                {
                    Boat.Board();
                    Player.Riding = Boat;
                    Boat.transform.position = spot.At;
                }
                else
                    Player.Place(spot.At, spot.Yaw);
                Player.Look(spot.Yaw, spot.Pitch);
                // the fish come and go (and the newly shown ones get their models, one a frame)
                float settle = Time.realtimeSinceStartup;
                while (Time.realtimeSinceStartup - settle < 12f)
                {
                    if (spot.Boat)
                        Boat.transform.position = spot.At;
                    yield return null;
                }
                yield return new WaitForEndOfFrame();
                var shot = ScreenCapture.CaptureScreenshotAsTexture();
                SaveFull(shot, $"lakefish_{spot.Name}");
                Destroy(shot);

                var times = new float[frames];
                double gpuSum = 0, cpuSum = 0;
                int timed = 0, shownSum = 0, shownMost = 0, rangeSum = 0;
                int audited = 0, intoBed = 0, outOfWater = 0;
                float worstBed = float.MinValue, worstTop = float.MinValue;
                float last = Time.realtimeSinceStartup;
                for (int i = 0; i < frames; i++)
                {
                    if (spot.Boat)
                        Boat.transform.position = spot.At;
                    yield return null;
                    float now = Time.realtimeSinceStartup;
                    times[i] = (now - last) * 1000f;
                    last = now;
                    shownSum += swim.ShownCount;
                    shownMost = Math.Max(shownMost, swim.ShownCount);
                    rangeSum += swim.InRangeCount;
                    FrameTimingManager.CaptureFrameTimings();
                    if (FrameTimingManager.GetLatestTimings(1, timing) > 0 && timing[0].gpuFrameTime > 0)
                    {
                        gpuSum += timing[0].gpuFrameTime;
                        cpuSum += Math.Max(timing[0].cpuMainThreadFrameTime, timing[0].cpuRenderThreadFrameTime);
                        timed++;
                    }
                    // (the audit reads the models' vertices: every 15th frame, and after the frame was timed)
                    if (i % 15 == 7)
                    {
                        var au = swim.Audit();
                        audited += au.Fish;
                        intoBed += au.IntoBed;
                        outOfWater += au.OutOfWater;
                        if (au.Fish > 0)
                        {
                            worstBed = Mathf.Max(worstBed, au.WorstBed);
                            worstTop = Mathf.Max(worstTop, au.WorstTop);
                        }
                        last = Time.realtimeSinceStartup;
                    }
                }
                Array.Sort(times);
                float sum = 0f;
                foreach (float t in times)
                    sum += t;
                float avg = sum / frames, p99 = times[(int)(frames * 0.99f) - 1], worst = times[^1];
                Debug.Log($"SMOKE lakefish {spot.Name}: frame avg {avg:0.00} ms ({1000f / avg:0} FPS), 99 % {p99:0.00} ms, worst {worst:0.00} ms, " +
                          $"GPU {(timed > 0 ? gpuSum / timed : 0):0.00} ms, CPU {(timed > 0 ? cpuSum / timed : 0):0.00} ms; " +
                          $"shown fish avg {shownSum / (float)frames:0.0}, most {shownMost}; within {Swimmers.VisibleRange:0} m avg {rangeSum / (float)frames:0.0} of {swim.AgentCount} agents; " +
                          $"audit {audited} fish: into the bed {intoBed} (worst {(audited > 0 ? worstBed * 100f : 0):0.0} cm), out of the water {outOfWater} (worst {(audited > 0 ? worstTop * 100f : 0):0.0} cm)");

                // a close look from above at the shown fish nearest the bed
                var close = swim.Audit();
                if (close.Fish > 0)
                {
                    var fish = close.Nearest;
                    var from = fish - Player.Camera.transform.position;
                    from.y = 0f;
                    var side = Vector3.Cross(Vector3.up, from.normalized);
                    var eye = fish + Vector3.up * (2.4f - fish.y * 0.3f) + side * 0.9f;
                    var cam = Player.Camera;
                    for (int i = 0; i < 3; i++)
                    {
                        cam.transform.position = eye;
                        cam.transform.LookAt(fish);
                        yield return null;
                    }
                    cam.transform.position = eye;
                    cam.transform.LookAt(fish);
                    yield return new WaitForEndOfFrame();
                    var closeShot = ScreenCapture.CaptureScreenshotAsTexture();
                    SaveFull(closeShot, $"lakefish_{spot.Name}_close");
                    Destroy(closeShot);
                    Debug.Log($"SMOKE lakefish {spot.Name} close: fish at {fish} over {lake.DepthAt(fish.x, fish.z):0.00} m of water, its lowest point {close.NearestGap * 100f:0.0} cm over the bed (negative: in it)");
                }
                if (spot.Boat)
                {
                    Player.Riding = null;
                    Boat.ResetToMooring();
                }
            }
            Player.Place(new Vector3(0f, WorldView.PierDeck, -2f), 180f);
            QualitySettings.vSyncCount = keepVsync;
            Application.targetFrameRate = keepRate;
            GameRoot.HideHud = false;
        }
    }
}

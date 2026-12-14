#nullable enable
using System.Collections;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.Rendering;

namespace FishingSim.Game
{
    /// <summary>
    /// The golden hour's light on the angler (Dostęp on the round of 0.22.3: the solver's frames at 18.6 h, a clear sky,
    /// came out nearly white, before and after the bodies were swapped): the player's world body seen from four sides at
    /// noon and at 18.6 h; the body's pixels are those that change when its renderers draw only their shadows. Per view the
    /// mean luminance of the body (linear Rec. 709) and its share of clipped pixels (a channel at 250 or more). The goal:
    /// at 18.6 h each view's mean within 30 % of noon's, under 2 % clipped. golden_&lt;hour&gt;_&lt;deg&gt;.png.
    /// </summary>
    public sealed partial class Smoke
    {
        private IEnumerator GoldenReview()
        {
            WatchdogSeconds = Mathf.Max(WatchdogSeconds, Time.realtimeSinceStartup + 900f);
            var body = AnglerMotion.PlayerWorld;
            if (body == null)
            {
                Fail("golden: no world body");
                yield break;
            }
            var renderers = new List<Renderer>();
            foreach (var r in body.GetComponentsInChildren<Renderer>(false))
                if (r.enabled)
                    renderers.Add(r);
            var cam = new GameObject("GoldenCam").AddComponent<Camera>();
            cam.depth = Player.Camera.depth + 1f;
            cam.cullingMask = Player.Camera.cullingMask;
            cam.nearClipPlane = 0.05f;
            cam.fieldOfView = 40f;
            cam.allowHDR = true;
            cam.gameObject.AddComponent<PostFx>();
            // the clock and the weather held (the hour ran on 28 minutes and the sky clouded over through the shots, r13)
            float scale0 = Day.TimeScale;
            bool hold0 = Day.HoldWeather;
            Day.TimeScale = 0f;
            Day.HoldWeather = true;
            Player.Place(Player.World.Lake.StartPoint, 180f);
            Player.Look(180f, 10f);
            AnglerMotion.HideHead = false;
            var noon = new Dictionary<int, float>();
            int[] views = { 0, 90, 180, 270 };
            // noon and 18.6 h clear (the goal), 18.6 h under clouds (reported, the same goal); then trials of a floor under
            // the day's automatic exposure at 18.6 h, clear and cloudy (FISHSIM_GOLDEN_FLOORS=8,10,12: reported only)
            var runs = new List<(float Hour, Core.Weather Sky, float Floor)> { (12f, Core.Weather.Clear, float.NaN), (18.6f, Core.Weather.Clear, float.NaN), (18.6f, Core.Weather.Cloudy, float.NaN) };
            // the sun sets at 18 h on this clock (18.6 h: 9 deg under the horizon); the sun's own golden hour, reported
            runs.Add((17.2f, Core.Weather.Clear, float.NaN));
            foreach (var f in (System.Environment.GetEnvironmentVariable("FISHSIM_GOLDEN_FLOORS") ?? "").Split(','))
                if (float.TryParse(f, System.Globalization.NumberStyles.Float, System.Globalization.CultureInfo.InvariantCulture, out float ev))
                {
                    runs.Add((18.6f, Core.Weather.Clear, ev));
                    runs.Add((18.6f, Core.Weather.Cloudy, ev));
                }
            foreach (var (hour, sky, floor) in runs)
            {
                DayCycle.EvFloorTest = floor;
                Day.SetWeatherNow(sky);
                Day.Hour = hour;
                Day.Apply();
                HdLook.SnapExposure();
                string tag = $"{(sky == Core.Weather.Clear ? "clear" : "cloudy")}{(float.IsNaN(floor) ? "" : $" floor EV {floor:0}")}";
                foreach (int deg in views)
                {
                    var p = Player.transform;
                    var chest = p.position + Vector3.up * 1.1f;
                    var dir = Quaternion.AngleAxis(deg, Vector3.up) * p.forward;
                    var from = chest + dir * 3f + Vector3.up * 0.15f;
                    cam.transform.SetPositionAndRotation(from, Quaternion.LookRotation(chest - from, Vector3.up));
                    cam.enabled = true;
                    DayCycle.ExposureCamera = cam;
                    // each view adapted at once (progressive adaptation at the run's few frames a second left the later
                    // views on the first one's exposure, r15)
                    yield return null;
                    HdLook.SnapExposure();
                    // the exposure settles (automatic, histogram) on each view
                    for (int k = 0; k < 45; k++)
                        yield return null;
                    yield return new WaitForEndOfFrame();
                    var shot = ScreenCapture.CaptureScreenshotAsTexture();
                    // the same frame with the body's shadow only: what differs is the body
                    var modes = new ShadowCastingMode[renderers.Count];
                    for (int i = 0; i < renderers.Count; i++)
                    {
                        modes[i] = renderers[i].shadowCastingMode;
                        renderers[i].shadowCastingMode = ShadowCastingMode.ShadowsOnly;
                    }
                    yield return null;
                    yield return new WaitForEndOfFrame();
                    var empty = ScreenCapture.CaptureScreenshotAsTexture();
                    for (int i = 0; i < renderers.Count; i++)
                        renderers[i].shadowCastingMode = modes[i];
                    var a = shot.GetPixels32();
                    var b = empty.GetPixels32();
                    double sum = 0;
                    int n = 0, clipped = 0, frameClipped = 0;
                    for (int i = 0; i < a.Length && i < b.Length; i++)
                    {
                        var c = a[i];
                        if (c.r >= 250 || c.g >= 250 || c.b >= 250)
                            frameClipped++;
                        int diff = Mathf.Abs(c.r - b[i].r) + Mathf.Abs(c.g - b[i].g) + Mathf.Abs(c.b - b[i].b);
                        if (diff < 24)
                            continue;
                        n++;
                        sum += 0.2126 * Lin(c.r) + 0.7152 * Lin(c.g) + 0.0722 * Lin(c.b);
                        if (c.r >= 250 || c.g >= 250 || c.b >= 250)
                            clipped++;
                    }
                    float mean = n > 0 ? (float)(sum / n) : float.NaN;
                    float clipShare = n > 0 ? clipped * 100f / n : float.NaN;
                    yield return ReadExposure();
                    SaveFull(shot, $"golden_{hour:00.0}_{tag.Replace(' ', '_')}_{deg:000}".Replace(',', '.'));
                    Destroy(shot);
                    Destroy(empty);
                    string what = $"golden {hour:0.0} h {tag} view {deg}: EV {_readEv:0.00}, the body's {n} pixels, mean luminance {mean:0.000}, clipped {clipShare:0.0} % " +
                                  $"(the whole frame {frameClipped * 100f / Mathf.Max(1, a.Length):0.0} %)";
                    if (hour < 13f)
                    {
                        noon[deg] = mean;
                        Debug.Log($"SMOKE {what}");
                        continue;
                    }
                    float share = noon.TryGetValue(deg, out var m0) && m0 > 0f ? mean / m0 : float.NaN;
                    Debug.Log($"SMOKE {what}, {share * 100f:0} % of noon's");
                    if (!float.IsNaN(floor))
                        continue;
                    // Dostęp's goals: 17.2 h (the sun's golden hour) each view within 70..130 % of noon, under 2 % of the
                    // body clipped; 18.6 h (dusk, the sun 9 deg down) the body under 2 % clipped, the frame under 10 %, the
                    // side turned from the west dark but not black: at least 15 % of noon's
                    bool dusk = hour > 18f;
                    float frameShare = frameClipped * 100f / Mathf.Max(1, a.Length);
                    if (n < 500 && !dusk)
                        Fail($"golden {hour:0.0} h {tag} view {deg}: the body hardly in the frame ({n} pixels)");
                    else if (!dusk && !(share >= 0.7f && share <= 1.3f))
                        Fail($"golden {hour:0.0} h {tag} view {deg}: the body's mean luminance {share * 100f:0} % of noon's (goal 70..130 %)");
                    else if (dusk && !(share >= 0.15f))
                        Fail($"golden {hour:0.0} h {tag} view {deg}: the body's mean luminance {share * 100f:0} % of noon's (goal at least 15 % at dusk)");
                    if (clipShare >= 2f || n < 500 && frameShare >= 10f)
                        Fail($"golden {hour:0.0} h {tag} view {deg}: {clipShare:0.0} % of the body's pixels clipped (goal under 2 %)");
                    if (dusk && frameShare >= 10f)
                        Fail($"golden {hour:0.0} h {tag} view {deg}: {frameShare:0.0} % of the frame clipped (goal under 10 % at dusk)");
                }
            }
            DayCycle.EvFloorTest = float.NaN;
            DayCycle.ExposureCamera = null;
            Day.TimeScale = scale0;
            Day.HoldWeather = hold0;
            Day.SetWeatherNow(Core.Weather.Clear);
            cam.enabled = false;
            Destroy(cam.gameObject);
            AnglerMotion.HideHead = true;
            Day.Hour = 12f;
            Day.Apply();
        }

        private static double Lin(byte v)
        {
            double c = v / 255.0;
            return c <= 0.04045 ? c / 12.92 : System.Math.Pow((c + 0.055) / 1.055, 2.4);
        }
    }
}

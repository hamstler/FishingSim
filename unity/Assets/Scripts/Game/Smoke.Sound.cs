using System.Collections;
using System.Text;
using UnityEngine;

namespace FishingSim.Game
{
    /// <summary>
    /// FISHSIM_SMOKE_ONLY=sound: the recorded sounds in their scenes. Dawn by the water, a windy afternoon, night, a
    /// storm (a flash and its thunder), a cast with a fight (the crank, the drag, the fish's splashes, the net), steps
    /// on each ground and rowing. Each scene logs the playing loops with their levels and what the listener hears (RMS
    /// and peak of the mix), and checks that the layers it should have are up: SMOKE sound ... lines, then SMOKE OK
    /// (sound) or SMOKE FAIL (sound).
    /// </summary>
    public sealed partial class Smoke
    {
        private readonly float[] _out = new float[2048];
        /// <summary>A part of FISHSIM_SMOKE_ONLY failed (the run ends with SMOKE FAIL and exit 1).</summary>
        private bool _partFailed;

        private IEnumerator SoundCheck()
        {
            WatchdogSeconds = 900f;
            var sound = Player.Camera.GetComponentInChildren<Sound>();
            bool ok = sound != null && sound.Recorded;
            Sound.LogEvents = true;     // every one-shot and every loop starting or stopping: SOUND ... lines
            Debug.Log($"SMOKE sound: {(sound == null ? "no Sound component" : $"{sound.LayerCount} recorded loops")}, output {AudioSettings.outputSampleRate} Hz, {AudioSettings.driverCapabilities}");
            if (sound == null)
            {
                Debug.Log("SMOKE FAIL (sound)");
                _partFailed = true;
                yield break;
            }
            if (GameObject.Find("People") is { } people)
                people.SetActive(false);
            var lake = Player.World.Lake;
            // on the pier where the map has one, else at the map's start by the water
            var stand = Lake.PierBuilt ? new Vector3(0f, WorldView.PierDeck, 2f) : lake.StartPoint;
            Player.Place(stand, 180f);

            IEnumerator Scene(string name, float hour, Core.Weather weather, float seconds, params (string Layer, float Min)[] expect)
            {
                Day.Hour = hour;
                Day.SetWeatherNow(weather);
                yield return Listen(sound, name, seconds, weather);
                foreach (var (layer, min) in expect)
                    if (sound.LevelOf(layer) < min)
                    {
                        Debug.Log($"SMOKE sound {name}: {layer} only {sound.LevelOf(layer):0.00} (expected {min:0.00})");
                        ok = false;
                    }
            }

            yield return Scene("dawn", 5.7f, Core.Weather.Clear, 8f, ("amb_birds_dawn", 0.3f), ("amb_pier", Lake.PierBuilt ? 0.3f : 0f), ("amb_shore", 0.05f));
            yield return Scene("noon_cloudy", 13f, Core.Weather.Cloudy, 8f, ("amb_birds_day", 0.2f), ("amb_wind_trees", 0.05f), ("amb_wind_reeds", 0.05f));
            yield return Scene("night", 23.5f, Core.Weather.Clear, 9f, ("amb_crickets", 0.3f), ("amb_frogs", 0.2f));
            int thunderBefore = Count(sound, "sfx_thunder_");
            sound.SmokeLightning();
            yield return Scene("storm", 15f, Core.Weather.Rain, 11f, ("amb_rain", 0.6f), ("amb_rain_leaves", 0.1f));
            if (Count(sound, "sfx_thunder_") <= thunderBefore)
            {
                Debug.Log("SMOKE sound storm: no thunder after the flash");
                ok = false;
            }

            // a cast and a fight: the crank, the drag's ticks or scream, the fish's splashes, the net
            Day.SetWeatherNow(Core.Weather.Clear);
            Day.Hour = 12f;
            Player.Place(lake.StartPoint, 180f);
            yield return null;
            float crank = 0f, drag = 0f, ticks = 0f, clicks = 0f;
            float Crank() => Mathf.Max(sound.LevelOf("loop_reel_crank"), Mathf.Max(sound.LevelOf("loop_reel_crank_slow"), sound.LevelOf("loop_reel_crank_fast")));
            float Drag() => Mathf.Max(sound.LevelOf("loop_reel_drag"), Mathf.Max(sound.LevelOf("loop_reel_drag_slow"), Mathf.Max(sound.LevelOf("loop_reel_drag_mid"), sound.LevelOf("loop_reel_drag_fast"))));
            int Landings() => Count(sound, "sfx_plop") + Count(sound, "sfx_bobber_hit") + Count(sound, "sfx_float_plop_") + Count(sound, "sfx_lure_splash") + Count(sound, "sfx_feeder_splash");
            float keepDrag = Rod.DragSetting;
            if (Rod.SmokeTackleReady)
            {
                // a real cast: the swish and the throw, the line whistling off the spool, the landing's plop
                int throws = Count(sound, "sfx_cast_throw"), plops = Landings();
                float lineOut = 0f, flight = 0f;
                Rod.SmokeThrow(0.6f);
                while (Rod.State == RodState.Flying && flight < 8f)
                {
                    lineOut = Mathf.Max(lineOut, Mathf.Max(sound.LevelOf("loop_line_out"), sound.LevelOf("loop_line_spool")));
                    flight += Time.unscaledDeltaTime;
                    yield return null;
                }
                yield return new WaitForSeconds(0.6f);
                bool landed = Rod.State == RodState.Waiting;
                int thrown = Count(sound, "sfx_cast_throw") - throws;
                int plopped = Landings() - plops;
                Debug.Log($"SMOKE sound cast: {Rod.State} after {flight:0.0} s in the air, throw {thrown}, line out peak {lineOut:0.00}, landing plops {plopped}");
                if (thrown == 0 || lineOut < 0.2f || (landed && plopped == 0))
                {
                    Debug.Log("SMOKE sound cast: the throw, the line or the landing was silent");
                    ok = false;
                }
                Rod.Reset();
                yield return null;
                // a loose drag, so the fish takes line: the ratchet ticks on a slow run and screams on a fast one
                Rod.DragSetting = 0.06f;
                Rod.SmokeCast(Player.transform.position + Player.transform.forward * 14f);
                yield return null;
                // a known fish (a random bite could be a fish too big to bring in within the minute)
                Rod.SmokeHook("Szczupak", 2.5f);
                if (Rod.State == RodState.Fight)
                {
                    Rod.SmokeReel = true;
                    float t = 0f;
                    float next = 0f;
                    while (Rod.State == RodState.Fight && t < 90f)
                    {
                        // the drag slips for the first 20 s, then holds again so the fish comes to the bank
                        if (t > 20f)
                            Rod.DragSetting = keepDrag;
                        crank = Mathf.Max(crank, Crank());
                        drag = Mathf.Max(drag, Drag());
                        ticks = Mathf.Max(ticks, sound.TickLevel);
                        clicks = Mathf.Max(clicks, Rod.DragClicks);
                        if (t >= next)
                        {
                            next += 4f;
                            Debug.Log($"SMOKE sound fight {t:0} s: drag clicks {Rod.DragClicks:0}/s, slipping {Rod.Fight?.Slipping}, crank turns {Rod.CrankTurns:0.00}/s, {sound.Report()}");
                        }
                        t += Time.unscaledDeltaTime;
                        yield return null;
                    }
                    Rod.SmokeReel = false;
                    Debug.Log($"SMOKE sound fight ended {Rod.State} after {t:0.0} s: crank peak {crank:0.00}, drag up to {clicks:0} clicks/s: ticks peak {ticks:0.00}, scream peak {drag:0.00}");
                    if (clicks > 5f && ticks < 0.3f && drag < 0.3f)
                    {
                        Debug.Log("SMOKE sound fight: the drag gave line but neither its ticks nor its scream played");
                        ok = false;
                    }
                    if (crank < 0.5f)
                    {
                        Debug.Log("SMOKE sound fight: the crank loop never played");
                        ok = false;
                    }
                }
                else
                    Debug.Log($"SMOKE sound: no fish on ({Rod.State})");
                Rod.Reset();
            }
            else
                Debug.Log("SMOKE sound: no tackle for the cast");
            Rod.DragSetting = keepDrag;
            yield return ReelSet(sound, () => ok = false);

            // steps on each ground (by the event the walk raises), then rowing
            for (int i = 0; i < 4; i++)
            {
                sound.Step(true);
                yield return new WaitForSeconds(0.4f);
            }
            var meadow = lake.StartPoint + new Vector3(0f, 0f, 25f);
            Player.Place(meadow, 0f);
            for (int i = 0; i < 4; i++)
            {
                sound.Step(false);
                yield return new WaitForSeconds(0.4f);
            }
            Player.Place(stand, 180f);
            yield return null;
            Rod.ShowRod(false);
            Boat.Board();
            Player.Riding = Boat;
            Boat.SmokeRow = 1f;
            yield return Listen(sound, "rowing", 6f);
            Boat.SmokeRow = 0f;
            Player.Riding = null;
            Boat.ResetToMooring();
            Rod.ShowRod(true);
            Player.Place(stand, 180f);

            var played = new StringBuilder();
            foreach (var kv in sound.Played)
                played.Append(kv.Key).Append(' ').Append(kv.Value).Append(", ");
            Debug.Log($"SMOKE sound one-shots: {played}");
            foreach (var need in new[] { "sfx_step_wood_", "sfx_step_", "sfx_oar_", "sfx_fish_",
                         "sfx_bail_open", "sfx_bail_close", "sfx_drag_knob_", "sfx_rod_swish_", "sfx_float_plop_", "sfx_lure_splash", "sfx_feeder_splash", "sfx_line_creak" })
                if (Count(sound, need) == 0)
                {
                    Debug.Log($"SMOKE sound: nothing played of {need}*");
                    ok = false;
                }
            Debug.Log(ok ? "SMOKE OK (sound)" : "SMOKE FAIL (sound)");
            _partFailed |= !ok;
        }

        /// <summary>
        /// The reel's recordings one by one, at the pier by day: the crank swept from a crawl to a sprint (the slow and
        /// the fast loop handing over), the drag swept from single ticks to a scream (ticks, slow, medium, fast), the
        /// drag knob turned, the bail opened and closed, each end tackle landing, the line's creak; with the output's
        /// loudness for each against the quiet scene round it (SMOKE sound level ... lines).
        /// </summary>
        private IEnumerator ReelSet(Sound sound, System.Action fail)
        {
            Day.SetWeatherNow(Core.Weather.Clear);
            Day.Hour = 12f;
            Rod.Reset();
            yield return null;
            var at = Player.transform.position + Player.transform.forward * 12f;
            at.y = 0f;
            yield return Listen(sound, "level quiet", 3f, Core.Weather.Clear);
            // the crank: 0.25 .. 3.5 turns a second over 8 s
            float slowPeak = 0f, fastPeak = 0f;
            for (float t = 0f; t < 8f; t += Time.unscaledDeltaTime)
            {
                sound.SmokeCrankTurns = Mathf.Lerp(0.25f, 3.5f, t / 8f);
                slowPeak = Mathf.Max(slowPeak, sound.LevelOf("loop_reel_crank_slow"));
                fastPeak = Mathf.Max(fastPeak, sound.LevelOf("loop_reel_crank_fast"));
                yield return null;
            }
            Debug.Log($"SMOKE sound crank sweep 0.25-3.5 turns/s: slow loop peak {slowPeak:0.00}, fast loop peak {fastPeak:0.00}");
            sound.SmokeCrankTurns = 0.7f;
            yield return Listen(sound, "level crank slow 0.7 turns/s", 3f, Core.Weather.Clear);
            sound.SmokeCrankTurns = 2.6f;
            yield return Listen(sound, "level crank fast 2.6 turns/s", 3f, Core.Weather.Clear);
            sound.SmokeCrankTurns = null;
            yield return new WaitForSeconds(0.5f);
            if (slowPeak < 0.5f || fastPeak < 0.5f)
            {
                Debug.Log("SMOKE sound crank sweep: a crank loop never came up");
                fail();
            }
            // the drag: 15 .. 320 clicks a second over 10 s
            float ticks = 0f, dSlow = 0f, dMid = 0f, dFast = 0f;
            for (float t = 0f; t < 10f; t += Time.unscaledDeltaTime)
            {
                sound.SmokeDragRate = Mathf.Lerp(15f, 320f, t / 10f);
                ticks = Mathf.Max(ticks, sound.TickLevel);
                dSlow = Mathf.Max(dSlow, sound.LevelOf("loop_reel_drag_slow"));
                dMid = Mathf.Max(dMid, sound.LevelOf("loop_reel_drag_mid"));
                dFast = Mathf.Max(dFast, sound.LevelOf("loop_reel_drag_fast"));
                yield return null;
            }
            Debug.Log($"SMOKE sound drag sweep 15-320 clicks/s: ticks peak {ticks:0.00}, slow {dSlow:0.00}, mid {dMid:0.00}, fast {dFast:0.00}");
            foreach (var (name, rate) in new[] { ("ticks", 20f), ("slow", 45f), ("mid", 118f), ("fast", 230f) })
            {
                sound.SmokeDragRate = rate;
                yield return Listen(sound, $"level drag {name} {rate:0} clicks/s", 3f, Core.Weather.Clear);
            }
            sound.SmokeDragRate = null;
            yield return new WaitForSeconds(0.5f);
            if (ticks < 0.3f || dSlow < 0.3f || dMid < 0.3f || dFast < 0.3f)
            {
                Debug.Log("SMOKE sound drag sweep: a stage of the drag never came up");
                fail();
            }
            // the drag knob: six detents tighter, six looser
            float keep = Rod.DragSetting;
            for (int i = 0; i < 12; i++)
            {
                Rod.DragSetting = Mathf.Clamp01(keep + (i < 6 ? (i + 1) : (11 - i)) * 0.05f);
                yield return new WaitForSeconds(0.15f);
            }
            Rod.DragSetting = keep;
            yield return new WaitForSeconds(0.2f);
            // each end tackle landing 12 m out, and the line's creak
            sound.SmokeLanding(true, Core.Methods.FishingMethod.Bottom, at);
            yield return new WaitForSeconds(1f);
            sound.SmokeLanding(false, Core.Methods.FishingMethod.Float, at);
            yield return new WaitForSeconds(1f);
            sound.SmokeLanding(false, Core.Methods.FishingMethod.Spinning, at);
            yield return new WaitForSeconds(1f);
            if (Count(sound, "sfx_line_creak") == 0)
            {
                Debug.Log("SMOKE sound: no creak in the fight (the load stayed under 70 % of the limit): played directly");
                sound.SmokeCreak();
            }
            yield return new WaitForSeconds(0.5f);
            // the bail by hand (F between casts): open, then shut
            int opened = Count(sound, "sfx_bail_open"), closed = Count(sound, "sfx_bail_close");
            Debug.Log($"SMOKE sound bail in the casts: opened {opened}, closed {closed}");
            Rod.SmokeReelPose(0f, true);
            yield return new WaitForSeconds(0.8f);
            Rod.SmokeReelPose(0f, false);
            yield return new WaitForSeconds(0.8f);
            Debug.Log($"SMOKE sound bail by hand: opened {Count(sound, "sfx_bail_open") - opened}, closed {Count(sound, "sfx_bail_close") - closed}");
            var peaks = new StringBuilder();
            foreach (var kv in sound.LoopPeak)
                peaks.Append(kv.Key).Append(' ').Append(kv.Value.ToString("0.00")).Append(", ");
            Debug.Log($"SMOKE sound loop peaks: {peaks}");
            foreach (var loop in new[] { "loop_reel_crank_slow", "loop_reel_crank_fast", "loop_reel_drag_slow", "loop_reel_drag_mid", "loop_reel_drag_fast", "loop_line_spool" })
                if (!sound.LoopPeak.ContainsKey(loop))
                {
                    Debug.Log($"SMOKE sound: the loop {loop} never played");
                    fail();
                }
        }

        private static int Count(Sound sound, string prefix)
        {
            int n = 0;
            foreach (var kv in sound.Played)
                if (kv.Key.StartsWith(prefix))
                    n += kv.Value;
            return n;
        }

        /// <summary>Listens for a while: the loudness of what the listener hears (RMS and peak of channel 0) and the loops.</summary>
        private IEnumerator Listen(Sound sound, string name, float seconds, Core.Weather? weather = null)
        {
            float t = 0f, sum = 0f, peak = 0f;
            int n = 0;
            while (t < seconds)
            {
                if (t > seconds * 0.5f)
                {
                    AudioListener.GetOutputData(_out, 0);
                    foreach (float x in _out)
                    {
                        sum += x * x;
                        peak = Mathf.Max(peak, Mathf.Abs(x));
                    }
                    n += _out.Length;
                }
                // the day's own weather changes (a jump of the clock rolls a new one): hold the scene's
                if (weather is { } w && Day.Weather != w)
                    Day.SetWeatherNow(w);
                t += Time.unscaledDeltaTime;
                yield return null;
            }
            float rms = n > 0 ? Mathf.Sqrt(sum / n) : 0f;
            Debug.Log($"SMOKE sound {name}: {Day.Hour:0.0} h, {Day.Weather}, wind {Day.Wind:0.00}, rain {Day.Rain:0.00}: out rms {20f * Mathf.Log10(rms + 1e-9f):0.0} dB, peak {20f * Mathf.Log10(peak + 1e-9f):0.0} dB; {sound.Report()}");
            if (peak >= 0.999f)
                Debug.Log($"SMOKE sound {name}: the mix clips (peak at full scale)");
        }
    }
}

using System;
using System.Collections;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Text;
using UnityEngine;

namespace FishingSim.Game.Marketing
{
    /// <summary>
    /// The Marketing Video Factory's recorder inside the game (FISHSIM_MARKETING=shotlist.json, set by
    /// tools/marketing/factory.py). It plays a video's shots one after another on the real game: the map, the hour and
    /// the weather of each shot, the angler fishing through the game's own code (the smoke test's entry points: a real
    /// cast, a real bite, the fight model with the reel and the rod's bend, the landed fish), and a camera style
    /// (landscape, first person, macro, orbit, underwater, tracking, dolly, timelapse, low over the water). Each take
    /// is rendered at the video's size on Time.captureFramerate (every frame, any cost) and written with its audio and
    /// a per-frame log (camera path, clearance, focus, game state) that the factory's QA reads. Nothing is saved to the
    /// player's profile (FISHSIM_NO_SAVE) and the game quits when the list is done.
    /// </summary>
    [DefaultExecutionOrder(2000)]
    public sealed class VideoDirector : MonoBehaviour
    {
        public static string? ListPath => Environment.GetEnvironmentVariable("FISHSIM_MARKETING");
        public static bool Enabled => !string.IsNullOrEmpty(ListPath);

        public Func<bool> Ready { get; set; } = () => false;
        public Action EnterPlay { get; set; } = () => { };
        public Action<int> LoadMap { get; set; } = _ => { };
        public Func<int> CurrentMap { get; set; } = () => -1;
        public Fishing Rod { get; set; } = null!;
        public Player Player { get; set; } = null!;
        public DayCycle Day { get; set; } = null!;
        public Boat Boat { get; set; } = null!;

        private MarketingShotList _list = new();
        private ShotCamera? _cam;
        private float _watchdog = 3600f;
        private static readonly CultureInfo Inv = CultureInfo.InvariantCulture;

        private void Update()
        {
            if (Time.realtimeSinceStartup > _watchdog)
            {
                Debug.LogError("MARKETING FAIL: still running after the watchdog's time");
                Application.Quit(2);
            }
        }

        private IEnumerator Start()
        {
            try
            {
                _list = JsonUtility.FromJson<MarketingShotList>(File.ReadAllText(ListPath!));
            }
            catch (Exception e)
            {
                Debug.LogError($"MARKETING FAIL: cannot read {ListPath}: {e.Message}");
                Application.Quit(1);
                yield break;
            }
            float total = 0f;
            foreach (var s in _list.shots)
                total += s.seconds * Mathf.Max(1f, s.slowmo) + s.preroll;
            // rendering is slower than real time at the photorealistic preset: a generous limit
            _watchdog = 900f + total * 60f;
            Debug.Log($"MARKETING list {_list.video}: {_list.shots.Length} shots, {_list.width}x{_list.height} @ {_list.fps}, quality {_list.quality}");
            float started = Time.realtimeSinceStartup;
            while (!Ready())
            {
                if (Time.realtimeSinceStartup - started > 300f)
                {
                    Debug.LogError("MARKETING FAIL: the map did not load in 300 s");
                    Application.Quit(1);
                    yield break;
                }
                yield return null;
            }
            EnterPlay();
            GameRoot.HideHud = true;
            Day.HoldWeather = true;
            Settings.RenderScale = 0;   // 100 %: the takes render at the video's own size
            bool ok = true;
            foreach (var shot in _list.shots)
            {
                Debug.Log($"MARKETING shot {shot.id}: {shot.type} / {shot.action} on {shot.map} at {shot.hour:0.0} h ({shot.weather}), {shot.seconds:0.0} s");
                string? error = null;
                // a take whose encoder died (ffmpeg crashed under the game's memory load) is simply taken again
                for (int attempt = 0; attempt < 3; attempt++)
                {
                    error = null;
                    yield return Shot(shot, e => error = e);
                    if (error == null || !error.Contains("ffmpeg") && !error.Contains("232"))
                        break;
                    Debug.LogWarning($"MARKETING shot {shot.id} retry {attempt + 1}: {error}");
                    System.GC.Collect();
                    yield return Resources.UnloadUnusedAssets();
                }
                if (error != null)
                {
                    Debug.LogError($"MARKETING shot {shot.id} FAIL: {error}");
                    ok = false;
                }
                else
                    Debug.Log($"MARKETING shot {shot.id} OK");
            }
            _cam?.Destroy();
            Debug.Log(ok ? $"MARKETING OK {_list.video}" : $"MARKETING FAIL {_list.video}");
            Application.Quit(ok ? 0 : 1);
        }

        // ------------------------------------------------------------------ one take

        private IEnumerator Shot(MarketingShot s, Action<string> fail)
        {
            // the map
            int map = Array.FindIndex(Lake.LocationPaths, p => Path.GetFileNameWithoutExtension(p) == s.map);
            if (map < 0)
            {
                fail($"unknown map {s.map}");
                yield break;
            }
            if (map != CurrentMap())
            {
                LoadMap(map);
                yield return null;
                yield return null;
                float t0 = Time.realtimeSinceStartup;
                while (!Ready())
                {
                    if (Time.realtimeSinceStartup - t0 > 300f)
                    {
                        fail("map load timed out");
                        yield break;
                    }
                    yield return null;
                }
                EnterPlay();
                GameRoot.HideHud = true;
            }
            var lake = Player.World.Lake;
            _cam ??= new ShotCamera(Player.Camera, lake);

            // quality (before/after pairs record a shot at another preset)
            Settings.Quality = s.quality >= 0 ? s.quality : _list.quality;
            Settings.View = _list.view;
            Settings.Apply(Player.Camera);

            // the hour and the weather, at once
            Day.TimeScale = 1f;
            DayCycle.StepsPerHour = 30f;
            Day.SetWeatherNow(Enum.TryParse<Core.Weather>(s.weather, true, out var w) ? w : Core.Weather.Clear);
            Day.Hour = s.hour;
            Day.Apply();

            // the angler's stand
            Rod.Reset();
            Boat.SmokeRow = 0f;
            Player.Riding = null;
            var start = lake.StartPoint;
            Vector3 stand = start;
            float facing = 180f;
            if (s.stand == "pier" && Lake.PierBuilt)
            {
                stand = new Vector3(0f, WorldView.PierDeck, -2.8f);
                facing = 186f;
            }
            Player.Place(stand, facing);
            Player.Look(facing, 6f);
            if (s.stand == "boat" || s.action == "row")
            {
                Boat.ResetToMooring();
                Boat.Board();
                Player.Riding = Boat;
            }
            var keepLine = Rod.Profile.Line;
            float keepReel = Fishing.ReelSpeedSetting;
            if (s.reelSpeed >= 0f)
                Fishing.ReelSpeedSetting = Mathf.Clamp01(s.reelSpeed);
            if (s.line.Length > 0 && Tackle.Line(s.line) != null)
                Rod.Profile.Line = s.line;
            Rod.ApplyTackle();
            Rod.ShowRod(!s.hideAngler);
            for (int i = 0; i < 8; i++)
                yield return null;

            // the action's start (before the take: the float settled, the fight under way)
            var spot = WaterAhead(lake, Player.transform.position, Player.transform.forward, s.castDistance);
            var action = new ActionState();
            yield return BeginAction(s, spot, action);

            // let the picture settle (exposure, TAA history, clouds) on the take's own camera
            var recorder = new FrameRecorder(_list.width, _list.height, _list.fps, Path.Combine(_list.output, s.id), _list.ffmpeg, _list.jpegQuality, audio: true);
            _cam.Film(true, Player.Camera, recorder.Target);
            Time.captureFramerate = _list.fps;
            Time.timeScale = 1f / Mathf.Max(1f, s.slowmo);
            HdLook.SnapExposure(20);
            var rig = new CameraRig(s, this, lake, spot);
            float settle = Mathf.Max(0.6f, s.preroll);
            int settleFrames = Mathf.RoundToInt(settle * _list.fps);
            for (int i = 0; i < settleFrames; i++)
            {
                TickAction(s, action, -1f + (float)i / settleFrames, 1f / _list.fps);
                rig.Pose(0f, 1f / _list.fps, warm: true);
                yield return null;
            }

            // the take
            if (s.timelapse > 0f)
                DayCycle.StepsPerHour = 900f;
            int frames = Mathf.RoundToInt(s.seconds * _list.fps);
            recorder.StartAudio();
            var log = new StringBuilder("frame,t,x,y,z,yaw,pitch,fov,clearance,focus,state,tension,line_out,spool,hour\n");
            float minClear = float.PositiveInfinity;
            for (int f = 0; f < frames; f++)
            {
                float t = (float)f / Mathf.Max(1, frames - 1);
                float dt = 1f / _list.fps;
                if (s.timelapse > 0f)
                {
                    Day.Hour = Mathf.Repeat(s.hour + s.timelapse * f / _list.fps, 24f);
                    Day.Apply();
                }
                TickAction(s, action, t, dt);
                rig.Pose(t, dt, warm: false);
                yield return new WaitForEndOfFrame();
                recorder.Capture();
                var tr = _cam.Camera.transform;
                var e = tr.eulerAngles;
                minClear = Mathf.Min(minClear, _cam.Clearance);
                log.Append(string.Format(Inv, "{0},{1:0.0000},{2:0.0000},{3:0.0000},{4:0.0000},{5:0.00},{6:0.00},{7:0.00},{8:0.000},{9:0.000},{10},{11:0.000},{12:0.00},{13:0.000},{14:0.000}\n",
                    f, f / (float)_list.fps, tr.position.x, tr.position.y, tr.position.z, e.y, e.x, _cam.Camera.fieldOfView,
                    float.IsInfinity(_cam.Clearance) ? 99f : _cam.Clearance, _cam.FocusDistance, Rod.State, Rod.Fight?.Tension ?? 0f, Rod.LineOut,
                    Rod.SpoolLeft / Mathf.Max(1f, Rod.SpoolCapacityNow), Day.Hour));
            }
            string? error = recorder.Finish();
            recorder.Dispose();
            Time.captureFramerate = 0;
            Time.timeScale = 1f;
            DayCycle.StepsPerHour = 30f;
            Day.TimeScale = 1f;
            _cam.Film(false, Player.Camera, null);
            _cam.Focus(false, 0f, 0f, 0f);
            EndAction(s, action);
            Rod.Profile.Line = keepLine;
            Fishing.ReelSpeedSetting = keepReel;
            Rod.ApplyTackle();
            Rod.ShowRod(true);
            Player.Riding = null;
            Boat.SmokeRow = 0f;

            string dir = Path.Combine(_list.output, s.id);
            File.WriteAllText(Path.Combine(dir, "camera.csv"), log.ToString());
            var meta = new TakeMeta
            {
                id = s.id, type = s.type, kind = s.kind, action = s.action, map = s.map, mapName = lake.Location.DisplayName,
                frames = recorder.Frames, fps = _list.fps, width = _list.width, height = _list.height,
                quality = Settings.QualityNames[Settings.Quality], hour = s.hour, weather = s.weather, slowmo = s.slowmo, timelapse = s.timelapse,
                species = action.Species, weight = action.Weight, events = action.Events.ToArray(), minClearance = float.IsInfinity(minClear) ? 99f : minClear,
                gpu = SystemInfo.graphicsDeviceName, version = Application.version, error = error ?? "",
                video = File.Exists(Path.Combine(dir, "video.mp4")) ? "video.mp4" : "frames/%06d.jpg",
            };
            File.WriteAllText(Path.Combine(dir, "take.json"), JsonUtility.ToJson(meta, true));
            if (error != null)
                fail(error);
        }

        [Serializable]
        private sealed class TakeMeta
        {
            public string id = "", type = "", kind = "", action = "", map = "", mapName = "", quality = "", weather = "", species = "", gpu = "", version = "", error = "", video = "";
            public int frames, fps, width, height;
            public float hour, slowmo, timelapse, weight, minClearance;
            public string[] events = Array.Empty<string>();
        }

        /// <summary>A point on the water ahead of the angler about <paramref name="distance"/> metres out with some depth.</summary>
        private static Vector3 WaterAhead(Lake lake, Vector3 from, Vector3 forward, float distance)
        {
            forward.y = 0f;
            forward = forward.sqrMagnitude > 1e-4f ? forward.normalized : Vector3.back;
            Vector3 best = from + forward * distance;
            float bestDepth = -1f;
            for (int turn = 0; turn < 9; turn++)
            {
                float yaw = (turn % 2 == 0 ? 1 : -1) * (turn + 1) / 2 * 12f;
                var dir = Quaternion.Euler(0f, yaw, 0f) * forward;
                for (float d = distance; d > 4f; d -= 1f)
                {
                    var p = from + dir * d;
                    float depth = lake.DepthAt(p.x, p.z);
                    if (depth > 1.2f)
                        return new Vector3(p.x, 0f, p.z);
                    if (depth > bestDepth)
                    {
                        bestDepth = depth;
                        best = p;
                    }
                }
            }
            return new Vector3(best.x, 0f, best.z);
        }

        // ------------------------------------------------------------------ gameplay through the game's own code

        private sealed class ActionState
        {
            public bool Struck, Landed, Hooked, Cast;
            public string Species = "";
            public float Weight;
            public readonly List<string> Events = new();
            public float Clock;
            public void Note(string what) => Events.Add($"{Clock:0.00}s {what}");
        }

        private IEnumerator BeginAction(MarketingShot s, Vector3 spot, ActionState a)
        {
            Rod.SmokeNoBites = s.action is "idle_float" or "reel_in" or "cast" or "none" or "row" or "lightning";
            switch (s.action)
            {
                case "idle_float":
                case "bite_fight":
                    Rod.SmokeCast(spot);
                    a.Note("end tackle in the water");
                    // the float rights itself and the rig sinks before the take
                    for (int i = 0; i < 90; i++)
                        yield return null;
                    break;
                case "fight":
                case "land":
                    Rod.SmokeCast(spot);
                    yield return null;
                    Rod.SmokeHook(s.species, s.weight);
                    if (Rod.Fight is { } fight)
                        fight.Unbreakable = true;   // a line snapping off-camera would end the take; the fight itself runs as in play
                    a.Hooked = Rod.State == RodState.Fight;
                    a.Species = Rod.Species?.SpeciesName ?? s.species;
                    a.Weight = Rod.Weight;
                    a.Note($"fish on: {a.Species} {a.Weight:0.00} kg (hooked by the director; the fight is the game's model)");
                    break;
                case "reel_in":
                    Rod.SmokeCast(spot);
                    a.Note($"end tackle {s.castDistance:0} m out");
                    for (int i = 0; i < 30; i++)
                        yield return null;
                    break;
            }
        }

        private void TickAction(MarketingShot s, ActionState a, float t, float dt)
        {
            a.Clock += dt * Time.timeScale;
            bool live = t >= 0f;   // t < 0: the settle frames before the take
            switch (s.action)
            {
                case "cast":
                    // a real cast early in the take (the swing, the line off the spool, the landing)
                    if (live && !a.Cast && t >= 0.12f && Rod.State == RodState.Idle)
                    {
                        Rod.SmokeThrow(s.castPower);
                        a.Cast = true;
                        a.Note("cast");
                    }
                    break;
                case "bite_fight":
                    if (!live)
                        break;
                    if (!a.Struck && Rod.State == RodState.Waiting && t >= 0.1f)
                    {
                        Rod.SmokeNoBites = false;
                        Rod.SmokeBiteNow();
                    }
                    if (!a.Struck && Rod.State == RodState.Bite)
                    {
                        Rod.SmokeStrike();
                        a.Struck = true;
                        a.Species = Rod.Species?.SpeciesName ?? "";
                        a.Weight = Rod.Weight;
                        a.Note($"bite and strike: {a.Species} {a.Weight:0.00} kg (the game's bite model)");
                        if (Rod.Fight is { } f)
                            f.Unbreakable = true;
                    }
                    // a bite that never shows by the middle of the take: hook the planned fish
                    if (!a.Struck && t > 0.55f && Rod.State is RodState.Waiting or RodState.Nibble or RodState.Bite)
                    {
                        Rod.SmokeHook(s.species, s.weight);
                        a.Struck = Rod.State == RodState.Fight;
                        a.Species = s.species;
                        a.Weight = s.weight;
                        a.Note("no bite in time: fish hooked by the director");
                        if (Rod.Fight is { } f)
                            f.Unbreakable = true;
                    }
                    Rod.SmokeReel = a.Struck && Rod.State == RodState.Fight;
                    break;
                case "fight":
                    Rod.SmokeReel = Rod.State == RodState.Fight;
                    break;
                case "land":
                    Rod.SmokeReel = Rod.State == RodState.Fight;
                    if (live && !a.Landed && t >= 0.45f && Rod.State == RodState.Fight)
                    {
                        Rod.SmokeLand();
                        Rod.SmokeAirSeconds = 0f;
                        a.Landed = true;
                        a.Note("landed (lifted out by the director)");
                    }
                    break;
                case "reel_in":
                    Rod.SmokeReel = live && t >= 0.08f && Rod.State is RodState.Waiting or RodState.Nibble or RodState.Bite;
                    break;
                case "row":
                    Boat.SmokeRow = live ? 1f : 0.6f;
                    break;
                case "lightning":
                    if (live && !a.Cast && t >= 0.3f)
                    {
                        a.Cast = true;
                        Player.Camera.GetComponentInChildren<Sound>()?.SmokeLightning();
                        a.Note("lightning");
                    }
                    break;
            }
            if (Rod.State == RodState.Landed && !a.Landed && s.action != "land")
            {
                a.Landed = true;
                a.Note("fish landed by the fight's end");
            }
        }

        private void EndAction(MarketingShot s, ActionState a)
        {
            Rod.SmokeReel = false;
            Rod.SmokeNoBites = false;
            if (Rod.State == RodState.Landed)
                Rod.Decide(false);
            Rod.Reset();
        }

        // ------------------------------------------------------------------ the camera styles

        /// <summary>
        /// Where the camera is at each moment of a take. Every style is an eased curve of t (0..1) round a subject that
        /// is read live (the reel turns with the angler's view, the float rides the waves, the fish runs), smoothed with
        /// critically damped springs so a moving subject never jerks the frame.
        /// </summary>
        private sealed class CameraRig
        {
            private readonly MarketingShot _s;
            private readonly VideoDirector _d;
            private readonly Lake _lake;
            private readonly Vector3 _spot;
            private Vector3 _subject, _subjectVel, _pos, _posVel;
            private bool _primed;
            private readonly Vector3 _ahead, _side;

            public CameraRig(MarketingShot s, VideoDirector d, Lake lake, Vector3 spot)
            {
                _s = s;
                _d = d;
                _lake = lake;
                _spot = spot;
                var f = d.Player.transform.forward;
                f.y = 0f;
                _ahead = f.sqrMagnitude > 1e-4f ? f.normalized : Vector3.back;
                _side = Vector3.Cross(Vector3.up, _ahead).normalized;
            }

            private static float Ease(float t) => t * t * (3f - 2f * t);

            private Vector3 Subject()
            {
                var rod = _d.Rod;
                var view = _d.Player.Camera.transform;
                switch (_s.subject)
                {
                    case "reel":
                        return Center(rod.SmokeReelSeat);
                    case "rod":
                    {
                        var seat = rod.SmokeReelSeat.position;
                        var tip = rod.Frame != null ? rod.Frame.TransformPoint(rod.TipRestLocal) : seat + view.forward;
                        return Vector3.Lerp(seat, tip, 0.35f);
                    }
                    case "tip":
                        return rod.Frame != null ? rod.Frame.TransformPoint(rod.TipRestLocal) : view.position + view.forward;
                    case "float":
                        return rod.State is RodState.Idle or RodState.Charging ? _spot : rod.SmokeEndTackleAt;
                    case "fish":
                        return rod.State == RodState.Fight ? rod.FishAt : rod.SmokeEndTackleAt;
                    case "held_fish":
                        return rod.SmokeFishModel is { } m ? Center(m) : view.position + view.forward * 0.6f;
                    case "boat":
                        return _d.Boat.transform.position + Vector3.up * 0.5f;
                    case "angler_view":
                        return view.position + view.forward * 10f;
                    case "point":
                        return _s.look.Length >= 3 ? new Vector3(_s.look[0], _s.look[1], _s.look[2]) : _spot;
                    default:   // lake: the water ahead, a little above it
                        return _s.look.Length >= 3 ? new Vector3(_s.look[0], _s.look[1], _s.look[2]) : _spot + Vector3.up * 2f;
                }
            }

            private static Vector3 Center(Transform t)
            {
                var b = new Bounds(t.position, Vector3.zero);
                foreach (var r in t.GetComponentsInChildren<Renderer>())
                    if (r.enabled && r.gameObject.activeInHierarchy)
                        b.Encapsulate(r.bounds);
                return b.center;
            }

            public void Pose(float t, float dt, bool warm)
            {
                var cam = _d._cam!;
                float e = Ease(t);
                float fov = _s.fovEnd > 0f ? Mathf.Lerp(_s.fov, _s.fovEnd, e) : _s.fov;
                if (_s.type == "first_person")
                {
                    // the angler's own view (the game's camera, its arms and rod), the HUD hidden
                    var view = _d.Player.Camera.transform;
                    cam.Camera.transform.SetPositionAndRotation(view.position, view.rotation);
                    cam.Camera.fieldOfView = fov;
                    cam.Focus(_s.dof, 1.2f, _s.aperture, dt);
                    return;
                }
                var target = Subject();
                // the subject is followed through a spring (the float on the waves, the fish's runs, the reel's shake)
                float follow = _s.type is "tracking" or "underwater" ? 0.22f : _s.subject is "reel" or "rod" or "tip" or "held_fish" ? 0.03f : 0.1f;
                if (!_primed || warm)
                {
                    _subject = target;
                    _subjectVel = Vector3.zero;
                }
                else
                    _subject = Vector3.SmoothDamp(_subject, target, ref _subjectVel, follow, Mathf.Infinity, dt);

                float yaw = Mathf.Lerp(_s.yaw, float.IsNaN(_s.yawEnd) ? _s.yaw : _s.yawEnd, e);
                float height = Mathf.Lerp(_s.height, float.IsNaN(_s.heightEnd) ? _s.height : _s.heightEnd, e);
                float dist0 = _s.distance > 0f ? _s.distance : DefaultDistance();
                float dist = Mathf.Lerp(dist0, _s.distanceEnd > 0f ? _s.distanceEnd : dist0, e);
                // yaw 0 = the camera on the angler's side of the subject looking out; 180 = beyond it, looking back at the angler
                var round = Quaternion.AngleAxis(yaw, Vector3.up) * -_ahead;
                Vector3 desired;
                bool underwater = _s.type == "underwater";
                bool free = false;
                switch (_s.type)
                {
                    case "landscape":
                    case "timelapse":
                    {
                        // a vantage over the shore: from the given point, else behind and above the angler, drifting slowly
                        var vantage = _s.at.Length >= 3 ? new Vector3(_s.at[0], _s.at[1], _s.at[2])
                            : _d.Player.transform.position - _ahead * dist0 + Vector3.up * (Player.EyeHeight + height);
                        var drift = Quaternion.AngleAxis(yaw, Vector3.up) * _ahead * (dist - dist0);
                        desired = vantage + drift;
                        var look = _subject - vantage;
                        _subject = vantage + Quaternion.AngleAxis(yaw, Vector3.up) * look;
                        break;
                    }
                    case "water_surface":
                    {
                        // a few centimetres over the waves, looking along the water at the subject
                        var p = _subject + round * dist;
                        p.y = Waves.HeightAt(p.x, p.z, Time.time) + Mathf.Max(0.05f, height);
                        desired = p;
                        break;
                    }
                    case "underwater":
                    {
                        var p = _subject + round * dist;
                        p.y = Mathf.Min(_subject.y, 0f) - Mathf.Abs(height);
                        desired = p;
                        break;
                    }
                    case "macro":
                    {
                        // round the subject in the angler's view frame (the reel moves with the hands)
                        var view = _d.Player.Camera.transform;
                        // on the right of the reel and ahead of it, looking back at the spool's face: the crank (and the
                        // left hand turning it) is on the far side, so the hand never sweeps through the lens
                        var dir = Quaternion.AngleAxis(yaw, view.up) * (view.right * 0.75f + view.up * Mathf.Clamp(height, -1f, 1f) + view.forward * 0.55f);
                        desired = _subject + dir.normalized * dist;
                        free = true;   // inside the angler's reach: the hands' and the rod's colliders are not obstacles
                        break;
                    }
                    default:   // orbit, dolly, tracking
                        desired = _subject + round * dist + Vector3.up * height;
                        break;
                }
                if (!_primed || warm)
                {
                    _pos = desired;
                    _posVel = Vector3.zero;
                    _primed = true;
                }
                else
                    _pos = Vector3.SmoothDamp(_pos, desired, ref _posVel, _s.type == "tracking" ? 0.35f : 0.06f, Mathf.Infinity, dt);
                var placed = cam.Place(_pos, _subject, fov, underwater, free);
                cam.Focus(_s.dof, Vector3.Distance(placed, _subject), _s.aperture, dt);
            }

            private float DefaultDistance() => _s.type switch
            {
                "macro" => 0.28f,
                "orbit" => _s.subject is "reel" or "held_fish" ? 0.6f : 4f,
                "underwater" => 1.6f,
                "water_surface" => 2.5f,
                "tracking" => 3.5f,
                "dolly" => 3f,
                _ => 6f,
            };
        }
    }
}

using System;
using System.Collections.Generic;
using FishingSim.Core;
using FishingSim.Core.Audio;
using UnityEngine;

namespace FishingSim.Game
{
    /// <summary>
    /// The game's sound. Recorded CC0 and CC BY sounds (Resources/Sounds, built by tools/audio/build_sounds.py, sources
    /// and authors in assets/sounds/CREDITS.md, the reel's files described in docs/audio/DZWIEKI_KOLOWROTKA_W_GRZE.md)
    /// carry the world and the tackle: ambience loops whose levels follow the hour, the weather, the wind and the
    /// angler's place (the shore and the frogs sound from the nearest waterline, the pier from its posts, the boat's hull
    /// from the boat, the fire from the fire), the reel's crank (a slow and a fast recording crossfaded and pitched by the
    /// crank's turns a second), the drag (single ratchet clicks a tooth on a slow run, then a slow, a medium and a fast
    /// ratchet crossfaded and pitched by its clicks a second), the drag knob's detents, the bail opening and closing, the
    /// cast's swish and the line whirring off the spool, the splashes of a lure, a float and a feeder, the line creaking
    /// under a heavy load, steps by surface, oars and thunder. Core/Audio/Synth still plays the village, the coins, the
    /// bell, the line snap and the rest through the listener's audio filter; where a recording is missing it plays what
    /// it played before (the bail's click, the reel, the drag...).
    /// </summary>
    [RequireComponent(typeof(AudioSource))]
    public sealed class Sound : MonoBehaviour
    {
        public Player Player { get; set; } = null!;
        public Fishing Rod { get; set; } = null!;
        public DayCycle Day { get; set; } = null!;
        public WorldView World { get; set; } = null!;
        public Boat? Boat { get; set; }

        private Synth _synth = null!;
        private readonly object _lock = new();
        private float[] _mono = new float[4096];
        private AmbientLevels _levels;
        private float _thrash;
        public static float Volume { get; set; } = 0.8f;

        /// <summary>The recorded crank loop's own speed (turns a second, measured by build_sounds.py).</summary>
        private const float CrankBaseTurns = 1.37f;
        /// <summary>The slow and the fast crank recordings' own speeds (the same reel, ~45 ratchet ticks a turn: 36 and 110 ticks a second).</summary>
        private const float CrankSlowTurns = 0.8f, CrankFastTurns = 2.4f;
        /// <summary>The drag recordings' own ratchet clicks a second (slow: a spinning reel's clicker, medium: a spinning front drag, fast: a ratchet's scream).</summary>
        private const float DragSlowRate = 45f, DragMidRate = 118f, DragFastRate = 200f;
        /// <summary>The length of one ratchet click in sfx_drag_ticks (build_sounds.py TICK_SECONDS).</summary>
        private const float TickSeconds = 0.02f;

        /// <summary>One looping recording: a 2D bed or a point in the world (Position) with a distance falloff.</summary>
        private sealed class Layer
        {
            public AudioSource Src = null!;
            public string Name = "";
            public float Gain;
            public float Level, Target;
            public float Rise, Fall;
            public float Pitch = 1f;
            public bool Paused;
        }

        private readonly List<Layer> _layers = new();
        private Layer? _shore, _lake, _pier, _hull, _dawn, _birds, _windTrees, _windReeds, _frogs, _crickets, _rain, _rainLeaves, _fire, _crank, _drag, _lineOut;
        private Layer? _crankSlow, _crankFast, _dragSlow, _dragMid, _dragFast, _spool;
        private AudioSource[] _pool = Array.Empty<AudioSource>();
        private int _nextVoice;
        private AudioSource[] _flat = Array.Empty<AudioSource>();
        private int _nextFlat;
        private AudioClip? _swish, _throw, _plop, _bobberHit, _net, _dragBurst, _fishJump;
        private AudioClip? _bailOpen, _bailClose, _lureSplash, _feederSplash, _creak;
        private AudioClip[] _swishes = Array.Empty<AudioClip>(), _floatPlops = Array.Empty<AudioClip>(), _knob = Array.Empty<AudioClip>();
        private int _lastSwish = -1, _lastPlop = -1, _lastKnob = -1;
        private AudioClip[] _grass = Array.Empty<AudioClip>(), _gravel = Array.Empty<AudioClip>(), _wood = Array.Empty<AudioClip>(),
            _stone = Array.Empty<AudioClip>(), _fish = Array.Empty<AudioClip>(), _thunder = Array.Empty<AudioClip>(),
            _croak = Array.Empty<AudioClip>(), _oar = Array.Empty<AudioClip>();
        private int _lastStep = -1, _lastFish = -1;

        // the world round the angler, measured a few times a second
        private float _envTimer, _forestNear, _shoreDistance = 99f, _pierDistance = 99f;
        private Vector3 _shorePoint, _shoreTangent = Vector3.right;
        private bool _shoreKnown;
        private Campfire? _nearFire;

        // events
        private RodState _lastState;
        private bool _lastBail, _lastSlipping;
        private float _flight, _croakTimer = 3f, _rumbleTimer = 90f;
        private float _lastDragSetting = -1f, _knobTimer, _creakTimer = 1f;
        private readonly float[] _thunderAt = new float[4];
        private readonly float[] _thunderGain = new float[4];

        /// <summary>For the smoke test: how often each recorded one-shot played.</summary>
        public readonly Dictionary<string, int> Played = new();
        /// <summary>For the smoke test: the highest level (0..1) each loop reached.</summary>
        public readonly Dictionary<string, float> LoopPeak = new();
        /// <summary>Every audio event to the log (SOUND ... lines): FISHSIM_SOUND_LOG=1, or the smoke test.</summary>
        public static bool LogEvents { get; set; } = Environment.GetEnvironmentVariable("FISHSIM_SOUND_LOG") == "1";
        public int LayerCount => _layers.Count;
        public bool Recorded => _layers.Count > 0;

        private void Awake()
        {
            _synth = new Synth(AudioSettings.outputSampleRate);
            var src = GetComponent<AudioSource>();
            src.playOnAwake = true;
            src.spatialBlend = 0f;
            src.loop = true;
            src.Play();
            LoadRecordings();
        }

        private void OnEnable() => Boat.OarStroke += OnOar;
        private void OnDisable() => Boat.OarStroke -= OnOar;

        // ------------------------------------------------------------------ loading

        private static AudioClip? Clip(string name) => Resources.Load<AudioClip>("Sounds/" + name);

        private static AudioClip[] Clips(string prefix)
        {
            var list = new List<AudioClip>();
            for (int i = 1; i < 32 && Clip(prefix + i) is { } c; i++)
                list.Add(c);
            return list.ToArray();
        }

        private void LoadRecordings()
        {
            // the beds (2D) and the points (3D: min distance full, then falling off; the level also fades by distance)
            _lake = Loop("amb_lake", 0.32f, 0f, 0.3f, 0.3f);
            _dawn = Loop("amb_birds_dawn", 0.5f, 0f, 0.15f, 0.15f);
            _birds = Loop("amb_birds_day", 0.42f, 0f, 0.15f, 0.15f);
            _windTrees = Loop("amb_wind_trees", 0.5f, 0f, 0.25f, 0.25f);
            _windReeds = Loop("amb_wind_reeds", 0.38f, 0f, 0.25f, 0.25f);
            _crickets = Loop("amb_crickets", 0.3f, 0f, 0.15f, 0.15f);
            _rain = Loop("amb_rain", 0.5f, 0f, 0.3f, 0.3f);
            _rainLeaves = Loop("amb_rain_leaves", 0.42f, 0f, 0.3f, 0.3f);
            _shore = Loop("amb_shore", 0.95f, 3f, 0.6f, 0.6f, 120f);
            _frogs = Loop("amb_frogs", 0.55f, 6f, 0.15f, 0.15f, 140f);
            // the pier's posts: the water lapping at the moored boats, a little lower (amb_pier, a copy of film library
            // effects, was dropped on 2026-12-13); the layer keeps its name
            _pier = Loop("amb_pier", 0.75f, 2.5f, 0.8f, 0.8f, 90f, "amb_hull");
            _hull = Loop("amb_hull", 0.7f, 1.6f, 0.8f, 0.8f, 60f);
            _fire = Loop("amb_fire", 0.7f, 1.5f, 1f, 1f, 60f);
            // the tackle (2D at the hands): quick to start and stop
            // the reel's recordings (the reel set, 2026-12-13); the older single loops stay as the fallback
            _crankSlow = Loop("loop_reel_crank_slow", 0.3f, 0f, 14f, 10f);
            _crankFast = Loop("loop_reel_crank_fast", 0.3f, 0f, 14f, 10f);
            if (_crankSlow == null || _crankFast == null)
                _crank = Loop("loop_reel_crank", 0.32f, 0f, 14f, 10f);
            _dragSlow = Loop("loop_reel_drag_slow", 0.42f, 0f, 12f, 5f);
            _dragMid = Loop("loop_reel_drag_mid", 0.5f, 0f, 12f, 5f);
            _dragFast = Loop("loop_reel_drag_fast", 0.5f, 0f, 12f, 5f);
            if (_dragSlow == null || _dragMid == null || _dragFast == null)
                _drag = Loop("loop_reel_drag", 0.5f, 0f, 10f, 4f);
            _lineOut = Loop("loop_line_out", 0.35f, 0f, 20f, 6f);
            _spool = Loop("loop_line_spool", 0.32f, 0f, 20f, 6f);

            _swish = Clip("sfx_rod_swish");
            _throw = Clip("sfx_cast_throw");
            _plop = Clip("sfx_plop");
            _bobberHit = Clip("sfx_bobber_hit");
            _net = Clip("sfx_net");
            _dragBurst = Clip("sfx_drag_burst");
            _fishJump = Clip("sfx_fish_jump");
            _grass = Clips("sfx_step_grass_");
            _gravel = Clips("sfx_step_gravel_");
            _wood = Clips("sfx_step_wood_");
            _stone = Clips("sfx_step_stone_");
            _fish = Clips("sfx_fish_");
            _thunder = Clips("sfx_thunder_");
            _croak = Clips("sfx_frog_");
            _oar = Clips("sfx_oar_");
            _swishes = Clips("sfx_rod_swish_");
            _floatPlops = Clips("sfx_float_plop_");
            _knob = Clips("sfx_drag_knob_");
            _bailOpen = Clip("sfx_bail_open");
            _bailClose = Clip("sfx_bail_close");
            _lureSplash = Clip("sfx_lure_splash");
            _feederSplash = Clip("sfx_feeder_splash");
            _creak = Clip("sfx_line_creak");

            // the ratchet's grains for the synth's slow drag ticks (resampled to the output rate)
            if (Clip("sfx_drag_ticks") is { } ticks && ticks.loadType == AudioClipLoadType.DecompressOnLoad)
            {
                var raw = new float[ticks.samples * ticks.channels];
                if (ticks.GetData(raw, 0))
                {
                    // whole clicks of TickSeconds each (the old file held 30 ms ones)
                    int grains = Mathf.Max(1, Mathf.RoundToInt(ticks.length / TickSeconds));
                    float ratio = (float)ticks.frequency / AudioSettings.outputSampleRate;
                    int srcLen = ticks.samples / grains;
                    int len = Mathf.Max(1, Mathf.RoundToInt(srcLen / ratio));
                    var g = new float[len * grains];
                    for (int k = 0; k < grains; k++)
                        for (int i = 0; i < len; i++)
                        {
                            float at = i * ratio;
                            int a = Mathf.Min((int)at, srcLen - 1), b = Mathf.Min(a + 1, srcLen - 1);
                            g[k * len + i] = Mathf.Lerp(raw[(k * srcLen + a) * ticks.channels], raw[(k * srcLen + b) * ticks.channels], at - (int)at);
                        }
                    lock (_lock)
                    {
                        _synth.Grains = g;
                        _synth.GrainLength = len;
                        _synth.GrainCount = grains;
                    }
                }
            }

            // a few free voices for the one-shots in the world, one flat for the angler's own sounds
            _pool = new AudioSource[14];
            for (int i = 0; i < _pool.Length; i++)
            {
                var s = new GameObject("SoundVoice" + i).AddComponent<AudioSource>();
                Spatial(s, 2f, 60f);
                _pool[i] = s;
            }
            // on a child: the synth's filter (OnAudioFilterRead) stays on this object's own source alone
            var flat = new GameObject("SoundFlat");
            flat.transform.SetParent(transform, false);
            _flat = new AudioSource[4];
            for (int i = 0; i < _flat.Length; i++)
            {
                _flat[i] = flat.AddComponent<AudioSource>();
                _flat[i].playOnAwake = false;
                _flat[i].spatialBlend = 0f;
            }
            Debug.Log($"Sound: {_layers.Count} recorded loops, one-shots: steps {_grass.Length}/{_gravel.Length}/{_wood.Length}/{_stone.Length}, fish {_fish.Length}, thunder {_thunder.Length}, frogs {_croak.Length}, oars {_oar.Length}, ticks {_synth.GrainCount}; reel: crank {(_crankSlow != null && _crankFast != null ? "slow+fast" : "single")}, drag {(_drag == null ? "slow+mid+fast" : "single")}, spool {_spool != null}, bail {_bailOpen != null}/{_bailClose != null}, knob {_knob.Length}, swishes {_swishes.Length}, float plops {_floatPlops.Length}, lure/feeder splash {_lureSplash != null}/{_feederSplash != null}, creak {_creak != null}");
        }

        private Layer? Loop(string name, float gain, float minDistance, float rise, float fall, float spread = 0f, string? fallback = null)
        {
            if ((Clip(name) ?? (fallback != null ? Clip(fallback) : null)) is not { } clip)
                return null;
            var go = new GameObject("Sound_" + name);
            // the world's points live in the world (not under the moving camera); the beds ride with the listener
            go.transform.SetParent(minDistance > 0f ? null : transform, false);
            var src = go.AddComponent<AudioSource>();
            src.clip = clip;
            src.loop = true;
            src.playOnAwake = false;
            src.volume = 0f;
            if (minDistance > 0f)
            {
                Spatial(src, minDistance, 80f);
                src.spread = spread;
            }
            else
                src.spatialBlend = 0f;
            // each loop starts somewhere else in its recording, so the layers never line up the same way
            src.time = UnityEngine.Random.value * clip.length * 0.9f;
            var layer = new Layer { Src = src, Name = name, Gain = gain, Rise = rise, Fall = fall };
            _layers.Add(layer);
            return layer;
        }

        private static void Spatial(AudioSource s, float min, float max)
        {
            s.playOnAwake = false;
            s.spatialBlend = 1f;
            s.rolloffMode = AudioRolloffMode.Logarithmic;
            s.minDistance = min;
            s.maxDistance = max;
            s.dopplerLevel = 0f;
        }

        // ------------------------------------------------------------------ one-shots

        /// <summary>A synthesised one-shot (the interface, the camp, the village...).</summary>
        public void Play(OneShot kind, float gain = 1f)
        {
            lock (_lock)
                _synth.Play(kind, gain);
        }

        /// <summary>A recorded one-shot at a point in the world.</summary>
        private void At(AudioClip? clip, Vector3 at, float gain, float pitch = 1f, float min = 2f, string? count = null)
        {
            if (clip == null)
                return;
            var s = _pool[_nextVoice];
            _nextVoice = (_nextVoice + 1) % _pool.Length;
            s.transform.position = at;
            s.minDistance = min;
            s.pitch = pitch;
            s.PlayOneShot(clip, gain * Volume);
            Count(count ?? clip.name);
        }

        /// <summary>A recorded one-shot at the angler (his own steps, his rod).</summary>
        private void Flat(AudioClip? clip, float gain, float pitch = 1f)
        {
            if (clip == null)
                return;
            var s = _flat[_nextFlat];
            _nextFlat = (_nextFlat + 1) % _flat.Length;
            s.pitch = pitch;
            s.PlayOneShot(clip, gain * Volume);
            Count(clip.name);
        }

        private void Count(string name)
        {
            Played[name] = Played.TryGetValue(name, out int n) ? n + 1 : 1;
            if (LogEvents)
                Debug.Log($"SOUND {name} (#{n + 1}, {Time.time:0.00} s)");
        }

        private static AudioClip? Pick(AudioClip[] set, ref int last)
        {
            if (set.Length == 0)
                return null;
            int i = UnityEngine.Random.Range(0, set.Length);
            if (set.Length > 1 && i == last)
                i = (i + 1) % set.Length;
            last = i;
            return set[i];
        }

        private static float Vary(float by) => 1f + (UnityEngine.Random.value * 2f - 1f) * by;

        /// <summary>The rod's cues (Fishing.Cue): recorded where there is a recording, at the place it happens.</summary>
        public void Cue(OneShot kind, float gain)
        {
            if (!Recorded)
            {
                Play(kind, gain);
                return;
            }
            switch (kind)
            {
                case OneShot.Splash:
                case OneShot.SmallSplash:
                    if (Rod.State is RodState.Fight or RodState.Landed)
                        At(_fishJump, Rod.FishAt, 0.95f * gain, Vary(0.08f) * FishPitch, 4f);         // the leap falls back
                    else if (Rod.State is RodState.Idle or RodState.Charging)
                        Flat(_plop, 0.5f * gain, Vary(0.1f));                                            // something tossed in
                    else
                        Landing(kind == OneShot.Splash, Rod.Method, Rod.SmokeEndTackleAt, gain);
                    break;
                case OneShot.Strike:
                    if (_swishes.Length > 0)
                        Flat(Pick(_swishes, ref _lastSwish), 1f * gain, 1.15f * Vary(0.06f));          // a short, quick sweep
                    else
                        Flat(_swish, 0.75f * gain, 1.2f * Vary(0.06f));
                    break;
                case OneShot.Catch:
                    At(_net, Rod.FishAt, 0.9f, Vary(0.06f), 3f);
                    Play(OneShot.Catch, 0.35f);
                    break;
                case OneShot.Click:
                    break;      // the bail flipped by hand: Update clicks it as the wire turns over
                default:
                    Play(kind, gain);
                    break;
            }
        }

        /// <summary>The end tackle landing: the feeder's heavy plunge, the float's light plop, a lure with its weight.</summary>
        private void Landing(bool heavy, Core.Methods.FishingMethod method, Vector3 at, float gain)
        {
            if (heavy)
            {
                if (_feederSplash != null)
                    At(_feederSplash, at, 1f * gain, Vary(0.06f), 4f);
                else
                    At(_plop, at, 1f * gain, 0.62f * Vary(0.05f), 4f);
            }
            else if (method == Core.Methods.FishingMethod.Float)
            {
                At(Pick(_floatPlops, ref _lastPlop) ?? _plop, at, 1f * gain, Vary(0.08f), 3f);
                At(_bobberHit, at, 0.3f * gain, Vary(0.08f), 3f);
            }
            else
                At(_lureSplash ?? _plop, at, 1f * gain, Vary(0.08f), 3f);
        }

        /// <summary>For the smoke test: the landing of each kind of end tackle at a point.</summary>
        public void SmokeLanding(bool heavy, Core.Methods.FishingMethod method, Vector3 at) => Landing(heavy, method, at, 0.8f);

        /// <summary>For the smoke test: the line's creak (in a fight it plays only under a load near the limit).</summary>
        public void SmokeCreak() => Flat(_creak, 0.25f);

        /// <summary>For the smoke test: the crank turning this fast (turns a second) whatever the rod does; null = the rod's own.</summary>
        public float? SmokeCrankTurns { get; set; }

        /// <summary>For the smoke test: the drag slipping at this many clicks a second; null = the rod's own.</summary>
        public float? SmokeDragRate { get; set; }

        /// <summary>A step (Player.Step): wood on the pier and the bridges, else by the ground under the feet.</summary>
        public void Step(bool wood)
        {
            if (!Recorded || World?.Lake == null)
            {
                Play(wood ? OneShot.StepWood : OneShot.StepGrass, 0.7f);
                return;
            }
            var p = Player.transform.position;
            AudioClip[] set;
            float gain = 0.42f, pitch = Vary(0.06f);
            if (wood)
                set = _wood;
            else
            {
                var lake = World.Lake;
                float h = lake.HeightAt(p.x, p.z);
                if (h < 0.03f)
                {
                    At(_fish.Length > 0 ? _fish[UnityEngine.Random.Range(0, _fish.Length)] : null, p, 0.18f, 1.3f, 1f, "wade");   // wading
                    return;
                }
                if (h > lake.Location.RockLine)
                    set = _stone;
                else if (lake.PathDistance(p.x, p.z) < 1.2f)
                    set = _gravel;
                else if (h < 1.3f)
                {
                    set = _gravel;      // sand and the damp bank: a soft, low crunch
                    gain = 0.26f;
                    pitch *= 0.8f;
                }
                else
                    set = _grass;
            }
            Flat(Pick(set, ref _lastStep), gain, pitch);
        }

        private void OnOar(Vector3 blade, bool bite)
        {
            if (_oar.Length == 0)
                return;
            // the blade bites in with a dip; leaving the water the loom knocks in the rowlock, softer
            At(_oar[UnityEngine.Random.Range(0, _oar.Length)], blade, bite ? 0.7f : 0.3f, Vary(0.07f) * (bite ? 1f : 1.15f), 2f);
        }

        private void OnLightning()
        {
            // the thunder follows after the distance (sound 340 m/s): 1-8 s, quieter and duller the farther
            for (int i = 0; i < _thunderAt.Length; i++)
                if (_thunderAt[i] <= 0f)
                {
                    float delay = 1f + UnityEngine.Random.value * 7f;
                    _thunderAt[i] = delay;
                    _thunderGain[i] = Mathf.Lerp(1f, 0.45f, (delay - 1f) / 7f);
                    return;
                }
        }

        /// <summary>For the smoke test: a flash now (the thunder follows).</summary>
        public void SmokeLightning() => OnLightning();

        private Action? _lightning;
        private DayCycle? _hooked;

        private float FishPitch => Mathf.Clamp(1.15f - 0.08f * Mathf.Log(1f + Mathf.Max(Rod.Weight, 0f) * 4f), 0.8f, 1.15f);

        // ------------------------------------------------------------------ every frame

        private void Update()
        {
            if (World == null || World.Lake == null || Player == null)
                return;
            if (Day != null && _hooked != Day)
            {
                if (_hooked != null && _lightning != null)
                    _hooked.Lightning -= _lightning;
                _lightning ??= OnLightning;
                Day.Lightning += _lightning;
                _hooked = Day;
            }
            float dt = Time.deltaTime;
            var p = Player.transform.position;
            var lake = World.Lake;
            _envTimer -= dt;
            if (_envTimer <= 0f)
            {
                _envTimer = 0.25f;
                Measure(lake, p);
            }
            float shore = Mathf.Clamp01(1f - _shoreDistance / 30f);
            float day = 1f - Day.Night;
            float rain = Day.Rain;
            float wind = Day.Wind;
            float h = Day.Hour;
            ref var L = ref _levels;
            if (Recorded)
                Ambience(p, h, day, rain, wind, shore, dt);
            else
                SynthAmbience(dt, shore, day, rain, p, lake);
            Tackle(dt);
            Events(dt, p, lake, h, rain);
            Apply(dt);

            L.Fire = _fire == null ? Mathf.MoveTowards(L.Fire, Campfire.NearestHeat(p), dt * 2f) : 0f;
            var plaza = lake.Location.PlazaCenter;
            float village = Mathf.Clamp01(1f - (new Vector2(p.x - plaza.X, p.z - plaza.Y).magnitude - 25f) / 65f);
            L.Village = village * Mathf.Clamp01(day * 1.5f) * (1f - rain * 0.6f);
            lock (_lock)
            {
                _synth.Levels = _levels;
                _synth.Master = Volume;
            }
        }

        /// <summary>The nearest waterline (from the lake's signed distance and its slope), the forest round, the pier, the fire.</summary>
        private void Measure(Lake lake, Vector3 p)
        {
            float d = lake.InsideMetres(p.x, p.z);
            float gx = lake.InsideMetres(p.x + 1f, p.z) - lake.InsideMetres(p.x - 1f, p.z);
            float gz = lake.InsideMetres(p.x, p.z + 1f) - lake.InsideMetres(p.x, p.z - 1f);
            var g = new Vector3(gx, 0f, gz);
            if (g.sqrMagnitude > 1e-6f)
            {
                g.Normalize();
                // on land the water lies up the slope of the distance; afloat the shore lies down it
                var at = p + g * -d;
                at.y = 0.05f;
                _shorePoint = _shoreKnown ? Vector3.Lerp(_shorePoint, at, 0.5f) : at;
                _shoreTangent = new Vector3(-g.z, 0f, g.x);
                _shoreKnown = true;
            }
            _shoreDistance = Mathf.Abs(d);
            int trees = 0;
            for (int i = 0; i < 8; i++)
            {
                float a = i * Mathf.PI / 4f, r = 14f;
                float x = p.x + Mathf.Cos(a) * r, z = p.z + Mathf.Sin(a) * r;
                if (lake.IsForest(x, z, lake.HeightAt(x, z)))
                    trees++;
            }
            if (lake.IsForest(p.x, p.z, lake.HeightAt(p.x, p.z)))
                trees += 2;
            _forestNear = Mathf.Clamp01(trees / 7f);
            // the pier's posts: the nearest point of its deck's outline, at the water
            if (Lake.PierBuilt)
            {
                var q = new Vector3(Mathf.Clamp(p.x, -1.6f, 1.6f), 0f, Mathf.Clamp(p.z, -4.2f, 6.2f));
                _pierDistance = Vector3.Distance(new Vector3(p.x, 0f, p.z), q);
                if (_pier != null)
                    _pier.Src.transform.position = q;
            }
            else
                _pierDistance = 99f;
            _nearFire = null;
            float best = 30f;
            foreach (var f in Campfire.All)
                if (f != null && f.Lit && Vector3.Distance(f.transform.position, p) is var fd && fd < best)
                {
                    best = fd;
                    _nearFire = f;
                }
        }

        private void Ambience(Vector3 p, float h, float day, float rain, float wind, float shore, float dt)
        {
            float calm = 1f - 0.35f * wind;
            float dry = 1f - rain;
            // birds: the dawn chorus round 5.7 h (and a little evening song), the day's birds and insects 7-19 h;
            // fewer on open water far from the trees, quiet in rain and strong wind
            float dawn = Gauss(h, 5.7f, 1.05f) + 0.45f * Gauss(h, 19.9f, 0.7f);
            float daytime = Smooth(6.3f, 8.2f, h) * (1f - Smooth(18.6f, 20.4f, h));
            float woods = Mathf.Lerp(0.55f, 1f, _forestNear) * Mathf.Clamp(1f - (_shoreDistance - 25f) / 90f, 0.35f, 1f);
            Set(_dawn, Mathf.Clamp01(dawn) * (1f - 0.9f * rain) * calm * woods);
            Set(_birds, daytime * (1f - 0.85f * rain) * calm * woods * (1f - 0.5f * dawn));
            // night: crickets in the meadows from dusk, frogs along the shore (a few by day too), fewer in rain
            float dusk = Mathf.Clamp01(Day.Night * 1.5f);
            Set(_crickets, dusk * dry * (1f - 0.5f * wind) * Mathf.Lerp(1f, 0.45f, _forestNear) * (1f - 0.6f * Mathf.Clamp01(dawn)));
            Set(_frogs, (0.12f + 0.88f * dusk) * (1f - 0.6f * rain) * (1f - 0.4f * wind) * Mathf.Clamp01(1f - (_shoreDistance - 10f) / 60f));
            // wind in the trees (mostly in the forest) and in the reeds by the water; it rises faster than linearly
            float gust = Mathf.Pow(Mathf.Clamp01(wind), 1.4f);
            Set(_windTrees, gust * Mathf.Lerp(0.3f, 1f, _forestNear), 0.85f + 0.3f * wind);
            Set(_windReeds, Mathf.Clamp01(wind * 1.2f) * shore);
            // rain on the ground and the water, and on the leaves under the trees
            Set(_rain, rain);
            Set(_rainLeaves, rain * Mathf.Lerp(0.25f, 1f, _forestNear));
            // the water: the lake's far wash, the lap at the nearest waterline (louder in wind), the pier's posts, the hull
            Set(_lake, (0.25f + 0.75f * shore) * (0.5f + 0.7f * wind));
            if (_shore != null && _shoreKnown)
            {
                _shore.Src.transform.position = _shorePoint;
                Set(_shore, Mathf.Clamp01(1f - (_shoreDistance - 2f) / 45f) * (0.55f + 0.6f * wind), 0.94f + 0.12f * wind);
            }
            if (_frogs != null && _shoreKnown)
                _frogs.Src.transform.position = _shorePoint + _shoreTangent * 6f;
            Set(_pier, Mathf.Clamp01(1f - (_pierDistance - 3f) / 30f) * (0.5f + 0.7f * wind));
            if (_hull != null && Boat != null)
            {
                _hull.Src.transform.position = Boat.transform.position;
                float boat = Vector3.Distance(Boat.transform.position, p);
                Set(_hull, (Boat.Aboard ? 1f : 0.55f) * Mathf.Clamp01(1f - (boat - 2f) / 20f) * (0.45f + 0.8f * wind));
            }
            if (_fire != null)
            {
                if (_nearFire != null)
                    _fire.Src.transform.position = _nearFire.transform.position;
                Set(_fire, _nearFire != null ? 1f : 0f);
            }
            // the synth no longer plays what the recordings play
            ref var L = ref _levels;
            L.Wind = L.Water = L.Birds = L.Crickets = L.Rain = L.Frogs = L.Reeds = L.Hull = 0f;
        }

        /// <summary>The old synthesised ambience (no recordings in the build).</summary>
        private void SynthAmbience(float dt, float shore, float day, float rain, Vector3 p, Lake lake)
        {
            ref var L = ref _levels;
            L.Wind = Mathf.MoveTowards(L.Wind, Day.Wind * 0.55f, dt * 0.2f);
            L.Rain = Mathf.MoveTowards(L.Rain, rain, dt * 0.3f);
            L.Water = 0.15f + 0.55f * shore;
            L.Birds = day * (1f - rain) * 0.8f;
            L.Crickets = Mathf.Clamp01(1f - day * 2f) * (1f - rain);
            float dusk = Mathf.Clamp01(1f - day * 1.6f);
            L.Frogs = dusk * shore * (1f - rain * 0.7f) * 0.9f;
            float dawn = Mathf.Exp(-Mathf.Pow((Day.Hour - 5.8f) / 1.1f, 2f));
            L.Birds = Mathf.Clamp01(L.Birds * (0.6f + 1.4f * dawn));
            L.Reeds = Mathf.MoveTowards(L.Reeds, Mathf.Clamp01(Day.Wind * (0.35f + 0.65f * shore)), dt * 0.3f);
            float hull = Boat.Aboard ? 1f : Lake.OnPier(p.x, p.z) ? 0.55f : 0f;
            L.Hull = Mathf.MoveTowards(L.Hull, hull * (0.4f + Day.Wind), dt * 2f);
        }

        /// <summary>The reel and the line: the crank at its speed, the drag by the line's speed, the line off the spool.</summary>
        private void Tackle(float dt)
        {
            ref var L = ref _levels;
            var fight = Rod.Fight;
            bool slipping = SmokeDragRate.HasValue || Rod.State == RodState.Fight && fight is { Slipping: true };
            float rate = SmokeDragRate ?? (slipping ? Rod.DragClicks : 0f);
            // under a fish's load the crank grinds a little lower
            float load = fight != null && Rod.State == RodState.Fight ? Mathf.Clamp01(fight.Tension / Mathf.Max(fight.PeakPull, 0.1f)) : 0f;
            float turns = SmokeCrankTurns ?? Rod.CrankTurns;
            bool reeling = SmokeCrankTurns.HasValue || Rod.Reeling;
            float crankLevel = reeling ? 0.75f + 0.25f * Mathf.Clamp01(turns / 2f) : 0f;
            if (_crankSlow != null && _crankFast != null)
            {
                // the slow recording (0.8 turns a second) up to ~1.1, the fast one (2.4) from ~1.9, crossfaded between;
                // each pitched to the crank's speed within what still sounds like the same reel
                float fast = Smooth(1.1f, 1.9f, turns);
                Set(_crankSlow, crankLevel * Mathf.Sqrt(1f - fast), Mathf.Clamp(turns / CrankSlowTurns, 0.6f, 1.5f) * (1f - 0.08f * load));
                Set(_crankFast, crankLevel * Mathf.Sqrt(fast), Mathf.Clamp(turns / CrankFastTurns, 0.7f, 1.4f) * (1f - 0.08f * load));
                L.Reel = 0f;
            }
            else if (_crank != null)
            {
                // the recorded crank turns 1.37 times a second
                Set(_crank, crankLevel, Mathf.Clamp(turns / CrankBaseTurns, 0.55f, 2f) * (1f - 0.08f * load));
                L.Reel = 0f;
            }
            else
                L.Reel = reeling ? 1f : 0f;
            if (_dragSlow != null && _dragMid != null && _dragFast != null)
            {
                // a slow run ticks tooth by tooth (the synth's recorded grains) up to ~30 clicks a second; then the slow
                // ratchet (45 a second), the spinning reel's front drag (118) and the scream (200) take over in turn,
                // each pitched by the line's speed, louder the faster
                float overTicks = Smooth(30f, 55f, rate);
                float mid = Smooth(80f, 115f, rate), fast = Smooth(160f, 210f, rate);
                float loud = slipping ? Mathf.Lerp(0.7f, 1f, Smooth(130f, 500f, rate)) : 0f;
                Set(_dragSlow, loud * overTicks * (1f - mid), Mathf.Clamp(rate / DragSlowRate, 0.75f, 1.35f));
                Set(_dragMid, loud * mid * (1f - fast), Mathf.Clamp(rate / DragMidRate, 0.75f, 1.35f));
                Set(_dragFast, loud * fast, Mathf.Clamp(rate / DragFastRate, 0.75f, 1.4f));
                L.Drag = Mathf.MoveTowards(L.Drag, slipping ? 1f - overTicks : 0f, dt * 12f);
            }
            else if (_drag != null)
            {
                // a slow run ticks tooth by tooth (the synth's recorded grains); from ~60 clicks a second the
                // recorded scream takes over, higher the faster the line goes
                float scream = Smooth(45f, 130f, rate);
                Set(_drag, slipping ? scream * Mathf.Lerp(0.7f, 1f, Smooth(130f, 500f, rate)) : 0f, Mathf.Clamp(0.72f + rate / 700f, 0.72f, 1.35f));
                L.Drag = Mathf.MoveTowards(L.Drag, slipping ? 1f - scream : 0f, dt * 12f);
            }
            else
                L.Drag = Mathf.MoveTowards(L.Drag, slipping ? 1f : 0f, dt * 8f);
            L.DragRate = rate;
            if (slipping && !_lastSlipping && rate > 30f)
                Flat(_dragBurst, 0.35f, Vary(0.05f));       // the first surge of a run
            _lastSlipping = slipping;
            // the taut line creaks now and then under a load near what it holds
            if (Rod.State == RodState.Fight && fight != null && _creak != null)
            {
                float strain = fight.Tension / Mathf.Max(Rod.EffectiveLimit, 0.1f);
                _creakTimer -= dt;
                if (strain > 0.7f && _creakTimer <= 0f)
                {
                    _creakTimer = 1.2f + UnityEngine.Random.value * 2.2f;
                    Flat(_creak, 0.2f + 0.3f * Mathf.Clamp01((strain - 0.7f) / 0.3f), Vary(0.08f));
                }
            }
            // the line whirs off the spool in the cast's flight (fading and slowing as it slows) and hisses softly
            // through the rings when it is wound in
            float flying = Rod.State == RodState.Flying ? Mathf.Clamp01(1.3f - _flight * 0.6f) : 0f;
            float flightPitch = Mathf.Lerp(1.15f, 0.8f, Mathf.Clamp01(_flight / 1.6f));
            float lineIn = Rod.Reeling && Rod.State is RodState.Waiting or RodState.Nibble or RodState.Bite ? 0.18f * Mathf.Clamp01(turns / 2f) : 0f;
            if (_spool != null)
            {
                Set(_spool, flying, flightPitch);
                Set(_lineOut, lineIn, 0.75f);
            }
            else if (_lineOut != null)
                Set(_lineOut, Rod.State == RodState.Flying ? flying : lineIn, Rod.State == RodState.Flying ? flightPitch : 0.75f);
        }

        private void Events(float dt, Vector3 p, Lake lake, float h, float rain)
        {
            // the cast: the rod's swish and the throw as it leaves, then the flight
            var state = Rod.State;
            if (state != _lastState)
            {
                if (state == RodState.Flying)
                {
                    float power = Mathf.Max(Rod.CastPower, 0.15f);
                    Flat(_swishes.Length > 0 ? Pick(_swishes, ref _lastSwish) : _swish, (_swishes.Length > 0 ? 0.45f + 0.55f * power : 0.35f + 0.5f * power), Mathf.Lerp(0.9f, 1.12f, power) * Vary(0.04f));
                    Flat(_throw, 0.25f + 0.4f * power, Vary(0.05f));
                    _flight = 0f;
                }
                _lastState = state;
            }
            if (state == RodState.Flying)
                _flight += dt;
            // the bail turning over (by the cast, the first turn of the crank, or by hand)
            bool bail = Rod.BailOpen;
            if (bail != _lastBail)
            {
                if ((bail ? _bailOpen : _bailClose) is { } snap)
                    Flat(snap, bail ? 0.55f : 0.7f, Vary(0.04f));
                else
                    Play(OneShot.Bail, bail ? 0.8f : 1f);
                _lastBail = bail;
            }
            // the drag knob: a detent's click for each 5 % step it turns (tighter a shade higher)
            _knobTimer -= dt;
            float drag = Rod.DragSetting;
            if (_lastDragSetting < 0f)
                _lastDragSetting = drag;
            else if (Mathf.Abs(drag - _lastDragSetting) >= 0.045f && _knobTimer <= 0f)
            {
                if (_knob.Length > 0)
                    Flat(Pick(_knob, ref _lastKnob), 0.5f, (drag > _lastDragSetting ? 1.04f : 0.97f) * Vary(0.03f));
                _lastDragSetting = drag;
                _knobTimer = 0.04f;
            }
            // a hooked fish near the bank thrashes at the surface: bigger fish splash louder and lower
            if (state == RodState.Fight && Rod.Fight is { } f && f.Distance < 7f)
            {
                _thrash -= dt;
                if (_thrash <= 0f)
                {
                    _thrash = (f.Bursting ? 0.35f : 0.6f) + UnityEngine.Random.value * 0.9f;
                    float size = Mathf.Clamp01(0.4f + Rod.Weight * 0.25f);
                    if (Recorded)
                        At(Pick(_fish, ref _lastFish), Rod.FishAt, (0.35f + 0.5f * size) * (f.Distance < 4f ? 1f : 0.6f), Vary(0.08f) * FishPitch, 3f);
                    else
                        Play(OneShot.SmallSplash, 0.6f);
                }
            }
            // single frogs calling along the nearby shore at night
            if (_croak.Length > 0 && _shoreKnown && _shoreDistance < 30f)
            {
                _croakTimer -= dt;
                if (_croakTimer <= 0f)
                {
                    float night = Mathf.Clamp01(Day.Night * 1.5f);
                    _croakTimer = Mathf.Lerp(14f, 2.5f, night) * (0.5f + UnityEngine.Random.value);
                    if (UnityEngine.Random.value < 0.15f + 0.85f * night)
                    {
                        var at = _shorePoint + _shoreTangent * ((UnityEngine.Random.value * 2f - 1f) * 18f);
                        At(_croak[UnityEngine.Random.Range(0, _croak.Length)], at, 0.4f * (1f - 0.6f * rain), Vary(0.1f), 4f);
                    }
                }
            }
            // thunder after each flash; in plain rain now and then a far rumble
            for (int i = 0; i < _thunderAt.Length; i++)
                if (_thunderAt[i] > 0f)
                {
                    _thunderAt[i] -= dt;
                    if (_thunderAt[i] <= 0f && _thunder.Length > 0)
                    {
                        _thunderAt[i] = 0f;
                        var clip = _thunder[UnityEngine.Random.Range(0, _thunder.Length)];
                        Flat(clip, 0.95f * _thunderGain[i], Mathf.Lerp(0.85f, 1f, _thunderGain[i]));
                    }
                }
            if (rain > 0.5f && _thunder.Length > 0)
            {
                _rumbleTimer -= dt;
                if (_rumbleTimer <= 0f)
                {
                    _rumbleTimer = 80f + UnityEngine.Random.value * 160f;
                    Flat(_thunder[UnityEngine.Random.Range(0, _thunder.Length)], 0.3f, 0.75f);
                }
            }
        }

        private static void Set(Layer? layer, float target, float pitch = 1f)
        {
            if (layer == null)
                return;
            layer.Target = Mathf.Clamp01(target);
            layer.Pitch = pitch;
        }

        /// <summary>Eases every loop to its target and pauses the silent ones (no decoding for nothing).</summary>
        private void Apply(float dt)
        {
            foreach (var l in _layers)
            {
                l.Level = Mathf.MoveTowards(l.Level, l.Target, dt * (l.Target > l.Level ? l.Rise : l.Fall));
                float v = l.Level * l.Gain * Volume;
                var s = l.Src;
                s.volume = v;
                s.pitch = Mathf.MoveTowards(s.pitch, l.Pitch, dt * 3f);
                if (v > 0.0005f && !s.isPlaying)
                {
                    if (l.Paused)
                        s.UnPause();
                    else
                        s.Play();
                    l.Paused = false;
                    if (LogEvents)
                        Debug.Log($"SOUND {l.Name} starts (level {l.Level:0.00}, pitch {l.Pitch:0.00}, {Time.time:0.00} s)");
                }
                else if (v <= 0.0005f && s.isPlaying && l.Target <= 0f)
                {
                    s.Pause();
                    l.Paused = true;
                    if (LogEvents)
                        Debug.Log($"SOUND {l.Name} stops (peak {(LoopPeak.TryGetValue(l.Name, out float pk) ? pk : 0f):0.00}, {Time.time:0.00} s)");
                }
                if (l.Level > 0.01f && (!LoopPeak.TryGetValue(l.Name, out float peak) || l.Level > peak))
                    LoopPeak[l.Name] = l.Level;
            }
        }

        private static float Gauss(float x, float mid, float width) => Mathf.Exp(-Mathf.Pow((x - mid) / width, 2f));

        private static float Smooth(float a, float b, float x) => Mathf.SmoothStep(0f, 1f, Mathf.Clamp01((x - a) / (b - a)));

        /// <summary>For the smoke test: every loop's level (0..1) and whether it plays.</summary>
        public string Report()
        {
            var sb = new System.Text.StringBuilder();
            foreach (var l in _layers)
                if (l.Level > 0.01f)
                    sb.Append(l.Name).Append(' ').Append(l.Level.ToString("0.00")).Append(l.Src.isPlaying ? "" : "(paused)").Append(", ");
            lock (_lock)
                sb.Append("synth voices ").Append(_synth.ActiveVoices);
            return sb.ToString();
        }

        /// <summary>For the smoke test: the synth's drag ticks (the recorded ratchet's grains) now, 0..1.</summary>
        public float TickLevel => _levels.Drag;

        public float LevelOf(string name)
        {
            foreach (var l in _layers)
                if (l.Name == name)
                    return l.Level;
            return 0f;
        }

        /// <summary>
        /// The audio thread asks for samples: the synth's mono signal is added to every channel (added, not written: on
        /// the listener's object the filter may see the whole mix, recordings included).
        /// </summary>
        private void OnAudioFilterRead(float[] data, int channels)
        {
            int frames = data.Length / channels;
            if (_mono.Length < frames)
                _mono = new float[frames];
            lock (_lock)
                _synth.Generate(new Span<float>(_mono, 0, frames));
            for (int i = 0, k = 0; i < frames; i++)
                for (int c = 0; c < channels; c++)
                    data[k++] += _mono[i];
        }
    }
}

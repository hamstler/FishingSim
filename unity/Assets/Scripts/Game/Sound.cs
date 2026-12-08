using System;
using System.Collections.Generic;
using FishingSim.Core;
using FishingSim.Core.Audio;
using UnityEngine;

namespace FishingSim.Game
{
    /// <summary>
    /// The game's sound. Recorded CC0 sounds (Resources/Sounds, built by tools/audio/build_sounds.py, sources in
    /// assets/sounds/CREDITS.md) carry the world and the tackle: ambience loops whose levels follow the hour, the
    /// weather, the wind and the angler's place (the shore and the frogs sound from the nearest waterline, the pier from
    /// its posts, the boat's hull from the boat, the fire from the fire), the reel's crank at the crank's speed, the drag
    /// (single ratchet clicks a tooth on a slow run, the recorded scream on a fast one), the cast, the splashes, steps by
    /// surface, oars and thunder. Core/Audio/Synth still plays the village, the coins, the bell, the bail's click, the
    /// line snap and the rest through the listener's audio filter; without the recordings it plays everything as
    /// before.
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
        private AudioSource[] _pool = Array.Empty<AudioSource>();
        private int _nextVoice;
        private AudioSource[] _flat = Array.Empty<AudioSource>();
        private int _nextFlat;
        private AudioClip? _swish, _throw, _plop, _bobberHit, _net, _dragBurst, _fishJump;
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
        private readonly float[] _thunderAt = new float[4];
        private readonly float[] _thunderGain = new float[4];

        /// <summary>For the smoke test: how often each recorded one-shot played.</summary>
        public readonly Dictionary<string, int> Played = new();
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
            _pier = Loop("amb_pier", 0.75f, 2.5f, 0.8f, 0.8f, 90f);
            _hull = Loop("amb_hull", 0.7f, 1.6f, 0.8f, 0.8f, 60f);
            _fire = Loop("amb_fire", 0.7f, 1.5f, 1f, 1f, 60f);
            // the tackle (2D at the hands): quick to start and stop
            _crank = Loop("loop_reel_crank", 0.32f, 0f, 14f, 10f);
            _drag = Loop("loop_reel_drag", 0.5f, 0f, 10f, 4f);
            _lineOut = Loop("loop_line_out", 0.35f, 0f, 20f, 6f);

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

            // the ratchet's grains for the synth's slow drag ticks (resampled to the output rate)
            if (Clip("sfx_drag_ticks") is { } ticks && ticks.loadType == AudioClipLoadType.DecompressOnLoad)
            {
                var raw = new float[ticks.samples * ticks.channels];
                if (ticks.GetData(raw, 0))
                {
                    int grains = 11;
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
            Debug.Log($"Sound: {_layers.Count} recorded loops, one-shots: steps {_grass.Length}/{_gravel.Length}/{_wood.Length}/{_stone.Length}, fish {_fish.Length}, thunder {_thunder.Length}, frogs {_croak.Length}, oars {_oar.Length}, ticks {_synth.GrainCount}");
        }

        private Layer? Loop(string name, float gain, float minDistance, float rise, float fall, float spread = 0f)
        {
            if (Clip(name) is not { } clip)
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

        private void Count(string name) => Played[name] = Played.TryGetValue(name, out int n) ? n + 1 : 1;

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
                    else if (kind == OneShot.Splash)
                        At(_plop, Rod.SmokeEndTackleAt, 1f * gain, 0.62f * Vary(0.05f), 4f);             // the feeder
                    else
                    {
                        At(_plop, Rod.SmokeEndTackleAt, 0.85f * gain, Vary(0.1f), 3f);                   // float or lure
                        if (Rod.Method == Core.Methods.FishingMethod.Float)
                            At(_bobberHit, Rod.SmokeEndTackleAt, 0.35f * gain, Vary(0.08f), 3f);
                    }
                    break;
                case OneShot.Strike:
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
            bool slipping = Rod.State == RodState.Fight && fight is { Slipping: true };
            float rate = slipping ? Rod.DragClicks : 0f;
            if (_crank != null)
            {
                // the recorded crank turns 1.37 times a second; under a fish's load it grinds a little lower
                float load = fight != null && Rod.State == RodState.Fight ? Mathf.Clamp01(fight.Tension / Mathf.Max(fight.PeakPull, 0.1f)) : 0f;
                Set(_crank, Rod.Reeling ? 0.75f + 0.25f * Mathf.Clamp01(Rod.CrankTurns / 2f) : 0f,
                    Mathf.Clamp(Rod.CrankTurns / CrankBaseTurns, 0.55f, 2f) * (1f - 0.08f * load));
                L.Reel = 0f;
            }
            else
                L.Reel = Rod.Reeling ? 1f : 0f;
            if (_drag != null)
            {
                // a slow run ticks tooth by tooth (the synth's recorded grains); from ~60 clicks a second the
                // recorded scream takes over, higher the faster the line goes
                float scream = Smooth(45f, 130f, rate);
                Set(_drag, slipping ? scream * Mathf.Lerp(0.7f, 1f, Smooth(130f, 500f, rate)) : 0f, Mathf.Clamp(0.72f + rate / 700f, 0.72f, 1.35f));
                L.Drag = Mathf.MoveTowards(L.Drag, slipping ? 1f - scream : 0f, dt * 12f);
            }
            else
                L.Drag = Mathf.MoveTowards(L.Drag, slipping ? 1f : 0f, dt * 8f);
            L.DragRate = Rod.DragClicks;
            if (slipping && !_lastSlipping && rate > 30f)
                Flat(_dragBurst, 0.35f, Vary(0.05f));       // the first surge of a run
            _lastSlipping = slipping;
            // the line hisses off the spool in the cast's flight (fading as it slows) and softly through the rings
            // when it is wound in
            if (_lineOut != null)
            {
                float lineIn = Rod.Reeling && Rod.State is RodState.Waiting or RodState.Nibble or RodState.Bite ? 0.18f * Mathf.Clamp01(Rod.CrankTurns / 2f) : 0f;
                Set(_lineOut, Rod.State == RodState.Flying ? Mathf.Clamp01(1.3f - _flight * 0.6f) : lineIn,
                    Rod.State == RodState.Flying ? Mathf.Lerp(1.15f, 0.8f, Mathf.Clamp01(_flight / 1.6f)) : 0.75f);
            }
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
                    Flat(_swish, 0.35f + 0.5f * power, Mathf.Lerp(0.9f, 1.12f, power) * Vary(0.04f));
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
                Play(OneShot.Bail, bail ? 0.8f : 1f);
                _lastBail = bail;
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
                }
                else if (v <= 0.0005f && s.isPlaying && l.Target <= 0f)
                {
                    s.Pause();
                    l.Paused = true;
                }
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

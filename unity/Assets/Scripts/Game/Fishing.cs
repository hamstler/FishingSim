using System;
using System.Collections.Generic;
using System.Linq;
using FishingSim.Core;
using FishingSim.Core.Methods;
using FishingSim.Data;
using UnityEngine;

namespace FishingSim.Game
{
    public enum RodState { Idle, Charging, Flying, Waiting, Nibble, Bite, Fight, Landed }

    /// <summary>
    /// The rod in hand: casting, the float/feeder/lure in the water, bites (Core's BiteModel with the map, bait, hook,
    /// depth, time and weather), the strike and the fight (Core's FightModel with the rod, reel, line and hook), landing,
    /// and broken tackle. Visuals: the rod bending under load, the line with sag, the float riding the waves, the fish.
    /// LMB: hold to charge the cast, hold to reel. RMB: strike, hold to lift in the fight. Wheel: drag.
    /// </summary>
    public sealed partial class Fishing : MonoBehaviour
    {
        public Player Player { get; set; } = null!;
        public WorldView World { get; set; } = null!;
        public DayCycle Day { get; set; } = null!;
        public Profile Profile { get; set; } = null!;

        public RodState State { get; private set; } = RodState.Idle;
        public FishingMethod Method { get; private set; }
        public float CastPower { get; private set; }
        public float DragSetting { get; set; } = 0.55f;
        public FightModel? Fight { get; private set; }
        public FishSpecies? Species { get; private set; }
        public float Weight { get; private set; }
        public float EffectiveLimit { get; private set; } = 3f;

        /// <summary>What the line (with the hook) holds and what the rod holds (kg): the HUD's two load bars.</summary>
        public float LineLimit { get; private set; } = 3f;

        public float RodLimit { get; private set; } = 3f;
        public float Distance => _bobber != null ? Flat(_bobber.position - Player.transform.position).magnitude : 0f;
        public float DepthHere { get; private set; }
        public bool Blocked { get; set; }

        /// <summary>Messages for the HUD ("Za wcześnie", "Żyłka pękła"...).</summary>
        public event Action<string>? Said;
        public event Action? Landed;

        /// <summary>Sounds of the rod (splash, strike, catch, line snap...).</summary>
        public event Action<Core.Audio.OneShot, float>? Cue;

        /// <summary>The reel turns (line out and the left button held).</summary>
        public bool Reeling { get; private set; }

        /// <summary>The rod raised with the right mouse button (in the fight: the pump; AnglerMotion holds the lift's top).</summary>
        public bool Lifting { get; private set; }

        /// <summary>A well-fed angler waits less for a bite (the meal's buff).</summary>
        public Func<float> BiteBonus { get; set; } = () => 0f;

        private readonly SystemRng _rng = new();
        private Transform _rodRoot = null!, _tip = null!;
        private readonly List<Transform> _segments = new();
        private Transform _bobber = null!, _fish = null!;
        private MeshFilter _fishMesh = null!;
        private Renderer _bobberRenderer = null!;
        private LineRibbon _line = null!;
        /// <summary>The line on under the float: split shot, hook and bait at FloatDepth (FloatRig).</summary>
        private FloatRig _floatRig = null!;
        private Vector3 _velocity, _origin;
        private float _stateTime, _biteTimer, _nibbleLeft, _dip, _lineSlack = 1f;
        private bool _readyToStrike;
    
        // ---- the blank, the reel and the line (Godot: RodRig + FishingRod.UpdateBend/UpdateLine)
        private Core.Physics.RodBendModel? _bendModel;
        private RodData? _bendFor;
        private readonly Core.Physics.LineRope _rope = new();
        private bool _ropeLive;
        /// <summary>A reel model's front drag knob, when it has one as its own part (the factory reels' DragKnob): turned by DragSetting.</summary>
        private Transform? _dragKnob;

        private float _lineLength, _bailOpen, _drawTight, _bitePull, _crankAngle, _spoolFill = 1f, _section = SegmentLength, _buttY = ButtY;
        private readonly List<Transform> _guides = new();
        private readonly Vector3[] _ropePts = new Vector3[Core.Physics.LineRope.Points];
        private readonly Vector3[] _inRod = new Vector3[32];
        private LineRibbon _inRodLine = null!;
        private Transform? _bail, _spoolLine, _lineExit;
        private Transform _builtReel = null!, _builtRotor = null!, _builtCrank = null!, _builtBail = null!, _builtSpoolLine = null!, _builtLineExit = null!;
        private MeshRenderer _builtSpoolRenderer = null!;
        private ReelMount _reelMount = null!;
        private Transform? _rodHandle;
        private (float Rear, float Front) _mountFoot = ReelMount.BuiltFoot;
        private float _mountScale = 1f;
        private Vector3 _bailAxis = Vector3.right;
        private bool _modelledReel;

        /// <summary>The line paid out from the tip to the end tackle (m): grows with the cast, shrinks as it is reeled.</summary>
        public float LineOut => State == RodState.Fight && Fight != null ? Fight.LineOut : _lineLength;
        private float UsedLine => State is RodState.Idle or RodState.Charging or RodState.Landed ? 0f : LineOut;

        /// <summary>Where the end tackle is (the smoke).</summary>
        public Vector3 BobberPoint => _bobber != null ? _bobber.position : Vector3.zero;

        /// <summary>Slack lying on the water while waiting (m).</summary>
        public float Slack => State is RodState.Waiting or RodState.Nibble or RodState.Bite ? Mathf.Max(0f, _lineLength - TipDistance()) : 0f;

        /// <summary>The wound line's radius on an empty spool, as a share of the full one (RodRig.SpoolCore).</summary>
        private const float SpoolCore = 0.62f;     // (the built reel's look before a size is known)
        private float _fillSize = -1f;

        /// <summary>A float of a few grams with its split shot; a filled feeder.</summary>
        private float FloatRigGrams => Profile.Mode == RigMode.Slider ? 8f : 4.5f;
        private float FeederGrams => Profile.Mode switch { RigMode.Ledger => 25f, RigMode.Hair => 55f, _ => 40f };
        private LeaderData? _leader;
        private float EndVisibility => _leader?.Visibility ?? LineItem?.Visibility ?? 1f;

        // ---- the conditions behind every bite (Core/Methods, as FishingRod uses them)
        /// <summary>Frightened fish: splashes and the angler's steps; every bite clock slows with it.</summary>
        public Disturbance Disturbance { get; } = new();
        /// <summary>The air pressure and its trend (falling pressure: feeding fish).</summary>
        public Barometer Barometer { get; } = new();
        private float _baitFresh = 1f, _seasonPace = 1f, _windShore, _shoreCheck;
        private bool _baitOn = true;
        private Vector3 _lastEye;
        private bool _eyeSeen;
        private float _weedTime, _tilt, _run, _swimLoad;
        /// <summary>Seconds into the hooked fish's leap (negative: none) and the leap's shape (HookedFishPose.Leap).</summary>
        private float _jumpTime = -1f;
        private Leap _leap;

        /// <summary>Baited spots on the bottom (the feeder's groundbait, loose feed): bites come faster there.</summary>
        public GroundbaitSpots Groundbait { get; } = new();
        /// <summary>The fish taken from each place: a swim fished hard goes quiet for a few hours.</summary>
        public SwimPressure Swim { get; } = new();

        /// <summary>The other anglers' rigs in the water now and their names (Anglers fills it every frame): a cast landing
        /// in someone else's swim spooks it and earns a word (OtherAnglers.Crowding).</summary>
        public static readonly List<(Vector3 At, string Name)> OtherFloats = new();

        /// <summary>An angler by the water landed a fish there: the swim counts it fished (as the player's catches).</summary>
        public void OtherAnglerCaught(Vector3 at) => Swim.Add(at.x, at.z, Profile.Clock + 1f);

        /// <summary>The last cast landed in another angler's swim (the HUD's word, the smoke).</summary>
        public bool CrowdingAngler { get; private set; }
        /// <summary>Where a shoaling fish was caught, its shoal is still about for a while.</summary>
        public Shoals Shoal { get; } = new();
        private Vector3 _hookedAt;
        private readonly Queue<(float X, float Z, float At)> _rises = new();

        /// <summary>A new map: the baited spots, fished swims, shoals, rises and frightened fish belong to the old one.</summary>
        public void ClearPlace()
        {
            Groundbait.Clear();
            Swim.Clear();
            Shoal.Clear();
            Disturbance.Clear();
            _rises.Clear();
        }

        /// <summary>A fish rose at (x, z) (Swimmers.Risen): a bait cast to the ring soon after draws the risers.</summary>
        public void NoteRise(string species, float x, float z)
        {
            _rises.Enqueue((x, z, Time.time));
            while (_rises.Count > 16)
                _rises.Dequeue();
        }

        /// <summary>Shoals.Boost of recent catches, times the draw of a fresh rise ring near the bait (Rises.Boost).</summary>
        private float ShoalAt(string species, float x, float z)
        {
            float boost = Shoal.Any ? Shoal.Boost(species, x, z, Profile.Clock) : 1f;
            float rise = 1f;
            foreach (var (rx, rz, at) in _rises)
                rise = Mathf.Max(rise, Rises.Boost(new Vector2(rx - x, rz - z).magnitude, Time.time - at));
            return boost * (Rises.Riser(FeedingHabits.LayerOf(species)) ? rise : 1f);
        }

        /// <summary>The place has been fished hard (bites slow down).</summary>
        public bool FishedOut => SwimPressure.FishedOut(_swimLoad);

        /// <summary>The groundbait's draw at the bait now.</summary>
        private float GroundbaitPace => Method == FishingMethod.Spinning ? 1f : GroundbaitSpots.PaceFor(Groundbait.HeatAt(_bobber.position.x, _bobber.position.z));

        /// <summary>How this species takes a bait under a float (FeedingHabits: dive, pluck, lift, run).</summary>
        private BiteStyle Style => Species != null ? FeedingHabits.StyleOf(Species.SpeciesName) : BiteStyle.Dive;

        /// <summary>The lure in the water (spinning): its depth by the retrieve, falls, twitches and snags (LureMotion).</summary>
        public LureMotion? Lure { get; private set; }

        /// <summary>The lure is stuck on the bottom: RMB jerks it, a held LMB pulls (the line may give).</summary>
        public bool Snagged => Lure?.Snagged == true;

        /// <summary>How the lure's colours suit the light and the water now (1 = neutral).</summary>
        public float LureAppeal => Method == FishingMethod.Spinning && Bait != null
            ? FishingSim.Core.Methods.Method.ColourAppeal(Bait.LureColor, Bait.AccentColor, Bait.Metallic, Day.Light, Clarity)
            : 1f;

        /// <summary>The hooked fish is in a weed bed or among branches: lift the rod (RMB) to drag it out.</summary>
        public bool FishInWeeds => State == RodState.Fight && _weedTime > 0.2f;

        /// <summary>The float's depth setting (m): where the bait hangs under a float.</summary>
        public float FloatDepth { get; set; } = 1.2f;

        /// <summary>The water's temperature now at the surface (degrees Celsius).</summary>
        public float WaterTemp => WaterTemperature.At(World.Lake.Location.WaterTemperature, Day.Hour, Day.Weather);

        /// <summary>Where in the water column the bait is (1 bottom .. 0 surface); null = not judged.</summary>
        // The AI and temperature sample the same submerged point as the visible lure.
        // Before it lands there is no position yet, so use the planned fishing depth.
        private float DropDepth(float depth)
        {
            if (Lure != null && _bobber != null && State is RodState.Waiting or RodState.Nibble or RodState.Bite)
            {
                var p = _bobber.position;
                return Mathf.Clamp(Waves.HeightAt(p.x,p.z,Time.time) - p.y, 0f, depth);
            }
            return Mathf.Max(0f,depth - Mathf.Min(.35f,depth*.8f));
        }

        internal float SmokeLayerDepth => (BaitLayerAt(DepthHere) ?? 0f) * DepthHere;
        private float? BaitLayerAt(float depth) => Method switch
        {
            FishingMethod.Bottom => 1f,
            FishingMethod.Float => depth > 0.05f ? Mathf.Clamp01(FloatDepth / depth) : 1f,
            _ => depth > 0.05f ? Mathf.Clamp01((Profile.Mode == RigMode.DropShot ? DropDepth(depth) : Mathf.Min(1.2f, depth)) / depth) : 1f,
        };

        /// <summary>The temperature at the bait (the surface's, cooling below the mixed top layer).</summary>
        public float BaitTemperature => WaterTemperature.AtDepth(WaterTemp, DepthHere * (BaitLayerAt(DepthHere) ?? 1f));

        /// <summary>Plants or sunken wood at a point (1 inside .. 0 four metres out) and how steeply the bottom drops there.</summary>
        public (float Cover, float Edge) StructureAt(float x, float z)
        {
            const float d = 1.5f;
            var lake = World.Lake;
            float gx = (lake.DepthAt(x + d, z) - lake.DepthAt(x - d, z)) / (2f * d);
            float gz = (lake.DepthAt(x, z + d) - lake.DepthAt(x, z - d)) / (2f * d);
            float cover = 0f;
            foreach (var (bx, bz, r) in Forest.WeedBeds)
            {
                _oneBed[0] = new WeedBed(bx, bz, r);
                cover = Mathf.Max(cover, Structure.CoverAt(_oneBed, x, z));
            }
            foreach (var (wx, wz, r) in Forest.SunkenWood)
            {
                _oneWood[0] = new SunkenWood(wx, wz, r);
                cover = Mathf.Max(cover, Structure.WoodAt(_oneWood, x, z));
            }
            return (cover, Structure.EdgeFrom(Mathf.Sqrt(gx * gx + gz * gz)));
        }

        // one-element buffers for WeedsAt/WoodAt (the echo sounder and the map ask several times a second)
        private readonly WeedBed[] _oneBed = new WeedBed[1];
        private readonly SunkenWood[] _oneWood = new SunkenWood[1];

        /// <summary>How dense the weed bed at (x, z) is (0 open .. 1 inside a bed); sunken wood not counted.</summary>
        public float WeedsAt(float x, float z)
        {
            float weeds = 0f;
            foreach (var (bx, bz, r) in Forest.WeedBeds)
            {
                _oneBed[0] = new WeedBed(bx, bz, r);
                weeds = Mathf.Max(weeds, Structure.CoverAt(_oneBed, x, z));
            }
            return weeds;
        }

        /// <summary>
        /// The bite clock's mean wait: 16 s at an attraction of 1 for bait (a spot suiting every fish of the lake), ~35 s
        /// at a good spot (0.45), up to 13 minutes where nothing lives (the attraction's floor 0.02); a lure 2.7 s.
        /// A bottom rig in a weed bed hides its bait (Structure.BuriedInWeeds); a float shows in clear bright water
        /// (LineShyness.FloatShadow).
        /// </summary>
        private float MeanWait(FishingMethod method, float attraction, float vis, Vector3 at)
        {
            if (method == FishingMethod.Bottom)
                attraction *= Structure.BuriedInWeeds(WeedsAt(at.x, at.z));
            if (method == FishingMethod.Float)
                vis *= LineShyness.FloatShadow(Clarity, Day.Light);
            // a lure's base: only predators take it, so its attraction runs lower (0.05-0.5); 2.7 s keeps the mean over the
            // stage-2 test spots and lures at the old ~22 s (it was 4.8 s, then 1.8x slower on average)
            float baseWait = method == FishingMethod.Spinning ? 2.7f : 16f;
            return baseWait * vis / Mathf.Clamp(attraction, BiteModel.MinWait, BiteModel.MaxWaitDivisor) / (1f + BiteBonus());
        }

        /// <summary>What slows or quickens every bite clock: frightened fish, the pressure's trend, feeding spells, a
        /// wind blowing onto this shore.</summary>
        private float ConditionPace => Disturbance.Pace * Barometer.Pace * FeedingSpells.Pace(Profile.Clock, Profile.Location)
            * WindShore.Pace(_windShore, Day.Wind) * SwimPressure.Pace(_swimLoad);

        /// <summary>How well the bait still works (fresh .. washed out), and how its kind suits the water's temperature.</summary>
        private float BaitPace => Method == FishingMethod.Spinning ? 1f : _baitOn ? BaitWear.Appeal(_baitFresh) * _seasonPace : 0f;

        /// <summary>Rain and wind hide the angler's noise.</summary>
        private float NoiseMasking => Disturbance.Masking(Day.Weather, Day.Wind);

        /// <summary>The water's clarity now (the map's).</summary>
        private float Clarity => World.Lake.Location.WaterClarity;

        /// <summary>Particle baits that can be thrown in loose (FishingRod.LooseFeed).</summary>
        private static bool LooseFeedable(string id) => id is "maggot" or "corn" or "kasza" or "konopie" or "groch" or "bread" or "ochotka";

        /// <summary>
        /// FishingRod.TickDisturbance: the frightened fish calm down; the angler's steps near the bait frighten them
        /// (more running, wading); once a second the wind's push onto this shore and the bait's season are read.
        /// </summary>
        private void TickConditions(float dt)
        {
            Disturbance.Decay(dt);
            Barometer.Step(Day.LastStepHours, Day.Weather);
            Groundbait.Decay(Day.LastStepHours);
            // loose feed (V; G digs): a handful of particle bait round the float
            if (!_parked && Controls.Down(Act.LooseFeed) && !Blocked && Method == FishingMethod.Float
                && State is RodState.Waiting or RodState.Nibble or RodState.Bite && LooseFeedable(Profile.Bait))
            {
                if (Profile.BaitCount(Profile.Bait) >= 3)
                {
                    for (int i = 0; i < 3; i++)
                        Profile.UseBait();
                    var f = _bobber.position;
                    float spread = Mathf.Min(1f + 0.06f * Distance, 3f);
                    Groundbait.Feed(f.x + (_rng.NextFloat() - 0.5f) * spread, f.z + (_rng.NextFloat() - 0.5f) * spread, 0.7f);
                    Disturbance.Add(0.04f * NoiseMasking);
                    Cue?.Invoke(Core.Audio.OneShot.SmallSplash, 0.4f);
                    Said?.Invoke("Garść zanęty przy spławiku.");
                }
                else
                    Said?.Invoke("Za mało przynęty na zanętę (potrzeba 3).");
            }
            var eye = Player.transform.position;
            float speed = _eyeSeen && dt > 0f ? new Vector2(eye.x - _lastEye.x, eye.z - _lastEye.z).magnitude / dt : 0f;
            _lastEye = eye;
            _eyeSeen = true;
            if (State is RodState.Waiting or RodState.Nibble or RodState.Bite && speed < 12f)
            {
                var bait = _bobber.position;
                float dist = new Vector2(eye.x - bait.x, eye.z - bait.z).magnitude;
                Disturbance.Add(Disturbance.Steps(speed, dist, World.Lake.DepthAt(eye.x, eye.z) > 0.05f, dt) * NoiseMasking);
                // the bait washes out in the water (a dissolving one falls off the hook when spent)
                if (Method != FishingMethod.Spinning && _baitOn)
                {
                    _baitFresh = BaitWear.Step(_baitFresh, Profile.Bait, dt);
                    if (_baitFresh <= 0f && BaitWear.Dissolves(Profile.Bait))
                    {
                        _baitOn = false;
                        Said?.Invoke("Przynęta rozmokła i spadła z haczyka.");
                    }
                }
                _shoreCheck -= dt;
                if (_shoreCheck <= 0f)
                {
                    _shoreCheck = 1f;
                    var wind = new Vector3(0.8f, 0f, 0.6f) * (Day.Wind * 3f);
                    _windShore = WindShore.Exposure(World.Lake.DepthAt, bait.x, bait.z, wind.x, wind.z);
                    _seasonPace = Bait != null ? BaitSeason.Pace((int)Bait.Kind, BaitTemperature) : 1f;
                    _swimLoad = Swim.Load(bait.x, bait.z, Profile.Clock);
                }
            }
            else
            {
                _windShore = 0f;
                _shoreCheck = 0f;
            }
        }

        /// <summary>The tackle in use, for the HUD.</summary>
        public RodData? RodItem => Rod;
        public ReelData? ReelItem => Reel;
        public LineData? LineInUse => LineItem;

        /// <summary>The reel model's root under the seat (FactoryReelPreview hangs the factory reel here).</summary>
        internal Transform ReelModelRoot => _reelModel;

        /// <summary>The factory gear in the hands for the assembly check (AnglerMotion.GearError): the rod model's root, its
        /// id, the reel's Body, Rotor, Crank and Bail and the reel's id; nulls when the gear is not Project Precision's.</summary>
        internal (Transform? Rod, string RodId, Transform? Body, Transform? Rotor, Transform? Crank, Transform? Bail, string ReelId) GearParts =>
            (_rodHandle != null ? _rodHandle.parent : null, _shownRod, _modelledReel ? ModelLibrary.Find(_reelModel, "Body") : null,
             _rotor, _crank, _bail, _shownReel);
        public HookData? HookItem => Hook;
        public BaitData? BaitItem => Bait;

        /// <summary>What the drag holds before it gives line (kg).</summary>
        public float DragKg => DragSetting * (Reel?.DragMax ?? 3f);

        /// <summary>What pulls the line now (kg): the fight's tension, else what the tip carries (BendLoad).</summary>
        public float LoadKg => State == RodState.Fight && Fight != null ? Fight.Tension : BendLoad();

        /// <summary>Line still on the spool (m).</summary>
        public float SpoolLeft => Mathf.Max(0f, SpoolCapacityNow - UsedLine);

        /// <summary>Where a cast at the power held now would land, without wind (m).</summary>
        public float AimDistance => Mathf.Min(Mathf.Lerp(5f, CastReach(), Mathf.Max(CastPower, 0.08f)), ClipOn ? ClipDistance : float.MaxValue);

        /// <summary>A full-power cast's reach with this rod and end tackle (m).</summary>
        private float CastReach()
        {
            float weight = Method == FishingMethod.Bottom ? FeederGrams : Method == FishingMethod.Spinning ? Mathf.Max(Bait?.WeightG ?? 8f, 3f) : FloatRigGrams;
            return (14f + 30f * Mathf.Clamp01(weight / 25f)) * (Rod?.CastMult ?? 1f);
        }

        private RodData? Rod => Tackle.Rod(Profile.Rod);
        private ReelData? Reel => Tackle.Reel(Profile.Reel);
        private LineData? LineItem => Tackle.Line(Profile.Line);

        private ReelData? _capReel;
        private LineData? _capLine;
        private float _capMetres = 100f, _capSize = 2500f;

        /// <summary>
        /// Metres of the mounted line the mounted reel holds filled to the lip (Core.Physics.SpoolCapacity: the spool's
        /// volume by the reel's size over the line's cross-section): a bigger reel holds more, a thicker line fewer metres.
        /// </summary>
        public float SpoolCapacityNow
        {
            get
            {
                var r = Reel;
                var l = LineItem;
                if (r != _capReel || l != _capLine)
                {
                    _capReel = r;
                    _capLine = l;
                    _capSize = r != null ? Core.Physics.SpoolCapacity.SizeFromName(r.DisplayName, r.LineCapacity) : 2500f;
                    _capMetres = Core.Physics.SpoolCapacity.Metres(_capSize, l?.Diameter ?? 0.2f);
                }
                return _capMetres;
            }
        }

        /// <summary>Metres of line of <paramref name="diameterMm"/> this reel holds (for the shop and the gear panel).</summary>
        public static float CapacityFor(ReelData reel, float diameterMm) =>
            Core.Physics.SpoolCapacity.Metres(Core.Physics.SpoolCapacity.SizeFromName(reel.DisplayName, reel.LineCapacity), diameterMm);
        private bool SpinRod => Rod?.Kind == RodKind.Spinning;
        private HookData? Hook => SpinRod ? null : Tackle.Hook(Profile.Hook);
        private BaitData? Bait => Tackle.Bait(Profile.Bait);

        private static Vector3 Flat(Vector3 v) => new(v.x, 0f, v.z);

        private void Start() => InitializeRig();

        private void InitializeRig()
        {
            ReelSpeedSetting = PlayerPrefs.GetFloat("reel_speed", 0.4f);
            BuildRod();
            BuildBobber();
            BuildLine();
            var fish = new GameObject("HookedFish");
            _fish = fish.transform;
            WaterRipples.Track(_fish, 0.18f, 0.03f, 0.45f);
            var built = new GameObject("Built");
            built.transform.SetParent(_fish, false);
            _fishMesh = built.AddComponent<MeshFilter>();
            built.AddComponent<MeshRenderer>().sharedMaterial = Materials.Lit(0.55f, 0.08f);
            fish.SetActive(false);
            ApplyTackle();
            ShowRod(Player.enabled);
        }

        // ------------------------------------------------------------------ visuals
        // The rod is built in the Godot game's RodRig frame (the blank along +Y from the butt at -0.33, the reel seat
        // at 0.1, the blank from 0.25 in ten sections, the reel hanging at -Z), so the user's Meshy rod and reel models
        // (laid in that frame by tools/assets/meshy_rod_split.py) fit as they are. _frame turns it into the camera's
        // rod root: +Y along the rod (+Z), the reel side down.
        internal const float ButtY = -0.33f, BlankStart = 0.25f, SegmentLength = 0.3f;
        internal const float DefaultRodLength = BlankStart - ButtY + 10f * SegmentLength;
        internal static float SectionLength(RodData? rod) =>
            rod != null && float.IsFinite(rod.Length) && rod.Length > BlankStart - ButtY
                ? (rod.Length - BlankStart + ButtY) / 10f
                : SegmentLength;
        private Transform _frame = null!, _procHandle = null!, _rodModel = null!, _reelModel = null!;
        private readonly List<GameObject> _procBlank = new();
        private Transform? _rotor, _crank;

        /// <summary>Where the angler's hands go (AnglerArms): the handle above the seat, the crank's knob.</summary>
        public Transform GripRight { get; private set; } = null!;
        public Transform GripLeft { get; private set; } = null!;
        public bool RodVisible => _rodRoot != null && _rodRoot.gameObject.activeInHierarchy;

        /// <summary>The rod in the hands (its models and the built parts; the line is drawn apart).</summary>
        public Transform? RodRoot => _rodRoot;
        internal int RigRevision { get; private set; }

        /// <summary>The rod's own frame (RodRig's: the rod's and reel's models hang here) and the reel's crank pivot.</summary>
        public Transform? Frame => _frame;

        /// <summary>Where the line leaves the rod (the bent tip the line physics and the float start from).</summary>
        // The factory blank ends on its centreline, beside the actual tip ring.
        private Vector3 LineExit => _modelGuides.Count > 0 ? _modelGuides[^1].position : _tip.position;
        public Vector3? TipPoint => _tip != null ? LineExit : null;

        /// <summary>
        /// The line for a camera that sees another body hold this rod (the player's world body: its own rod where the clip
        /// holds it, while this rod stays where the first-person view frames it): the line inside the rod carried onto that
        /// body's rod frame <paramref name="frame"/>, ending at its tip <paramref name="tip"/>, and the line out from the
        /// tip moved onto that tip, the move fading to nothing at the float. Null: the line as this rod holds it.
        /// </summary>
        public void ShowLineFor(Transform? frame, Vector3? tip, IReadOnlyList<Transform>? guides = null)
        {
            if (frame == null || tip is not { } t || _frame == null || _tip == null)
            {
                _line?.Unwarp();
                _inRodLine?.Unwarp();
                return;
            }
            var map = frame.localToWorldMatrix * _frame.worldToLocalMatrix;
            if (_line != null && _line.gameObject.activeSelf)
            {
                _line.Warp(Matrix4x4.identity, t - LineExit, true);
                _line.ShowFor(false);
            }
            if (_inRodLine != null && _inRodLine.gameObject.activeSelf)
            {
                if (guides is { Count: > 0 } && _inRodReelPoints > 0)
                {
                    // that body's rod bends as its clip bends it (TPP, Codex on 0.22.1: carried over rigidly the line ran
                    // straight from the reel to the tip, centimetres off the bent blank's guides): the reel's points
                    // carried with the rod's frame (the reel does not bend), then that rod's own guides and tip
                    int n = 0;
                    for (int i = 0; i < _inRodReelPoints && n < _inRodTwin.Length - 1; i++)
                        _inRodTwin[n++] = map.MultiplyPoint3x4(_inRod[i]);
                    for (int i = 0; i < guides.Count && n < _inRodTwin.Length - 1; i++)
                        if (guides[i] != null)
                            _inRodTwin[n++] = guides[i].position;
                    if (n == 0 || (_inRodTwin[n-1] - t).sqrMagnitude > 1e-10f) _inRodTwin[n++] = t;
                    _inRodLine.WarpTo(_inRodTwin, n);
                }
                else
                    _inRodLine.Warp(map, t - map.MultiplyPoint3x4(LineExit), false);
                _inRodLine.ShowFor(false);
            }
        }

        // the line inside the rod for another body's rod (ShowLineFor), and how many of LinePath's points are the reel's
        private Vector3[] _inRodTwin = new Vector3[40];
        private int _inRodReelPoints;

        /// <summary>The smoke: the blank bent as by this load (kg) whatever the line does; null = the game's.</summary>
        public float? SmokeLoadKg { get; set; }

        /// <summary>The smoke: the line inside the rod as the camera being drawn sees it, its greatest distance (mm) from
        /// that rod's guides (the game rod's own, or <paramref name="otherGuides"/> while another body's rod is shown);
        /// -1 without the line or guides.</summary>
        public float InRodGuideMissMm(IReadOnlyList<Transform>? otherGuides, bool ownView = false)
        {
            if (_inRodLine == null || !_inRodLine.gameObject.activeSelf)
                return -1f;
            var rings = !ownView && _inRodLine.TwinShown ? otherGuides : (_modelGuides.Count > 0 ? _modelGuides : _guides);
            return rings is { Count: > 0 } ? _inRodLine.WorstMiss(rings, ownView) * 1000f : -1f;
        }

        /// <summary>Where <see cref="ShowLineFor"/> starts the line out of the tip for that body (the trace's T0).</summary>
        public Vector3? LineStartFor(Vector3 tip) => _line != null && _tip != null && _line.Count >= 2
            ? _line.WarpedPoint(0, Matrix4x4.identity, tip - LineExit, true) : null;
        public Transform? CrankPivot => _crank;

        /// <summary>Where the line now drawn for the camera being rendered starts, and whether it is the warped twin (null:
        /// no line out).</summary>
        public (Vector3 Start, bool Twin)? LineShown => _line != null && _line.gameObject.activeSelf ? (_line.ShownStart, _line.TwinShown) : null;

        /// <summary>The cast power now (0-1) and the crank's angle (radians): the smoke.</summary>
        public float CrankAngle => _crankAngle;

        /// <summary>The crank turning: reeled, or finishing its turn after it (FinishTurn).</summary>
        public bool CrankTurning => Reeling || (!float.IsNaN(_crankRest) && _crankAngle < _crankRest - 1e-4f);

        /// <summary>The rod model's holder in the rig frame (the angler's fingers measure the handle's thickness on it).</summary>
        public Transform RodModelRoot => _rodModel;

        /// <summary>Where the reel's foot meets the seat (the angler's fingers lie either side of the stem below it).</summary>
        public Vector3 ReelFootPoint => (_modelledReel ? _reelModel : _builtReel).TransformPoint(ReelMount.FootDatum);

        /// <summary>The straight blank's tip in the rod's frame (butt to tip along +Y).</summary>
        public Vector3 TipRestLocal => new(0f, BlankStart + _section * 10f, 0f);

        private bool _framed;
        private Quaternion _frameTurn = Quaternion.identity;

        /// <summary>The rod held where posed arms put it (GripArms: the camera at the posed figure's eyes) instead of
        /// RigBasePosition/RigRest.</summary>
        public void SetFraming(Vector3 position, Quaternion turn)
        {
            _framed = true;
            _frameTurn = turn;
            _framePos = position;
            if (_rodRoot != null)
            {
                _rodRoot.localPosition = position;
                _rodRoot.localRotation = turn;
            }
        }

        private Vector3 _framePos;

        /// <summary>How far back the rod goes at a full cast (degrees from where it is held): past the upright, over the
        /// right shoulder behind the head (the user: the rod should travel back behind the head as the cast charges
        /// 0-100 %); the hands rise with it towards the shoulder (<see cref="CastHandsUp"/>).</summary>
        /// <summary>Seconds of holding the button to a full cast (Godot: 1.2).</summary>
        public const float ChargeSeconds = 1.2f;

        /// <summary>(0.22.12, the user) only the core of the angler's animation: the cast goes the moment the button is
        /// let go (no waiting for the left hand to open the bail: the bail flips open by itself), and the bail-closing
        /// crank and the drag-knob poses are not played.</summary>
        public const bool CoreAnimations = true;

        private const float CastBack = 135f;   // from the flat rest up past the upright to behind the head (under 180: the release swings it back over the top, not under)
        // from the flat rest up towards the right shoulder, but kept in front of the eyes: version 0.22 took them 46 cm back,
        // behind the camera, and at a full charge the hands and the reel left the frame with the rod (the user's play
        // test: only the lake showed); the rod still goes back over the head
        private static readonly Vector3 CastHandsUp = new(0.06f, 0.08f, 0.02f);

        // the cast's preparation in first person (Dostęp on the first-person bail, 2026-12-14): the rod held where the
        // world body's clip holds it against the body (drawn in to the chest, both hands by the reel, where the index
        // meets the bail 0.3-0.7 mm off), the camera only looking from the eyes; the game's framing elsewhere
        private Transform? _castFrameSource;
        private float _castFrameWeight;
        private Vector3 _ownRootPos;
        private Quaternion _ownRootRot = Quaternion.identity;

        /// <summary>How much the rod now stands in the clip's frame (0..1).</summary>
        public float CastFrameShown => _castFrameSource != null ? _castFrameWeight : 0f;

        /// <summary>The rod's frame taken (by <paramref name="weight"/>) to <paramref name="source"/>'s place and turn (the
        /// first-person body's clip rod), or the game's own framing with null / 0. Applied at once and again after each
        /// frame's own framing, so the order of the scripts does not matter.</summary>
        public void CastFrame(Transform? source, float weight)
        {
            _castFrameSource = source;
            _castFrameWeight = Mathf.Clamp01(weight);
            ApplyCastFrame();
        }

        private void ApplyCastFrame()
        {
            if (_rodRoot == null || _frame == null || _castFrameSource == null || _castFrameWeight <= 0f || _rodRoot.parent is not { } parent)
                return;
            var rot = _castFrameSource.rotation * Quaternion.Inverse(_frame.localRotation);
            var pos = _castFrameSource.position - rot * _frame.localPosition;
            var lp = parent.InverseTransformPoint(pos);
            var lr = Quaternion.Inverse(parent.rotation) * rot;
            _rodRoot.localPosition = Vector3.Lerp(_ownRootPos, lp, _castFrameWeight);
            _rodRoot.localRotation = Quaternion.Slerp(_ownRootRot, lr, _castFrameWeight);
        }

        // ------------------------------------------------------------------ the arm lifting the rod
        // The user on 0.22.2: with the one fixed grip the cast must come from the whole arm, so the wrist does not break.
        // The rod's lift (the cast's charge, the strike, the pump) turns it about the camera's right axis as before, but
        // round the angler's joints instead of round its own root: a little about the wrist, then about the elbow (the
        // forearm swings up), the rest about the shoulder (the whole arm rises), so the hand keeps its bend against the
        // forearm but for the wrist's share. The joints are the right arm's at rest in the camera's frame
        // (AnglerMotion.SetArmRest); the body's arm reaches the hand with its elbow at ArmElbowTarget (the resting elbow
        // turned with the rod). The arm's angle is split LiftElbowShare about the elbow, the rest about the shoulder; the wrist takes at most
        // LiftWristMax degrees (the user on 0.22.2: "przy podniesieniu ręki możesz rozsądkowo dostosować nadgarstek": the
        // lift cocks the wrist from its rest, about 22 deg ulnar, by up to 30 deg, still 12 deg inside the radial limit).
        // In first person the hand must stay in the view (the user on 0.22: at a full charge the hands
        // left the frame and only the lake showed): the arm turns only as far as the hand stays inside the camera's frame
        // (ArmFrameMargin, at least ArmFrameDepth ahead), so a full charge takes the rod back less than CastBack when the
        // frame runs out (ArmLiftShown says how far).
        /// <summary>Degrees the rod is carried up in the fight when not lifted (first person: the hands and the reel higher).</summary>
        private const float FightCarry = 10f;

        /// <summary>The wrist's share of a lift (the rest is the arm's; the wrist takes more only when the frame stops the arm).</summary>
        private const float LiftWristShare = 0.3f;
        private const float LiftElbowShare = 0.6f, LiftWristMax = 30f, ArmFrameMargin = 0.04f, ArmFrameDepth = 0.22f;

        /// <summary>The cast's charge: the whole arm takes the rod back from the shoulder, the wrist keeps its grip and takes
        /// at most this much where the frame stops the arm (Codex's point 16 on 0.22.2, the user: "przy zarzucaniu rusz całą
        /// ręką, to wtedy ten nadgarstek nie będzie się łamał"; the wrist within 60 % of its range: at rest it is ~17 deg
        /// ulnar, radial limit 20, so 8 deg keeps it near the middle). The rod goes back less than CastBack then.</summary>
        private const float CastWristMax = 18f;
        private bool _castLift;
        private Vector3 _armShoulder;
        private bool _armKnown, _armLogged;
        private float _liftShown;

        /// <summary>Where the right elbow goes for the rod's lift now (world; null at rest or without the arm's joints).</summary>
        public Vector3? ArmElbowTarget { get; private set; }
        // Shared camera-space carry offset for the tackle, arms and line.
        internal Vector3 ViewCarry { get; private set; }

        /// <summary>The rod's lift asked for now, degrees (negative = up), as eased; what the arm and the wrist gave it.</summary>
        public float LiftNow => _liftShown;
        public float ArmLiftShown { get; private set; }
        public static float LiftWristLimit => LiftWristMax;

        /// <summary>The right arm's joints at rest (world), from the angler's first-person body; kept in the camera's frame.</summary>
        public void SetArmRest(Vector3 shoulder, Vector3 elbow, Vector3 wrist)
        {
            if (_rodRoot == null || _rodRoot.parent == null || Mathf.Abs(_liftShown) > 0.5f)
                return;
            var p = _rodRoot.parent;
            _armShoulder = p.InverseTransformPoint(shoulder);
            _armElbow = p.InverseTransformPoint(elbow);
            _armWrist = p.InverseTransformPoint(wrist);
            _armKnown = true;
            if (!_armLogged)
            {
                _armLogged = true;
                var cam = p.GetComponent<Camera>();
                Debug.Log($"ARM lift: camera-local shoulder {_armShoulder:F3} elbow {_armElbow:F3} wrist {_armWrist:F3} rod root {_framePos:F3}, fov {(cam != null ? cam.fieldOfView : 0f):0}");
            }
        }

        private Vector3 _armElbow, _armWrist;

        private static Vector3 TurnAbout(Vector3 p, Vector3 about, float deg) => about + Quaternion.AngleAxis(deg, Vector3.right) * (p - about);

        private void ArmLift(float lift)
        {
            var parent = _rodRoot.parent;
            var cam = parent.GetComponent<Camera>();
            var shoulderNow = _armShoulder;
            var restRoot = _framePos;
            float sign = lift < 0f ? -1f : 1f, want = Mathf.Abs(lift);
            // the arm's share: all but the wrist's LiftWristShare of the lift (at most LiftWristMax), but only while the
            // hand stays in view (a small lift went all to the wrist while the wrist could take 30 deg: smoke g)
            float wristMax = _castLift ? CastWristMax : LiftWristMax;
            float WristOf(float arm) => Mathf.Min(want - arm, wristMax);
            Vector3 HandAt(float arm)
            {
                float e = arm * LiftElbowShare * sign, sh = arm * sign - e;
                return TurnAbout(TurnAbout(_armWrist, _armElbow, e), shoulderNow, sh);
            }
            bool Visible(float arm)
            {
                if (cam == null)
                    return true;
                var v = cam.WorldToViewportPoint(parent.TransformPoint(HandAt(arm)));
                return v.z > ArmFrameDepth && v.x > ArmFrameMargin && v.x < 1f - ArmFrameMargin && v.y > ArmFrameMargin && v.y < 1f - ArmFrameMargin;
            }
            // Bring the butt towards the waist while loading. Keep the same total
            // rod angle, sharing the backswing with the wrist.
            float armWant = _castLift ? want - Mathf.Min(want * .43f, CastWristMax) : want - Mathf.Min(want * LiftWristShare, LiftWristMax), arm = armWant;
            if (!(_castLift && CoreAnimations) && !Visible(arm))
            {
                float lo = 0f, hi = arm;
                for (int i = 0; i < 10; i++)
                {
                    float mid = 0.5f * (lo + hi);
                    if (Visible(mid)) lo = mid; else hi = mid;
                }
                arm = lo;
            }
            float wristDeg = WristOf(arm) * sign, elbowDeg = arm * LiftElbowShare * sign, shoulderDeg = arm * sign - elbowDeg;
            float total = wristDeg + elbowDeg + shoulderDeg;
            var root = TurnAbout(TurnAbout(TurnAbout(restRoot, _armWrist, wristDeg), _armElbow, elbowDeg), shoulderNow, shoulderDeg);
            Vector3 elbow = TurnAbout(_armElbow, shoulderNow, shoulderDeg);
            if (_castLift && CoreAnimations)
            {
                // Over the casting shoulder. The lower hand travels away from the
                // chest as the rod stands up, then pulls back as the top hand drives.
                // One continuous path instead of blending a rotating elbow arc
                // with a second moving target at the wrist limit.
                float u = Mathf.Clamp01(-total / 94f);
                float back = u * (.75f + .25f * u * (3f - 2f * u));
                float arc = 4f * back * (1f - back);
                root = restRoot + new Vector3(.026f, .185f, -.136f) * back
                    + new Vector3(-.012f, -.018f, -.009f) * arc;
                elbow = _armElbow + new Vector3(.08f, -.06f, -.06f) * back;
            }
            _rodRoot.localPosition = root;
            _rodRoot.localRotation = Quaternion.AngleAxis(total, Vector3.right) * _frameTurn;
            ArmLiftShown = total;
            ArmElbowTarget = Mathf.Abs(total) > 0.05f ? parent.TransformPoint(elbow) : null;
        }

        private Quaternion RestTurn(float lift) => _framed ? Quaternion.Euler(lift, 0f, 0f) * _frameTurn : RigRest(lift);
        private string _shownRod = "", _shownReel = "", _shownRodItem = "", _shownReelItem = "";

        /// <summary>The rod's and the reel's model ids now shown ("" while the built ones show).</summary>
        public string ShownRodId => _shownRod;

        /// <summary>The player's rod and reel models and their scale (the smoke's proportion check).</summary>
        public string GearReport()
        {
            static string S(Transform? t) => t != null ? $"{t.lossyScale.x:0.000}/{t.lossyScale.y:0.000}/{t.lossyScale.z:0.000}" : "none";
            var reel = AnglerMotion.SizeIn(_reelModel, _reelModel);
            Transform? seg = null;
            foreach (Transform c in _segments[0])
                if (c.name.StartsWith("Model"))
                    seg = c;
            return $"player rod {_shownRod} scale {S(_rodModel)} (section 0 {S(seg)}, {_section * 1000f:0} mm a section), " +
                $"reel {_shownReel} scale {S(_reelModel)}, {reel.x:0} x {reel.y:0} x {reel.z:0} mm (across x along x down)";
        }
        public string ShownReelId => _shownReel;

        /// <summary>
        /// The framing of the user's reference (a Russian Fishing 4 clip): the rod comes in from the lower right, the
        /// handle under the right forearm, and rises steeply towards the middle; the reel hangs under it, a little to the
        /// left, its crank reached by the left hand from the lower left. The rig 11 cm right of the eyes, 20 cm below and
        /// 30 cm ahead, the blank 38 degrees up and turned 12 degrees in, rolled 12 degrees.
        /// </summary>
        private static readonly Vector3 RigBasePosition = new(0.11f, -0.2f, 0.3f);
        private const float RigPitch = -38f, RigYaw = -12f, RigRoll = -12f;

        /// <summary>The rig's rest turn, pitched further up by <paramref name="lift"/> degrees (negative = up).</summary>
        private static Quaternion RigRest(float lift) => Quaternion.Euler(RigPitch + lift, RigYaw, 0f) * Quaternion.AngleAxis(RigRoll, Vector3.forward);

        private void BuildRod()
        {
            var root = new GameObject("Rod").transform;
            root.SetParent(Player.Camera.transform, false);
            root.localPosition = RigBasePosition;
            root.localRotation = RigRest(0f);
            _rodRoot = root;
            _frame = new GameObject("RigFrame").transform;
            _frame.SetParent(root, false);
            _frame.localRotation = Quaternion.AngleAxis(180f, new Vector3(0f, 1f, 1f).normalized);
            var mat = Materials.Lit(0.6f, 0.05f);
            var cork = Col.Lin(0.62f, 0.5f, 0.34f);
            var dark = Col.Lin(0.12f, 0.12f, 0.13f);
            var metal = Col.Lin(0.55f, 0.56f, 0.58f);
            // built handle and reel (used without the models)
            var handle = new MeshKit();
            handle.Tube(new Vector3(0, ButtY, 0), new Vector3(0, BlankStart, 0), 0.016f, 0.0135f, 10, cork, cork, true);
            _procHandle = new GameObject("ProcHandle").transform;
            _procHandle.SetParent(_frame, false);
            Part(_procHandle, "Handle", handle.ToMesh("Handle"), mat);
            _reelMount = new ReelMount(_frame);
            BuildReel(mat, dark, metal);
            _rodModel = new GameObject("RodModel").transform;
            _rodModel.SetParent(_frame, false);
            _reelModel = new GameObject("ReelModel").transform;
            _reelMount.Attach(_reelModel, 1f);
            // the blank in ten sections that bend
            Transform parent = _frame;
            var blank = Col.Lin(0.18f, 0.1f, 0.08f);
            for (int i = 0; i < 10; i++)
            {
                var s = new GameObject($"Seg{i}").transform;
                s.SetParent(parent, false);
                s.localPosition = new Vector3(0, i == 0 ? BlankStart : SegmentLength, 0);
                var k = new MeshKit();
                float r0 = Mathf.Lerp(0.0105f, 0.0022f, i / 10f), r1 = Mathf.Lerp(0.0105f, 0.0022f, (i + 1) / 10f);
                k.Tube(Vector3.zero, new Vector3(0, SegmentLength, 0), r0, r1, 6, blank, blank, i == 9);
                k.Tube(new Vector3(0, SegmentLength - 0.01f, -r1), new Vector3(0, SegmentLength - 0.01f, -r1 - 0.015f), 0.0015f, 0.0015f, 4, metal, metal);
                // the guide's ring: the line runs through its middle (RodRig's LineGuide<i>), bending with the section
                float ring = Mathf.Lerp(0.009f, 0.0025f, i / 9f);
                k.Tube(new Vector3(-ring, SegmentLength - 0.01f, -r1 - 0.015f - ring), new Vector3(ring, SegmentLength - 0.01f, -r1 - 0.015f - ring), 0.0009f, 0.0009f, 4, metal, metal);
                var guide = new GameObject($"LineGuide{i}").transform;
                guide.SetParent(s, false);
                guide.localPosition = new Vector3(0f, SegmentLength - 0.01f, -r1 - 0.015f - ring);
                _guides.Add(guide);
                var proc = new GameObject("Proc");
                proc.transform.SetParent(s, false);
                Part(proc.transform, "Blank", k.ToMesh("Blank"), mat);
                _procBlank.Add(proc);
                _segments.Add(s);
                parent = s;
            }
            var tip = new GameObject("Tip").transform;
            tip.SetParent(parent, false);
            tip.localPosition = new Vector3(0, SegmentLength, 0);
            _tip = tip;
            GripRight = new GameObject("GripRight").transform;
            GripRight.SetParent(_frame, false);
            GripRight.localPosition = new Vector3(0f, 0.03f, 0.03f);
            GripLeft = new GameObject("GripLeft").transform;
            GripLeft.SetParent(_frame, false);
            GripLeft.localPosition = new Vector3(0f, -0.2f, 0.02f);
        }

        /// <summary>
        /// The built fixed-spool reel (without a model): foot and stem under the seat, the body, the spool with its wound
        /// line (shrinking as line goes out), the rotor carrying the wire bail (open for the cast) and the crank on the left.
        /// </summary>
        private void BuildReel(Material mat, Color dark, Color metal)
        {
            _builtReel = new GameObject("BuiltReel").transform;
            _reelMount.Attach(_builtReel, 1f);
            var body = new MeshKit();
            body.Tube(new Vector3(0, 0.1f, -0.016f), new Vector3(0, 0.1f, -0.065f), 0.005f, 0.005f, 6, dark, dark);
            body.Box(new Vector3(0, 0.1f, -0.014f), new Vector3(0.012f, 0.05f, 0.004f), Quaternion.identity, dark);
            body.Blob(new Vector3(0, 0.096f, -0.088f), new Vector3(0.028f, 0.034f, 0.03f), 1, 0f, dark, dark * 0.7f, true, 1);
            body.Tube(new Vector3(0, 0.155f, -0.088f), new Vector3(0, 0.168f, -0.088f), 0.026f, 0.026f, 14, metal, metal, true);   // spool lip
            body.Tube(new Vector3(0, 0.168f, -0.088f), new Vector3(0, 0.18f, -0.088f), 0.012f, 0.009f, 10, dark, dark, true);     // drag knob
            Part(_builtReel, "Body", body.ToMesh("ReelBody"), mat);
            // the wound line: a cylinder about the spool's axis, scaled by the spool's fill
            _builtSpoolLine = new GameObject("SpoolLine").transform;
            _builtSpoolLine.SetParent(_builtReel, false);
            _builtSpoolLine.localPosition = new Vector3(0f, 0f, -0.088f);
            _builtSpoolLine.gameObject.AddComponent<MeshFilter>().sharedMesh = WoundLine(0.023f, 0.128f, 0.155f);
            _builtSpoolRenderer = _builtSpoolLine.gameObject.AddComponent<MeshRenderer>();
            _builtSpoolRenderer.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
            // the rotor turns about the spool's axis; the bail (a half ring on two pivots) on it
            _builtRotor = new GameObject("Rotor").transform;
            _builtRotor.SetParent(_builtReel, false);
            _builtRotor.localPosition = new Vector3(0f, 0.12f, -0.088f);
            var rotor = new MeshKit();
            rotor.Tube(new Vector3(0, 0f, 0), new Vector3(0, 0.012f, 0), 0.027f, 0.029f, 14, dark, dark, true);
            rotor.Box(new Vector3(0.028f, 0.02f, 0), new Vector3(0.006f, 0.03f, 0.01f), Quaternion.identity, dark);
            rotor.Box(new Vector3(-0.028f, 0.02f, 0), new Vector3(0.006f, 0.03f, 0.01f), Quaternion.identity, dark);
            Part(_builtRotor, "Cup", rotor.ToMesh("Rotor"), mat);
            _builtBail = new GameObject("Bail").transform;
            _builtBail.SetParent(_builtRotor, false);
            _builtBail.localPosition = new Vector3(0f, 0.034f, 0f);
            var bail = new MeshKit();
            for (int i = 0; i < 12; i++)
            {
                float a0 = i / 12f * Mathf.PI, a1 = (i + 1) / 12f * Mathf.PI;
                var p0 = new Vector3(Mathf.Cos(a0) * 0.03f, 0.012f, Mathf.Sin(a0) * 0.03f);
                var p1 = new Vector3(Mathf.Cos(a1) * 0.03f, 0.012f, Mathf.Sin(a1) * 0.03f);
                bail.Tube(p0, p1, 0.0012f, 0.0012f, 4, metal, metal);
            }
            Part(_builtBail, "Wire", bail.ToMesh("Bail"), mat);
            // the crank on the left: its arm and knob turn about the hub
            _builtCrank = new GameObject("Crank").transform;
            _builtCrank.SetParent(_builtReel, false);
            _builtCrank.localPosition = new Vector3(0.03f, 0.09f, -0.088f);
            var crank = new MeshKit();
            crank.Tube(Vector3.zero, new Vector3(0.025f, 0f, 0f), 0.004f, 0.004f, 6, metal, metal, true);
            crank.Tube(new Vector3(0.025f, 0f, 0f), new Vector3(0.025f, -0.04f, 0f), 0.003f, 0.003f, 6, metal, metal, true);
            crank.Tube(new Vector3(0.025f, -0.04f, 0f), new Vector3(0.05f, -0.04f, 0f), 0.006f, 0.005f, 8, dark, dark, true);
            Part(_builtCrank, "Arm", crank.ToMesh("Crank"), mat);
            _builtLineExit = new GameObject("LineExit").transform;
            _builtLineExit.SetParent(_builtReel, false);
            _builtLineExit.localPosition = new Vector3(0f, 0.157f, -0.088f + 0.024f);
        }

        /// <summary>
        /// Shows the rod's and reel's Meshy models (RodData.Model / ReelData.Model, default the series' look) on the
        /// built frame: the handle and each blank section on its joint (scaled to the rod's length), the reel under the
        /// seat with its rotor and crank turning while reeling. Without the models the built rod stays.
        /// </summary>
        private void ShowModels(RodData? rod, ReelData? reel, LineData? line)
        {
            // the item's own factory model; an item on a Meshy model (an old save's retired reel) shows the angler's
            // factory pair; a factory model missing on disk gives way to the pair or a Meshy model (ShownGear)
            string rodId = ShownGear.Rod(rod);
            string reelId = ShownGear.Reel(reel);
            bool factoryRod = FactoryRod.Is(rodId);
            // a factory rod's sections are real length (its json); the Meshy rods' are stretched to the item's length
            float section = factoryRod && FactoryRod.Section(rodId) is { } realSection ? realSection : SectionLength(rod);
            float k = section / SegmentLength;
            for (int i = 0; i < _segments.Count; i++)
                if (i > 0)
                    _segments[i].localPosition = new Vector3(0f, section, 0f);
            _tip.localPosition = new Vector3(0f, section, 0f);
            _section = section;
            _buttY = factoryRod && FactoryRod.ButtY(rodId) is { } butt ? butt : ButtY;
            for (int i = 0; i < _guides.Count; i++)
            {
                var g = _guides[i].localPosition;
                _guides[i].localPosition = new Vector3(g.x, (SegmentLength - 0.01f) * k, g.z);
                _procBlank[i].transform.localScale = new Vector3(1f, k, 1f);
            }
            // a new item on the same model has its own finish: the model is made again
            if (rodId != _shownRod || (rod?.ItemId ?? "") != _shownRodItem)
            {
                RigRevision++;
                _shownRod = rodId;
                _shownRodItem = rod?.ItemId ?? "";
                foreach (Transform c in _rodModel)
                    Destroy(c.gameObject);
                _rodHandle = null;
                _modelGuides.Clear();
                for (int i = 0; i < _segments.Count; i++)
                    foreach (Transform c in _segments[i])
                        if (c.name.StartsWith("Model"))
                            Destroy(c.gameObject);
                var model = ModelLibrary.Spawn(rodId, _rodModel);
                bool ok = model != null;
                // only the tackle in use is loaded: a rod bought or taken from the shop loads now and shows when ready
                if (model == null && !ModelLibrary.Settled(rodId))
                {
                    ModelLibrary.Start(rodId);
                    _waitRod = rodId;
                }
                if (model != null)
                {
                    _rodHandle = ModelLibrary.Find(model.transform, "Handle");
                    // the rod's own finish and real guides (TackleLook); the series' tint only if the model can't be read;
                    // a factory rod keeps its materials and names its guides' line points
                    var rings = factoryRod ? FactoryRod.Guides(model.transform) : TackleLook.DressRod(model, rodId, rod);
                    if (rings == null && rod != null)
                        Finish(model, new Color(rod.ModelTint.R, rod.ModelTint.G, rod.ModelTint.B));
                    for (int i = 0; i < _segments.Count; i++)
                        if (ModelLibrary.Find(model.transform, $"Seg{i}") is { } seg)
                        {
                            seg.SetParent(_segments[i], false);
                            seg.localPosition = Vector3.zero;
                            seg.localRotation = Quaternion.identity;
                            seg.name = "Model" + i;
                        }
                    foreach (var r in model.GetComponentsInChildren<Renderer>())
                        r.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
                    if (rings != null)
                        _modelGuides.AddRange(rings);
                    else
                        FindModelGuides();
                }
                _procHandle.gameObject.SetActive(!ok);
                foreach (var p in _procBlank)
                    p.SetActive(!ok);
                // remembered only once shown: a model still loading (the first ApplyTackle runs before the preload ends)
                // is tried again on the next call, else the built rod stayed for good
                if (!ok)
                    _shownRod = "";
            }
            for (int i = 0; i < _segments.Count; i++)
                foreach (Transform c in _segments[i])
                    if (c.name.StartsWith("Model"))
                    {
                        if (FactoryRod.Is(_shownRod))
                            c.localScale = Vector3.one;
                        else
                            TackleLook.FitLength(c, section, i == _segments.Count - 1);
                    }
            if (reelId != _shownReel || (reel?.ItemId ?? "") != _shownReelItem)
            {
                RigRevision++;
                _shownReel = reelId;
                _shownReelItem = reel?.ItemId ?? "";
                GripLeft.SetParent(_frame, false);
                GripLeft.localPosition = new Vector3(0f, -0.2f, 0.02f);
                foreach (Transform c in _reelModel)
                    Destroy(c.gameObject);
                _rotor = _crank = _bail = _spoolLine = _lineExit = _spoolMover = _dragKnob = null;
                _spoolRenderer = null;
                _spoolStroke = 0f;
                _spoolBand = Vector2.zero;
                var model = ModelLibrary.Spawn(reelId, _reelModel);
                _modelledReel = false;
                if (model == null && !ModelLibrary.Settled(reelId))
                {
                    ModelLibrary.Start(reelId);
                    _waitReel = reelId;
                    _shownReel = "";   // tried again once loaded
                }
                // The reel scales about the point where its foot meets the seat.
                // the item's scale belongs to its own model: the factory gear put in its place is at its real size
                float reelScale = !FactoryReel.Is(reelId) && reel != null && reel.ModelScale > 0.1f && reel.Model == reelId ? reel.ModelScale : 1f;
                _reelMount.Attach(_reelModel, reelScale);
                _mountFoot = ReelMount.BuiltFoot;
                _mountScale = 1f;
                if (model != null)
                    TackleLook.DressTextured(model, reel != null ? new Color(reel.ModelTint.R, reel.ModelTint.G, reel.ModelTint.B) : Color.white);
                if (model != null)
                {
                    foreach (var r in model.GetComponentsInChildren<Renderer>())
                        r.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
                    var frames = FactoryReel.Is(reelId) ? null
                        : ModelLibrary.Json(reelId) is { } json ? JsonUtility.FromJson<ReelFrame>(json) : null;
                    if (FactoryReel.Is(reelId))
                    {
                        // Project Precision: the reel at its real size with its own pivots (FactoryReel)
                        var rig = FactoryReel.Assemble(model.transform, reelId, line);
                        _modelledReel = rig.Rotor != null && rig.Crank != null;
                        _mountFoot = (-rig.FootHalf, rig.FootHalf);
                        _mountScale = reelScale;
                        (_rotor, _crank, _bail) = (rig.Rotor, rig.Crank, rig.Bail);
                        _bailAxis = rig.BailAxis;
                        (_spoolLine, _spoolRenderer, _spoolMover) = (rig.SpoolLine, rig.SpoolRenderer, rig.SpoolMove);
                        _spoolMoverRot = Quaternion.identity;
                        _rotorLocal = Vector3.zero;
                        _spoolStroke = rig.Stroke;
                        _spoolBand = rig.Band;
                        _lineExit = rig.LineExit;
                        if (_crank != null)
                        {
                            GripLeft.SetParent(_crank, false);
                            GripLeft.localPosition = KnobCentre(_crank) ?? rig.Knob;
                            Debug.Log($"REEL knob {reelId}: {GripLeft.localPosition} (pivot {rig.Knob})");
                        }
                    }
                    else if (frames != null && frames.rotor is { Length: 3 } && frames.hub is { Length: 3 })
                    {
                        _modelledReel = true;
                        _mountFoot = ReelMount.Foot(model.transform);
                        _mountScale = reelScale;
                        // the moving parts are stored in their own pivots' frames (meshy_rod_split.py): each goes to its pivot
                        (_rotor, _crank, _bail) = AssembleReel(model.transform, frames);
                        _dragKnob = ModelLibrary.Find(model.transform, "DragKnob");
                        _bailAxis = frames.bail_axis is { Length: 3 } ? M(frames.bail_axis).normalized : Vector3.right;
                        // the wound line cut out of the body, shrinking towards the spool's axis as line goes out
                        var rotorAt = M(frames.rotor);
                        // this size's own shape of the series' model (ReelSizes): the spool, the rotor, the crank
                        var shape = ReelSizes.Of(reel);
                        float shellRadius;
                        (_spoolLine, _spoolRenderer, shellRadius) = DressSpool(model.transform, reelId, rotorAt, line, shape);
                        _bailAxis = ReelSizes.Apply(model.transform, shape, rotorAt, _bailAxis);
                        ReelSeams.Seal(model.transform, _spoolLine, SmokeSpoolStroke(reelId) * shape.Axial);
                        if (!shape.Identity)
                            Debug.Log($"REEL size {reel?.DisplayName}: {shape}");
                        _spoolMover = _spoolLine != null ? _spoolLine.parent : null;
                        if (_spoolMover != null && _spoolMover.name != "SpoolMove") _spoolMover = null;
                        _spoolMoverRot = _spoolMover != null ? _spoolMover.localRotation : Quaternion.identity;
                        _rotorLocal = rotorAt;
                        if (_spoolRenderer != null)
                        {
                            var bounds = _spoolRenderer.GetComponent<MeshFilter>().sharedMesh.bounds;
                            _spoolBand = new Vector2(bounds.min.y, bounds.max.y);
                            var band = SpoolShells[reelId];
                            _spoolStroke = Mathf.Max(0f, band.Y1 - band.Y0) * 0.5f * shape.Axial;
                        }
                        _lineExit = new GameObject("LineExit").transform;
                        _lineExit.SetParent(model.transform, false);
                        _lineExit.localPosition = rotorAt + new Vector3(0f, shape.AlongAxis(0.045f), shellRadius > 0f ? shellRadius : 0.028f);
                        if (_crank != null)
                        {
                            // the knob: out from the hub along the crank's axis, the arm's length down
                            GripLeft.SetParent(_crank, false);
                            GripLeft.localPosition = new Vector3(-frames.knob_out, -frames.arm, 0f);
                            // the knob as modelled: the json's arm/knob_out put the hand's point a turn's fraction
                            // away from the drawn knob on some reels, so the left hand ran round out of step with it
                            if (KnobCentre(_crank) is { } knobAt)
                            {
                                Debug.Log($"REEL knob {reelId}: json {GripLeft.localPosition} -> modelled {knobAt}");
                                GripLeft.localPosition = knobAt;
                            }
                        }
                    }
                }
                _builtReel.gameObject.SetActive(!_modelledReel);
                if (!_modelledReel)
                {
                    if (model != null)
                        Destroy(model);
                    GripLeft.SetParent(_builtCrank, false);
                    GripLeft.localPosition = new Vector3(0.05f, -0.04f, 0f);
                    _shownReel = "";   // tried again once the model has loaded
                }
                _spoolFill = -1f;
                TurnSigns();
                SetCrank(_crankAngle);
                SetBail(_bailOpen);
            }
            _reelMount.Fit(_rodHandle != null ? _rodHandle : _procHandle, _shownRod, _mountFoot, _mountScale,
                FactoryRod.ReelMount(_shownRod));
        }

        /// <summary>A model's finish: each of its materials (copied for this model) multiplied by the tint.</summary>
        private static void Finish(GameObject model, Color tint)
        {
            if (Mathf.Abs(tint.r - 1f) + Mathf.Abs(tint.g - 1f) + Mathf.Abs(tint.b - 1f) < 0.01f)
                return;
            foreach (var r in model.GetComponentsInChildren<Renderer>(true))
            {
                var mats = r.materials;          // instances: the shared model's materials stay as they are
                foreach (var m in mats)
                    foreach (var prop in new[] { "baseColorFactor", "_BaseColor", "_Color" })
                        if (m.HasProperty(prop))
                        {
                            m.SetColor(prop, m.GetColor(prop) * tint);
                            break;
                        }
                r.materials = mats;
            }
        }

        [Serializable]
        internal sealed class ReelFrame
        {
            public float[]? hub;
            public float[]? rotor;
            public float[]? bail_pivot;
            public float[]? bail_axis;
            public float[]? body;
            public float arm = 0.036f;
            public float knob_out = -0.049f;
        }

        /// <summary>A point of the reel's json (the Godot rig's frame) in the imported model's frame (glTF x mirrored).</summary>
        private static Vector3 M(float[] a) => new(-a[0], a[1], a[2]);

        /// <summary>The crank's knob in the crank's frame (it turns about its X axis): the middle of the crank's
        /// vertices furthest out from the axis.</summary>
        private static Vector3? KnobCentre(Transform crank)
        {
            var points = new List<Vector3>();
            foreach (var mf in crank.GetComponentsInChildren<MeshFilter>())
            {
                if (mf.sharedMesh is not { isReadable: true } mesh)
                    continue;
                var m = crank.worldToLocalMatrix * mf.transform.localToWorldMatrix;
                foreach (var v in mesh.vertices)
                    points.Add(m.MultiplyPoint3x4(v));
            }
            if (points.Count == 0)
                return null;
            float far = 0f;
            foreach (var p in points)
                far = Mathf.Max(far, p.y * p.y + p.z * p.z);
            if (far < 0.01f * 0.01f)
                return null;
            var sum = Vector3.zero;
            int n = 0;
            float edge = far * 0.8f * 0.8f;
            foreach (var p in points)
                if (p.y * p.y + p.z * p.z >= edge)
                {
                    sum += p;
                    n++;
                }
            return n > 0 ? sum / n : null;
        }

        internal static (Transform? Rotor, Transform? Crank, Transform? Bail) AssembleReel(Transform model, ReelFrame frames)
        {
            var rotor = frames.rotor is { Length: 3 } ? Pivot(model, model, "Rotor", M(frames.rotor)) : null;
            var crank = frames.hub is { Length: 3 } ? Pivot(model, model, "Crank", M(frames.hub)) : null;
            var bail = rotor != null && frames.bail_pivot is { Length: 3 }
                ? Pivot(model, rotor, "Bail", M(frames.bail_pivot)) : null;
            return (rotor, crank, bail);
        }

        /// <summary>
        /// A pivot for a reel part whose mesh is stored in its own frame (meshy_rod_split.py: the rotor about the spool's
        /// axis, the crank about its hub, the bail about its two ends in the rotor's frame): the pivot sits at
        /// <paramref name="at"/> under <paramref name="parent"/> and carries the part at its origin.
        /// </summary>
        private static Transform? Pivot(Transform model, Transform parent, string part, Vector3 at)
        {
            if (ModelLibrary.Find(model, part) is not { } t)
                return null;
            var pivot = new GameObject(part + "Pivot").transform;
            pivot.SetParent(parent, false);
            pivot.localPosition = at;
            t.SetParent(pivot, false);
            t.localPosition = Vector3.zero;
            t.localRotation = Quaternion.identity;
            return pivot;
        }

        private MeshRenderer? _spoolRenderer;
        private Transform? _spoolMover;
        private Quaternion _spoolMoverRot = Quaternion.identity;
        private float _spoolTurn;

        /// <summary>Clicks of the drag's ratchet a turn of the spool.</summary>
        public const float DragTeeth = 16f;

        /// <summary>The drag's clicks a second now: the spool's turns as the drag pays out line, times its ratchet's teeth.</summary>
        public float DragClicks { get; private set; }

        /// <summary>The wound line's radius now (m): the size's full winding times rho(l)'s share.</summary>
        public float SpoolRadiusNow => Core.Physics.SpoolCapacity.Spool(_capSize).R * 0.001f * WoundRadius(_spoolFill < 0f ? 1f : _spoolFill);

        /// <summary>For the smoke test: the spool's turn (radians) from the drag paying out line.</summary>
        internal float SmokeSpoolTurn => _spoolTurn;

        /// <summary>
        /// The spool: up and down with the crank (the oscillation) and turned about its axis by the line the drag pays out
        /// (a model's spool turns in its mover about the rotor's axis; the built one's wound line about its own).
        /// </summary>
        private void PlaceSpool()
        {
            var turn = Quaternion.AngleAxis(-_rotorSign * _spoolTurn * Mathf.Rad2Deg, Vector3.up);
            if (_spoolMover != null)
            {
                var c = Vector3.Scale(_spoolMover.localScale, new Vector3(_rotorLocal.x, 0f, _rotorLocal.z));
                _spoolMover.localRotation = _spoolMoverRot * turn;
                _spoolMover.localPosition = new Vector3(0f, SpoolStroke * Mathf.Sin(_crankAngle), 0f) + _spoolMoverRot * (c - turn * c);
            }
            if (_builtSpoolLine != null)
                _builtSpoolLine.localRotation = Quaternion.AngleAxis(-_builtRotorSign * _spoolTurn * Mathf.Rad2Deg, Vector3.up);
        }
        private Vector3 _rotorLocal;
        private Vector2 _spoolBand;
        private float _spoolStroke;

        /// <summary>The spool's stroke: in and out once per crank turn over most of the wound band, so the roller lays
        /// the line over the spool's whole width (a real spinning reel's oscillation).</summary>
        private float SpoolStroke => _spoolStroke;

        /// <summary>
        /// The reel's wound line: Meshy's painted line cut out of the body (SpoolShell) and in its place a clean
        /// cylinder of line turns (FS/Tackle mode 10) in the line's colour, slightly rounded at the spool's lips,
        /// under a node that shrinks towards the spool's axis as line goes out. Returns that node, its renderer and the
        /// wound line's radius (0 when the model has no line to cut).
        /// </summary>
        internal static (Transform? Spool, MeshRenderer? Renderer, float Radius) DressSpool(Transform model, string reelId, Vector3 rotorAt, LineData? line,
            ReelSizes.Shape? size = null)
        {
            var shape = size ?? ReelSizes.Same;
            if (ModelLibrary.Find(model, "Body") is not { } bodyNode || bodyNode.GetComponent<MeshFilter>() is not { } mf || mf.sharedMesh == null)
                return (null, null, 0f);
            var (rest, shell, radius, y0, y1) = SpoolShell(reelId, mf.sharedMesh, rotorAt);
            if (shell == null)
                return (null, null, 0f);
            float rear = TrimRotorWinding(model, reelId, radius, y0 - rotorAt.y, y1 - rotorAt.y);
            var (body, spoolPart) = SplitSpool(reelId, rest, rotorAt, radius, y0);
            mf.sharedMesh = body;
            var mover = new GameObject("SpoolMove").transform;
            mover.SetParent(bodyNode.parent, false);
            mover.localPosition = bodyNode.localPosition;
            mover.localRotation = bodyNode.localRotation;
            mover.localScale = bodyNode.localScale;
            if (spoolPart != null)
            {
                var part = new GameObject("Spool");
                part.transform.SetParent(mover, false);
                part.AddComponent<MeshFilter>().sharedMesh = spoolPart;
                var pr = part.AddComponent<MeshRenderer>();
                pr.sharedMaterials = bodyNode.GetComponent<MeshRenderer>().sharedMaterials;
                pr.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
            }
            var spool = new GameObject("SpoolLine").transform;
            spool.SetParent(mover, false);
            spool.localPosition = new Vector3(rotorAt.x, 0f, rotorAt.z);
            var go = new GameObject("Shell");
            go.transform.SetParent(spool, false);
            // found on the modelled spool, wound on this size's (ReelSizes reshapes the rest after this)
            radius *= shape.Radial;
            float from = rotorAt.y + shape.AlongAxis(rear + 0.0006f), to = rotorAt.y + shape.AlongAxis(y1 - 0.0006f - rotorAt.y);
            go.AddComponent<MeshFilter>().sharedMesh = WoundLine(radius, from, to);
            var sr = go.AddComponent<MeshRenderer>();
            sr.sharedMaterial = SpoolMaterial(line);
            sr.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
            return (spool, sr, radius);
        }

        /// <summary>Wound line uses the equipped line's colour, diameter (mm to metres) and material.</summary>
        internal static Material SpoolMaterial(LineData? line) =>
            TackleLook.Proc(10, LineColour(line?.LineColor ?? DefaultLineColour), 0.43f, 0f, 0f,
                pitch: Mathf.Max(line?.Diameter ?? 0.25f, 0.06f) * 0.001f, braid: line?.Kind == LineKind.Braid,
                fluoro: line?.Kind == LineKind.Fluoro);

        private static readonly Dictionary<string, Mesh> TrimmedRotors = new();

        /// <summary>The rear of the painted winding ended up in the rotor during the source asset split.
        /// The limits below are the rear lip measured along each rotor model's local axis, in metres.</summary>
        private static float TrimRotorWinding(Transform model, string id, float radius, float rearOnBody, float frontOnBody)
        {
            float rear = id switch
            {
                "reels/small_hokuto" or "reels/small_fjordline" => 0.018f,
                "reels/baitrunner_fjordline" => 0.038f,
                "reels/baitrunner_kaminari" => 0.021f,
                "reels/big_ironwood" => 0.022f,
                "reels/medium_hokuto" => 0.030f,
                _ => rearOnBody,
            };
            // This model also has an outer copy of the front of the winding in its rotor mesh.
            bool overlapsBand = id == "reels/medium_hokuto";
            if (rear >= rearOnBody && !overlapsBand || ModelLibrary.Find(model, "Rotor") is not { } rotor ||
                rotor.GetComponent<MeshFilter>() is not { } filter || filter.sharedMesh == null)
                return rearOnBody;
            float end = overlapsBand ? frontOnBody + 0.001f : rearOnBody + 0.002f;
            if (!TrimmedRotors.TryGetValue(id, out var trimmed))
            {
                var mesh = filter.sharedMesh;
                trimmed = Instantiate(mesh);
                var vertices = mesh.vertices;
                float outer = overlapsBand ? 0.036f : radius + 0.0017f;
                float cutoff = outer * outer;
                for (int i = 0; i < mesh.subMeshCount; i++)
                {
                    int[] triangles = mesh.GetTriangles(i);
                    var kept = new List<int>(triangles.Length);
                    for (int t = 0; t < triangles.Length; t += 3)
                    {
                        var c = (vertices[triangles[t]] + vertices[triangles[t + 1]] + vertices[triangles[t + 2]]) / 3f;
                        float radial = c.x * c.x + c.z * c.z;
                        if (c.y >= rear && c.y < end && radial > 0.000144f && radial < cutoff)
                            continue;
                        kept.Add(triangles[t]);
                        kept.Add(triangles[t + 1]);
                        kept.Add(triangles[t + 2]);
                    }
                    trimmed.SetTriangles(kept, i);
                }
                TrimmedRotors.Add(id, trimmed);
            }
            filter.sharedMesh = trimmed;
            return rear;
        }

        private static readonly Dictionary<string, (Mesh Body, Mesh? Spool)> SpoolSplits = new();

        /// <summary>
        /// The spool cut off the reel's body (it moves along its axis as the crank turns): every triangle in front of the
        /// wound line's rear edge (less 3 mm) within the spool's lips' radius (the line's radius + 12 mm) about the rotor's
        /// axis; the gearbox, the stem and the foot lie behind it or further out.
        /// </summary>
        private static (Mesh Body, Mesh? Spool) SplitSpool(string id, Mesh body, Vector3 rotor, float radius, float y0)
        {
            if (SpoolSplits.TryGetValue(id, out var done))
                return done;
            var verts = body.vertices;
            var rest = Instantiate(body);
            var spool = Instantiate(body);
            int count = 0;
            for (int si = 0; si < body.subMeshCount; si++)
            {
                var index = body.GetTriangles(si);
                var keep = new List<int>(index.Length);
                var cut = new List<int>();
                for (int t = 0; t + 2 < index.Length; t += 3)
                {
                    var c = (verts[index[t]] + verts[index[t + 1]] + verts[index[t + 2]]) / 3f;
                    float r = new Vector2(c.x - rotor.x, c.z - rotor.z).magnitude;
                    bool part = c.y > y0 - 0.003f && r < radius + 0.012f;
                    var into = part ? cut : keep;
                    into.Add(index[t]); into.Add(index[t + 1]); into.Add(index[t + 2]);
                    if (part) count++;
                }
                rest.SetTriangles(keep, si);
                spool.SetTriangles(cut, si);
            }
            Debug.Log($"REEL {id}: spool cut off the body, {count} triangles");
            var result = count > 50 ? (rest, (Mesh?)spool) : (body, null);
            if (count <= 50)
            {
                Destroy(rest);
                Destroy(spool);
            }
            return SpoolSplits[id] = result;
        }

        private static readonly Dictionary<string, Mesh> WoundMeshes = new();

        /// <summary>A cylinder of wound line round the y axis, rounded off over the last millimetre at each lip.</summary>
        internal static Mesh WoundLine(float radius, float y0, float y1)
        {
            string key = $"{radius:0.00000}|{y0:0.00000}|{y1:0.00000}";
            if (WoundMeshes.TryGetValue(key, out var m))
                return m;
            const int sides = 64, rows = 12;
            var v = new List<Vector3>();
            var n = new List<Vector3>();
            var t = new List<int>();
            for (int i = 0; i <= rows; i++)
            {
                float f = i / (float)rows;
                float y = Mathf.Lerp(y0, y1, f);
                float edge = Mathf.Min(y - y0, y1 - y);
                float drop = edge < 0.0012f ? (0.0012f - edge) * 0.9f : 0f;
                float r = radius - drop;
                float slope = edge < 0.0012f ? (y - y0 < y1 - y ? -0.9f : 0.9f) : 0f;
                for (int j = 0; j <= sides; j++)
                {
                    float a = j / (float)sides * Mathf.PI * 2f;
                    var dir = new Vector3(Mathf.Cos(a), 0f, Mathf.Sin(a));
                    v.Add(dir * r + Vector3.up * y);
                    n.Add((dir + Vector3.up * slope).normalized);
                }
            }
            int w = sides + 1;
            for (int i = 0; i < rows; i++)
                for (int j = 0; j < sides; j++)
                {
                    int a = i * w + j, b = a + 1, c = a + w, d = c + 1;
                    t.Add(a); t.Add(c); t.Add(b);
                    t.Add(b); t.Add(c); t.Add(d);
                }
            // the winding's two flanks, down towards the spool's core: no slot to see through beside the lips
            float lip = radius - 0.0012f * 0.9f;
            foreach (var (y, up) in new[] { (y0, -1f), (y1, 1f) })
            {
                int ring = v.Count;
                for (int i = 0; i <= 1; i++)
                    for (int j = 0; j <= sides; j++)
                    {
                        float a = j / (float)sides * Mathf.PI * 2f;
                        var dir = new Vector3(Mathf.Cos(a), 0f, Mathf.Sin(a));
                        v.Add(dir * (i == 0 ? lip : radius * 0.55f) + Vector3.up * y);
                        n.Add(Vector3.up * up);
                    }
                for (int j = 0; j < sides; j++)
                {
                    int a = ring + j;
                    t.Add(a); t.Add(a + w); t.Add(a + 1);
                    t.Add(a + 1); t.Add(a + w); t.Add(a + w + 1);
                }
            }
            TackleLook.FaceOut(v, n, t);
            m = new Mesh { name = "WoundLine" };
            m.SetVertices(v);
            m.SetNormals(n);
            m.SetTriangles(t, 0);
            m.RecalculateBounds();
            return WoundMeshes[key] = m;
        }

        private static readonly Dictionary<string, (Mesh Body, Mesh? Shell, float Radius, float Y0, float Y1)> SpoolShells = new();

        /// <summary>For the smoke test: the spool's half stroke (m, the modelled size) of a reel model already dressed.</summary>
        internal static float SmokeSpoolStroke(string id) => SpoolShells.TryGetValue(id, out var band) ? Mathf.Max(0f, band.Y1 - band.Y0) * 0.5f : 0f;

        /// <summary>
        /// Finds the axial band of painted winding and cuts it out of the body. The replacement follows the outside
        /// of the winding; its median radius would leave the taller painted turns showing through.
        /// </summary>
        private static (Mesh Body, Mesh? Shell, float Radius, float Y0, float Y1) SpoolShell(string id, Mesh body, Vector3 rotor)
        {
            if (SpoolShells.TryGetValue(id, out var done))
                return done;
            var verts = body.vertices;
            var normals = body.normals;
            var rest = Instantiate(body);
            var shell = Instantiate(body);
            float radius = 0f, y0 = float.MaxValue, y1 = float.MinValue;
            bool any = false;
            // the painted line is a cylinder: among the outward-facing triangles of the band in front of the rotor, the
            // run of 1 mm slices whose radius stays near the band's commonest one (the spool's lips stand further out)
            var slices = new List<float>[46];
            for (int b = 0; b < slices.Length; b++) slices[b] = new List<float>();
            bool Candidate(int t, int[] index, out float r, out int slice)
            {
                var c = (verts[index[t]] + verts[index[t + 1]] + verts[index[t + 2]]) / 3f;
                var n = normals[index[t]] + normals[index[t + 1]] + normals[index[t + 2]];
                var radial = new Vector3(c.x - rotor.x, 0f, c.z - rotor.z);
                r = radial.magnitude;
                float dy = c.y - rotor.y;
                slice = Mathf.FloorToInt((dy - 0.028f) / 0.001f);
                return slice >= 0 && slice < slices.Length && r > 0.012f && r < 0.034f
                    && n.sqrMagnitude > 1e-8f && Vector3.Dot(radial.normalized, n.normalized) > 0.6f;
            }
            if (normals.Length == verts.Length)
                for (int si = 0; si < body.subMeshCount; si++)
                {
                    var index = body.GetTriangles(si);
                    for (int t = 0; t + 2 < index.Length; t += 3)
                        if (Candidate(t, index, out float r, out int slice))
                            slices[slice].Add(r);
                }
            var all = new List<float>();
            foreach (var l in slices) all.AddRange(l);
            int from = -1, to = -1;
            if (all.Count > 50)
            {
                all.Sort();
                float common = all[all.Count / 2];
                // the longest run of slices whose median radius is within 1.2 mm of the commonest
                int runStart = -1;
                for (int b = 0; b <= slices.Length; b++)
                {
                    bool ok = false;
                    if (b < slices.Length && slices[b].Count >= 3)
                    {
                        slices[b].Sort();
                        ok = Mathf.Abs(slices[b][slices[b].Count / 2] - common) < 0.0012f;
                    }
                    if (ok && runStart < 0) runStart = b;
                    if (!ok && runStart >= 0)
                    {
                        if (b - runStart > to - from) { from = runStart; to = b; }
                        runStart = -1;
                    }
                }
                if (to - from >= 5)
                {
                    var outer = new List<float>(to - from);
                    for (int b = from; b < to; b++)
                    {
                        var band = slices[b];
                        outer.Add(band[(int)((band.Count - 1) * 0.95f)]);
                    }
                    outer.Sort();
                    radius = outer[outer.Count / 2];
                    y0 = rotor.y + 0.028f + from * 0.001f;
                    y1 = rotor.y + 0.028f + to * 0.001f;
                    any = true;
                }
            }
            for (int si = 0; si < body.subMeshCount; si++)
            {
                var index = body.GetTriangles(si);
                var keep = new List<int>(index.Length);
                var cut = new List<int>();
                for (int t = 0; t + 2 < index.Length; t += 3)
                {
                    bool line = any && normals.Length == verts.Length && Candidate(t, index, out float r, out int slice)
                        && slice >= from && slice < to && r < radius + 0.0012f;
                    var into = line ? cut : keep;
                    into.Add(index[t]); into.Add(index[t + 1]); into.Add(index[t + 2]);
                }
                rest.SetTriangles(keep, si);
                shell.SetTriangles(cut, si);
            }
            if (any && normals.Length == verts.Length)
            {
                // second pass: what is left of the painted line inside its radius (the flanks of its grooves)
                for (int si = 0; si < body.subMeshCount; si++)
                {
                    var index = rest.GetTriangles(si);
                    var keep = new List<int>(index.Length);
                    var cut = new List<int>(shell.GetTriangles(si));
                    for (int t = 0; t + 2 < index.Length; t += 3)
                    {
                        var c = (verts[index[t]] + verts[index[t + 1]] + verts[index[t + 2]]) / 3f;
                        float r = new Vector2(c.x - rotor.x, c.z - rotor.z).magnitude;
                        bool line = c.y >= y0 && c.y < y1 && r > 0.012f && r < radius + 0.0009f;
                        var into = line ? cut : keep;
                        into.Add(index[t]); into.Add(index[t + 1]); into.Add(index[t + 2]);
                    }
                    rest.SetTriangles(keep, si);
                    shell.SetTriangles(cut, si);
                }
            }
            var result = any && radius > 0f ? (rest, (Mesh?)shell, radius, y0, y1) : (body, null, 0f, 0f, 0f);
            if (!any)
            {
                Destroy(rest);
                Destroy(shell);
            }
            SpoolShells[id] = result;
            return result;
        }

        /// <summary>RodRig.SetCrank: the crank to <paramref name="angle"/> and the rotor with it, 5.2 times as fast
        /// (rotations about the rig's axes, mirrored with the imported models).</summary>
        // the turns' signs, measured on the parts (TurnSigns): the crank forwards, over the top towards the rod's tip
        // (the user, 2026-11-30), the rotor clockwise seen from the front
        private float _crankSign = -1f, _rotorSign = -1f, _builtCrankSign = 1f, _builtRotorSign = 1f;

        private void TurnSigns()
        {
            var ahead = _frame.up;              // the blank, butt to tip
            var up = _frame.forward;            // away from the reel, which hangs on the frame's -Z side
            var side = _frame.right;
            static Quaternion CrankAt(float a) => Quaternion.Euler(a * Mathf.Rad2Deg, 0f, 0f);
            static Quaternion RotorAt(float a) => Quaternion.Euler(0f, a * Mathf.Rad2Deg, 0f);
            if (_crank != null)
                _crankSign = RetrieveRig.TopAhead(RetrieveRig.SpinOf(_crank, CrankAt, up), up, ahead);
            if (_rotor != null)
                _rotorSign = Vector3.Dot(RetrieveRig.SpinOf(_rotor, RotorAt, side), ahead) >= 0f ? 1f : -1f;
            _builtCrankSign = RetrieveRig.TopAhead(RetrieveRig.SpinOf(_builtCrank, CrankAt, up), up, ahead);
            _builtRotorSign = Vector3.Dot(RetrieveRig.SpinOf(_builtRotor, RotorAt, side), ahead) >= 0f ? 1f : -1f;
            Debug.Log($"REEL turns: crank {_crankSign:+0;-0}, rotor {_rotorSign:+0;-0}, built {_builtCrankSign:+0;-0}/{_builtRotorSign:+0;-0}");
        }

        /// <summary>Where the crank stops after reeling (radians; NaN = not chosen yet).</summary>
        private float _crankRest = float.NaN;

        /// <summary>
        /// The crank let go finishes its turn to where the knob stands highest, forwards as it reels (the anti-reverse
        /// lets it turn no other way), as an angler's hand comes off the reel. Version 0.22 left it wherever the button
        /// was let go: with the knob at the bottom of its circle, under the reel, the left hand holding it was below the
        /// frame in first person and only the sleeve showed (the user's play test). The line does not move with it.
        /// </summary>
        private void FinishTurn(float dt)
        {
            if (_crank == null || _crank.parent == null || GripLeft == null || GripLeft.parent != _crank)
                return;
            if (float.IsNaN(_crankRest))
            {
                var knob = Vector3.Scale(_crank.localScale, GripLeft.localPosition);
                var hub = _crank.localPosition;
                var baseTurn = Quaternion.identity;   // SetCrank sets the crank's whole turn
                float best = float.NegativeInfinity;
                _crankRest = _crankAngle;
                for (int k = 0; k <= 36; k++)
                {
                    float a = _crankAngle + k * (2f * Mathf.PI / 36f);
                    var at = _crank.parent.TransformPoint(hub + baseTurn * (Quaternion.Euler(_crankSign * a * Mathf.Rad2Deg, 0f, 0f) * knob));
                    // within a centimetre of the highest: the nearest such angle (no needless turn)
                    if (at.y > best + 0.01f)
                    {
                        best = at.y;
                        _crankRest = a;
                    }
                }
            }
            if (_crankAngle < _crankRest)
                SetCrank(Mathf.MoveTowards(_crankAngle, _crankRest, dt * Mathf.Min(10f, Mathf.Sqrt(68f * (_crankRest - _crankAngle)))));
        }

        private void SetCrank(float angle)
        {
            _crankAngle = angle;
            if (_crank != null) _crank.localRotation = Quaternion.Euler(_crankSign * angle * Mathf.Rad2Deg, 0f, 0f);
            if (_rotor != null) _rotor.localRotation = Quaternion.Euler(0f, _rotorSign * angle * 5.2f * Mathf.Rad2Deg, 0f);
            PlaceSpool();
            _builtCrank.localRotation = Quaternion.Euler(_builtCrankSign * angle * Mathf.Rad2Deg, 0f, 0f);
            _builtRotor.localRotation = Quaternion.Euler(0f, _builtRotorSign * angle * 5.2f * Mathf.Rad2Deg, 0f);
        }

        /// <summary>RodRig.SetBail: open (1) for the cast, flipped shut (0) when the line lands or the crank turns.</summary>
        private void SetBail(float open)
        {
            _bailOpen = Mathf.Clamp01(open);
            if (_bail != null)
                _bail.localRotation = Quaternion.AngleAxis(-_bailOpen * 2.7f * Mathf.Rad2Deg, _bailAxis);
            _builtBail.localRotation = Quaternion.Euler(_bailOpen * 2.7f * Mathf.Rad2Deg, 0f, 0f);
        }

        /// <summary>Shared linear base colour of the selected line, drawn and wound.</summary>
        internal static Color LineColour(Compat.Color c) => new Color(c.R, c.G, c.B).linear;

        internal static readonly Compat.Color DefaultLineColour = new(0.9f, 0.9f, 0.86f);

        private float WoundRadius(float fill) => Core.Physics.SpoolCapacity.WoundRatio(_capSize, fill);

        /// <summary>
        /// The cast's loss to the spool's lip: line peeling off a full spool slides over the lip freely, off a spool run
        /// low it comes up past the lip and rubs on it. Up to a quarter of the cast is lost as the wound radius falls to
        /// the core's (the spool's state at the cast's end, after <paramref name="distance"/> metres went out).
        /// </summary>
        internal float SpoolLipFactor(float distance)
        {
            float capacity = Mathf.Max(SpoolCapacityNow, 1f);
            float fillAtEnd = Mathf.Clamp01(1f - distance / capacity);
            float core = Core.Physics.SpoolCapacity.CoreRatio(_capSize);
            float drop = (1f - WoundRadius(fillAtEnd)) / Mathf.Max(1f - core, 0.01f);      // 0 full .. 1 empty
            return 1f - 0.25f * drop * drop;
        }

        /// <summary>At constant spool width, the amount of wound line is proportional to its annular area.</summary>
        private void SetSpoolFill(float fill)
        {
            fill = Mathf.Clamp01(fill);
            if (Mathf.Abs(fill - _spoolFill) < 0.0005f && _capSize == _fillSize)
                return;
            _spoolFill = fill;
            _fillSize = _capSize;
            float k = WoundRadius(fill);
            _builtSpoolLine.localScale = new Vector3(k, 1f, k);
            if (_spoolLine != null)
                _spoolLine.localScale = new Vector3(k, 1f, k);
        }

        /// <summary>With the bail closed, the line runs from the winding surface via the rotating roller to the guides.</summary>
        private int LinePath(Vector3[] into)
        {
            int n = 0;
            var exit = _modelledReel && _lineExit != null ? _lineExit : _builtLineExit;
            bool modelled = _modelledReel && _lineExit != null;
            var rotor = modelled ? _rotor : _builtRotor;
            if (_bailOpen < 0.05f && rotor != null)
            {
                Vector3 axis = rotor.position;
                Vector3 forward = rotor.up;
                float lipRadius = Vector3.ProjectOnPlane(exit.position - axis, forward).magnitude;
                float lipHeight = Vector3.Dot(exit.position - axis, forward);
                Vector3 roller = modelled && _bail != null
                    ? _bail.position
                    : axis + rotor.right * (0.03f * rotor.lossyScale.x) + forward * lipHeight;
                Vector3 radial = Vector3.ProjectOnPlane(roller - axis, forward).normalized;
                if (radial == Vector3.zero)
                    radial = rotor.right;
                float height;
                if (modelled && _spoolMover != null && _spoolBand.y > _spoolBand.x)
                {
                    // the line goes onto the spool at the roller's height, within the band now under it (the spool moves)
                    var parent = _spoolMover.parent;
                    float lo = Vector3.Dot(_spoolMover.TransformPoint(new Vector3(_rotorLocal.x, _spoolBand.x + 0.001f, _rotorLocal.z)) - axis, forward);
                    float hi = Vector3.Dot(_spoolMover.TransformPoint(new Vector3(_rotorLocal.x, _spoolBand.y - 0.001f, _rotorLocal.z)) - axis, forward);
                    height = Mathf.Clamp(Vector3.Dot(roller - axis, forward), Mathf.Min(lo, hi), Mathf.Max(lo, hi));
                }
                else
                {
                    float traverse = 0.5f - 0.5f * Mathf.Cos(_crankAngle);
                    height = lipHeight - Mathf.Lerp(0.024f, 0.010f, traverse) * rotor.lossyScale.y;
                }
                into[n++] = axis + forward * height + radial * (lipRadius * WoundRadius(_spoolFill));
                into[n++] = roller;
            }
            else
                into[n++] = exit.position;
            _inRodReelPoints = n;
            var guides = _modelGuides.Count > 0 ? _modelGuides : _guides;
            foreach (var g in guides)
                if (n < into.Length - 1)
                    into[n++] = g.position;
            if (_modelGuides.Count == 0) into[n++] = _tip.position;
            return n;
        }

        /// <summary>The guide rings of the rod model (found in its mesh), from the stripper to the tip-top.</summary>
        private readonly List<Transform> _modelGuides = new();

        /// <summary>
        /// Finds the guide rings in the rod model's sections, so the line runs through the model's own rings (the built
        /// rod's guide places missed them: the line ran beside the rings). In each section's frame (the blank along +Y
        /// through x = z = 0) the vertices standing well off the blank are the guides; they gather in clusters along the
        /// blank, one per guide. A ring is the widest part of its guide across the line's direction, symmetric about its
        /// middle: the band where the guide is at least 55 % of its widest gives the ring's centre. A marker goes there,
        /// a child of the section, so it bends and scales with it.
        /// </summary>
        private void FindModelGuides()
        {
            _modelGuides.Clear();
            var pts = new List<Vector3>();
            for (int si = 0; si < _segments.Count; si++)
            {
                Transform? model = null;
                foreach (Transform c in _segments[si])
                    if (c.name.StartsWith("Model"))
                        model = c;
                if (model == null)
                    continue;
                pts.Clear();
                var toModel = model.worldToLocalMatrix;
                foreach (var mf in model.GetComponentsInChildren<MeshFilter>())
                {
                    var mesh = mf.sharedMesh;
                    if (mesh == null || !mesh.isReadable)
                        continue;
                    var m = toModel * mf.transform.localToWorldMatrix;
                    var verts = mesh.vertices;
                    for (int i = 0; i < verts.Length; i += 1)
                        pts.Add(m.MultiplyPoint3x4(verts[i]));
                }
                if (pts.Count < 50)
                    continue;
                // the blank's radius: most of a section's vertices lie on the blank
                var radii = new float[pts.Count];
                for (int i = 0; i < pts.Count; i++)
                    radii[i] = new Vector2(pts[i].x, pts[i].z).magnitude;
                var sorted = (float[])radii.Clone();
                System.Array.Sort(sorted);
                float blankR = sorted[(int)(sorted.Length * 0.35f)];
                float off = blankR + 0.004f;
                var guide = new List<int>();
                for (int i = 0; i < pts.Count; i++)
                    if (radii[i] > off)
                        guide.Add(i);
                if (guide.Count < 20)
                    continue;
                guide.Sort((x, y) => pts[x].y.CompareTo(pts[y].y));
                int start = 0;
                for (int i = 1; i <= guide.Count; i++)
                {
                    if (i < guide.Count && pts[guide[i]].y - pts[guide[i - 1]].y < 0.01f)
                        continue;
                    if (i - start >= 20)
                        AddRing(model, pts, guide, start, i);
                    start = i;
                }
            }
            Debug.Log($"ROD line guides from the model: {_modelGuides.Count}");
        }

        private void AddRing(Transform model, List<Vector3> pts, List<int> guide, int from, int to)
        {
            // the guide's direction off the blank, and across it
            Vector2 dir = Vector2.zero;
            for (int i = from; i < to; i++)
                dir += new Vector2(pts[guide[i]].x, pts[guide[i]].z);
            if (dir.sqrMagnitude < 1e-10f)
                return;
            dir.Normalize();
            var across = new Vector2(-dir.y, dir.x);
            float hMin = float.MaxValue, hMax = float.MinValue;
            for (int i = from; i < to; i++)
            {
                float h = Vector2.Dot(new Vector2(pts[guide[i]].x, pts[guide[i]].z), dir);
                hMin = Mathf.Min(hMin, h);
                hMax = Mathf.Max(hMax, h);
            }
            const float bin = 0.0005f;
            int bins = Mathf.Clamp(Mathf.CeilToInt((hMax - hMin) / bin) + 1, 1, 400);
            var lo = new float[bins];
            var hi = new float[bins];
            for (int b = 0; b < bins; b++) { lo[b] = float.MaxValue; hi[b] = float.MinValue; }
            for (int i = from; i < to; i++)
            {
                var q = new Vector2(pts[guide[i]].x, pts[guide[i]].z);
                int b = Mathf.Clamp((int)((Vector2.Dot(q, dir) - hMin) / bin), 0, bins - 1);
                float w = Vector2.Dot(q, across);
                lo[b] = Mathf.Min(lo[b], w);
                hi[b] = Mathf.Max(hi[b], w);
            }
            float widest = 0f;
            for (int b = 0; b < bins; b++)
                if (hi[b] > lo[b])
                    widest = Mathf.Max(widest, hi[b] - lo[b]);
            if (widest < 0.0015f)
                return;          // a bare foot or a whipping, no ring
            int first = -1, last = -1;
            float wl = float.MaxValue, wh = float.MinValue;
            for (int b = 0; b < bins; b++)
                if (hi[b] > lo[b] && hi[b] - lo[b] >= 0.55f * widest)
                {
                    if (first < 0) first = b;
                    last = b;
                    wl = Mathf.Min(wl, lo[b]);
                    wh = Mathf.Max(wh, hi[b]);
                }
            float hc = hMin + (first + last + 1) * 0.5f * bin;
            float wc = 0.5f * (wl + wh);
            float y = 0f;
            int count = 0;
            for (int i = from; i < to; i++)
            {
                float h = Vector2.Dot(new Vector2(pts[guide[i]].x, pts[guide[i]].z), dir);
                if (h >= hMin + first * bin && h <= hMin + (last + 1) * bin)
                {
                    y += pts[guide[i]].y;
                    count++;
                }
            }
            y /= Mathf.Max(count, 1);
            var centre = dir * hc + across * wc;
            var marker = new GameObject($"Ring{_modelGuides.Count}").transform;
            marker.SetParent(model, false);
            marker.localPosition = new Vector3(centre.x, y, centre.y);
            _modelGuides.Add(marker);
        }

        private static void Part(Transform parent, string name, Mesh mesh, Material mat)
        {
            var go = new GameObject(name);
            go.transform.SetParent(parent, false);
            go.AddComponent<MeshFilter>().sharedMesh = mesh;
            var r = go.AddComponent<MeshRenderer>();
            r.sharedMaterial = mat;
            r.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
        }

        private void BuildBobber()
        {
            var k = new MeshKit();
            var red = Col.Lin(0.9f, 0.12f, 0.08f);
            var white = Col.Lin(0.92f, 0.92f, 0.88f);
            k.Blob(new Vector3(0, 0.0f, 0), new Vector3(0.022f, 0.035f, 0.022f), 1, 0f, white, white * 0.8f, true, 2);
            k.Tube(new Vector3(0, 0.02f, 0), new Vector3(0, 0.1f, 0), 0.006f, 0.003f, 8, red, red, true);
            k.Tube(new Vector3(0, -0.03f, 0), new Vector3(0, -0.08f, 0), 0.003f, 0.0015f, 6, white, white, true);
            var go = new GameObject("Float");
            go.AddComponent<MeshFilter>().sharedMesh = k.ToMesh("Float");
            _bobberRenderer = go.AddComponent<MeshRenderer>();
            _bobberRenderer.sharedMaterial = Materials.Lit(0.4f, 0f);
            _bobber = go.transform;
            WaterRipples.Track(_bobber, 0.06f, 0.15f, 0.25f, false);
            // A painted waggler antenna. Only its width is compensated at distance, so bite depth and tilt stay legible.
            var antenna = new MeshKit();
            var orange = Col.Lin(1f, .31f, .025f);
            antenna.Tube(Vector3.up * .052f, Vector3.up * .074f, .004f, .004f, 12, white, white, true);
            antenna.Tube(Vector3.up * .074f, Vector3.up * .089f, .004f, .004f, 12, Color.black, Color.black, true);
            antenna.Tube(Vector3.up * .089f, Vector3.up * .205f, .004f, .004f, 12, orange, orange, true);
            _antenna = new GameObject("WagglerAntenna").transform;
            _antenna.SetParent(_bobber, false);
            _antennaPaint = Materials.Unlit(Color.white);
            Part(_antenna, "Paint", antenna.ToMesh("Painted antenna"), _antennaPaint);
            go.SetActive(false);
        }

        private void BuildLine()
        {
            // the line paid out and the line inside the rod (spool lip, guides, tip-top): ribbons of FS/FishingLine, as
            // thick as the line or a pixel, dimmed at night, glinting in the sun (Godot: fishing_line.gdshader)
            _line = LineRibbon.Create("Line", _ropePts.Length);
            _line.Color = new Color(0.85f, 0.85f, 0.8f);
            _line.Diameter = 0.00025f;
            _line.gameObject.SetActive(false);
            _inRodLine = LineRibbon.Create("LineInRod", _inRod.Length);
            _inRodLine.Color = _line.Color;
            _inRodLine.Diameter = 0.00025f;
            _floatRig = new FloatRig(_line.Color, (x, z) => World.Lake.HeightAt(x, z));
        }

        /// <summary>The rod shows only in play (the menu's flying camera carries it otherwise).</summary>
        /// <summary>The line to the rig or the line inside the rod is drawn (the smoke's pictures hide them).</summary>
        internal bool SmokeLinesShown => (_inRodLine != null && _inRodLine.gameObject.activeInHierarchy) || (_line != null && _line.gameObject.activeInHierarchy);

        public void ShowRod(bool show)
        {
            show &= !_handsEmpty;
            if (_rodRoot != null)
                _rodRoot.gameObject.SetActive(show);
            if (_inRodLine != null)
                _inRodLine.gameObject.SetActive(show);
            if (!show && _hanging) ClearHanging();
        }

        // ------------------------------------------------------------------ tackle
        public string? Missing()
        {
            if (_handsEmpty) return "Wybierz wędkę z paska lub ekwipunku.";
            if (ReelRest(Profile.Reel) >= 0) return "Kołowrotek zajęty na podpórce.";
            if (Rod == null) return $"Brak wędki: kup ją w sklepie ({Controls.Key(Act.Shop)}).";
            if (Profile.Mode != RigMode.None && (!Core.Methods.Method.Supports(Rod.Kind,Profile.Mode)
                || (Bait != null && !Core.Methods.Method.Accepts(Rod.Kind,Profile.Mode,Bait))
                || (Hook != null && !Core.Methods.Method.Accepts(Rod.Kind,Profile.Mode,Hook))
                || Profile.Leader.Length == 0 || (Profile.Mode == RigMode.DropShot && _leader == null)
                || (_leader != null && !Profile.Owned.Contains(Profile.Leader)))) return "Sprawdź zestaw w ekwipunku.";
            if (Reel == null) return $"Brak kołowrotka ({Controls.Key(Act.Shop)}).";
            if (LineItem == null) return $"Brak żyłki ({Controls.Key(Act.Shop)}).";
            if (Bait != null && !Core.Methods.Method.Fits(Rod.Kind, Bait.Kind))
                return SpinRod ? "Załóż przynętę spinningową." : "Przynęta nie pasuje do tej wędki.";
            if (!SpinRod && Hook == null) return $"Brak haczyka ({Controls.Key(Act.Shop)}).";
            if (Bait == null || (!Bait.Reusable && Profile.BaitCount(Profile.Bait) <= 0)) return $"Brak przynęty ({Controls.Key(Act.Shop)}).";
            return null;
        }

        public void ApplyTackle()
        {
            _leader = Tackle.Leader(Profile.Leader);
            var rod = Rod;
            var line = LineItem;
            _line.Color = _inRodLine.Color = LineColour(line?.LineColor ?? DefaultLineColour);
            _line.Diameter = _inRodLine.Diameter = Mathf.Max(line?.Diameter ?? 0.25f, 0.05f) * 0.001f;
            _floatRig.LineColour = _line.Color;
            _floatRig.LineDiameter = Mathf.Max(line?.Diameter ?? 0.25f, 0.05f) * 0.001f;
            _floatRig.Bent = Profile.BentOf(Profile.Hook);
            _floatRig.Dress(Hook, Profile.Bait);
            if (_frame != null)
            {
                ShowModels(rod, Reel, line);
                var winding = SpoolMaterial(line);
                _builtSpoolRenderer.sharedMaterial = winding;
                if (_spoolRenderer != null)
                    _spoolRenderer.sharedMaterial = winding;
            }
            UpdateLimits();
            if (rod != null)
                Method = Core.Methods.Method.For(rod.Kind, bait()?.Kind ?? BaitKind.Natural);
            // the blank: ten springy joints, stiffer the more power, the whole blank working on a slow rod
            if (rod != null && (_bendModel == null || _bendFor != rod || Mathf.Abs(_bendModel.Length - _section * 10f) > 0.01f))
            {
                _bendModel = new Core.Physics.RodBendModel(_section * 10f, rod.MaxLoad, rod.Action);
                _bendFor = rod;
            }
            if (line != null)
            {
                var (sink, floats) = Core.Physics.LineRope.Behaviour((int)line.Kind);
                _rope.SinkSpeed = sink;
                _rope.Floats = floats;
            }
            _rope.WaterY = 0f;
            // the bottom, the bank, and the pier's deck: a slack line lies on the planks and hangs over their edge
            // (it fell through the deck to the water)
            _rope.BottomY = (x, z) => Lake.OnPier(x, z) ? Mathf.Max(World.Lake.HeightAt(x, z), WorldView.PierDeck + 0.005f) : World.Lake.HeightAt(x, z);
            BaitData? bait() => Bait;
        }

        /// <summary>FishingRod.MakeBiteContext: the bait, hook and depth, the place's plants and drop-offs, where the bait
        /// hangs in the water column and the temperature there, the moonlight at night, the light.</summary>
        private BiteContext Context(float depth)
        {
            var at = _bobber != null ? _bobber.position : Player.transform.position;
            var (cover, edge) = StructureAt(at.x, at.z);
            float? layer = BaitLayerAt(depth);
            return new BiteContext(
                Profile.Bait,
                Hook?.Size ?? 5f,
                depth,
                World.Lake.Location,
                Day.Period,
                Day.Weather,
                layer,
                WaterTemperature.AtDepth(WaterTemp, depth * (layer ?? 1f)),
                cover,
                edge,
                Day.Night > 0.5f ? Day.MoonLight : null,
                Shoal.Any || _rises.Count > 0 ? sp => ShoalAt(sp, at.x, at.z) : null,
                Day.Light);
        }

        private IReadOnlyList<FishSpecies> SpeciesHere => Tackle.AllSpecies;

        // ------------------------------------------------------------------ per frame
        private string? _waitRod, _waitReel;

        /// <summary>The rod's and the reel's model ids this rig wants (the shop's choice), loaded or not.</summary>
        public string WantedRodModel => ShownGear.Rod(Rod);
        public string WantedReelModel => ShownGear.Reel(Reel);

        /// <summary>Seconds both mouse buttons must be up after the cursor is captured before a click counts.</summary>
        private const float MouseArmSeconds = 0.15f;
        private bool _mouseArmed;
        private float _mouseQuietSince = -1f;

        private void RefreshModels()
        {
            // a rod or reel model that was still loading when the tackle was put together: shown now
            if ((_waitRod != null && ModelLibrary.Settled(_waitRod)) || (_waitReel != null && ModelLibrary.Settled(_waitReel)))
            {
                _waitRod = _waitReel = null;
                ApplyTackle();
            }
        }

        private void Update()
        {
            float dt = Mathf.Min(Time.deltaTime, 0.05f);
            _stateTime += dt;
            RefreshModels();
            if (UpdateRests(dt) || _handsEmpty) return;
            bool canAct = !Blocked && Cursor.lockState == CursorLockMode.Locked;
            // the click that closes a menu (F1's card, the shop, the pause menu) never reaches the rod: once the cursor
            // is captured again the mouse buttons count only after both have been up for a moment (Fable's review:
            // closing the F1 card with its button cast the rig onto the bank)
            if (!canAct)
            {
                _mouseArmed = false;
                _mouseQuietSince = -1f;
            }
            else if (!_mouseArmed)
            {
                if (Controls.Held(Act.Cast) || Controls.Held(Act.Lift))
                    _mouseQuietSince = -1f;
                else if (_mouseQuietSince < 0f)
                    _mouseQuietSince = Time.unscaledTime;
                else if (Time.unscaledTime - _mouseQuietSince > MouseArmSeconds)
                    _mouseArmed = true;
            }
            bool mouse = canAct && _mouseArmed;
            bool lmbDown = mouse && Controls.Down(Act.Cast) || SmokeCharge && State == RodState.Idle, lmb = mouse && Controls.Held(Act.Cast) || SmokeReel || SmokeCharge,
                lmbUp = mouse && Controls.Up(Act.Cast);
            bool rmbDown = mouse && Controls.Down(Act.Lift), rmb = mouse && Controls.Held(Act.Lift);
            if (canAct)
            {
                // wheel: the drag; with Ctrl the float's depth (FloatDepth 0.2-6 m, only between casts)
                if (Controls.Held(Act.FloatDepth))
                {
                    if (State == RodState.Idle)
                        FloatDepth = Mathf.Clamp(FloatDepth + Input.mouseScrollDelta.y * 0.1f, 0.2f, 6f);
                }
                else if (Controls.Held(Act.ReelSpeed) && State != RodState.Landed)
                {
                    // R + wheel: the reeling speed, 0-100 % in 5 % steps (the user)
                    if (Input.mouseScrollDelta.y != 0f)
                    {
                        ReelSpeedSetting = Mathf.Clamp01(Mathf.Round((ReelSpeedSetting + Mathf.Sign(Input.mouseScrollDelta.y) * 0.05f) * 20f) / 20f);
                        PlayerPrefs.SetFloat("reel_speed", ReelSpeedSetting);
                        ReelSpeedShownUntil = Time.unscaledTime + 1.6f;
                    }
                }
                else
                    DragSetting = Mathf.Clamp01(DragSetting + Input.mouseScrollDelta.y * 0.05f);
            }
            Day.MoonPhase = Moon.Phase(Profile.Clock);
            TickConditions(dt);
            // B: sharpen the hook on the hone (FishingRod.SharpenHook; needs the hone, between casts)
            if (canAct && State == RodState.Idle && Controls.Down(Act.Sharpen))
            {
                if (SpinRod) Said?.Invoke("Kotwica jest częścią przynęty.");
                else if (!Profile.HasAccessory("oselka"))
                    Said?.Invoke("Potrzebna osełka (sklep, akcesoria).");
                else if (Profile.DullOf(Profile.Hook) <= 0.001f)
                    Said?.Invoke("Haczyk jest ostry.");
                else
                {
                    Profile.HookDull[Profile.Hook] = 0f;
                    Said?.Invoke("Haczyk naostrzony.");
                }
            }

            switch (State)
            {
                case RodState.Idle:
                    if (lmbDown)
                    {
                        if (Missing() is { } why)
                            Said?.Invoke(why);
                        else
                        {
                            ApplyTackle();
                            Set(RodState.Charging);
                        }
                    }
                    break;
                case RodState.Charging:
                    // the rod goes up to 60 degrees while the button is held; let go, it swings fast back to where it was
                    // and the end tackle leaves the tip at the end of the swing (the power is held from the release)
                    // RMB while charging cancels the cast (the user, 0.23): no cast, the rod back in the hold
                    if (_swing < 0f && !_released && rmbDown)
                    {
                        CancelCast();
                        break;
                    }
                    if (_swing < 0f)
                    {
                        // the power builds to full in 1.2 s and stays there (Godot: FishingRod, CastPower + dt / 1.2 up
                        // to 1); version 0.22 ran it up and down again (PingPong), so a longer hold cast shorter
                        if (!_released)
                            CastPower = Mathf.Min(_stateTime / ChargeSeconds, 1f);
                        if (lmbUp || !lmb)
                            _released = true;
                        // let go, the stroke starts once the angler's hands are ready (the left hand from the knob over
                        // the bail to the butt: a stroke started halfway through threw the hand 24 cm in a frame, the
                        // review of 0.22.3); the power is the release's, the wait at most HandsWaitMax
                        // since 0.22.6 the whole cast (preparation, stroke, flight) plays only after the release: the
                        // stroke waits for a preparation that has started and finished (or no body drives the hands)
                        if (_released)
                        {
                            _releasedFor += dt;
                            _prepSeen |= HandsPreparing;
                            if (CoreAnimations || !HandsDriven || _prepSeen && !HandsPreparing || _releasedFor >= HandsWaitMax)
                                _swing = 0f;
                        }
                    }
                    else
                    {
                        _swing += dt;
                        if (_swing >= SwingSeconds)
                        {
                            _swing = -1f;
                            Cast();
                        }
                    }
                    break;
                case RodState.Flying:
                    TickFlight(dt);
                    break;
                case RodState.Waiting:
                case RodState.Nibble:
                case RodState.Bite:
                    TickWaiting(dt, lmb, rmbDown);
                    break;
                case RodState.Fight:
                    TickFight(dt, lmb, rmb);
                    break;
            }
            // F: open or close the bail by hand (between casts, or with the line out to let it run free)
            if (canAct && Controls.Down(Act.Bail) && State is RodState.Idle or RodState.Waiting or RodState.Nibble or RodState.Bite)
            {
                _bailManual = !_bailManual;
                Cue?.Invoke(Core.Audio.OneShot.Click, 0.5f);
            }
            TickClip(canAct);       // Q: the line clip (Fishing.Hud.cs)
            _visualDt = dt;
        }

        private float _visualDt, _spinCarry;

        /// <summary>The crank turns this frame's LateUpdate will add (the reeling of the last frame kept): the angler's
        /// clip is posed in Update, before the crank turns, and read last frame's knob (one frame behind: on uneven
        /// frames the reel clip stepped by the frame before's time, its elbows 745 deg/s, game round 55).</summary>
        public float CrankLeadTurns => Reeling ? _visualDt * CrankTurns : 0f;

        /// <summary>For the smoke test: the crank at an angle (the spool where it puts it) and the bail held open or shut.</summary>
        internal void SmokeReelPose(float crank, bool bailOpen)
        {
            SetCrank(crank);
            _bailManual = bailOpen;
            Debug.Log($"SMOKE reel pose: crank {crank:0.00}, spool offset {(_spoolMover != null ? _spoolMover.localPosition.y * 1000f : float.NaN):0.0} mm, stroke {SpoolStroke * 1000f:0.0} mm");
        }

        /// <summary>The bail held open by hand (F): the line runs off freely; a turn of the crank (LMB) flips it shut.</summary>
        private bool _bailManual;
        public bool BailOpen => _bailOpen > 0.5f;

        /// <summary>How far the bail has flipped open (0 shut .. 1 open).</summary>
        public float BailOpenAmount => _bailOpen;

        /// <summary>The rod, the reel and the line drawn after the camera turned this frame (Player turns it in Update):
        /// the line inside the rod then stays in its guides and the line leaves the very tip.</summary>
        private void LateUpdate() { if (!_handsEmpty) UpdateVisuals(_visualDt); }

        /// <summary>How far the rod goes up while RMB is held without a fish (degrees).</summary>
        private const float RaisedLift = 24f;

        private float TipDistance() => _tip != null && _bobber != null ? Vector3.Distance(LineExit, _bobber.position) : 0f;

        /// <summary>
        /// FishingRod.TakeUpSlack: reeling in <paramref name="amount"/> metres of line takes up the slack lying on the water
        /// first; what is left moves the end tackle. Every metre the spool winds is a metre off the line outside (the
        /// line's balance: slack offers no resistance, but the reel still lays only its metres a turn).
        /// </summary>
        private float TakeUpSlack(float amount)
        {
            float slack = _lineLength - TipDistance();
            if (slack > 0.005f && amount > 0f)
            {
                float take = Mathf.Min(slack - 0.005f, amount);
                _lineLength -= take;
                amount -= take;
            }
            return Mathf.Max(amount, 0f);
        }

        /// <summary>A kick through the blank (bites, the strike, the cast).</summary>
        private void Twitch(float strength) => _bendModel?.Impulse(strength);

        /// <summary>The end tackle's weight hanging from the line (kg): the lure; the float rig or the feeder with the hook.</summary>
        public float TackleWeightKg => (Method == FishingMethod.Spinning ? Mathf.Max(Bait?.WeightG ?? 8f, 1f)
            : (Method == FishingMethod.Bottom ? FeederGrams : FloatRigGrams) + (Hook?.WeightG ?? 0.1f)) / 1000f;

        /// <summary>
        /// FishingRod.BendLoad: what pulls the tip (kg). The fight's tension; the hanging end tackle before the cast; with the
        /// line out only what a tight line carries (a lure drawn through the water, the feeder, a bite on the quiver, a
        /// float drawn in); a slack line pulls a couple of grams, so the blank stands straight.
        /// </summary>
        public float BendLoad()
        {
            if (SmokeLoadKg is { } forced)
                return forced;
            if (State == RodState.Fight && Fight != null)
                return Fight.Tension;
            if (State is RodState.Idle or RodState.Charging)
                return TackleWeightKg;
            if (State is not (RodState.Waiting or RodState.Nibble or RodState.Bite))
                return 0f;
            float taut = Mathf.Clamp01(1f - Slack / 0.25f);
            float pull = Method switch
            {
                FishingMethod.Spinning => (Snagged ? (Reeling ? 0.6f : 0.25f) * EffectiveLimit : 0f)
                    + (Reeling ? TackleWeightKg * 0.6f + 0.05f * Mathf.Pow(Mathf.Min(Lure?.Speed ?? 0f, 2f), 2f) : 0f),
                FishingMethod.Bottom => TackleWeightKg * 0.6f + _bitePull * 0.9f,
                _ => Reeling ? 0.03f : 0f,
            };
            return 0.002f + pull * taut;
        }

        private void Set(RodState s)
        {
            State = s;
            _stateTime = 0f;
            _swing = -1f;
            _released = false;
            _prepSeen = false;
            _releasedFor = 0f;
        }

        /// <summary>The reeling speed set with R + the wheel, 0..1 (saved; 0.4 = a steady 1.1 turns a second).</summary>
        public static float ReelSpeedSetting = 0.4f;   // read from PlayerPrefs in Awake (not allowed in a field initialiser)

        /// <summary>Until when (unscaled time) the HUD shows the reeling speed after a change.</summary>
        public static float ReelSpeedShownUntil;

        /// <summary>
        /// Crank turns a second, as anglers really reel: 0 % a dead-slow crawl of 0.25 turns (a jig or a sunk wobbler
        /// creeping over the bottom), 40 % a steady 1.1 (about 0.8 m/s on a 1000-size reel), 100 % a burn of 3 turns a second
        /// (about 2-2.5 m/s, the fastest a hand keeps up); Shift adds half again for a moment's sprint.
        /// </summary>
        public float CrankTurns => (ReelSpeedSetting <= 0.4f
                                       ? Mathf.Lerp(0.25f, 1.1f, ReelSpeedSetting / 0.4f)
                                       : Mathf.Lerp(1.1f, 3f, (ReelSpeedSetting - 0.4f) / 0.6f))
                                   * (Controls.Held(Act.Run) ? 1.5f : 1f);

        /// <summary>
        /// Metres of line one turn of the crank lays on the spool: the reel's gear (ReelData.ReelSpeed, about 0.84 m a turn
        /// on a full spool of a 3.5) times the wound line's radius rho(l) as a share of the full spool's (Core.Physics.
        /// SpoolCapacity.WoundRatio: a spool run low has a smaller diameter, so it brings in less a turn, down to the
        /// core's ~68 %).
        /// </summary>
        public float MetresPerTurn => (Reel?.ReelSpeed ?? 3f) * 0.24f * WoundRadius(_spoolFill < 0f ? 1f : _spoolFill);

        /// <summary>Line brought in a second while cranking (m/s).</summary>
        public float RetrieveRate => CrankTurns * MetresPerTurn;

        /// <summary>The cast's forward swing: seconds from the release to the end tackle leaving the tip (-1 = not swinging).</summary>
        private float _swing = -1f;
        private float _strokeStart, _forearmSpeed, _pull, _reelEffort;
        private bool _released;
        private float _releasedFor;

        /// <summary>The longest the stroke waits after the release for the hands to finish the preparation (s).</summary>
        private const float HandsWaitMax = 3.5f;

        // the hands were seen preparing the cast since the release
        private bool _prepSeen;

        /// <summary>The button held, the power building: the angler stands in the hold (since 0.22.6: the user's play test
        /// of 0.22.5 saw the preparation broken off and jerked by odd moves while the power was still chosen).</summary>
        public bool Aiming => State == RodState.Charging && !_released;

        /// <summary>The cast is under way and runs whole: from the release (the power fixed) through the preparation,
        /// the stroke and the flight until the crank has shut the bail. The player's look and steps wait (Player).</summary>
        public bool CastLocked => State == RodState.Charging && _released || State == RodState.Flying
            || State is RodState.Waiting or RodState.Nibble or RodState.Bite && _stateTime < 2f && _bailOpen > 0.02f && !_bailManual;

        // the angler's hands this frame and the last (AnglerMotion.NoteHands): the left hand has touched the bail, the
        // cast's preparation is still running; read from the last finished frame (the bodies run after the rod)
        private int _handsFrame = -1, _handsSeen = -10;
        private bool _bailTouchNow, _preparingNow;

        /// <summary>The angler's left hand has flipped the bail open (last frame).</summary>
        public bool BailTouched { get; private set; }

        /// <summary>The angler's hands are still preparing the cast (last frame).</summary>
        public bool HandsPreparing { get; private set; }

        // the index met the bail (FingerOnBail), read in the next frame's Update
        private bool _fingerOnBail;

        /// <summary>The shown body's left index has met the bail (AnglerMotion.BailReach, in its LateUpdate): the bail
        /// starts to open in the next frame (through NoteHands it waited three frames, while the clip's hand went on and the
        /// finger was 49 mm off the wire as the bail counted open, leftcast r45).</summary>
        public void FingerOnBail()
        {
            if (State == RodState.Charging)
                _fingerOnBail = true;
        }

        /// <summary>A body holding this rod reports its hands each frame (both the first-person and the world body).</summary>
        public void NoteHands(bool bailTouched, bool preparing)
        {
            int f = Time.frameCount;
            if (f != _handsFrame)
            {
                BailTouched = _bailTouchNow;
                HandsPreparing = _preparingNow;
                _bailTouchNow = _preparingNow = false;
                _handsFrame = f;
            }
            _bailTouchNow |= bailTouched;
            _preparingNow |= preparing;
            _handsSeen = f;
        }

        /// <summary>A body drives the hands (the bail waits for the left hand); without one the bail opens by itself.</summary>
        private bool HandsDriven => Time.frameCount - _handsSeen <= 3;
        /// <summary>The cast's forward swing, release to the end tackle leaving the tip (s; AnglerMotion times its stroke by it).</summary>
        public const float SwingSeconds = 0.16f;

        private const float CastLift = 60f;

        private void Cast()
        {
            var rod = Rod!;
            float power = Mathf.Max(CastPower, 0.08f);
            float weight = Method == FishingMethod.Bottom ? FeederGrams : Method == FishingMethod.Spinning ? Mathf.Max(Bait?.WeightG ?? 8f, 3f) : FloatRigGrams;
            float reach = CastReach();
            var dir = Flat(Player.Forward).normalized;
            var (degrees, speedFactor) = Casting.Scatter(power, _rng);     // a soft bell round the aim, wider at full power
            dir = Quaternion.Euler(0f, degrees, 0f) * dir;
            float distance = Mathf.Lerp(5f, reach, power) * speedFactor;
            distance = Mathf.Min(distance, SpoolCapacityNow * 0.95f);     // the line on the spool ends the cast
            distance *= SpoolLipFactor(distance);                         // a spool run low: the line rubs on its lip
            _baitFresh = 1f;          // a fresh bait on every cast
            StoppedByClip = false;
            _baitOn = true;
            // a twisted line can throw a bird's nest: the cast dies short, half the twist comes out, the line wears
            if (LineItem != null && _rng.NextFloat() < LineTwist.TangleChance(Profile.TwistOf(Profile.Line), (int)LineItem.Kind))
            {
                distance *= 0.3f;
                Profile.LineTwist[Profile.Line] = LineTwist.AfterTangle(Profile.TwistOf(Profile.Line));
                Profile.LineWear[Profile.Line] = Mathf.Min(Profile.WearOf(Profile.Line) + 0.03f, LineWear.Max);
                Said?.Invoke("Splątanie żyłki (\"broda\")! Zestaw padł blisko.");
            }
            _origin = Player.transform.position;
            _hanging = false;
            _bobber.rotation = Quaternion.identity;
            _bobber.position = LineExit;
            // a real flight: launched from the tip at LaunchDegrees, gravity, air drag by the end tackle's weight and
            // size (a light float rig slows fast, a feeder flies on), carried by the wind as Casting.WindCatch says.
            // The launch speed is the one that, without wind, lands where the cast's power aims (the old balance kept)
            _flightDrag = AirDrag(weight);
            _flightWind = WindVelocity * Casting.WindCatch(Method, weight);
            float start = _bobber.position.y - Waves.HeightAt(_bobber.position.x, _bobber.position.z, Time.time);
            float v0 = LaunchSpeed(distance, _flightDrag, start);
            float a = LaunchDegrees * Mathf.Deg2Rad;
            _velocity = dir * (v0 * Mathf.Cos(a)) + Vector3.up * (v0 * Mathf.Sin(a));
            _bobber.gameObject.SetActive(true);
            _line.gameObject.SetActive(true);
            _lineLength = 0.3f;
            _ropeLive = false;
            Twitch(-0.6f * power);            // the snap of the cast through the blank
            Set(RodState.Flying);
        }

        /// <summary>The cast's launch angle above the horizon (degrees).</summary>
        private const float LaunchDegrees = 32f;

        private float _flightDrag;
        private Vector3 _flightWind;

        /// <summary>The wind at the water (m/s), as the line and the flight feel it.</summary>
        private Vector3 WindVelocity => new Vector3(0.8f, 0f, 0.6f) * (Day != null ? Day.Wind * 3f : 0.6f);

        /// <summary>Quadratic air drag of the end tackle (1/m): 1/2 rho Cd A / m, the cross-section growing a little with
        /// the weight (a 4.5 g float rig about 0.02, a 40 g feeder about 0.006, a 10 g lure about 0.008).</summary>
        private static float AirDrag(float weightG)
        {
            float area = 1.1e-4f + 6e-6f * weightG;       // m2
            return 0.5f * 1.2f * 0.85f * area / (Mathf.Max(weightG, 1f) / 1000f);
        }

        /// <summary>How far a launch at this speed carries (no wind), from a height above the water.</summary>
        private static float Carry(float v0, float drag, float height)
        {
            float a = LaunchDegrees * Mathf.Deg2Rad;
            float vx = v0 * Mathf.Cos(a), vy = v0 * Mathf.Sin(a), x = 0f, y = height;
            const float dt = 0.01f;
            for (int i = 0; i < 2000 && y > 0f; i++)
            {
                float v = Mathf.Sqrt(vx * vx + vy * vy);
                vx -= drag * v * vx * dt;
                vy -= (9.81f + drag * v * vy) * dt;
                x += vx * dt;
                y += vy * dt;
            }
            return x;
        }

        /// <summary>The launch speed that carries <paramref name="distance"/> metres (bisection on <see cref="Carry"/>).</summary>
        private static float LaunchSpeed(float distance, float drag, float height)
        {
            float lo = 1f, hi = 90f;
            for (int i = 0; i < 24; i++)
            {
                float mid = 0.5f * (lo + hi);
                if (Carry(mid, drag, height) < distance) lo = mid; else hi = mid;
            }
            return 0.5f * (lo + hi);
        }

        private void TickFlight(float dt)
        {
            // gravity and the drag of the air moving past the end tackle (the wind's velocity taken off it)
            var air = _velocity - _flightWind;
            _velocity += (Vector3.down * 9.81f - air * (_flightDrag * air.magnitude)) * dt;
            _bobber.position += _velocity * dt;
            // the line runs off the open spool behind the flying end tackle
            _lineLength = Mathf.Max(_lineLength, TipDistance() * 1.04f);
            ClipFlight();             // a clipped line stops the end tackle (Fishing.Hud.cs)
            var p = _bobber.position;
            float ground = World.Lake.HeightAt(p.x, p.z);
            float water = Waves.HeightAt(p.x, p.z, Time.time);
            if (p.y <= Mathf.Max(ground, water))
            {
                if (ground > -0.15f || Lake.OnPier(p.x, p.z))
                {
                    Said?.Invoke("Zestaw wylądował na brzegu.");
                    Reset();
                    return;
                }
                DepthHere = -ground;
                _lineSlack = 1f;
                // a little slack on landing (more for a float than for a lure); the bail snaps shut
                _lineLength = TipDistance() * (Method == FishingMethod.Spinning ? 1.02f : 1.07f);
                Cue?.Invoke(Method == FishingMethod.Bottom ? Core.Audio.OneShot.Splash : Core.Audio.OneShot.SmallSplash, 0.8f);
                WaterRipples.Splash(p, Method == FishingMethod.Bottom ? 0.22f : 0.12f, Mathf.Clamp(0.01f + TackleWeightKg * 0.6f, 0.012f, 0.06f));
                // the splash frightens the fish round it (less in rain and wind)
                Disturbance.Add(Disturbance.Splash(Method, TackleWeightKg * 1000f, DepthHere) * NoiseMasking);
                // in someone else's swim: their fish spooked, and a word from them
                CrowdingAngler = false;
                foreach (var (at, who) in OtherFloats)
                    if (FishingSim.Core.Methods.OtherAnglers.Crowds(Vector2.Distance(new Vector2(at.x, at.z), new Vector2(p.x, p.z))))
                    {
                        CrowdingAngler = true;
                        Disturbance.Add(0.25f);
                        Said?.Invoke(string.IsNullOrEmpty(who) ? "To łowisko innego wędkarza: rzucasz mu prawie na spławik."
                            : $"{who}: „Hej, to moje łowisko! Rzucasz mi prawie na spławik.”");
                        break;
                    }
                Lure = Method == FishingMethod.Spinning && Bait != null
                    ? new LureMotion(FishingSim.Core.Methods.Method.FamilyOf(Bait.AffinityAs), LureTuning.From(Bait))
                    : null;
                // the feeder empties one bait as groundbait on the bottom where it lies (with at least two left)
                if (Method == FishingMethod.Bottom && Profile.Mode is RigMode.None or RigMode.Feeder && Profile.BaitCount(Profile.Bait) >= 2)
                {
                    Profile.UseBait();
                    Groundbait.Feed(p.x, p.z);
                }
                NewBiteTimer();
                Set(RodState.Waiting);
            }
        }

        // ------------------------------------------------------------------ automated test (Smoke)
        /// <summary>Held down by the smoke test: reels as if the left button were held.</summary>
        public bool SmokeReel { get; set; }

        /// <summary>For the smoke test: where the float, lure or feeder is.</summary>
        public Vector3 SmokeEndTackleAt => _bobber.position;
        /// <summary>Where the hooked fish is (Sound: its splashes); the end tackle when there is none.</summary>
        public Vector3 FishAt => _fish != null && _fish.gameObject.activeInHierarchy ? _fish.position : _bobber.position;

        /// <summary>For the smoke test: metres the crank has wound onto the spool while drawing the end tackle in.</summary>
        internal double SmokeWound { get; set; }

        /// <summary>For the smoke test: metres the spool gave without the crank (the end tackle drifting, the tip swaying).</summary>
        internal double SmokePaid { get; set; }

        /// <summary>For the smoke test: no bites while the line's balance is measured.</summary>
        internal bool SmokeNoBites { get; set; }

        /// <summary>For the smoke test: the line outside the reel (tip to end tackle, slack included), metres.</summary>
        internal float SmokeLineLength => _lineLength;

        /// <summary>The smoke test hooks a fish on the end tackle in the water (a fight to photograph the HUD in).</summary>
        public void SmokeHook(string species, float weight)
        {
            if (State is not (RodState.Waiting or RodState.Nibble or RodState.Bite) || Tackle.Species(species) is not { } sp)
                return;
            Species = sp;
            Weight = weight;
            StartFight(1f);
        }

        /// <summary>The smoke test lands the fish on the line at once (held up before the camera, as after a fight).</summary>
        internal void SmokeLand()
        {
            if (State != RodState.Fight)
                return;
            Set(RodState.Landed);
            _fishPose?.Unhook();
            _bobber.gameObject.SetActive(false);
            _line.gameObject.SetActive(false);
        }

        /// <summary>Held by the smoke test: the cast button held (charging); let go, the rod swings and casts.</summary>
        public bool SmokeCharge { get; set; }

        /// <summary>Metres the tip's moving away drew the end tackle in with the bail shut (the smoke's rod swings).</summary>
        public float SmokeDrawn { get; set; }

        /// <summary>The smoke: the rod lifted as by the right mouse button (the pump in the fight).</summary>
        public bool SmokeLift { get; set; }

        /// <summary>The cast's forward swing is under way (the smoke test photographs it).</summary>
        public bool Swinging => _swing >= 0f;

        /// <summary>Puts the end tackle at a point of the lake as if cast there.</summary>
        public void SmokeCast(Vector3 target)
        {
            if (_hanging) ClearHanging();
            _bobber.rotation = Quaternion.identity;
            ApplyTackle();
            _origin = Player.transform.position;
            DepthHere = -World.Lake.HeightAt(target.x, target.z);
            _bobber.position = new Vector3(target.x, 0f, target.z);
            _bobber.gameObject.SetActive(true);
            _line.gameObject.SetActive(true);
            _lineSlack = 1f;
            _lineLength = TipDistance() * 1.05f;
            _ropeLive = false;
            Lure = Method == FishingMethod.Spinning && Bait != null
                ? new LureMotion(FishingSim.Core.Methods.Method.FamilyOf(Bait.AffinityAs), LureTuning.From(Bait))
                : null;
            NewBiteTimer();
            Set(RodState.Waiting);
        }

        /// <summary>A real cast the way the angler aims (Charging skipped): the flight and the landing with their sounds.</summary>
        public void SmokeThrow(float power)
        {
            ApplyTackle();
            CastPower = Mathf.Clamp01(power);
            _swing = -1f;
            Cast();
        }

        /// <summary>Makes the bite clock run out now.</summary>
        public void SmokeBiteNow() => _biteTimer = 0f;

        /// <summary>How thick the sunken wood at (x, z) is (0 open .. 1 among the branches).</summary>
        public float WoodAt(float x, float z)
        {
            float wood = 0f;
            foreach (var (wx, wz, r) in Forest.SunkenWood)
            {
                _oneWood[0] = new SunkenWood(wx, wz, r);
                wood = Mathf.Max(wood, Structure.WoodAt(_oneWood, x, z));
            }
            return wood;
        }

        /// <summary>
        /// The map's readout for a place on the water with the tackle in hand now: the mean bite wait in real seconds
        /// (a lure's ordinary play counted in) and the three likeliest species.
        /// </summary>
        public (float Wait, string Species) SpotReading(Vector3 at)
        {
            var (wait, _) = SmokeBiteWait(at, Method);
            if (Method == FishingMethod.Spinning && Rod != null)
                wait /= 2f * FishingSim.Core.Methods.Method.LureRodMatch(Rod.Kind);
            return (wait, SmokeTopSpecies(at, Method, names: true));
        }

        /// <summary>A word for a mean bite wait on the map.</summary>
        public static string WaitWord(float wait) => wait switch
        {
            < 25f => "bardzo dobre",
            < 45f => "dobre",
            < 90f => "średnie",
            < 240f => "słabe",
            _ => "prawie żadnych",
        };

        /// <summary>
        /// Stage 2's habitat test: the mean bite wait (real seconds) with the bait waiting at <paramref name="at"/> by
        /// <paramref name="method"/>, as NewBiteTimer and the bite clock's pace work it out (the wait's mean, the bait's
        /// season; the spot-independent paces left out). Also returns the bite context's attraction (unclamped).
        /// </summary>
        internal (float Wait, float Attraction) SmokeBiteWait(Vector3 at, FishingMethod method)
        {
            var keepMethod = Method;
            var keepAt = _bobber.position;
            Method = method;
            _bobber.position = at;
            float depth = World.Lake.DepthAt(at.x, at.z);
            var ctx = Context(depth);
            float attraction = BiteModel.Attraction(SpeciesHere, ctx);
            float vis = LineShyness.Effective(EndVisibility, Clarity, Day.Light);
            float season = Bait != null
                ? BaitSeason.Pace((int)Bait.Kind, WaterTemperature.AtDepth(WaterTemp, depth * (BaitLayerAt(depth) ?? 1f)))
                : 1f;
            float wait = MeanWait(method, attraction, vis, at) / Mathf.Max(season, 0.01f);
            Method = keepMethod;
            _bobber.position = keepAt;
            return (wait, attraction);
        }

        /// <summary>
        /// Spinning at <paramref name="at"/> with the current bait (a lure): the bait part of the mean wait as the bite
        /// clock worked it out before stage 2 (attraction over all 66 species, floor 0.2) and now, and the attraction now.
        /// The lure's own pace (BitePace, rod match, colours) multiplies both alike and is left out.
        /// </summary>
        internal (float Old, float New, float Attraction) SmokeSpinWaits(Vector3 at)
        {
            var keepMethod = Method;
            var keepAt = _bobber.position;
            Method = FishingMethod.Spinning;
            _bobber.position = at;
            var ctx = Context(World.Lake.DepthAt(at.x, at.z));
            float rarity = 0f, sum = 0f;
            foreach (var sp in SpeciesHere)
            {
                rarity += sp.Rarity;
                sum += BiteModel.Weight(sp, ctx);
            }
            float oldAttraction = rarity > 0f ? sum / rarity : 1f;
            float attraction = BiteModel.Attraction(SpeciesHere, ctx);
            float vis = LineShyness.Effective(EndVisibility, Clarity, Day.Light);
            float old = 8f * 0.6f * vis / Mathf.Clamp(oldAttraction, 0.2f, 2f) / (1f + BiteBonus());
            float now = MeanWait(FishingMethod.Spinning, attraction, vis, at);
            Method = keepMethod;
            _bobber.position = keepAt;
            return (old, now, attraction);
        }

        /// <summary>The three likeliest species at the spot, with their weights and every factor of the leader (smoke).</summary>
        internal string SmokeTopSpecies(Vector3 at, FishingMethod method, bool names = false)
        {
            var keepMethod = Method;
            var keepAt = _bobber.position;
            Method = method;
            _bobber.position = at;
            var ctx = Context(World.Lake.DepthAt(at.x, at.z));
            var text = string.Join(", ", BiteModel.Chances(SpeciesHere, ctx).Where(c => c.Share > 0.04f).Take(3)
                .Select(c => names ? c.Species.SpeciesName.ToLowerInvariant() : $"{c.Species.SpeciesName} {c.Weight:0.000}"));
            Method = keepMethod;
            _bobber.position = keepAt;
            return text;
        }

        /// <summary>Strikes at the bite (always hooks).</summary>
        public void SmokeStrike()
        {
            // a line or rod lost in an earlier fight leaves nothing to strike with
            if (State == RodState.Bite && Species != null && Reel != null && LineItem != null && Rod != null)
                StartFight(1f);
        }

        /// <summary>Whether the rod, reel and line are all there (the smoke test stops fishing when one was lost).</summary>
        internal float SmokeExitDrop(int index) => _line.Count > index
            ? _ropePts[0].y - _ropePts[index].y : float.NegativeInfinity;

        internal float SmokeTipGap()
        {
            if (_modelGuides.Count == 0 || _modelGuides[^1].name != "RodTip" || _line.Count<2) return -1;
            var tip = _modelGuides[^1].position;
            var start = _line.WarpedPoint(0,Matrix4x4.identity,Vector3.zero,true);
            return Mathf.Max(InRodGuideMissMm(null,true),Vector3.Distance(start,tip)*1000f);
        }

        public bool SmokeTackleReady => Reel != null && LineItem != null && Rod != null;

        internal bool SmokeLineMatchesSpool =>
            (_spoolRenderer != null || !_modelledReel)
            && (_spoolRenderer ?? _builtSpoolRenderer).sharedMaterial.GetColor("_Color") == _line.Color
            && _line.Color == _inRodLine.Color;

        internal float SmokeRodLength => TipRestLocal.y - _buttY;

        /// <summary>The shown rod's butt end along the rod frame: a factory rod's own (its json), else the Godot frame's.</summary>
        internal float ButtLocal => _buttY;
        internal Vector3 SmokeSpoolCentre => (_spoolRenderer ?? _builtSpoolRenderer).bounds.center;
        internal Transform SmokeReelSeat => _reelMount.Socket;
        internal Vector3 SmokeReelFoot =>
            (_modelledReel ? _reelModel : _builtReel).TransformPoint(ReelMount.FootDatum);

        private void NewBiteTimer()
        {
            var ctx = Context(DepthHere);
            float attraction = BiteModel.Attraction(SpeciesHere, ctx);
            // LineShyness: in clear water and good light the fish see the line better
            float vis = LineShyness.Effective(EndVisibility, Clarity, Day.Light);
            // uniform between half and one and a half times the mean wait (as WaitSeconds' 4..12 s round 8 s)
            _biteTimer = MeanWait(Method, attraction, vis, _bobber.position) * _rng.Range(0.5f, 1.5f);
        }

        /// <summary>
        /// The spinning retrieve (FishingRod.TickSpinning): the lure runs at the depth its speed gives (Shift: faster), sinks
        /// when the reel stands, hops on a twitch (RMB), snags among sunken wood; a snag is jerked (RMB: often free, now and
        /// then the line gives) or pulled (LMB held: frees it or, after a few seconds, breaks the line). Returns true when the
        /// end tackle left the water (handled).
        /// </summary>
        private bool TickLure(float dt, bool lmb, bool rmbDown, ref Vector3 p)
        {
            var lure = Lure!;
            float wood = 0f;
            foreach (var (wx, wz, r) in Forest.SunkenWood)
                wood = Mathf.Max(wood, Structure.WoodAt(new[] { new SunkenWood(wx, wz, r) }, p.x, p.z));
            lure.SnagFactor = Structure.SnagFactor(wood);
            if (lure.Snagged)
            {
                SnagResult result = SnagResult.Stuck;
                if (rmbDown)
                {
                    result = lure.Jerk(_rng);
                    Profile.LineWear[Profile.Line] = Mathf.Min(Profile.WearOf(Profile.Line) + LineWear.PerSnagJerk, LineWear.Max);
                    Twitch(0.5f);
                }
                else if (lmb)
                {
                    result = lure.Pull(_rng, dt);
                    Profile.LineWear[Profile.Line] = Mathf.Min(Profile.WearOf(Profile.Line) + LineWear.PerSnagPullSecond * dt, LineWear.Max);
                }
                if (result == SnagResult.Freed)
                    Said?.Invoke("Przynęta odczepiona.");
                else if (result == SnagResult.Broke)
                {
                    Said?.Invoke("Zaczep! Żyłka pękła — przynęta została na dnie.");
                    Cue?.Invoke(Core.Audio.OneShot.LineSnap, 1f);
                    if (!SpinRod) Profile.Destroy(Profile.Hook);
                    Profile.UseBait();
                    Reset();
                    return true;
                }
                return false;
            }
            if (rmbDown)
            {
                // a twitch: the lure darts towards the angler (the slack goes first) and flashes
                float dart = TakeUpSlack(lure.Twitch());
                var toAngler = Flat(Player.transform.position - p);
                if (toAngler.sqrMagnitude > 1e-4f)
                    p += toAngler.normalized * dart;
                Twitch(0.3f);
            }
            float retrieve = lmb ? RetrieveRate : 0f;
            bool wasSnagged = lure.Snagged;
            lure.Step(dt, retrieve, Mathf.Max(DepthHere, 0.05f), _rng);
            if (!wasSnagged && lure.Snagged)
            {
                Said?.Invoke("Zaczep! RMB: szarpnij, LMB: ciągnij.");
                if (!SpinRod) Profile.HookDull[Profile.Hook] = Mathf.Min(Profile.DullOf(Profile.Hook) + HookWear.Snag(Hook?.Stars ?? 3), HookWear.Max);
            }
            return false;
        }

        private void TickWaiting(float dt, bool lmb, bool rmbDown)
        {
            var p = _bobber.position;
            if (Lure != null && State == RodState.Waiting && TickLure(dt, lmb, rmbDown, ref p))
                return;
            // retrieve: the float/feeder comes in, the lure works (the first turn of the crank closes an open bail)
            if (lmb && _bailManual)
                lmb = false;
            if (lmb && State == RodState.Waiting && !Snagged)
            {
                float speed = RetrieveRate;
                var toAngler = Flat(Player.transform.position - p);
                // out at the bank, at the angler, or wound up to the tip: the end tackle hanging under it is lifted out
                // (the user's play test of 0.22: the float came in under the tip, 2-3 m out over the water, and stayed
                // there while the reel turned on, the line standing at 5.7 m)
                bool underTip = _tip != null && Flat(LineExit - p).magnitude < 0.8f;
                if (toAngler.magnitude < 2.2f || underTip || World.Lake.HeightAt(p.x, p.z) > -0.08f)
                {
                    Said?.Invoke("Zestaw wyjęty z wody.");
                    Reset();
                    return;
                }
                // the slack lying on the water is taken up first; only then does the end tackle come in
                SmokeWound += speed * dt;
                float pull = TakeUpSlack(speed * dt);
                if (pull > 0f && _tip != null)
                {
                    // the wound metres shorten the line from the tip; the end tackle comes in along the water by as much
                    // as keeps it on that shorter line (a little more than the metres: the line slants down from the tip)
                    var tip = LineExit;
                    float drop = Mathf.Abs(p.y - tip.y);
                    float along = Mathf.Max(TipDistance() - pull, drop + 0.01f);
                    float flatNow = Flat(p - tip).magnitude;
                    float flatNew = Mathf.Sqrt(Mathf.Max(along * along - drop * drop, 0f));
                    p += toAngler.normalized * Mathf.Max(flatNow - flatNew, 0f);
                    _lineLength = Mathf.Max(_lineLength - pull, along);
                }
                // a spinning lure twists the line as it is drawn (a swivel takes most of it out)
                if (Method == FishingMethod.Spinning && Bait != null && pull > 0f)
                {
                    var family = FishingSim.Core.Methods.Method.FamilyOf(Bait.AffinityAs);
                    float twist = LineTwist.PerMetre(family, Profile.HasAccessory("kretlik")) * pull;
                    Profile.LineTwist[Profile.Line] = Mathf.Min(Profile.TwistOf(Profile.Line) + twist, LineTwist.Max);
                }
                DepthHere = -World.Lake.HeightAt(p.x, p.z);
                _lineSlack = Mathf.MoveTowards(_lineSlack, 0f, dt * 2f);
            }
            float surface = Waves.HeightAt(p.x, p.z, Time.time);
            float y = Method switch
            {
                FishingMethod.Float => surface - 0.01f - _dip * 0.21f,
                FishingMethod.Spinning => Lure != null ? Mathf.Max(surface - Lure.Depth, -DepthHere + (Profile.Mode == RigMode.DropShot ? Mathf.Min(.35f,DepthHere*.8f) : .03f)) : Mathf.Max(surface - 0.5f, -DepthHere + 0.1f),
                _ => -DepthHere + 0.05f,
            };
            // a running bite slides the float away across the water before it goes under
            if (State == RodState.Bite && Method == FishingMethod.Float && Style == BiteStyle.Run && _run > 0f)
            {
                var away = Flat(p - Player.transform.position).normalized;
                p += away * dt * 0.45f * _run;
            }
            _bobber.position = new Vector3(p.x, y, p.z);
            // a lifting bite lays the float flat on the water
            _bobber.rotation = Quaternion.Euler(_tilt * 85f, 0f, 0f);
            // the line never stretches: with the bail open it follows off the spool when the end tackle drifts off; with the
            // bail shut the tip moving away (the rod swung, lifted) draws the end tackle towards it over the water instead
            // (the user's play test of 0.22.5: swinging the rod after the cast let line off as if the bail were open)
            float tipDistance = TipDistance();
            if (tipDistance > _lineLength)
            {
                float excess = tipDistance - _lineLength;
                var toTip = _tip != null ? Flat(LineExit - _bobber.position) : Vector3.zero;
                // (only while no fish is at it: a nibbling or biting fish takes line as before; drawing the float back
                // from under a fish made the strike's line short of the fish and the hook opened, view3 r67)
                if (_bailOpen < 0.5f && State == RodState.Waiting && toTip.sqrMagnitude > 1e-4f)
                {
                    // in along the water by as much as puts it back on the line's length from the tip
                    float drop = Mathf.Abs(_bobber.position.y - LineExit.y);
                    float flatNow = toTip.magnitude, flatNew = Mathf.Sqrt(Mathf.Max(_lineLength * _lineLength - drop * drop, 0f));
                    var at = _bobber.position + toTip / flatNow * Mathf.Clamp(flatNow - flatNew, 0f, flatNow);
                    _bobber.position = at;
                    DepthHere = -World.Lake.HeightAt(at.x, at.z);
                    SmokeDrawn += excess;
                    // what the flat step could not take (the tip straight above) stays line off the spool
                    float left = TipDistance() - _lineLength;
                    if (left > 0f)
                    {
                        SmokePaid += left;
                        _lineLength += left;
                    }
                }
                else
                {
                    SmokePaid += excess;
                    _lineLength = tipDistance;
                }
            }

            // a panel over the view (the F1 card, the map, the journal, the pause menu): no bite comes and one under way lets
            // the bait go untouched (Codex on 0.22.1: a bite under the help card took a worm the angler never saw)
            if (Blocked && State is RodState.Nibble or RodState.Bite)
            {
                _tilt = 0f;
                _run = 0f;
                _dip = 0f;
                Species = null;
                NewBiteTimer();
                Set(RodState.Waiting);
                return;
            }
            // the bite clock runs while the bait waits (a lure only while it is drawn)
            if (State == RodState.Waiting)
            {
                if (Blocked)
                {
                    _dip = Mathf.MoveTowards(_dip, 0f, dt * 3f);
                    return;
                }
                if (Method == FishingMethod.Spinning && Lure != null && Rod != null)
                    // the lure's play drives the bite clock: its quality, a falling jig, the flash after a twitch, the colours
                    _biteTimer -= dt * Lure.BitePace * FishingSim.Core.Methods.Method.LureRodMatch(Rod.Kind) * 2f * ConditionPace * LureAppeal;
                else if (Method != FishingMethod.Spinning)
                    _biteTimer -= dt * ConditionPace * BaitPace * GroundbaitPace;
                if (rmbDown && Method != FishingMethod.Spinning)
                    Said?.Invoke("Nic nie bierze.");
                if (_biteTimer <= 0f && !SmokeNoBites && !(_parked && SpinRod))
                {
                    Species = BiteModel.Pick(SpeciesHere, Context(DepthHere), _rng);
                    if (Species == null)
                    {
                        NewBiteTimer();
                        return;
                    }
                    Weight = BiteModel.RollWeight(Species, Hook?.Size ?? 5f, _rng);
                    if (Method == FishingMethod.Spinning)
                    {
                        StartFight(1f);
                        return;
                    }
                    _nibbleLeft = 0.8f + _rng.NextFloat() * 2.5f;
                    Set(RodState.Nibble);
                }
                _dip = Mathf.MoveTowards(_dip, 0f, dt * 3f);
                return;
            }
            if (State == RodState.Nibble)
            {
                // little plucks at the float / the quiver tip (small fish pluck quicker and harder)
                float pluck = Style == BiteStyle.Pluck ? 0.5f : 0.35f;
                _dip = Mathf.Max(0f, Mathf.Sin(_stateTime * (Style == BiteStyle.Pluck ? 14f : 9f)) * pluck * (_rng.NextFloat() < 0.5f ? 1f : 0.4f));
                if (Method != FishingMethod.Float && _rng.NextFloat() < dt * 3f)
                    Twitch(Method == FishingMethod.Spinning ? 0.25f : 0.45f);      // the quiver tip plucks (the float shows bites on its own)
                if (rmbDown)
                {
                    Said?.Invoke("Za wcześnie! Ryba uciekła.");
                    Missed(keepBait: 0.6f);
                    return;
                }
                _nibbleLeft -= dt;
                if (_nibbleLeft <= 0f)
                    Set(RodState.Bite);
                return;
            }
            // Bite (FishingRod.FloatBite): by the species' style the float goes under, is pulled under in a short tug, rises
            // and lies flat (a bait lifted off the bottom), or slides away and then goes under; the tip pulls round
            if (Method == FishingMethod.Float)
                switch (Style)
                {
                    case BiteStyle.Lift:
                        _dip = Mathf.MoveTowards(_dip, -0.6f, dt * 2f);
                        _tilt = Mathf.MoveTowards(_tilt, 1f, dt * 1.6f);
                        break;
                    case BiteStyle.Run:
                        _run = Mathf.MoveTowards(_run, 1f, dt * 2f);
                        _dip = _stateTime > 0.7f ? Mathf.MoveTowards(_dip, 1f, dt * 4f) : 0.15f;
                        break;
                    case BiteStyle.Pluck:
                        _dip = Mathf.MoveTowards(_dip, 1f, dt * 9f);
                        break;
                    default:
                        _dip = Mathf.MoveTowards(_dip, 1f, dt * 5f);
                        break;
                }
            else
                _dip = Mathf.MoveTowards(_dip, 1f, dt * 5f);
            // the hook window: longer in warm water, shorter in cold (WaterTemperature.WindowFactor at the bait)
            float window = FishingSim.Core.Methods.Method.HookWindow(Method) * WaterTemperature.WindowFactor(BaitTemperature) + 0.4f;
            // a float is ready to strike only once it is under (or lying flat on a lift): sooner the fish only feels it
            bool ready = Method != FishingMethod.Float || _dip >= 0.9f || (Style == BiteStyle.Lift && _tilt >= 0.85f);
            if (rmbDown && !ready)
            {
                Said?.Invoke("Za wcześnie! Ryba uciekła.");
                Missed(keepBait: 0.6f);
                return;
            }
            if (rmbDown)
            {
                float lateness = Mathf.Clamp01(_stateTime / window);
                // Strike.Efficiency: a long stretchy line and slack lose the strike's force; a loose drag too
                float efficiency = Strike.Efficiency(Distance, LineItem?.Stretch ?? 0.5f, Slack)
                    * Strike.DragFactor(DragSetting * (Reel?.DragMax ?? 3f));
                float chance = 0.95f * (1f - 0.4f * lateness) * efficiency * HookWear.SetFactor(Profile.DullOf(Profile.Hook))
                    * HookQuality.HoldFactor(Profile.BentOf(Profile.Hook));
                if (_rng.NextFloat() < chance)
                    StartFight(1f - 0.4f * lateness);
                else
                {
                    Said?.Invoke("Niedocięta! Ryba się spięła.");
                    Missed(keepBait: 0.35f);
                }
                return;
            }
            if (_stateTime > window + (_parked ? 4f : 0f))
            {
                Said?.Invoke(Method == FishingMethod.Float ? "Spławik wypłynął: ryba zerwała przynętę." : "Ryba odpuściła.");
                Missed(keepBait: 0.35f);
            }
        }

        private void Missed(float keepBait)
        {
            _tilt = 0f;
            _run = 0f;
            if (_rng.NextFloat() > keepBait)
                Profile.UseBait();
            Species = null;
            _dip = 0f;
            if (Missing() != null)
            {
                Reset();
                return;
            }
            NewBiteTimer();
            Set(RodState.Waiting);
        }

        private void StartFight(float hold)
        {
            var reel = Reel!;
            var line = LineItem!;
            var rod = Rod!;
            float shock = Mathf.Min(rod.ShockAbsorb + 0.12f * line.Stretch, 0.5f);
            var gear = new FightGear(reel.DragMax, EffectiveLimit, shock, reel.ReelSpeed, SpoolCapacityNow, Core.Physics.SpoolCapacity.CoreRatio(_capSize));
            var to = Flat(_bobber.position - Player.transform.position);
            _origin = Player.transform.position;
            _hookedAt = _bobber.position;
            _tilt = 0f;
            _run = 0f;
            _bobber.rotation = Quaternion.identity;
            _jumpTime = -1f;
            _fightEyeLive = false;
            _weedTime = 0f;
            Disturbance.Add(0.3f);       // a fish thrashing on the hook frightens the others
            Fight = new FightModel(FishProfile.From(Species!, Weight), gear, _rng, Mathf.Max(to.magnitude, 2.5f), Mathf.Atan2(to.x, to.z), DragSetting)
            {
                HookHold = SpinRod ? hold : hold * HookQuality.HoldFactor(Profile.BentOf(Profile.Hook)),
            };
            ShowFishModel(Species!);
            float length = Species!.LengthRef * Mathf.Pow(Mathf.Max(Weight, 0.005f), 0.33f);
            _fish.localScale = Vector3.one * Mathf.Clamp(length, 0.08f, 2.2f);
            _fish.gameObject.SetActive(true);
            Cue?.Invoke(Core.Audio.OneShot.Strike, 1f);
            Twitch(0.9f);
            Set(RodState.Fight);
        }

        private void TickFight(float dt, bool reeling, bool lifting)
        {
            var fight = Fight!;
            var outcome = fight.Step(dt, DragSetting, reeling, lifting);
            // the load wears the line (more near its breaking point) and, above the steel's yield (lower on a cheap
            // hook), bends the hook; both hold less from that moment on
            if (LineItem != null)
                Profile.LineWear[Profile.Line] = Mathf.Min(Profile.WearOf(Profile.Line) + LineWear.FromLoad(fight.Tension, LineItem.Strength, dt), LineWear.Max);
            if (Hook is { } hookNow)
            {
                float before = Profile.BentOf(Profile.Hook);
                float after = HookQuality.Bend(before, fight.Tension, hookNow.Strength, hookNow.Stars, dt);
                if (after > before)
                    WearHook(hookNow, after - before);
                // bent all the way open: the fish slides off
                if (HookQuality.Worn(after))
                {
                    Cue?.Invoke(Core.Audio.OneShot.LineSnap, 0.6f);
                    Said?.Invoke($"Haczyk {hookNow.Label} rozgiął się do końca i ryba spadła. Haczyk do wyrzucenia.");
                    if (!SpinRod) Profile.Destroy(Profile.Hook);
                    Profile.UseBait();
                    LoseFish();
                    return;
                }
            }
            UpdateLimits();
            fight.EffectiveLimit = EffectiveLimit;
            if (outcome == FightOutcome.Ongoing)
            {
                // a leap: the fish clears the water and shakes its head; a rod held high (or a weakly set hook) loses it
                if (_jumpTime < 0f && fight.Distance < 30f && _rng.NextFloat() < dt * (0.02f + 0.08f * (Species?.Aggression ?? 0.5f)) * (fight.Bursting ? 3f : 1f))
                    StartLeap(_rng.NextFloat() < 0.65f);
                if (_jumpTime >= 0f)
                {
                    float before = _jumpTime;
                    _jumpTime = SmokeLeapHold ?? _jumpTime + dt;
                    // out of the water with a splash; at the top it shakes its head (a rod held high or a weak hold loses it)
                    if (before < _leap.Rise && _jumpTime >= _leap.Rise)
                        Cue?.Invoke(Core.Audio.OneShot.SmallSplash, 0.7f);
                    if (before < _leap.Top && _jumpTime >= _leap.Top && SmokeLeapHold == null)
                    {
                        float load = fight.Tension / Mathf.Max(fight.PeakPull, 0.1f);
                        if (_rng.NextFloat() < Jumps.ThrowChance(lifting, fight.HookHold, load))
                        {
                            Said?.Invoke("Ryba wyskoczyła z wody i wypięła się.");
                            LoseFish();
                            return;
                        }
                    }
                    if (before < _leap.Entry && _jumpTime >= _leap.Entry)
                        Cue?.Invoke(Core.Audio.OneShot.SmallSplash, 1f);
                    if (_jumpTime >= _leap.Duration && SmokeLeapHold == null)
                        _jumpTime = -1f;
                }
                // a small fish on the line can be grabbed by a pike, perch or zander (PreyAttack)
                if (Species != null && PreyAttack.IsPrey(Species.SpeciesName, Weight) && _rng.NextFloat() < PreyAttack.ChancePerSecond(PredatorPresence()) * dt)
                {
                    PredatorTakes();
                    return;
                }
                // in a weed bed or among sunken branches the line tangles unless the rod is lifted to drag it out
                var at = _origin + new Vector3(fight.Position.X, 0f, fight.Position.Y);
                var (cover, _) = StructureAt(at.x, at.z);
                if (cover > 0.6f && !lifting)
                {
                    _weedTime += dt;
                    if (_weedTime > Structure.TangleSeconds)
                    {
                        Said?.Invoke("Ryba wplątała żyłkę w zielsko i się zerwała.");
                        if (!SpinRod) Profile.Destroy(Profile.Hook);
                        LoseFish();
                        return;
                    }
                }
                else
                    _weedTime = Mathf.Max(0f, _weedTime - dt * 2f);
            }
            var pos = _origin + new Vector3(fight.Position.X, 0f, fight.Position.Y);
            float surface = Waves.HeightAt(pos.x, pos.z, Time.time);
            float depthAt = -World.Lake.HeightAt(pos.x, pos.z);
            float swim = Mathf.Lerp(-0.6f, -0.12f, Mathf.Clamp01(1f - fight.Distance / 25f));
            swim = Mathf.Max(swim, -Mathf.Max(depthAt - 0.15f, 0.05f));
            if (_jumpTime >= 0f)
            {
                // the leap: nose up out of the water, curled, shaking its head at the top, tipping over and falling
                // back on its side or nose first (Leap)
                var leap = _leap.At(_jumpTime, swim);
                float shakeYaw = _fishPose != null ? _fishPose.Leap(dt, leap.Curl, leap.Shake, LineExit) : 0f;
                _fish.position = new Vector3(pos.x, surface + leap.Y, pos.z);
                _fish.rotation = Quaternion.Euler(-leap.Pitch, fight.Heading * Mathf.Rad2Deg + shakeYaw, leap.Roll);
            }
            else
            {
                _fish.position = new Vector3(pos.x, surface + swim, pos.z);
                _fish.rotation = Quaternion.Euler(0f, fight.Heading * Mathf.Rad2Deg, Mathf.Sin(Time.time * 9f) * 8f);
                _fishPose?.Swim(dt, fight.Motion.Length(), fight.Stamina, fight.Bursting, LineExit);
            }
            if (Method != FishingMethod.Float)
                _bobber.position = Vector3.Lerp(_bobber.position, new Vector3(pos.x, surface, pos.z) + (_origin - pos).normalized * 0.4f, 1f - Mathf.Exp(-dt * 10f));
            _lineSlack = fight.LineSlack ? 0.6f : 0f;
            switch (outcome)
            {
                case FightOutcome.Landed:
                    Cue?.Invoke(Core.Audio.OneShot.Catch, 1f);
                    _lastFightSeconds = fight.Elapsed;
                    // every fish wears the line a little and blunts the hook; the fight takes some twist out
                    Profile.LineWear[Profile.Line] = Mathf.Min(Profile.WearOf(Profile.Line) + LineWear.PerFish, LineWear.Max);
                    if (!SpinRod) Profile.HookDull[Profile.Hook] = Mathf.Min(Profile.DullOf(Profile.Hook) + HookWear.PerFish(Weight, Hook?.Stars ?? 3), HookWear.Max);
                    if (Hook is { } usedHook)
                    {
                        // worn out: it held this fish, but it goes to the bin
                        if (HookQuality.Worn(Profile.BentOf(Profile.Hook)))
                        {
                            Said?.Invoke($"Haczyk {usedHook.Label} jest zużyty i wygięty. Do wyrzucenia.");
                            if (!SpinRod) Profile.Destroy(Profile.Hook);
                        }
                    }
                    Profile.LineTwist[Profile.Line] = Mathf.Max(0f, Profile.TwistOf(Profile.Line) - LineTwist.FightRelief(fight.Elapsed));
                    // the swim is fished a little more; a shoaling fish's shoal stays about
                    Swim.Add(_hookedAt.x, _hookedAt.z, Profile.Clock + 1f);
                    if (Species != null && Shoals.IsShoaling(Species.SpeciesName))
                        Shoal.Add(Species.SpeciesName, _hookedAt.x, _hookedAt.z, Profile.Clock);
                    Profile.UseBait();
                    Set(RodState.Landed);
                    _fishPose?.Unhook();
                    _bobber.gameObject.SetActive(false);
                    _line.gameObject.SetActive(false);
                    Landed?.Invoke();
                    break;
                case FightOutcome.LineBroke:
                    BreakTackle();
                    break;
                case FightOutcome.SpooledOut:
                    Said?.Invoke("Ryba wybrała całą żyłkę ze szpuli i ją zerwała. Żyłka i haczyk stracone.");
                    Profile.Destroy(Profile.Line);
                    if (!SpinRod) Profile.Destroy(Profile.Hook);
                    LoseFish();
                    break;
                case FightOutcome.HookThrown:
                    Said?.Invoke("Ryba wypięła się z haczyka.");
                    LoseFish();
                    break;
            }
        }

        /// <summary>A leap of the hooked fish: higher for a longer fish, falling on its side or nose first.</summary>
        private void StartLeap(bool onSide)
        {
            float length = Species != null ? Species.LengthRef * Mathf.Pow(Mathf.Max(Weight, 0.005f), 0.33f) : 0.4f;
            _leap = Leap.Make(length, _rng.NextFloat(), onSide, _rng.NextFloat() < 0.5f ? -1f : 1f);
            _jumpTime = 0f;
        }

        /// <summary>For the smoke test: a leap now (on its side or nose first), held at <see cref="SmokeLeapHold"/> seconds.</summary>
        internal void SmokeLeap(bool onSide)
        {
            if (State == RodState.Fight)
                StartLeap(onSide);
        }

        /// <summary>For the smoke test: the float's bottom eye (where the line goes on under it), the rig's hook (the
        /// fish's mouth in the fight), whether the hook lies on the bottom, the hooked fish's heading.</summary>
        internal Vector3 SmokeFloatEye => _bobber.TransformPoint(Vector3.down * .07f);
        internal Vector3 SmokeRigHook => _floatRig.HookAt;
        internal string SmokeRigModels => _floatRig.Describe();
        internal bool SmokeRigSettled => _floatRig.Settled;
        internal bool SmokeRigOnBottom => _floatRig.OnBottom;
        internal Vector3 SmokeFishHeading => Fight is { } f ? new Vector3(Mathf.Sin(f.Heading), 0f, Mathf.Cos(f.Heading)) : Vector3.forward;

        /// <summary>For the smoke test: the leap stands still at this many seconds (null: it runs).</summary>
        internal float? SmokeLeapHold { get; set; }

        /// <summary>The leap in progress (Duration 0 when none).</summary>
        internal Leap SmokeLeapShape => _jumpTime >= 0f ? _leap : default;

        /// <summary>The hooked fish's pitch above the horizon (degrees, + nose up) and roll, for the smoke test's log.</summary>
        internal (float Pitch, float Roll, float Height) SmokeFishAttitude()
        {
            var f = _fish.forward;
            float pitch = Mathf.Asin(Mathf.Clamp(f.y, -1f, 1f)) * Mathf.Rad2Deg;
            float roll = Vector3.SignedAngle(Vector3.ProjectOnPlane(Vector3.up, f), _fish.up, f);
            return (pitch, roll, _fish.position.y - Waves.HeightAt(_fish.position.x, _fish.position.z, Time.time));
        }

        private Vector3 _fightEye;
        private bool _fightEyeLive;

        /// <summary>
        /// The float in the fight: the depth setting of line runs taut from its eye to the fish's mouth. A fish deeper
        /// than that drags the float under on the straight line from the rod; else the float rides the water that length
        /// from the fish, on the rod's side. It stands as the two lines at its eye pull it.
        /// </summary>
        private void PlaceFloatInFight(float dt)
        {
            var hook = HookPosition;
            var tip = LineExit;
            var toTip = tip - hook;
            float length = Mathf.Min(FloatDepth, toTip.magnitude * 0.9f);
            float rest = Waves.HeightAt(hook.x, hook.z, Time.time) - 0.08f;       // the eye of a float riding the water
            var eye = hook + toTip.normalized * length;
            bool taut = Fight is { } fight && UnderLoad(fight);
            if (!taut && eye.y > rest)
            {
                float dy = rest - hook.y;
                var flat = Flat(toTip);
                var dir = flat.sqrMagnitude > 1e-6f ? flat.normalized : Vector3.forward;
                eye = new Vector3(hook.x, rest, hook.z) + dir * Mathf.Sqrt(Mathf.Max(length * length - dy * dy, 0f));
                eye.y = Waves.HeightAt(eye.x, eye.z, Time.time) - 0.08f;
            }
            _fightEye = !taut && _fightEyeLive ? Vector3.Lerp(_fightEye, eye, 1f - Mathf.Exp(-dt * 14f)) : eye;
            _fightEyeLive = true;
            var pull = (hook - _fightEye).normalized + (tip - _fightEye).normalized;
            var up = (Vector3.up * 0.6f - pull).normalized;
            if (up.sqrMagnitude < 0.5f)
                up = Vector3.up;
            _bobber.rotation = Quaternion.FromToRotation(Vector3.up, up);
            _bobber.position = _fightEye + up * 0.07f;
        }

        private GameObject? _fishModel;
        private FishSwim? _fishSwim;

        /// <summary>For the smoke test: seconds added to the landed fish's time in the air (how dry its skin is).</summary>
        internal float SmokeAirSeconds { get; set; }

        /// <summary>For the smoke test: the shown fish's model (null when the built fish stands in).</summary>
        internal Transform? SmokeFishModel => _fishModel != null ? _fishModel.transform : null;
        private HookedFishPose? _fishPose;

        /// <summary>The species' Meshy model when there is one (assets/fish/meshy), else the built fish.</summary>
        private void ShowFishModel(FishSpecies sp)
        {
            _fishPose?.Release();
            if (_fishModel != null)
                Destroy(_fishModel);
            string id = System.IO.Path.GetFileNameWithoutExtension(sp.ResourcePath);
            _fishModel = ModelLibrary.Fish(id);
            _fishSwim = _fishModel != null ? _fishModel.GetComponent<FishSwim>() : null;
            if (_fishModel != null)
                _fishModel.transform.SetParent(_fish, false);
            else
                _fishMesh.sharedMesh = FishMesh.For(sp);
            _fishMesh.gameObject.SetActive(_fishModel == null);
            _fishPose = new GameObject("Hooked fish rig").AddComponent<HookedFishPose>();
            _fishPose.transform.SetParent(_fish, false);
            _fishPose.Bind(_fishModel != null ? _fishModel.transform : _fishMesh.transform, Hook?.RealSize ?? 10);
        }

        /// <summary>How many predators the lake holds (tendency x abundance of PreyAttack.Predators).</summary>
        internal float SmokePredatorPresence => PredatorPresence();

        private float PredatorPresence()
        {
            float sum = 0f;
            foreach (var (name, tendency) in PreyAttack.Predators)
                sum += tendency * World.Lake.Location.AbundanceOf(name);
            return sum;
        }

        /// <summary>
        /// FishingRod.PredatorTakes: a predator grabs the little fish on the line; the fight goes on with it (a big one, as
        /// on a live bait), hooked less firmly.
        /// </summary>
        public void PredatorTakes()
        {
            if (Fight == null || Species == null)
                return;
            var choices = new List<(FishSpecies Sp, float W)>();
            float total = 0f;
            foreach (var sp in SpeciesHere)
                if (PreyAttack.Predators.TryGetValue(sp.SpeciesName, out float tendency) && sp.SpeciesName != Species.SpeciesName)
                {
                    float w = tendency * World.Lake.Location.AbundanceOf(sp.SpeciesName);
                    if (w > 0f)
                    {
                        choices.Add((sp, w));
                        total += w;
                    }
                }
            if (choices.Count == 0)
                return;
            float roll = _rng.NextFloat() * total;
            var predator = choices[^1].Sp;
            foreach (var (sp, w) in choices)
            {
                roll -= w;
                if (roll <= 0f)
                {
                    predator = sp;
                    break;
                }
            }
            string prey = Species.SpeciesName;
            var old = Fight;
            Species = predator;
            Weight = BiteModel.RollWeight(predator, (Hook?.Size ?? 5f) + BaitSize.HookShift("livebait"), _rng);
            var reel = Reel!;
            var rod = Rod!;
            var line = LineItem!;
            float shock = Mathf.Min(rod.ShockAbsorb + 0.12f * line.Stretch, 0.5f);
            var gear = new FightGear(reel.DragMax, EffectiveLimit, shock, reel.ReelSpeed, SpoolCapacityNow, Core.Physics.SpoolCapacity.CoreRatio(_capSize));
            Fight = new FightModel(FishProfile.From(predator, Weight), gear, _rng, Mathf.Max(old.Distance, 2.5f), old.FishAngle, DragSetting)
            {
                HookHold = PreyAttack.Hold,
            };
            ShowFishModel(predator);
            float length = predator.LengthRef * Mathf.Pow(Mathf.Max(Weight, 0.005f), 0.33f);
            _fish.localScale = Vector3.one * Mathf.Clamp(length, 0.08f, 2.2f);
            Twitch(1.2f);
            Cue?.Invoke(Core.Audio.OneShot.Strike, 1f);
            Said?.Invoke($"{predator.SpeciesName} chwycił holowaną rybę ({prey})!");
        }

        /// <summary>
        /// What the tackle holds now (kg): a worn line (LineWear.Strength) and a bent hook (HookQuality.Strength) hold
        /// less. ApplyTackle and every fight tick (both wear during the fight) call it.
        /// </summary>
        private void UpdateLimits()
        {
            var rod = Rod;
            var line = LineItem;
            var hook = Hook;
            float lineHold = line != null ? LineWear.Strength(line.Strength, Profile.WearOf(Profile.Line)) : 1f;
            if (_leader != null) lineHold = Mathf.Min(lineHold, _leader.Strength);
            float hookHold = SpinRod ? float.MaxValue : hook != null ? HookQuality.Strength(hook.Strength, Profile.BentOf(Profile.Hook)) : 1f;
            EffectiveLimit = Mathf.Min(lineHold, Mathf.Min(rod?.MaxLoad ?? 1f, hookHold));
            LineLimit = Mathf.Min(lineHold, hookHold);
            RodLimit = rod?.MaxLoad ?? 1f;
        }

        /// <summary>Bends the hook in use a little more (Core/Methods/HookQuality); a banner when it starts to show.</summary>
        private void WearHook(HookData hook, float wear)
        {
            string id = Profile.Hook;
            float bent = Profile.BentOf(id), now = Mathf.Min(bent + wear, HookQuality.WornOut);
            Profile.HookBent[id] = now;
            _floatRig.Bent = now;
            if (bent < 0.4f && now >= 0.4f)
                Said?.Invoke($"Haczyk się wygina ({hook.Label}): rybę trzyma już słabiej.");
        }

        /// <summary>The weakest link breaks: a rod snaps, a line parts (hook lost with it) or a hook opens (worn ones sooner).</summary>
        private void BreakTackle()
        {
            Cue?.Invoke(Core.Audio.OneShot.LineSnap, 1f);
            float line = LineItem != null ? LineWear.Strength(LineItem.Strength, Profile.WearOf(Profile.Line)) : 0f;
            float rod = Rod?.MaxLoad ?? 0f;
            bool leaderFirst = _leader != null && _leader.Strength < line;
            if (leaderFirst) line = _leader!.Strength;
            float hook = SpinRod ? float.MaxValue : Hook != null ? HookQuality.Strength(Hook.Strength, Profile.BentOf(Profile.Hook)) : 0f;
            if (rod <= line && rod <= hook)
            {
                Said?.Invoke($"Wędka pękła! ({Rod?.DisplayName})");
                Profile.Destroy(Profile.Rod);
            }
            else if (hook < line)
            {
                Said?.Invoke(Profile.BentOf(Profile.Hook) >= 0.4f
                    ? "Wygięty haczyk rozgiął się do końca. Haczyk stracony."
                    : "Haczyk się rozgiął. Haczyk stracony.");
                if (!SpinRod) Profile.Destroy(Profile.Hook);
            }
            else
            {
                if (leaderFirst)
                {
                    Said?.Invoke("Przypon pękł! Ryba uciekła.");
                    if (!Profile.EquipmentTrial)
                    {
                        Profile.Destroy(Profile.Leader);
                        Profile.Leader = "";
                        _leader = null;
                    }
                }
                else Said?.Invoke(SpinRod ? "Żyłka pękła! Ryba uciekła." : "Żyłka pękła! Haczyk z przynętą został w rybie.");
                if (!SpinRod) Profile.Destroy(Profile.Hook);
            }
            Profile.UseBait();
            LoseFish();
        }

        private void LoseFish()
        {
            Fight = null;
            Species = null;
            _fish.gameObject.SetActive(false);
            Reset();
            Profile.Save();
        }

        /// <summary>The landed fish: kept in the keepnet or released (from the catch panel). Returns the competences it
        /// completed (Core/Career); kept or released, the fish gives the same XP.</summary>
        public List<Career.Competence> Decide(bool keep)
        {
            if (State != RodState.Landed || Species == null)
                return new List<Career.Competence>();
            if (keep && !BagLimits.MayKeep(Species.SpeciesName, Profile.KeptOf(Species.SpeciesName)))
            {
                Said?.Invoke($"Limit dzienny: {Species.SpeciesName} — tylko {BagLimits.LimitOf(Species.SpeciesName)} szt. dziennie. Ryba wraca do wody.");
                keep = false;
            }
            bool newSpecies = !Profile.Records.ContainsKey(Species.SpeciesName);
            Profile.AddCatch(Species, Weight);
            var (cover, _) = StructureAt(_hookedAt.x, _hookedAt.z);
            var lake = World.Lake;
            var done = Profile.Complete(new Career.CatchFacts(Species.SpeciesName, Weight, Species.MaxWeight, Method.ToString(),
                Boat.Aboard, Day.Period == DayPeriod.Night, lake.DepthAt(_hookedAt.x, _hookedAt.z), cover, _lastFightSeconds,
                Profile.Location, lake.Location.DisplayName, Profile.Records.Count, newSpecies));
            if (keep)
                Profile.KeptToday[Species.SpeciesName] = Profile.KeptOf(Species.SpeciesName) + 1;
            if (keep)
                Profile.Keepnet.Add(new KeptFish { Species = Species.SpeciesName, Name = Species.DisplayNameOr(), Weight = Weight });
            else
                Swim.Add(_hookedAt.x, _hookedAt.z, Profile.Clock, SwimPressure.Released - 1f);  // a released fish counts half
            Fight = null;
            Species = null;
            _fish.gameObject.SetActive(false);
            Reset();
            Profile.Save();
            return done;
        }

        private float _lastFightSeconds;

        public void Reset()
        {
            if (_bobber == null)
                return;   // not built yet (Start runs after the game's first map load begins)
            if (_hanging) ClearHanging();
            _bobber.gameObject.SetActive(false);
            _line.gameObject.SetActive(false);
            _dip = 0f;
            _lineSlack = 1f;
            CastPower = 0f;
            Lure = null;
            _tilt = 0f;
            _run = 0f;
            Fight = null;
            Species = null;
            Weight = 0f;
            _lineLength = 0f;
            _ropeLive = false;
            if (_fish != null) _fish.gameObject.SetActive(false);
            if (_lure != null) _lure.SetActive(false);
            _floatRig.Hide();
            Set(RodState.Idle);
        }

        // ------------------------------------------------------------------ rod, line
        private void UpdateVisuals(float dt)
        {
            bool lineOut = State is RodState.Waiting or RodState.Nibble or RodState.Bite or RodState.Fight;
            // the bail opens for the cast and snaps shut when the line lands
            if (_bailManual && (Reeling || State is RodState.Fight or RodState.Landed))
                _bailManual = false;                                    // the crank flips the bail shut
            // the cast: opened by the left hand's index (the review of 0.22.3: it flipped open by itself 0.1 s into the
            // charge while the hand still held the knob), at the latest when the stroke starts
            if (State != RodState.Charging)
                _fingerOnBail = false;
            bool open = State == RodState.Charging && (CoreAnimations && _released || BailTouched || _fingerOnBail || !HandsDriven || _swing >= 0f) || State == RodState.Flying || _bailManual;
            // opened by the finger (about a third of a second), snapped shut by the crank's turn or after the cast
            SetBail(Mathf.MoveTowards(_bailOpen, open ? 1f : 0f, dt * (open ? (_bailManual ? 3.2f : 7f) : 9f)));
            // the drag knob: its full range is 3 turns (angler_anim_v05.json reel.drag_turns_full), tightened clockwise seen from the front
            if (_dragKnob != null)
                _dragKnob.localRotation = Quaternion.AngleAxis(-DragSetting * 3f * 360f, Vector3.up);
            _bitePull = Mathf.MoveTowards(_bitePull, State == RodState.Bite && Method == FishingMethod.Bottom ? 1f : 0f, dt * 3f);

            // the blank: every joint bends by the line's moment about it (RodBendModel), in the plane of the line
            if (_bendModel != null)
            {
                float load = BendLoad();
                Vector3 target = State == RodState.Fight ? HookPosition :
                    lineOut ? _bobber.position : _frame.position + Vector3.down * 10f;
                var straightTip = new Vector3(0f, BlankStart + _bendModel.Length, 0f);
                var dir = (_frame.InverseTransformPoint(target) - straightTip).normalized;
                var perp = dir - Vector3.up * dir.y;
                float side = perp.magnitude;
                var axis = side > 1e-4f ? Vector3.Cross(Vector3.up, perp / side) : Vector3.right;
                _bendModel.Step(dt, load, dir.y, side);
                var angles = _bendModel.Angles;
                for (int i = 0; i < _segments.Count && i < angles.Length; i++)
                    _segments[i].localRotation = Quaternion.AngleAxis(angles[i] * Mathf.Rad2Deg, axis);
            }

            // the rod lifts while charging and in the fight when lifting
            // charging: up to 60 degrees over half a second; the release swings it back fast (the cast's snap)
            // the cast: back with the power (0-100 %: the rod from where it is held to behind the head), in from the
            // first quarter second so a quick click still shows the rod going back
            // (since 0.22.6 only once the button is let go: the rod stays in the hold while the power is chosen, then goes
            // back with the fixed power through the preparation)
            float charge = State == RodState.Charging && _swing < 0f && _released
                ? Mathf.SmoothStep(0f, 1f, Mathf.Max(CastPower, 0.25f) * Mathf.Clamp01(_releasedFor / 0.35f)) : 0f;
            Lifting = !_parked && (Controls.Held(Act.Lift) || SmokeLift) && !Blocked && State is not (RodState.Charging or RodState.Flying or RodState.Landed);
            float lift = State == RodState.Charging && _swing < 0f ? -(_framed ? CastBack : CastLift) * charge
                : Lifting ? (SpinRod ? -61f : State == RodState.Fight ? -18f : -RaisedLift)
                // in the fight the rod is carried a little higher by the whole arm (smoke f: reeling in the fight the left
                // hand's knuckles sat under the frame's edge half of each turn of the crank)
                : State == RodState.Fight ? -FightCarry : 0f;
            if (_armKnown && CoreAnimations && State == RodState.Charging)
            {
                float loadPower = Mathf.SmoothStep(0f, 1f, CastPower);
                lift = -9f - 85f * loadPower;
            }
            float rate = State == RodState.Charging && _swing >= 0f ? 28f : 10f;
            // Use the live line load and crank phase. The hands follow the same frame
            // as the reel, without changing winding speed, drag or the cast trajectory.
            float tension = Fight != null && State == RodState.Fight
                ? Mathf.Clamp01(Fight.Tension / Mathf.Max(.05f, EffectiveLimit)) : 0f;
            _pull += (tension - _pull) * (1f - Mathf.Exp(-dt * 9f));
            _reelEffort += ((Reeling ? 1f : 0f) - _reelEffort) * (1f - Mathf.Exp(-dt * 8f));
            if (_armKnown && State is RodState.Fight or RodState.Waiting)
                lift += 3.8f * _pull - (Lifting && State == RodState.Fight ? 6f : 0f) - _reelEffort * (.65f + .38f * Mathf.Sin(_crankAngle - .4f));
            if (CoreAnimations && _armKnown && Swinging)
            {
                // Sample the launch clock directly. A second damper here made
                // the hands lag behind the departing tackle.
                float t = Mathf.Clamp01(_swing / SwingSeconds);
                float stroke = t * t * (2f - t);
                _liftShown = Mathf.Lerp(_strokeStart, Mathf.Max(_strokeStart * .36f, -34f), stroke);
                _forearmSpeed = Mathf.Min(205f, Mathf.Max(0f, -_strokeStart * 2.4f));
            }
            else if (dt > 0f)
                _liftShown = Mathf.SmoothDamp(_liftShown, lift, ref _forearmSpeed,
                    Swinging ? .065f : State == RodState.Flying ? .21f : .155f, 600f, dt);
            if (!Swinging) _strokeStart = _liftShown;
            // the charge and the swing after it: the arm's lift (the fight's lift keeps its wrist share)
            _castLift = State is RodState.Charging or RodState.Flying;
            if (_framed && _armKnown)
                ArmLift(_liftShown);
            else
            {
                _rodRoot.localRotation = Quaternion.Slerp(_rodRoot.localRotation, RestTurn(lift), 1f - Mathf.Exp(-dt * rate));
                if (_framed)
                    _rodRoot.localPosition = Vector3.Lerp(_rodRoot.localPosition, _framePos + CastHandsUp * charge, 1f - Mathf.Exp(-dt * rate));
                ArmElbowTarget = null;
            }

            ViewCarry = Vector3.zero;
            if (_framed && _armKnown && CoreAnimations && AnglerMotion.PlayerFirst != null && !Player.ThirdPerson)
            {
                float down = Mathf.DeltaAngle(0f, Player.Camera.transform.localEulerAngles.x);
                float carry = Mathf.SmoothStep(0f, 1f, (down - 42f) / (Player.BootsPitch - 42f));
                float overhead = Mathf.SmoothStep(0f, 1f, (-_liftShown - 30f) / 64f);
                ViewCarry = new Vector3(-.042f * carry, -.026f + .105f * carry, .024f) * (1f - .92f * overhead);
                // Keep the butt near the belt when lifting a spinning rod. Move both
                // wrist targets with the reel, preserving the angle of the blank.
                float high = SpinRod && !_castLift ? Mathf.SmoothStep(0f,1f,(-_liftShown - 18f) / 43f) : 0f;
                _spinCarry = Mathf.Lerp(_spinCarry, high, 1f - Mathf.Exp(-dt * 22f));
                ViewCarry += new Vector3(.012f, -.155f, -.025f) * _spinCarry;
                _rodRoot.localPosition += ViewCarry;
                // Rest to one side so the hanging hook clears the hand. Align
                // with the casting direction as the backswing develops.
                _inspect = Mathf.MoveTowards(_inspect, State == RodState.Idle ? 1f : 0f, dt * 2.2f);
                float show = Mathf.SmoothStep(0f, 1f, _inspect);
                if (show > 0f)
                {
                    var pivot = _rodRoot.parent.InverseTransformPoint(GripRight.position);
                    var tilt = Quaternion.Euler(-16f * show, -28f * show, 0f);
                    _rodRoot.localPosition = pivot + tilt * (_rodRoot.localPosition - pivot);
                    _rodRoot.localRotation = tilt * _rodRoot.localRotation;
                }
            }
            _ownRootPos = _rodRoot.localPosition;
            _ownRootRot = _rodRoot.localRotation;
            ApplyCastFrame();

            // the crank turns with the line wound in: the rotor lays 2 pi r of line a turn, 5.2 turns to one of the crank
            bool reeling = !_parked && (State == RodState.Fight || State == RodState.Waiting) && (Controls.Held(Act.Cast) && _mouseArmed || SmokeReel) && !Blocked;
            Reeling = reeling;
            if (reeling)
            {
                SetCrank(_crankAngle + dt * CrankTurns * 2f * Mathf.PI);     // the crank at the turns the line comes in by
                _crankRest = float.NaN;
            }
            else if (State is not (RodState.Charging or RodState.Flying))
                FinishTurn(dt);

            // the spool empties as the line goes out and fills as it is wound back
            float capacity = Mathf.Max(SpoolCapacityNow, 10f);
            bool outside = State is not (RodState.Idle or RodState.Charging or RodState.Landed);
            SetSpoolFill(1f - (outside ? Mathf.Min(UsedLine, capacity) : 0f) / capacity);
            // the drag pays out line: the spool turns at the line's speed over its radius and the ratchet clicks with it
            float payOut = State == RodState.Fight && Fight != null ? Fight.PayOut : 0f;
            float radius = Mathf.Max(SpoolRadiusNow, 0.005f);
            DragClicks = payOut / (2f * Mathf.PI * radius) * DragTeeth;
            if (payOut > 0f)
            {
                _spoolTurn = Mathf.Repeat(_spoolTurn + payOut * dt / radius, 2f * Mathf.PI * 64f);
                PlaceSpool();
            }

            // the line inside the rod: from the spool's lip through the guides to the tip-top, bending with the blank
            if (_inRodLine != null && _inRodLine.gameObject.activeSelf)
                _inRodLine.SetPositions(_inRod, LinePath(_inRod));

            if (State == RodState.Landed && Species != null)
            {
                // the catch held up before the camera, turning slowly (the catch panel sits below it)
                var cam = Player.Camera.transform;
                float length = Species.LengthRef * Mathf.Pow(Mathf.Max(Weight, 0.005f), 0.33f);
                float shown = Mathf.Clamp(length, 0.12f, 0.5f);
                _fish.gameObject.SetActive(true);
                _fish.position = cam.position + cam.forward * 0.85f + cam.up * 0.13f;
                _fish.rotation = Quaternion.LookRotation(cam.right, cam.up) * Quaternion.Euler(0f, Mathf.Sin(_stateTime * 0.6f) * 35f, 0f);
                _fish.localScale = Vector3.one * shown;
                // the slime dries in the air: the wet film (FS/Fish's clear coat) thins and breaks up over a few minutes
                if (_fishSwim != null)
                    _fishSwim.Wetness = 0.18f + 0.82f * Mathf.Exp(-(_stateTime + SmokeAirSeconds) / 50f);
                // the fish out of the water: still for a moment, then a burst of flapping, again and again
                bool flapping = Mathf.Sin(_stateTime * 1.4f + 0.6f) > 0.45f;
                _fishPose?.Swim(dt, flapping ? 3f : 0.1f, flapping ? 1f : 0.2f, flapping, LineExit);
            }
            if (State is RodState.Idle or RodState.Charging)
            {
                if (RodVisible && LineItem != null && Rod != null && Reel != null && Bait != null
                    && Core.Methods.Method.Fits(Rod.Kind, Bait.Kind) && (Bait.Reusable || Profile.BaitCount(Profile.Bait) > 0) && (Hook != null || Method == FishingMethod.Spinning))
                    HangTackle(dt);
                else if (_hanging) ClearHanging();
                return;
            }
            _hanging = false;
            if (!_line.gameObject.activeSelf)
            {
                _ropeLive = false;
                _fightEyeLive = false;
                _floatRig.Hide();
                if (_lure != null && _lure.activeSelf)
                    _lure.SetActive(false);
                return;
            }
            UpdateLine(dt);
            _bobberRenderer.enabled = Method == FishingMethod.Float || State == RodState.Fight && Method == FishingMethod.Float;
            TackleModels();
        }

        private float _inspect;
        private bool _hanging;
        private Vector3 _hangEnd, _hangVelocity, _lastExit;

        private void ClearHanging()
        {
            _hanging = false;
            _line.gameObject.SetActive(false);
            _bobber.gameObject.SetActive(false);
            _floatRig.Hide();
            if (_lure != null) _lure.SetActive(false);
        }

        // A weighted, inextensible drop from the last moving ring. Keep this
        // short pendulum independent of the line paid out in flight.
        private void HangTackle(float dt)
        {
            var tip = LineExit;
            bool waggler = Method == FishingMethod.Float;
            float drop = waggler ? .43f : Method == FishingMethod.Bottom ? .42f : .65f;
            if (!_hanging || (tip - _lastExit).sqrMagnitude > 2.25f)
            {
                _hangEnd = tip + Vector3.down * drop;
                _hangVelocity = Vector3.zero;
                _lastExit = tip;
                _floatRig.Hide();
            }
            _hanging = true;
            _ropeLive = false;
            _fightEyeLive = false;
            float step = Mathf.Clamp(dt, .0001f, .05f) / 4f;
            for (int i = 1; i <= 4; i++)
            {
                var anchor = Vector3.Lerp(_lastExit, tip, i * .25f);
                _hangVelocity += (Vector3.down * 9.81f + WindVelocity * .12f) * step;
                _hangVelocity /= 1f + step * 3.8f;
                var delta = _hangEnd + _hangVelocity * step - anchor;
                // A sinker keeps the drop taut. Limit the backswing during
                // camera snaps so the float cannot swing through the tip.
                var swing = Vector3.RotateTowards(Vector3.down, delta.normalized, 1.15f, 0f);
                var next = anchor + swing * drop;
                _hangVelocity = Vector3.ClampMagnitude((next - _hangEnd) / step, 7f);
                _hangEnd = next;
            }
            _lastExit = tip;
            var down = (_hangEnd - tip).normalized;
            if (down.sqrMagnitude < .5f) down = Vector3.down;
            if (!_line.gameObject.activeSelf) _line.gameObject.SetActive(true);
            if (!_bobber.gameObject.activeSelf) _bobber.gameObject.SetActive(true);
            _bobber.SetPositionAndRotation(_hangEnd - down * (waggler ? .07f : 0f), Quaternion.FromToRotation(Vector3.down, down));
            _bobberRenderer.enabled = waggler;
            _ropePts[0] = tip;
            _ropePts[1] = _hangEnd;
            _line.SetPositions(_ropePts, 2);
            ShowLure(_hangEnd, 2, dt);
            TackleModels();
            if (waggler || Method == FishingMethod.Bottom)
            {
                _floatRig.Liveliness = 1f;
                _floatRig.Step(dt, _hangEnd, waggler ? FloatDepth : .32f, null, true, waggler, Player.ThirdPerson ? null : Player.Camera);
            }
            else _floatRig.Hide();
        }

        // the factory lure at the end of the line (BaitData.Model, FactoryLure): hero/LOD1-3 in one LODGroup, the line tie
        // on the line's end, the nose along the line
        private GameObject? _lure;
        private string _lureKey = "";
        private Vector3 _lureNose = Vector3.forward, _lureTie, _lureLast;
        // its moving parts: spinner blades (nodes BladeSpin, spun about their own Z, the factory's axis) on every level
        private readonly List<(Transform node, Quaternion rest)> _lureBlades = new();
        private float _lureSpin, _lureSpeed, _lureWobble;

        /// <summary>The factory lure's model id and colourway in the water now (the smoke reads it), or "".</summary>
        internal string SmokeLureShown => _lure != null && _lure.activeInHierarchy ? _lure.name : "";
        internal GameObject? SmokeLure => _lure;

        private void ShowLure(Vector3 end, int points, float dt)
        {
            string? id = Method == FishingMethod.Spinning && Bait is { Kind: BaitKind.Lure } bait ? FactoryLure.ModelOf(bait) : null;
            string key = id == null ? "" : id + "#" + Bait!.Colourway;
            if (key != _lureKey)
            {
                if (_lure != null)
                    UnityEngine.Object.Destroy(_lure);
                _lure = null;
                _lureKey = key;
                if (id != null)
                    FactoryLure.Start(id);
            }
            if (id == null)
                return;
            if (_lure == null)
            {
                if (!FactoryLure.Ready(id))
                    return;
                _lure = FactoryLure.Spawn(id, Bait!.Colourway, null);
                if (_lure == null)
                    return;
                _lureNose = FactoryLure.NoseOf(_lure);
                _lureTie = FactoryLure.TieOf(_lure);
                _lureBlades.Clear();
                foreach (var t in _lure.GetComponentsInChildren<Transform>(true))
                    if (t.name == "BladeSpin")
                        _lureBlades.Add((t, t.localRotation));
                _lureLast = end;
                foreach (var r in _lure.GetComponentsInChildren<Renderer>(true))
                    r.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
            }
            if (!_lure.activeSelf)
                _lure.SetActive(true);
            // the line pulls the tie: the nose points back along the line (hanging: up; drawn: towards the angler)
            var along = points >= 2 ? _ropePts[points - 2] - end : Vector3.up;
            var dir = along.sqrMagnitude > 1e-10f ? along.normalized : Vector3.up;
            var up = Mathf.Abs(Vector3.Dot(dir, Vector3.up)) > 0.97f ? Vector3.ProjectOnPlane(Player.Camera.transform.forward, dir) : Vector3.up;
            var rotation = Quaternion.LookRotation(dir, up) * Quaternion.Inverse(Quaternion.LookRotation(_lureNose, Vector3.up));
            // in the water and drawn: the blade spins with the speed, a wobbler rocks and a spoon rolls about the nose
            float speed = dt > 1e-4f ? Vector3.Distance(end, _lureLast) / dt : 0f;
            _lureLast = end;
            bool wet = end.y < Waves.HeightAt(end.x, end.z, Time.time) - 0.01f;
            _lureSpeed = Mathf.Lerp(_lureSpeed, wet ? Mathf.Min(speed, 3f) : 0f, 1f - Mathf.Exp(-dt * 6f));
            if (_lureSpeed > 0.03f)
            {
                _lureSpin += _lureSpeed * dt * 45f;
                foreach (var (node, rest) in _lureBlades)
                    if (node != null)
                        node.localRotation = rest * Quaternion.AngleAxis(_lureSpin * Mathf.Rad2Deg, Vector3.forward);
                string family = Bait!.AffinityAs;
                float amplitude = family == "spoon" ? 28f : family == "wobbler" ? 9f : 0f;
                if (amplitude > 0f)
                {
                    _lureWobble += dt * (family == "spoon" ? 4.5f : 7f) * Mathf.PI * 2f * Mathf.Clamp(_lureSpeed / 0.6f, 0.4f, 1.6f);
                    rotation *= Quaternion.AngleAxis(Mathf.Sin(_lureWobble) * amplitude * Mathf.Clamp01(_lureSpeed / 0.3f), _lureNose);
                }
            }
            _lure.transform.SetPositionAndRotation(end - rotation * _lureTie, rotation);
        }

        private Transform? _floatModel, _feederModel;
        private Transform _antenna = null!;
        private Material _antennaPaint = null!;

        /// <summary>
        /// The user's Meshy float (a waggler, 20 cm, riding with its body at the waterline and the antenna up) replaces
        /// the built float once loaded, and a cage feeder (6 cm, lying on its side) shows on the bottom rig; each follows
        /// the built float's visibility.
        /// </summary>
        private void TackleModels()
        {
            if (_floatModel == null && ModelLibrary.Has("tackle/float_waggler"))
            {
                _floatModel = ModelFit.Place("tackle/float_waggler", _bobber, 0.2f, Quaternion.identity, ModelFit.Anchor.Centre, "FloatModel");
                if (_floatModel != null)
                    _floatModel.localPosition = new Vector3(0f, 0.03f, 0f);
            }
            if (_feederModel == null && ModelLibrary.Has("tackle/feeder_cage"))
            {
                _feederModel = ModelFit.Place("tackle/feeder_cage", _bobber, 0.06f, Quaternion.Euler(90f, 0f, 0f), ModelFit.Anchor.Bottom, "FeederModel");
            }
            bool floatShown = _bobberRenderer.enabled && _line.gameObject.activeSelf;
            if (_antenna.gameObject.activeSelf != floatShown) _antenna.gameObject.SetActive(floatShown);
            if (floatShown)
            {
                var cam = Player.Camera;
                float depth = Vector3.Dot(_bobber.position - cam.transform.position, cam.transform.forward);
                float metresPerPixel = 2f * Mathf.Max(0f, depth) * Mathf.Tan(cam.fieldOfView * .5f * Mathf.Deg2Rad)
                    / Mathf.Max(1, cam.scaledPixelHeight);
                float width = Mathf.Clamp(3.3f * metresPerPixel / .008f, 1f, 18f);
                _antenna.localScale = new Vector3(width, 1f, width);
                float light = Mathf.Lerp(.018f, 1f, Day.Light);
                _antennaPaint.color = new Color(light, light, light, 1f);
            }
            if (_floatModel != null)
            {
                _bobberRenderer.forceRenderingOff = true;
                if (_floatModel.gameObject.activeSelf != floatShown)
                    _floatModel.gameObject.SetActive(floatShown);
            }
            if (_feederModel != null)
            {
                bool feeder = Method == FishingMethod.Bottom && _line.gameObject.activeSelf && State != RodState.Fight;
                if (_feederModel.gameObject.activeSelf != feeder)
                    _feederModel.gameObject.SetActive(feeder);
            }
        }

        private static Compat.Vector3 C(Vector3 v) => new(v.x, v.y, v.z);
        private static Vector3 U(Compat.Vector3 v) => new(v.X, v.Y, v.Z);
        private Vector3 HookPosition => _fishPose != null ? _fishPose.EyePosition : _fish.position;

        // Match FightModel's instantaneous slack test. LineSlack is delayed for the HUD.
        private static bool UnderLoad(FightModel fight) =>
            fight.LineOut - fight.Distance <= .3f && fight.Tension >= .06f * fight.PeakPull && fight.Tension > 0f;

        internal bool SmokeTaut => State == RodState.Fight && !float.IsPositiveInfinity(_rope.LoadedSag);
        internal float SmokeSagLimit => _rope.LoadedSag;
        internal float SmokeLineBow()
        {
            var a = _ropePts[0];
            var chord = _ropePts[_ropePts.Length - 1] - a;
            float most = 0f;
            foreach (var point in _ropePts)
                most = Mathf.Max(most, Vector3.Cross(point - a, chord).magnitude);
            return most / Mathf.Max(.001f, chord.magnitude);
        }

        /// <summary>
        /// FishingRod.UpdateLine: the line paid out is a rope (Core's LineRope: hangs in the air, lies on the surface film,
        /// sinks if it is fluorocarbon, never through the bottom); a fish keeps it taut from the tip to its mouth, a
        /// retrieve draws it straight with a light line's sag; tinted red as the load nears the breaking point.
        /// </summary>
        private void UpdateLine(float dt)
        {
            // After this frame's bend, before sampling either end of the line.
            if (State == RodState.Fight && Method == FishingMethod.Float)
                PlaceFloatInFight(dt);
            var a = LineExit;
            var b = Method == FishingMethod.Float ? _bobber.TransformPoint(Vector3.down * .07f) : _bobber.position;
            bool drawing = Reeling && !_bailManual && State is RodState.Waiting or RodState.Nibble or RodState.Bite;
            _drawTight = Mathf.MoveTowards(_drawTight, drawing ? 1f : 0f, dt * (drawing ? 8f : 0.6f));
            _rope.LoadedSag = float.PositiveInfinity;
            if (State == RodState.Fight && Fight is { } fight)
            {
                // the line from the tip runs to the fish's mouth, or with a float to the float (FloatRig goes on to the mouth)
                if (Method != FishingMethod.Float)
                    b = HookPosition;
                float span = Vector3.Distance(a, b);
                float excess = Mathf.Max(0f, fight.LineOut - fight.Distance);
                _lineLength = span + excess;
                if (UnderLoad(fight))
                {
                    // Small-deflection sag wL²/(8T), with an effective wet line mass and tension expressed in kgf.
                    float diameter = (LineItem?.Diameter ?? .25f) * .001f;
                    float massPerMetre = Mathf.PI * diameter * diameter * .25f * 1150f;
                    _rope.LoadedSag = Mathf.Min(.015f * span, massPerMetre * span * span / (8f * fight.Tension));
                    _lineLength = span;
                }
            }
            if (!_ropeLive)
            {
                _rope.Reset(C(a), C(b));
                _ropeLive = true;
            }
            // Outside a loaded fight, the rope retains the excess paid out and moves under wind and gravity.
            float dist = Vector3.Distance(a, b);
            float ropeLength = Mathf.Max(_lineLength, 0.05f);
            if (_drawTight > 0f)
                ropeLength = Mathf.Lerp(ropeLength, Mathf.Min(ropeLength, dist * 1.006f), _drawTight);
            _rope.Length = ropeLength;
            _rope.Wind = C(new Vector3(0.8f, 0f, 0.6f) * (Day != null ? Day.Wind * 3f : 0.6f));
            _rope.Step(dt, C(a), C(b));
            var pts = _rope.Positions;
            for (int i = 0; i < pts.Length; i++)
                _ropePts[i] = U(pts[i]);
            _line.SetPositions(_ropePts, pts.Length);
            ShowLure(b, pts.Length, dt);
            // under the float: the line on through its eye to the shot and the hook, taut under their weight
            if (Method == FishingMethod.Float && State is RodState.Flying or RodState.Waiting or RodState.Nibble or RodState.Bite or RodState.Fight)
            {
                _floatRig.Liveliness = _baitOn ? BaitWear.Appeal(_baitFresh) : 0f;
                _floatRig.Step(dt, b, FloatDepth, State == RodState.Fight ? HookPosition : null);
            }
            else
                _floatRig.Hide();
        }
    }

    public static class SpeciesNames
    {
        /// <summary>The name shown to the angler (the species' Polish name).</summary>
        public static string DisplayNameOr(this FishSpecies sp) => sp.SpeciesName;
    }
}

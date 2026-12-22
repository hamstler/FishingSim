using System.Collections.Generic;
using System.Globalization;
using System.IO;
using Newtonsoft.Json.Linq;
using UnityEngine;
using UnityEngine.Rendering;

namespace FishingSim.Game
{
    /// <summary>
    /// The factory angler (stage V0.4): the V0.3 body (angler/angler_v03.glb, 65 bones, LOD1/LOD2 meshes written by
    /// tools/unity/angler_import.py) moved by the V0.5 clips (angler/angler_anim_v05.glb: the skeleton plus the drive
    /// nodes Rod, Rod_Seg0..9, Reel and Reel_Body/Spool/DragKnob/Rotor/Bail/Crank the clips also animate).
    /// <para>
    /// The clips are legacy (glTFast cannot make Mecanim clips at run time), so the state machine is this class: every
    /// frame it picks the clips of a pose (Hold, Reel, CastPrep, Cast, BailCloseCrank, Strike, FightHold, FightPump,
    /// Land, DragTighten, DragLoosen), sets their times and weights by hand (speed 0) and cross-fades from the last pose.
    /// The poses follow the rod in the game (<see cref="Follow"/>: Idle, Charging with the cast's power, Flying, Waiting,
    /// reeling, the strike, the fight, landing) or a cycle of its own for the anglers by the water (<see cref="Auto"/>).
    /// </para>
    /// <list type="bullet">
    /// <item>The crank: the reel clip's time is chosen so its knob stands where the game's knob stands (the same angle
    /// about the crank's axis in the rod's frame), so the hand turns exactly with the line wound in
    /// (Fishing: crank turns x MetresPerTurn), forwards when the game's crank goes forwards.</item>
    /// <item>First person: the rod stays the game's (camera framing, RodBendModel); the body stands under the player
    /// (the yaw only), its head hidden, and each arm is solved by two-bone IK from its shoulder to the clip's wrist
    /// carried from the clip's rod frame into the game's: the right hand on the handle by the reel seat, the left on the
    /// game's knob (offset as in the clip). The deviations are logged in mm (<see cref="Report"/>).</item>
    /// <item>The anglers by the water: the clip drives everything, the game's rod model on Rod_Seg0..9 and the factory
    /// reel's parts on the Reel_* nodes (bail, crank, rotor and spool turn as in the clips).</item>
    /// </list>
    /// </summary>
    [DefaultExecutionOrder(1000)]
    public sealed class AnglerMotion : MonoBehaviour
    {
        /// <summary>The man (0.22.9): the Meshy body (angler_v05, 500k triangles, meshes Body + HeadMeshy, slots meshy + skin) on the
        /// V0.3 skeleton with Meshy's V0.8 clips (meshy/cast-v07 4cc935c: upright spine, whole-body cast). The V0.3 pair was
        /// angler/angler_v03 + angler/angler_anim_v05.</summary>
        public const string MaleBodyId = "angler/angler_v05", MaleClipsId = "angler/angler_v05_anim";
        public const string FemaleBodyId = "angler/anglerka_v01", FemaleClipsId = "angler/anglerka_v01_anim";

        /// <summary>
        /// The female angler (anglerka_v05: her own skeleton, 11 cm shorter, and her own clips solved on it) in place of the
        /// man for every factory angler: FISHSIM_ANGLER_BODY=anglerka, else PlayerPrefs "angler_body" = "anglerka"; the man
        /// when her files are missing. Read once.
        /// </summary>
        public static bool Female => _female ??=
            (System.Environment.GetEnvironmentVariable("FISHSIM_ANGLER_BODY") ?? PlayerPrefs.GetString("angler_body", "")) == "anglerka"
            && File.Exists(ModelLibrary.FileOf(FemaleBodyId)) && File.Exists(ModelLibrary.FileOf(FemaleClipsId));
        private static bool? _female;

        public static string BodyId => Female ? FemaleBodyId : MaleBodyId;
        public static string ClipsId => Female ? FemaleClipsId : MaleClipsId;
        public const string FactoryRodId = "factory/rod_raiden_270", FactoryReelId = "factory/reel_r001_hokuto_szczyt_c2500s";
        public const string MeshyRodId = "rods/spin_kaminari", BenchReelId = "factory/reel_spin_3000";

        /// <summary>
        /// The NPC anglers' gear: Project Precision's Kaminari Raiden 2.70 m with the Hokuto Szczyt C2500S (real size,
        /// real handle) when both files are there; FISHSIM_ANGLER_GEAR=meshy (or the files missing) keeps the Meshy rod
        /// (its handle ~1.5x too thick for the hand) with the bench reel.
        /// </summary>
        public static bool FactoryGear => _factoryGear ??=
            System.Environment.GetEnvironmentVariable("FISHSIM_ANGLER_GEAR") != "meshy"
            && File.Exists(ModelLibrary.FileOf(FactoryRodId)) && File.Exists(ModelLibrary.FileOf(FactoryReelId));
        private static bool? _factoryGear;

        /// <summary>
        /// The same pair in the player's hands whatever rod and reel are equipped (the user's decision, 2026-12-10): only
        /// the model in the hand changes, the equipped items' line, drag and the rest stay the game's. FISHSIM_ANGLER_GEAR=meshy
        /// (or the factory files missing) shows the items' own models again; the tackle smokes that check the items'
        /// models set <see cref="ItemModels"/>.
        /// </summary>
        public static bool FirstPersonGear => FactoryGear && !ItemModels;

        /// <summary>The equipped items' own models in the hand in place of the factory pair (the item-model smokes).</summary>
        public static bool ItemModels { get; set; }

        public static string ReelId => FactoryGear ? FactoryReelId : BenchReelId;
        public static string NpcRodId => FactoryGear ? FactoryRodId : MeshyRodId;

        /// <summary>What the factory anglers load (GameRoot.ModelsFor through Anglers.ModelIds, MakeArms).</summary>
        public static string[] ModelIds => new[] { BodyId, ClipsId, ReelId, NpcRodId };

        /// <summary>Both bodies with their clips are there (the anglers by the water wear either: Anglers, 0.22.3).</summary>
        public static bool BothBodies => Wanted && File.Exists(ModelLibrary.FileOf(MaleBodyId)) && File.Exists(ModelLibrary.FileOf(MaleClipsId))
            && File.Exists(ModelLibrary.FileOf(FemaleBodyId)) && File.Exists(ModelLibrary.FileOf(FemaleClipsId));

        /// <summary>One body loaded and ready to spawn.</summary>
        public static bool ReadyAs(bool female) => Wanted && ModelLibrary.Has(female ? FemaleBodyId : MaleBodyId) && ModelLibrary.Has(female ? FemaleClipsId : MaleClipsId);

        // this angler's own body, clips and gear (the anglers by the water: each its own; the player's: the statics)
        private string _bodyId = MaleBodyId, _clipsId = MaleClipsId;
        private string? _rodId, _reelId;
        private string MyRod => _rodId ?? NpcRodId;
        private string MyReel => _reelId ?? ReelId;
        public bool IsFemale => _bodyId == FemaleBodyId;
        public string RodModel => MyRod;
        public string ReelModel => MyReel;

        /// <summary>FISHSIM_ANGLER=old keeps the Meshy / MakeHuman figures (the fallback when the files are missing).</summary>
        public static bool Wanted => System.Environment.GetEnvironmentVariable("FISHSIM_ANGLER") != "old";

        /// <summary>The files are there (StreamingAssets/Models/angler, written by angler_import.py).</summary>
        public static bool Present => Wanted && File.Exists(ModelLibrary.FileOf(BodyId)) && File.Exists(ModelLibrary.FileOf(ClipsId));

        /// <summary>Loaded and ready to spawn.</summary>
        public static bool Ready => Wanted && ModelLibrary.Has(BodyId) && ModelLibrary.Has(ClipsId);

        public enum Pose { Hold, Reel, CastPrep, Cast, BailCloseCrank, Strike, FightHold, FightPump, Land, DragTighten, DragLoosen }

        private enum CastStage { Charge, Swing, Follow }

        private sealed class ClipInfo
        {
            public string Name = "";
            public AnimationState State = null!;
            public float Length = 1f, TurnsPerSecond, Release = -1f, Back = -1f, PumpTop = -1f;
            public bool Loop;
            /// <summary>The clip's events (s): release, hook_set, grab, drag_turned, ...</summary>
            public readonly System.Collections.Generic.Dictionary<string, float> Events = new();
            /// <summary>The left wrist's speed in the clip's rod frame at its own speed (m/s, every 1/30 s; cast_prep).</summary>
            public float[]? LeftSpeed;
        }

        private sealed class Arm
        {
            public Transform Upper = null!, Lower = null!, Hand = null!;
            public Transform? Index, Thumb;
            public float Residual, ResidualMax, Distance, Length;
            public Finger[] Fingers = System.Array.Empty<Finger>();   // index, middle, ring, pinky
            public Finger? ThumbFinger;
            public float PalmSign = 1f;     // which way of (middle knuckle - wrist) x (index - pinky knuckle) the palm faces
        }

        public Pose Current => _pose;

        /// <summary>The first-person body of the player (else an angler by the water).</summary>
        public bool FirstPerson { get; private set; }

        /// <summary>The player's first-person body (null: none made).</summary>
        public static AnglerMotion? PlayerFirst { get; private set; }

        // the smoke's view checks: where the hands, the reel and the rod's tip are, how far the left fingers are from the knob
        public Vector3? LeftHandPoint => _left?.Hand.position;

        /// <summary>The head's bone (the smoke's look through the world body's eyes).</summary>
        public Transform HeadBone => _head;

        /// <summary>The smoke: the head drawn collapsed (a camera in the world body's eyes, FISHSIM_SMOKE_ONLY=framing).</summary>
        public void SmokeCollapseHead(bool on) => _head.localScale = Vector3.one * (on ? 0.001f : 1f);

        /// <summary>The left hand's pinch on the knob (between the thumb's tip and the index finger's middle segment): the
        /// grip seen in the view.</summary>
        public Vector3? LeftKnucklePoint => _left is { Fingers.Length: 4, ThumbFinger: { } t } l
            ? (t.Bones[3].position + Vector3.Lerp(l.Fingers[0].Bones[1].position, l.Fingers[0].Bones[2].position, 0.5f)) * 0.5f
            : _left?.Hand.position;
        public Vector3? RightHandPoint => _right?.Hand.position;
        public Vector3? ReelPoint => _clipReel != null ? _clipReel.position : null;
        public Vector3? TipPoint => VisibleTip();
        public float KnobGapMm => _indexKnob < 0f ? _thumbKnob : _thumbKnob < 0f ? _indexKnob : Mathf.Min(_indexKnob, _thumbKnob);

        /// <summary>
        /// The smoke's grip numbers (mm, the solve's own: GripReport): the nearest right fingertip to the handle, how many
        /// right fingers touch it, the right thumb's tip, the left index's pad and thumb off the knob (-1: no fingers).
        /// </summary>
        public (float RightTip, int Touching, float Thumb, float PinchIndex, float PinchThumb) GripNumbers()
        {
            if (_right == null || _right.Fingers.Length != 4)
                return (-1f, 0, -1f, -1f, -1f);
            float tip = float.MaxValue;
            int touching = 0;
            for (int i = 0; i < 4; i++)
            {
                tip = Mathf.Min(tip, _tipGap[i]);
                if (_right.Fingers[i].Touch)
                    touching++;
            }
            return (tip, touching, _thumbGap, _pinchIndex, _pinchThumb);
        }
        public Transform? Bone(string name) => ModelLibrary.Find(_model, name);

        /// <summary>The anglers by the water run their own cycle (cast, retrieve, sometimes a fish).</summary>
        public bool Auto { get; set; }

        public Fishing? Rod { get; private set; }

        private Animation _anim = null!;
        private Transform _model = null!, _host = null!, _clipRod = null!, _clipCrank = null!, _neck = null!, _head = null!;
        private Transform? _clipKnobNode, _npcRod, _clipReel, _crankPart;
        private Arm? _right, _left;

        // Carry the sleeve along the forearm without inheriting the clip's
        // axial spin. The solved hand remains fixed on the handle or crank.
        private struct SleeveFrame
        {
            private Quaternion _rest;
            private Vector3 _axis;
            private Vector3 _shown;
            private Quaternion _swing;

            public float Place(Arm arm, Quaternion frame, float dt, float lowCarry = 0f)
            {
                var inv = Quaternion.Inverse(frame);
                var axis = inv * (arm.Hand.position - arm.Lower.position).normalized;
                if (axis.sqrMagnitude < .99f) return 0f;
                var raw = inv * arm.Lower.rotation;
                if (_axis == Vector3.zero)
                {
                    _axis = axis;
                    _rest = raw;
                }
                // Let the elbow drop below the grip, with the forearm
                // entering from the right instead of crossing the horizon.
                if (lowCarry > 0f)
                    axis = Vector3.Slerp(axis, new Vector3(-.78f, .19f, .596f).normalized, lowCarry).normalized;
                // Carry the cuff by the shortest swing from its reference,
                // decoupling cloth roll from wrist rotation and clip changes.
                var wrist = arm.Hand.position;
                var hand = arm.Hand.rotation;
                if (_shown == Vector3.zero) { _shown = axis; _swing = Quaternion.identity; }
                var prior = _shown;
                _shown = Vector3.Slerp(_shown, axis, 1f - Mathf.Exp(-21f * dt));
                // Parallel transport adds no roll. Ease back to the reference
                // to avoid accumulating twist over repeated crank revolutions.
                var transported = Quaternion.FromToRotation(prior, _shown) * _swing;
                _swing = Quaternion.RotateTowards(transported, Quaternion.FromToRotation(_axis, _shown), 24f * dt);
                arm.Lower.rotation = frame * _swing * _rest;
                arm.Upper.position += wrist - arm.Hand.position;
                arm.Hand.rotation = hand;
                return Quaternion.Angle(transported, _swing);
            }
        }
        // Swivel about the shoulder-to-wrist axis only. Lower the elbow
        // towards the bottom frustum plane without moving the crank grip.
        private static void ClearViewElbow(Arm arm, Camera camera, Vector3 eye, Quaternion basis)
        {
            var normal = basis * (Vector3.up + Vector3.forward * Mathf.Tan(camera.fieldOfView * Mathf.Deg2Rad * .5f)).normalized;
            var elbow = arm.Lower.position;
            float depth = Vector3.Dot(elbow - eye, normal);
            if (depth <= -.105f) return;
            var shoulder = arm.Upper.position;
            var wrist = arm.Hand.position;
            var axis = (wrist - shoulder).normalized;
            var centre = shoulder + axis * Vector3.Dot(elbow - shoulder, axis);
            var radial = elbow - centre;
            var down = Vector3.ProjectOnPlane(-normal, axis);
            if (down.sqrMagnitude < .0001f || radial.sqrMagnitude < .0001f) return;
            float angle = Vector3.SignedAngle(radial, down, axis);
            float weight = Mathf.SmoothStep(0f, 1f, (depth + .105f) / .085f);
            var pole = centre + Quaternion.AngleAxis(Mathf.Clamp(angle, -24f, 24f) * weight, axis) * radial;
            Reach(arm, wrist, arm.Hand.rotation, pole);
        }

        private SleeveFrame _leftSleeve, _rightSleeve;
        internal float SleeveStep { get; private set; }
        private Camera? _camera;
        private readonly Dictionary<string, ClipInfo> _clips = new();
        private readonly List<ClipInfo> _all = new();
        private Vector3 _knobLocal = new(0.0306f, 0f, 0.052f);   // the factory knob in the crank's space (Unity axes)
        private Vector3 _knobGrip = new(0.0306f, 0f, 0.052f);    // the knob's middle, where the NPC's fingers hold it (FitKnob)
        private float _knobHalf = KnobHalf;
        private bool _knobFromJson;
        // the clips were made with the very rod and reel in this angler's hands (their json's rod and reel files): the
        // factory solved both hands on them to the millimetre (palm and fingers on the handle, the pinch on the knob,
        // every frame checked), so the NPC plays the clips' hands as they are
        private bool _clipGear;
        /// <summary>The reel the clips were made with (clips.json "reel"): their Reel_* nodes stand at its pivots.</summary>
        private string _clipReelId = BenchReelId;
        private float _clipKnobAngle0, _clipKnobSign = -1f, _leftPinch = 0.09f;

        // the left index's and thumb's last joints from the knob (mm): in the reel clip (its own knob) and in the game
        private float _clipIndexKnob = -1f, _clipThumbKnob = -1f, _indexKnob = -1f, _thumbKnob = -1f;

        // the pose now and the one fading out
        private Pose _pose = Pose.Hold;
        private float _t, _fade, _fadeTime = 0.25f;

        /// <summary>The crossfade between holding the fight and reeling (s).</summary>
        private const float CrankFade = 0.4f;

        /// <summary>The left wrist in the rod's frame (the game's rod in first person, the clip's on the world body; m).</summary>
        public Vector3 LeftHandOnRod => _left != null && (FirstPerson ? Rod?.Frame : _clipRod) is { } f ? f.InverseTransformPoint(_left.Hand.position) : Vector3.zero;

        /// <summary>The pose before the current one (what the crossfade comes from).</summary>
        public Pose PreviousPose { get; private set; }
        private readonly ClipInfo?[] _cur = new ClipInfo?[3], _prev = new ClipInfo?[3];
        private readonly float[] _curT = new float[3], _curW = new float[3], _prevT = new float[3], _prevW = new float[3];
        private int _curN, _prevN;

        // inputs
        private float _power = 0.7f, _castU, _castSpeed = 1f, _turns, _turnRate = 1.1f, _reelT, _lastDrag = -1f;
        private CastStage _castStage;
        private RodState _lastState;

        // the anglers' own cycle
        private float _autoLeft = 3f;
        private int _autoFish;

        // ------------------------------------------------------------------ the anglers by the water (0.22.3)

        /// <summary>How an angler by the water fishes: a lure cast and retrieved, a float or a bottom rig cast and waited on.</summary>
        public enum Method { Spinning, Float, Bottom }

        /// <summary>This angler's method (Anglers sets it): spinning casts and retrieves; float and bottom wait with the rig out.</summary>
        public Method Fishes { get; set; } = Method.Spinning;

        /// <summary>The rig is out and the angler waits on it (float, bottom).</summary>
        public bool Waiting => _waiting;
        private bool _waiting;

        /// <summary>The rig is in (hanging under the tip), false from the cast's swing until it is reeled in or landed.</summary>
        public bool LineIn { get; private set; } = true;

        /// <summary>A fish on (from the strike to the landing).</summary>
        public bool Fighting => _autoFish == 2;

        /// <summary>The pose now, the cast's swing (the rig leaves) and the seconds left of the step now (the retrieve's end).</summary>
        public Pose PoseNow => _pose;
        public bool Swinging => _pose == Pose.Cast && _castStage != CastStage.Charge;
        public float StepLeft => _autoLeft;

        /// <summary>An angler by the water landed a fish (Anglers: the swim counts it fished).</summary>
        public event System.Action<AnglerMotion>? Landed;

        /// <summary>The anglers' own code time this session (ms, Update + LateUpdate) and the frames it covers.</summary>
        public static double NpcMs;
        public static int NpcFrames;
        private static int _npcFrameSeen = -1;
        private static readonly System.Diagnostics.Stopwatch NpcWatch = new();

        // an angler by the water far away: its hands' grip laid over the clip every few frames (the hands are specks there),
        // its animation stopped beyond NpcStillAt
        private const float NpcEveryOtherAt = 45f, NpcSparseAt = 90f, NpcStillAt = 160f;
        private float _camDistance;
        public float CamDistance => _camDistance;
        private bool NpcSkipsGrip => Auto && Rod == null && !FirstPerson && this != PlayerWorld
            && (_camDistance > NpcSparseAt ? (Time.frameCount + _npcPhase) % 6 != 0
                : _camDistance > NpcEveryOtherAt && (Time.frameCount + _npcPhase) % 2 != 0);
        private int _npcPhase;
        private System.Random _rng = new(1);

        /// <summary>An angler whose hands this frame are only the clip's (far off: the grip laid over every few frames).</summary>
        public bool NpcSkipping => NpcSkipsGrip || _camDistance > NpcEveryOtherAt;

        // deviations (mm) for the report
        private float _gearOffset, _rightToGrip, _logAt, _step;

        /// <summary>How far the first-person body may step towards the rod held out of the right arm's reach (m): looking
        /// up lifts the camera-held seat forwards (at -10 deg 12 cm left it 32 mm out of reach and the grip fell back to the
        /// palm on top, the forearm up over the rod; 22 cm holds it to -25 deg).</summary>
        private static float MaxStep = Tune("FISHSIM_FP_STEP", 0.22f);

        /// <summary>How fast the first-person body's step towards the handle eases in and out (m/s).</summary>
        private const float StepRate = 0.3f;
        private Vector3 _stepDir = Vector3.forward;

        /// <summary>
        /// The share of the right arm's length the first-person shoulder keeps from the hand on the handle: the body steps
        /// towards a rod held further. At 0.97 the arm hung straight out from the shoulder under the camera and came up
        /// the middle of the view over the rod; bent, its elbow goes out and down and the forearm comes in from the lower
        /// right (the user's drawing, 2026-12-10).
        /// </summary>
        private static float FirstPersonReach = Tune("FISHSIM_FP_REACH", 0.86f);

        /// <summary>How far behind the camera the first-person eyes are (m).</summary>
        private static float EyeBack = Tune("FISHSIM_FP_EYE_BACK", 0.06f);

        /// <summary>
        /// The reel seat in the camera's space for the factory angler (<see cref="GripArms.SeatOnScreen"/>): at the same
        /// point on the screen as the older arms' (0.197 m down at 0.45 m ahead), nearer the eyes, so the right arm can
        /// bend (0.45 m ahead the seat lay 0.58 m from the shoulder, beyond the arm's 0.52 m).
        /// </summary>
        public static Vector3 FirstPersonSeat => new(0f, -0.197f * SeatZ / 0.45f - SeatDrop, SeatZ);

        /// <summary>How much lower than the screen point above the seat sits (m; FISHSIM_FP_SEAT_DROP, live seat_drop):
        /// the first-person seat 0.18 m under the eyes put the reel at the chest and lifted both elbows towards the
        /// shoulders, seen from the side (the user on game round 54); the factory's clips hold it at the hip.</summary>
        private static float SeatDrop = Tune("FISHSIM_FP_SEAT_DROP", -.025f);

        /// <summary>The seat's depth ahead of the camera (m; tuned live 2026-12-10 against the user's drawing: 0.37-0.42 all
        /// bring the forearm in from the right, 0.42 with the elbow weight 0.8 runs it down to the lower right corner).</summary>
        private static float SeatZ = Tune("FISHSIM_FP_SEAT_Z", 0.42f);

        /// <summary>
        /// The first-person tunables set while the game runs (the smoke's live mode, FISHSIM_FP_LIVE: a json file read
        /// whenever it changes): seat_z, eye_back, reach, step, elbow_w, out_min, out_max, slant_max, rho_min, rho_max.
        /// Returns what is in force.
        /// </summary>
        public static string LiveTune(JObject j)
        {
            static void Set(JObject o, string key, ref float field)
            {
                if (o.Value<float?>(key) is { } v)
                    field = v;
            }
            Set(j, "seat_z", ref SeatZ);
            Set(j, "seat_drop", ref SeatDrop);
            Set(j, "eye_back", ref EyeBack);
            Set(j, "reach", ref FirstPersonReach);
            Set(j, "step", ref MaxStep);
            Set(j, "elbow_w", ref FirstPersonElbow);
            Set(j, "out_min", ref FirstPersonElbowOut.x);
            Set(j, "out_max", ref FirstPersonElbowOut.y);
            Set(j, "slant_max", ref FirstPersonSlantMax);
            Set(j, "rho_min", ref FirstPersonRoll.x);
            Set(j, "rho_max", ref FirstPersonRoll.y);
            return $"seat_z {SeatZ:0.000} seat_drop {SeatDrop:0.000} eye_back {EyeBack:0.000} reach {FirstPersonReach:0.00} step {MaxStep:0.00} elbow_w {FirstPersonElbow:0.00} " +
                $"out {FirstPersonElbowOut.x:0.00}..{FirstPersonElbowOut.y:0.00} slant_max {FirstPersonSlantMax:0} rho {FirstPersonRoll.x:0}..{FirstPersonRoll.y:0}";
        }

        /// <summary>The right hand's grip searched whole again on the next frame (the live tuning changed its terms).</summary>
        public void Regrip() => _gripSolved = false;

        /// <summary>A tunable for the first-person framing: the environment's value (FISHSIM_FP_*) or the default.</summary>
        private static float Tune(string name, float value) =>
            float.TryParse(System.Environment.GetEnvironmentVariable(name), System.Globalization.NumberStyles.Float,
                System.Globalization.CultureInfo.InvariantCulture, out float v) ? v : value;

        /// <summary>How far below the carried clip elbow the first-person elbows are pulled (m).</summary>
        private const float ElbowDrop = 0.35f;

        /// <summary>How far out to the right the first-person right elbow is pulled (m): the forearm off the reel.</summary>
        private const float ElbowOut = 0.35f;

        // ------------------------------------------------------------------ making one

        /// <summary>The player's own body in first person, holding <paramref name="rod"/>; null without the models.</summary>
        public static AnglerMotion? CreatePlayer(Camera camera, Fishing rod)
        {
            if (!Ready || camera.transform.parent == null)
                return null;
            var motion = Make(camera.transform.parent, "AnglerBody", firstPerson: true);
            if (motion == null)
                return null;
            motion._camera = camera;
            motion._viewCamera = camera;
            motion.Rod = rod;
            motion.Measure();
            PlayerFirst = motion;
            return motion;
        }

        /// <summary>
        /// The player's body as the world sees it (its shadow in the player's own view, every other camera: the float's
        /// view, the smoke's photos): the clips 1:1 on their own rod and reel like an angler by the water, driven by the
        /// player's rod (<see cref="Follow"/>). The first-person body (<see cref="CreatePlayer"/>) holds the game's rod
        /// where the view frames it, which a real hold cannot (the clips' reel seat is 0.45 m under the eyes, 48 deg under
        /// the view's middle with a 35 deg half height): it draws only in the player's camera and casts no shadow, and
        /// this one draws everywhere else and only its shadow there (the user on game round 54: the elbows lifted to the
        /// shoulders, seen from the side; the extended control's G1: the pose seen is the clip's).
        /// </summary>
        public static AnglerMotion? CreatePlayerWorld(Camera camera, Fishing rod)
        {
            if (!Ready || camera.transform.parent == null)
                return null;
            var motion = Make(camera.transform.parent, "AnglerWorldBody", firstPerson: false);
            if (motion == null)
                return null;
            motion.Rod = rod;
            motion._viewCamera = camera;
            motion.Measure();
            motion.DressTackle();
            motion.FitKnob();
            // levels of detail like the anglers by the water: without them the body, its hair and clothes drew all three
            // levels at once (the coarse hands through the full ones, ~180k triangles of hair)
            motion.MakeLods();
            motion.Ground();
            PlayerWorld = motion;
            return motion;
        }

        /// <summary>The player's body as the world sees it (null: none made).</summary>
        public static AnglerMotion? PlayerWorld { get; private set; }

        /// <summary>The player's camera for the two player bodies' split (null: an angler by the water, drawn as usual).</summary>
        private Camera? _viewCamera;

        private Renderer[]? _allRenderers;

        /// <summary>
        /// The first-person body's coarser levels (Body_LOD1/2, Hair_LOD1/2, ...), never drawn: the view is always close.
        /// The per-camera switch below turned them back on with the rest, and their blocky fingers came through the full
        /// hand as sharp triangles between the fingers (the user on 0.22.1).
        /// </summary>
        private readonly HashSet<Renderer> _lodOff = new();

        /// <summary>How many coarser-level renderers the player's camera drew last (the smoke: must be 0).</summary>
        public int LodShownInView { get; private set; }
        private Renderer[]? _gameRodRenderers;
        private int _renderedRigRevision = -1;
        private Transform? _renderedRoot;

        private void OnEnable() => RenderPipelineManager.beginCameraRendering += OnCameraRendering;

        private void OnDisable() => RenderPipelineManager.beginCameraRendering -= OnCameraRendering;

        /// <summary>Per camera: the first-person body only in the player's camera; the world's body there as a shadow only.</summary>
        private void OnCameraRendering(ScriptableRenderContext context, Camera camera)
        {
            // the clothes give where the rod presses them, once a frame, before the first camera that draws the body:
            // the first-person body only for the eyes' camera, the world body only for the others (the third-person
            // view, the float's camera; in first person nothing draws it and its give cost 0.3 ms a frame: smoke ag)
            bool draws = _viewCamera == null || (FirstPerson ? camera == _viewCamera : this != PlayerWorld || camera != _viewCamera);
            if (_giveFrame != Time.frameCount && draws)
            {
                GiveWatch.Restart();
                SleeveGive();
                double ms = GiveWatch.Elapsed.TotalMilliseconds;
                // the smoke's measure of the clothes against the rod, in the pose as it is drawn (measured from a
                // coroutine the anglers' rods and arms were a step apart: 12 mm in against a give that saw 32 mm out)
                if (MeasureClothNext)
                {
                    MeasureClothNext = false;
                    ClothMeasured = ClothThroughRod();
                    ClothMeasuredGive = GiveActive;
                    ClothMeasuredFrame = Time.frameCount;
                }
                GiveMs += ms;
                GiveMsBy[FirstPerson ? 0 : this == PlayerWorld ? 1 : 2] += ms;
                // by what the player's rod does: holding and waiting, the fight, the cast
                var st = PlayerFirst != null && PlayerFirst.Rod != null ? PlayerFirst.Rod.State : RodState.Idle;
                int bucket = st == RodState.Fight ? 1 : st is RodState.Charging or RodState.Flying ? 2 : 0;
                GiveMsState[bucket] += ms;
                if (GiveFrameSeen != Time.frameCount)
                {
                    GiveFrameSeen = Time.frameCount;
                    GiveFrames++;
                    GiveFramesState[bucket]++;
                }
            }
            if (_viewCamera == null)
                return;
            _allRenderers ??= GetComponentsInChildren<Renderer>(true);
            bool own = camera == _viewCamera || (AlsoOwnCamera != null && camera == AlsoOwnCamera);
            // (0.22.13) in first person the lake's mirror leaves the world's body and its rod out: from a mirror camera
            // under the bank the rod stood up the middle of the water as a wide pale wedge (the user's screenshot)
            bool mirrorOff = this == PlayerWorld && camera.cameraType == CameraType.Reflection
                && PlayerFirst != null && PlayerFirst.isActiveAndEnabled && !PlayerFirst.ViewThird;
            foreach (var r in _allRenderers)
            {
                if (r == null)
                    continue;
                if (this == PlayerWorld)
                    r.forceRenderingOff = mirrorOff;
                if (FirstPerson)
                {
                    r.enabled = own && !_lodOff.Contains(r);
                    r.shadowCastingMode = ShadowCastingMode.Off;
                }
                else
                    r.shadowCastingMode = own ? ShadowCastingMode.ShadowsOnly : ShadowCastingMode.On;
            }
            if (camera == _viewCamera)
            {
                int lods = 0;
                foreach (var r in _allRenderers)
                    if (r != null && r.enabled && r.gameObject.name.Contains("_LOD")
                        && (FirstPerson || r.GetComponentInParent<LODGroup>() == null))
                        lods++;
                LodShownInView = lods;
            }
            // the head stays hidden in the player's own view (the camera is inside it)
            if (FirstPerson && own && HideHead)
                foreach (var r in _headParts)
                    r.enabled = false;
            // the game's rod, held where the view frames it, belongs to the first-person body: the other cameras see the
            // world's body with its own rod (game round 55: two rods crossed in the side views)
            if (FirstPerson && PlayerWorld != null && Rod?.RodRoot is { } rodRoot)
            {
                // Replacement models live below the same RigFrame. Its child count
                // stays constant even when new meshes finish loading asynchronously.
                if (_gameRodRenderers == null || _renderedRoot != rodRoot || _renderedRigRevision != Rod.RigRevision)
                {
                    _gameRodRenderers = rodRoot.GetComponentsInChildren<Renderer>(true);
                    _renderedRoot = rodRoot;
                    _renderedRigRevision = Rod.RigRevision;
                }
                foreach (var r in _gameRodRenderers)
                    if (r != null)
                        r.forceRenderingOff = !own && !GameRodEverywhere;
            }
            // the line: from the rod each camera sees (game round 59: from the hidden game rod's tip it hung 1-4 m off the
            // world body's rod in the side views)
            if (FirstPerson && Rod != null)
            {
                var world = PlayerWorld;
                bool other = !own && !GameRodEverywhere && world != null && world._model.gameObject.activeSelf;
                Rod.ShowLineFor(other ? world!._clipRod : null, other ? world!.VisibleTip() : null, other ? world!._clipGuides : null);
            }
        }

        /// <summary>An angler by the water at <paramref name="root"/> (feet on the ground, facing +Z), with the game's rod
        /// model and the factory reel on the clips' nodes; null without the models.</summary>
        public static AnglerMotion? CreateNpc(Transform root, int seed) => CreateNpc(root, seed, Female, null, null);

        /// <summary>
        /// The angler's own look (the anglers by the water: other players' figures): the shirt, the vest and the trousers
        /// tinted (their own material copies, the weave kept), the hat shown or not (only the man's body has one).
        /// </summary>
        public void Outfit(Color shirt, Color vest, Color trousers, bool hat)
        {
            var copies = new Dictionary<Material, Material>();
            foreach (var r in _model.GetComponentsInChildren<Renderer>(true))
            {
                if (r.gameObject.name.StartsWith("Hat"))
                {
                    r.gameObject.SetActive(hat);
                    continue;
                }
                var mats = r.sharedMaterials;
                bool changed = false;
                for (int i = 0; i < mats.Length; i++)
                {
                    var m = mats[i];
                    if (m == null)
                        continue;
                    Color? tint = m.name switch { "angler/shirt" => shirt, "angler/vest" => vest, "angler/trousers" => trousers, _ => null };
                    if (tint is not Color c || !m.HasProperty("_Color"))
                        continue;
                    if (!copies.TryGetValue(m, out var copy))
                    {
                        copy = new Material(m) { name = m.name + "/own" };
                        copy.SetColor("_Color", m.GetColor("_Color") * c);
                        copies[m] = copy;
                    }
                    mats[i] = copy;
                    changed = true;
                }
                if (changed)
                    r.sharedMaterials = mats;
            }
        }

        /// <summary>The reel's spool node (the line leaves it: Anglers draws the line from there through the guides).</summary>
        public Transform? SpoolNode => _clipRod != null ? ModelLibrary.Find(_clipRod, "Reel_Spool") : null;

        /// <summary>An angler by the water in one of the two bodies with its own rod and reel (factory ids; null: the
        /// clips' pair). The clips' own hands hold whatever gear it has (re-solving the grip for another rod swung the
        /// elbow forwards and up): the factory 2.70 m rods share the clips' rod's sections and handle within millimetres.</summary>
        public static AnglerMotion? CreateNpc(Transform root, int seed, bool female, string? rodId, string? reelId)
        {
            if (!ReadyAs(female))
                return null;
            var motion = Make(root, "FactoryAngler", firstPerson: false, female, rodId, reelId);
            if (motion == null)
                return null;
            motion.Auto = true;
            motion._rng = new System.Random(seed * 7919 + 17);
            motion._autoLeft = 1f + (float)motion._rng.NextDouble() * 5f;
            motion._npcPhase = seed;
            motion.Measure();
            motion.DressTackle();
            motion.FitKnob();
            motion.Ground();
            motion.MakeLods(fromLod1: true);
            return motion;
        }

        private static AnglerMotion? Make(Transform parent, string name, bool firstPerson, bool? asFemale = null, string? rodId = null, string? reelId = null)
        {
            bool female = asFemale ?? Female;
            string bodyId = female ? FemaleBodyId : MaleBodyId, clipsId = female ? FemaleClipsId : MaleClipsId;
            var body = ModelLibrary.Spawn(bodyId);
            var clipsTemplate = ModelLibrary.Template(clipsId);
            if (body == null || clipsTemplate == null)
            {
                if (body != null) Destroy(body);
                return null;
            }
            // the clips' host (the node their paths start at: the scene) and the drive nodes beside the Armature
            var src = clipsTemplate.GetComponentInChildren<Animation>(true);
            var clipRod = ModelLibrary.Find(clipsTemplate.transform, "Rod");
            if (src == null || clipRod == null)
            {
                Destroy(body);
                Debug.LogWarning("ANGLER the clips file has no animations or no Rod node");
                return null;
            }
            var host = src.transform == clipsTemplate.transform ? body.transform
                : ModelLibrary.Find(body.transform, src.name) ?? body.transform;

            var holder = new GameObject(name);
            holder.transform.SetParent(parent, false);
            body.transform.SetParent(holder.transform, false);
            var motion = holder.AddComponent<AnglerMotion>();
            motion.FirstPerson = firstPerson;
            motion._bodyId = bodyId;
            motion._clipsId = clipsId;
            motion._rodId = rodId;
            motion._reelId = reelId;
            motion._model = body.transform;
            // Match the first-person shoulder height and reach to the fixed
            // camera and reel. The separate world body keeps its real stature.
            if (firstPerson && female)
                motion._model.localScale *= 1.075f;
            motion._host = host;
            var rod = Instantiate(clipRod.gameObject, host, false);
            rod.name = "Rod";
            rod.transform.localPosition = clipRod.localPosition;
            rod.transform.localRotation = clipRod.localRotation;
            motion._clipRod = rod.transform;
            motion._clipCrank = ModelLibrary.Find(rod.transform, "Reel_Crank") ?? rod.transform;
            motion._clipKnobNode = ModelLibrary.Find(rod.transform, "Reel_Knob");
            motion._neck = ModelLibrary.Find(body.transform, "neck_01") ?? body.transform;
            motion._pelvis = ModelLibrary.Find(body.transform, "pelvis");
            motion._head = ModelLibrary.Find(body.transform, "Head") ?? motion._neck;

            motion._anim = host.GetComponent<Animation>() ?? host.gameObject.AddComponent<Animation>();
            motion._anim.playAutomatically = false;
            // always: the hands' grip is laid over the clips' pose every frame the angler is seen, and a culled Animation
            // would leave that grip on the bones to be laid over again
            motion._anim.cullingType = AnimationCullingType.AlwaysAnimate;
            var json = ModelLibrary.Json(clipsId);
            var root = json != null ? JObject.Parse(json) : null;
            var info = root?["clips"] as JObject;
            // an angler by the water keeps the clips' hands on any factory gear (asked for by rodId / reelId)
            motion._clipGear = SameGear(root, motion.MyRod, motion.MyReel) || rodId != null || reelId != null;
            motion._clipReelId = ClipReelOf(root);
            foreach (AnimationState s in src)
            {
                if (s.clip == null)
                    continue;
                var clip = s.clip;
                if (motion._anim.GetClip(clip.name) == null)
                    motion._anim.AddClip(clip, clip.name);
                var state = motion._anim[clip.name];
                state.speed = 0f;
                state.wrapMode = WrapMode.ClampForever;
                state.blendMode = AnimationBlendMode.Blend;
                state.weight = 0f;
                state.enabled = false;
                var c = new ClipInfo { Name = clip.name, State = state, Length = clip.length };
                if (info?[clip.name] is JObject j)
                {
                    c.Length = j.Value<float?>("length") ?? clip.length;
                    c.Loop = j.Value<bool?>("loop") ?? false;
                    float turns = j.Value<float?>("crank_turns_total") ?? 0f;
                    c.TurnsPerSecond = c.Length > 0f ? turns / c.Length : 0f;
                    c.Release = (j["events"] as JObject)?.Value<float?>("release") ?? -1f;
                    if (j["events"] is JObject events)
                        foreach (var e in events.Properties())
                            if (e.Value.Type is JTokenType.Float or JTokenType.Integer)
                                c.Events[e.Name] = (float)e.Value;
                    c.Back = j.Value<float?>("back_s") ?? -1f;
                    if (j["rod_pitch_curve"] is JArray pitch && pitch.Count > 1)
                    {
                        float fps = j.Value<float?>("curve_fps") ?? 30f, best = float.MinValue;
                        for (int i = 0; i < pitch.Count; i++)
                            if ((float)pitch[i] > best) { best = (float)pitch[i]; c.PumpTop = i / fps; }
                    }
                }
                motion._clips[clip.name] = c;
                motion._all.Add(c);
            }
            // the rest clips' still copies: the hold and the fight's hold stand on one frame (the user on 0.22.1: no
            // trembling at all, the rest poses static)
            foreach (var restClip in RestClips)
                if (motion._clips.TryGetValue(restClip, out var hold) && hold.State.clip is { } holdClip)
                {
                    string stillName = restClip + StillSuffix;
                    motion._anim.AddClip(holdClip, stillName);
                    var st = motion._anim[stillName];
                    st.speed = 0f;
                    st.wrapMode = WrapMode.ClampForever;
                    st.blendMode = AnimationBlendMode.Blend;
                    st.weight = 0f;
                    st.enabled = false;
                    var still = new ClipInfo { Name = stillName, State = st, Length = hold.Length };
                    motion._clips[stillName] = still;
                    motion._all.Add(still);
                }
            if (ModelLibrary.Json(motion.MyReel) is { } reelJson)
            {
                var r = JObject.Parse(reelJson);
                static Vector3 Rel(JArray at, JArray from) =>
                    new(-((float)at[0] - (float)from[0]), (float)at[1] - (float)from[1], (float)at[2] - (float)from[2]);
                if (r["knob"] is JArray k && r["pivots"]?["Crank"] is JArray p)
                    motion._knobLocal = Rel(k, p);
                // the family generator's json: the knob's base and its middle (KnobGrip), and its length
                else if (r["points"] is JObject pts && pts["KnobPivot"] is JArray kp && pts["HandlePivot"] is JArray hp)
                {
                    motion._knobLocal = Rel(kp, hp);
                    if (pts["KnobGrip"] is JArray kg)
                    {
                        motion._knobGrip = Rel(kg, hp);
                        motion._knobFromJson = true;
                    }
                    if (r["grip"]?["knob_length_mm"] is JToken length)
                        motion._knobHalf = Mathf.Clamp((float)length * 0.0005f, 0.008f, 0.025f);
                }
            }

            ReadBodyFacts(body, bodyId);
            Dress(body);
            foreach (var r in body.GetComponentsInChildren<SkinnedMeshRenderer>(true))
            {
                if (r.sharedMesh != null && r.sharedMesh.isReadable && Tangented.Add(r.sharedMesh))
                    r.sharedMesh.RecalculateTangents();
                r.updateWhenOffscreen = firstPerson;
                // four bones a vertex whatever the quality level (High keeps two, and the cloth then bends at the
                // joints unlike the body under it)
                r.quality = SkinQuality.Bone4;
                // the skin under the sleeves: only a body with its clothes apart (the Meshy body is one surface: its
                // arms' vertices are the sleeves themselves)
                if (r.gameObject.name.StartsWith("Body") && ModelLibrary.Find(body.transform, "Shirt") != null)
                    HideUnderSleeves(r);
                bool lod = r.gameObject.name.Contains("_LOD");
                if (firstPerson && !lod && System.Array.IndexOf(HeadParts, r.gameObject.name) < 0)
                    HideViewShoulder(r);
                if (firstPerson && lod)
                {
                    r.enabled = false;
                    motion._lodOff.Add(r);
                }
                // the head's parts, drawn in first person only when the head is shown (the hair alone is ~100k triangles)
                if (firstPerson && !lod && System.Array.IndexOf(HeadParts, r.gameObject.name) >= 0)
                    motion._headParts.Add(r);
            }
            motion._right = motion.MakeArm("r");
            motion._left = motion.MakeArm("l");
            motion.MeasureSoles();
            motion.MeasureLeftSpeed();
            motion.Go(Pose.Hold, 0f);
            return motion;
        }

        private static readonly HashSet<Mesh> Tangented = new();

        /// <summary>The meshes on the head (hidden with it in first person).</summary>
        private static readonly string[] HeadParts = { "Hair", "Brows", "Lashes", "Eyes", "Cornea", "Teeth", "Tongue", "Hat", "HeadMeshy" };

        private readonly List<Renderer> _headParts = new();

        // the body's facts (angler_v03.json, written by angler_import.py): where the irises lie on the eye picture and
        // whether the model has a cornea of its own over a recessed iris (v03h on)
        private static Vector4 _iris = new(0.293f, 0.291f, 0.707f, 0.703f);
        private static float _irisRadius = 0.11f;
        private static bool _ownCornea;
        // the hair's shine from the body's json (materials.hair.smooth / aniso): long uncovered hair combed back showed the
        // anisotropic highlight as one grey sheet on the crown (the woman); the man's hat hides it. Under FS/Hair's HDRP Hair
        // (Kajiya-Kay) aniso is the first (surface) highlight's strength
        private static float _hairSmooth = 0.55f, _hairAniso = 0.8f;

        // the body Dress is dressing now (its materials are cached per body: the two bodies share slot names)
        private static string _dressing = MaleBodyId;

        private static void ReadBodyFacts(GameObject body, string bodyId)
        {
            _dressing = bodyId;
            _ownCornea = ModelLibrary.Find(body.transform, "Cornea") != null;
            if (ModelLibrary.Json(bodyId) is not { } text)
                return;
            var j = JObject.Parse(text);
            if (j["iris"] is JArray a && a.Count == 4)
                _iris = new Vector4((float)a[0], (float)a[1], (float)a[2], (float)a[3]);
            if (j["iris_radius"] != null)
                _irisRadius = (float)j["iris_radius"]!;
            var hair = j["materials"]?["hair"];
            _hairSmooth = hair?.Value<float?>("smooth") ?? 0.55f;
            _hairAniso = hair?.Value<float?>("aniso") ?? 0.8f;
        }

        /// <summary>The bodies without the skin under the sleeves, by the imported mesh.</summary>
        private static readonly Dictionary<Mesh, Mesh> Sleeved = new();

        // In first person, render the forearms and lower body separately at the joints.
        // Classify once in bind space. Bending the elbow cannot change the mask.
        private static readonly Dictionary<Mesh, Mesh> ViewSleeves = new();

        // UV islands split sleeve seams into slightly quantised vertices
        // with different bone weights. Share positions and skinning only.
        private static void StitchSleeves(Mesh mesh, Vector3[] vertices, Transform[] bones)
        {
            const float tolerance = .00016f;
            var arm = new bool[bones.Length];
            for (int i = 0; i < bones.Length; i++)
                if (bones[i] != null)
                    arm[i] = bones[i].name.StartsWith("upperarm_") || bones[i].name.StartsWith("lowerarm_");
            var weights = mesh.boneWeights;
            if (weights.Length != vertices.Length) return;
            // On the separate skin under the shirt, mixed hand/forearm
            // weights leave a rim poking through the cuff when the wrist bends.
            // Taper it inside the cloth, leaving the exposed hand untouched.
            if (mesh.name.Contains("_sleeved") || mesh.name.StartsWith("Hands"))
            {
                var bind = mesh.bindposes;
                foreach (string side in new[] { "l", "r" })
                {
                    int hand = System.Array.FindIndex(bones, b => b != null && b.name == "hand_" + side);
                    int elbow = System.Array.FindIndex(bones, b => b != null && b.name == "lowerarm_" + side);
                    if (hand < 0 || elbow < 0) continue;
                    var wrist = bind[hand].inverse.MultiplyPoint3x4(Vector3.zero);
                    var axis = (bind[elbow].inverse.MultiplyPoint3x4(Vector3.zero) - wrist).normalized;
                    for (int i = 0; i < vertices.Length; i++)
                    {
                        var v = vertices[i] - wrist;
                        float along = Vector3.Dot(v, axis);
                        if (along <= .008f || along > .19f) continue;
                        var radial = v - axis * along;
                        if (radial.sqrMagnitude > .095f * .095f) continue;
                        float taper = Mathf.SmoothStep(0f, .55f, (along - .008f) / .046f);
                        vertices[i] -= radial * taper;
                    }
                }
            }
            var cells = new Dictionary<Vector3Int, int>(48000);
            int joined = 0;
            for (int i = 0; i < vertices.Length; i++)
            {
                if (!arm[weights[i].boneIndex0]) continue;
                var p = vertices[i];
                var cell = Vector3Int.FloorToInt(p / tolerance);
                float best = tolerance * tolerance;
                int match = -1;
                for (int x = -1; x <= 1; x++)
                for (int y = -1; y <= 1; y++)
                for (int z = -1; z <= 1; z++)
                {
                    if (!cells.TryGetValue(cell + new Vector3Int(x, y, z), out int other)) continue;
                    float distance = (vertices[other] - p).sqrMagnitude;
                    if (distance >= best) continue;
                    best = distance;
                    match = other;
                }
                if (match < 0) { cells[cell] = i; continue; }
                vertices[i] = vertices[match];
                weights[i] = weights[match];
                joined++;
            }
            mesh.vertices = vertices;
            mesh.boneWeights = weights;
            if (SmokeLog) Debug.Log($"ANGLER sleeve seams: {joined} vertices aligned");
        }

        private static void HideViewShoulder(SkinnedMeshRenderer r)
        {
            var mesh = r.sharedMesh;
            if (mesh == null || !mesh.isReadable) return;
            if (ViewSleeves.TryGetValue(mesh, out var cached))
            {
                r.sharedMesh = cached;
                return;
            }
            var bones = r.bones;
            int shoulder = System.Array.FindIndex(bones, b => b != null && b.name == "upperarm_l");
            if (shoulder < 0 || shoulder >= mesh.bindposeCount) return;
            var bind = mesh.bindposes[shoulder];
            var weights = mesh.boneWeights;
            var hiddenBones = new bool[bones.Length];
            for (int i = 0; i < bones.Length; i++)
            {
                if (bones[i] == null) continue;
                string name = bones[i].name;
                hiddenBones[i] = name.StartsWith("spine_") || name.StartsWith("clavicle_")
                    || name.StartsWith("neck_");
            }
            var vertices = mesh.vertices;
            // Cut across the upper arm in bind space. A dominant-weight
            // mask removes isolated faces among the folds of the elbow.
            var binds = mesh.bindposes;
            var trim = new bool[vertices.Length];
            foreach (string side in new[] { "l", "r" })
            {
                int upper = System.Array.FindIndex(bones, b => b != null && b.name == "upperarm_" + side);
                int lower = System.Array.FindIndex(bones, b => b != null && b.name == "lowerarm_" + side);
                if (upper < 0 || lower < 0 || weights.Length != vertices.Length) continue;
                var elbow = binds[lower].inverse.MultiplyPoint3x4(Vector3.zero);
                var axis = (binds[upper].inverse.MultiplyPoint3x4(Vector3.zero) - elbow).normalized;
                for (int i = 0; i < vertices.Length; i++)
                {
                    if (weights[i].boneIndex0 != upper && weights[i].boneIndex0 != lower) continue;
                    float along = Vector3.Dot(vertices[i] - elbow, axis);
                    trim[i] = along > .052f;
                    if (!trim[i] && along > -.15f)
                        weights[i] = new BoneWeight { boneIndex0 = lower, weight0 = 1f };
                }
            }
            var hidden = new bool[vertices.Length];
            int count = 0;
            for (int i = 0; i < vertices.Length; i++)
            {
                if (!trim[i] && (weights.Length != vertices.Length || !hiddenBones[weights[i].boneIndex0])
                    && bind.MultiplyPoint3x4(vertices[i]).sqrMagnitude > .218f * .218f) continue;
                hidden[i] = true;
                count++;
            }
            if (count == 0 && !mesh.name.StartsWith("Hands")) return;
            var copy = Instantiate(mesh);
            if (weights.Length == vertices.Length) copy.boneWeights = weights;
            StitchSleeves(copy, vertices, bones);
            for (int sub = 0; sub < copy.subMeshCount; sub++)
            {
                var indices = mesh.GetTriangles(sub);
                int kept = 0;
                for (int i = 0; i < indices.Length; i += 3)
                {
                    if (hidden[indices[i]] || hidden[indices[i + 1]] || hidden[indices[i + 2]]) continue;
                    indices[kept++] = indices[i];
                    indices[kept++] = indices[i+1];
                    indices[kept++] = indices[i+2];
                }
                copy.SetTriangles(indices, 0, kept, sub, false);
            }
            r.sharedMesh = ViewSleeves[mesh] = copy;
            Debug.Log($"ANGLER first-person shoulder: {mesh.name}, {count} vertices hidden");
        }

        /// <summary>
        /// The body without the skin under the sleeves: the arms' triangles weighted wholly to the upper arm and
        /// forearm bones and over 7 cm from the wrist (in first person the IK bends the arm away from the clip and the
        /// skin came through the shirt right under the eyes; the anglers by the water showed it on the left forearm).
        /// A copy of the mesh, made once per imported mesh (each level of detail).
        /// </summary>
        private static void HideUnderSleeves(SkinnedMeshRenderer r)
        {
            var mesh = r.sharedMesh;
            if (mesh == null || r.bones == null)
                return;
            if (Sleeved.TryGetValue(mesh, out var done))
            {
                r.sharedMesh = done;
                return;
            }
            if (!mesh.isReadable || Sleeved.ContainsValue(mesh))
                return;
            var bones = r.bones;
            var arm = new bool[bones.Length];
            var wrists = new List<Vector3>();
            for (int i = 0; i < bones.Length; i++)
            {
                if (bones[i] == null)
                    continue;
                string n = bones[i].name;
                arm[i] = n.StartsWith("upperarm_") || n.StartsWith("lowerarm_");
                if ((n == "hand_l" || n == "hand_r") && i < mesh.bindposes.Length)
                    wrists.Add(mesh.bindposes[i].inverse.MultiplyPoint3x4(Vector3.zero));
            }
            if (wrists.Count == 0)
                return;
            var vertices = mesh.vertices;
            var weights = mesh.boneWeights;
            var covered = new bool[vertices.Length];
            for (int v = 0; v < vertices.Length; v++)
            {
                var w = weights[v];
                float share = (arm[w.boneIndex0] ? w.weight0 : 0f) + (arm[w.boneIndex1] ? w.weight1 : 0f)
                    + (arm[w.boneIndex2] ? w.weight2 : 0f) + (arm[w.boneIndex3] ? w.weight3 : 0f);
                if (share < 0.97f)
                    continue;
                bool far = true;
                foreach (var wrist in wrists)
                    far &= (vertices[v] - wrist).sqrMagnitude > 0.07f * 0.07f;
                covered[v] = far;
            }
            var copy = Instantiate(mesh);
            copy.name = mesh.name + "_sleeved";
            int cut = 0;
            for (int sub = 0; sub < copy.subMeshCount; sub++)
            {
                var tris = copy.GetTriangles(sub);
                var kept = new List<int>(tris.Length);
                for (int t = 0; t + 2 < tris.Length; t += 3)
                {
                    if (covered[tris[t]] && covered[tris[t + 1]] && covered[tris[t + 2]])
                    {
                        cut++;
                        continue;
                    }
                    kept.Add(tris[t]);
                    kept.Add(tris[t + 1]);
                    kept.Add(tris[t + 2]);
                }
                copy.SetTriangles(kept, sub, false);
            }
            r.sharedMesh = copy;
            Sleeved[mesh] = copy;
            Debug.Log($"ANGLER {mesh.name}: {cut} triangles under the sleeves hidden");
        }

        private Arm? MakeArm(string side)
        {
            var upper = ModelLibrary.Find(_model, "upperarm_" + side);
            var lower = ModelLibrary.Find(_model, "lowerarm_" + side);
            var hand = ModelLibrary.Find(_model, "hand_" + side);
            if (upper == null || lower == null || hand == null)
                return null;
            var arm = new Arm { Upper = upper, Lower = lower, Hand = hand, Index = ModelLibrary.Find(_model, "index_03_" + side), Thumb = ModelLibrary.Find(_model, "thumb_03_" + side) };
            // the fingers' turns at rest from the body's template (straight, T-pose: the clips never play on it)
            var template = ModelLibrary.Template(_bodyId)?.transform;
            var fingers = new List<Finger>();
            foreach (var name in new[] { "index", "middle", "ring", "pinky" })
                if (MakeFinger(name, side, template) is { } f)
                    fingers.Add(f);
            if (fingers.Count == 4)
                arm.Fingers = fingers.ToArray();
            arm.ThumbFinger = MakeFinger("thumb", side, template);
            return arm;
        }

        private Finger? MakeFinger(string finger, string side, Transform? template)
        {
            var f = new Finger();
            for (int i = 0; i < 4; i++)
            {
                string name = i < 3 ? $"{finger}_0{i + 1}_{side}" : $"{finger}_04_leaf_{side}";
                var b = ModelLibrary.Find(_model, name);
                if (b == null)
                    return null;
                f.Bones[i] = b;
                if (i < 3)
                    f.Rest[i] = (template != null ? ModelLibrary.Find(template, name) : null)?.localRotation ?? b.localRotation;
            }
            return f;
        }

        /// <summary>
        /// Reads the clips once: where the knob stands at the reel clip's start (its angle about the crank's axis in the
        /// rod's frame) and which way it goes, and how far the left wrist keeps from the knob while cranking.
        /// </summary>
        private void Measure()
        {
            if (!_clips.TryGetValue("reel_loop", out var reel))
                return;
            var clip = reel.State.clip;
            float Angle(float t)
            {
                clip.SampleAnimation(_host.gameObject, t);
                var v = _clipRod.InverseTransformPoint(_clipCrank.TransformPoint(_knobLocal)) - _clipRod.InverseTransformPoint(_clipCrank.position);
                return Mathf.Atan2(v.z, v.y);
            }
            _clipKnobAngle0 = Angle(0f);
            float quarter = Mathf.DeltaAngle(_clipKnobAngle0 * Mathf.Rad2Deg, Angle(0.25f) * Mathf.Rad2Deg);
            _clipKnobSign = quarter >= 0f ? 1f : -1f;
            float sum = 0f, index = 0f, thumb = 0f;
            for (int i = 0; i < 8; i++)
            {
                clip.SampleAnimation(_host.gameObject, i * 0.125f);
                if (_left == null)
                    continue;
                var knob = _clipCrank.TransformPoint(_knobLocal);
                sum += Vector3.Distance(_left.Hand.position, knob);
                if (_left.Index != null) index += Vector3.Distance(_left.Index.position, knob);
                if (_left.Thumb != null) thumb += Vector3.Distance(_left.Thumb.position, knob);
            }
            _leftPinch = sum / 8f;
            _clipIndexKnob = index / 8f * 1000f;
            _clipThumbKnob = thumb / 8f * 1000f;
            if (_clips.TryGetValue("hold_idle", out var hold))
                hold.State.clip.SampleAnimation(_host.gameObject, 0f);
            // the palm's side, read off the clip: the right hand holds the handle, so the handle lies on its palm's side
            // (the left hand is the mirror image: the same cross product points the other way)
            if (_right is { Fingers: { Length: 4 } } r)
            {
                var m = r.Fingers[1].Bones[0].position;
                var n = Vector3.Cross(m - r.Hand.position, r.Fingers[0].Bones[0].position - r.Fingers[3].Bones[0].position);
                var axisPoint = _clipRod.position + _clipRod.up * Vector3.Dot(m - _clipRod.position, _clipRod.up);
                r.PalmSign = Vector3.Dot(n, axisPoint - m) >= 0f ? 1f : -1f;
                if (_left != null)
                    _left.PalmSign = -r.PalmSign;
                Debug.Log($"ANGLER palm sign right {r.PalmSign:+0;-0}, left {(_left?.PalmSign ?? 0f):+0;-0}");
            }
            Debug.Log($"ANGLER clips {_clips.Count}: knob at {_clipKnobAngle0 * Mathf.Rad2Deg:0} deg at the reel clip's start, " +
                      $"{quarter:0} deg in a quarter second ({(_clipKnobSign < 0 ? "atan2 falling" : "atan2 rising")}), left wrist {_leftPinch * 1000f:0} mm from the knob");
        }

        // ------------------------------------------------------------------ the look

        /// <summary>
        /// HDRP materials per slot of the V0.3 body: skin with subsurface scattering (FS/Skin, the Skin diffusion
        /// profile), hair, brows and lashes alpha-clipped HDRP Hair (FS/Hair: Kajiya-Kay, highlights in the hair's colour), the eyes with a refracted iris under
        /// a clear coat (FS/Eye), clothes woven (FS/Cloth: the weave as a detail normal and a fibre sheen), the rest
        /// FS/LitTex. The pictures are glTFast's.
        /// </summary>
        private static void Dress(GameObject body)
        {
            foreach (var r in body.GetComponentsInChildren<Renderer>(true))
            {
                bool isBrows = r.gameObject.name.StartsWith("Brows");
                if (isBrows && r is SkinnedMeshRenderer brows && brows.sharedMesh != null)
                    BrowsFacingUp(brows.sharedMesh);
                var mats = r.sharedMaterials;
                for (int i = 0; i < mats.Length; i++)
                    if (mats[i] != null)
                    {
                        if (MaterialFor(mats[i]) is { } m)
                            mats[i] = isBrows ? BrowsOf(m) : m;
                        else
                            r.enabled = false;  // a cornea without its graph: FS/Eye's own wet coat does instead
                    }
                r.sharedMaterials = mats;
                // FISHSIM_HIDE_MESH=Cornea,Eyes (diagnostics, the face shots): the named meshes left out
                if (HiddenMeshes.Length > 0 && System.Array.IndexOf(HiddenMeshes, r.gameObject.name) >= 0)
                    r.enabled = false;
            }
        }

        private static readonly string[] HiddenMeshes = (System.Environment.GetEnvironmentVariable("FISHSIM_HIDE_MESH") ?? "")
            .Split(',', System.StringSplitOptions.RemoveEmptyEntries);

        private static readonly Dictionary<string, Material> Mats = new();
        private static readonly Dictionary<Texture, Texture> Bled = new();
        private static readonly HashSet<Mesh> BrowsTurned = new();
        private static readonly Dictionary<Material, Material> BrowMats = new();

        /// <summary>
        /// The brows share the hair's material in the factory's model, but lie flat on the lit forehead in a thin layer:
        /// drawn like the hair they read as ink strokes, darker and greyer than their picture (r35 close-up: strands at sRGB
        /// 0.25/0.18/0.15 against the picture's 0.35/0.26/0.18, Dostęp/Solver 2026-12-14: "black lines"). Their own copy:
        /// the picture's brown a little lighter and warmer, and the strands a little see-through (the dithered cut under TAA
        /// lets the skin through their soft edges).
        /// </summary>
        private static Material BrowsOf(Material hair)
        {
            if (hair.shader == null || hair.shader.name != "FS/Hair" || !hair.HasProperty("_Color"))
                return hair;
            if (!BrowMats.TryGetValue(hair, out var m))
            {
                m = new Material(hair) { name = hair.name + "/brows" };
                // the picture's own colour (v23: the Solver's dark brown hairs; v21's lighter strands took 1.45/1.35/1.22),
                // the strands a little see-through
                m.SetColor("_Color", new Color(1f, 1f, 1f, 0.85f));
                // short hairs lying on the skin shine as little as it does: the hair's long anisotropic highlight drew
                // white streaks along their tips in the sun (the Solver on r35 with v22, 2026-12-14)
                m.SetFloat("_Smooth", 0.2f);
                m.SetFloat("_Aniso", 0f);
                BrowMats[hair] = m;
            }
            return m;
        }

        /// <summary>
        /// The brows' cards lie along the brow ridge with their normals out and down (the factory's v03: 0.34 down on
        /// average), so the noon sun from above grazed them and the brown brows read black in the game (Dostęp
        /// 2026-12-14). Hairs lying on the skin are lit as the skin under them is: the normals are turned towards the
        /// forehead's (out and a little up). Once per mesh (the bind pose stands upright).
        /// </summary>
        private static void BrowsFacingUp(Mesh mesh)
        {
            if (!BrowsTurned.Add(mesh) || !mesh.isReadable)
                return;
            var normals = mesh.normals;
            for (int i = 0; i < normals.Length; i++)
            {
                var n = normals[i];
                var flat = new Vector3(n.x, 0f, n.z);
                if (flat.sqrMagnitude < 1e-6f)
                    continue;
                normals[i] = (flat.normalized * 0.95f + Vector3.up * 0.3f).normalized;
            }
            mesh.normals = normals;
        }

        /// <summary>
        /// The strands' picture with their colour carried into the see-through texels around them (the factory leaves
        /// those near black, 0.1 against the strands' 0.31/0.25/0.2: every smaller mip mixed the black in and the hair and
        /// brows read black at any distance, Dostęp 2026-12-14). Each see-through texel takes the colour of the strands
        /// nearest it (the finest level of an alpha-weighted pyramid that has any), its alpha kept; mipmapped and
        /// block-compressed again. Once per picture.
        /// </summary>
        private static Texture StrandColourBled(Texture src)
        {
            if (Bled.TryGetValue(src, out var done) && done != null)
                return done;
            int w = src.width, h = src.height;
            var rt = RenderTexture.GetTemporary(w, h, 0, RenderTextureFormat.ARGB32, RenderTextureReadWrite.sRGB);
            var was = RenderTexture.active;
            Graphics.Blit(src, rt);
            RenderTexture.active = rt;
            var t = new Texture2D(w, h, TextureFormat.RGBA32, true, false) { name = src.name + "_bled" };
            t.ReadPixels(new Rect(0, 0, w, h), 0, 0, false);
            RenderTexture.active = was;
            RenderTexture.ReleaseTemporary(rt);
            var px = t.GetPixels32();
            // the pyramid of alpha-weighted colour (rgb * a, a) down to 1x1
            var levels = new List<(Vector4[] V, int W, int H)>();
            var l0 = new Vector4[w * h];
            for (int i = 0; i < px.Length; i++)
            {
                float a = px[i].a / 255f;
                l0[i] = new Vector4(px[i].r * a, px[i].g * a, px[i].b * a, a);
            }
            levels.Add((l0, w, h));
            while (levels[^1].W > 1 || levels[^1].H > 1)
            {
                var (pv, pw, ph) = levels[^1];
                int nw = Mathf.Max(1, pw / 2), nh = Mathf.Max(1, ph / 2);
                var nv = new Vector4[nw * nh];
                for (int y = 0; y < nh; y++)
                    for (int x = 0; x < nw; x++)
                    {
                        Vector4 sum = default;
                        for (int dy = 0; dy < 2; dy++)
                            for (int dx = 0; dx < 2; dx++)
                                sum += pv[Mathf.Min(2 * y + dy, ph - 1) * pw + Mathf.Min(2 * x + dx, pw - 1)];
                        nv[y * nw + x] = sum * 0.25f;
                    }
                levels.Add((nv, nw, nh));
            }
            for (int y = 0; y < h; y++)
                for (int x = 0; x < w; x++)
                {
                    int i = y * w + x;
                    if (px[i].a >= 128)
                        continue;
                    for (int k = 1; k < levels.Count; k++)
                    {
                        var (lv, lw, lh) = levels[k];
                        var v = lv[Mathf.Min(y >> k, lh - 1) * lw + Mathf.Min(x >> k, lw - 1)];
                        if (v.w > 0.02f)
                        {
                            px[i] = new Color32((byte)Mathf.Clamp(v.x / v.w, 0f, 255f), (byte)Mathf.Clamp(v.y / v.w, 0f, 255f),
                                (byte)Mathf.Clamp(v.z / v.w, 0f, 255f), px[i].a);
                            break;
                        }
                    }
                }
            t.SetPixels32(px);
            t.Apply(true, false);
            t.Compress(true);
            t.Apply(false, true);
            t.wrapMode = src.wrapMode;
            t.filterMode = FilterMode.Trilinear;
            t.anisoLevel = Mathf.Max(src.anisoLevel, 4);
            Bled[src] = t;
            return t;
        }

        private static Material? MaterialFor(Material src)
        {
            string slot = src.name.Replace(" (Instance)", "").Trim().ToLowerInvariant();
            if (Mats.TryGetValue(_dressing + "/" + slot, out var done) && done != null)
                return done;
            Texture? Tex(params string[] names)
            {
                foreach (var n in names)
                    if (src.HasProperty(n) && src.GetTexture(n) is { } t)
                        return t;
                return null;
            }
            float rough = 0.7f;
            foreach (var n in new[] { "roughnessFactor", "_Roughness" })
                if (src.HasProperty(n)) { rough = src.GetFloat(n); break; }
            var albedo = Tex("baseColorTexture", "_BaseMap", "_MainTex", "_BaseColorMap");
            var normal = Tex("normalTexture", "_BumpMap", "_NormalMap");
            var mr = Tex("metallicRoughnessTexture", "_MetallicGlossMap");
            float cutoff = -1f;
            foreach (var n in new[] { "alphaCutoff", "_AlphaCutoff" })
                if (src.HasProperty(n)) { cutoff = src.GetFloat(n); break; }
            string shader = slot switch
            {
                "skin" or "skin_hands" => "FS/Skin",   // skin_hands: the V0.3 hands grafted onto the Meshy body (own pictures)
                "eyes" => "FS/Eye",
                "cornea" => "FS/Cornea",
                "hair" or "brows" or "lashes" => "FS/Hair",
                "shirt" or "trousers" or "vest" or "hat" or "meshy" => "FS/Cloth",
                _ => "FS/LitTex",
            };
            var s = Shader.Find(shader);
            if (s == null && slot == "cornea")
            {
                Debug.LogWarning("ANGLER no shader FS/Cornea: the cornea is hidden");
                return null;
            }
            if (s == null)
            {
                Debug.LogWarning($"ANGLER no shader {shader}, {slot} falls back to FS/LitTex");
                shader = "FS/LitTex";
                s = Shader.Find(shader);
            }
            if (s == null)
                return src;
            var m = new Material(s) { name = "angler/" + slot };
            if (albedo != null && shader == "FS/Hair")
                albedo = StrandColourBled(albedo);
            if (albedo != null)
                m.SetTexture("_MainTex", albedo);
            if (normal != null && m.HasProperty("_BumpMap"))
                m.SetTexture("_BumpMap", normal);
            switch (shader)
            {
                case "FS/Skin":
                    // the model's occlusion (R) and roughness (G) where it has the picture (v03h on)
                    if (mr != null)
                    {
                        m.SetTexture("_MRMap", mr);
                        m.SetFloat("_UseMR", 1f);
                    }
                    m.SetFloat("_BumpScale", normal != null ? 1f : 0f);
                    m.SetFloat("_Smooth", 0.42f);
                    m.SetFloat("_Pores", 1f);
                    m.SetFloat("_PoreScale", 900f);
                    // thick (little sun through) where the model brings no thickness map (r31: the map's alpha was lost
                    // in the glb's JPEG)
                    m.SetFloat("_Thickness", 0.85f);
                    // the skin as painted: v21/v17 (tanned, the Solver's) are at R/G 1.32, G/B 1.19 at noon against the
                    // reference's 1.38/1.23, a cooler tint pushed G/B below it (r32 on v20: 1.08)
                    m.SetColor("_Color", Color.white);
                    break;
                case "FS/Eye":
                    // the hard glassy gloss is the cornea's and the tear film's, not the iris's and the sclera's (the
                    // Solver, 2026-12-14: the eyes read grey and glassy at 0.9)
                    m.SetFloat("_Smooth", 0.75f);
                    m.SetVector("_Iris", _iris);
                    m.SetFloat("_IrisRadius", _irisRadius);
                    // the model's own cornea and recessed iris: the depth is in the geometry, the rim painted
                    m.SetFloat("_IrisDepth", _ownCornea ? 0f : 0.0025f);
                    m.SetFloat("_Limbal", _ownCornea ? 0.3f : 0.45f);   // the iris's dark rim seen from a metre
                    break;
                case "FS/Cornea":
                    m.SetFloat("_Smooth", 0.97f);
                    m.SetFloat("_Alpha", 0.03f);   // the sky's reflection greyed the hazel iris at 0.06
                    break;
                case "FS/Hair":
                    m.SetFloat("_Smooth", slot == "hair" ? _hairSmooth : 0.35f);
                    m.SetFloat("_Aniso", slot == "hair" ? _hairAniso : 0.3f);
                    m.SetFloat("_Cutoff", cutoff > 0f ? cutoff : slot == "hair" ? 0.45f : 0.4f);
                    m.SetFloat("_BumpScale", normal != null ? 1f : 0f);
                    m.SetFloat("_Cull", 0f);
                    break;
                case "FS/Cloth":
                    // the weave: the shirt plain, the trousers a twill, the vest canvas, the hat a felt (no weave)
                    m.SetFloat("_Weave", slot switch { "trousers" => 1f, "vest" => 2f, _ => 0f });
                    m.SetFloat("_Threads", slot switch { "vest" => 520f, "hat" => 1400f, _ => 900f });
                    // the Meshy body's clothes carry their weave in the picture: no procedural threads on top (FS/Cloth
                    // only for its first-person near cut)
                    m.SetFloat("_Detail", slot switch { "hat" => 0.25f, "meshy" => 0f, _ => 1f });
                    // (0.22.12) the Meshy clothes are a single open shell: drawn from both sides, a look into the cuff
                    // meets the sleeve's inside instead of the ground behind it (the user saw a gap at the wrist)
                    if (slot == "meshy")
                        m.SetFloat("_Cull", 0f);
                    m.SetFloat("_Sheen", slot == "vest" ? 0.05f : 0.08f);
                    m.SetFloat("_Smooth", Mathf.Clamp01(1f - rough) * 0.9f);
                    m.SetFloat("_BumpScale", 1f);
                    // the factory's photographed threads (a CC0 cloth's detail map, extras.detail_map of the glb) in place
                    // of the procedural weave, where the garment carries one
                    if (ModelLibrary.DetailMapOf(src) is { } detail)
                    {
                        m.SetTexture("_DetailMap", detail.Map);
                        m.SetFloat("_DetailTile", detail.TilesPerMetre);
                    }
                    break;
                default:
                    m.SetFloat("_Glossiness", Mathf.Clamp01(1f - rough));
                    if (slot is "teeth" or "tongue")
                        m.SetFloat("_Spec", 0.5f);
                    break;
            }
            if (src.HasProperty("_AlphaCutoffEnable") && src.GetFloat("_AlphaCutoffEnable") > 0.5f && shader == "FS/LitTex")
            {
                m.SetFloat("_Cutoff", 0.4f);
                m.SetFloat("_Cull", 0f);
            }
            return Mats[_dressing + "/" + slot] = HdLook.Ready(m);
        }

        /// <summary>
        /// The NPC's knob as its mesh has it: the factory's "knob" point is where the knob meets the crank's arm, and the
        /// knob reaches out from it along the crank's X (spin_3000: a rubber paddle 30 mm long, 22 x 10 mm across). Its
        /// middle and half length come from the crank's vertices within 14 mm of that line beyond the point; the pinch held
        /// the point itself, so the paddle's outer half stuck out through the fist.
        /// </summary>
        private void FitKnob()
        {
            if (_knobFromJson)
            {
                Debug.Log($"ANGLER the knob from {MyReel}'s json: held at {Mm(_knobGrip)} mm in the crank's space, " +
                    $"{_knobHalf * 2000f:0} mm long");
                return;
            }
            _knobGrip = _knobLocal;
            float sign = _knobLocal.x >= 0f ? 1f : -1f, end = 0f;
            int count = 0;
            foreach (var mf in _clipCrank.GetComponentsInChildren<MeshFilter>(true))
            {
                var mesh = mf.sharedMesh;
                if (mesh == null || !mesh.isReadable)
                    continue;
                var m = _clipCrank.worldToLocalMatrix * mf.transform.localToWorldMatrix;
                foreach (var v in mesh.vertices)
                {
                    var p = m.MultiplyPoint3x4(v);
                    float along = (p.x - _knobLocal.x) * sign;
                    if (along < 0f || along > 0.06f || Mathf.Abs(p.y - _knobLocal.y) > 0.014f || Mathf.Abs(p.z - _knobLocal.z) > 0.014f)
                        continue;
                    end = Mathf.Max(end, along);
                    count++;
                }
            }
            if (count < 20 || end < 0.01f)
                return;
            _knobHalf = Mathf.Clamp(end * 0.5f, 0.008f, 0.025f);
            _knobGrip.x += sign * end * 0.5f;
            Debug.Log($"ANGLER the knob reaches {end * 1000f:0} mm out from the crank's arm: held {end * 500f:0} mm out ({count} vertices)");
        }

        /// <summary>The game's rod model on the clips' rod sections and the factory reel's parts on its nodes.</summary>
        /// <summary>The clips' rod's guide rings (the line inside that rod runs through them: Fishing.ShowLineFor).</summary>
        private readonly List<Transform> _clipGuides = new();
        public IReadOnlyList<Transform> ClipGuides => _clipGuides;

        private void DressTackle()
        {
            _clipReel = ModelLibrary.Find(_clipRod, "Reel");
            bool factoryRod = FactoryRod.Is(MyRod);
            _clipGuides.Clear();
            if (ModelLibrary.Spawn(MyRod, _clipRod) is { } rod)
            {
                _npcRod = rod.transform;
                // its line points (factory rods: LineGuidePoint<i> under the sections, so they bend with the clip's rod)
                if (factoryRod)
                    _clipGuides.AddRange(FactoryRod.Guides(rod.transform));
                rod.transform.localPosition = Vector3.zero;
                rod.transform.localRotation = Quaternion.identity;
                // a factory rod keeps its own materials and guides
                if (!factoryRod)
                    TackleLook.DressRod(rod, MyRod, null);
                // the clips' rod: 2.70 m, ten sections of 0.212 m from 0.25 m over the butt (Fishing's frame); the
                // factory Raiden 2.70 m has these very sections, a Meshy rod's are stretched to them
                for (int i = 0; i < 10; i++)
                    if (ModelLibrary.Find(rod.transform, $"Seg{i}") is { } seg && ModelLibrary.Find(_clipRod, $"Rod_Seg{i}") is { } joint)
                    {
                        seg.SetParent(joint, false);
                        seg.localPosition = Vector3.zero;
                        seg.localRotation = Quaternion.identity;
                        seg.name = "Model" + i;
                        if (!factoryRod)
                            TackleLook.FitLength(seg, 0.212f, i == 9);
                    }
            }
            if (ModelLibrary.Spawn(MyReel) is { } reel)
            {
                // the clips' reel nodes stand at the pivots of the reel they were made with: another reel's parts go to
                // their own pivots (within a few mm) and its foot onto the rod's seat (the rod's json ReelMount, else the
                // clips' reel's); the same reel stays as it is (the Hokuto's crank pivot lies 1.5 mm and its bail's 2.5 mm
                // from the bench reel's: measured against the bench they turned off their own pivots)
                var frame = FactoryReel.FrameOf(MyReel);
                bool other = MyReel != _clipReelId;
                var bench = other ? FactoryReel.FrameOf(_clipReelId) : frame;
                static Vector3 M(float[]? a) => a is { Length: 3 } ? new Vector3(-a[0], a[1], a[2]) : Vector3.zero;
                if (frame != null && bench != null && other && _clipReel != null)
                {
                    var seat = FactoryRod.ReelMount(MyRod) ?? _clipReel.localPosition + M(bench.foot);
                    var was = _clipReel.localPosition;
                    _clipReel.localPosition = seat - M(frame.foot);
                    Debug.Log($"ANGLER reel {MyReel}: its foot on the seat at {Mm(seat)} mm, the reel moved " +
                        $"{Mm(_clipReel.localPosition - was)} mm from the clips' reel {_clipReelId}");
                }
                var placed = new Dictionary<string, Transform>();
                foreach (var part in new[] { "Body", "Spool", "Rotor", "Bail", "Crank" })
                    if (ModelLibrary.Find(reel.transform, part) is { } p && ModelLibrary.Find(_clipRod, "Reel_" + part) is { } node)
                    {
                        placed[part] = p;
                        var off = frame != null && bench != null && other
                            ? M(Pivot(frame, part)) - M(Pivot(bench, part)) : Vector3.zero;
                        p.SetParent(node, false);
                        p.localPosition = off;
                        p.localRotation = Quaternion.identity;
                        if (part == "Crank")
                        {
                            _knobLocal += off;
                            if (_knobFromJson)
                                _knobGrip += off;
                        }
                    }
                _gear = MakeGear(_npcRod, FactoryRod.ReelMount(MyRod), placed.GetValueOrDefault("Body"), placed.GetValueOrDefault("Rotor"),
                    placed.GetValueOrDefault("Crank"), placed.GetValueOrDefault("Bail"), frame, MyRod);
                _crankPart = placed.GetValueOrDefault("Crank");
                if (ModelLibrary.Find(reel.transform, "DragKnob") is { } knob && ModelLibrary.Find(_clipRod, "Reel_DragKnob") is { } dragNode)
                {
                    knob.SetParent(dragNode, false);
                    knob.localPosition = Vector3.zero;
                    knob.localRotation = Quaternion.identity;
                }
                foreach (var r in _clipRod.GetComponentsInChildren<MeshRenderer>(true))
                    if (r.gameObject.name.Contains("_L") && ReelMaterial(r.gameObject.name) is { } m)
                        r.sharedMaterial = m;
                Destroy(reel);
            }
        }

        // ------------------------------------------------------------------ the gear's assembly (the trace)

        /// <summary>
        /// The reel against the rod and its moving parts against their pivots, by the factory's points (the coordinator,
        /// 2026-12-12, after the user saw a reel off its rod: docs/montaz_3_wedki_3_kolowrotki.jpg): the reel's foot
        /// (ReelFoot) on the rod's ReelMount and the reel turned as the rod (the mount is a translation:
        /// anim_core.place_on), the crank on its HandlePivot turning only about the crank's axis, the knob (KnobPivot) at
        /// its radius and offset along that axis, the bail on its BailPivot turning only about its axis on the rotor.
        /// The rendered parts are measured, not the drive nodes: a part that left its node shows.
        /// </summary>
        internal sealed class GearRig
        {
            public Transform Rod = null!, Body = null!;
            public Transform? Rotor, Crank, Bail, Knob;
            public Vector3 Seat, Foot, Hub, BailAt, BailAxis;
            public Vector3? Grip, RearGrip;
            public float KnobRadius, KnobAlong;
        }

        private GearRig? _gear;

        internal static GearRig? MakeGear(Transform? rod, Vector3? seat, Transform? body, Transform? rotor, Transform? crank,
            Transform? bail, FactoryReel.Frame? f, string rodId = "")
        {
            if (rod == null || seat == null || body == null || f == null || f.foot is not { Length: 3 })
                return null;
            static Vector3 M(float[]? a) => a is { Length: 3 } ? new Vector3(-a[0], a[1], a[2]) : Vector3.zero;
            var pb = M(f.pivots?.Body);
            var g = new GearRig
            {
                Rod = rod, Body = body, Rotor = rotor, Crank = crank, Bail = bail, Seat = seat.Value,
                Foot = M(f.foot) - pb, Hub = M(f.pivots?.Crank) - pb,
                BailAt = M(f.pivots?.Bail) - M(f.pivots?.Rotor),
                BailAxis = M(f.bail_axis is { Length: 3 } ? f.bail_axis : new[] { 1f, 0f, 0f }).normalized,
                Grip = FactoryRod.GripPoint(rodId), RearGrip = FactoryRod.RearGripPoint(rodId),
            };
            if (crank != null && ModelLibrary.Find(crank, "KnobPivot") is { } knob && f.knob is { Length: 3 })
            {
                g.Knob = knob;
                var v = M(f.knob) - M(f.pivots?.Crank);
                g.KnobAlong = v.x;
                g.KnobRadius = new Vector2(v.y, v.z).magnitude;
            }
            return g;
        }

        /// <summary>The assembly's errors this frame: foot from the seat (mm), the reel's turn against the rod (deg), the
        /// crank from its pivot (mm) and off its axis (deg), the knob from its circle (mm), the bail from its pivot (mm) and
        /// off its axis (deg); NaN where the part is missing.</summary>
        internal static (float Mount, float MountDeg, float Crank, float CrankDeg, float Knob, float Bail, float BailDeg) GearError(GearRig g)
        {
            float nan = float.NaN;
            float mount = Vector3.Distance(g.Body.TransformPoint(g.Foot), g.Rod.TransformPoint(g.Seat)) * 1000f;
            float mountDeg = Quaternion.Angle(g.Rod.rotation, g.Body.rotation);
            float crank = nan, crankDeg = nan, knob = nan, bail = nan, bailDeg = nan;
            var hub = g.Body.TransformPoint(g.Hub);
            var axis = g.Body.TransformDirection(Vector3.right).normalized;
            if (g.Crank != null)
            {
                crank = Vector3.Distance(g.Crank.position, hub) * 1000f;
                crankDeg = Vector3.Angle(g.Crank.TransformDirection(Vector3.right), axis);
            }
            if (g.Knob != null)
            {
                var v = g.Knob.position - hub;
                float along = Vector3.Dot(v, axis), radius = (v - along * axis).magnitude;
                knob = new Vector2(radius - g.KnobRadius, along - g.KnobAlong).magnitude * 1000f;
            }
            if (g.Bail != null && g.Rotor != null)
            {
                bail = Vector3.Distance(g.Bail.position, g.Rotor.TransformPoint(g.BailAt)) * 1000f;
                bailDeg = Vector3.Angle(g.Bail.TransformDirection(g.BailAxis), g.Rotor.TransformDirection(g.BailAxis));
            }
            return (mount, mountDeg, crank, crankDeg, knob, bail, bailDeg);
        }

        /// <summary>The gear this body shows: its own (an angler by the water, the world's body) or the game's rod in the
        /// hands (first person, when it is the factory gear).</summary>
        private GearRig? GearNow()
        {
            if (!FirstPerson)
                return _gear;
            if (Rod == null)
                return null;
            var (rod, rodId, body, rotor, crank, bail, reelId) = Rod.GearParts;
            if (_fpGear != null && _fpGear.Rod == rod && _fpGear.Body == body && _fpGear.Crank == crank)
                return _fpGear;
            _fpGear = FactoryRod.Is(rodId) && FactoryReel.Is(reelId)
                ? MakeGear(rod, FactoryRod.ReelMount(rodId), body, rotor, crank, bail, FactoryReel.FrameOf(reelId), rodId) : null;
            return _fpGear;
        }

        private GearRig? _fpGear;

        /// <summary>
        /// The bail kept on the rotor: the clips key the bail's node in the reel's frame (the rotor's turn and the bail's
        /// own swing together), so a crossfade or the frames' interpolation blends the two separately and the bail tipped off
        /// its axis (game round 56, rule M0: 12.8 deg in a hold-to-cast crossfade, 4.9 deg closing in bail_close_crank). The
        /// rendered bail takes only the swing about its axis from the animated node, carried by the rendered rotor, on its
        /// BailPivot. Read from the node each frame (never from the part), so nothing builds up.
        /// </summary>
        /// <summary>Whether this body's own bail shows open (the world body's and the anglers' clip reels; the first-person
        /// body shows the game's rod: <see cref="Fishing.BailOpen"/>).</summary>
        public bool ShownBailOpen { get; private set; }

        private void HoldBail()
        {
            if (_gear is not { Bail: { } bail, Rotor: { } rotor } g || bail.parent == null)
                return;
            var rel = Quaternion.Inverse(rotor.rotation) * bail.parent.rotation;
            var a = g.BailAxis;
            var v = new Vector3(rel.x, rel.y, rel.z);
            var proj = Vector3.Dot(v, a) * a;
            var twist = new Quaternion(proj.x, proj.y, proj.z, rel.w);
            float n = Mathf.Sqrt(twist.x * twist.x + twist.y * twist.y + twist.z * twist.z + twist.w * twist.w);
            twist = n > 1e-6f ? new Quaternion(twist.x / n, twist.y / n, twist.z / n, twist.w / n) : Quaternion.identity;
            // the clip's bail stays shut through the preparation until this body's left index has met it (BailReach;
            // Dostęp on the review of 0.22.3: the bail opens only on the fingers' contact)
            if (Rod != null && _pose == Pose.CastPrep && !_bailMet)
                twist = Quaternion.identity;
            ShownBailOpen = Quaternion.Angle(Quaternion.identity, twist) > 15f;
            bail.SetPositionAndRotation(rotor.TransformPoint(g.BailAt), rotor.rotation * twist);
        }

        /// <summary>The drawing's points (docs/montaz_3_wedki_3_kolowrotki.jpg) where this body's gear stands now, in
        /// world space: the rod's GripPoint, RearGripPoint and ReelMount, the reel's own foot (ReelFoot: on ReelMount when
        /// mounted), the knob (KnobPivot), the crank's axis (HandlePivot) and the bail's (BailPivot); for the smoke's
        /// close-ups, labelled by tools/angler_factory/gear_points.py.</summary>
        public List<(string Name, Vector3 At)> GearPoints()
        {
            var list = new List<(string, Vector3)>();
            if (GearNow() is not { } g)
                return list;
            if (g.Grip is { } grip) list.Add(("GripPoint", g.Rod.TransformPoint(grip)));
            if (g.RearGrip is { } rear) list.Add(("RearGripPoint", g.Rod.TransformPoint(rear)));
            list.Add(("ReelMount", g.Rod.TransformPoint(g.Seat)));
            list.Add(("ReelFoot", g.Body.TransformPoint(g.Foot)));
            if (g.Knob != null) list.Add(("KnobPivot", g.Knob.position));
            if (g.Crank != null) list.Add(("HandlePivot", g.Crank.position));
            if (g.Bail != null) list.Add(("BailPivot", g.Bail.position));
            return list;
        }

        /// <summary>The body's skin and clothes drawn or not (the smoke's close-ups of the gear alone: the arm on the crank's
        /// side hid the points).</summary>
        public void ShowBody(bool show)
        {
            foreach (var r in _model.GetComponentsInChildren<SkinnedMeshRenderer>(true))
                r.forceRenderingOff = !show;
        }

        /// <summary>The rod model's frame of this body's gear (the close-ups' camera), null without the factory gear.</summary>
        public Transform? GearRod => GearNow()?.Rod;

        /// <summary>A camera that sees the player's bodies as the player does (the first-person body and the game's rod),
        /// for the smoke's close-ups of the gear in the hands.</summary>
        public static Camera? AlsoOwnCamera;

        /// <summary>The smoke's before/after: the game's rod drawn in every camera again, as before game round 56.</summary>
        public static bool GameRodEverywhere;

        /// <summary>The gear's errors in a log line (the smoke).</summary>
        public string MountReport()
        {
            if (GearNow() is not { } g)
                return "gear: not the factory gear";
            var e = GearError(g);
            return $"gear: foot {e.Mount:0.00} mm from the rod's ReelMount, turned {e.MountDeg:0.00} deg; crank {e.Crank:0.00} mm " +
                   $"{e.CrankDeg:0.00} deg off its axis; knob {e.Knob:0.00} mm off its circle; bail {e.Bail:0.00} mm {e.BailDeg:0.00} deg";
        }

        /// <summary>A point in mm for the logs.</summary>
        private static string Mm(Vector3 v) => $"{v.x * 1000f:0.0}/{v.y * 1000f:0.0}/{v.z * 1000f:0.0}";

        private static float[]? Pivot(FactoryReel.Frame f, string part) => part switch
        {
            "Body" => f.pivots?.Body, "Spool" => f.pivots?.Spool, "Rotor" => f.pivots?.Rotor,
            "Bail" => f.pivots?.Bail, "Crank" => f.pivots?.Crank, _ => null,
        };

        /// <summary>The factory reel has no materials: one per finish in the part's name (Body_gunmetal_L0 ...); the
        /// family reels' names carry their colour too (Body_anodized_080c16_L0: FactoryReel.FinishOf).</summary>
        private static Material? ReelMaterial(string node)
        {
            if (node.Split('_') is { Length: >= 4 } parts && parts[^2].Length == 6 && FactoryReel.FinishOf(node) is { } family)
                return family;
            string n = node.ToLowerInvariant();
            if (n.Contains("gunmetal")) return TackleLook.Proc(4, new Color(0.16f, 0.17f, 0.18f), 0.55f, 0.85f, 0.3f);
            if (n.Contains("rubber")) return TackleLook.Proc(7, new Color(0.04f, 0.04f, 0.04f), 0.25f, 0f, 0f);
            if (n.Contains("steel")) return TackleLook.Proc(3, new Color(0.72f, 0.72f, 0.74f), 0.75f, 1f, 0f);
            if (n.Contains("copper")) return TackleLook.Proc(4, new Color(0.62f, 0.36f, 0.2f), 0.6f, 0.9f, 0.3f);
            if (n.Contains("graphite")) return TackleLook.Proc(4, new Color(0.07f, 0.07f, 0.08f), 0.45f, 0.2f, 0.3f);
            if (n.Contains("satin")) return TackleLook.Proc(3, new Color(0.55f, 0.55f, 0.57f), 0.5f, 1f, 0f);
            return null;
        }

        /// <summary>LOD0/1/2 of the body (the importer's _LOD1/_LOD2 meshes) and of the factory reel (_L0/_L1/_L2);
        /// the rod's model stays on every level.</summary>
        /// <param name="fromLod1">An angler by the water: its finest hair (122-130k vertices a head, the skinning
        /// buffers were most of the seven anglers' +0.65 GB of VRAM, 0.22.3) left out and the first level's hair drawn
        /// from the start; the body, the clothes and the reel keep their finest level near the camera (the clothes' LOD1
        /// read as sharp facets and gaps in the vest at 0.4 m: the solver session's check of build v).</param>
        private void MakeLods(bool fromLod1 = false)
        {
            var levels = new[] { new List<Renderer>(), new List<Renderer>(), new List<Renderer>() };
            foreach (var r in GetComponentsInChildren<Renderer>(true))
            {
                string n = r.gameObject.name;
                if (n.EndsWith("_LOD1") || n.EndsWith("_L1"))
                    levels[1].Add(r);
                else if (n.EndsWith("_LOD2") || n.EndsWith("_L2"))
                    levels[2].Add(r);
                else if (n.EndsWith("_L0") || r is SkinnedMeshRenderer)
                    levels[0].Add(r);
                else
                {
                    levels[0].Add(r);
                    levels[1].Add(r);
                    levels[2].Add(r);
                }
            }
            if (fromLod1)
            {
                // the parts with a coarser copy go; the ones without (eyes, lashes, teeth) move down a level
                var coarse = new HashSet<string>();
                foreach (var r in levels[1])
                    if (r.gameObject.name.StartsWith("Hair"))
                        coarse.Add(BaseName(r.gameObject.name));
                foreach (var r in levels[0].ToArray())
                {
                    if (levels[1].Contains(r) || !coarse.Contains(BaseName(r.gameObject.name)))
                        continue;
                    r.enabled = false;
                    r.gameObject.SetActive(false);
                    levels[0].Remove(r);
                    LodDropped++;
                }
                foreach (var r in levels[1])
                    if (coarse.Contains(BaseName(r.gameObject.name)) && !levels[0].Contains(r))
                        levels[0].Add(r);
            }
            var group = gameObject.AddComponent<LODGroup>();
            group.SetLODs(new[]
            {
                new LOD(0.18f, levels[0].ToArray()),
                new LOD(0.06f, levels[1].ToArray()),
                new LOD(0.008f, levels[2].ToArray()),
            });
            group.RecalculateBounds();
        }

        private static string BaseName(string n)
        {
            foreach (var suffix in new[] { "_LOD1", "_LOD2", "_L0", "_L1", "_L2" })
                if (n.EndsWith(suffix))
                    return n.Substring(0, n.Length - suffix.Length);
            return n;
        }

        /// <summary>How many finest-level parts the anglers by the water left out (the smoke reports it).</summary>
        public static int LodDropped;

        // ------------------------------------------------------------------ the feet on the terrain
        /// <summary>The terrain's (or a deck's) height under a point; the player sets it (Player.FloorAt).</summary>
        public static System.Func<float, float, float>? GroundAt;

        // a leg as a two-bone chain (thigh, calf, foot), the ball of the foot, and points of the sole (the boots' vertices
        // within 2.5 cm of the sole's lowest in the standing pose, each in the frame of the bone that carries it most: the
        // foot or the ball), the same the smoke measures
        private Arm? _legL, _legR;
        private Transform? _ballL, _ballR;
        private (Transform Bone, Vector3 At)[] _soleL = System.Array.Empty<(Transform, Vector3)>(), _soleR = System.Array.Empty<(Transform, Vector3)>();
        private bool _solesKnown;
        private float _pelvisDrop;

        /// <summary>The most the pelvis goes down to put a floating foot on the ground (m).</summary>
        private const float PelvisDropMost = 0.14f;

        private void MeasureSoles()
        {
            var thighL = ModelLibrary.Find(_model, "thigh_l"); var calfL = ModelLibrary.Find(_model, "calf_l"); var footL = ModelLibrary.Find(_model, "foot_l");
            var thighR = ModelLibrary.Find(_model, "thigh_r"); var calfR = ModelLibrary.Find(_model, "calf_r"); var footR = ModelLibrary.Find(_model, "foot_r");
            _ballL = ModelLibrary.Find(_model, "ball_l");
            _ballR = ModelLibrary.Find(_model, "ball_r");
            if (thighL == null || calfL == null || footL == null || thighR == null || calfR == null || footR == null || _ballL == null || _ballR == null
                || !_clips.TryGetValue("hold_idle", out var hold))
                return;
            _legL = new Arm { Upper = thighL, Lower = calfL, Hand = footL };
            _legR = new Arm { Upper = thighR, Lower = calfR, Hand = footR };
            hold.State.clip.SampleAnimation(_host.gameObject, 0f);
            if (FirstPerson)
            {
                // Use the rest stance, never the moving feet of the walk clip.
                var across = Vector3.ProjectOnPlane(footR.position - footL.position, Vector3.up);
                _stanceCentre = _model.InverseTransformPoint((footL.position + footR.position) * .5f);
                _stanceTurn = Quaternion.AngleAxis(Vector3.SignedAngle(across, transform.right, Vector3.up), Vector3.up);
                _stanceKnown = across.sqrMagnitude > .01f;
            }
            var pts = new List<(Vector3 W, Transform Bone, bool Left)>();
            var verts = new List<Vector3>();
            var weights = new List<BoneWeight>();
            foreach (var r in _model.GetComponentsInChildren<SkinnedMeshRenderer>(true))
            {
                if (!r.gameObject.name.StartsWith("Boots") || r.gameObject.name.Contains("_LOD") || r.sharedMesh == null)
                    continue;
                SkinnedWorld(r, verts);
                r.sharedMesh.GetBoneWeights(weights);
                var bones = r.bones;
                for (int v = 0; v < verts.Count && v < weights.Count; v++)
                {
                    var w = verts[v];
                    bool left = (w - footL.position).sqrMagnitude + (w - _ballL.position).sqrMagnitude < (w - footR.position).sqrMagnitude + (w - _ballR.position).sqrMagnitude;
                    // the bone that carries it most, if it is the foot or the ball
                    var bw = weights[v];
                    var b = bw.boneIndex0 < bones.Length ? bones[bw.boneIndex0] : null;
                    if (b != null && b != footL && b != footR && b != _ballL && b != _ballR)
                        b = (w - (left ? footL : footR).position).sqrMagnitude < (w - (left ? _ballL : _ballR).position).sqrMagnitude ? (left ? footL : footR) : (left ? _ballL : _ballR);
                    if (b != null)
                        pts.Add((w, b, left));
                }
            }
            if (pts.Count == 0)
                return;
            _soleL = Sole(pts, true);
            _soleR = Sole(pts, false);
            _solesKnown = _soleL.Length > 0 && _soleR.Length > 0;
        }

        private static (Transform Bone, Vector3 At)[] Sole(List<(Vector3 W, Transform Bone, bool Left)> pts, bool left)
        {
            float lowest = float.MaxValue;
            foreach (var p in pts)
                if (p.Left == left)
                    lowest = Mathf.Min(lowest, p.W.y);
            var near = new List<(Transform, Vector3)>();
            foreach (var p in pts)
                if (p.Left == left && p.W.y < lowest + 0.015f)
                    near.Add((p.Bone, p.Bone.InverseTransformPoint(p.W)));
            // at most 160, spread through the list (32 missed the heel's edge by 15 mm: legs smoke r4)
            int step = Mathf.Max(1, near.Count / 160);
            var sole = new List<(Transform, Vector3)>();
            for (int i = 0; i < near.Count; i += step)
                sole.Add(near[i]);
            return sole.ToArray();
        }

        /// <summary>The sole's lowest point less the ground under it (m; below 0 in the ground): the ground read at the
        /// sole's two ends and beside its middle and taken as the plane through them.</summary>
        private static float SoleClear((Transform Bone, Vector3 At)[] sole, Transform body, System.Func<float, float, float> ground)
        {
            Vector3 a = default, b = default;
            float best = float.MaxValue;
            float minF = float.MaxValue, maxF = float.MinValue;
            var fwd = body.forward;
            foreach (var (bone, at) in sole)
            {
                var w = bone.TransformPoint(at);
                float f = Vector3.Dot(w, fwd);
                if (f < minF) { minF = f; a = w; }
                if (f > maxF) { maxF = f; b = w; }
            }
            var c = (a + b) * 0.5f + body.right * 0.1f;
            a.y = ground(a.x, a.z);
            b.y = ground(b.x, b.z);
            c.y = ground(c.x, c.z);
            if (float.IsNaN(a.y) || float.IsNaN(b.y) || float.IsNaN(c.y))
                return float.NaN;
            var n = Vector3.Cross(b - a, c - a);
            if (n.y < 0f)
                n = -n;
            if (n.y < 1e-4f)
                return float.NaN;
            foreach (var (bone, at) in sole)
            {
                var w = bone.TransformPoint(at);
                // the plane's height under w
                float g = a.y - (n.x * (w.x - a.x) + n.z * (w.z - a.z)) / n.y;
                best = Mathf.Min(best, w.y - g);
            }
            return best;
        }

        /// <summary>
        /// The feet on the terrain (Dostęp on the review of 0.22.3: the soles 13 cm into the ground walking, 23 cm running,
        /// one foot 8 cm over it standing on the bank's slope): standing still both feet belong on the ground, walking the
        /// lower one (and the other within 3 cm of it); the pelvis goes down as far as the highest of those floats (at
        /// most PelvisDropMost), then each foot in the ground is lifted onto it by the knee (two-bone IK, the knee kept on
        /// its side, the foot's turn kept), a standing foot above it put down onto it.
        /// </summary>
        private void FeetOnGround(float dt)
        {
            if (!_solesKnown || GroundAt is not { } ground || _pelvis == null || _legL == null || _legR == null || _ballL == null || _ballR == null)
                return;
            float dl = SoleClear(_soleL, transform, ground);
            float dr = SoleClear(_soleR, transform, ground);
            if (float.IsNaN(dl) || float.IsNaN(dr) || Mathf.Abs(dl) > 1.5f || Mathf.Abs(dr) > 1.5f)
                return;
            float lo = Mathf.Min(dl, dr);
            bool still = _gaitWeight < 0.5f;
            bool stL = still || dl <= lo + 0.03f, stR = still || dr <= lo + 0.03f;
            // the first-person body holds the game's rod where the view frames it: a lower pelvis would pull its shoulders
            // away from the rod (the crank's elbow swung 10 deg a turn, view3 r5), so it only lifts a foot out of the ground
            float want = FirstPerson ? 0f : Mathf.Clamp(Mathf.Max(stL ? dl : 0f, stR ? dr : 0f), 0f, PelvisDropMost);
            if (FirstPerson)
                stL = stR = false;
            // eased only when the pelvis would rise (a sudden drop is a foot put down; a sudden rise would float)
            _pelvisDrop = want < _pelvisDrop ? Mathf.MoveTowards(_pelvisDrop, want, dt * 1.5f) : want;
            if (_pelvisDrop > 0f)
                _pelvis.position -= Vector3.up * _pelvisDrop;
            Plant(_legL, _ballL, dl - _pelvisDrop, stL);
            Plant(_legR, _ballR, dr - _pelvisDrop, stR);
        }

        private static void Plant(Arm leg, Transform ball, float clear, bool standing)
        {
            float lift = standing ? -clear : Mathf.Max(0f, -clear);
            if (Mathf.Abs(lift) < 0.0005f)
                return;
            var foot = leg.Hand;
            var turn = foot.rotation;
            var knee = leg.Lower.position;
            // the knee's side: ahead of the leg's line, where it bends now
            var pole = knee + (knee - Vector3.Lerp(leg.Upper.position, foot.position, 0.5f)).normalized * 0.3f;
            var ballTurn = ball.rotation;
            Reach(leg, foot.position + Vector3.up * lift, turn, pole);
            ball.rotation = ballTurn;
        }

        /// <summary>The soles' lowest points less the ground under them (mm; left, right) for the smoke: the boots' own skinned
        /// vertices, each to the nearer foot.</summary>
        public (float Left, float Right) SoleGaps()
        {
            if (GroundAt is not { } ground || _legL == null || _legR == null || _ballL == null || _ballR == null)
                return (float.NaN, float.NaN);
            float l = float.MaxValue, r = float.MaxValue;
            foreach (var rr in _model.GetComponentsInChildren<SkinnedMeshRenderer>(false))
            {
                // the first-person body's renderers are off (it is drawn by the camera's own pass): as NearCamera
                if (!rr.gameObject.name.StartsWith("Boots") || rr.gameObject.name.Contains("_LOD") || _lodOff.Contains(rr) || !FirstPerson && !rr.enabled)
                    continue;
                SkinnedWorld(rr, _nearVerts);
                foreach (var w in _nearVerts)
                {
                    bool left = (w - _legL.Hand.position).sqrMagnitude + (w - _ballL.position).sqrMagnitude
                        < (w - _legR.Hand.position).sqrMagnitude + (w - _ballR.position).sqrMagnitude;
                    float gap = w.y - ground(w.x, w.z);
                    if (left) l = Mathf.Min(l, gap);
                    else r = Mathf.Min(r, gap);
                }
            }
            return (l == float.MaxValue ? float.NaN : l * 1000f, r == float.MaxValue ? float.NaN : r * 1000f);
        }

        private readonly List<Vector3> _bootPts = new(), _occVerts = new();
        private static readonly Dictionary<Mesh, int[]> Triangles = new();

        /// <summary>
        /// How much of the boots the camera sees (the smoke, Dostęp on the review of 0.22.3: looking down, the feet seen):
        /// every 5th skinned vertex of the boots that lies in the frame and in front of the camera, and how many of those
        /// no other drawn part of the body (the skin, the shirt, the vest, the trousers) hides on the way to the camera.
        /// </summary>
        public (int Seen, int InFrame) BootsVisible(Camera cam) => BootsVisible(cam, 0);

        /// <summary>As <see cref="BootsVisible(Camera)"/> for one boot: <paramref name="side"/> -1 left, 1 right, 0 both.</summary>
        public (int Seen, int InFrame) BootsVisible(Camera cam, int side)
        {
            _bootPts.Clear();
            var occluders = new List<(SkinnedMeshRenderer R, Bounds B)>();
            foreach (var r in _model.GetComponentsInChildren<SkinnedMeshRenderer>(false))
            {
                if (!FirstPerson && !r.enabled || r.sharedMesh == null || r.gameObject.name.Contains("_LOD") || _lodOff.Contains(r)
                    || FirstPerson && HideHead && _headParts.Contains(r))
                    continue;
                if (r.gameObject.name.StartsWith("Boots"))
                {
                    SkinnedWorld(r, _occVerts);
                    for (int i = 0; i < _occVerts.Count; i += 5)
                    {
                        if (side != 0 && _legL != null && _legR != null)
                        {
                            var q = _occVerts[i];
                            bool left = (q - _legL.Hand.position).sqrMagnitude < (q - _legR.Hand.position).sqrMagnitude;
                            if (left != (side < 0))
                                continue;
                        }
                        var vp = cam.WorldToViewportPoint(_occVerts[i]);
                        if (vp.z > cam.nearClipPlane && vp.x >= 0f && vp.x <= 1f && vp.y >= 0f && vp.y <= 1f)
                            _bootPts.Add(_occVerts[i]);
                    }
                }
                else
                    occluders.Add((r, r.bounds));
            }
            int inFrame = _bootPts.Count, seen = 0;
            if (inFrame == 0)
                return (0, 0);
            // at most 120 points tested, spread over the boots
            int step = Mathf.Max(1, inFrame / 120);
            var eye = cam.transform.position;
            var hidden = new bool[inFrame];
            foreach (var (r, b) in occluders)
            {
                SkinnedWorld(r, _occVerts);
                if (!Triangles.TryGetValue(r.sharedMesh, out var tris))
                    Triangles[r.sharedMesh] = tris = r.sharedMesh.triangles;
                for (int i = 0; i < inFrame; i += step)
                {
                    if (hidden[i])
                        continue;
                    var dir = _bootPts[i] - eye;
                    float len = dir.magnitude;
                    dir /= len;
                    if (!b.IntersectRay(new Ray(eye, dir), out float enter) || enter > len)
                        continue;
                    for (int t = 0; t + 2 < tris.Length; t += 3)
                        if (RayHits(eye, dir, _occVerts[tris[t]], _occVerts[tris[t + 1]], _occVerts[tris[t + 2]], len - 0.004f))
                        {
                            hidden[i] = true;
                            break;
                        }
                }
            }
            for (int i = 0; i < inFrame; i += step)
                if (!hidden[i])
                    seen++;
            return (seen, (inFrame + step - 1) / step);
        }

        /// <summary>Whether a point (mesh space) lies inside the mesh's closed surface: an odd count of crossings along at
        /// least two of three rays.</summary>
        private static bool InsideMesh(Mesh mesh, Vector3 p)
        {
            if (!Triangles.TryGetValue(mesh, out var tris))
                Triangles[mesh] = tris = mesh.triangles;
            if (!MeshVerts.TryGetValue(mesh, out var verts))
                MeshVerts[mesh] = verts = mesh.vertices;
            int odd = 0;
            foreach (var d in InsideRays)
            {
                int n = 0;
                for (int t = 0; t + 2 < tris.Length; t += 3)
                    if (RayHits(p, d, verts[tris[t]], verts[tris[t + 1]], verts[tris[t + 2]], float.MaxValue))
                        n++;
                if ((n & 1) == 1)
                    odd++;
            }
            return odd >= 2;
        }

        private static readonly Dictionary<Mesh, Vector3[]> MeshVerts = new();
        private static readonly Vector3[] InsideRays = { new Vector3(0.577f, 0.577f, 0.577f), new Vector3(-0.802f, 0.267f, 0.534f), new Vector3(0.123f, -0.985f, 0.123f) };

        private static bool RayHits(Vector3 o, Vector3 d, Vector3 a, Vector3 b, Vector3 c, float most)
        {
            var e1 = b - a;
            var e2 = c - a;
            var p = Vector3.Cross(d, e2);
            float det = Vector3.Dot(e1, p);
            if (det > -1e-9f && det < 1e-9f)
                return false;
            float inv = 1f / det;
            var tv = o - a;
            float u = Vector3.Dot(tv, p) * inv;
            if (u < 0f || u > 1f)
                return false;
            var q = Vector3.Cross(tv, e1);
            float v = Vector3.Dot(d, q) * inv;
            if (v < 0f || u + v > 1f)
                return false;
            float t = Vector3.Dot(e2, q) * inv;
            return t > 0.002f && t < most;
        }

        /// <summary>Feet on the ground: the boots' lowest point in the standing pose at the ground (BakeMesh).</summary>
        private void Ground()
        {
            if (!_clips.TryGetValue("hold_idle", out var hold))
                return;
            hold.State.clip.SampleAnimation(_host.gameObject, 0f);
            float lowest = float.MaxValue;
            var baked = new Mesh();
            foreach (var r in _model.GetComponentsInChildren<SkinnedMeshRenderer>(true))
            {
                if (!r.gameObject.name.StartsWith("Boots") || r.gameObject.name.Contains("_LOD"))
                    continue;
                r.BakeMesh(baked, true);
                var verts = baked.vertices;
                foreach (var v in verts)
                    lowest = Mathf.Min(lowest, transform.InverseTransformPoint(r.transform.TransformPoint(v)).y);
            }
            if (lowest < float.MaxValue)
                Proportions(baked, lowest);
            Destroy(baked);
            if (lowest < float.MaxValue)
            {
                _model.localPosition -= new Vector3(0f, lowest, 0f);
                Debug.Log($"ANGLER feet: the soles {lowest * 1000f:0} mm from the ground in the standing pose, moved onto it");
            }
        }

        /// <summary>
        /// The figure's measures in world mm (the rod's handle is judged against the hand): the height in the standing
        /// pose from the soles to the top of the head (the body's skin, no hat); in the bind pose (the fingers straight)
        /// the right hand's length from the wrist joint to the tip of the middle finger, the palm's width at the knuckles
        /// (no thumb) and the middle finger's thickness at its middle phalanx.
        /// </summary>
        private void Proportions(Mesh baked, float soles)
        {
            SkinnedMeshRenderer? body = null;
            foreach (var r in _model.GetComponentsInChildren<SkinnedMeshRenderer>(true))
                if (r.gameObject.name == "Hands" || r.gameObject.name == "Body" && body == null)
                    body = r;   // Hands: the V0.3 hands grafted onto the Meshy body carry the hands' vertices
            var hand = ModelLibrary.Find(_model, "hand_r");
            var middle1 = ModelLibrary.Find(_model, "middle_01_r");
            var middle2 = ModelLibrary.Find(_model, "middle_02_r");
            var middle3 = ModelLibrary.Find(_model, "middle_03_r");
            var index1 = ModelLibrary.Find(_model, "index_01_r");
            var pinky1 = ModelLibrary.Find(_model, "pinky_01_r");
            if (body == null || body.sharedMesh == null || !body.sharedMesh.isReadable || hand == null || middle1 == null
                || middle2 == null || middle3 == null || index1 == null || pinky1 == null)
                return;
            body.BakeMesh(baked, true);
            float top = float.MinValue;
            foreach (var v in baked.vertices)
                top = Mathf.Max(top, transform.InverseTransformPoint(body.transform.TransformPoint(v)).y);
            var verts = body.sharedMesh.vertices;
            var weights = body.sharedMesh.boneWeights;
            var binds = body.sharedMesh.bindposes;
            var bones = body.bones;
            int Bone(Transform t) => System.Array.IndexOf(bones, t);
            int iHand = Bone(hand), iMid2 = Bone(middle2);
            if (iHand < 0 || iMid2 < 0 || Bone(middle1) < 0 || Bone(index1) < 0 || Bone(pinky1) < 0)
                return;
            // a bone's joint in the bind pose, where the mesh's vertices are
            Vector3 Rest(Transform t) => body.transform.TransformPoint(binds[Bone(t)].inverse.GetColumn(3));
            var fingers = new HashSet<int>();
            for (int b = 0; b < bones.Length; b++)
                if (bones[b] != null && bones[b].name.EndsWith("_r") && !bones[b].name.StartsWith("thumb")
                    && (bones[b].name.StartsWith("index") || bones[b].name.StartsWith("middle")
                        || bones[b].name.StartsWith("ring") || bones[b].name.StartsWith("pinky")))
                    fingers.Add(b);
            var wrist = Rest(hand);
            var a = (Rest(middle1) - wrist).normalized;
            var across = Vector3.ProjectOnPlane(Rest(index1) - Rest(pinky1), a).normalized;
            float knuckles = Vector3.Dot(Rest(middle1) - wrist, a);
            float length = 0f, wMin = float.MaxValue, wMax = float.MinValue;
            float fMin = float.MaxValue, fMax = float.MinValue, dMin = float.MaxValue, dMax = float.MinValue;
            // the middle phalanx's cross-section square to its own bone (the phalanx is bent ~27 deg in the bind pose: a box
            // in the hand's frame counted the bend as depth), a 6 mm slice at its middle
            var m2 = Rest(middle2);
            var bone = Rest(middle3) - m2;
            float phalanx = bone.magnitude;
            bone /= Mathf.Max(phalanx, 1e-6f);
            var acrossBone = Vector3.ProjectOnPlane(across, bone).normalized;
            var depthBone = Vector3.Cross(bone, acrossBone);
            for (int v = 0; v < verts.Length; v++)
            {
                var p = body.transform.TransformPoint(verts[v]);
                var w = weights[v];
                int main = w.weight0 >= 0.5f ? w.boneIndex0 : -1;
                if (main < 0 || (main != iHand && !fingers.Contains(main)))
                    continue;
                float along = Vector3.Dot(p - wrist, a);
                length = Mathf.Max(length, along);
                if (Mathf.Abs(along - knuckles) < 0.01f)
                {
                    float side = Vector3.Dot(p - wrist, across);
                    wMin = Mathf.Min(wMin, side);
                    wMax = Mathf.Max(wMax, side);
                }
                if (main == iMid2 && Mathf.Abs(Vector3.Dot(p - m2, bone) - phalanx * 0.5f) < 0.003f)
                {
                    fMin = Mathf.Min(fMin, Vector3.Dot(p - m2, acrossBone));
                    fMax = Mathf.Max(fMax, Vector3.Dot(p - m2, acrossBone));
                    dMin = Mathf.Min(dMin, Vector3.Dot(p - m2, depthBone));
                    dMax = Mathf.Max(dMax, Vector3.Dot(p - m2, depthBone));
                }
            }
            HandLength = length;
            PalmWidth = wMax > wMin ? wMax - wMin : 0f;
            Debug.Log($"ANGLER proportions: height {(top - soles) * 1000f:0} mm (soles to the top of the head, no hat), right hand " +
                $"{length * 1000f:0} mm (wrist joint to the middle finger's tip), palm {PalmWidth * 1000f:0} mm wide at the knuckles, " +
                $"middle finger {(fMax - fMin) * 1000f:0} x {(dMax - dMin) * 1000f:0} mm (width x depth square to the middle phalanx, at its middle), " +
                $"scale {transform.lossyScale.x:0.000}/{_model.lossyScale.x:0.000}");
        }

        /// <summary>A model's size (mm) in a frame's axes: the bounds of its meshes (the first level of detail only).</summary>
        internal static Vector3 SizeIn(Transform root, Transform frame)
        {
            var b = new Bounds();
            bool any = false;
            foreach (var mf in root.GetComponentsInChildren<MeshFilter>(true))
            {
                string n = mf.gameObject.name;
                if (mf.sharedMesh == null || n.EndsWith("_L1") || n.EndsWith("_L2") || !mf.gameObject.activeInHierarchy)
                    continue;
                var m = frame.worldToLocalMatrix * mf.transform.localToWorldMatrix;
                var mb = mf.sharedMesh.bounds;
                for (int c = 0; c < 8; c++)
                {
                    var p = m.MultiplyPoint3x4(mb.center + Vector3.Scale(mb.extents, new Vector3((c & 1) != 0 ? 1 : -1, (c & 2) != 0 ? 1 : -1, (c & 4) != 0 ? 1 : -1)));
                    if (!any) { b = new Bounds(p, Vector3.zero); any = true; }
                    else b.Encapsulate(p);
                }
            }
            return Vector3.Scale(b.size, frame.lossyScale) * 1000f;
        }

        /// <summary>The NPC's gear and its scale against the hand (the smoke's proportion check).</summary>
        public string GearReport()
        {
            static string S(Transform? t) => t != null ? $"{t.lossyScale.x:0.000}/{t.lossyScale.y:0.000}/{t.lossyScale.z:0.000}" : "none";
            var seg = _clipRod != null ? ModelLibrary.Find(_clipRod, "Model0") : null;
            var reel = _clipReel != null ? SizeIn(_clipReel, _clipReel) : Vector3.zero;
            return $"npc rod {MyRod} scale {S(_npcRod)} (section 0 {S(seg)}), reel {MyReel} scale {S(_clipReel)}, " +
                $"reel {reel.x:0} x {reel.y:0} x {reel.z:0} mm (across x along x down), host {S(_host)}; " +
                $"hand {HandLength * 1000f:0} mm, palm {PalmWidth * 1000f:0} mm";
        }

        /// <summary>The right hand's length and the palm's width at the knuckles (m, Proportions).</summary>
        public float HandLength { get; private set; }
        public float PalmWidth { get; private set; }

        // ------------------------------------------------------------------ the state machine

        private void Go(Pose pose, float fade = 0.25f)
        {
            if (pose == _pose && fade > 0f)
                return;
            System.Array.Copy(_cur, _prev, 3);
            System.Array.Copy(_curT, _prevT, 3);
            System.Array.Copy(_curW, _prevW, 3);
            _prevN = _curN;
            // between holding the fight and reeling the crossfade takes CrankFade: in 0.25 s the elbow went 23 deg at up
            // to 130 deg/s (Dostęp's rule for these crossfades: at most 120 deg/s, view3 r26)
            if (fade > 0f && (_pose, pose) is (Pose.FightHold, Pose.Reel) or (Pose.Reel, Pose.FightHold))
                fade = Mathf.Max(fade, CrankFade);
            PreviousPose = _pose;
            _fadeTime = fade;
            _fade = fade > 0f ? 1f : 0f;
            _pose = pose;
            _t = 0f;
            if (pose == Pose.CastPrep)
                _prepClip = 0f;
                _bailMet = false;
            if (pose == Pose.Cast)
            {
                _castStage = CastStage.Charge;
                _castU = 0f;
                _castSpeed = 1f;
            }
        }

        private ClipInfo? Clip(string name) => _clips.TryGetValue(name, out var c) ? c : null;

        private void Set(int i, ClipInfo? c, float t, float w)
        {
            _cur[i] = c;
            _curT[i] = c == null ? 0f : c.Loop ? Mathf.Repeat(t, c.Length) : Mathf.Clamp(t, 0f, c.Length);
            _curW[i] = c == null ? 0f : w;
        }

        private bool OneShotDone(string clip, float pad = 0f) => Clip(clip) is not { } c || _t >= c.Length - pad;

        /// <summary>The poses from the rod in the player's hands.</summary>
        private void Follow(Fishing rod, float dt)
        {
            var s = rod.State;
            bool entered = s != _lastState;
            // (0.22.12) the near dissolve only while the arm swings past the eyes: in the hold it speckled the cuff
            Player.NearCutNow = s is RodState.Charging or RodState.Flying;
            _power = Mathf.Clamp01(Mathf.Max(rod.CastPower, 0.35f));
            switch (s)
            {
                case RodState.Charging:
                    // the button held: the preparation (the line picked off the roller, the bail flipped open, the left
                    // hand to the butt) quicker than the clip, then the rod goes back over the shoulder and waits there;
                    // let go, the stroke (version 0.22 went straight to the back pose and stood: the user's play test saw
                    // the angler standing still while the cast charged)
                    // since 0.22.6 the body stands in the hold while the power is chosen; the preparation starts at the
                    // release and the cast plays whole (the user's play test of 0.22.5: odd moves broke it off)
                    if (rod.Aiming)
                    {
                        // (0.22.13, the user: the charge goes with the power bar) the rod goes back as the bar fills
                        if (Fishing.CoreAnimations)
                        {
                            if (_pose != Pose.Cast)
                                Go(Pose.Cast, 0.12f);
                        }
                        else if (_pose != Pose.Hold)
                            Go(Pose.Hold, 0.2f);
                    }
                    else if (rod.Swinging)
                    {
                        if (_pose != Pose.Cast)
                            Go(Pose.Cast, 0.12f);
                        if (_castStage == CastStage.Charge)
                            Swing();
                    }
                    else if (Fishing.CoreAnimations && _pose != Pose.Cast)
                        Go(Pose.Cast, 0.08f);
                    else if (entered || _pose is not (Pose.Cast or Pose.CastPrep))
                        Go(Pose.CastPrep, 0.15f);
                    else if (_pose == Pose.CastPrep && Clip("cast_prep") is { } prep && _prepClip >= prep.Length - 0.05f)
                        Go(Pose.Cast, 0.15f);
                    break;
                case RodState.Flying:
                    // a release too quick to be seen charging still shows the stroke; the follow-through ends in the hold
                    if (entered && _pose != Pose.Cast)
                        Go(Pose.Cast, 0.1f);
                    if (_pose == Pose.Cast && _castStage == CastStage.Charge)
                        Swing();
                    // first person: the rod's stroke is the arm's (Fishing.ArmLift brings it back to rest in the view
                    // within a tenth of a second), so once the line is out the body eases into the hold instead of
                    // leaning through the clip's stroke and follow-through (that leaning moved the shoulder under a
                    // still hand and bent the wrist to 64-84 % of its range: smoke ae/af/ag)
                    else if (FirstPerson && _pose == Pose.Cast && _castStage != CastStage.Charge)
                        Go(Pose.Hold, 0.2f);
                    break;
                case RodState.Waiting or RodState.Nibble or RodState.Bite:
                    // (meshy cast v07) the rig landed during the follow-through: it finishes, then the bail closes
                    // (EvaluateCast); cutting into it cross-faded the rod 10 cm / 22 deg in 0.2 s
                    if (_pose == Pose.Cast && _castStage == CastStage.Follow && !rod.Reeling)
                    {
                    }
                    else if (_lastState == RodState.Flying && entered && !rod.Reeling)
                        Go(Fishing.CoreAnimations ? Pose.Hold : Pose.BailCloseCrank, 0.2f);
                    else if (rod.Reeling)
                        Go(Pose.Reel, 0.2f);
                    else if (!IsOneShot(_pose) || OneShotDone(ClipOf(_pose), 0.15f))
                        Go(Pose.Hold, 0.35f);
                    break;
                case RodState.Fight:
                    if (entered && _lastState is RodState.Waiting or RodState.Nibble or RodState.Bite)
                        Go(Pose.Strike, 0.08f);
                    else if (_pose == Pose.Strike && !OneShotDone("strike", 0.1f))
                    {
                    }
                    else if (rod.Lifting)
                        Go(Pose.FightPump, 0.2f);
                    else if (rod.Reeling)
                        Go(Pose.Reel, 0.2f);
                    else
                        Go(Pose.FightHold, 0.3f);
                    break;
                case RodState.Landed:
                    Go(Pose.Land, 0.3f);
                    break;
                default:
                    if (_pose == Pose.Cast || !IsOneShot(_pose) || OneShotDone(ClipOf(_pose), 0.15f))
                        Go(Pose.Hold, 0.35f);
                    break;
            }
            // the drag knob turned with the wheel while the hands are free
            if (!Fishing.CoreAnimations && _lastDrag >= 0f && Mathf.Abs(rod.DragSetting - _lastDrag) > 0.001f && !rod.Reeling
                && s is RodState.Idle or RodState.Waiting or RodState.Nibble or RodState.Bite && !IsOneShot(_pose))
                Go(rod.DragSetting > _lastDrag ? Pose.DragTighten : Pose.DragLoosen, 0.2f);
            _lastDrag = rod.DragSetting;
            _lastState = s;
        }

        /// <summary>(0.22.13) first person: the full power bar takes the clip's way back only this far (further, Meshy's
        /// left forearm crossed the eyes and filled a third of the view while the full charge was held).</summary>
        public static readonly float FpChargeReach = float.TryParse(System.Environment.GetEnvironmentVariable("FISHSIM_FP_CHARGE"),
            System.Globalization.NumberStyles.Float, System.Globalization.CultureInfo.InvariantCulture, out var reach) ? reach : 0.5f;

        private static bool IsOneShot(Pose p) => p is Pose.BailCloseCrank or Pose.Strike or Pose.Land or Pose.DragTighten or Pose.DragLoosen or Pose.CastPrep;

        private static string ClipOf(Pose p) => p switch
        {
            Pose.BailCloseCrank => "bail_close_crank",
            Pose.Strike => "strike",
            Pose.Land => "land_hand",
            Pose.DragTighten => "drag_tighten",
            Pose.DragLoosen => "drag_loosen",
            Pose.CastPrep => "cast_prep",
            Pose.FightHold => "fight_hold",
            Pose.FightPump => "fight_pump",
            Pose.Reel => "reel_loop",
            _ => "hold_idle",
        };

        /// <summary>The release: the forward stroke runs to the release in the game's swing (Fishing.SwingSeconds).</summary>
        private void Swing()
        {
            var c = Clip("cast_overhead_p70");
            float stroke = c != null && c.Release > c.Back && c.Back > 0f ? c.Release - c.Back : 0.54f;
            // let go before the rod was all the way back: the stroke goes on from where it is (through the rest of the way
            // back, a little quicker), not from a jump to the back pose
            float start = 0f;
            if (_castStage == CastStage.Charge && c != null)
            {
                float back = c.Back > 0f ? c.Back : 0.67f;
                start = back * Mathf.SmoothStep(0f, 1f, _castU) - back;
            }
            _castStage = CastStage.Swing;
            _castSpeed = Mathf.Clamp((stroke - start) / Fishing.SwingSeconds, 1f, 4f);
            _castU = start;
        }

        /// <summary>
        /// The rest clips played as one still frame (the user on 0.22.1: "the trembling of the hands is not needed at
        /// all, the animations should be clean, most of them static"; the factory's hold_idle swayed the rod 6.7 deg and
        /// the forearm 16 deg in 5 s with the base's breathing).
        /// </summary>
        private static readonly string[] RestClips = { "hold_idle", "fight_hold" };

        private const string StillSuffix = "_still";

        /// <summary>A hand held fixed on the gear at rest (in the rod's frame from an anchor: the handle or the knob).</summary>
        private struct RestLock
        {
            public Vector3 Offset;
            public Quaternion Turn;
            public bool Held;
            public float Blend;
        }

        private RestLock _restLeft;

        /// <summary>The rest lock's state for the smoke's steadiness check.</summary>
        public string RestInfo => $"pose {_pose} fade {_fade:0.00} crank turning {Rod?.CrankTurning} angle {Rod?.CrankAngle:0.000} restFor {_restFor:0.00} left lock {_restLeft.Blend:0.00} held {_restLeft.Held} key {_keyOn} pinch {_pinchOn:0.00} swivel {_leftSwivel:0.00} clavicle {ClavicleShift.magnitude * 1000f:0.0} mm path {(_pathFrame == Time.frameCount ? _pathBits : -_pathBits)} on {_onKnobEff:0.00} d {_leftD * 1000f:0} off {_diagOff} turn {_diagTurn}";
        // which way the left hand went this frame (smoke dumps; no allocation): 1 the first person's solve, 2 the hold
        // kept on the knob, 4 PinchKnob, 8 KeyPinch, 16 KeyPinch done, 32 KeyPinch off (onKnob), 64 KeyPinch no finger
        // line, 128 the old pinch, 256 no knob spin, 512 the kept rest, 1024 no axis; negative: last set in an earlier frame
        private int _pathBits, _pathFrame = -1;
        private void Mark(int bit)
        {
            if (_pathFrame != Time.frameCount)
            {
                _pathBits = 0;
                _pathFrame = Time.frameCount;
            }
            _pathBits |= bit;
        }
        private float _leftD;
        private Vector3 _diagOff, _diagTurn;

        // the right hand's one grip on the game's rod (first person): taken once the angler has stood at rest 0.4 s,
        // in the rod's frame, with the fingers' turns; taken again when the rod's model changes
        private bool _gripTaken;
        private Transform? _gripModel;
        private Vector3 _gripWrist, _gripPole, _gripMiss;
        private Quaternion _gripTurn;
        private readonly List<Quaternion> _gripFingers = new();
        private float _restFor;

        private void KeepFingers(Arm arm) => KeepFingers(arm, _gripFingers);

        private void RestoreFingers(Arm arm) => RestoreFingers(arm, _gripFingers);

        private static void KeepFingers(Arm arm, List<Quaternion> into)
        {
            into.Clear();
            foreach (var f in arm.Fingers)
                for (int j = 0; j < 3; j++)
                    into.Add(f.Bones[j].localRotation);
            if (arm.ThumbFinger is { } t)
                for (int j = 0; j < 3; j++)
                    into.Add(t.Bones[j].localRotation);
        }

        private static void RestoreFingers(Arm arm, List<Quaternion> from)
        {
            int k = 0;
            foreach (var f in arm.Fingers)
                for (int j = 0; j < 3 && k < from.Count; j++)
                    f.Bones[j].localRotation = from[k++];
            if (arm.ThumbFinger is { } t)
                for (int j = 0; j < 3 && k < from.Count; j++)
                    t.Bones[j].localRotation = from[k++];
        }

        // the left hand's pinch on the knob kept whole at rest (first person), like the right hand's one grip: the wrist,
        // the elbow and the clavicle in the rod's frame and the fingers' turns, taken once the lock has settled (solved
        // again each frame the clavicle's slow mean moved the shoulder and the pinch followed it: 2.3 mm of tremble in
        // the fingertips through a 3 s rest, smoke view3 on 0.22.3)
        private bool _leftKept;
        private Vector3 _leftKeptWrist, _leftKeptElbow;
        private Quaternion _leftKeptTurn, _leftKeptClavicle;
        private float _leftKeptCrank;
        private readonly List<Quaternion> _leftKeptFingers = new();

        /// <summary>
        /// The right hand on its rod: the hand's place (mm) and turn (deg) in the rod's frame now against the grip taken
        /// (first person: the one grip; the world's body: the hold's), for the smoke; (-1, -1) before a grip is taken.
        /// </summary>
        public (float Mm, float Deg) GripDrift()
        {
            if (_right == null || Rod == null)
                return (-1f, -1f);
            if (FirstPerson)
            {
                if (!_gripTaken || Rod.Frame is not { } g)
                    return (-1f, -1f);
                var inv = Quaternion.Inverse(g.rotation);
                return (Vector3.Distance(inv * (_right.Hand.position - g.position), _gripWrist) * 1000f,
                    Quaternion.Angle(inv * _right.Hand.rotation, _gripTurn));
            }
            if (!_rodHeld)
                return (-1f, -1f);
            var now = _right.Hand.worldToLocalMatrix * _clipRod.localToWorldMatrix;
            var dp = (Vector3)(now.GetColumn(3) - _rodFromHand.GetColumn(3));
            var qa = Quaternion.LookRotation(now.GetColumn(2), now.GetColumn(1));
            var qb = Quaternion.LookRotation(_rodFromHand.GetColumn(2), _rodFromHand.GetColumn(1));
            return (dp.magnitude * 1000f, Quaternion.Angle(qa, qb));
        }

        /// <summary>The right sleeve's vertices (the shirt's, weighted most to the right arm) in the camera's frame, for
        /// the smoke's stillness check.</summary>
        public int SleevePoints(List<Vector3> into)
        {
            into.Clear();
            SkinnedMeshRenderer? shirt = null;
            foreach (var r in _model.GetComponentsInChildren<SkinnedMeshRenderer>(true))
                if (r.gameObject.name == "Shirt")
                    shirt = r;
            if (shirt == null || shirt.sharedMesh == null || !shirt.sharedMesh.isReadable || Camera.main == null)
                return 0;
            if (_sleeveIdx == null)
            {
                var bones = shirt.bones;
                var w = shirt.sharedMesh.boneWeights;
                var list = new List<int>();
                for (int v = 0; v < w.Length; v++)
                {
                    var b = bones[w[v].boneIndex0];
                    if (b != null && (b.name.StartsWith("lowerarm_r") || b.name.StartsWith("hand_r") || b.name.StartsWith("upperarm_r")))
                        list.Add(v);
                }
                _sleeveIdx = list.ToArray();
            }
            _sleeveBaked ??= new Mesh();
            shirt.BakeMesh(_sleeveBaked, false);
            var verts = _sleeveBaked.vertices;
            var cam = Camera.main.transform;
            foreach (int v in _sleeveIdx)
                into.Add(cam.InverseTransformPoint(shirt.transform.TransformPoint(verts[v])));
            return into.Count;
        }

        private int[]? _sleeveIdx;
        private Mesh? _sleeveBaked;

        /// <summary>
        /// At rest the hand stays where it took hold (the fingers re-closed round the handle each frame over a hand that
        /// moved with the clip, and twitched): the wrist and its turn kept in the rod's frame from <paramref name="anchor"/>,
        /// eased in and out over 0.3 s; the arm follows from the shoulder. Taken when the rest begins.
        /// </summary>
        private static (Vector3, Quaternion) Steady(ref RestLock l, Transform frame, Vector3 anchor, Vector3 wrist, Quaternion rot, bool rest, float dt)
        {
            var inv = Quaternion.Inverse(frame.rotation);
            var offset = inv * (wrist - anchor);
            var turn = inv * rot;
            if (rest && !l.Held)
            {
                if (l.Blend <= 0f)
                {
                    l.Offset = offset;
                    l.Turn = turn;
                }
                l.Held = true;
            }
            else if (!rest)
                l.Held = false;
            l.Blend = Mathf.MoveTowards(l.Blend, rest ? 1f : 0f, dt / 0.3f);
            if (l.Blend <= 0f)
                return (wrist, rot);
            float k = Mathf.SmoothStep(0f, 1f, l.Blend);
            return (anchor + frame.rotation * Vector3.Lerp(offset, l.Offset, k), frame.rotation * Quaternion.Slerp(turn, l.Turn, k));
        }

        /// <summary>Standing still with the rod: the hold settled (no fade), the reel not turning.</summary>
        private bool AtRest => _pose == Pose.Hold && _fade <= 0.01f && Rod != null && !Rod.CrankTurning;

        /// <summary>The fingertips and the wrist (right hand, then left; thumbs included) for the smoke's steadiness check.</summary>
        public int FingerTips(Vector3[] into)
        {
            int n = 0;
            foreach (var arm in new[] { _right, _left })
            {
                if (arm == null)
                    continue;
                foreach (var f in arm.Fingers)
                    if (f.Bones[3] != null && n < into.Length)
                        into[n++] = f.Bones[3].position;
                if (arm.ThumbFinger is { } t && t.Bones[3] != null && n < into.Length)
                    into[n++] = t.Bones[3].position;
                // and the wrist
                if (n < into.Length)
                    into[n++] = arm.Hand.position;
            }
            return n;
        }

        // the hands' triangles of the body (vertex triples) and their edges' rest lengths, for HandStretch
        private SkinnedMeshRenderer? _stretchBody;
        private int[]? _handTris;
        private float[]? _handRest;
        private string[]? _handBone;
        private Mesh? _stretchBaked;

        private static bool IsHandBone(string n) => n.StartsWith("hand_") || n.StartsWith("thumb_") || n.StartsWith("index_")
            || n.StartsWith("middle_") || n.StartsWith("ring_") || n.StartsWith("pinky_");

        /// <summary>
        /// The hands' skin as drawn now against the bind pose (the user on 0.22.1: sharp triangles between the fingers on
        /// the handle): triangles with a vertex weighted mostly to a hand or finger bone whose edge is over 1.8x its rest
        /// length and longer by over 2 mm. Returns how many, the worst edge ratio, and the worst few described (bones of
        /// the corners, ratio, rest and drawn length in mm).
        /// </summary>
        /// <summary>Edges of the wrist's band (a corner on the forearm) over 1.8x at the last <see cref="HandStretch"/>.</summary>
        public int WristStretched { get; private set; }

        public (int Count, float Worst, string Report) HandStretch()
        {
            if (_stretchBody == null)
                foreach (var r in _model.GetComponentsInChildren<SkinnedMeshRenderer>(true))
                    if (r.gameObject.name == "Hands" || r.gameObject.name == "Body" && _stretchBody == null)
                        _stretchBody = r;
            var body = _stretchBody;
            if (body == null || body.sharedMesh == null || !body.sharedMesh.isReadable)
                return (-1, 0f, "no readable body");
            var mesh = body.sharedMesh;
            if (_handTris == null)
            {
                var bones = body.bones;
                var weights = mesh.boneWeights;
                var verts = mesh.vertices;
                var tris = mesh.triangles;
                var top = new string[verts.Length];
                for (int v = 0; v < verts.Length; v++)
                {
                    var w = weights[v];
                    top[v] = bones[w.boneIndex0] != null ? bones[w.boneIndex0].name : "";
                }
                var list = new List<int>();
                var rest = new List<float>();
                for (int t = 0; t + 2 < tris.Length; t += 3)
                {
                    int a0 = tris[t], b0 = tris[t + 1], c0 = tris[t + 2];
                    if (!IsHandBone(top[a0]) && !IsHandBone(top[b0]) && !IsHandBone(top[c0]))
                        continue;
                    list.Add(a0); list.Add(b0); list.Add(c0);
                    rest.Add(Vector3.Distance(verts[a0], verts[b0]));
                    rest.Add(Vector3.Distance(verts[b0], verts[c0]));
                    rest.Add(Vector3.Distance(verts[c0], verts[a0]));
                }
                _handTris = list.ToArray();
                _handRest = rest.ToArray();
                _handBone = top;
            }
            _stretchBaked ??= new Mesh();
            body.BakeMesh(_stretchBaked, false);
            var now = _stretchBaked.vertices;
            int count = 0;
            float worst = 0f;
            var bad = new List<(float ratio, string text)>();
            WristStretched = 0;
            for (int t = 0; t < _handTris.Length; t += 3)
                for (int e = 0; e < 3; e++)
                {
                    // the wrist's band (a corner on the forearm, under the cuff) counted apart
                    bool wrist = !IsHandBone(_handBone![_handTris[t]]) || !IsHandBone(_handBone[_handTris[t + 1]]) || !IsHandBone(_handBone[_handTris[t + 2]]);
                    int i0 = _handTris[t + e], i1 = _handTris[t + (e + 1) % 3];
                    float r0 = _handRest![t + e], d = Vector3.Distance(now[i0], now[i1]);
                    float ratio = d / Mathf.Max(r0, 1e-5f);
                    if (d - r0 > 0.0005f && !wrist)
                        worst = Mathf.Max(worst, ratio);
                    if (ratio > 1.8f && d - r0 > 0.002f && wrist)
                    {
                        WristStretched++;
                        continue;
                    }
                    if (ratio > 1.8f && d - r0 > 0.002f)
                    {
                        count++;
                        int i2 = _handTris[t + (e + 2) % 3];
                        bad.Add((ratio, $"{_handBone![i0]}/{_handBone[i1]}/{_handBone[i2]} x{ratio:0.00} {r0 * 1000f:0.0}->{d * 1000f:0.0} mm (v{i0}-v{i1})"));
                    }
                }
            bad.Sort((x, y) => y.ratio.CompareTo(x.ratio));
            var report = string.Join("; ", bad.GetRange(0, Mathf.Min(8, bad.Count)).ConvertAll(b => b.text));
            return (count, worst, report);
        }

        /// <summary>
        /// The body's skinning as drawn now, for looking at the hands' skin outside the game: with <paramref name="mesh"/>
        /// the rest vertices, triangles and four weights a vertex; always each bone's skinning matrix (the renderer's
        /// space from the bind pose) and the drawn vertices. JSON.
        /// </summary>
        public void DumpSkin(string path, bool mesh)
        {
            if (_stretchBody == null)
                HandStretch();
            var body = _stretchBody;
            if (body == null || body.sharedMesh == null || !body.sharedMesh.isReadable)
                return;
            var m = body.sharedMesh;
            var inv = CultureInfo.InvariantCulture;
            var sb = new System.Text.StringBuilder(1 << 20);
            void Floats(string key, IEnumerable<float> values)
            {
                sb.Append('"').Append(key).Append("\":[");
                bool firstValue = true;
                foreach (var f in values)
                {
                    if (!firstValue)
                        sb.Append(',');
                    sb.Append(f.ToString("0.######", inv));
                    firstValue = false;
                }
                sb.Append("],");
            }
            IEnumerable<float> Vecs(Vector3[] vs)
            {
                foreach (var v in vs) { yield return v.x; yield return v.y; yield return v.z; }
            }
            sb.Append('{');
            var bones = body.bones;
            var binds = m.bindposes;
            sb.Append("\"bones\":[");
            for (int i = 0; i < bones.Length; i++)
                sb.Append(i > 0 ? "," : "").Append('"').Append(bones[i] != null ? bones[i].name : "").Append('"');
            sb.Append("],");
            var mats = new List<float>();
            for (int i = 0; i < bones.Length; i++)
            {
                var k = bones[i] != null ? body.transform.worldToLocalMatrix * bones[i].localToWorldMatrix * binds[i] : Matrix4x4.identity;
                for (int r = 0; r < 4; r++)
                    for (int c = 0; c < 4; c++)
                        mats.Add(k[r, c]);
            }
            Floats("skin", mats);
            _stretchBaked ??= new Mesh();
            body.BakeMesh(_stretchBaked, false);
            Floats("drawn", Vecs(_stretchBaked.vertices));
            if (mesh)
            {
                Floats("rest", Vecs(m.vertices));
                var tri = m.triangles;
                sb.Append("\"tris\":[").Append(string.Join(",", tri)).Append("],");
                var w = m.boneWeights;
                sb.Append("\"joints\":[");
                for (int v = 0; v < w.Length; v++)
                    sb.Append(v > 0 ? "," : "").Append(w[v].boneIndex0).Append(',').Append(w[v].boneIndex1).Append(',')
                        .Append(w[v].boneIndex2).Append(',').Append(w[v].boneIndex3);
                sb.Append("],");
                var ws = new List<float>(w.Length * 4);
                foreach (var b in w) { ws.Add(b.weight0); ws.Add(b.weight1); ws.Add(b.weight2); ws.Add(b.weight3); }
                Floats("weights", ws);
            }
            if (Camera.main is { } cam)
            {
                var view = cam.worldToCameraMatrix * body.transform.localToWorldMatrix;
                var proj = cam.projectionMatrix;
                var vm = new List<float>();
                var pm = new List<float>();
                for (int r = 0; r < 4; r++)
                    for (int c = 0; c < 4; c++)
                    {
                        vm.Add(view[r, c]);
                        pm.Add(proj[r, c]);
                    }
                Floats("view", vm);
                Floats("proj", pm);
                Floats("screen", new float[] { cam.pixelWidth, cam.pixelHeight });
            }
            sb.Append("\"first_person\":").Append(FirstPerson ? "true" : "false").Append('}');
            System.IO.File.WriteAllText(path, sb.ToString());
        }

        /// <summary>How many of <see cref="FingerTips"/> are the right hand's.</summary>
        public int RightTipCount => _right == null ? 0 : _right.Fingers.Length + (_right.ThumbFinger != null ? 1 : 0) + 1;

        /// <summary>The player's cast preparation runs this much faster than its clip (2.5 s: a cast would wait for it).</summary>
        private const float PrepSpeed = 2.2f;

        /// <summary>
        /// The preparation's clip time (s) from which it plays at its own speed: the left hand leaves the knob there for the
        /// bail and the butt (played at PrepSpeed the hand crossed 24 cm in a 0.05 s frame, the review of 0.22.3); the first
        /// part (the crank to the pick angle, the line on the finger) keeps PrepSpeed.
        /// </summary>
        private const float PrepLeaveAt = 0.85f, PrepSlowSpeed = 1f;

        /// <summary>The clip time the left index meets the bail (cast_prep's bail_open_s starts 1.633 s).</summary>
        private float BailTouchAt => Clip("cast_prep") is { } c && c.Events.TryGetValue("bail_open", out var open) ? open - 0.22f : 1.63f;

        // the preparation's own clock (s of clip), and how much the left hand may take the knob (0 while it is off for the
        // cast: passing by the knob on its way to the butt it was caught by the pinch for a frame, the review of 0.22.3)
        private float _prepClip, _knobLatch = 1f;

        // first person: the left hand on the butt through the flight (rod frame), eased back to the knob once the line is out
        private bool _buttKept;
        private float _buttBlend;
        internal float ButtContact => _buttBlend;
        internal float WristLoad => Mathf.Max(RomShare(RightWrist), RomShare(LeftWrist));
        private Vector3 _buttWrist, _buttElbow, _transferWrist;
        private Quaternion _transferTurn;
        private Quaternion _buttTurn;
        private readonly List<Quaternion> _buttFingers = new(), _solvedFingers = new();
        private const float ButtReturn = 0.45f;

        private Pose _buttPosePrev;
        private float _elbowDownW;

        /// <summary>The elbow turned about the shoulder-to-hand line towards its lowest place, by <paramref name="weight"/>,
        /// when the anatomy rules are broken; the hand and its turn stay.</summary>
        private void ElbowDown(Arm arm, float weight)
        {
            var (drop, angle) = ElbowOf(arm);
            if (weight <= 0f || drop >= ElbowMinDrop && angle <= ElbowMaxAngle)
                return;
            var s0 = arm.Upper.position;
            var w = arm.Hand.position;
            var e = arm.Lower.position;
            var axis = (w - s0).normalized;
            var c = s0 + axis * Vector3.Dot(e - s0, axis);
            float r = (e - c).magnitude;
            var down = Vector3.ProjectOnPlane(-TorsoUp, axis);
            if (down.sqrMagnitude < 1e-6f || r < 1e-4f)
                return;
            var low = c + down.normalized * r;
            var from = e - c;
            var to = low - c;
            var full = Quaternion.FromToRotation(from, to);
            // only as far as the rules need (the hand's bend changes with the forearm's line)
            float k = weight;
            for (float tryK = 0.1f; tryK < weight; tryK += 0.1f)
            {
                var ev = c + Quaternion.Slerp(Quaternion.identity, full, tryK) * from - s0;
                if (-Vector3.Dot(ev, TorsoUp) >= ElbowMinDrop && Vector3.Angle(ev, -TorsoUp) <= ElbowMaxAngle)
                {
                    k = tryK;
                    break;
                }
            }
            var turned = c + Quaternion.Slerp(Quaternion.identity, full, k) * from;
            var rot = arm.Hand.rotation;
            KeepFingers(arm, _solvedFingers);
            Reach(arm, w, rot, turned);
            RestoreFingers(arm, _solvedFingers);
        }
        private Quaternion _buttRel = Quaternion.identity;
        private bool _bailMet;
        private float _bailMetT;
        private readonly List<(MeshFilter F, Vector3[] V)> _bailMeshes = new();
        private Transform? _bailOf;

        // Rebuild the lower grip on the actual blank. The animation skeleton has a
        // different palm basis from the grafted first-person hands.
        private void FitButt(Arm arm, Transform g)
        {
            var h = arm.Hand;
            var middle = arm.Fingers[1].Bones[0].position - h.position;
            var normal = Palm(arm);
            var axis = g.up;
            var across = Vector3.ProjectOnPlane(transform.right, axis).normalized;
            var up = Vector3.Cross(axis, across).normalized;
            var rod = Rod!.RodModelRoot;
            float end = ButtYOf(rod, g);
            float grip = Mathf.Min(-.065f, end + .065f);
            float radius = Mathf.Clamp(HandleRadiusOf(rod, g, grip), .009f, .022f);
            var centre = g.position + axis * grip;
            if (SmokeLog) Debug.Log($"BUTT cap {end:F3} grip {grip:F3} radius {radius:F3}");
            // Palm underneath the handle, thumb towards the tip. Use the actual
            // knuckle length so the smaller skeleton has the same contact patch.
            var inward = (up - across * .36f).normalized;
            var curl = Vector3.Cross(inward, axis) * -arm.PalmSign;
            var fingers = (axis * .85f + curl * .53f).normalized;
            var turn = Quaternion.LookRotation(fingers, inward) *
                Quaternion.Inverse(Quaternion.LookRotation(middle, normal));
            var rotation = turn * h.rotation;
            var wrist = centre - fingers * (.64f * middle.magnitude) - inward * (radius + .012f);
            _buttWrist = g.InverseTransformPoint(wrist);
            _buttTurn = Quaternion.Inverse(g.rotation) * rotation;
            var oldPosition = h.position;
            var oldRotation = h.rotation;
            KeepFingers(arm, _solvedFingers);
            h.SetPositionAndRotation(wrist, rotation);
            _solidCount = 1;
            _solids[0] = new Solid(centre - axis * .13f, centre + axis * .13f, radius);
            foreach (var f in arm.Fingers) Close(f, inward, 1f);
            if (arm.ThumbFinger is { } thumb)
                LayThumb(thumb, centre, axis, -across, radius + .009f, radius + .005f);
            KeepFingers(arm, _buttFingers);
            h.SetPositionAndRotation(oldPosition, oldRotation);
            RestoreFingers(arm, _solvedFingers);
        }


        /// <summary>
        /// In first person, transfer to the measured handle during charge and return after release.
        /// The world body's left hand on the butt (Dostęp on the review of 0.22.3: the hand grips the butt and levers it through the
        /// swing and the release, stays on it after, and goes back to the knob once the lure is down): caught in the rod's
        /// frame as the stroke starts (the first frame of the cast's pose), held through the stroke and the flight
        /// (<paramref name="flying"/>), then eased back to the solved hand (on the knob) in ButtReturn. Every body.
        /// </summary>
        private void HoldButt(Transform g, bool flying)
        {
            if (_left == null)
                return;
            bool start = _pose == Pose.Cast && _buttPosePrev != Pose.Cast;
            _buttPosePrev = _pose;
            bool twoHanded = FirstPerson && Fishing.CoreAnimations && _prepEndKnown && _left.Fingers.Length == 4 && Rod?.RodModelRoot != null;
            if (start)
            {
                _buttWrist = g.InverseTransformPoint(_left.Hand.position);
                _buttTurn = Quaternion.Inverse(g.rotation) * _left.Hand.rotation;
                _buttElbow = g.InverseTransformPoint(_left.Lower.position);
                _buttRel = Quaternion.Inverse(_left.Lower.rotation) * _left.Hand.rotation;
                KeepFingers(_left, _buttFingers);
                if (twoHanded)
                {
                    // The charge skips cast_prep. Read its final grip instead of freezing
                    // the first frame of the crossfade, when the fingers still hold the knob.
                    _transferWrist = _buttWrist;
                    _transferTurn = _buttTurn;
                    FitButt(_left, g);
                    _buttBlend = 0f;
                }
                _buttKept = true;
                if (!twoHanded) _buttBlend = 1f;
                _elbowDownW = 0f;
                // the grip closed onto the butt: the hand moved in until its nearest finger is 2 mm off it (the stroke
                // started with it 13 mm off in first person, the leftcast smoke r4)
                if (!twoHanded && _left.Fingers.Length == 4 && RodCapsules(_caps))
                    foreach (var c in _caps)
                    {
                        if (c.Name != "butt")
                            continue;
                        var butt = new Solid(c.A, c.B, c.R);
                        float least = float.MaxValue;
                        var at = Vector3.zero;
                        foreach (var f in _left.Fingers)
                            for (int j = 1; j < f.Bones.Length; j++)
                                if (f.Bones[j] != null && butt.Gap(f.Bones[j].position) is var gj && gj < least)
                                    (least, at) = (gj, f.Bones[j].position);
                        if (least > 0.002f && least < 0.05f)
                        {
                            var ab = c.B - c.A;
                            float u = Mathf.Clamp01(Vector3.Dot(at - c.A, ab) / Mathf.Max(ab.sqrMagnitude, 1e-10f));
                            var toward = (c.A + ab * u - at).normalized * (least - 0.002f);
                            _buttWrist = g.InverseTransformPoint(_left.Hand.position + toward);
                            _buttElbow = g.InverseTransformPoint(_left.Lower.position + toward);
                        }
                    }
            }
            if (!_buttKept)
                return;
            bool hold = twoHanded ? Rod?.State == RodState.Charging : _pose == Pose.Cast || flying;
            // A tap still needs both hands before release. Leave the launch clock untouched.
            float transfer = Rod?.Swinging == true ? Fishing.SwingSeconds * .75f : .30f;
            _buttBlend = Mathf.MoveTowards(_buttBlend, hold ? 1f : 0f, HandDt / (hold ? transfer : ButtReturn));
            if (_buttBlend <= 0f)
            {
                _buttKept = false;
                return;
            }
            float k = Mathf.SmoothStep(0f, 1f, _buttBlend);
            KeepFingers(_left, _solvedFingers);
            // the hand's turn blended against the forearm (the wrist's own bend), not in the world: blending the world turns
            // of two holds bent the wrist 80 deg half way back (view3 on the round of 0.22.3)
            var solvedRel = Quaternion.Inverse(_left.Lower.rotation) * _left.Hand.rotation;
            var target = Vector3.Lerp(_left.Hand.position, g.TransformPoint(_buttWrist), k);
            var pole = Vector3.Lerp(_left.Lower.position, g.TransformPoint(_buttElbow), k);
            if (twoHanded)
            {
                if (hold) target = g.TransformPoint(Vector3.Lerp(_transferWrist, _buttWrist, k));
                float arc = 4f * k * (1f - k);
                target -= transform.right * (.065f * arc);
                // Keep the elbow below the shoulder as the rod rotates overhead.
                var low = _left.Upper.position - transform.right * .16f - Vector3.up * .36f;
                pole = Vector3.Lerp(pole, low, Mathf.Clamp01(k + arc * .8f));
            }
            var fromTurn = twoHanded && hold ? g.rotation * _transferTurn : _left.Hand.rotation;
            Reach(_left, target, Quaternion.Slerp(fromTurn, g.rotation * _buttTurn, k), pole);
            if (!twoHanded && k < 1f)
                _left.Hand.rotation = _left.Lower.rotation * Quaternion.Slerp(solvedRel, _buttRel, k);
            // the bodies the world sees: the elbow as low as its circle about the shoulder-to-hand line lets it (the
            // anatomy rules: at least 15 cm under the shoulder, the upper arm within 45 deg of the vertical; holding the
            // butt behind the hip the clip had it 63-74 deg back, view3 and the anglers on the round of 0.22.3)
            if (!FirstPerson)
            {
                _elbowDownW = Mathf.MoveTowards(_elbowDownW, 1f, HandDt / 0.2f);
                ElbowDown(_left, _elbowDownW);
            }
            for (int i = 0; i < _solvedFingers.Count && i < _buttFingers.Count; i++)
                _solvedFingers[i] = Quaternion.Slerp(_solvedFingers[i], _buttFingers[i], k);
            RestoreFingers(_left, _solvedFingers);
            LeftWrist = WristAngles(_left);
            LeftOnKnob = LeftOnKnob && k < 0.01f;
        }

        /// <summary>
        /// The left fingers never in the butt (the leftcast smoke on 0.22.3: a fingertip 3 mm in): off the knob, the hand is
        /// moved out from the butt's axis until its knuckles clear it, and each finger whose joints meet it is closed onto
        /// it from straight (Close: the joints together until a segment touches, the rest on).
        /// </summary>
        private void LeftOffButt()
        {
            if (_left == null || _left.Fingers.Length != 4 || LeftOnKnob || !RodCapsules(_caps))
                return;
            Solid butt = default;
            bool found = false;
            foreach (var c in _caps)
                if (c.Name == "butt")
                {
                    butt = new Solid(c.A, c.B, c.R);
                    found = true;
                }
            if (!found)
                return;
            // holding the butt: the whole arm moved in (the wrist's bend kept) until the nearest finger joint is 2 mm off it
            // (the wrist's ease after the hold took the first-person fingers 9-11 mm off, leftcast r7)
            if (_buttKept && _buttBlend >= 1f)
            {
                float near = float.MaxValue;
                var nearAt = Vector3.zero;
                foreach (var f in _left.Fingers)
                    for (int j = 1; j < f.Bones.Length; j++)
                        if (f.Bones[j] != null && butt.Gap(f.Bones[j].position) is var gj && gj < near)
                            (near, nearAt) = (gj, f.Bones[j].position);
                if (near > 0.002f && near < 0.05f)
                {
                    var ab0 = butt.B - butt.A;
                    float u = Mathf.Clamp01(Vector3.Dot(nearAt - butt.A, ab0) / Mathf.Max(ab0.sqrMagnitude, 1e-10f));
                    var toward = (butt.A + ab0 * u - nearAt).normalized * (near - 0.002f);
                    KeepFingers(_left, _solvedFingers);
                    Reach(_left, _left.Hand.position + toward, _left.Hand.rotation, _left.Lower.position + toward);
                    RestoreFingers(_left, _solvedFingers);
                }
            }
            // the knuckles: the hand out along the line from the axis
            float least = float.MaxValue;
            var at = Vector3.zero;
            foreach (var f in _left.Fingers)
            {
                float gap = butt.Gap(f.Bones[0].position) - FingerRadius[0];
                if (gap < least)
                    (least, at) = (gap, f.Bones[0].position);
            }
            if (least < 0.002f)
            {
                var ab = butt.B - butt.A;
                float t = Mathf.Clamp01(Vector3.Dot(at - butt.A, ab) / Mathf.Max(ab.sqrMagnitude, 1e-10f));
                var away = (at - (butt.A + ab * t)).normalized;
                KeepFingers(_left, _solvedFingers);
                Reach(_left, _left.Hand.position + away * (0.002f - least), _left.Hand.rotation, _left.Lower.position);
                RestoreFingers(_left, _solvedFingers);
            }
            _solidCount = 0;
            _solids[_solidCount++] = butt;
            var palm = Palm(_left);
            foreach (var f in _left.Fingers)
            {
                bool touches = false;
                for (int j = 1; j < f.Bones.Length && !touches; j++)
                    touches = f.Bones[j] != null && butt.Gap(f.Bones[j].position) < 0.0005f;
                if (touches)
                    Close(f, palm, 1f);
            }
            LeftWrist = WristAngles(_left);
        }

        /// <summary>
        /// The left index onto the bail (Dostęp on the review of 0.22.3: the bail opens only when the fingers open it):
        /// through the preparation round the clip's touch (BailTouchAt), the hand is carried so the index's tip comes
        /// within 2 mm of the bail's wire (its nearest vertex); <see cref="_bailMet"/> once it is within BailMetMm, which
        /// is what opens the bail (Fishing.NoteHands).
        /// </summary>
        private void BailReach(Transform? reel, Transform g)
        {
            if (_left == null || _left.Fingers.Length == 0 || reel == null || Rod == null || _left.Fingers[0].Bones[^1] is not { } tip)
                return;
            float t = _prepClip, at = BailTouchAt;
            // the window: from 0.6 s of the clip before its touch to 0.35 s after (the finger rides the wire as it opens)
            // (not met by then: on until the finger meets it or the preparation ends; the first-person hand, slowed to
            // the game's pace, had not reached it by at + 0.35 s, leftcast r7)
            float end = _bailMet ? Mathf.Max(at, _bailMetT) + 0.35f : at + 0.5f;
            // the finger rides the wire until the bail has flipped right over (leftcast r22: met at 3 mm, then left behind
            // at 0.45 m/s while the wire swung away, 38 mm off it as the bail counted open)
            // ... and from the meeting on: the game reads the touch a frame later and the bail needs two more to swing past
            // half open, while the clip's hand went on (leftcast r41c: met at 10 mm, 49 mm off as the bail counted open)
            bool flipping = _bailMet && _pose == Pose.CastPrep && Rod.BailOpenAmount < 1f;
            // ... and lets go once the bail is right over (leftcast r43: held on after it, the clip's hand went its way and the
            // carry pulled it back 84 mm in a frame and through the reel's body)
            bool over = _bailMet && Rod.BailOpenAmount >= 1f;
            float w = _pose == Pose.CastPrep && !over && (t >= at - 0.6f && t <= end || flipping) && !(FirstPerson && Rod.BailOpen && !_bailMet) ? 1f : 0f;
            float dt = HandDt;
            if (w <= 0f)
            {
                _bailFix = Vector3.zero;
                // the carry let go at BailCarryRate
                if (_bailOff.sqrMagnitude < 1e-10f)
                    return;
                _bailOff = Vector3.MoveTowards(_bailOff, Vector3.zero, BailCarryRate * dt);
                CarryLeft(g.TransformVector(_bailOff));
                return;
            }
            if (_bailOf != reel)
            {
                _bailMeshes.Clear();
                foreach (var mf in reel.GetComponentsInChildren<MeshFilter>(true))
                    if (mf.sharedMesh != null && mf.gameObject.name.Contains("Bail"))
                        _bailMeshes.Add((mf, mf.sharedMesh.vertices));
                _bailOf = reel;
            }
            float best = float.MaxValue;
            var near = Vector3.zero;
            var p = tip.position;
            foreach (var (mf, verts) in _bailMeshes)
            {
                if (!mf.gameObject.activeInHierarchy)
                    continue;
                var lp = mf.transform.InverseTransformPoint(p);
                float bl = float.MaxValue;
                int bi = -1;
                for (int v = 0; v < verts.Length; v++)
                {
                    float d = (verts[v] - lp).sqrMagnitude;
                    if (d < bl) { bl = d; bi = v; }
                }
                if (bi < 0)
                    continue;
                var vw = mf.transform.TransformPoint(verts[bi]);
                float dw = Vector3.Distance(vw, p);
                if (dw < best) { best = dw; near = vw; }
            }
            if (best == float.MaxValue)
                return;
            // (plus what the carry missed last frame: moving the wrist turns the forearm, and the tip 18 cm out did not
            // follow it, stalling 25-37 mm off the wire in first person, leftcast r8)
            var want = g.InverseTransformVector((near - p) * (best > 0.002f ? (best - 0.002f) / best : 0f)) + (CastFrameWeight < 0.5f ? _bailFix : Vector3.zero);
            bool arrived = (_bailOff - want).magnitude < 0.001f;
            _bailOff = Vector3.MoveTowards(_bailOff, want, BailCarryRate * (flipping ? 4f : 1f) * dt);
            CarryLeft(g.TransformVector(_bailOff));
            // once the carry has arrived, what the hand's turn with the forearm moved the tip off the wire is put back
            if (arrived && Vector3.Distance(tip.position, near) > 0.003f)
            {
                var rest = (near - tip.position) * (1f - 0.002f / Vector3.Distance(tip.position, near));
                KeepFingers(_left, _solvedFingers);
                Reach(_left, _left.Hand.position + rest, _left.Hand.rotation, _left.Lower.position + rest);
                RestoreFingers(_left, _solvedFingers);
            }
            float miss = Vector3.Distance(tip.position, near);
            if (FirstPerson && CastFrameWeight < 0.5f && miss > 0.002f && miss < 0.08f)
                _bailFix = Vector3.ClampMagnitude(_bailFix + g.InverseTransformVector(near - tip.position) * ((miss - 0.002f) / miss) * 0.7f, 0.06f);
            MetBail(tip.position, near);
            LeftWrist = WristAngles(_left);
        }

        private void MetBail(Vector3 tip, Vector3 near)
        {
            if (_bailMet || Rod == null || Vector3.Distance(tip, near) * 1000f > BailMetMm)
                return;
            _bailMet = true;
            _bailMetT = _prepClip;
            if (BailAuthority)
                Rod.FingerOnBail();
        }

        /// <summary>The meeting measured again on the finished left hand (after the wrist's ease and the butt's clearance:
        /// measured in BailReach only, the finger was 10 mm off the wire in the picture two frames before it counted,
        /// leftcast r46).</summary>
        private void MetBailFinal()
        {
            if (_bailMet || _pose != Pose.CastPrep || _left == null || _left.Fingers.Length == 0 || _left.Fingers[0].Bones[^1] is not { } tip)
                return;
            float best = float.MaxValue;
            var near = Vector3.zero;
            var p = tip.position;
            foreach (var (mf, verts) in _bailMeshes)
            {
                if (!mf.gameObject.activeInHierarchy)
                    continue;
                var lp = mf.transform.InverseTransformPoint(p);
                float bl = float.MaxValue;
                int bi = -1;
                for (int v = 0; v < verts.Length; v++)
                {
                    float d = (verts[v] - lp).sqrMagnitude;
                    if (d < bl) { bl = d; bi = v; }
                }
                if (bi < 0)
                    continue;
                var vw = mf.transform.TransformPoint(verts[bi]);
                float dw = Vector3.Distance(vw, p);
                if (dw < best) { best = dw; near = vw; }
            }
            if (best < float.MaxValue)
                MetBail(p, near);
        }

        /// <summary>The index's tip this near the bail's wire opens it (mm).</summary>
        private const float BailMetMm = 16f;

        // the hand's carry onto the bail (rod frame), and how fast it may change (m/s)
        private Vector3 _bailOff, _bailFix;
        private const float BailCarryRate = 0.45f;
        /// <summary>The first-person rod's way into and out of the clip's frame for the cast's preparation (s).</summary>
        private const float CastFrameEase = 0.4f;
        private float _castFrameW, _castFrameShown;

        /// <summary>How far the first-person rod stands in the clip's frame this frame (0..1, after the picture's limit).</summary>
        public float CastFrameWeight { get; private set; }

        /// <summary>The look down at the reel through the cast's preparation (Dostęp for the user, 2026-12-14: an angler
        /// glances at the reel as he opens the bail): at most this far (deg), in and out over GlanceEase (s), added to the
        /// player's own pitch (the aim and the mouse unchanged); the option "Spojrzenie na kołowrotek przy rzucie".</summary>
        private const float GlanceMost = 12f, GlanceEase = 0.2f;
        private float _glance;

        /// <summary>The glance's deepening for the right wrist: at most this much more (deg), at most this fast (deg/s), the
        /// wrist kept above this height in the picture (viewport).</summary>
        private const float GlanceExtraMost = GlanceLimit - GlanceMost, GlanceExtraRate = 40f, WristLowest = 0.1f;

        /// <summary>The whole glance never deeper than this (deg): it takes the player's camera (Dostęp, 2026-12-14: a hard
        /// limit; where the right wrist is still under the frame at it, that stays a known issue).</summary>
        private const float GlanceLimit = 14f;
        private float _glanceExtra;

        /// <summary>
        /// The first person's cast (Dostęp on the first-person bail, 2026-12-14), decided in Update so the rod's own
        /// LateUpdate places the rod and its line in one go (decided after it, the line through the guides missed them by
        /// 9 cm as the frame eased back, view3 r22): the look down at the reel while the hands prepare (until the bail is
        /// open), then the game's rod into the clip's frame over CastFrameEase (the world body's pose of rod and hands
        /// against the body: the index meets the bail, the left hand works the butt as a lever through the stroke) from
        /// the preparation until the bail is shut again, only so far that the reel stays in the picture.
        /// </summary>
        /// <summary>The first person's camera stays put through the cast (the user, 0.22.11): no look down at the reel, and the
        /// rod and hands follow the clip's frame whole even when the reel or a hand leaves the picture.</summary>
        public const bool StaticCastCamera = true;

        private void FirstPersonCast()
        {
            if (!FirstPerson || Rod == null || _camera == null)
                return;
            float dt = HandDt;
            _player ??= _camera.GetComponentInParent<Player>();
            // (through the whole preparation, back as the stroke starts: ended at the bail's opening the picture's limit
            // pulled the rod half out of the clip's frame and the left hand lost the butt, leftcast r24)
            // (0.22.11, the user: "the camera must be static in the casts, the hand may leave the frame": no glance and
            // the clip's frame of rod and hands taken whole, see StaticCastCamera)
            bool glance = !StaticCastCamera && Settings.ReelGlance && _pose == Pose.CastPrep && Rod.State == RodState.Charging && !Rod.Swinging;
            _glance = Mathf.MoveTowards(_glance, glance ? 1f : 0f, dt / GlanceEase);
            // the glance deepened as far as the right wrist needs to stay in the picture (view3 r43: at a full charge the
            // clip's frame holds it just under the bottom edge; lowering the rod's frame instead took the left hand's way
            // to the bail away from the clip's, leftcast r44: a 271 mm jump); it only deepens through one preparation (up
            // and down by the wrist's height it hunted 18-26 deg and the rod shook with the camera, leftcast r45)
            float extraWant = 0f;
            if (glance && _rightOnGripKnown && Rod.GripRight != null)
            {
                var v = _camera.WorldToViewportPoint(Rod.GripRight.TransformPoint(_rightOnGrip));
                if (v.z > 0f)
                    extraWant = Mathf.Clamp(_glanceExtra + Mathf.Max(0f, WristLowest - v.y) * _camera.fieldOfView, 0f, GlanceExtraMost);
            }
            _glanceExtra = Mathf.MoveTowards(_glanceExtra, glance ? extraWant : 0f, GlanceExtraRate * dt);
            if (_player != null)
                _player.GlanceDown = Mathf.Min(GlanceMost * Mathf.SmoothStep(0f, 1f, _glance) + _glanceExtra, GlanceLimit);
            bool castFrame = _pose is Pose.CastPrep or Pose.Cast or Pose.BailCloseCrank
                || Rod.State == RodState.Charging && !Rod.Aiming || Rod.State == RodState.Flying || Rod.BailOpen;
            // The world clip passes the eyes. Drive the player's rod from the arm rig instead.
            if (Fishing.CoreAnimations && _prepEndKnown) castFrame = false;
            _castFrameW = Mathf.MoveTowards(_castFrameW, castFrame ? 1f : 0f, dt / CastFrameEase);
            float cw = Mathf.SmoothStep(0f, 1f, _castFrameW);
            Rod.CastFrame(_castFrameW > 0f ? _clipRod : null, cw);
            // the reel kept in the picture (r22: the clip holds it at the waist, 30 cm under the first person's view, and
            // both hands left the frame): the largest weight with the crank's knob inside, found by halving (each try sets
            // the rod at once)
            // (with the static camera the hands may leave the picture through the preparation and the stroke; once the line
            // flies the rod is brought back so the reel shows while the bail is shut and the line taken up)
            bool limit = !StaticCastCamera || Rod.State == RodState.Flying || _pose == Pose.BailCloseCrank || Rod.State is RodState.Waiting;
            if (cw > 0f && limit && !ReelInView())
            {
                float lo = 0f, hi = cw;
                for (int i = 0; i < 6; i++)
                {
                    float mid = 0.5f * (lo + hi);
                    Rod.CastFrame(_clipRod, mid);
                    if (ReelInView()) lo = mid; else hi = mid;
                }
                cw = lo;
            }
            // the weight shown moves at most as fast as the frame's own ease (the limit taken whole jumped the rod by a
            // third of the way in one frame as the stroke lifted the reel back into the picture, leftcast r24: 139 mm)
            _castFrameShown = Mathf.MoveTowards(_castFrameShown, cw, dt / CastFrameEase);
            Rod.CastFrame(_castFrameShown > 0f ? _clipRod : null, _castFrameShown);
            CastFrameWeight = _castFrameShown;
            GlanceShown = _player != null ? _player.GlanceDown : 0f;
        }

        /// <summary>This body's left index opens the game's bail: the body the player sees (the first-person body unless the
        /// player looks through the third-person camera, else the world body). In third person the hidden first-person
        /// body's hands, framed for a camera that is not drawing, missed the bail and the cast waited with it shut
        /// (leftcast side r43).</summary>
        private bool BailAuthority
        {
            get
            {
                if (FirstPerson)
                    return !ViewThird;
                return PlayerFirst == null || !PlayerFirst.isActiveAndEnabled || !PlayerFirst._model.gameObject.activeInHierarchy
                    || PlayerFirst.ViewThird;
            }
        }

        /// <summary>The player looks through the third-person camera (the first-person body is not what is drawn).</summary>
        private bool ViewThird => _player != null && _player.ThirdPerson;

        /// <summary>The look down at the reel this frame (deg).</summary>
        public float GlanceShown { get; private set; }

        /// <summary>The first-person reel and right hand inside the picture: the crank's knob and the rod's right grip
        /// within the frame's inner 92 %/88 % and at least NearestShown from the eye (view3 r41: the right hand out of the
        /// frame for 1.85 s of the swing and the follow-through, and the reel and the left fist swept past the lens).</summary>
        private bool ReelInView()
        {
            if (_camera == null || Rod == null || Rod.GripLeft == null)
                return true;
            // (not the right wrist through the stroke: the rod held back from the clip's frame for it took the left hand
            // off the butt, 77 mm, and jumped it 114 mm, leftcast r46; the wrist under the frame in the swing is a known
            // issue)
            return Shown(Rod.GripLeft.position) && (Rod.GripRight == null || Shown(Rod.GripRight.position));
        }

        private Vector3 _rightOnGrip;
        private bool _rightOnGripKnown;

        private bool Shown(Vector3 p)
        {
            var v = _camera!.WorldToViewportPoint(p);
            return v.z > NearestShown && v.x > 0.04f && v.x < 0.96f && v.y > 0.06f && v.y < 0.94f;
        }

        /// <summary>The nearest the first-person reel and grip come to the eye through the cast (m).</summary>
        private const float NearestShown = 0.25f;

        private void CarryLeft(Vector3 off)
        {
            if (_left == null || off.sqrMagnitude < 1e-10f)
                return;
            // the hand keeps its bend against the forearm (moved with the forearm, not turned in the world)
            var rel = Quaternion.Inverse(_left.Lower.rotation) * _left.Hand.rotation;
            KeepFingers(_left, _solvedFingers);
            Reach(_left, _left.Hand.position + off, _left.Hand.rotation, _left.Lower.position + off);
            _left.Hand.rotation = _left.Lower.rotation * rel;
            RestoreFingers(_left, _solvedFingers);
        }

        /// <summary>The knob latch, eased: down in 0.2 s when the cast takes the hand off, up in 0.3 s after.</summary>
        private void StepKnobLatch(float dt)
        {
            bool off = FirstPerson && Fishing.CoreAnimations && Rod != null ? Rod.State == RodState.Charging
                : _pose == Pose.CastPrep && _prepClip >= PrepLeaveAt || _pose == Pose.Cast || Rod != null && Rod.State == RodState.Flying;
            _knobLatch = Mathf.MoveTowards(_knobLatch, off ? 0f : 1f, dt / (off ? 0.2f : 0.3f));
        }

        /// <summary>The fastest the left wrist goes through the preparation on the rod (m/s): Dostęp's 6 cm a 0.05 s frame
        /// with a margin; the preparation plays faster than its clip only where the hand moves slower than this.</summary>
        private const float PrepHandMax = 0.95f;

        private static readonly Dictionary<AnimationClip, float[]> LeftSpeeds = new();

        /// <summary>The preparation's left-wrist speed in the clip's rod frame, sampled once per clip at load.</summary>
        private void MeasureLeftSpeed()
        {
            if (_left == null || Clip("cast_prep") is not { } c || c.State == null || c.State.clip is not { } clip)
                return;
            if (!LeftSpeeds.TryGetValue(clip, out var v))
            {
                int n = Mathf.CeilToInt(c.Length * 30f) + 1;
                v = new float[n];
                var prev = Vector3.zero;
                for (int i = 0; i < n; i++)
                {
                    clip.SampleAnimation(_anim.gameObject, i / 30f);
                    var p = Quaternion.Inverse(_clipRod.rotation) * (_left.Hand.position - _clipRod.position);
                    v[i] = i == 0 ? 0f : Vector3.Distance(p, prev) * 30f;
                    prev = p;
                }
                if (Clip("hold_idle")?.State?.clip is { } hold)
                    hold.SampleAnimation(_anim.gameObject, 0f);
                LeftSpeeds[clip] = v;
                Debug.Log($"ANGLER cast_prep left wrist on the rod: fastest {Mathf.Max(v):0.00} m/s at its own speed ({clip.name})");
            }
            c.LeftSpeed = v;
            // the left hand where the preparation ends (on the butt), in the clip's rod frame: GlideToButt's goal
            // (a hair before its end: sampled at the length itself the clip gave its first frame, the hand on the knob,
            // and the hand went there and jumped 260 mm as the stroke began, leftcast r66)
            clip.SampleAnimation(_anim.gameObject, Mathf.Max(c.Length - 1f / 120f, 0f));
            _prepEndWrist = _clipRod.InverseTransformPoint(_left.Hand.position);
            _prepEndElbow = _clipRod.InverseTransformPoint(_left.Lower.position);
            _prepEndTurn = Quaternion.Inverse(_clipRod.rotation) * _left.Hand.rotation;
            KeepFingers(_left, _prepEndFingers);
            _prepEndKnown = true;
            if (Clip("hold_idle")?.State?.clip is { } hold0)
                hold0.SampleAnimation(_anim.gameObject, 0f);
        }

        // ------------------------------------------------------------------ the left hand from the bail to the butt
        /// <summary>First person, once the bail is open: the left hand goes the shortest way to its grip on the butt, eased
        /// in and out over GlideSeconds, instead of the preparation clip's wide sweep up the rod and round (the user on the
        /// 0.22.6 frames: "039 zaczyna jakoś dziwnie rękę przesuwać, po otwarciu kabłąka w 038 ręka powinna smooth wrócić
        /// do wędki"). The path is straight in the rod's frame, so the distance to the grip only shrinks. FISHSIM_GLIDE=0:
        /// the clip's way.</summary>
        private static readonly bool GlideOn = System.Environment.GetEnvironmentVariable("FISHSIM_GLIDE") != "0";

        /// <summary>The way back's length (s): about 39 cm, at most 4 cm a 0.05 s frame with the smooth step's peak.</summary>
        private static readonly float GlideSeconds = Tune("FISHSIM_GLIDE_S", 0.8f);

        private bool _prepEndKnown, _glideOn;
        private Vector3 _prepEndWrist, _prepEndElbow, _glideFromWrist, _glideFromElbow;
        private Quaternion _prepEndTurn, _glideFromTurn;
        private float _glideT;
        private readonly List<Quaternion> _prepEndFingers = new(), _glideFromFingers = new(), _glideFingers = new();

        /// <summary>The left hand is on its way from the bail to the butt (GlideToButt).</summary>
        public bool Gliding => _glideOn;

        /// <summary>The left wrist's distance from its grip on the butt while gliding (mm).</summary>
        public float GlideLeftMm { get; private set; }

        private void GlideToButt(Transform g)
        {
            bool want = GlideOn && FirstPerson && _prepEndKnown && _left != null && _pose == Pose.CastPrep && _bailMet
                && Rod != null && Rod.BailOpen && _prepEndFingers.Count > 0;
            if (!want)
            {
                _glideOn = false;
                return;
            }
            if (!_glideOn)
            {
                _glideFromWrist = g.InverseTransformPoint(_left!.Hand.position);
                _glideFromElbow = g.InverseTransformPoint(_left.Lower.position);
                _glideFromTurn = Quaternion.Inverse(g.rotation) * _left.Hand.rotation;
                KeepFingers(_left, _glideFromFingers);
                _glideT = 0f;
                _glideOn = true;
            }
            _glideT += HandDt;
            float s = Mathf.SmoothStep(0f, 1f, Mathf.Clamp01(_glideT / GlideSeconds));
            var wrist = Vector3.Lerp(_glideFromWrist, _prepEndWrist, s);
            Reach(_left!, g.TransformPoint(wrist), g.rotation * Quaternion.Slerp(_glideFromTurn, _prepEndTurn, s),
                g.TransformPoint(Vector3.Lerp(_glideFromElbow, _prepEndElbow, s)));
            _glideFingers.Clear();
            for (int i = 0; i < _glideFromFingers.Count && i < _prepEndFingers.Count; i++)
                _glideFingers.Add(Quaternion.Slerp(_glideFromFingers[i], _prepEndFingers[i], s));
            RestoreFingers(_left!, _glideFingers);
            GlideLeftMm = Vector3.Distance(g.InverseTransformPoint(_left!.Hand.position), _prepEndWrist) * 1000f;
        }

        /// <summary>How fast the preparation plays at clip time <paramref name="t"/>: up to <paramref name="most"/> times its
        /// clip, never faster than the left wrist's <see cref="PrepHandMax"/> allows (from the next 0.1 s of the clip).</summary>
        private float PrepRate(float t, float most)
        {
            if (Clip("cast_prep")?.LeftSpeed is not { Length: > 0 } v)
                return t < PrepLeaveAt ? most : PrepSlowSpeed;
            int i = Mathf.Clamp(Mathf.FloorToInt(t * 30f), 0, v.Length - 1);
            float fastest = 0f;
            for (int k = i; k <= i + 3 && k < v.Length; k++)
                fastest = Mathf.Max(fastest, v[k]);
            return Mathf.Clamp(PrepHandMax / Mathf.Max(fastest, 1e-3f), 0.35f, most);
        }

        private float _onKnobEff = -1f;
        private int _onKnobFrame = -1;

        /// <summary>How much the left hand is on the knob: the clip's nearness to its knob, held off by the cast's latch,
        /// and never changing faster than OnKnobRate a second (the leftcast smoke on 0.22.3: from the nearness alone the
        /// hand left the pinch in one frame, 10 cm, as the clip's hand passed 7 cm in 0.05 s). Once a frame per body.</summary>
        private float Latched(float onKnob)
        {
            if (_onKnobFrame == Time.frameCount)
                return _onKnobEff;
            float want = Mathf.Min(onKnob, Mathf.SmoothStep(0f, 1f, _knobLatch));
            float dt = HandDt;
            _onKnobEff = _onKnobEff < 0f ? want : Mathf.MoveTowards(_onKnobEff, want, dt * OnKnobRate);
            _onKnobFrame = Time.frameCount;
            return _onKnobEff;
        }

        /// <summary>The most the on-the-knob blend changes a second.</summary>
        private const float OnKnobRate = 3.5f;

        /// <summary>The anglers by the water: hold, cast, retrieve, sometimes a fish, now and then the drag.</summary>
        private void AutoStep(float dt)
        {
            float R(float a, float b) => a + (float)_rng.NextDouble() * (b - a);
            _autoLeft -= dt;
            switch (_pose)
            {
                case Pose.Hold when _waiting:
                    // the float or the bottom rig out: a bite (a strike and the fight) or nothing (reeled in for a new cast)
                    if (_autoLeft <= 0f)
                    {
                        _waiting = false;
                        if (_autoFish == 1)
                        {
                            _autoFish = 2;
                            _autoLeft = R(8f, 14f);
                            Go(Pose.Strike, 0.08f);
                        }
                        else
                        {
                            _turnRate = R(0.8f, 1.5f);
                            _autoLeft = R(6f, 11f);
                            Go(Pose.Reel, 0.25f);
                        }
                    }
                    break;
                case Pose.Hold:
                    if (_autoLeft <= 0f)
                    {
                        if (_rng.NextDouble() < 0.12)
                            Go(_rng.NextDouble() < 0.5 ? Pose.DragTighten : Pose.DragLoosen, 0.25f);
                        else
                        {
                            _power = R(0.35f, 1f);
                            Go(Pose.CastPrep, 0.3f);
                        }
                    }
                    break;
                case Pose.CastPrep:
                    if (Clip("cast_prep") is not { } prepClip || _prepClip >= prepClip.Length - 0.05f)
                        Go(Pose.Cast, 0.12f);
                    break;
                case Pose.Cast:
                    if (_castStage == CastStage.Charge && _castU >= 1f)
                    {
                        LineIn = false;
                        _castStage = CastStage.Swing;
                        _castSpeed = 1f;
                        _castU = 0f;
                    }
                    break;
                case Pose.BailCloseCrank:
                    if (OneShotDone("bail_close_crank", 0.1f) && Fishes != Method.Spinning)
                    {
                        // the float or the feeder out: waited on (a bite now and then)
                        _waiting = true;
                        _autoLeft = R(20f, 55f);
                        _autoFish = _rng.NextDouble() < 0.35 ? 1 : 0;
                        Go(Pose.Hold, 0.3f);
                    }
                    else if (OneShotDone("bail_close_crank", 0.1f))
                    {
                        _turnRate = R(0.7f, 1.6f);
                        _autoLeft = R(8f, 18f);
                        _autoFish = _rng.NextDouble() < 0.3 ? 1 : 0;
                        Go(Pose.Reel, 0.25f);
                    }
                    break;
                case Pose.Reel:
                    if (_autoFish == 1 && _autoLeft < R(2f, 8f))
                    {
                        _autoFish = 2;
                        _autoLeft = R(8f, 14f);
                        Go(Pose.Strike, 0.08f);
                    }
                    else if (_autoLeft <= 0f)
                    {
                        _autoLeft = _autoFish == 2 ? 0f : R(3f, 8f);
                        if (_autoFish != 2)
                        {
                            _autoFish = 0;
                            LineIn = true;
                        }
                        Go(_autoFish == 2 ? Pose.Land : Pose.Hold, 0.3f);
                    }
                    else if (_autoFish == 2 && _rng.NextDouble() < dt * 0.25)
                        Go(Pose.FightPump, 0.25f);
                    break;
                case Pose.Strike:
                    if (OneShotDone("strike", 0.1f))
                        Go(Pose.FightHold, 0.2f);
                    break;
                case Pose.FightHold:
                    if (_autoLeft <= 0f)
                        Go(Pose.Land, 0.3f);
                    else if (_rng.NextDouble() < dt * 0.4)
                        Go(_rng.NextDouble() < 0.5 ? Pose.FightPump : Pose.Reel, 0.25f);
                    break;
                case Pose.FightPump:
                    if (OneShotDone("fight_pump", 0.1f))
                        Go(_autoLeft <= 0f ? Pose.Land : Pose.FightHold, 0.25f);
                    break;
                case Pose.Land:
                    if (OneShotDone("land_hand", 0.1f))
                    {
                        if (_autoFish == 2)
                            Landed?.Invoke(this);
                        LineIn = true;
                        _autoFish = 0;
                        _autoLeft = R(4f, 9f);
                        Go(Pose.Hold, 0.4f);
                    }
                    break;
                case Pose.DragTighten or Pose.DragLoosen:
                    if (OneShotDone(ClipOf(_pose), 0.1f))
                    {
                        _autoLeft = R(2f, 5f);
                        Go(Pose.Hold, 0.3f);
                    }
                    break;
            }
        }

        /// <summary>The clips, times and weights of the pose now.</summary>
        private void Evaluate(float dt)
        {
            if (_still is { } still)
            {
                // the smoke's turnaround: one clip at one time, no fades
                _t = still.T;
                _curN = 1;
                Set(0, Clip(still.Clip), still.T, 1f);
                Set(1, null, 0f, 0f);
                Set(2, null, 0f, 0f);
                _fade = 0f;
                Apply();
                return;
            }
            _t += dt;
            _curN = 1;
            Set(1, null, 0f, 0f);
            Set(2, null, 0f, 0f);
            switch (_pose)
            {
                case Pose.Hold:
                    // static: one frame of the clip (its breathing and the rod's sway left out)
                    Set(0, Clip("hold_idle" + StillSuffix) ?? Clip("hold_idle"), 0f, 1f);
                    break;
                case Pose.FightHold:
                    Set(0, Clip("fight_hold" + StillSuffix) ?? Clip("fight_hold"), 0f, 1f);
                    break;
                case Pose.Reel:
                    Set(0, Clip("reel_loop"), ReelTime(dt), 1f);
                    break;
                case Pose.Cast:
                    EvaluateCast(dt);
                    break;
                case Pose.CastPrep:
                    // the clip's hand waits by the knob (it leaves it at about 1 s of the clip) until the left hand has
                    // come off the game's knob onto the clip's path (the leftcast smoke on the round of 0.22.3: blended off
                    // while the clip's hand was already going, it jumped 9 cm in a 0.05 s frame)
                    float prepRate = PrepRate(_prepClip, Rod != null ? PrepSpeed : 1f);
                    if (_prepClip >= PrepLeaveAt && _onKnobEff > 0.02f)
                        prepRate = Mathf.Min(prepRate, 0.15f);
                    _prepClip += dt * prepRate;
                    Set(0, Clip("cast_prep"), _prepClip, 1f);
                    break;
                case Pose.FightPump when Rod != null:
                    // the lift held at its top while the right mouse button is down (Fishing: RMB in the fight)
                    var pump = Clip("fight_pump");
                    if (pump != null && pump.PumpTop > 0f && Rod.Lifting && _t >= pump.PumpTop)
                        _t = pump.PumpTop;
                    Set(0, pump, _t, 1f);
                    break;
                default:
                    Set(0, Clip(ClipOf(_pose)), _t, 1f);
                    break;
            }
            _fade = _fadeTime > 0f ? Mathf.Max(0f, _fade - dt / _fadeTime) : 0f;
            Apply();
        }

        private void EvaluateCast(float dt)
        {
            // the overhead casts of 35, 70 and 100 % blended by the power
            var p35 = Clip("cast_overhead_p35");
            var p70 = Clip("cast_overhead_p70");
            var p100 = Clip("cast_overhead_p100");
            float w35 = 0f, w70 = 0f, w100 = 0f;
            if (_power <= 0.35f) w35 = 1f;
            else if (_power <= 0.7f) { w70 = (_power - 0.35f) / 0.35f; w35 = 1f - w70; }
            else { w100 = (_power - 0.7f) / 0.3f; w70 = 1f - w100; }
            switch (_castStage)
            {
                case CastStage.Charge:
                    // back to the top in half a second (the game's rod goes back as the power builds)
                    _castU = Fishing.CoreAnimations && Rod != null && Rod.State == RodState.Charging && Rod.Aiming
                        ? Mathf.MoveTowards(_castU, Rod.CastPower * (FirstPerson ? FpChargeReach : 1f), dt / 0.15f)     // with the power bar (eased a little)
                        : Mathf.Min(1f, _castU + dt / 0.5f);
                    break;
                case CastStage.Swing:
                    _castU += dt * _castSpeed;
                    break;
                case CastStage.Follow:
                    // (meshy cast v07) after the release the clip's rate eases from the swing's speed-up back to 1x over
                    // FollowEase s instead of dropping there in one frame
                    _followT += dt;
                    _castU += dt * Mathf.Lerp(_castSpeed, 1f, Mathf.SmoothStep(0f, 1f, _followT / FollowEase));
                    break;
            }
            float Time(ClipInfo? c)
            {
                if (c == null)
                    return 0f;
                float back = c.Back > 0f ? c.Back : 0.67f, release = c.Release > back ? c.Release : back + 0.54f;
                return _castStage switch
                {
                    CastStage.Charge => back * Mathf.SmoothStep(0f, 1f, _castU),
                    CastStage.Swing => back + _castU,
                    _ => release + _castU,
                };
            }
            if (_castStage == CastStage.Swing && p70 != null && Time(p70) >= (p70.Release > 0f ? p70.Release : 1.24f))
            {
                // (the stroke's overshoot past the release carries on: a reset to 0 stepped the clip back a frame)
                float over = Time(p70) - (p70.Release > 0f ? p70.Release : 1.24f);
                _castStage = CastStage.Follow;
                _castU = Mathf.Max(0f, over);
                _followT = 0f;
            }
            Set(0, p35, Time(p35), w35);
            Set(1, p70, Time(p70), w70);
            Set(2, p100, Time(p100), w100);
            _curN = 3;
            // the follow-through ends in the hold (the angler) or the bail's closing (Follow does it from the rod)
            if (_castStage == CastStage.Follow && p70 != null && Time(p70) >= p70.Length - 0.05f)
                Go(Auto || (Rod != null && Rod.State is RodState.Waiting or RodState.Nibble or RodState.Bite && !Rod.Reeling)
                    ? Pose.BailCloseCrank : Pose.Hold, 0.2f);
        }

        /// <summary>(meshy cast v07) Seconds after the release over which the cast clip's rate eases back to its own.</summary>
        private const float FollowEase = 0.3f;

        private float _followT;

        /// <summary>
        /// The reel clip's time: where its knob stands where the game's knob stands (the same angle about the crank's
        /// axis in the rod's frame), the turn nearest the last time; the anglers by the water turn at their own rate.
        /// </summary>
        private float ReelTime(float dt)
        {
            var c = Clip("reel_loop");
            if (c == null)
                return _t;
            float tps = c.TurnsPerSecond > 0.01f ? c.TurnsPerSecond : 1f;
            if (Rod != null && Rod.Frame is { } g && Rod.CrankPivot is { } hub)
            {
                var v = g.InverseTransformPoint(Rod.GripLeft.position) - g.InverseTransformPoint(hub.position);
                float a = Mathf.Atan2(v.z, v.y);
                float turn = Mathf.Repeat((a - _clipKnobAngle0) * _clipKnobSign / (2f * Mathf.PI) + Rod.CrankLeadTurns, 1f);
                float t = (Mathf.Floor(_reelT * tps) + turn) / tps;
                if (t < _reelT - 0.5f / tps) t += 1f / tps;
                if (t > _reelT + 0.5f / tps) t -= 1f / tps;
                _reelT = Mathf.Repeat(t, c.Length);
            }
            else
            {
                _turns += dt * _turnRate;
                _reelT = Mathf.Repeat(_turns / tps, c.Length);
            }
            return _reelT;
        }

        private void Apply()
        {
            foreach (var c in _all)
            {
                float w = 0f, t = -1f;
                for (int i = 0; i < 3; i++)
                    if (_cur[i] == c)
                    {
                        w += _curW[i] * (1f - _fade);
                        t = _curT[i];
                    }
                for (int i = 0; i < 3; i++)
                    if (_prev[i] == c)
                    {
                        w += _prevW[i] * _fade;
                        if (t < 0f)
                            t = _prevT[i];
                    }
                var s = c.State;
                if (w <= 1e-4f)
                {
                    if (s.enabled)
                    {
                        s.enabled = false;
                        s.weight = 0f;
                    }
                    continue;
                }
                s.enabled = true;
                s.weight = w;
                s.time = t;
            }
        }

        // Restore the clip's shoulder offsets before animation sampling. Only
        // the first-person arm bones move into view space at the end of IK.
        private struct ViewArm
        {
            private Transform? _bone;
            private Vector3 _position;
            private Quaternion _rotation;
            public void Restore()
            {
                if (_bone == null) return;
                _bone.SetLocalPositionAndRotation(_position, _rotation);
                _bone = null;
            }
            public void Place(Arm? arm, Vector3 origin, Vector3 eye, Quaternion turn)
            {
                if (arm == null) return;
                _bone = arm.Upper;
                _position = _bone.localPosition;
                _rotation = _bone.localRotation;
                _bone.SetPositionAndRotation(eye + turn * (_bone.position - origin), turn * _bone.rotation);
            }
        }
        private ViewArm _viewLeft, _viewRight;
        private Vector3 _stanceCentre, _viewModelAt;
        private Quaternion _viewModelTurn, _stanceTurn = Quaternion.identity;
        private bool _stanceShown, _stanceKnown;
        private Quaternion _bootL, _bootR, _thighL, _thighR;

        private void AlignBoot(Arm? leg, Transform? ball, float weight, float outward)
        {
            if (leg == null || ball == null) return;
            var foot = leg.Hand;
            // Swivel the knee about the hip-to-ankle axis without sliding the boot.
            var axis = (foot.position - leg.Upper.position).normalized;
            var knee = Vector3.ProjectOnPlane(leg.Lower.position - leg.Upper.position, axis);
            var heading = Quaternion.AngleAxis(outward, Vector3.up) * transform.forward;
            if (knee.sqrMagnitude > .0001f)
            {
                var boot = foot.rotation;
                float swivel = Vector3.SignedAngle(knee, Vector3.ProjectOnPlane(heading, axis), axis);
                leg.Upper.rotation = Quaternion.AngleAxis(swivel * weight, axis) * leg.Upper.rotation;
                foot.rotation = boot;
            }
            var along = Vector3.ProjectOnPlane(ball.position - foot.position, Vector3.up);
            float correction = Vector3.SignedAngle(along, heading, Vector3.up);
            foot.rotation = Quaternion.AngleAxis(Mathf.Clamp(correction, -44f, 44f) * weight, Vector3.up) * foot.rotation;
        }
        private Vector3 _knobInHand;
        private bool _pinchAnchor;
        internal float ViewContactError { get; private set; }

        private void Update()
        {
            _viewLeft.Restore();
            _viewRight.Restore();
            if (_stanceShown)
            {
                _model.SetLocalPositionAndRotation(_viewModelAt, _viewModelTurn);
                if (_legL != null) { _legL.Upper.localRotation = _thighL; _legL.Hand.localRotation = _bootL; }
                if (_legR != null) { _legR.Upper.localRotation = _thighR; _legR.Hand.localRotation = _bootR; }
                _stanceShown = false;
            }
            bool npc = Auto && Rod == null && !FirstPerson && this != PlayerWorld;
            if (npc)
            {
                NpcWatch.Restart();
                if (_npcFrameSeen != Time.frameCount)
                {
                    _npcFrameSeen = Time.frameCount;
                    NpcFrames++;
                }
                if (Camera.main is { } cam)
                    _camDistance = Vector3.Distance(cam.transform.position, transform.position);
                if (_anim != null)
                    _anim.enabled = _camDistance < NpcStillAt;
            }
            UpdateBody();
            FirstPersonCast();
            if (npc)
                NpcMs += NpcWatch.Elapsed.TotalMilliseconds;
        }

        private void UpdateBody()
        {
            float dt = HandDt;
            if (Rod != null)
            {
                Follow(Rod, dt);
                if (Rod.State == RodState.Charging && _pose == Pose.Cast && _castStage == CastStage.Charge)
                    _power = Mathf.Clamp01(Mathf.Max(Rod.CastPower, 0.35f));
            }
            else if (Auto)
                AutoStep(dt);
            Evaluate(dt);
            StepKnobLatch(dt);
            if (Rod != null)
            {
                // the hands for the rod: the bail opens when the left index meets it, the stroke waits for the butt
                bool prep = _pose == Pose.CastPrep;
                // the bail opens when the left index meets it (BailReach tells the rod at once; this keeps it told), by the
                // body the player sees (BailAuthority)
                bool touched = BailAuthority && (prep && _bailMet || _pose == Pose.Cast);
                bool preparing = prep && Rod.State == RodState.Charging && Clip("cast_prep") is { } pc && _prepClip < pc.Length - 0.05f;
                Rod.NoteHands(touched, preparing);
            }
        }

        // ------------------------------------------------------------------ the world body's legs: walking

        /// <summary>The legs the walk moves (the villagers' skeleton: the angler's rest turns are the same bone for bone).</summary>
        private static readonly string[] GaitBones = { "thigh_l", "calf_l", "foot_l", "ball_l", "thigh_r", "calf_r", "foot_r", "ball_r",
            "upperarm_l", "lowerarm_l", "hand_l", "upperarm_r" };

        /// <summary>How much of the walk each of <see cref="GaitBones"/> takes: the legs and the free left arm all of it, the
        /// right arm (the rod in its hand, the tip up ahead) a little sway.</summary>
        private static readonly float[] GaitShare = { 1f, 1f, 1f, 1f, 1f, 1f, 1f, 1f, 1f, 1f, 1f, 0.18f };

        /// <summary>The villagers' walk covers this many metres a second played at its own speed (People: 1.15 m/s).</summary>
        private const float WalkClipSpeed = 1.15f;

        private GameObject? _gaitProbe;
        private AnimationClip? _walk;
        private Transform[]? _gaitFrom, _gaitTo;
        private Transform? _gaitPelvisFrom, _gaitPelvisTo;
        private Vector3 _gaitPelvisRest, _gaitLast;
        private float _gaitPhase, _gaitWeight, _gaitTried = -1f;
        private bool _gaitPlaced;

        /// <summary>The share of the walk now on the legs (0 standing, 1 walking): the smoke's step check.</summary>
        public float GaitWeight => _gaitWeight;

        /// <summary>The walk's phase (s into the villagers' Walk_Loop).</summary>
        public float GaitPhase => _gaitPhase;

        /// <summary>
        /// The player's world body walking (the user's play test of version 0.22: in third person W, S, A and Shift slid the
        /// angler along with stiff legs). The fishing clips stand; while the eyes move over the ground, the legs (thighs,
        /// calves, feet, toes) take the villagers' Walk_Loop (characters/anims_male or _female: the same skeleton and rest
        /// turns), at the pace of the steps, backwards when walking back, eased in and out; the pelvis takes its bob. The
        /// arms keep the rod as the clip holds it.
        /// </summary>
        private void Gait(float dt)
        {
            if (_viewCamera == null || dt <= 0f)
                return;
            var at = _viewCamera.transform.position;
            var v = (at - _gaitLast) / dt;
            _gaitLast = at;
            v.y = 0f;
            if (!_gaitPlaced || v.sqrMagnitude > 100f)
            {
                // the first frame and a teleport (a map change, the boat): no step
                _gaitPlaced = true;
                v = Vector3.zero;
            }
            float speed = v.magnitude;
            _gaitWeight = Mathf.MoveTowards(_gaitWeight, speed > 0.25f ? 1f : 0f, dt * 4f);
            if (_gaitWeight <= 0f || !GaitReady())
            {
                if (_gaitBobbed && _gaitPelvisTo != null && _gaitPelvisTo.localPosition == _gaitPelvisWrote)
                    _gaitPelvisTo.localPosition -= _gaitBob;
                _gaitBobbed = false;
                return;
            }
            float ahead = Vector3.Dot(v, transform.forward);
            float rate = Mathf.Clamp(speed / WalkClipSpeed, 0.7f, 2.4f) * (ahead < -0.3f * speed ? -1f : 1f);
            _gaitPhase = Mathf.Repeat(_gaitPhase + dt * rate, _walk!.length);
            _walk.SampleAnimation(_gaitProbe!, _gaitPhase);
            // the arms walk only in the hold (the cast, the reel and the fight keep both hands on the gear)
            float arms = _pose == Pose.Hold ? _gaitWeight : 0f;
            for (int i = 0; i < _gaitTo!.Length; i++)
                if (_gaitTo[i] != null && _gaitFrom![i] != null)
                    _gaitTo[i].localRotation = Quaternion.Slerp(_gaitTo[i].localRotation, _gaitFrom[i].localRotation,
                        (i < 8 ? _gaitWeight : arms) * GaitShare[i]);
            if (_gaitPelvisFrom != null && _gaitPelvisTo != null)
            {
                // the clip's pelvis this frame (last frame's bob taken off again if no clip wrote it since)
                var now = _gaitPelvisTo.localPosition;
                var baseAt = _gaitBobbed && now == _gaitPelvisWrote ? now - _gaitBob : now;
                _gaitBob = (_gaitPelvisFrom.localPosition - _gaitPelvisRest) * (1.05f * _gaitWeight);
                _gaitPelvisWrote = baseAt + _gaitBob;
                _gaitPelvisTo.localPosition = _gaitPelvisWrote;
                _gaitBobbed = true;
            }
        }

        private Vector3 _gaitBob, _gaitPelvisWrote;
        private bool _gaitBobbed;

        // the rod in the right hand: its place from the hand, taken once from the still hold
        private Matrix4x4 _rodFromHand;
        private Vector3 _gripLocal;
        private bool _rodHeld;
        private float _rodInHand;

        /// <summary>How far the rod's handle is from the right hand (mm) where the hand holds it: the smoke's check that the
        /// rod goes with the hand while walking (-1: not measured yet).</summary>
        public float RodGripGapMm { get; private set; } = -1f;

        /// <summary>
        /// The world body's rod goes with its right hand in the hold (the user on 0.22: walking in third person the rod
        /// stood still while the hands moved, the clip keying the rod and the arms apart): where the hand holds it in the
        /// still hold, taken once, and the rod put there from the hand every frame of the hold (eased in and out of the
        /// other poses, whose clips keep it).
        /// </summary>
        private void HoldRodInHand()
        {
            if (_right == null)
                return;
            var hand = _right.Hand;
            float dt = HandDt;
            if (!_rodHeld && AtRest)
            {
                _rodFromHand = hand.worldToLocalMatrix * _clipRod.localToWorldMatrix;
                _gripLocal = _clipRod.InverseTransformPoint(hand.position);
                _rodHeld = true;
            }
            if (!_rodHeld)
                return;
            // in every pose and every blend between them (the user on 0.22.1: the hand holding the rod is to stay still on
            // it in every animation; the clips all hold it the same way, 0.0 mm and 0.0 deg from the hold's grip, but
            // blending two clips mixed the arm's bones and the rod's own keys apart, and the hand slid on the handle)
            _rodInHand = Mathf.MoveTowards(_rodInHand, 1f, dt / 0.25f);
            if (_rodInHand > 0f)
            {
                var m = hand.localToWorldMatrix * _rodFromHand;
                var pos = m.GetColumn(3);
                var rot = Quaternion.LookRotation(m.GetColumn(2), m.GetColumn(1));
                float k = Mathf.SmoothStep(0f, 1f, _rodInHand);
                _clipRod.SetPositionAndRotation(Vector3.Lerp(_clipRod.position, pos, k), Quaternion.Slerp(_clipRod.rotation, rot, k));
            }
            RodGripGapMm = Vector3.Distance(_clipRod.TransformPoint(_gripLocal), hand.position) * 1000f;
        }

        private bool GaitReady()
        {
            if (_walk != null)
                return true;
            if (_gaitTried >= 0f && Time.unscaledTime - _gaitTried < 2f)
                return false;
            _gaitTried = Time.unscaledTime;
            string id = Female ? "characters/anims_female" : "characters/anims_male";
            if (!ModelLibrary.Settled(id))
            {
                ModelLibrary.Start(id);
                return false;
            }
            var probe = ModelLibrary.Spawn(id, transform);
            if (probe == null)
                return false;
            probe.name = "GaitProbe";
            foreach (var r in probe.GetComponentsInChildren<Renderer>(true))
                r.enabled = false;
            var anim = probe.GetComponentInChildren<Animation>(true);
            AnimationClip? walk = null;
            if (anim != null)
            {
                anim.enabled = false;
                foreach (AnimationState st in anim)
                    if (st.clip != null && st.clip.name.Contains("Walk_Loop") && !st.clip.name.Contains("Carry"))
                        walk = st.clip;
            }
            if (anim == null || walk == null)
            {
                Destroy(probe);
                return false;
            }
            _gaitFrom = new Transform[GaitBones.Length];
            _gaitTo = new Transform[GaitBones.Length];
            for (int i = 0; i < GaitBones.Length; i++)
            {
                _gaitFrom[i] = ModelLibrary.Find(probe.transform, GaitBones[i])!;
                _gaitTo[i] = ModelLibrary.Find(_model, GaitBones[i])!;
            }
            _gaitPelvisFrom = ModelLibrary.Find(probe.transform, "pelvis");
            _gaitPelvisTo = ModelLibrary.Find(_model, "pelvis");
            _gaitPelvisRest = _gaitPelvisFrom != null ? _gaitPelvisFrom.localPosition : Vector3.zero;
            _gaitProbe = anim.gameObject;
            _walk = walk;
            Debug.Log($"ANGLER gait: {walk.name} {walk.length:0.00} s from {id}, legs {System.Array.FindAll(_gaitTo, t => t != null).Length}/{GaitBones.Length}");
            return true;
        }

        // ------------------------------------------------------------------ first person: the hands on the game's rod

        private void RelaxArms()
        {
            void Lower(Arm? arm, float side)
            {
                if (arm == null) return;
                Vector3 down = Vector3.down + transform.right * (.12f * side);
                arm.Upper.rotation = Quaternion.FromToRotation(arm.Lower.position - arm.Upper.position,
                    down - transform.forward * .12f) * arm.Upper.rotation;
                arm.Lower.rotation = Quaternion.FromToRotation(arm.Hand.position - arm.Lower.position,
                    down + transform.forward * .25f) * arm.Lower.rotation;
            }
            Lower(_left,-1);
            Lower(_right,1);
        }

        private void LateUpdate()
        {
            if (!FirstPerson)
            {
                if (this == PlayerWorld && Rod != null && _viewCamera != null)
                {
                    // the player's world body: shown with the game's rod (not while a tool or empty hands are out), its eyes
                    // under the camera as the first-person body's (level, the feet stay on the ground)
                    bool showWorld = (Rod.RodVisible || Rod.HandsEmpty) && GripArms.ShowAngler;
                    if (_model.gameObject.activeSelf != showWorld)
                        _model.gameObject.SetActive(showWorld);
                    if (!showWorld)
                        return;
                    var eyesW = _neck.position + transform.rotation * new Vector3(0f, 0.12f, 0.09f);
                    _player ??= _viewCamera.GetComponentInParent<Player>();
                    var lookW = _player != null ? _player.transform.TransformVector(_player.LookShift) : Vector3.zero;
                    var shiftW = _viewCamera.transform.position - lookW - transform.forward * EyeBack - eyesW;
                    shiftW.y = 0f;
                    _model.position += shiftW;
                    Gait(Mathf.Min(Time.deltaTime, 0.1f));
                    FeetOnGround(Mathf.Min(Time.deltaTime, 0.1f));
                    if (_clipRod.gameObject.activeSelf == Rod.HandsEmpty) _clipRod.gameObject.SetActive(!Rod.HandsEmpty);
                    if (Rod.HandsEmpty) { RelaxArms(); return; }
                    HoldRodInHand();
                }
                bool npc = Auto && Rod == null && this != PlayerWorld;
                if (npc)
                {
                    if (!_anim.enabled)
                        return;
                    NpcWatch.Restart();
                    FeetOnGround(Mathf.Min(Time.deltaTime, 0.1f));
                }
                HoldBail();
                if (!NpcSkipsGrip)
                    GripNpc();
                Trace();
                if (npc)
                    NpcMs += NpcWatch.Elapsed.TotalMilliseconds;
                return;
            }
            if (Rod == null || _camera == null)
                return;
            bool show = (Rod.RodVisible || Rod.HandsEmpty) && GripArms.ShowAngler;
            _model.gameObject.SetActive(show);
            if (!show)
                return;
            // the head hidden (the camera is inside it); its scale is never keyed by the clips
            _head.localScale = Vector3.one * (HideHead ? 0.001f : 1f);
            foreach (var r in _headParts)
                r.enabled = !HideHead;
            // last frame's reach top-up undone first (see the right hand's grip)
            _model.position -= _gripMiss;
            _gripMiss = Vector3.zero;
            // the body under the eyes: the eyes (12 cm over the neck joint, 9 cm ahead) 6 cm behind the camera
            var eyes = _neck.position + transform.rotation * new Vector3(0f, 0.12f, 0.09f);
            // looking down the camera goes forward and down round the neck (Player.LookShift): the body stands where it
            // would looking ahead, then leans from the hips and bends its neck as the player's look does
            _player ??= _camera.GetComponentInParent<Player>();
            var look = _player != null ? _player.transform.TransformVector(_player.LookShift) : Vector3.zero;
            var want = _camera.transform.position - look - transform.forward * EyeBack;
            var shift = want - eyes;
            shift.y = 0f;
            _model.position += shift;
            FeetOnGround(Mathf.Min(Time.deltaTime, 0.1f));
            if (Rod.HandsEmpty) { RelaxArms(); return; }
            if (Rod.Frame is not { } g || Rod.RodRoot is not { } root)
                return;
            // Solve at a constant view pitch. The legs stay with the planted
            // pelvis even when the camera is looking vertically up or down.
            var planted = _model.position;
            var cam = _camera.transform;
            var eye = cam.position - look;
            var carry = cam.rotation * Rod.ViewCarry;
            var viewOrigin = cam.position + carry;
            var viewFrame = transform.rotation * Quaternion.Euler(22f, 0f, 0f);
            var toView = cam.rotation * Quaternion.Inverse(viewFrame);
            var toSolve = Quaternion.Inverse(toView);
            Vector3 InSolve(Vector3 p) => eye + toSolve * (p - viewOrigin);
            var localAt = root.localPosition;
            var localTurn = root.localRotation;
            try
            {
                root.SetPositionAndRotation(InSolve(root.position), toSolve * root.rotation);
                SolveViewHands(g, eye, viewFrame, toView, cam.position);
            }
            finally
            {
                root.SetLocalPositionAndRotation(localAt, localTurn);
            }
            // Keep the stance under the camera, with the waist below the
            // near edge. The arm solve must not translate the boots.
            var solveAt = _model.position;
            _model.position = planted;
            _viewModelAt = _model.localPosition;
            _viewModelTurn = _model.localRotation;
            if (_legL != null) { _thighL = _legL.Upper.localRotation; _bootL = _legL.Hand.localRotation; }
            if (_legR != null) { _thighR = _legR.Upper.localRotation; _bootR = _legR.Hand.localRotation; }
            _stanceShown = true;
            float pitch = Mathf.DeltaAngle(0f, cam.localEulerAngles.x);
            float down = Mathf.SmoothStep(0f, 1f, (pitch - 38f) / (Player.BootsPitch - 38f));
            var legsTurn = Quaternion.Slerp(Quaternion.identity, _stanceTurn, down);
            if (_stanceKnown && down > 0f)
            {
                // Lean the invisible hips back around the ankles, keeping the
                // bent knees below the bottom edge even during a hard pull.
                legsTurn = Quaternion.AngleAxis(-15f * down, transform.right) * legsTurn;
                var pivot = _model.TransformPoint(_stanceCentre);
                _model.rotation = legsTurn * _model.rotation;
                _model.position += pivot - _model.TransformPoint(_stanceCentre);
                AlignBoot(_legL, _ballL, down, -16f);
                AlignBoot(_legR, _ballR, down, 13f);
                var feet = _model.TransformPoint(_stanceCentre);
                var desired = cam.position - transform.forward * .445f;
                _model.position += Vector3.ProjectOnPlane(desired - feet, Vector3.up) * down;
            }
            var origin = _model.position + legsTurn * (eye - solveAt);
            var armTurn = toView * Quaternion.Inverse(legsTurn);
            _gripMiss = Vector3.zero;
            _viewLeft.Place(_left, origin, viewOrigin, armTurn);
            _viewRight.Place(_right, origin, viewOrigin, armTurn);
            SleeveStep = _right != null ? _rightSleeve.Place(_right, cam.rotation, HandDt,
                .78f * (1f - Mathf.SmoothStep(0f, 1f, (-Rod.ArmLiftShown - 22f) / 45f))) : 0f;
            if (_left != null)
                SleeveStep = Mathf.Max(SleeveStep, _leftSleeve.Place(_left, cam.rotation, HandDt));
            ViewContactError = -1f;
            if (_left != null && _pinchAnchor && Rod.State != RodState.Charging && (LeftOnKnob || Rod.State == RodState.Flying && _buttBlend > 0f))
            {
                // Swing the shoulder outside the frame to compensate for the
                // wrist limiter, preserving the contact measured by PinchKnob.
                var offset = Rod.GripLeft.position - _left.Hand.TransformPoint(_knobInHand);
                _left.Upper.position += offset * (1f - Mathf.SmoothStep(0f, 1f, _buttBlend / .44f));
                _indexKnob = _left.Index != null ? Vector3.Distance(_left.Index.position, Rod.GripLeft.position) * 1000f : -1f;
                _thumbKnob = _left.Thumb != null ? Vector3.Distance(_left.Thumb.position, Rod.GripLeft.position) * 1000f : -1f;
                if (_buttBlend <= 0f && LeftOnKnob)
                    ViewContactError = Vector3.Distance(_left.Hand.TransformPoint(_knobInHand), Rod.GripLeft.position) * 1000f;
            }
            Trace();
            if (Time.unscaledTime >= _logAt && SmokeLog)
            {
                _logAt = Time.unscaledTime + 1f;
                Debug.Log(Report());
            }
        }

        private void SolveViewHands(Transform g, Vector3 eye, Quaternion viewFrame, Quaternion toView, Vector3 cameraPosition)
        {
            if (Rod == null || _camera == null) return;
            Vector3 InView(Vector3 p) => cameraPosition + toView * (p - eye);
            Vector3 InSolve(Vector3 p) => eye + Quaternion.Inverse(toView) * (p - cameraPosition);
            // the clip's rod frame carried onto the game's: p -> G C^-1 p
            var c = _clipRod;
            var turn = g.rotation * Quaternion.Inverse(c.rotation);
            Vector3 Map(Vector3 p) => g.TransformPoint(c.InverseTransformPoint(p));
            var clipKnob = _clipCrank.TransformPoint(_knobLocal);
            var gameKnob = Rod.GripLeft.position;
            _gearOffset = Vector3.Distance(Map(clipKnob), gameKnob) * 1000f;
            // out of the right arm's reach (the game's framing holds the seat higher and further out than the clips):
            // the body steps up to 12 cm towards it, level, so the feet stay on the ground
            if (_right != null)
            {
                var target = Map(_right.Hand.position);
                float length = Vector3.Distance(_right.Upper.position, _right.Lower.position) + Vector3.Distance(_right.Lower.position, _right.Hand.position);
                var gap = target - _right.Upper.position;
                float excess = gap.magnitude - FirstPersonReach * length;
                var level = new Vector3(gap.x, 0f, gap.z);
                // the step eases at StepRate (m/s; a frame's time capped at 50 ms): taken whole each frame it switched
                // between none and 10 cm in one frame as the reach crossed its limit, and both hands jumped 6-7 cm against
                // the shoulders (the anatomy rules' D, game round 48: 2092 m/s^3 in the hold)
                float stepWant = 0f;
                if (excess > 0f && level.sqrMagnitude > 1e-6f)
                {
                    stepWant = Mathf.Min(excess / Mathf.Max(level.magnitude / gap.magnitude, 0.3f), MaxStep);
                    _stepDir = level.normalized;
                }
                _step = Mathf.MoveTowards(_step, stepWant, StepRate * Mathf.Clamp(Time.deltaTime, 0f, 0.05f));
                if (_step > 0f)
                    _model.position += _stepDir * _step;
            }
            if (_right != null)
            {
                var wrist = Map(_right.Hand.position);
                var rot = turn * _right.Hand.rotation;
                if (_right.Fingers.Length == 4)
                {
                    for (int i = 0; i < 4; i++)
                        _knuckles[i] = Map(_right.Fingers[i].Bones[0].position);
                    var foot = Rod.ReelFootPoint;
                    float radius = HandleRadiusOf(Rod.RodModelRoot, g, Vector3.Dot(_knuckles[1] - g.position, g.up));
                    float top = HandleTopOf(Rod.RodModelRoot, g, Vector3.Dot(foot - g.position, g.up), -(foot - g.position), radius);
                    (wrist, rot, var pole) = GripRight(_right, g.position, g.up, foot, radius, wrist, Map(_right.Lower.position), FirstPersonElbow, 0f,
                        FirstPersonElbowOut.x, FirstPersonElbowOut.y, FirstPersonSlantMax, FirstPersonRoll.x, FirstPersonRoll.y,
                        IsFemale && Rod.RodModelRoot != null ? ButtYOf(Rod.RodModelRoot, g) : float.NaN);
                    _restFor = AtRest ? _restFor + Time.deltaTime : 0f;
                    if (_gripTaken && _gripModel != Rod.RodModelRoot)
                        _gripTaken = false;
                    if (_gripTaken)
                    {
                        // the one grip, fixed on the rod: the hand and its fingers as they closed at rest, the arm reaching
                        // it from the shoulder (the rod and the hand move as one, the wrist, elbow and shoulder do the rest)
                        // the elbow's pole kept as it was when the grip was taken, in the body's frame (searched again each
                        // frame it swung the elbow and the sleeve trembled in the view's corner: the user on 0.22.1)
                        var gripAt = g.position + g.rotation * _gripWrist;
                        // the rod lifted (the cast, the strike, the pump) by the whole arm: the elbow where the game's rod
                        // turned the resting arm's (Fishing.ArmLift), so the wrist keeps its bend
                        Reach(_right, gripAt, g.rotation * _gripTurn, Rod.ArmElbowTarget is { } aim ? InSolve(aim) : _right.Upper.position + transform.rotation * _gripPole);
                        if (AtRest && _restFor > 0.4f)
                            Rod.SetArmRest(InView(_right.Upper.position), InView(_right.Lower.position), InView(_right.Hand.position));
                        RestoreFingers(_right);
                        // out of the arm's reach (the step eases in over frames): the body follows the few millimetres the
                        // hand falls short, so the hand never leaves its grip
                        var miss = gripAt - _right.Hand.position;
                        if (miss.sqrMagnitude > 1e-10f)
                        {
                            _model.position += miss;
                            _gripMiss = miss;
                        }
                    }
                    else
                    {
                        Reach(_right, wrist, rot, pole);
                        _stemSlide = StemSlide(_right, g.position, g.up, foot, radius);
                        Reach(_right, wrist + g.up * _stemSlide, rot, pole);
                        CloseOnHandle(_right, g.position, g.up, foot, radius, top);
                        if (_restFor > 0.4f)
                        {
                            var inv = Quaternion.Inverse(g.rotation);
                            _gripWrist = inv * (_right.Hand.position - g.position);
                            _gripTurn = inv * _right.Hand.rotation;
                            _gripPole = Quaternion.Inverse(transform.rotation) * (pole - _right.Upper.position);
                            KeepFingers(_right);
                            _gripModel = Rod.RodModelRoot;
                            _gripTaken = true;
                        }
                    }
                }
                else
                    // the elbow down and out (the clip's elbow carried up with the rod came up into the view)
                    Reach(_right, wrist, rot, Map(_right.Lower.position) + Vector3.down * ElbowDrop + transform.right * ElbowOut);
                if (Rod.RodModelRoot != null)
                    ClearButt(_right, Rod.RodModelRoot, g);
                EaseRightWrist(_right);
                // The live rod and line were placed together in Fishing.
                // A late rotation around the wrist tears the line off the rings.
                ClampWrist(_right, .64f);
                _rightToGrip = Vector3.Distance(_right.Hand.position, Rod.GripRight.position) * 1000f;
                RightWrist = WristAngles(_right);
            }
            if (_left != null)
            {
                // the clip's knob again: the body (and the clip's reel with it) may have stepped since
                clipKnob = _clipCrank.TransformPoint(_knobLocal);
                var clipWrist = _left.Hand.position;
                float d = Vector3.Distance(clipWrist, clipKnob);
                _leftD = d;
                Mark(1);
                // on the knob (as close as while cranking): the game's knob plus the clip's offset; away from it the frame map
                float onKnob = Latched(1f - Mathf.SmoothStep(0f, 1f, Mathf.InverseLerp(_leftPinch + 0.02f, _leftPinch + 0.09f, d)));
                // the hand holding the knob keeps it while the player reels (r29: at the end of the rest-to-reel crossfade
                // the clip's hand stood 9 cm off the clip's knob for a frame and the hand let go and jumped 35 mm)
                if (Fishing.CoreAnimations && Rod.State == RodState.Flying && _prepEndKnown) onKnob = 1f;
                if (Rod.State is (RodState.Fight or RodState.Waiting)
                    && _pose is (Pose.Hold or Pose.Reel or Pose.FightHold or Pose.FightPump or Pose.Strike))
                    onKnob = 1f;
                _leftHeldKnob = onKnob > 0.99f;
                var wrist = Vector3.Lerp(Map(clipWrist), gameKnob + turn * (clipWrist - clipKnob), onKnob);
                if (SmokeDiag)
                {
                    // the clip's hand about the clip's knob in the clip crank's frame, and the clip's hand turn there (smoke dumps)
                    _diagOff = _clipCrank.InverseTransformVector(clipWrist - clipKnob) * 1000f;
                    _diagTurn = (Quaternion.Inverse(_clipCrank.rotation) * _left.Hand.rotation).eulerAngles;
                }
                var rot = turn * _left.Hand.rotation;
                (wrist, rot) = Steady(ref _restLeft, g, gameKnob, wrist, rot, AtRest && onKnob > 0.99f, HandDt);
                bool leftSettled = _restLeft.Held && _restLeft.Blend >= 1f && AtRest && onKnob > 0.99f && _restFor > 0.6f;
                if (!leftSettled || Mathf.Abs(Rod.CrankAngle - _leftKeptCrank) > 1e-4f)
                {
                    if (_leftKept)
                        _leftReleased = 0f;
                    _leftKept = false;
                }
                if (_leftHeldKnob)
                    Mark(2);
                if (_leftKept && _left.Upper.parent is { } keptClavicle)
                {
                    keptClavicle.localRotation = _leftKeptClavicle;
                    _clavicleAfter = _leftKeptClavicle;
                    Reach(_left, g.TransformPoint(_leftKeptWrist), g.rotation * _leftKeptTurn, g.TransformPoint(_leftKeptElbow));
                    RestoreFingers(_left, _leftKeptFingers);
                    ClampWrist(_left, .64f);
                    _leftKeptHand = _left.Hand.localRotation;
                    _indexKnob = _left.Index != null ? Vector3.Distance(_left.Index.position, gameKnob) * 1000f : -1f;
                    LeftWrist = WristAngles(_left);
                    LeftOnKnob = true;
                    NoteArms();
                    _thumbKnob = _left.Thumb != null ? Vector3.Distance(_left.Thumb.position, gameKnob) * 1000f : -1f;
                    Mark(512);
                    goto leftDone;
                }
                var onPole = Rod.CrankPivot is { } crank0
                    ? KnobPole(_left, gameKnob, crank0.position, crank0.right)
                    : _left.Upper.position + transform.TransformDirection(LowElbowLeft);
                var pole = Vector3.Lerp(Map(_left.Lower.position) + Vector3.down * ElbowDrop - transform.right * 0.15f, onPole, onKnob);
                Reach(_left, wrist, rot, pole);
                if (Rod.CrankPivot is { } crankNow)
                    PinchKnob(_left, wrist, rot, pole, gameKnob, crankNow.position, crankNow.right, onKnob, KnobHalf,
                        SpinOf(crankNow), g.up, g.position - Rod.ReelFootPoint);
                if (onKnob > .99f && _leftReleased >= ReleaseEase)
                {
                    _knobInHand = _left.Hand.InverseTransformPoint(gameKnob);
                    _pinchAnchor = true;
                }
                // off the knob the clip's hand is carried onto the game's rod, which in first person stands where the
                // frame lets it (a full charge 71 deg up where the clip's rod is 129 deg back): the hand kept the clip's
                // turn and the wrist bent 123 deg (smoke i); it is held within WristShare of its range
                ShoulderOnCrank(_left, gameKnob, Rod.CrankPivot != null ? Rod.CrankPivot.position : null, Rod.CrankPivot != null ? Rod.CrankPivot.right : default);
                EaseLeftWrist(_left, onKnob > 0.5f && d < _leftPinch + LeaveSlack);
                // out of the kept rest the hand turns from the kept pose to the solved one (r29: 13 deg in the first frame)
                if (_leftReleased < ReleaseEase)
                {
                    _leftReleased += HandDt;
                    _left.Hand.localRotation = Quaternion.Slerp(_leftKeptHand, _left.Hand.localRotation,
                        Mathf.SmoothStep(0f, 1f, Mathf.Clamp01(_leftReleased / ReleaseEase)));
                }
                _onKnobNow = onKnob;
                _indexKnob = _left.Index != null ? Vector3.Distance(_left.Index.position, gameKnob) * 1000f : -1f;
                LeftWrist = WristAngles(_left);
                LeftOnKnob = onKnob > 0.99f;
                NoteArms();
                _thumbKnob = _left.Thumb != null ? Vector3.Distance(_left.Thumb.position, gameKnob) * 1000f : -1f;
                if (leftSettled && !_leftKept && _left.Upper.parent is { } clavicleNow)
                {
                    _leftKeptWrist = g.InverseTransformPoint(_left.Hand.position);
                    _leftKeptTurn = Quaternion.Inverse(g.rotation) * _left.Hand.rotation;
                    _leftKeptElbow = g.InverseTransformPoint(_left.Lower.position);
                    _leftKeptClavicle = clavicleNow.localRotation;
                    _leftKeptCrank = Rod.CrankAngle;
                    KeepFingers(_left, _leftKeptFingers);
                    _leftKeptHand = _left.Hand.localRotation;
                    _leftKept = true;
                }
                BailReach(Rod.ReelModelRoot, g);
                GlideToButt(g);
                HoldButt(g, Rod.State is RodState.Flying or RodState.Charging);
                if (!LeftOnKnob)
                    EaseLeftWrist(_left, false);
                LeftOffButt();
                ClampWrist(_left, .64f);
                MetBailFinal();
            leftDone:;
            }
            if (_left != null)
            {
                ClearViewElbow(_left, _camera, eye, viewFrame);
                ClampWrist(_left, .64f);
            }
            // where the right wrist sits on the rod's grip, for the next frame's picture limit (ReelInView)
            if (FirstPerson && _right != null && Rod != null && Rod.GripRight != null)
            {
                _rightOnGrip = Rod.GripRight.InverseTransformPoint(_right.Hand.position);
                _rightOnGripKnown = true;
            }
            if (_left != null) LeftWrist = WristAngles(_left);

        }

        private bool _leftHeldKnob;
        private float _leftReleased = 1f;
        private Quaternion _leftKeptHand = Quaternion.identity;
        private const float ReleaseEase = 0.15f;
        private Player? _player;
        private Transform? _spine1;
        private bool _spineLooked;

        /// <summary>The body leans from the hips (spine_01) and bends its neck (neck_01) forward by the player's look down
        /// (deg), each about the body's own right axis at its joint.</summary>
        private void BendForLook(float lean, float neck)
        {
            if (!_spineLooked)
            {
                _spine1 = ModelLibrary.Find(_model, "spine_01");
                _spineLooked = true;
            }
            var right = transform.right;
            if (lean > 0.01f && _spine1 != null)
                _spine1.rotation = Quaternion.AngleAxis(lean, right) * _spine1.rotation;
            if (neck > 0.01f)
                _neck.rotation = Quaternion.AngleAxis(neck, right) * _neck.rotation;
        }

        /// <summary>The first-person head is shrunk away (false: shown, for the smoke's side views).</summary>
        public static bool HideHead = true;

        /// <summary>Prints the deviations every second (the smoke).</summary>
        public static bool SmokeLog;
        /// <summary>The smoke's dumps (any part): a few transforms a frame, no allocation.</summary>
        private static readonly bool SmokeDiag = System.Environment.GetEnvironmentVariable("FISHSIM_SMOKE") == "1";

        // ------------------------------------------------------------------ the elbow trace (the smoke)

        /// <summary>
        /// The smoke's elbow trace: every frame's arm joints in world space once the hands are placed (the first person's
        /// runtime grips, an angler's clips and their crossfades), written by <see cref="WriteTraces"/> as
        /// elbow_trace_fp.csv and elbow_trace_npc.csv, which tools/angler_factory/game_trace.py measures against the
        /// clips' own limits (the anatomy rules C and D, spec qa.motion).
        /// </summary>
        public static bool TraceFirstPerson;

        /// <summary>The one angler by the water whose frames the trace takes (null: none).</summary>
        public static AnglerMotion? TraceNpc;

        private static readonly string[] TraceNames =
            { "pelvis", "spine_03", "neck_01", "clavicle_l", "upperarm_l", "lowerarm_l", "hand_l", "clavicle_r", "upperarm_r", "lowerarm_r", "hand_r" };
        private Transform[]? _traceBones;
        private System.Text.StringBuilder? _trace;

        private void Trace()
        {
            if (FirstPerson || this == PlayerWorld ? !TraceFirstPerson : TraceNpc != this)
                return;
            if (_traceBones == null)
            {
                var bones = new Transform[TraceNames.Length];
                for (int i = 0; i < bones.Length; i++)
                {
                    var b = ModelLibrary.Find(_model, TraceNames[i]);
                    if (b == null)
                        return;
                    bones[i] = b;
                }
                _traceBones = bones;
                _trace = new System.Text.StringBuilder("t,frame,pose,clips");
                foreach (var n in TraceNames)
                    _trace.Append($",{n}_x,{n}_y,{n}_z");
                // the extended control (2026-12-12): the rod's frame (its origin and its axis towards the tip: the game's
                // rod in first person, the clip's rod node for an angler by the water), the camera and where the hands fall
                // on its screen (first person; 0..1 from the left and the bottom)
                _trace.Append(",spine_03_qx,spine_03_qy,spine_03_qz,spine_03_qw,rod_x,rod_y,rod_z,rodup_x,rodup_y,rodup_z,cam_x,cam_y,cam_z,hr_vx,hr_vy,hl_vx,hl_vy");
                // the gear's assembly (GearError): the reel on the rod, the crank, the knob and the bail on their pivots
                _trace.Append(",mount_mm,mount_deg,crank_mm,crank_deg,knob_mm,bail_mm,bail_deg");
                // the line's tip (the physics': Fishing's Tip, where the line leaves the rod) and the tip this body shows
                // (first person: the game rod model's tip ring; the world body: its own rod's), and the gap between (mm)
                _trace.Append(",tipp_x,tipp_y,tipp_z,tipv_x,tipv_y,tipv_z,tip_mm\n");
            }
            var sb = _trace!;
            var ci = System.Globalization.CultureInfo.InvariantCulture;
            sb.Append(Time.time.ToString("0.00000", ci)).Append(',').Append(Time.frameCount).Append(',').Append(_pose).Append(',');
            bool first = true;
            foreach (var c in _all)
                if (c.State.enabled && c.State.weight > 0.005f)
                {
                    sb.Append(first ? "" : "|").Append(c.Name).Append(':').Append(c.State.weight.ToString("0.000", ci))
                      .Append('@').Append(c.State.time.ToString("0.0000", ci));
                    first = false;
                }
            foreach (var b in _traceBones)
            {
                var p = b.position;
                sb.Append(',').Append(p.x.ToString("0.00000", ci)).Append(',').Append(p.y.ToString("0.00000", ci)).Append(',').Append(p.z.ToString("0.00000", ci));
            }
            var q = _traceBones[1].rotation;
            sb.Append(',').Append(q.x.ToString("0.00000", ci)).Append(',').Append(q.y.ToString("0.00000", ci)).Append(',')
              .Append(q.z.ToString("0.00000", ci)).Append(',').Append(q.w.ToString("0.00000", ci));
            var rodT = FirstPerson ? Rod?.Frame : _clipRod;
            void V3(Vector3 v) => sb.Append(',').Append(v.x.ToString("0.00000", ci)).Append(',').Append(v.y.ToString("0.00000", ci)).Append(',').Append(v.z.ToString("0.00000", ci));
            if (rodT != null)
            {
                V3(rodT.position);
                V3(rodT.up);
            }
            else
                sb.Append(",nan,nan,nan,nan,nan,nan");
            if (FirstPerson && _camera != null)
            {
                V3(_camera.transform.position);
                var vr = _camera.WorldToViewportPoint(_traceBones[10].position);
                var vl = _camera.WorldToViewportPoint(_traceBones[6].position);
                sb.Append(',').Append(vr.z > 0f ? vr.x.ToString("0.0000", ci) : "nan").Append(',').Append(vr.z > 0f ? vr.y.ToString("0.0000", ci) : "nan")
                  .Append(',').Append(vl.z > 0f ? vl.x.ToString("0.0000", ci) : "nan").Append(',').Append(vl.z > 0f ? vl.y.ToString("0.0000", ci) : "nan");
            }
            else
                sb.Append(",nan,nan,nan,nan,nan,nan,nan");
            if (GearNow() is { } gear)
            {
                var e = GearError(gear);
                foreach (var x in new[] { e.Mount, e.MountDeg, e.Crank, e.CrankDeg, e.Knob, e.Bail, e.BailDeg })
                    sb.Append(',').Append(float.IsNaN(x) ? "nan" : x.ToString("0.0000", ci));
            }
            else
                sb.Append(",nan,nan,nan,nan,nan,nan,nan");
            // the line's start as this body's cameras draw it: the game rod's tip in first person, the line carried onto
            // the world body's own tip for the other cameras (Fishing.ShowLineFor)
            var tipV = VisibleTip();
            var tipP = Rod == null ? (Vector3?)null : FirstPerson ? Rod.TipPoint
                : this == PlayerWorld && tipV is { } shown ? Rod.LineStartFor(shown) : null;
            if (tipP is { } tp)
                V3(tp);
            else
                sb.Append(",nan,nan,nan");
            if (tipV is { } tv)
                V3(tv);
            else
                sb.Append(",nan,nan,nan");
            sb.Append(',').Append(tipP is { } a && tipV is { } b2 ? (Vector3.Distance(a, b2) * 1000f).ToString("0.00", ci) : "nan");
            sb.Append('\n');
        }

        private Transform? _tipShown;

        /// <summary>The rod tip this body shows: a factory rod's RodTip, else the dressed tip ring (LineRingTip, else
        /// TipTop) of the game rod in first person (its frame: the model's sections hang on the game's joints), of its own
        /// rod (the clip's rod node with its model) otherwise; null without one.</summary>
        private Vector3? VisibleTip()
        {
            Transform? root = FirstPerson ? Rod?.Frame : _clipRod;
            if (root == null)
                return null;
            if (_tipShown == null || !_tipShown.IsChildOf(root) || !_tipShown.gameObject.activeInHierarchy)
                _tipShown = Shown(ModelLibrary.Find(root, "RodTip")) ?? Shown(ModelLibrary.Find(root, "LineRingTip"))
                    ?? Shown(ModelLibrary.Find(root, "TipTop"));
            return _tipShown != null ? _tipShown.position : null;

            static Transform? Shown(Transform? t) => t != null && t.gameObject.activeInHierarchy ? t : null;
        }

        /// <summary>Writes every traced body's frames into dir (elbow_trace_fp.csv, elbow_trace_npc.csv).</summary>
        public static void WriteTraces(string dir)
        {
            Directory.CreateDirectory(dir);
            foreach (var m in FindObjectsByType<AnglerMotion>(FindObjectsSortMode.None))
                if (m._trace != null && m._trace.Length > 0)
                {
                    var path = Path.Combine(dir, $"elbow_trace_{(m.FirstPerson ? "fp" : m == PlayerWorld ? "world" : "npc")}.csv");
                    File.WriteAllText(path, m._trace.ToString());
                    Debug.Log($"SMOKE angler elbow trace: {path}");
                }
        }

        private static void Reach(Arm arm, Vector3 wrist, Quaternion handRot, Vector3 pole)
        {
            var a = arm.Upper.position;
            float l1 = Vector3.Distance(a, arm.Lower.position), l2 = Vector3.Distance(arm.Lower.position, arm.Hand.position);
            var toTarget = wrist - a;
            float d = Mathf.Clamp(toTarget.magnitude, 0.02f, l1 + l2 - 0.002f);
            var dir = toTarget.normalized;
            float cos = Mathf.Clamp((l1 * l1 + d * d - l2 * l2) / (2f * l1 * d), -1f, 1f);
            float angle = Mathf.Acos(cos);
            var bendDir = Vector3.ProjectOnPlane(pole - a, dir);
            if (bendDir.sqrMagnitude < 1e-6f)
                bendDir = Vector3.ProjectOnPlane(Vector3.down, dir);
            bendDir.Normalize();
            var elbow = a + (dir * Mathf.Cos(angle) + bendDir * Mathf.Sin(angle)) * l1;
            arm.Upper.rotation = Quaternion.FromToRotation(arm.Lower.position - a, elbow - a) * arm.Upper.rotation;
            var reach = a + dir * d;
            arm.Lower.rotation = Quaternion.FromToRotation(arm.Hand.position - arm.Lower.position, reach - arm.Lower.position) * arm.Lower.rotation;
            arm.Hand.rotation = handRot;
            arm.Distance = toTarget.magnitude * 1000f;
            arm.Length = (l1 + l2) * 1000f;
            arm.Residual = Vector3.Distance(arm.Hand.position, wrist) * 1000f;
            arm.ResidualMax = Mathf.Max(arm.ResidualMax, arm.Residual);
        }

        // ------------------------------------------------------------------ the hands: the grip after the clips

        /// <summary>A finger: its bones 01, 02, 03 and the tip, and the first three's turns at rest (straight).</summary>
        private sealed class Finger
        {
            public readonly Transform[] Bones = new Transform[4];
            public readonly Quaternion[] Rest = new Quaternion[3];
            public readonly Quaternion[] Clip = new Quaternion[3];
            public readonly float[] Angle = new float[3];
            public bool Touch;
        }

        /// <summary>A capsule the fingers keep off: the handle, the reel's stem, the crank's knob and arm.</summary>
        private struct Solid
        {
            public Vector3 A, B;
            public float R, Share;

            public Solid(Vector3 a, Vector3 b, float r, float share = 1f)
            {
                A = a;
                B = b;
                R = r;
                Share = share;
            }

            public float Gap(Vector3 p)
            {
                var ab = B - A;
                float t = Mathf.Clamp01(Vector3.Dot(p - A, ab) / Mathf.Max(ab.sqrMagnitude, 1e-10f));
                return Vector3.Distance(p, A + ab * t) - R;
            }
        }

        /// <summary>Each joint's bend at a closed fist (deg): knuckle, middle joint, last joint.</summary>
        private static readonly float[] Flex = { 85f, 100f, 70f };

        /// <summary>A finger's half thickness by segment (m): the bones run through its middle.</summary>
        private static readonly float[] FingerRadius = { 0.0095f, 0.0085f, 0.0075f };

        /// <summary>The crank's knob: its radius and half length (m), as the game's reels have it (the NPC's factory knob is
        /// measured: <see cref="FitKnob"/>).</summary>
        private const float KnobRadius = 0.008f, KnobHalf = 0.011f;

        /// <summary>The right arm's elbow lowered by the body in every pose but the cast's (the clips raise it: the user
        /// picked the cast's frames as the elbow wanted), eased in and out.</summary>
        private float _elbowWeight = 1f;

        /// <summary>Where the right elbow is pulled (from the shoulder, in the body's axes): down by the body, a little
        /// out and forward, as in the cast's frames the user picked.</summary>

        /// <summary>The left elbow's pull while the hand is on the knob: the right's mirrored.</summary>
        /// <summary>How much the low-elbow terms weigh in first person: the game's framing holds the reel at the
        /// shoulder's height 42 cm ahead, so a low elbow bent the wrist 55 deg in the view; the elbow is out of it.</summary>
        private static float FirstPersonElbow = Tune("FISHSIM_FP_ELBOW_W", 0.8f);

        /// <summary>
        /// How far out from the shoulder the first-person right elbow goes (m, min and max): the user saw the forearm come
        /// up the middle of the view and cover the rod ("the arm should come from the right"), with the elbow held within
        /// 6 cm of the shoulder's line; out by 15-35 cm the forearm comes in from the lower right corner to the handle.
        /// </summary>
        private static Vector2 FirstPersonElbowOut = new(Tune("FISHSIM_FP_OUT_MIN", 0.15f), Tune("FISHSIM_FP_OUT_MAX", 0.35f));

        /// <summary>
        /// The first-person grip's slant of the handle across the palm may go up to this (deg; the NPC's search stops at
        /// 45). The real spinning grip (the palm on the handle's right side, the thumb on top, the knuckles along the
        /// handle) lies at 60-85: within 45 the forearm could only come from the left, up from under the chin over the rod
        /// (an offline copy of this search, 2026-12-10: the elbow 12-21 cm in at every seat depth and elbow weight); at
        /// 70 the forearm runs along the handle, so in the view it comes in from the lower right towards the rod's
        /// vanishing point (the user's drawing), the wrist straight. Tuned live: at 85 a stronger elbow pulled the slant to
        /// 88 and the fingers lay flat along the handle instead of round it; 72 keeps them wrapped under it (the search's
        /// last step lands at 75).
        /// </summary>
        private static float FirstPersonSlantMax = Tune("FISHSIM_FP_SLANT_MAX", 72f);

        /// <summary>The first-person grip's roll range about the handle (deg; 0 the palm on top, -90 on its right side):
        /// the right side only (with the whole range an elbow weight of 1.2 flipped the hand back on top, the forearm over
        /// the rod).</summary>
        private static Vector2 FirstPersonRoll = new(Tune("FISHSIM_FP_RHO_MIN", -150f), Tune("FISHSIM_FP_RHO_MAX", -40f));

        private static readonly Vector3 LowElbowLeft = new(-0.06f, -0.6f, 0.12f);

        private readonly Solid[] _solids = new Solid[4];
        private int _solidCount;
        private readonly Vector3[] _knuckles = new Vector3[4];
        private float _handleRadius = 0.0143f, _pinchIndex = -1f, _pinchThumb = -1f;
        private Renderer[]? _bodyRenderers;
        private static readonly Dictionary<(Transform, int), float> HandleRadii = new();

        /// <summary>The anglers by the water: the right hand on the handle with the elbow by the body, the left pinching
        /// the knob (both on the clips' own rod and the factory reel).</summary>
        /// <summary>FISHSIM_NPC_REGRIP=1: the NPC re-solves its hands on the gear even when the clips were made with it
        /// (to compare with the clips' own hands).</summary>
        private static readonly bool NpcRegrip = System.Environment.GetEnvironmentVariable("FISHSIM_NPC_REGRIP") == "1";

        /// <summary>The factory id of the reel the clips were made with (clips.json "reel" glb), else the bench reel.</summary>
        private static string ClipReelOf(JObject? clips)
        {
            string stem = Path.GetFileNameWithoutExtension((clips?["reel"]?.Value<string>("glb") ?? "").Replace('\\', '/'));
            string id = "factory/" + stem;
            return stem.Length > 0 && FactoryReel.FrameOf(id) != null ? id : BenchReelId;
        }

        /// <summary>Whether the clips' json names the rod and reel models <paramref name="rodId"/> and
        /// <paramref name="reelId"/> (their files' names: the rod's may carry a _lod suffix).</summary>
        private static bool SameGear(JObject? clips, string rodId, string reelId)
        {
            static string Stem(string? path) => path == null ? "" : Path.GetFileNameWithoutExtension(path.Replace('\\', '/'));
            string rod = Stem(clips?["rod"]?.Value<string>("glb")), reel = Stem(clips?["reel"]?.Value<string>("glb"));
            string wantRod = Stem(rodId), wantReel = Stem(reelId);
            bool same = rod.Length > 0 && reel.Length > 0 && (rod == wantRod || rod.StartsWith(wantRod + "_lod")) && reel == wantReel;
            Debug.Log($"ANGLER the clips were made with {rod} + {reel}; the NPC holds {wantRod} + {wantReel}: " +
                (same ? "the clips' own hands" : "the hands re-solved on the game's gear"));
            return same;
        }

        /// <summary>
        /// The crank is the game's state, not the clips' (Dostęp, 2026-12-14: it turns only while the player reels and
        /// always forwards; the hand follows the knob where it really is, the clips give only the arm's pose round it):
        /// the player's world body sets its clip's crank to the game reel's crank, turned with its rod (the same model and
        /// axis); bodies without the game's rod (the anglers by the water) keep their clips' crank, steadied.
        /// </summary>
        private void DriveClipCrank(float dt)
        {
            if (this == PlayerWorld && Rod != null && Rod.CrankPivot is { } gc && Rod.Frame is { } g && _clipCrank != _clipRod)
            {
                var rot = _clipRod.rotation * Quaternion.Inverse(g.rotation) * gc.rotation;
                // (only when it turns about the same axis: another reel model would put the knob elsewhere)
                if (Vector3.Angle(rot * Vector3.right, _clipCrank.right) < 20f)
                {
                    _clipCrank.rotation = rot;
                    _crankShownSet = false;
                    return;
                }
            }
            SteadyClipCrank(dt);
        }

        /// <summary>
        /// The clips' crank kept turning smoothly through a crossfade (view3 r28: from the fight's hold or the rest into
        /// reeling the two clips' crank angles were blended, and where they lay half a turn apart the blend swung the knob
        /// round the short way in one frame: the hand on it jumped 80 mm, the elbow 6 deg, 500 deg/s). The crank's angle
        /// about its own axis (measured against the reel) moves at most CrankStepMax a second; the clip's own angle is
        /// caught up at that pace.
        /// </summary>
        private void SteadyClipCrank(float dt)
        {
            if (_clipCrank == _clipRod || _clipCrank.parent is not { } reel)
                return;
            var axis = _clipCrank.right;
            var refDir = Vector3.ProjectOnPlane(reel.up, axis);
            if (refDir.sqrMagnitude < 1e-6f)
                refDir = Vector3.ProjectOnPlane(reel.forward, axis);
            float phi = Vector3.SignedAngle(refDir, Vector3.ProjectOnPlane(_clipCrank.up, axis), axis);
            if (!_crankShownSet || Time.frameCount - _crankShownFrame > 2)
            {
                _crankShown = phi;
                _crankShownSet = true;
            }
            else
                _crankShown += Mathf.Clamp(Mathf.DeltaAngle(_crankShown, phi), -CrankStepMax * dt, CrankStepMax * dt);
            _crankShownFrame = Time.frameCount;
            float off = Mathf.DeltaAngle(phi, _crankShown);
            if (Mathf.Abs(off) > 0.01f)
                _clipCrank.rotation = Quaternion.AngleAxis(off, axis) * _clipCrank.rotation;
        }

        /// <summary>The fastest the clips' crank turns (deg/s): the reeling clip's own 2-3 turns a second and more.</summary>
        private const float CrankStepMax = 1440f;
        private float _crankShown;
        private bool _crankShownSet;
        private int _crankShownFrame = -10;

        private void GripNpc()
        {
            if (_right == null || _right.Fingers.Length != 4)
                return;
            // only while seen (the clips pose the bones every frame: AlwaysAnimate)
            _bodyRenderers ??= System.Array.FindAll(GetComponentsInChildren<SkinnedMeshRenderer>(true), r => r.gameObject.name.StartsWith("Body"));
            bool seen = false;
            foreach (var r in _bodyRenderers)
                seen |= r.isVisible;
            if (!seen)
                return;
            float dt = HandDt;
            DriveClipCrank(dt);
            bool cast = _pose is Pose.CastPrep or Pose.Cast;
            _elbowWeight = Mathf.MoveTowards(_elbowWeight, cast ? 0f : 1f, dt * 3f);
            var o = _clipRod.position;
            var a = _clipRod.up;
            var foot = _clipReel != null ? _clipReel.position : o + a * 0.095f - _clipRod.forward * 0.09f;
            if (_clipGear && !NpcRegrip)
            {
                // the clips' own hands on the gear they were made with: re-solving the right grip here swung the elbow
                // forwards and up (swivel 300 deg, the elbow 190 mm ahead of the shoulder) where the clip keeps it by
                // the side (240 mm under, 110 ahead), the arms reaching out straight in the turnaround
                var up0 = -Vector3.ProjectOnPlane(foot - o, a).normalized;
                HandleView = (o + a * Vector3.Dot(foot - o, a), a, up0, _clipCrank.TransformPoint(_knobGrip), _clipCrank.right);
                var sh = _right.Upper.position;
                Vector3 Body(Vector3 v) => new Vector3(Vector3.Dot(v, transform.right), v.y, Vector3.Dot(v, transform.forward)) * 1000f;
                _wristRel = Body(_right.Hand.position - sh);
                _elbowRel = Body(_right.Lower.position - sh);
                _axisRise = Mathf.Asin(Mathf.Clamp(a.y, -1f, 1f)) * Mathf.Rad2Deg;
                _axisBody = Body(a) / 1000f;
                _downBody = Body(-up0) / 1000f;
                _wristFromClip = 0f;
                ClearButt(_right, _npcRod != null ? _npcRod : _clipRod, _clipRod);
                EaseRightWrist(_right);
                // the left hand's key pinch on the knob (the user's choice on 0.22.1) over the clip's own pinch
                if (_left != null && SpinOf(_crankPart) is { } spin0)
                {
                    var knob0 = _clipCrank.TransformPoint(_knobLocal);
                    float d0 = Vector3.Distance(_left.Hand.position, knob0);
                    float on0 = Latched(1f - Mathf.SmoothStep(0f, 1f, Mathf.InverseLerp(_leftPinch + 0.02f, _leftPinch + 0.09f, d0)));
                    var pole0 = Vector3.Lerp(_left.Lower.position, KnobPole(_left, spin0.CentreW, _clipCrank.position, _clipCrank.right), on0);
                    PinchKnob(_left, _left.Hand.position, _left.Hand.rotation, pole0, spin0.CentreW, _clipCrank.position, _clipCrank.right, on0, _knobHalf,
                        spin0, a, up0);
                    ShoulderOnCrank(_left, spin0.CentreW, _clipCrank.position, _clipCrank.right);
                    // (the world body's elbow down where its rules are broken: 58 deg out at rest, view3 r7)
EaseLeftWrist(_left, on0 > 0.5f && d0 < _leftPinch + LeaveSlack);
                    LeftWrist = WristAngles(_left);
                    RightWrist = WristAngles(_right);
                    LeftOnKnob = on0 > 0.99f;
                    BailReach(_clipReel, _clipRod);
                    HoldButt(_clipRod, Rod != null && Rod.State is RodState.Flying or RodState.Charging);
                    if (!LeftOnKnob)
                        EaseLeftWrist(_left, false);
                    LeftOffButt();
                    MetBailFinal();
                    NoteArms();
                }
                return;
            }
            var rod = _npcRod != null ? _npcRod : _clipRod;
            for (int i = 0; i < 4; i++)
                _knuckles[i] = _right.Fingers[i].Bones[0].position;
            float radius = HandleRadiusOf(rod, _clipRod, Vector3.Dot(_knuckles[1] - o, a));
            float top = HandleTopOf(rod, _clipRod, Vector3.Dot(foot - o, a), -(foot - o), radius);
            var (wrist, rot, pole) = GripRight(_right, o, a, foot, radius, _right.Hand.position, _right.Lower.position, _elbowWeight, 1f - _elbowWeight);
            Reach(_right, wrist, rot, pole);
            _stemSlide = StemSlide(_right, o, a, foot, radius);
            Reach(_right, wrist + a * _stemSlide, rot, pole);
            CloseOnHandle(_right, o, a, foot, radius, top);
            ClearButt(_right, rod, _clipRod);
            EaseRightWrist(_right);
            var up = -Vector3.ProjectOnPlane(foot - o, a).normalized;
            HandleView = (o + a * Vector3.Dot(foot - o, a), a, up, _clipCrank.TransformPoint(_knobGrip), _clipCrank.right);
            if (_left != null)
            {
                var knob = _clipCrank.TransformPoint(_knobLocal);
                var lw = _left.Hand.position;
                float d = Vector3.Distance(lw, knob);
                float onKnob = Latched(1f - Mathf.SmoothStep(0f, 1f, Mathf.InverseLerp(_leftPinch + 0.02f, _leftPinch + 0.09f, d)));
                var lpole = Vector3.Lerp(_left.Lower.position, KnobPole(_left, _clipCrank.TransformPoint(_knobGrip), _clipCrank.position, _clipCrank.right), onKnob);
                PinchKnob(_left, lw, _left.Hand.rotation, lpole, _clipCrank.TransformPoint(_knobGrip), _clipCrank.position, _clipCrank.right, onKnob, _knobHalf,
                    SpinOf(_crankPart), a, up);
                ShoulderOnCrank(_left, _clipCrank.TransformPoint(_knobGrip), _clipCrank.position, _clipCrank.right);
                // (the world body's elbow down where its rules are broken: 58 deg out at rest, view3 r7)
EaseLeftWrist(_left, onKnob > 0.5f && d < _leftPinch + LeaveSlack);
                LeftWrist = WristAngles(_left);
                LeftOnKnob = onKnob > 0.99f;
                BailReach(_clipReel, _clipRod);
                HoldButt(_clipRod, Rod != null && Rod.State is RodState.Flying or RodState.Charging);
                if (!LeftOnKnob)
                    EaseLeftWrist(_left, false);
                LeftOffButt();
                MetBailFinal();
                NoteArms();
            }
        }

        /// <summary>The NPC's handle and knob for the smoke's pictures: a point on the handle's axis by the reel's foot,
        /// the axis towards the tip, the side away from the reel, the knob and its axis.</summary>
        public (Vector3 At, Vector3 Axis, Vector3 Up, Vector3 Knob, Vector3 KnobAxis) HandleView { get; private set; }

        // the right hand's own frame in the hand bone's space (the knuckles' offsets do not animate): towards the middle
        // knuckle, the palm's normal, which way the index side lies of n x m, the hand's length, the middle and ring
        // knuckles' midpoint and the thumb's root
        private Vector3 _hM, _hN, _hMid, _hThumb;
        private float _hL, _hK;
        private bool _hReady, _gripSolved;
        // the grip's roll about the handle, its slant across the palm, the elbow's swivel (deg), and how it came out
        private float _l1, _l2;
        private float _rhoGoal, _gamGoal, _swGoal;
        private bool _seeking;

        /// <summary>The grip search's turns per second (deg): the handle roll, the slant across the palm and the elbow's
        /// swivel; the swivel's 90 deg/s stays under the anatomy rules' C2 (4 deg in a 1/30 s frame = 120 deg/s).</summary>
        private const float GripRollRate = 150f, GripSlantRate = 75f, GripSwivelRate = 90f;

        private float _rho, _gam, _sw, _gripCost, _flex, _dev, _elbowDrop, _elbowIn, _nextFull, _reachOver, _wristFromClip, _axisRise;
        private Vector3 _wristRel, _axisBody, _downBody, _elbowRel;
        // the grip's cost by term: wrist flexion, its sideways bend, the elbow, the thumb's side, out of reach, off the clip
        private readonly float[] _terms = new float[6];

        private struct GripCtx
        {
            public Vector3 O, A, Down, Side, Shoulder, ClipWrist, ClipElbow, Out;
            public float FootY, Radius, L1, L2, ElbowWeight, ClipWeight, OutMin, OutMax;
            /// <summary>The butt's end along the axis from <see cref="O"/> (m; NaN: not judged).</summary>
            public float ButtY;
        }

        private void HandFrame(Arm arm)
        {
            var h = arm.Hand;
            var inv = Quaternion.Inverse(h.rotation);
            var m = arm.Fingers[1].Bones[0].position - h.position;
            _hL = m.magnitude;
            m /= _hL;
            var n = Palm(arm);
            var k = arm.Fingers[0].Bones[0].position - arm.Fingers[3].Bones[0].position;
            _hK = Vector3.Dot(k, Vector3.Cross(n, m)) >= 0f ? 1f : -1f;
            _hM = inv * m;
            _hN = inv * n;
            _hMid = inv * ((arm.Fingers[1].Bones[0].position + arm.Fingers[2].Bones[0].position) * 0.5f - h.position);
            _hThumb = arm.ThumbFinger != null ? inv * (arm.ThumbFinger.Bones[0].position - h.position) : _hMid;
            _hReady = true;
        }

        /// <summary>
        /// The right hand on the handle as the user's drawing has it: the palm on the handle's outer top, the handle across
        /// the palm (from the heel of the hand to the index's knuckle, <paramref name="gamma"/> from the knuckle line), the
        /// thumb's side towards the tip, the four fingers wrapping the outer side and under, the reel's stem between the
        /// middle and ring fingers. <paramref name="rho"/> rolls the palm about the handle (0: facing straight down onto it,
        /// towards the body as it grows negative), <paramref name="swivel"/> turns the elbow about the shoulder-to-wrist
        /// line. Returns the wrist, the hand's rotation and the elbow's pole, and a cost: the wrist bent up or down (any
        /// degree), turned sideways past 12 deg towards the little finger or 8 deg towards the thumb (the user's drawing: the
        /// wrist in line with the forearm; 18 deg showed a kink at the cuff), the elbow less than
        /// 17 cm under the shoulder, more than 6 cm out to the side or 8 cm in towards the belly (by
        /// <see cref="GripCtx.ElbowWeight"/>; near the clip's elbow by <see cref="GripCtx.ClipWeight"/>), the thumb's root more than 40 deg off the top, the wrist out of reach or far from the clip's.
        /// </summary>
        private float GripCost(in GripCtx c, float rho, float gamma, float swivel, out Vector3 wrist, out Quaternion rot, out Vector3 pole,
            out float flex, out float dev, out Vector3 elbow, bool record = false)
        {
            float r = rho * Mathf.Deg2Rad, g = gamma * Mathf.Deg2Rad;
            var nt = Mathf.Cos(r) * c.Down + Mathf.Sin(r) * c.Side;
            var b = Vector3.Cross(nt, c.A).normalized * -_hK;
            var mt = Mathf.Sin(g) * c.A + Mathf.Cos(g) * b;
            var kt = Mathf.Cos(g) * c.A - Mathf.Sin(g) * b;
            rot = Quaternion.LookRotation(mt, nt) * Quaternion.Inverse(Quaternion.LookRotation(_hM, _hN));
            // the handle's axis under the palm: 0.62 of the way to the middle knuckle, the palm's flesh (13 mm) above it
            var centre = rot * (_hM * (0.62f * _hL) + _hN * (0.013f + c.Radius));
            float slide = c.FootY - Vector3.Dot(rot * _hMid - centre, c.A);
            wrist = c.O + c.A * slide - centre;
            float thumbUp = Vector3.Angle(Vector3.ProjectOnPlane(wrist + rot * _hThumb - c.O, c.A), -c.Down);
            float over = Mathf.Max(0f, Vector3.Distance(wrist, c.Shoulder) - (c.L1 + c.L2 - 0.01f));
            var dir = (wrist - c.Shoulder).normalized;
            var basis = Vector3.ProjectOnPlane(Vector3.down, dir).normalized;
            pole = c.Shoulder + Quaternion.AngleAxis(swivel, dir) * basis * 0.5f;
            elbow = ElbowAt(c.Shoulder, c.L1, c.L2, wrist, pole);
            var f = (wrist - elbow).normalized;
            flex = Mathf.Asin(Mathf.Clamp(-Vector3.Dot(f, nt), -1f, 1f)) * Mathf.Rad2Deg;
            dev = Mathf.Atan2(Vector3.Dot(f, kt), Vector3.Dot(f, mt)) * Mathf.Rad2Deg;
            float drop = c.Shoulder.y - elbow.y, outward = Vector3.Dot(elbow - c.Shoulder, c.Out);
            float tFlex = Mathf.Abs(flex) * 1.5f, tDev = Mathf.Max(0f, dev - 12f) * 3f + Mathf.Max(0f, -dev - 8f) * 3f;
            float tElbow = c.ElbowWeight * (Mathf.Max(0f, 0.17f - drop) * 600f + Mathf.Max(0f, outward - c.OutMax) * 400f + Mathf.Max(0f, c.OutMin - outward) * 400f)
                + c.ClipWeight * Vector3.Distance(elbow, c.ClipElbow) * 400f;
            float tThumb = Mathf.Max(0f, thumbUp - 40f) * 2f, tOver = over * 3000f, tWrist = Vector3.Distance(wrist, c.ClipWrist) * 60f;
            // the butt behind the hand clear of the forearm with its sleeve (the user on 0.22.3: "the shirt goes through
            // the rod"): 3 a millimetre inside (the grip is chosen once and then kept, so this picks how the hand holds)
            if (!float.IsNaN(c.ButtY))
            {
                float yTop = Vector3.Dot(wrist - c.O, c.A) - 0.06f;
                if (c.ButtY < yTop - 0.01f)
                {
                    float gap = SegmentGap(elbow, wrist, c.O + c.A * yTop, c.O + c.A * c.ButtY) - (ForearmClear + c.Radius);
                    tOver += Mathf.Max(0f, -gap) * 3000f;
                }
            }
            if (record)
            {
                _terms[0] = tFlex;
                _terms[1] = tDev;
                _terms[2] = tElbow;
                _terms[3] = tThumb;
                _terms[4] = tOver;
                _terms[5] = tWrist;
                _axisRise = Mathf.Asin(Mathf.Clamp(c.A.y, -1f, 1f)) * Mathf.Rad2Deg;
                var rel = wrist - c.Shoulder;
                _wristRel = new Vector3(Vector3.Dot(rel, transform.right), rel.y, Vector3.Dot(rel, transform.forward)) * 1000f;
                _axisBody = new Vector3(Vector3.Dot(c.A, transform.right), c.A.y, Vector3.Dot(c.A, transform.forward));
                _downBody = new Vector3(Vector3.Dot(c.Down, transform.right), c.Down.y, Vector3.Dot(c.Down, transform.forward));
                _elbowRel = new Vector3(Vector3.Dot(elbow - c.Shoulder, transform.right), elbow.y - c.Shoulder.y, Vector3.Dot(elbow - c.Shoulder, transform.forward)) * 1000f;
            }
            return tFlex + tDev + tElbow + tThumb + tOver + tWrist;
        }

        /// <summary>
        /// The right hand's grip (<see cref="GripCost"/>) on the handle through <paramref name="o"/> along
        /// <paramref name="a"/> (towards the tip): searched whole once (and when it has gone bad, at most once a second),
        /// then a step a frame towards the cheapest neighbour (5 deg roll, 2.5 deg slant, 7.5 deg swivel), taken only when
        /// it saves more than a little, so a flat cost does not make the hand wander.
        /// </summary>
        private (Vector3 Wrist, Quaternion Rot, Vector3 Pole) GripRight(Arm arm, Vector3 o, Vector3 a, Vector3 foot, float radius,
            Vector3 clipWrist, Vector3 clipElbow, float elbowWeight, float clipWeight, float outMin = -0.08f, float outMax = 0.06f,
            float slantMax = 45f, float rhoMin = -170f, float rhoMax = 40f, float buttY = float.NaN)
        {
            if (!_hReady)
                HandFrame(arm);
            var down = Vector3.ProjectOnPlane(foot - o, a);
            down = down.sqrMagnitude > 1e-8f ? down.normalized : Vector3.ProjectOnPlane(Vector3.down, a).normalized;
            var side = Vector3.Cross(a, down).normalized;
            if (Vector3.Dot(side, transform.right) < 0f)
                side = -side;
            var c = new GripCtx
            {
                O = o, A = a, Down = down, Side = side, Shoulder = arm.Upper.position, ClipWrist = clipWrist, ClipElbow = clipElbow,
                Out = transform.right, FootY = Vector3.Dot(foot - o, a), Radius = radius,
                L1 = Vector3.Distance(arm.Upper.position, arm.Lower.position), L2 = Vector3.Distance(arm.Lower.position, arm.Hand.position),
                ElbowWeight = elbowWeight,
                ClipWeight = clipWeight,
                OutMin = outMin,
                OutMax = outMax,
                ButtY = buttY,
            };
            Vector3 w, pl, e;
            Quaternion q;
            float fl, dv;
            if (_gripSolved)
                _gripCost = GripCost(c, _rho, _gam, _sw, out _, out _, out _, out _, out _, out _);
            // the grip's turns are limited per second, not per frame (the anatomy rules' C2: a game frame of 7 ms took the
            // whole 7.5 deg swivel step, and a full search's new answer was taken at once: the first-person right elbow
            // jumped 5 cm up in one frame while holding, game round 47); a frame counts whole (HandDt)
            float dt = HandDt;
            float stepRho = Mathf.Min(5f, GripRollRate * dt), stepGam = Mathf.Min(2.5f, GripSlantRate * dt), stepSw = Mathf.Min(7.5f, GripSwivelRate * dt);
            if (!_gripSolved || (_gripCost > 40f && Time.unscaledTime >= _nextFull))
            {
                float best = float.MaxValue, gr = _rho, gg = _gam, gs = _sw;
                for (float rho = rhoMin; rho <= rhoMax; rho += 10f)
                    for (float gam = 15f; gam <= slantMax; gam += 5f)
                        for (float sw = 0f; sw < 360f; sw += 15f)
                        {
                            float cost = GripCost(c, rho, gam, sw, out _, out _, out _, out _, out _, out _);
                            if (cost < best)
                                (best, gr, gg, gs) = (cost, rho, gam, sw);
                        }
                if (_gripSolved)
                {
                    // a grip already held turns towards the new answer at the rates above
                    (_rhoGoal, _gamGoal, _swGoal, _seeking) = (gr, gg, gs, true);
                }
                else
                {
                    (_rho, _gam, _sw) = (gr, gg, gs);
                    _gripCost = best;
                    _seeking = false;
                }
                _gripSolved = true;
                _nextFull = Time.unscaledTime + 1f;
            }
            if (_seeking)
            {
                _rho = Mathf.MoveTowards(_rho, _rhoGoal, stepRho);
                _gam = Mathf.MoveTowards(_gam, _gamGoal, stepGam);
                _sw = Mathf.Repeat(_sw + Mathf.Clamp(Mathf.DeltaAngle(_sw, _swGoal), -stepSw, stepSw), 360f);
                _seeking = Mathf.Abs(_rho - _rhoGoal) > 0.01f || Mathf.Abs(_gam - _gamGoal) > 0.01f || Mathf.Abs(Mathf.DeltaAngle(_sw, _swGoal)) > 0.01f;
            }
            else
            {
                float best = _gripCost - 0.05f, br = _rho, bg = _gam, bs = _sw;
                for (int i = -1; i <= 1; i++)
                    for (int j = -1; j <= 1; j++)
                        for (int k = -1; k <= 1; k++)
                        {
                            if (i == 0 && j == 0 && k == 0)
                                continue;
                            float rho = Mathf.Clamp(_rho + stepRho * i, rhoMin, rhoMax), gam = Mathf.Clamp(_gam + stepGam * j, 10f, slantMax + 2.5f), sw = Mathf.Repeat(_sw + stepSw * k, 360f);
                            float cost = GripCost(c, rho, gam, sw, out _, out _, out _, out _, out _, out _);
                            if (cost < best)
                                (best, br, bg, bs) = (cost, rho, gam, sw);
                        }
                (_rho, _gam, _sw) = (br, bg, bs);
            }
            _gripCost = GripCost(c, _rho, _gam, _sw, out w, out q, out pl, out fl, out dv, out e, true);
            (_flex, _dev) = (fl, dv);
            (_l1, _l2) = (c.L1, c.L2);
            _elbowDrop = (c.Shoulder.y - e.y) * 1000f;
            _elbowIn = -Vector3.Dot(e - c.Shoulder, transform.right) * 1000f;
            _reachOver = Mathf.Max(0f, Vector3.Distance(w, c.Shoulder) - (c.L1 + c.L2 - 0.01f)) * 1000f;
            _wristFromClip = Vector3.Distance(w, clipWrist) * 1000f;
            return (w, q, pl);
        }

        /// <summary>Where a two-bone arm puts its elbow for a wrist point (the solve in <see cref="Reach"/>).</summary>
        private static Vector3 ElbowAt(Vector3 shoulder, float l1, float l2, Vector3 wrist, Vector3 pole)
        {
            var to = wrist - shoulder;
            float d = Mathf.Clamp(to.magnitude, 0.02f, l1 + l2 - 0.002f);
            var dir = to.normalized;
            float cos = Mathf.Clamp((l1 * l1 + d * d - l2 * l2) / (2f * l1 * d), -1f, 1f);
            var bend = Vector3.ProjectOnPlane(pole - shoulder, dir);
            if (bend.sqrMagnitude < 1e-6f)
                bend = Vector3.ProjectOnPlane(Vector3.down, dir);
            return shoulder + (dir * cos + bend.normalized * Mathf.Sin(Mathf.Acos(cos))) * l1;
        }

        /// <summary>The palm's normal (towards the palm's side) from the hand's knuckles.</summary>
        /// <summary>The right wrist this frame (first person): flexion (+) / extension (-) and radial (+) / ulnar (-) deviation,
        /// deg, the hand's line to the index knuckle against the forearm (as the key pinch's measure).</summary>
        public (float Flex, float Dev) RightWrist { get; private set; }

        /// <summary>The left wrist this frame (flexion + / extension -, radial + / ulnar -, deg) and whether the hand is on the
        /// knob (the game's key pinch) or off it (the clip's hand: the butt, the bail, the drag knob, the net).</summary>
        public (float Flex, float Dev) LeftWrist { get; private set; }
        public bool LeftOnKnob { get; private set; }

        /// <summary>Each elbow this frame: how far (m) under its shoulder and the upper arm's angle from the vertical (deg):
        /// the user's "elbows by natural anatomy" (an elbow hangs low by the body: at least 15 cm under the shoulder, the
        /// arm within 45 deg of the vertical, but in the cast and a lifted fight).</summary>
        public (float Drop, float Angle) LeftElbow { get; private set; }
        public (float Drop, float Angle) RightElbow { get; private set; }

        /// <summary>The right hand (it holds the reel seat) under the head bone (m, the body's frame) and the rod's pitch
        /// (deg up from the body's level) from the seat to the tip-top, this frame.</summary>
        public float SeatHeight { get; private set; }
        public float HeadOverFeet { get; private set; }
        public float RodPitch { get; private set; }

        /// <summary>The left elbow's inner angle (deg, 180 = straight) and the back of the left hand's angle from the sky
        /// (deg, 0 = the back straight up) this frame.</summary>
        public float LeftElbowBend { get; private set; }

        /// <summary>Where the crank's knob is round its circle while the key pinch holds it (deg from the reel's up).</summary>
        public float CrankPhase { get; private set; }
        public float BackTilt { get; private set; }

        private Transform? _pelvis;

        /// <summary>The body's up: the elbows are measured against it (the vertical of the user's rule; measured against
        /// the torso's own lean (pelvis to neck) the fishing stoop read every arm as raised further).</summary>
        private Vector3 TorsoUp => transform.up;

        private (float Drop, float Angle) ElbowOf(Arm arm)
        {
            var v = arm.Lower.position - arm.Upper.position;
            var up = TorsoUp;
            return (-Vector3.Dot(v, up), Vector3.Angle(v, -up));
        }

        private void NoteArms()
        {
            if (_left != null)
            {
                LeftElbow = ElbowOf(_left);
                LeftElbowBend = Vector3.Angle(_left.Upper.position - _left.Lower.position, _left.Hand.position - _left.Lower.position);
                LeftReach = Vector3.Distance(_left.Upper.position, _left.Hand.position);
                if (_left.Fingers.Length == 4)
                    BackTilt = Vector3.Angle(-Palm(_left), Vector3.up);
                // the forearm's turn about the knob's spindle (the hand follows its swing next frame: KeyFollow)
                var pd = Vector3.ProjectOnPlane(_keyDistal0W, _keyOutwardW);
                var pf = Vector3.ProjectOnPlane(_left.Hand.position - _left.Lower.position, _keyOutwardW);
                if (_keyOn && _pinchOn >= 0.999f && KeyFollow && !KeyRollOn && pd.sqrMagnitude > 1e-6f && pf.sqrMagnitude > 1e-6f)
                {
                    _rollWant = Vector3.SignedAngle(pd, pf, _keyOutwardW);
                    // the first reading: the forearm's turn as if the hand were at the crank's hub, the middle of the circle
                    // it swings round (from the turn of the moment the mean took ~2 s to centre: the first turn's roll
                    // stopped at KeyFollowMax on one side and the wrist took the rest, 7.2 deg against 2 in the later
                    // turns, view3 r49-r53)
                    if (!_rollMeanSet)
                    {
                        var ph = Vector3.ProjectOnPlane(_left.Hand.position - _left.Lower.position + _keyToHubW, _keyOutwardW);
                        _rollMean = RollFromHub && ph.sqrMagnitude > 1e-6f ? Vector3.SignedAngle(pd, ph, _keyOutwardW) : _rollWant;
                    }
                    else
                        _rollMean += Mathf.DeltaAngle(_rollMean, _rollWant) * Mathf.Min(1f, Time.deltaTime / 2f);
                    _rollMeanSet = true;
                }
                else
                    _rollMeanSet = false;
            }
            if (_right != null)
            {
                RightElbow = ElbowOf(_right);
                // under the head (the head bone, about the eyes' height), in the body's frame
                SeatHeight = Vector3.Dot(_head.position - _right.Hand.position, transform.up);
                HeadOverFeet = Vector3.Dot(_head.position - transform.position, transform.up);
            }
            Vector3? tip = _clipGuides.Count > 1 && _clipGuides[^1].gameObject.activeInHierarchy ? _clipGuides[^1].position : Rod?.TipPoint;
            if (tip is Vector3 t && _right != null)
            {
                var d = t - _right.Hand.position;
                float upPart = Vector3.Dot(d, transform.up);
                RodPitch = Mathf.Atan2(upPart, (d - transform.up * upPart).magnitude) * Mathf.Rad2Deg;
            }
        }

        /// <summary>The lowest an eased elbow may sit under its shoulder (m) and the widest its upper arm may stand from the
        /// vertical (deg): a turn of the elbow that breaks either is never taken (it lifted the left elbow to the shoulder,
        /// the arm out flat to the knob: the user's NPC picture, 0.22.3); the clip's own elbow beyond them is kept.</summary>
        private const float ElbowMinDrop = 0.15f, ElbowMaxAngle = 45f;

        /// <summary>The share of each wrist's range (flexion 70, extension 60, radial 20, ulnar 35 deg: the clip factory's QA)
        /// a hand carried off its clip pose may use (the user's rule on 0.22.2: the wrist in the middle of its range).</summary>
        private const float WristShare = 0.6f;

        private static float RomShare((float Flex, float Dev) w) =>
            Mathf.Max(Mathf.Max(w.Flex, 0f) / 70f, Mathf.Max(-w.Flex, 0f) / 60f, Mathf.Max(w.Dev, 0f) / 20f, Mathf.Max(-w.Dev, 0f) / 35f);

        // the left elbow's turn about the shoulder-wrist line that eases the wrist (deg, follows the best at SwivelSpeed)
        private float _leftSwivel;
        /// <summary>
        /// One step of time for everything the arms and hands do in a frame (fades, eases, rate limits, the clips' crank):
        /// the frame's whole time, so they keep step with the game's crank, which turns by the whole frame (Dostęp
        /// 2026-12-14: limits at 0.05 / 0.1 s left the wrist 7-9 deg off its line in a 100-115 ms frame and back the next,
        /// 130-460 deg/s); only a stall over a quarter of a second (a load) is cut short.
        /// </summary>
        private static float HandDt => Mathf.Min(Time.deltaTime, 0.25f);

        private const float SwivelMax = 90f, SwivelStep = 5f, SwivelSpeed = 240f, SwivelEase = 0.07f;
        private float _swivelVel;
        private readonly float[] _swivelScore = new float[64];

        /// <summary>
        /// The left wrist held in the middle of its range (0.22.3 points 15 and 16: the user's key pinch and "move the whole
        /// arm"): the hand stays where it is (on the knob, on the butt) and the elbow turns about the shoulder-wrist line
        /// to the place where the wrist bends least (the forearm then points along the hand); off the knob, what the elbow
        /// cannot take the hand gives up (turned towards the forearm, within <see cref="WristShare"/> of the range).
        /// </summary>
        /// <summary>How far (m) the clip's hand may stray from the knob and still count as cranking: beyond it the clip is
        /// taking the hand away (to the butt, the bail) and the game's hand, still pinned to the knob, may turn off it.</summary>
        private const float LeaveSlack = 0.005f;

        // the shoulder's distance from the hand on the knob, averaged over the last seconds of cranking
        private float _shoulderReach;
        private bool _shoulderReachSet, _clavicleWritten;
        private Quaternion _clavicleBefore, _clavicleAfter;

        /// <summary>How far the clavicle may carry the shoulder while cranking (m): forwards/back and sideways together,
        /// and up or down (never up to the ear: Dostęp on 0.22.3).</summary>
        private const float ClavicleAcross = 0.04f, ClavicleUpDown = 0.02f;


        /// <summary>
        /// Cranking from the shoulder (the user on 0.22.3: "the left hand's motion from the shoulder while reeling, so the
        /// elbow, wrist and fingers stay in a fitting, fairly constant position"): the knob's circle brings the hand
        /// nearer to and further from the shoulder by about the crank's radius each turn, which a still shoulder can only
        /// take in the elbow (some 20 deg a turn); the clavicle carries the shoulder that far along the line to the hand
        /// (within <see cref="ClavicleAcross"/> and <see cref="ClavicleUpDown"/>), so the elbow keeps its angle. The hand,
        /// its turn and its fingers on the knob stay exactly where the key pinch put them.
        /// </summary>
        private void ShoulderOnCrank(Arm arm, Vector3? knob = null, Vector3? hub = null, Vector3 axis = default)
        {
            // (weighed by the pinch, not cut at 0.999: the clip's hand off the knob by a hair through a crossfade dropped
            // the pinch to 0.99 for one frame, the clavicle let go and the elbow jumped 5 deg there and back, view3 r25)
            if (!_keyOn || _pinchOn < 0.01f || arm.Upper.parent is not { } clavicle)
            {
                _shoulderReachSet = false;
                return;
            }
            // a clavicle the animation did not set again this frame still holds last frame's turn: back to its own first
            if (_clavicleWritten && clavicle.localRotation == _clavicleAfter)
            {
                clavicle.localRotation = _clavicleBefore;
                Reach(arm, arm.Hand.position, arm.Hand.rotation, arm.Lower.position);
            }
            _clavicleBefore = clavicle.localRotation;
            var w = arm.Hand.position;
            var hand = arm.Hand.rotation;
            var s0 = arm.Upper.position;
            float reach = Vector3.Distance(w, s0);
            if (knob is Vector3 kn && hub is Vector3 hb)
            {
                // the turn's middle: the shoulder's distance from the hand with its knob at the crank's hub, measured
                // anew each frame (Dostęp on view3 r17/r19/r19b: the world body's elbow swung 10.7, 28.8 and 18.5 deg a
                // turn on the same clip; the reach averaged over the last seconds started at whatever phase the pinch
                // began in and moved with the frame rate, so the clavicle's clamp saturated on one side for turns)
                // (the knob's arm only: its stand-off along the crank's axis turns with it, so it stays in)
                var radial = Vector3.ProjectOnPlane(kn - hb, axis.sqrMagnitude > 1e-8f ? axis.normalized : Vector3.zero);
                float centred = Vector3.Distance(w - radial, s0);
                // averaged over the crank's own turn, not over time (the same at any frame rate; settled within half a
                // turn): the clip's body sways with the crank too, so the centred reach alone still left the elbow 6 deg a
                // turn (view3 r23-r25); its mean is what the clavicle holds the reach to
                if (!_shoulderReachSet)
                    _shoulderReach = centred;
                else
                    _shoulderReach = Mathf.Lerp(_shoulderReach, centred, 1f - Mathf.Exp(-Vector3.Angle(_lastRadial, radial) / 120f));
                _lastRadial = radial;
                _shoulderReachSet = true;
            }
            else
            {
                if (!_shoulderReachSet)
                {
                    _shoulderReach = reach;
                    _shoulderReachSet = true;
                }
                _shoulderReach = Mathf.Lerp(_shoulderReach, reach, Mathf.Min(1f, Time.deltaTime / 3f));
            }
            ReachDeviation = reach - _shoulderReach;
            float want = reach - _shoulderReach;
            var up = transform.up;
            var c = clavicle.position;
            // the shoulder moves on the clavicle's sphere: only the line to the hand across the clavicle's own axis changes
            // the reach (dT), and that within the clavicle's room, up/down the smaller part: the world body's hand hangs
            // low in front, so the line to it runs mostly down and the old move along it stopped at the 2 cm up/down while
            // the across room stayed half used (view3 r21: 3.5 cm carried, the reach still 3.2 cm a turn, the elbow 7-9
            // deg); now the up/down part first, what it cannot take across (Dostęp: the clavicle takes up the reach)
            // a few passes, each from where the last one really put the shoulder: the clavicle turns it on a sphere,
            // so the part of the move along the clavicle is lost and the reach came 8-18 mm short a turn (view3 r23)
            var elbow = arm.Lower.position;
            var baseRot = clavicle.rotation;
            var off = Vector3.zero;      // the shoulder's offset from s0 asked for
            var got = Vector3.zero;      // and where it really went
            float upPart = 0f;
            var across = Vector3.zero;
            for (int pass = 0; pass < 3; pass++)
            {
                var s = s0 + got;
                float err = Vector3.Distance(w, s) - _shoulderReach;
                if (Mathf.Abs(err) < 0.0005f)
                    break;
                var d = (w - s).normalized;
                var n = (s - c).sqrMagnitude > 1e-8f ? (s - c).normalized : Vector3.zero;
                var dT = d - n * Vector3.Dot(d, n);
                if (dT.sqrMagnitude < 0.04f)
                    dT = d;
                var move = off + dT * (err / dT.sqrMagnitude);
                upPart = Mathf.Clamp(Vector3.Dot(move, up), -ClavicleUpDown, ClavicleUpDown);
                across = Vector3.ClampMagnitude(move - up * Vector3.Dot(move, up), ClavicleAcross);
                var dAcross = dT - up * Vector3.Dot(dT, up);
                float left = err - Vector3.Dot(across + up * upPart - off, dT);
                if (dAcross.sqrMagnitude > 0.01f && Mathf.Abs(left) > 1e-4f)
                    across = Vector3.ClampMagnitude(across + dAcross * (left / dAcross.sqrMagnitude), ClavicleAcross);
                off = across + up * upPart;
                var target = s0 + off;
                if ((target - c).sqrMagnitude < 1e-8f || (s0 - c).sqrMagnitude < 1e-8f)
                    break;
                clavicle.rotation = Quaternion.FromToRotation(s0 - c, target - c) * baseRot;
                got = arm.Upper.position - s0;
            }
            if (_pinchOn < 0.999f && (s0 + off * _pinchOn - c).sqrMagnitude > 1e-8f)
                clavicle.rotation = Quaternion.FromToRotation(s0 - c, s0 + off * _pinchOn - c) * baseRot;
            ClavicleUse = new Vector2(across.magnitude / ClavicleAcross, Mathf.Abs(upPart) / ClavicleUpDown);
            // the elbow carried with the shoulder (its side kept), the hand back where it was
            Reach(arm, w, hand, elbow + (arm.Upper.position - s0));
            ClavicleShift = arm.Upper.position - s0;
            _clavicleAfter = clavicle.localRotation;
            _clavicleWritten = true;
        }

        private Vector3 _lastRadial;

        /// <summary>How much of the clavicle's room the crank used this frame (across, up/down; 1 = all).</summary>
        public Vector2 ClavicleUse { get; private set; }

        /// <summary>The weight of the crossfade into the current pose (1 just switched .. 0 settled).</summary>
        public float PoseFade => _fade;

        /// <summary>The shoulder-to-hand distance's departure from its mean before the clavicle took it up (m).</summary>
        public float ReachDeviation { get; private set; }

        /// <summary>The left shoulder-to-hand distance after everything this frame (m).</summary>
        public float LeftReach { get; private set; }

        /// <summary>How far the clavicle carried the left shoulder this frame (m, world).</summary>
        public Vector3 ClavicleShift { get; private set; }

        private float _rightSwivel;
        public float RightSwivel => _rightSwivel;

        // Kept for the diagnostic overlay. The hand no longer rotates the rod.
        public float WristPinDeg => 0f;

        /// <summary>
        /// The right wrist within 60 % of its range by the whole arm (Codex's point 16, the user on 0.22.2: "przy
        /// zarzucaniu rusz całą ręką, to wtedy ten nadgarstek nie będzie się łamał"): when the hand on the handle bends
        /// over WristShare - 0.05, the elbow turns about the shoulder-to-wrist line to where the bend is least; the hand,
        /// its grip and its fingers stay where they are. The elbow never goes higher or wider than the clip had it or
        /// the elbow rules allow.
        /// </summary>
        private void EaseRightWrist(Arm arm)
        {
            if (arm.Fingers.Length != 4 || arm.ThumbFinger == null)
                return;
            var w = arm.Hand.position;
            var r = arm.Hand.rotation;
            var a = arm.Upper.position;
            var axis = (w - a).normalized;
            var elbow0 = arm.Lower.position;
            var (drop0, angle0) = ElbowOf(arm);
            var torsoUp = TorsoUp;
            float minDrop = Mathf.Min(ElbowMinDrop, drop0) - 0.002f, maxAngle = Mathf.Max(ElbowMaxAngle, angle0) + 0.2f;
            float target = 0f;
            if (RomShare(WristAngles(arm)) > WristShare - 0.05f)
            {
                float best = float.MaxValue;
                for (float deg = -SwivelMax; deg <= SwivelMax + 0.01f; deg += SwivelStep)
                {
                    var e = a + Quaternion.AngleAxis(deg, axis) * (elbow0 - a);
                    var ev = e - a;
                    if (deg != 0f && (-Vector3.Dot(ev, torsoUp) < minDrop || Vector3.Angle(ev, -torsoUp) > maxAngle))
                        continue;
                    Reach(arm, w, r, e);
                    float sc = Mathf.Max(RomShare(WristAngles(arm)), WristShare - 0.12f) + 0.0015f * Mathf.Abs(deg);
                    if (sc < best)
                    {
                        best = sc;
                        target = deg;
                    }
                }
            }
            _rightSwivel = Mathf.MoveTowards(_rightSwivel, target, SwivelSpeed * HandDt);
            for (int i = 0; i < 18 && Mathf.Abs(_rightSwivel) > 0.01f; i++)
            {
                var ev = Quaternion.AngleAxis(_rightSwivel, axis) * (elbow0 - a);
                if (-Vector3.Dot(ev, torsoUp) >= minDrop && Vector3.Angle(ev, -torsoUp) <= maxAngle)
                    break;
                _rightSwivel = Mathf.MoveTowards(_rightSwivel, 0f, SwivelStep);
            }
            Reach(arm, w, r, a + Quaternion.AngleAxis(_rightSwivel, axis) * (elbow0 - a));
        }

        private void EaseLeftWrist(Arm arm, bool onKnob)
        {
            if (arm.Fingers.Length != 4 || arm.ThumbFinger == null)
                return;
            var w = arm.Hand.position;
            var r = arm.Hand.rotation;
            var a = arm.Upper.position;
            var axis = (w - a).normalized;
            var elbow0 = arm.Lower.position;
            var (drop0, angle0) = ElbowOf(arm);
            var torsoUp = TorsoUp;
            float minDrop = Mathf.Min(ElbowMinDrop, drop0) - 0.002f, maxAngle = Mathf.Max(ElbowMaxAngle, angle0) + 0.2f;
            float target = 0f;
            // the turn eased in as the wrist nears its limit (it was all or nothing over WristShare - 0.1: a wrist on the
            // line chose 0 or 5 deg frame by frame, and the first-person wrist swung 6-20 deg a turn from run to run on
            // one build, view3 r23/r25)
            float need = Mathf.SmoothStep(0f, 1f, Mathf.InverseLerp(WristShare - 0.15f, WristShare - 0.05f, RomShare(WristAngles(arm))));
            if (need > 0f)
            {
                float best = float.MaxValue;
                int bestK = -1, k = -1;
                for (float deg = -SwivelMax; deg <= SwivelMax + 0.01f; deg += SwivelStep)
                {
                    _swivelScore[++k] = float.NaN;
                    // the elbow stays low by the body: never lifted to straighten the wrist (the hand's turn on the
                    // knob and the forearm's roll do that)
                    var e = a + Quaternion.AngleAxis(deg, axis) * (elbow0 - a);
                    var ev = e - a;
                    if (deg != 0f && (-Vector3.Dot(ev, torsoUp) < minDrop || Vector3.Angle(ev, -torsoUp) > maxAngle))
                        continue;
                    Reach(arm, w, r, e);
                    // a small cost on the turn itself: the clip's elbow where the wrist is fine either way
                    float sc = Mathf.Max(RomShare(WristAngles(arm)), WristShare - 0.15f) + 0.0015f * Mathf.Abs(deg);
                    _swivelScore[k] = sc;
                    if (sc < best)
                    {
                        best = sc;
                        target = deg;
                        bestK = k;
                    }
                }
                // between the steps: the least of a parabola through the best and its neighbours (the 5 deg steps made the
                // turn, and the wrist with it, jump a step at a time, view3 r26)
                if (bestK > 0 && bestK < k && !float.IsNaN(_swivelScore[bestK - 1]) && !float.IsNaN(_swivelScore[bestK + 1]))
                {
                    float l = _swivelScore[bestK - 1], m = _swivelScore[bestK], r2 = _swivelScore[bestK + 1];
                    float den = l - 2f * m + r2;
                    if (den > 1e-7f)
                        target += Mathf.Clamp(0.5f * (l - r2) / den, -0.5f, 0.5f) * SwivelStep;
                }
            }
            target *= need;
            Reach(arm, w, r, elbow0);
            // eased, not stepped: a target that spikes for a frame or two as the pose flips Hold/Reel moved the turn 8 deg
            // in one long frame and back in the next, the wrist's deviation -13 deg and back at 800 deg/s (r34 entries)
            _leftSwivel = Mathf.SmoothDamp(_leftSwivel, target, ref _swivelVel, SwivelEase, SwivelSpeed, HandDt);
            // the eased turn (still on its way back from a turn the hand's new place forbids) never lifts the elbow
            for (int i = 0; i < 18 && Mathf.Abs(_leftSwivel) > 0.01f; i++)
            {
                var ev = Quaternion.AngleAxis(_leftSwivel, axis) * (elbow0 - a);
                if (-Vector3.Dot(ev, torsoUp) >= minDrop && Vector3.Angle(ev, -torsoUp) <= maxAngle)
                    break;
                _leftSwivel = Mathf.MoveTowards(_leftSwivel, 0f, SwivelStep);
                _swivelVel = 0f;
            }
            Reach(arm, w, r, a + Quaternion.AngleAxis(_leftSwivel, axis) * (elbow0 - a));
            // a little under the goal: the passes stop within 0.2 deg
            // off the knob what the elbow cannot take the hand gives up; on it too, only what is left over 60 % (the
            // least turn: the fingers stay round the knob within a few millimetres)
            if (!onKnob)
                ClampWrist(arm, WristShare - 0.03f);
            else if (RomShare(WristAngles(arm)) > WristShare)
                ClampWrist(arm, WristShare - 0.01f);
        }

        /// <summary>Turns the hand (and its fingers) towards the forearm until its bend is within <paramref name="share"/>
        /// of the wrist's range: the straight hand (its line along the forearm, its roll kept) blended in by bisection, the
        /// least blend that is within (axis-by-axis passes did not settle on a hand bent backwards, smoke m).</summary>
        private static void ClampWrist(Arm arm, float share)
        {
            if (arm.Fingers.Length != 4 || arm.ThumbFinger == null || RomShare(WristAngles(arm)) <= share)
                return;
            var bent = arm.Hand.rotation;
            var fa = (arm.Hand.position - arm.Lower.position).normalized;
            var hd = (arm.Fingers[1].Bones[0].position - arm.Hand.position).normalized;
            var straight = Quaternion.FromToRotation(hd, fa) * bent;
            float lo = 0f, hi = 1f;
            for (int it = 0; it < 10; it++)
            {
                float mid = (lo + hi) * 0.5f;
                arm.Hand.rotation = Quaternion.Slerp(bent, straight, mid);
                if (RomShare(WristAngles(arm)) > share)
                    lo = mid;
                else
                    hi = mid;
            }
            arm.Hand.rotation = Quaternion.Slerp(bent, straight, hi);
        }

        private static (float Flex, float Dev) WristAngles(Arm arm)
        {
            if (arm.Fingers.Length != 4 || arm.ThumbFinger == null)
                return (0f, 0f);
            var fa = (arm.Hand.position - arm.Lower.position).normalized;
            var hd = (arm.Fingers[1].Bones[0].position - arm.Hand.position).normalized;
            var ep = Vector3.ProjectOnPlane(Palm(arm), fa).normalized;
            var er = Vector3.Cross(fa, ep);
            if (Vector3.Dot(er, arm.ThumbFinger.Bones[0].position - arm.Hand.position) < 0f)
                er = -er;
            return (Mathf.Atan2(Vector3.Dot(hd, ep), Vector3.Dot(hd, fa)) * Mathf.Rad2Deg,
                Mathf.Atan2(Vector3.Dot(hd, er), Vector3.Dot(hd, fa)) * Mathf.Rad2Deg);
        }

        private static Vector3 Palm(Arm arm)
        {
            var f = arm.Fingers[1].Bones[0].position - arm.Hand.position;
            var across = arm.Fingers[0].Bones[0].position - arm.Fingers[3].Bones[0].position;
            return (Vector3.Cross(f, across) * arm.PalmSign).normalized;
        }

        /// <summary>Closes the right hand's fingers round the handle (and either side of the reel's stem), the thumb
        /// laid along the handle towards the tip.</summary>
        /// <summary>
        /// How far to slide the hand along the handle (m, at most 2 cm) so the reel's stem passes between the middle and
        /// ring fingers where they cross under the handle: both closed round the handle alone, their lowest joints'
        /// midpoint brought over the stem. The slant carries the fingertips along the handle as they curl, so centring the
        /// knuckles left the ring finger's last joint on the stem (stopped at 40 % of a fist, 5 cm off the handle).
        /// </summary>
        private float StemSlide(Arm arm, Vector3 o, Vector3 a, Vector3 foot, float radius)
        {
            float y = Vector3.Dot(arm.Fingers[1].Bones[0].position - o, a);
            float footY = Vector3.Dot(foot - o, a);
            var down = Vector3.ProjectOnPlane(foot - o, a).normalized;
            _solidCount = 0;
            _solids[_solidCount++] = new Solid(o + a * (y - 0.12f), o + a * (y + 0.12f), radius);
            var palm = Palm(arm);
            float sum = 0f;
            for (int i = 1; i <= 2; i++)
            {
                var f = arm.Fingers[i];
                Close(f, palm, 1f);
                float lowest = float.MinValue, along = 0f;
                for (int j = 1; j <= 3; j++)
                {
                    float h = Vector3.Dot(f.Bones[j].position - o, down);
                    if (h > lowest)
                        (lowest, along) = (h, Vector3.Dot(f.Bones[j].position - o, a));
                }
                sum += along;
            }
            return Mathf.Clamp(footY - sum * 0.5f, -0.02f, 0.02f);
        }

        /// <summary>
        /// The thumb lying along the handle's top towards the tip, as the user's drawing has it: the metacarpal turned down
        /// so the knuckle lands <paramref name="height"/> over the axis (the thumb's half thickness above the surface) ahead
        /// of the root, then the two phalanges (their own slight rest bend kept) turned so the tip lands further on at
        /// <paramref name="tipHeight"/> (the pad pressed onto the top). Aiming only the tip left the thumb a straight chord from a root 3 cm over the top.
        /// </summary>
        private static void LayThumb(Finger t, Vector3 o, Vector3 a, Vector3 up, float height, float tipHeight)
        {
            for (int j = 0; j < 3; j++)
                t.Bones[j].localRotation = t.Rest[j];
            Vector3 Ahead(Vector3 from, float dist, float h)
            {
                var line = o + up * h;
                var q = line - from;
                float qa = Vector3.Dot(q, a);
                float disc = qa * qa - (q.sqrMagnitude - dist * dist);
                return line + a * (-qa + (disc > 0f ? Mathf.Sqrt(disc) : dist * 0.5f));
            }
            void Turn(Transform bone, Vector3 tip, Vector3 to)
            {
                var from = tip - bone.position;
                var want = to - bone.position;
                if (from.sqrMagnitude > 1e-10f && want.sqrMagnitude > 1e-10f)
                    bone.rotation = Quaternion.FromToRotation(from, want) * bone.rotation;
            }
            Turn(t.Bones[0], t.Bones[1].position, Ahead(t.Bones[0].position, Vector3.Distance(t.Bones[0].position, t.Bones[1].position), height));
            Turn(t.Bones[1], t.Bones[3].position, Ahead(t.Bones[1].position, Vector3.Distance(t.Bones[1].position, t.Bones[3].position), tipHeight));
        }

        private void CloseOnHandle(Arm arm, Vector3 o, Vector3 a, Vector3 foot, float radius, float top)
        {
            float y = Vector3.Dot(arm.Fingers[1].Bones[0].position - o, a);
            float footY = Vector3.Dot(foot - o, a);
            var down = Vector3.ProjectOnPlane(foot - o, a).normalized;
            _solidCount = 0;
            _solids[_solidCount++] = new Solid(o + a * (y - 0.12f), o + a * (y + 0.12f), radius);
            var palm = Palm(arm);
            // the fingers close round the handle alone: StemSlide put the reel's stem between the middle and ring fingers,
            // and as a solid the stem held the ring finger at 40 % of a fist, 5 cm off the handle, in every pose
            foreach (var f in arm.Fingers)
                Close(f, palm, 1f);
            _solids[_solidCount++] = new Solid(o + a * footY + down * radius, o + a * footY + down * (radius + 0.05f), 0.004f);
            // the thumb lying along the top of the handle (away from the reel), nearly straight: its tip where the line
            // along the handle's surface (7 mm out: the thumb's half thickness) is 0.93 of the thumb's length from its root
            if (arm.ThumbFinger is { } t)
            {
                var root = t.Bones[0].position;
                var p2 = t.Bones[1].position;
                var side = -down;
                float length = Vector3.Distance(t.Bones[0].position, t.Bones[1].position) + Vector3.Distance(t.Bones[1].position, t.Bones[2].position)
                    + Vector3.Distance(t.Bones[2].position, t.Bones[3].position);
                var q = o + side * (top + 0.007f) - root;
                float qa = Vector3.Dot(q, a), want = 0.93f * length;
                float disc = qa * qa - (q.sqrMagnitude - want * want);
                var target = disc > 0f
                    ? o + a * (-qa + Mathf.Sqrt(disc)) + side * (top + 0.007f)
                    : o + a * (Vector3.Dot(p2 - o, a) + 0.05f) + side * (top + 0.008f);
                LayThumb(t, o, a, side, top + 0.009f, top + 0.004f);
                target = t.Bones[3].position;
                _thumbGap = (Vector3.ProjectOnPlane(t.Bones[3].position - o, a).magnitude - top - 0.007f) * 1000f;
                var across = Vector3.Cross(a, side);
                Vector3 Frame(Vector3 p) => new Vector3(Vector3.Dot(p - o, a) - footY, Vector3.Dot(p - o, side), Vector3.Dot(p - o, across)) * 1000f;
                (_thumbTip, _thumbRoot, _thumbTarget) = (Frame(t.Bones[3].position), Frame(root), Frame(t.Bones[1].position));
            }
            _handleRadius = radius;
            for (int i = 0; i < 4; i++)
            {
                float least = float.MaxValue;
                _stoppedBy[i] = -1;
                for (int k = 0; k < _solidCount; k++)
                    for (int sg = 0; sg < 3; sg++)
                    {
                        var f = arm.Fingers[i];
                        float g = _solids[k].Gap((f.Bones[sg].position + f.Bones[sg + 1].position) * 0.5f) - FingerRadius[sg] * _solids[k].Share;
                        if (k < 2)
                            _segGap[i, k, sg] = (_solids[k].Gap((f.Bones[sg].position + f.Bones[sg + 1].position) * 0.5f) - FingerRadius[sg]) * 1000f;
                        if (g < least)
                            (least, _stoppedBy[i]) = (g, k * 10 + sg);
                    }
            }
            for (int i = 0; i < 4; i++)
                _tipGap[i] = (Vector3.ProjectOnPlane(arm.Fingers[i].Bones[3].position - o, a).magnitude - radius - FingerRadius[2]) * 1000f;
        }

        private readonly float[] _tipGap = new float[4];
        private float _stemSlide, _leftAxis;
        // the right fingers' nearest solid and segment (solid x 10 + segment: solid 0 the handle, 1 the reel's stem)
        private readonly int[] _stoppedBy = new int[4];
        private readonly float[,,] _segGap = new float[4, 2, 3];
        private float _thumbGap;
        private Vector3 _thumbTip, _thumbRoot, _thumbTarget;   // mm: along the handle from the reel's foot, up (away from the reel), across

        /// <summary>
        /// The left elbow's pole on the knob: out along the knob's axis (away from the reel) a forearm and a hand from it, so
        /// the forearm runs along the knob's axis as the user's drawing has it, but at least 15 cm under the shoulder.
        /// </summary>
        private static Vector3 KnobPole(Arm arm, Vector3 knob, Vector3 hub, Vector3 knobAxis)
        {
            var outward = Vector3.Dot(knob - hub, knobAxis) >= 0f ? knobAxis : -knobAxis;
            float forearm = Vector3.Distance(arm.Lower.position, arm.Hand.position) + 0.07f;
            var pole = knob + outward * forearm;
            pole.y = Mathf.Min(pole.y, arm.Upper.position.y - 0.15f);
            return pole;
        }

        /// <summary>
        /// The left hand on the crank's knob as the user's drawing has it: knuckles up (the palm down), the wrist straight
        /// (the hand's middle line along the forearm, from the elbow to the knob), the knob's axis along the forearm, the
        /// thumb's pad on top of the knob and the curled index finger's last segment under it, the middle, ring and little
        /// fingers closed in a fist (stopped only by the knob and the crank's arm). Turned and moved three
        /// times (the elbow follows the wrist). Blended with the clip by <paramref name="onKnob"/> (1 on the knob, 0 away).
        /// </summary>
        private void PinchKnob(Arm arm, Vector3 wrist, Quaternion rot, Vector3 pole, Vector3 knob, Vector3 hub, Vector3 knobAxis,
            float onKnob, float half, KnobSpin? spin = null, Vector3 rodAxis = default, Vector3 awayFromReel = default)
        {
            Mark(4 | (spin == null ? 256 : OldPinch ? 128 : rodAxis.sqrMagnitude <= 1e-6f || awayFromReel.sqrMagnitude <= 1e-6f ? 1024 : 0));
            if (spin != null && OldPinch)
            {
                spin.Pivot.localRotation = Quaternion.identity;
                spin.Angle = 0f;
                _keyOn = false;
            }
            else if (spin != null && rodAxis.sqrMagnitude > 1e-6f && awayFromReel.sqrMagnitude > 1e-6f)
            {
                KeyPinch(arm, wrist, rot, pole, spin, hub, rodAxis, awayFromReel, onKnob);
                return;
            }
            if (arm.Fingers.Length != 4 || arm.ThumbFinger == null || onKnob <= 0.01f)
            {
                _pinchIndex = _pinchThumb = -1f;
                return;
            }
            foreach (var f in arm.Fingers)
                Keep(f);
            Keep(arm.ThumbFinger);
            // the knob stands out of the crank's arm away from the reel
            var outward = Vector3.Dot(knob - hub, knobAxis) >= 0f ? knobAxis : -knobAxis;
            var index = arm.Fingers[0];
            var n = Vector3.up;
            for (int it = 0; it < 3; it++)
            {
                var along = arm.Fingers[1].Bones[0].position - arm.Hand.position;
                var forearm = (knob - arm.Lower.position).normalized;
                var palm = Palm(arm);
                if (along.sqrMagnitude < 1e-10f || forearm.sqrMagnitude < 1e-10f)
                    break;
                var down = Vector3.ProjectOnPlane(Vector3.down, forearm);
                var straight = Quaternion.LookRotation(forearm, down) * Quaternion.Inverse(Quaternion.LookRotation(along, palm)) * arm.Hand.rotation;
                var hand = Quaternion.Slerp(rot, straight, onKnob);
                arm.Hand.rotation = hand;
                palm = Palm(arm);
                Bend(index, palm, 60f, 80f, 40f);
                n = Vector3.ProjectOnPlane(PadNormal(index, palm), knobAxis).normalized;
                var last = (index.Bones[2].position + index.Bones[3].position) * 0.5f;
                var centre = last + n * (FingerRadius[2] + KnobRadius);
                Reach(arm, Vector3.Lerp(wrist, arm.Hand.position + (knob - centre), onKnob), hand, pole);
            }
            // on the way to the knob the index's bend passed through it (its tip 2.9 mm inside the knob, leftcast 1p r7):
            // the hand out of it along the knob's radius
            if (onKnob < 1f)
            {
                var knobSolid = new Solid(knob - knobAxis * half, knob + knobAxis * half, KnobRadius);
                float deep = float.MaxValue;
                var deepAt = Vector3.zero;
                for (int j = 1; j < index.Bones.Length; j++)
                    if (index.Bones[j] != null && knobSolid.Gap(index.Bones[j].position) is var gk && gk < deep)
                        (deep, deepAt) = (gk, index.Bones[j].position);
                if (deep < 0.002f)
                {
                    var kab = knobSolid.B - knobSolid.A;
                    float ku = Mathf.Clamp01(Vector3.Dot(deepAt - knobSolid.A, kab) / Mathf.Max(kab.sqrMagnitude, 1e-10f));
                    var away = deepAt - (knobSolid.A + kab * ku);
                    away = away.sqrMagnitude > 1e-10f ? away.normalized : -n;
                    var push = away * (0.002f - deep);
                    Reach(arm, arm.Hand.position + push, arm.Hand.rotation, arm.Lower.position + push);
                }
            }
            _solidCount = 0;
            _solids[_solidCount++] = new Solid(knob - knobAxis * half, knob + knobAxis * half, KnobRadius);
            _solids[_solidCount++] = new Solid(hub, knob - outward * half, 0.004f);
            _solids[0].Share = _solids[1].Share = 0.5f;
            var palmNow = Palm(arm);
            Close(arm.Fingers[1], palmNow, 0.9f);
            Close(arm.Fingers[2], palmNow, 0.95f);
            Close(arm.Fingers[3], palmNow, 1f);
            var t = arm.ThumbFinger;
            // the thumb's last phalanx flat on the knob's top (the user's drawing; aimed at one point it hooked over it):
            // its joint over the knob's outer end, its pad pressed down towards the crank's arm
            var ip = knob + outward * half + n * (KnobRadius + 0.009f);
            float distal = Vector3.Distance(t.Bones[2].position, t.Bones[3].position);
            PadThumb(t, ip, ip + (-outward * distal - n * 0.004f).normalized * distal, -n);
            // the clip's fingers away from the knob
            if (onKnob < 0.999f)
            {
                foreach (var f in arm.Fingers)
                    Blend(f, onKnob);
                Blend(t, onKnob);
            }
            _solids[0].Share = _solids[1].Share = 1f;
            _pinchIndex = (_solids[0].Gap((index.Bones[2].position + index.Bones[3].position) * 0.5f) - FingerRadius[2]) * 1000f;
            _pinchThumb = (_solids[0].Gap(t.Bones[3].position) - 0.007f) * 1000f;
            _pinchOn = onKnob;
            _leftWrist = WristBend(arm);
            _leftAxis = Vector3.Angle(arm.Hand.position - arm.Lower.position, -outward);
        }

        private float _pinchOn, _leftWrist;

        // ------------------------------------------------------------------ the key pinch on the crank's knob

        /// <summary>
        /// The crank's knob on its own spindle (a factory reel's knob part, its KnobPivot): the knob's renderers moved
        /// under a pivot that turns about the crank's axis through the knob, so a flat paddle stays in the hand as the
        /// crank goes round (real knobs turn freely on their spindles). The paddle measured from its mesh in the pivot's
        /// space: its middle, the face's normal and its width (both across the spindle), half its length along the
        /// spindle, half its thickness and half its width.
        /// </summary>
        internal sealed class KnobSpin
        {
            public Transform Pivot = null!;
            public Vector3 Centre, Face, Width, Half;
            public float Angle;
            public float Scale => Pivot.lossyScale.x;
            public Vector3 CentreW => Pivot.TransformPoint(Centre);

            /// <summary>Distance (m) from the paddle's surface, below 0 inside: a flat rectangle (along the spindle and
            /// across) thickened by half the paddle's thickness, so its edges and ends are round as the foam's are.</summary>
            public float Gap(Vector3 p)
            {
                var l = Pivot.InverseTransformPoint(p) - Centre;
                float x = Mathf.Max(0f, Mathf.Abs(l.x) - Mathf.Max(0f, Half.x - Half.y));
                float w = Mathf.Max(0f, Mathf.Abs(Vector3.Dot(l, Width)) - Mathf.Max(0f, Half.z - Half.y));
                float f = Vector3.Dot(l, Face);
                return (Mathf.Sqrt(x * x + w * w + f * f) - Half.y) * Scale;
            }
        }

        private static readonly Dictionary<Transform, KnobSpin?> Spins = new();

        /// <summary>The crank's knob spindle (made once per crank); null for a reel without a knob of its own.</summary>
        internal static KnobSpin? SpinOf(Transform? crank)
        {
            if (crank == null)
                return null;
            if (Spins.TryGetValue(crank, out var made) && (made == null || made.Pivot != null))
                return made;
            made = MakeSpin(crank);
            Spins[crank] = made;
            return made;
        }

        private static KnobSpin? MakeSpin(Transform crank)
        {
            if (ModelLibrary.Find(crank, "KnobPivot") is not { } kp || kp.parent != crank)
                return null;
            float knobR = new Vector2(kp.localPosition.y, kp.localPosition.z).magnitude;
            if (knobR < 0.01f)
                return null;
            var toCrank = crank.worldToLocalMatrix;
            var parts = new List<MeshRenderer>();
            foreach (var r in crank.GetComponentsInChildren<MeshRenderer>(true))
            {
                if (r.transform.parent != crank || r.GetComponent<MeshFilter>()?.sharedMesh is not { } mesh)
                    continue;
                var b = mesh.bounds;
                var m = toCrank * r.transform.localToWorldMatrix;
                float least = float.MaxValue;
                for (int i = 0; i < 8; i++)
                {
                    var c = m.MultiplyPoint3x4(new Vector3((i & 1) == 0 ? b.min.x : b.max.x, (i & 2) == 0 ? b.min.y : b.max.y, (i & 4) == 0 ? b.min.z : b.max.z));
                    least = Mathf.Min(least, new Vector2(c.y, c.z).magnitude);
                }
                if (least > 0.6f * knobR)
                    parts.Add(r);
            }
            if (parts.Count == 0)
                return null;
            var pivot = new GameObject("KnobSpin").transform;
            pivot.SetParent(crank, false);
            pivot.localPosition = kp.localPosition;
            pivot.localRotation = Quaternion.identity;
            pivot.localScale = Vector3.one;
            MeshFilter? best = null;
            foreach (var r in parts)
            {
                r.transform.SetParent(pivot, true);
                var mf = r.GetComponent<MeshFilter>();
                if (mf.sharedMesh.isReadable && (best == null || mf.sharedMesh.vertexCount > best.sharedMesh.vertexCount))
                    best = mf;
            }
            var k = new KnobSpin { Pivot = pivot };
            if (best == null)
            {
                // unreadable: the renderers' box, the face across the arm's radius
                var b = parts[0].bounds;
                k.Centre = pivot.InverseTransformPoint(b.center);
                k.Face = Vector3.Cross(Vector3.right, new Vector3(0f, kp.localPosition.y, kp.localPosition.z).normalized).normalized;
                k.Width = Vector3.Cross(k.Face, Vector3.right).normalized;
                var e = pivot.InverseTransformVector(b.extents);
                k.Half = new Vector3(Mathf.Abs(e.x), 0.0045f / k.Scale, 0.01f / k.Scale);
            }
            else
            {
                var to = pivot.worldToLocalMatrix * best.transform.localToWorldMatrix;
                var verts = best.sharedMesh.vertices;
                var pts = new Vector3[verts.Length];
                double cyy = 0, czz = 0, cyz = 0, my = 0, mz = 0;
                for (int i = 0; i < verts.Length; i++)
                {
                    pts[i] = to.MultiplyPoint3x4(verts[i]);
                    my += pts[i].y;
                    mz += pts[i].z;
                }
                my /= pts.Length;
                mz /= pts.Length;
                foreach (var q in pts)
                {
                    cyy += (q.y - my) * (q.y - my);
                    czz += (q.z - mz) * (q.z - mz);
                    cyz += (q.y - my) * (q.z - mz);
                }
                float th = 0.5f * Mathf.Atan2((float)(2.0 * cyz), (float)(cyy - czz));
                k.Width = new Vector3(0f, Mathf.Cos(th), Mathf.Sin(th));
                k.Face = new Vector3(0f, -Mathf.Sin(th), Mathf.Cos(th));
                var mid = new Vector3(0f, (float)my, (float)mz);
                float wide = 0f;
                foreach (var q in pts)
                    wide = Mathf.Max(wide, Mathf.Abs(Vector3.Dot(q - mid, k.Width)));
                float x0 = float.MaxValue, x1 = float.MinValue;
                foreach (var q in pts)
                    if (Mathf.Abs(Vector3.Dot(q - mid, k.Width)) > 0.6f * wide)
                    {
                        x0 = Mathf.Min(x0, q.x);
                        x1 = Mathf.Max(x1, q.x);
                    }
                k.Centre = new Vector3((x0 + x1) * 0.5f, mid.y, mid.z);
                float thick = 0f, width = 0f;
                foreach (var q in pts)
                    if (q.x >= x0 && q.x <= x1)
                    {
                        thick = Mathf.Max(thick, Mathf.Abs(Vector3.Dot(q - k.Centre, k.Face)));
                        width = Mathf.Max(width, Mathf.Abs(Vector3.Dot(q - k.Centre, k.Width)));
                    }
                k.Half = new Vector3((x1 - x0) * 0.5f, thick, width);
            }
            Debug.Log($"ANGLER knob spindle on {crank.name}: {parts.Count} parts, the paddle's middle {Mm(k.Centre * k.Scale)} mm, " +
                      $"half length {k.Half.x * k.Scale * 1000f:0.0}, thickness {k.Half.y * k.Scale * 2000f:0.0}, width {k.Half.z * k.Scale * 2000f:0.0} mm");
            return k;
        }

        /// <summary>Turns the knob on its spindle so its face's normal lies as near <paramref name="want"/> as it can.</summary>
        private static void SetSpin(KnobSpin k, Vector3 want)
        {
            var parent = k.Pivot.parent;
            var axis = parent.rotation * Vector3.right;
            var f0 = parent.rotation * k.Face;
            var w = Vector3.ProjectOnPlane(want, axis);
            if (w.sqrMagnitude < 1e-10f)
                return;
            // the face's own side always to the thumb (turned the other way up when nearer, the knob's frame flipped by
            // half a turn and the hand seemed to jump 55 mm on it)
            float a = Vector3.SignedAngle(f0, w, axis);
            k.Angle = a;
            k.Pivot.localRotation = Quaternion.AngleAxis(a, Vector3.right);
        }

        // the key pinch's tunables: the fingers' bends (deg at the three joints), the palm's tilt up, the thumb's pad
        // (FISHSIM_KEY_* override them for the pose's tuning on a built game: x,y,z in degrees or a number)
        private static readonly Vector3 KeyIndex = EnvV("FISHSIM_KEY_INDEX", new(40f, 55f, 25f)), KeyMiddle = EnvV("FISHSIM_KEY_MIDDLE", new(70f, 75f, 40f)),
            KeyRing = EnvV("FISHSIM_KEY_RING", new(76f, 80f, 42f)), KeyLittle = EnvV("FISHSIM_KEY_LITTLE", new(80f, 82f, 42f));
        // the palm down, the back of the hand to the sky (the user on 0.22.3: "the outside of the hand towards the sky, the
        // inside to the ground, not turned 90 degrees"; before: towards the angler and a little up, the back out)
        private static readonly float KeyPalmUp = EnvF("FISHSIM_KEY_PALMUP", -1f), KeyPalmBack = EnvF("FISHSIM_KEY_PALMBACK", 0f);
        // the hand no longer rolls about the knob's spindle after the forearm: it stays fixed in the reel's frame as the
        // crank goes round (the arm carries it from the shoulder, the elbow, wrist and fingers nearly still: 0.22.3)
        private static readonly bool KeyRollOn = System.Environment.GetEnvironmentVariable("FISHSIM_KEY_ROLL") == "1";
        private static readonly Vector3? KeyDirFixed = System.Environment.GetEnvironmentVariable("FISHSIM_KEY_DIR") is { Length: > 0 } ? EnvV("FISHSIM_KEY_DIR", Vector3.zero) : null;
        private const float ThumbPad = 0.0075f;

        private static Vector3 EnvV(string name, Vector3 fallback)
        {
            var v = System.Environment.GetEnvironmentVariable(name);
            var parts = v?.Split(',');
            if (parts is not { Length: 3 })
                return fallback;
            static float P(string x) => float.Parse(x, CultureInfo.InvariantCulture);
            return new Vector3(P(parts[0]), P(parts[1]), P(parts[2]));
        }

        private static float EnvF(string name, float fallback) =>
            System.Environment.GetEnvironmentVariable(name) is { Length: > 0 } v ? float.Parse(v, CultureInfo.InvariantCulture) : fallback;
        private float _keyRoll;

        /// <summary>
        /// The hand follows the arm's swing round the crank (on by default; FISHSIM_KEY_FOLLOW=0 off): the knob turns freely
        /// on its spindle, so the hand may turn about it with the forearm as the shoulder carries the arm round the knob's
        /// circle; it turns by the forearm's swing from its own mean (measured about the spindle at the end of each frame,
        /// used the next), so the wrist keeps its angle through the turn (the user on 0.22.3: the elbow, the wrist and the
        /// fingers in a fairly constant position) and the back of the hand stays towards the sky on average.
        /// </summary>
        private static readonly bool KeyFollow = System.Environment.GetEnvironmentVariable("FISHSIM_KEY_FOLLOW") != "0";
        private const float KeyFollowMax = 15f;
        private Vector3 _keyDistal0W, _keyOutwardW;
        // FISHSIM_ROLL_HUB=0: the mean's first reading the turn of the moment (before view3 r55)
        private static readonly bool RollFromHub = System.Environment.GetEnvironmentVariable("FISHSIM_ROLL_HUB") != "0";
        private float _rollMean, _rollWant, _keyRollPrev;
        private bool _keyRollPrevSet;

        /// <summary>The left hand's turn about the knob's spindle this frame (deg/s; the key pinch only).</summary>
        public float KeyRollRate { get; private set; }

        /// <summary>The left hand's turn about the knob's spindle (deg; the smoke's dumps).</summary>
        public float KeyRollNow => _keyRoll;
        private Vector3 _keyToHubW;
        // the smoke's: the blend onto the knob (first person)
        private float _onKnobNow;
        private bool _rollMeanSet;
        private static readonly float[] KeyEase = { 1f, 1.1f, 0.9f, 1.2f, 0.8f, 1.3f, 0.7f, 0.6f };
        private string _keyOtherWho = "";

        /// <summary>Which finger segment came nearest the knob (the smoke's note).</summary>
        public string KeyOtherWho => _keyOtherWho;

        // the hand's line (in the crank's frame: out along its axis, up away from the reel, ahead towards the rod's tip),
        // taken once from the forearm as it first holds the knob, then kept: the hand is fixed on the knob
        private bool _keyDirTaken, _keyLogged, _keyThumbLogged;
        private Vector3 _keyDir, _keyPalm;
        private bool _keyRefTaken;
        private Vector3 _keyRefAt;
        private Quaternion _keyRefTurn;
        private float _keyDriftMm, _keyDriftDeg, _keyFlex, _keyDev, _keyOther = float.MaxValue;

        /// <summary>The key pinch this frame for the smoke: the thumb's pad and the index finger's side from the knob
        /// (mm, below 0 inside), the other fingers' least clearance (mm), the wrist's flexion (+) / extension (-) and its
        /// radial (+) / ulnar (-) deviation (deg), the hand's drift on the knob since <see cref="KeyReset"/> (mm, deg) and
        /// how far the hand is on the knob (1 = held); Held false when not on a spindled knob.</summary>
        public (bool Held, float Thumb, float Index, float Other, float Flex, float Dev, float DriftMm, float DriftDeg) KeyState =>
            (_pinchOn > 0.999f && _keyOn, _pinchThumb, _pinchIndex, _keyOther * 1000f, _keyFlex, _keyDev, _keyDriftMm, _keyDriftDeg);

        private bool _keyOn;
        private Vector3 _keyKnob;

        /// <summary>The knob's middle while the key pinch holds it (for the smoke's close-ups).</summary>
        public Vector3? KeyKnob => _keyOn ? _keyKnob : null;

        /// <summary>The smoke's before/after: the old fingertip pinch instead of the key pinch.</summary>
        public static bool OldPinch;

        /// <summary>Starts the drift's measure again (the next held frame is the reference).</summary>
        public void KeyReset()
        {
            _keyRefTaken = false;
            _keyDriftMm = _keyDriftDeg = 0f;
        }

        /// <summary>
        /// The left hand on the crank's knob in a key pinch (the user's choice on 0.22.1, from photographs: a lateral
        /// pinch): the flat knob between the thumb's pad, flat on its outer face, and the radial side of the curled index
        /// finger's middle segment under it; the middle, ring and little fingers loosely curled under the index; the
        /// hand round the knob from outside and a little under it, its back out and a little down, the wrist straight.
        /// The hand is fixed on the knob: its turn constant in the crank's frame (the knob turning on its spindle under
        /// the thumb as the crank goes round), so the elbow and the forearm carry it round the crank's circle.
        /// Blended with the clip by <paramref name="onKnob"/>.
        /// </summary>
        private void KeyPinch(Arm arm, Vector3 wrist, Quaternion rot, Vector3 pole, KnobSpin k, Vector3 hub, Vector3 rodAxis,
            Vector3 awayFromReel, float onKnob)
        {
            _keyOn = false;
            Mark(8);
            if (arm.Fingers.Length != 4 || arm.ThumbFinger == null || onKnob <= 0.01f)
            {
                Mark(32);
                _pinchIndex = _pinchThumb = -1f;
                _pinchOn = 0f;
                return;
            }
            foreach (var f in arm.Fingers)
                Keep(f);
            Keep(arm.ThumbFinger);
            var crankAxis = k.Pivot.parent.rotation * Vector3.right;
            var c = k.CentreW;
            var outward = Vector3.Dot(c - hub, crankAxis) >= 0f ? crankAxis : -crankAxis;
            var up = Vector3.ProjectOnPlane(awayFromReel, outward).normalized;
            var fore = Vector3.Cross(up, outward);
            if (Vector3.Dot(fore, rodAxis) < 0f)
                fore = -fore;
            if (!_keyDirTaken && onKnob > 0.999f)
            {
                // the forearm as the clip (and the elbow's pole) hold it on the knob
                var d0 = (c - arm.Lower.position).normalized;
                _keyDir = new Vector3(Vector3.Dot(d0, outward), Vector3.Dot(d0, up), Vector3.Dot(d0, fore));
                // the palm towards the angler and a little up (the back of the hand out and a little down), as the body
                // stands now: kept in the crank's frame from here on (the first person's rod stands steeper in its view
                // than the world's: taken in the rod's frame the palm faced the ground there)
                var p0 = Vector3.ProjectOnPlane(-transform.forward * KeyPalmBack + Vector3.up * KeyPalmUp, d0).normalized;
                _keyPalm = new Vector3(Vector3.Dot(p0, outward), Vector3.Dot(p0, up), Vector3.Dot(p0, fore));
                _keyDirTaken = true;
                Debug.Log($"ANGLER key pinch {(FirstPerson ? "first person" : name)}: the hand's line {_keyDir.x:0.00} out, {_keyDir.y:0.00} up, {_keyDir.z:0.00} ahead");
            }
            var dirC = KeyDirFixed ?? (_keyDirTaken ? _keyDir : new Vector3(-0.8f, 0.2f, 0.55f));
            var distal0 = (outward * dirC.x + up * dirC.y + fore * dirC.z).normalized;
            _keyDistal0W = distal0;
            _keyOutwardW = outward;
            _keyToHubW = hub - c;
            if (!KeyRollOn)
                _keyRoll = KeyFollow && onKnob >= 0.999f && _rollMeanSet
                    ? Mathf.Clamp(Mathf.DeltaAngle(_rollMean, _rollWant), -KeyFollowMax, KeyFollowMax) : 0f;
            var palmC = _keyDirTaken ? _keyPalm : new Vector3(0f, -1f, 0f);
            var palmar0 = Vector3.ProjectOnPlane(outward * palmC.x + up * palmC.y + fore * palmC.z, distal0).normalized;
            var t = arm.ThumbFinger;
            var index = arm.Fingers[0];
            float scale = k.Scale;
            float forearm = Vector3.Distance(arm.Lower.position, arm.Hand.position);
            var keyPole = c - distal0 * (forearm + 0.07f) + Vector3.down * 0.06f;
            var handRest = arm.Hand.rotation;
            var hand = handRest;
            var face = up;
            // the hand rolls about the knob's spindle with the knob (it turns freely on it: the hand stays fixed on the
            // knob) to lie along the forearm: the wrist straight
            for (int pass = 0; pass < 3; pass++)
            {
                var roll = Quaternion.AngleAxis(_keyRoll, outward);
                var distal = roll * distal0;
                var palmar = roll * palmar0;
                arm.Hand.rotation = handRest;
                var along = arm.Fingers[1].Bones[0].position - arm.Hand.position;
                var palm = Palm(arm);
                if (along.sqrMagnitude < 1e-10f)
                {
                    Mark(64);
                    return;
                }
                hand = Quaternion.LookRotation(distal, palmar) * Quaternion.Inverse(Quaternion.LookRotation(along, palm)) * handRest;
                arm.Hand.rotation = hand;
                palm = Palm(arm);
                Bend(index, palm, KeyIndex.x, KeyIndex.y, KeyIndex.z);
                Bend(arm.Fingers[1], palm, KeyMiddle.x, KeyMiddle.y, KeyMiddle.z);
                Bend(arm.Fingers[2], palm, KeyRing.x, KeyRing.y, KeyRing.z);
                Bend(arm.Fingers[3], palm, KeyLittle.x, KeyLittle.y, KeyLittle.z);
                // the thumb's side of the hand: the knob's face turned to it
                var radial = Vector3.Cross(distal, palmar);
                if (Vector3.Dot(radial, t.Bones[0].position - arm.Hand.position) < 0f)
                    radial = -radial;
                SetSpin(k, radial);
                face = k.Pivot.rotation * k.Face;
                if (Vector3.Dot(face, radial) < 0f)
                    face = -face;
                c = k.CentreW;
                // the index finger's middle segment under the knob, its radial side on the knob's lower face: placed,
                // then moved by what its nearest point still lacks (the segment slants across the face)
                var m = Vector3.Lerp(index.Bones[1].position, index.Bones[2].position, 0.5f);
                var target = arm.Hand.position + (c - face * (FingerRadius[1] + k.Half.y * scale) - m);
                Reach(arm, Vector3.Lerp(wrist, target, onKnob), Quaternion.Slerp(rot, hand, onKnob), Vector3.Lerp(pole, keyPole, onKnob));
                for (int fix = 0; fix < 6; fix++)
                {
                    float gap = float.MaxValue, first = float.MaxValue;
                    for (int i = 0; i <= 4; i++)
                    {
                        gap = Mathf.Min(gap, k.Gap(Vector3.Lerp(index.Bones[1].position, index.Bones[2].position, i / 4f)) - FingerRadius[1]);
                        first = Mathf.Min(first, k.Gap(Vector3.Lerp(index.Bones[0].position, index.Bones[1].position, i / 4f)) - FingerRadius[0]);
                    }
                    var slide = Vector3.zero;
                    if (first < 0f)
                    {
                        // the knob in the crook between the first and the middle segment: the hand back from it
                        var seg = Vector3.ProjectOnPlane(index.Bones[2].position - index.Bones[1].position, face).normalized;
                        slide = -seg * (-first * 1.4f + 0.0002f);
                    }
                    if (Mathf.Abs(gap) < 1e-4f && slide == Vector3.zero)
                        break;
                    target += face * gap + slide;
                    Reach(arm, Vector3.Lerp(wrist, target, onKnob), Quaternion.Slerp(rot, hand, onKnob), Vector3.Lerp(pole, keyPole, onKnob));
                }
                // the roll that lays the hand along the forearm the arm took
                var faNow = arm.Hand.position - arm.Lower.position;
                var pd = Vector3.ProjectOnPlane(distal0, outward);
                var pf = Vector3.ProjectOnPlane(faNow, outward);
                if (!KeyRollOn || pd.sqrMagnitude < 1e-6f || pf.sqrMagnitude < 1e-6f || onKnob < 0.999f)
                    break;
                float want = Vector3.SignedAngle(pd, pf, outward);
                if (Mathf.Abs(Mathf.DeltaAngle(want, _keyRoll)) < 0.05f)
                    break;
                _keyRoll = want;
            }
            // the smoke's: how fast the hand turns about the knob's spindle (deg/s; 0 off the knob)
            bool rollHeld = onKnob >= 0.999f && _keyRollPrevSet;
            KeyRollRate = rollHeld ? Mathf.Abs(Mathf.DeltaAngle(_keyRollPrev, _keyRoll)) / Mathf.Max(HandDt, 1e-4f) : 0f;
            _keyRollPrev = _keyRoll;
            _keyRollPrevSet = onKnob >= 0.999f;
            // the middle, ring and little fingers curled loosely under the index, stopped by the knob
            {
                var palm = Palm(arm);
                var cw = k.CentreW;
                var ax = k.Pivot.rotation * Vector3.right * (k.Half.x * scale);
                var wd = k.Pivot.rotation * k.Width * (Mathf.Max(0f, k.Half.z - k.Half.y) * scale);
                float r = k.Half.y * scale;
                _solidCount = 0;
                _solids[_solidCount++] = new Solid(cw + wd - ax, cw + wd + ax, r);
                _solids[_solidCount++] = new Solid(cw - wd - ax, cw - wd + ax, r);
                _solids[_solidCount++] = new Solid(cw - ax, cw + ax, r);
                var bends = new[] { KeyMiddle, KeyRing, KeyLittle };
                for (int fi = 1; fi < 4; fi++)
                {
                    var f = arm.Fingers[fi];
                    var want = bends[fi - 1];
                    // curled loosely under the index; where that bend would enter the knob, the nearest that does not
                    foreach (float u in KeyEase)
                    {
                        Bend(f, palm, want.x * u, want.y * u, want.z * u);
                        if (Clearance(f, 0) >= 0f)
                            break;
                    }
                }
            }
            // the thumb's pad flat on the knob's outer face, its tip a little past the middle
            float distalLen = Vector3.Distance(t.Bones[2].position, t.Bones[3].position);
            var tb = Vector3.ProjectOnPlane(t.Bones[0].position - c, face).normalized;
            float press = k.Half.y * scale + ThumbPad;
            // a smaller hand's thumb may not lie where it is aimed (its joints' limits): the pad's aim is moved by the gap
            // found, and the tip slides back along the knob when lifting no longer helps
            float slideTip = 0f;
            var trace = _keyThumbLogged ? null : new System.Text.StringBuilder();
            for (int fix = 0; fix < 10; fix++)
            {
                var lift = face * press;
                var along = tb * slideTip;
                PadThumb(t, c + lift + along + tb * (distalLen * 0.65f), c + lift + along - tb * (distalLen * 0.35f), -face);
                float tg = float.MaxValue;
                int worst = 0;
                for (int i = 0; i <= 4; i++)
                {
                    float g = k.Gap(Vector3.Lerp(t.Bones[2].position, t.Bones[3].position, i / 4f)) - ThumbPad;
                    if (g < tg)
                    {
                        tg = g;
                        worst = i;
                    }
                }
                trace?.Append($" {tg * 1000f:0.00}@{worst}");
                if (tg >= 0f && tg < 1e-4f)
                    break;
                press -= tg;
                // tb points from the knob's middle towards the thumb's root: a tip that cannot lie flat (a thumb too short to
                // reach the aim) is aimed nearer its root, a joint that sinks in is aimed further out
                if (fix >= 2 && tg < 0f)
                    slideTip += (worst >= 2 ? -tg : tg) * 2f;
            }
            if (trace != null && onKnob > 0.999f)
            {
                _keyThumbLogged = true;
                Debug.Log($"ANGLER key pinch {(FirstPerson ? "first person" : name)} thumb fit (mm @ point 0 joint .. 4 tip):{trace}, press {press * 1000f:0.0} mm, slide {slideTip * 1000f:0.0} mm");
            }
            if (onKnob < 0.999f)
            {
                foreach (var f in arm.Fingers)
                    Blend(f, onKnob);
                Blend(t, onKnob);
            }
            // the measures: contacts, the other fingers' clearance, the wrist, the hand's drift on the knob
            float idx = float.MaxValue, thumb = float.MaxValue, other = float.MaxValue;
            _keyOtherWho = "";
            for (int i = 0; i <= 4; i++)
            {
                float u = i / 4f;
                idx = Mathf.Min(idx, k.Gap(Vector3.Lerp(index.Bones[1].position, index.Bones[2].position, u)) - FingerRadius[1]);
                thumb = Mathf.Min(thumb, k.Gap(Vector3.Lerp(t.Bones[2].position, t.Bones[3].position, u)) - ThumbPad);
            }
            for (int fi = 0; fi < 4; fi++)
                for (int sg = 0; sg < 3; sg++)
                {
                    if (fi == 0 && sg == 1)
                        continue;
                    var f = arm.Fingers[fi];
                    for (int i = 0; i <= 3; i++)
                    {
                        float g0 = k.Gap(Vector3.Lerp(f.Bones[sg].position, f.Bones[sg + 1].position, i / 3f)) - FingerRadius[sg];
                        if (g0 < other)
                            (other, _keyOtherWho) = (g0, $"finger {fi} segment {sg}");
                    }
                }
            _pinchIndex = idx * 1000f;
            _pinchThumb = thumb * 1000f;
            _keyOther = other;
            _pinchOn = onKnob;
            _keyOn = true;
            Mark(16);
            _keyKnob = c;
            CrankPhase = Mathf.Repeat(Vector3.SignedAngle(up, Vector3.ProjectOnPlane(c - hub, outward), outward), 360f);
            var fa = (arm.Hand.position - arm.Lower.position).normalized;
            var hd = (arm.Fingers[1].Bones[0].position - arm.Hand.position).normalized;
            var ep = Vector3.ProjectOnPlane(Palm(arm), fa).normalized;
            var er = Vector3.Cross(fa, ep);
            if (Vector3.Dot(er, t.Bones[0].position - arm.Hand.position) < 0f)
                er = -er;
            _keyFlex = Mathf.Atan2(Vector3.Dot(hd, ep), Vector3.Dot(hd, fa)) * Mathf.Rad2Deg;
            _keyDev = Mathf.Atan2(Vector3.Dot(hd, er), Vector3.Dot(hd, fa)) * Mathf.Rad2Deg;
            _leftWrist = WristBend(arm);
            _leftAxis = Vector3.Angle(arm.Hand.position - arm.Lower.position, -outward);
            if (onKnob > 0.999f && !_keyLogged)
            {
                _keyLogged = true;
                Vector3 C(Vector3 v) => new Vector3(Vector3.Dot(v, outward), Vector3.Dot(v, up), Vector3.Dot(v, fore));
                var hdN = (arm.Fingers[1].Bones[0].position - arm.Hand.position).normalized;
                Debug.Log($"ANGLER key pinch {(FirstPerson ? "first person" : name)} held (out, up, ahead): hand {C(hdN):F2}, palm {C(Palm(arm)):F2}, face {C(face):F2}, " +
                          $"thumb tip {C(t.Bones[3].position - c) * 1000f:F0} mm, index middle {C(Vector3.Lerp(index.Bones[1].position, index.Bones[2].position, 0.5f) - c) * 1000f:F0} mm, " +
                          $"wrist {C(arm.Hand.position - c) * 1000f:F0} mm, elbow {C(arm.Lower.position - c) * 1000f:F0} mm, world up {C(Vector3.up):F2}, roll {_keyRoll:0} deg");
            }
            if (onKnob > 0.999f)
            {
                var at = k.Pivot.InverseTransformPoint(arm.Hand.position) * scale;
                var turn = Quaternion.Inverse(k.Pivot.rotation) * arm.Hand.rotation;
                if (!_keyRefTaken)
                {
                    (_keyRefAt, _keyRefTurn, _keyRefTaken) = (at, turn, true);
                }
                else
                {
                    _keyDriftMm = Mathf.Max(_keyDriftMm, Vector3.Distance(at, _keyRefAt) * 1000f);
                    _keyDriftDeg = Mathf.Max(_keyDriftDeg, Quaternion.Angle(turn, _keyRefTurn));
                }
            }
        }

        private string LeftFingers()
        {
            if (_left == null || _left.Fingers.Length != 4)
                return "-";
            var f = _left.Fingers;
            return $"{f[0].Angle[0]:0}/{f[0].Angle[1]:0}/{f[0].Angle[2]:0} {f[1].Angle[0]:0}/{f[1].Angle[1]:0}/{f[1].Angle[2]:0} " +
                   $"{f[2].Angle[0]:0}/{f[2].Angle[1]:0}/{f[2].Angle[2]:0} {f[3].Angle[0]:0}/{f[3].Angle[1]:0}/{f[3].Angle[2]:0}";
        }

        /// <summary>The wrist's bend (deg): the forearm's line against the hand's middle line.</summary>
        private static float WristBend(Arm arm) =>
            Vector3.Angle(arm.Hand.position - arm.Lower.position, arm.Fingers[1].Bones[0].position - arm.Hand.position);

        /// <summary>The index finger's pad: 5 mm back from its tip.</summary>
        private static Vector3 IndexPad(Finger f) => f.Bones[3].position - (f.Bones[3].position - f.Bones[2].position).normalized * 0.005f;

        /// <summary>Which way the finger's last pad faces: the palm's normal turned by the finger's whole bend.</summary>
        private static Vector3 PadNormal(Finger f, Vector3 palm)
        {
            var axis = Vector3.Cross(f.Bones[1].position - f.Bones[0].position, palm);
            // the first segment is bent already: its bend axis is the same, the pad turned by all three joints' angles
            return axis.sqrMagnitude < 1e-12f ? palm : Quaternion.AngleAxis(f.Angle[0] + f.Angle[1] + f.Angle[2], axis.normalized) * palm;
        }

        private static void Keep(Finger f)
        {
            for (int j = 0; j < 3; j++)
                f.Clip[j] = f.Bones[j].localRotation;
        }

        private static void Blend(Finger f, float w)
        {
            for (int j = 0; j < 3; j++)
                f.Bones[j].localRotation = Quaternion.Slerp(f.Clip[j], f.Bones[j].localRotation, w);
        }

        /// <summary>A finger straight (at rest) and bent at its three joints towards the palm by the angles (deg).</summary>
        private static void Bend(Finger f, Vector3 palm, float k0, float k1, float k2)
        {
            for (int j = 0; j < 3; j++)
                f.Bones[j].localRotation = f.Rest[j];
            var axis = Vector3.Cross(f.Bones[1].position - f.Bones[0].position, palm);
            if (axis.sqrMagnitude < 1e-12f)
                return;
            axis.Normalize();
            f.Bones[0].rotation = Quaternion.AngleAxis(k0, axis) * f.Bones[0].rotation;
            f.Bones[1].rotation = Quaternion.AngleAxis(k1, axis) * f.Bones[1].rotation;
            f.Bones[2].rotation = Quaternion.AngleAxis(k2, axis) * f.Bones[2].rotation;
            f.Angle[0] = k0;
            f.Angle[1] = k1;
            f.Angle[2] = k2;
        }

        /// <summary>How far a segment of the finger keeps off the solids (m, below 0 inside).</summary>
        private float SegmentClearance(Finger f, int s)
        {
            float worst = float.MaxValue;
            var p0 = f.Bones[s].position;
            var p1 = f.Bones[s + 1].position;
            for (int k = 1; k <= 3; k++)
            {
                var p = Vector3.Lerp(p0, p1, k / 3f);
                for (int i = 0; i < _solidCount; i++)
                    worst = Mathf.Min(worst, _solids[i].Gap(p) - FingerRadius[s] * _solids[i].Share);
            }
            return worst;
        }

        private float Clearance(Finger f, int from)
        {
            float worst = float.MaxValue;
            for (int s = from; s < 3; s++)
                worst = Mathf.Min(worst, SegmentClearance(f, s));
            return worst;
        }

        /// <summary>
        /// Closes a finger as a hand does round a bar: all its joints together (up to <paramref name="max"/> of a fist)
        /// until a segment touches; the joints past that segment go on until the next one touches, and so on.
        /// </summary>
        private void Close(Finger f, Vector3 palm, float max)
        {
            float a0 = 0f, a1 = 0f, a2 = 0f;
            f.Touch = false;
            for (int start = 0; start < 3; start++)
            {
                float s0 = a0, s1 = a1, s2 = a2;
                float e0 = start <= 0 ? Flex[0] * max : a0, e1 = start <= 1 ? Flex[1] * max : a1, e2 = Flex[2] * max;
                float lo = 0f, hi = -1f;
                for (int step = 1; step <= 10; step++)
                {
                    float u = step / 10f;
                    Bend(f, palm, Mathf.Lerp(s0, e0, u), Mathf.Lerp(s1, e1, u), Mathf.Lerp(s2, e2, u));
                    if (Clearance(f, start) < 0f)
                    {
                        hi = u;
                        break;
                    }
                    lo = u;
                }
                if (hi > 0f)
                    for (int i = 0; i < 4; i++)
                    {
                        float mid = (lo + hi) * 0.5f;
                        Bend(f, palm, Mathf.Lerp(s0, e0, mid), Mathf.Lerp(s1, e1, mid), Mathf.Lerp(s2, e2, mid));
                        if (Clearance(f, start) < 0f) hi = mid;
                        else lo = mid;
                    }
                (a0, a1, a2) = (Mathf.Lerp(s0, e0, lo), Mathf.Lerp(s1, e1, lo), Mathf.Lerp(s2, e2, lo));
                Bend(f, palm, a0, a1, a2);
                if (hi < 0f)
                    break;
                f.Touch = true;
                // the segment that touched: the joints up to it stay, the ones past it close on
                int touched = start;
                float least = float.MaxValue;
                for (int sgm = start; sgm < 3; sgm++)
                {
                    float own = SegmentClearance(f, sgm);
                    if (own < least)
                        (least, touched) = (own, sgm);
                }
                start = touched;
            }
        }


        /// <summary>
        /// The thumb's last phalanx laid along a surface: its joint at <paramref name="ip"/> and its tip at
        /// <paramref name="tip"/>. The knuckle bends (towards <paramref name="toward"/>) until the root reaches the joint at
        /// the metacarpal and first phalanx's span, the metacarpal turns the joint onto <paramref name="ip"/>, the last
        /// phalanx turns its tip onto <paramref name="tip"/>.
        /// </summary>
        private static void PadThumb(Finger t, Vector3 ip, Vector3 tip, Vector3 toward)
        {
            for (int j = 0; j < 3; j++)
                t.Bones[j].localRotation = t.Rest[j];
            float want = Vector3.Distance(t.Bones[0].position, ip);
            var axis = Vector3.Cross(t.Bones[2].position - t.Bones[1].position, toward);
            if (axis.sqrMagnitude > 1e-12f)
            {
                axis.Normalize();
                var r1 = t.Bones[1].rotation;
                float lo = 0f, hi = 1f;
                for (int i = 0; i < 10; i++)
                {
                    float mid = (lo + hi) * 0.5f;
                    t.Bones[1].rotation = Quaternion.AngleAxis(mid * 70f, axis) * r1;
                    if (Vector3.Distance(t.Bones[2].position, t.Bones[0].position) > want) lo = mid;
                    else hi = mid;
                }
                t.Bones[1].rotation = Quaternion.AngleAxis(lo * 70f, axis) * r1;
            }
            void Turn(Transform bone, Vector3 end, Vector3 to)
            {
                var from = end - bone.position;
                var aim = to - bone.position;
                if (from.sqrMagnitude > 1e-10f && aim.sqrMagnitude > 1e-10f)
                    bone.rotation = Quaternion.FromToRotation(from, aim) * bone.rotation;
            }
            Turn(t.Bones[0], t.Bones[2].position, ip);
            Turn(t.Bones[2], t.Bones[3].position, tip);
        }


        /// <summary>
        /// The handle's radius where the hand holds it, measured once per rod model on its meshes in the rod's frame
        /// (the 85th percentile of the vertices' distances from the axis within 4 cm of the hand); 14.3 mm (the Meshy
        /// rods' grip) when the meshes cannot be read.
        /// </summary>
        private static readonly Dictionary<Transform, float> ButtYs = new();

        /// <summary>The butt's end on the handle's axis (the lowest point of the rod's model along the frame's up, among
        /// the vertices within 35 mm of the axis), in the frame's units; cached per model.</summary>
        private static float ButtYOf(Transform rod, Transform frame)
        {
            var model = rod.childCount > 0 && rod.name == "RodModel" ? rod.GetChild(0) : rod;
            if (ButtYs.TryGetValue(model, out var y))
                return y;
            y = float.MaxValue;
            var toFrame = frame.worldToLocalMatrix;
            foreach (var mf in model.GetComponentsInChildren<MeshFilter>(true))
            {
                var mesh = mf.sharedMesh;
                if (mesh == null || !mesh.isReadable)
                    continue;
                var m = toFrame * mf.transform.localToWorldMatrix;
                foreach (var v in mesh.vertices)
                {
                    var q = m.MultiplyPoint3x4(v);
                    if (q.x * q.x + q.z * q.z < 0.035f * 0.035f)
                        y = Mathf.Min(y, q.y);
                }
            }
            if (y == float.MaxValue)
                y = 0f;
            ButtYs[model] = y;
            return y;
        }

        /// <summary>The nearest distance between segments p0-p1 and q0-q1.</summary>
        private static float SegmentGap(Vector3 p0, Vector3 p1, Vector3 q0, Vector3 q1)
        {
            var d1 = p1 - p0; var d2 = q1 - q0; var r = p0 - q0;
            float a = Vector3.Dot(d1, d1), e = Vector3.Dot(d2, d2), f = Vector3.Dot(d2, r);
            float sc, tc;
            if (a < 1e-10f && e < 1e-10f) return r.magnitude;
            if (a < 1e-10f) { sc = 0f; tc = Mathf.Clamp01(f / e); }
            else
            {
                float c = Vector3.Dot(d1, r);
                if (e < 1e-10f) { tc = 0f; sc = Mathf.Clamp01(-c / a); }
                else
                {
                    float b = Vector3.Dot(d1, d2), den = a * e - b * b;
                    sc = den > 1e-10f ? Mathf.Clamp01((b * f - c * e) / den) : 0f;
                    tc = (b * sc + f) / e;
                    if (tc < 0f) { tc = 0f; sc = Mathf.Clamp01(-c / a); }
                    else if (tc > 1f) { tc = 1f; sc = Mathf.Clamp01((b - c) / a); }
                }
            }
            return (p0 + d1 * sc - (q0 + d2 * tc)).magnitude;
        }

        /// <summary>The forearm with its sleeve (m) the butt must pass: the cuff's radius a little under the elbow.</summary>
        private const float ForearmClear = 0.047f;

        /// <summary>How far the butt passed the right forearm last frame (m; negative: through the sleeve).</summary>
        public float ButtGap { get; private set; } = 1f;

        private float _buttSwivel;

        /// <summary>FISHSIM_BUTT_CLEAR=1: the elbow also turned off the butt (off: the user on 0.22.3 wants the sleeve to
        /// give a little where the rod presses it, the hand and the arm as they are; <see cref="SleeveGive"/>).</summary>
        public static bool ButtClearOn = System.Environment.GetEnvironmentVariable("FISHSIM_BUTT_CLEAR") == "1";

        /// <summary>
        /// The rod's butt kept out of the right forearm (the user on 0.22.3: "the shirt goes through the rod" lifting the
        /// rod): the hand stays fixed on the handle (its grip), the elbow turned about the line from the shoulder to the
        /// wrist, the least that brings the forearm with its sleeve (<see cref="ForearmClear"/>) clear of the butt behind
        /// the hand (in the world body and the anglers within the elbows' rule); eased back towards no turn when clear.
        /// </summary>
        private void ClearButt(Arm arm, Transform rod, Transform frame)
        {
            var h = arm.Hand.position;
            float yHand = frame.InverseTransformPoint(h).y;
            float yEnd = ButtYOf(rod, frame);
            float yTop = yHand - 0.06f;
            if (yEnd > yTop - 0.01f)
            {
                ButtGap = 1f;
                return;
            }
            var b0 = frame.TransformPoint(new Vector3(0f, yTop, 0f));
            var b1 = frame.TransformPoint(new Vector3(0f, yEnd, 0f));
            float rb = HandleRadiusOf(rod, frame, (yTop + yEnd) * 0.5f) * frame.lossyScale.y;
            float need = ForearmClear + rb;
            var sh = arm.Upper.position;
            var elbow0 = arm.Lower.position;
            float Gap(Vector3 e) => SegmentGap(e, h, b0, b1) - need;
            var axis = (h - sh).normalized;
            var (drop0, angle0) = ElbowOf(arm);
            bool rule = !FirstPerson;
            float minDrop = Mathf.Min(ElbowMinDrop, drop0) - 0.002f, maxAngle = Mathf.Max(ElbowMaxAngle, angle0) + 0.2f;
            bool Allowed(Vector3 e)
            {
                if (!rule) return true;
                var ev = e - sh;
                return -Vector3.Dot(ev, TorsoUp) >= minDrop && Vector3.Angle(ev, -TorsoUp) <= maxAngle;
            }
            Vector3 Turned(float deg) => sh + Quaternion.AngleAxis(deg, axis) * (elbow0 - sh);
            float gap0 = Gap(elbow0);
            if (!ButtClearOn)
            {
                ButtGap = gap0;
                return;
            }
            float target = 0f;
            if (gap0 < 0f || Mathf.Abs(_buttSwivel) > 0.01f)
            {
                // the least turn that clears it (the side the last frame took first)
                float best = float.MaxValue, bestGap = gap0;
                for (float deg = 0f; deg <= 90.01f; deg += 3f)
                    foreach (float sgn in _buttSwivel >= 0f ? new[] { 1f, -1f } : new[] { -1f, 1f })
                    {
                        float d = deg * sgn;
                        var e = Turned(d);
                        if (!Allowed(e))
                            continue;
                        float g = Gap(e);
                        if (g >= 0f && Mathf.Abs(d) < best)
                        {
                            best = Mathf.Abs(d);
                            target = d;
                        }
                        else if (best == float.MaxValue && g > bestGap)
                        {
                            bestGap = g;
                            target = d;
                        }
                    }
            }
            // eased (no jump of the sleeve in the view), quick enough to stay out of the butt
            _buttSwivel = Mathf.MoveTowardsAngle(_buttSwivel, target, 400f * HandDt);
            if (Mathf.Abs(_buttSwivel) > 0.01f)
            {
                var rot = arm.Hand.rotation;
                Reach(arm, h, rot, Turned(_buttSwivel));
                if (RomShare(WristAngles(arm)) > WristShare && RomShare(WristAngles(arm)) > 0f)
                {
                    // the wrist out of its range there: half the turn
                    _buttSwivel *= 0.5f;
                    Reach(arm, h, rot, Turned(_buttSwivel));
                }
            }
            ButtGap = Gap(arm.Lower.position);
            if (ButtLog && gap0 < 0f && Time.unscaledTime >= _buttLogAt)
            {
                _buttLogAt = Time.unscaledTime + 1f;
                var fa = (h - arm.Lower.position).normalized;
                var bd = (b1 - b0).normalized;
                Debug.Log($"ANGLER butt {(FirstPerson ? "first person" : name)}: gap {gap0 * 1000f:0} mm before, {ButtGap * 1000f:0} mm after a turn of {_buttSwivel:0} deg (wanted {target:0}), " +
                          $"forearm to butt {Vector3.Angle(fa, -bd):0} deg, shoulder-wrist to butt {Vector3.Angle((h - sh).normalized, -bd):0} deg, butt {(yTop - yEnd) * 1000f:0} mm long, radius {rb * 1000f:0.0} mm, wrist {RomShare(WristAngles(arm)) * 100f:0} %");
            }
        }

        private float _buttLogAt;
        private static readonly bool ButtLog = System.Environment.GetEnvironmentVariable("FISHSIM_SMOKE") == "1";

        /// <summary>
        /// The smoke's check of the clothes against the rod (the user on 0.22.3): the shirt's and the vest's vertices as
        /// skinned now against the rod's capsules (the butt and the rear grip, the handle by the reel, the blank to the
        /// tip): the deepest a vertex lies inside one (mm, 0 = none) and where.
        /// </summary>
        /// <summary>The rod as capsules (world): the butt behind the hand, the fore grip ahead of it, the blank to the tip.</summary>
        private bool RodCapsules(List<(Vector3 A, Vector3 B, float R, string Name)> caps)
        {
            caps.Clear();
            Transform? frame, rod;
            if (FirstPerson) { frame = Rod?.Frame; rod = Rod?.RodModelRoot; }
            else { frame = _clipRod; rod = _npcRod != null ? _npcRod : _clipRod; }
            if (frame == null || rod == null || _right == null)
                return false;
            float yEnd = ButtYOf(rod, frame);
            float yHand = frame.InverseTransformPoint(_right.Hand.position).y;
            float yFore = yHand + 0.25f;
            float scale = frame.lossyScale.y;
            caps.Add((frame.TransformPoint(new Vector3(0f, yEnd, 0f)), frame.TransformPoint(new Vector3(0f, yHand - 0.06f, 0f)),
                HandleRadiusOf(rod, frame, (yEnd + yHand - 0.06f) * 0.5f) * scale, "butt"));
            caps.Add((frame.TransformPoint(new Vector3(0f, yHand + 0.06f, 0f)), frame.TransformPoint(new Vector3(0f, yFore, 0f)),
                HandleRadiusOf(rod, frame, yHand + 0.15f) * scale, "fore grip"));
            if (TipPoint is Vector3 t)
                caps.Add((frame.TransformPoint(new Vector3(0f, yFore, 0f)), t, 0.004f, "blank"));
            return true;
        }

        private readonly List<Vector3> _skinRest = new();
        private readonly List<BoneWeight> _skinWeights = new();
        private Matrix4x4[] _skinMats = System.Array.Empty<Matrix4x4>();

        /// <summary>The renderer's vertices in world space by the skinning's own sum (bones x bind poses), with the give's
        /// shape when the part has one: the vertex as the GPU draws it whatever the parents' scale.</summary>
        private void SkinnedWorld(SkinnedMeshRenderer r, List<Vector3> into)
        {
            into.Clear();
            var mesh = r.sharedMesh;
            var bones = r.bones;
            var bind = mesh.bindposes;
            if (_skinMats.Length < bones.Length)
                _skinMats = new Matrix4x4[bones.Length];
            for (int b = 0; b < bones.Length && b < bind.Length; b++)
                _skinMats[b] = bones[b] != null ? bones[b].localToWorldMatrix * bind[b] : Matrix4x4.identity;
            mesh.GetVertices(_skinRest);
            mesh.GetBoneWeights(_skinWeights);
            Give? give = null;
            if (_gives != null)
                foreach (var g in _gives)
                    if (g.R == r && g.Shape)
                        give = g;
            for (int v = 0; v < _skinRest.Count; v++)
            {
                var bw = _skinWeights[v];
                var m = Scale(_skinMats[bw.boneIndex0], bw.weight0);
                if (bw.weight1 > 0f) AddScaled(ref m, _skinMats[bw.boneIndex1], bw.weight1);
                if (bw.weight2 > 0f) AddScaled(ref m, _skinMats[bw.boneIndex2], bw.weight2);
                if (bw.weight3 > 0f) AddScaled(ref m, _skinMats[bw.boneIndex3], bw.weight3);
                var p = _skinRest[v];
                if (give != null)
                    p += give.Shown[v];
                into.Add(m.MultiplyPoint3x4(p));
            }
        }

        private static bool IsCloth(Renderer r)
        {
            foreach (var m in r.sharedMaterials)
                if (m != null && (m.name.Contains("shirt") || m.name.Contains("vest") || m.name.Contains("outfit") || m.name.Contains("sleeve")))
                    return true;
            return false;
        }

        private readonly List<(Vector3 A, Vector3 B, float R, string Name)> _caps = new();

        // ------------------------------------------------------------------ the smoke's legs and left-hand review
        private readonly List<Vector3> _nearVerts = new();
        private readonly List<BoneWeight> _nearWeights = new();
        private readonly List<Vector3> _reelVerts = new(), _reelNormals = new();

        /// <summary>
        /// The body against <paramref name="cam"/> (the smoke's legs review, Dostęp on 0.22.3): the nearest drawn vertex of
        /// the body (its part and bone), the vertices nearer than the near plane in front of the camera (cut open in the
        /// view), the rod's and the reel's nearest bounds, and what is hidden (the head's parts, coarser levels).
        /// </summary>
        public (float Nearest, int Inside, string Report) NearCamera(Camera cam)
        {
            var eye = cam.transform.position;
            float near = cam.nearClipPlane, best = float.MaxValue;
            int inside = 0;
            string bestAt = "none";
            var hidden = new List<string>();
            var shown = new List<string>();
            foreach (var r in _model.GetComponentsInChildren<SkinnedMeshRenderer>(true))
            {
                if (r.sharedMesh == null)
                    continue;
                if (!r.gameObject.activeInHierarchy)
                {
                    hidden.Add(r.gameObject.name + " (inactive)");
                    continue;
                }
                if (_lodOff.Contains(r) || r.gameObject.name.Contains("_LOD"))
                    continue;
                if (FirstPerson && HideHead && _headParts.Contains(r))
                {
                    hidden.Add(r.gameObject.name + " (head)");
                    continue;
                }
                if (!FirstPerson && !r.enabled)
                {
                    hidden.Add(r.gameObject.name + " (off)");
                    continue;
                }
                shown.Add(r.gameObject.name);
                SkinnedWorld(r, _nearVerts);
                r.sharedMesh.GetBoneWeights(_nearWeights);
                var bones = r.bones;
                for (int v = 0; v < _nearVerts.Count; v++)
                {
                    var d = _nearVerts[v] - eye;
                    float dist = d.magnitude;
                    var local = cam.transform.InverseTransformDirection(d);
                    if (local.z > 0f && local.z < near)
                        inside++;
                    if (dist < best)
                    {
                        best = dist;
                        int bi = v < _nearWeights.Count ? _nearWeights[v].boneIndex0 : -1;
                        bestAt = $"{r.gameObject.name} by {(bi >= 0 && bi < bones.Length && bones[bi] != null ? bones[bi].name : "?")}, {(local.z > 0f ? "in front" : "behind")}";
                    }
                }
            }
            string gear = "";
            if (FirstPerson && Rod != null)
            {
                float rodD = float.MaxValue, reelD = float.MaxValue;
                if (Rod.RodModelRoot is { } rm)
                    foreach (var r in rm.GetComponentsInChildren<Renderer>(false))
                        rodD = Mathf.Min(rodD, Mathf.Sqrt(r.bounds.SqrDistance(eye)));
                if (Rod.ReelModelRoot is { } re)
                    foreach (var r in re.GetComponentsInChildren<Renderer>(false))
                        reelD = Mathf.Min(reelD, Mathf.Sqrt(r.bounds.SqrDistance(eye)));
                gear = $", the rod's bounds {rodD:0.000} m, the reel's {reelD:0.000} m";
            }
            int lods = _lodOff.Count;
            return (best, inside, $"nearest body vertex {best:0.000} m ({bestAt}), near plane {near:0.000} m, {inside} vertices inside it in front{gear}; drawn: {string.Join(", ", shown)}; hidden: {(hidden.Count == 0 ? "none" : string.Join(", ", hidden))}, {lods} coarser levels off");
        }

        /// <summary>Where a bone is in <paramref name="cam"/>'s view (viewport x, y; z the depth) and its height over <paramref name="ground"/>.</summary>
        public string BoneInView(Camera cam, string bone, System.Func<float, float, float> ground)
        {
            if (Bone(bone) is not { } b)
                return $"{bone} -";
            var vp = cam.WorldToViewportPoint(b.position);
            bool inFrame = vp.z > 0f && vp.x >= 0f && vp.x <= 1f && vp.y >= 0f && vp.y <= 1f;
            return $"{bone} {(inFrame ? "in frame" : "out")} ({vp.x:0.00}, {vp.y:0.00}) {(b.position.y - ground(b.position.x, b.position.z)) * 100f:0.0} cm up";
        }

        /// <summary>
        /// The left hand in the cast (the smoke's review, Dostęp on 0.22.3), one line a frame: the wrist in the reel's
        /// frame (mm from the reel's foot, along the rod's x/y/z), its distance from the knob, whether it holds it, the
        /// fingers' least clearance from the rod's capsules and from the reel's surface (negative: inside), the bail.
        /// </summary>
        /// <summary>LeftInCast's numbers (mm): the left fingers' least clearance from the rod's capsules and the reel's
        /// surface (below 0 inside), the nearest finger from the butt's surface, the index tip from the bail's wire.</summary>
        public float CastRodGap, CastReelGap, CastButtGap, CastBailGap;

        /// <summary>A mesh of the reel's level drawn at the camera: not in a LODGroup's level other than its current one
        /// (the first person sees the reel within a metre: level 0; the world body's clip reel has no LODGroup).</summary>
        private bool DrawnLevel(MeshFilter mf)
        {
            if (mf.GetComponentInParent<LODGroup>() is not { } group || mf.GetComponent<Renderer>() is not { } r)
                return true;
            var lods = group.GetLODs();
            for (int i = 1; i < lods.Length; i++)
                if (System.Array.IndexOf(lods[i].renderers, r) >= 0 && System.Array.IndexOf(lods[0].renderers, r) < 0)
                    return false;
            return true;
        }

        /// <summary>LeftInCast's left wrist from the reel's foot in the rod's frame (mm).</summary>
        public Vector3 CastWristOnRod;

        public (Vector3 Wrist, string Report) LeftInCast(Camera cam)
        {
            if (_left == null || Rod == null)
                return (Vector3.zero, "no left arm");
            Transform frame = FirstPerson ? Rod.Frame! : _clipRod;
            var foot = FirstPerson ? Rod.ReelFootPoint : (_clipReel != null ? _clipReel.position : frame.position);
            var knob = FirstPerson ? Rod.GripLeft.position : _clipCrank.TransformPoint(_knobLocal);
            var w = _left.Hand.position;
            var rel = frame.InverseTransformDirection(w - foot) * 1000f;
            float toKnob = Vector3.Distance(w, knob) * 1000f;
            var vp = cam.WorldToViewportPoint(w);
            bool inFrame = vp.z > 0f && vp.x >= 0f && vp.x <= 1f && vp.y >= 0f && vp.y <= 1f;
            // the fingers' joints against the rod (butt, fore grip, blank capsules)
            float capMin = float.MaxValue, buttMin = float.MaxValue;
            string capAt = "-";
            if (RodCapsules(_caps))
                foreach (var f in _left.Fingers)
                    for (int j = 1; j < f.Bones.Length; j++)
                        if (f.Bones[j] != null)
                            foreach (var c in _caps)
                            {
                                var p = f.Bones[j].position;
                                var ab = c.B - c.A;
                                float t = Mathf.Clamp01(Vector3.Dot(p - c.A, ab) / Mathf.Max(ab.sqrMagnitude, 1e-9f));
                                float d = Vector3.Distance(p, c.A + ab * t) - c.R;
                                if (c.Name == "butt")
                                    buttMin = Mathf.Min(buttMin, d);
                                if (d < capMin)
                                {
                                    capMin = d;
                                    capAt = $"{f.Bones[j].name} on the {c.Name}";
                                }
                            }
            // and against the reel's surface: the nearest vertex, inside when the joint lies behind its normal
            float reelMin = float.MaxValue, bailMin = float.MaxValue;
            string reelAt = "-";
            var reelRoot = FirstPerson ? Rod.ReelModelRoot : _clipReel;
            if (reelRoot != null)
                foreach (var mf in reelRoot.GetComponentsInChildren<MeshFilter>(false))
                {
                    // the level of detail drawn only (the factory reel's LODGroup keeps its coarser levels active: the
                    // index read 2.8 mm "inside" the knob's LOD2 while it touched the drawn LOD0, leftcast r49/r51)
                    if (mf.sharedMesh == null || !DrawnLevel(mf))
                        continue;
                    var m = mf.transform.localToWorldMatrix;
                    mf.sharedMesh.GetVertices(_reelVerts);
                    mf.sharedMesh.GetNormals(_reelNormals);
                    var bb = mf.GetComponent<Renderer>() is { } rr ? rr.bounds : new Bounds(mf.transform.position, Vector3.one);
                    if (mf.gameObject.name.Contains("Bail") && _left.Fingers.Length > 0 && _left.Fingers[0].Bones[^1] is { } tip)
                    {
                        var tl = mf.transform.InverseTransformPoint(tip.position);
                        float bestBail = float.MaxValue;
                        for (int v = 0; v < _reelVerts.Count; v++)
                            bestBail = Mathf.Min(bestBail, (_reelVerts[v] - tl).sqrMagnitude);
                        if (bestBail < float.MaxValue)
                            bailMin = Mathf.Min(bailMin, Mathf.Sqrt(bestBail) * mf.transform.lossyScale.x);
                    }
                    bb.Expand(0.04f);
                    foreach (var f in _left.Fingers)
                        for (int j = 1; j < f.Bones.Length; j++)
                        {
                            if (f.Bones[j] == null)
                                continue;
                            var p = f.Bones[j].position;
                            if (!bb.Contains(p))
                                continue;
                            float bestD = float.MaxValue;
                            int bi = -1;
                            var lp = m.inverse.MultiplyPoint3x4(p);
                            for (int v = 0; v < _reelVerts.Count; v++)
                            {
                                float d = (_reelVerts[v] - lp).sqrMagnitude;
                                if (d < bestD) { bestD = d; bi = v; }
                            }
                            if (bi < 0)
                                continue;
                            var vw = m.MultiplyPoint3x4(_reelVerts[bi]);
                            var nw = bi < _reelNormals.Count ? m.MultiplyVector(_reelNormals[bi]).normalized : Vector3.up;
                            // inside: behind the nearest vertex's normal and, as that misjudges thin parts (the bail's wire, the
                            // crank's arm: "30 mm inside" a 3 mm wire), inside the closed surface by the rays' crossings
                            // (odd, two of three directions)
                            bool behind = Vector3.Dot(p - vw, nw) < 0f;
                            float signed = Vector3.Distance(p, vw) * (behind && InsideMesh(mf.sharedMesh, lp) ? -1f : 1f);
                            if (signed < reelMin)
                            {
                                reelMin = signed;
                                reelAt = $"{f.Bones[j].name} on {mf.gameObject.name}" + (FirstPerson && SpinOf(Rod.CrankPivot) is { } sk
                                    ? $"; the knob's model {(sk.Gap(p) * 1000f):0.0} mm, on {_onKnobNow:0.00}" : "");
                            }
                        }
                }
            var wa = WristAngles(_left);
            CastWristOnRod = rel;
            CastRodGap = capMin == float.MaxValue ? float.NaN : capMin * 1000f;
            CastReelGap = reelMin == float.MaxValue ? float.NaN : reelMin * 1000f;
            CastButtGap = buttMin == float.MaxValue ? float.NaN : buttMin * 1000f;
            CastBailGap = bailMin == float.MaxValue ? float.NaN : bailMin * 1000f;
            string report = $"wrist from the reel's foot ({rel.x:0}, {rel.y:0}, {rel.z:0}) mm, {toKnob:0} mm from the knob, on the knob {LeftOnKnob}, " +
                $"{(inFrame ? "in" : "out of")} the frame ({vp.x:0.00}, {vp.y:0.00}, {vp.z:0.00} m), wrist flexion {wa.Flex:0} deviation {wa.Dev:0} deg, " +
                $"fingers from the rod {(capMin == float.MaxValue ? "-" : (capMin * 1000f).ToString("0.0"))} mm ({capAt}), from the reel {(reelMin == float.MaxValue ? "> 40" : (reelMin * 1000f).ToString("0.0"))} mm ({reelAt}), " +
                $"nearest finger from the butt {CastButtGap:0.0} mm, index tip from the bail {CastBailGap:0.0} mm, cast frame {CastFrameWeight:0.00} glance {GlanceShown:0.0} deg, " +
                $"bail {(Rod.BailOpen ? "open" : "shut")}, pose {_pose}";
            return (w, report);
        }

        /// <summary>The smoke: the clothes' nearest point in front of <paramref name="cam"/> (its depth along the view, m;
        /// Dostęp on the cast's sheet: the left sleeve a quarter of the frame at 1.4 s, as the reel, under 25 cm).</summary>
        public float ClothDepthFrom(Camera cam, float beyond = 0f)
        {
            float least = float.MaxValue;
            _clothBake ??= new Mesh();
            foreach (var r in _model.GetComponentsInChildren<SkinnedMeshRenderer>(false))
            {
                if ((FirstPerson ? _lodOff.Contains(r) : !r.enabled) || r.gameObject.name.Contains("_LOD") || r.sharedMesh == null)
                    continue;
                bool cloth = false;
                foreach (var m in r.sharedMaterials)
                    if (m != null && (m.name.Contains("shirt") || m.name.Contains("vest") || m.name.Contains("outfit") || m.name.Contains("sleeve")))
                        cloth = true;
                if (!cloth)
                    continue;
                r.BakeMesh(_clothBake, true);
                _clothBake.GetVertices(_clothVerts);
                var pos = r.transform.position;
                var turn = r.transform.rotation;
                // only what the frame shows (r53: the collar under the eyes read 1 cm, outside the picture)
                foreach (var v in _clothVerts)
                {
                    var vp = cam.WorldToViewportPoint(pos + turn * v);
                    if (vp.z > cam.nearClipPlane && vp.z < least && vp.x >= 0f && vp.x <= 1f && vp.y >= 0f && vp.y <= 1f
                        && (pos + turn * v - cam.transform.position).magnitude >= beyond)
                        least = vp.z;
                }
            }
            return least;
        }

        public (float Mm, string Where) ClothThroughRod()
        {
            if (!RodCapsules(_caps))
                return (0f, "no rod");
            var caps = _caps;
            float worst = 0f, bakeWorst = 0f;
            string where = "none";
            _clothBake ??= new Mesh();
            foreach (var r in _model.GetComponentsInChildren<SkinnedMeshRenderer>(false))
            {
                // the first person's renderers are switched on only for its own camera's draw (off between them)
                if ((FirstPerson ? _lodOff.Contains(r) : !r.enabled) || r.gameObject.name.Contains("_LOD") || r.sharedMesh == null)
                    continue;
                bool cloth = false;
                foreach (var m in r.sharedMaterials)
                    if (m != null && (m.name.Contains("shirt") || m.name.Contains("vest") || m.name.Contains("outfit") || m.name.Contains("sleeve")))
                        cloth = true;
                if (!cloth)
                    continue;
                r.BakeMesh(_clothBake, true);
                _clothBake.GetVertices(_clothVerts);
                var tr = r.transform;
                var pos = tr.position;
                var turn = tr.rotation;
                // the bake's reading (renderer space with its own scale): the anglers' bodies are scaled by their height
                // on a parent, which the bake leaves out; the skinning's own sum (bones x bind poses, plus the give's
                // shape) is the vertex as drawn, so that is judged and the bake only reported
                foreach (var v in _clothVerts)
                {
                    var w = pos + turn * v;
                    foreach (var c in caps)
                    {
                        var ab = c.B - c.A;
                        float k = Mathf.Clamp01(Vector3.Dot(w - c.A, ab) / Mathf.Max(ab.sqrMagnitude, 1e-10f));
                        bakeWorst = Mathf.Max(bakeWorst, c.R - (w - (c.A + ab * k)).magnitude);
                    }
                }
                SkinnedWorld(r, _clothVerts);
                foreach (var w in _clothVerts)
                {
                    foreach (var c in caps)
                    {
                        var ab = c.B - c.A;
                        float k = Mathf.Clamp01(Vector3.Dot(w - c.A, ab) / Mathf.Max(ab.sqrMagnitude, 1e-10f));
                        float inside = c.R - (w - (c.A + ab * k)).magnitude;
                        if (inside > worst)
                        {
                            worst = inside;
                            float behind = Vector3.Distance(c.A + ab * k, _right.Hand.position);
                            where = $"{r.gameObject.name} in the {c.Name} {behind * 1000f:0} mm from the wrist, the vertex {Vector3.Distance(w, _right.Lower.position) * 1000f:0} mm from the elbow";
                        }
                    }
                }
            }
            // the elbows in the same frame (Dostęp: the gap must never come from lifting the elbow)
            where += $"; the bake read {bakeWorst * 1000f:0.0} mm; the sleeve gave {SleeveGaveMm:0.0} mm; elbows right {RightElbow.Drop * 100f:0} cm under the shoulder / {RightElbow.Angle:0} deg, left {LeftElbow.Drop * 100f:0} cm / {LeftElbow.Angle:0} deg, butt swivel {_buttSwivel:0} deg";
            return (worst * 1000f, where);
        }

        private Mesh? _clothBake;
        private readonly List<Vector3> _clothVerts = new();

        /// <summary>A cloth part that gives where the rod presses it: its own copy of the mesh with one blend shape.</summary>
        private sealed class Give
        {
            public SkinnedMeshRenderer R = null!;
            public Mesh Mesh = null!;
            public Matrix4x4[] Bind = null!;
            public Transform[] Bones = null!;
            public BoneWeight[] Weights = null!;
            public Vector3[] Rest = null!;
            public Vector3[] Deltas = null!, Shown = null!;
            public Matrix4x4[] Skin = null!;
            public bool[] Near = null!;
            public int[][] ByBone = null!;
            public readonly List<int> Pushed = new(), WasPushed = new();
            public bool Shape;
        }

        private List<Give>? _gives;
        private int _giveFrame = -1;
        private static readonly System.Diagnostics.Stopwatch GiveWatch = new();
        private static int GiveFrameSeen = -1;
        // the anglers by the water: only the one nearest the camera gives (within 8 m), chosen from the frame before
        private static int _npcGiveFrame = -1;
        private static AnglerMotion? _npcGive, _npcGiveNext;
        private static float _npcGiveNextDist;

        /// <summary>The sleeves' give, all bodies: milliseconds and frames since the start (the smoke's cost per frame).</summary>
        public static double GiveMs;
        /// <summary>The same by body: first person, world body, the anglers by the water.</summary>
        public static readonly double[] GiveMsBy = new double[3];
        public static int GiveFrames;

        /// <summary>The give's milliseconds and frames by the player's rod: 0 holding/waiting, 1 the fight, 2 the cast.</summary>
        public static readonly double[] GiveMsState = new double[3];
        public static readonly int[] GiveFramesState = new int[3];

        /// <summary>How far the sleeve gave this frame at most (mm), for the smoke.</summary>
        public float SleeveGaveMm { get; private set; }

        /// <summary>The give ran for this body this frame (the first person, the world body, the nearest angler).</summary>
        public bool GiveActive { get; private set; }

        /// <summary>The give's last frame for the smoke: cloth parts, bones near the rod, vertices tried, nearest gap (mm).</summary>
        public string GiveInfo { get; private set; } = "";

        /// <summary>The smoke asks for the clothes' depth in the rod as the next frame is drawn (ClothThroughRod).</summary>
        public bool MeasureClothNext;
        public (float Mm, string Where) ClothMeasured;
        public bool ClothMeasuredGive;
        public int ClothMeasuredFrame = -1;
        private int _giveTried, _giveNearBones;
        private float _giveGap;

        /// <summary>The sleeve's soft give before contact (m): it starts bending this far from the rod's surface.</summary>
        /// <summary>How far the give must move before its shape is sent again (m), and how many shapes were sent.</summary>
        private const float GiveResend = 0.001f, GiveStill = 0.0005f;
        private readonly Vector3[] _giveSig = new Vector3[8], _giveSigLast = new Vector3[8];
        private bool _giveSigKnown;
        private float _giveLastMm;
        public static int GiveSends;

        private const float GiveSoft = 0.008f, GiveMargin = 0.0015f, GiveBoneReach = 0.2f;

        /// <summary>FISHSIM_SLEEVE_GIVE=0: the clothes left as skinned (the smoke's before).</summary>
        public static bool SleeveGiveOn = System.Environment.GetEnvironmentVariable("FISHSIM_SLEEVE_GIVE") != "0";

        /// <summary>
        /// The shirt and the vest give a little where the rod presses them (the user on 0.22.3: "the shirt goes through the
        /// rod" lifting it; "it is enough that the cloth bends a little, do not change the hand much"): after the pose is
        /// final, before the frame is drawn, each cloth vertex near the rod's capsules (butt, fore grip, blank) is moved out
        /// to the capsule's surface plus a margin, softly from <see cref="GiveSoft"/> before contact (no crease), through a
        /// blend shape on the part's own mesh copy (the skinning carries it). The hand, the grip and the arm stay as they are.
        /// Cheap: only the vertices of bones within <see cref="GiveBoneReach"/> of the rod are skinned here (no BakeMesh),
        /// and the shape is sent again only when it moved by more than 0.3 mm. The first person, the world body and the
        /// angler nearest the camera (within 8 m).
        /// </summary>
        private void SleeveGive()
        {
            if (_giveFrame == Time.frameCount)
                return;
            _giveFrame = Time.frameCount;
            SleeveGaveMm = 0f;
            bool npc = !FirstPerson && this != PlayerWorld;
            bool near;
            if (npc)
            {
                if (_npcGiveFrame != Time.frameCount)
                {
                    _npcGiveFrame = Time.frameCount;
                    _npcGive = _npcGiveNext;
                    _npcGiveNext = null;
                    _npcGiveNextDist = float.MaxValue;
                }
                bool can = !NpcSkipping && _camDistance < 8f && _anim != null && _anim.enabled;
                if (can && _camDistance < _npcGiveNextDist)
                {
                    _npcGiveNext = this;
                    _npcGiveNextDist = _camDistance;
                }
                near = can && _npcGive == this;
            }
            else
                near = true;
            bool on = SleeveGiveOn && near && _model != null && _model.gameObject.activeInHierarchy && RodCapsules(_caps);
            GiveActive = on;
            // nothing moved since the last reckoning (the arms against the rod within GiveStill): the shape stays
            if (on && _gives != null && _caps.Count > 0 && _right != null && _left != null)
            {
                _giveSig[0] = _caps[0].A; _giveSig[1] = _caps[0].B; _giveSig[2] = _caps[_caps.Count - 1].B;
                _giveSig[3] = _right.Lower.position; _giveSig[4] = _right.Upper.position; _giveSig[5] = _left.Lower.position;
                _giveSig[6] = _left.Upper.position; _giveSig[7] = _right.Hand.position;
                bool still = _giveSigKnown;
                for (int i = 0; i < _giveSig.Length && still; i++)
                    still = (_giveSig[i] - _giveSigLast[i]).sqrMagnitude < GiveStill * GiveStill;
                if (still)
                {
                    SleeveGaveMm = _giveLastMm;
                    return;
                }
                System.Array.Copy(_giveSig, _giveSigLast, _giveSig.Length);
                _giveSigKnown = true;
            }
            if (_gives == null)
            {
                if (!on)
                    return;
                _gives = new List<Give>();
                foreach (var r in _model!.GetComponentsInChildren<SkinnedMeshRenderer>(true))
                {
                    if (r.gameObject.name.Contains("_LOD") || r.sharedMesh == null || !IsCloth(r) || r.sharedMesh.blendShapeCount > 0)
                        continue;
                    var mesh = Instantiate(r.sharedMesh);
                    mesh.name = r.sharedMesh.name + "_give";
                    r.sharedMesh = mesh;
                    int n = mesh.vertexCount, nb = r.bones.Length;
                    var weights = mesh.boneWeights;
                    // each vertex under the bone that carries it most (the rod is looked for only near those bones)
                    var lists = new List<int>[nb];
                    for (int v = 0; v < n; v++)
                    {
                        int b = weights[v].boneIndex0;
                        if (b < 0 || b >= nb)
                            continue;
                        (lists[b] ??= new List<int>()).Add(v);
                    }
                    var byBone = new int[nb][];
                    for (int b = 0; b < nb; b++)
                        byBone[b] = lists[b]?.ToArray() ?? System.Array.Empty<int>();
                    _gives.Add(new Give
                    {
                        R = r, Mesh = mesh, Bind = mesh.bindposes, Bones = r.bones, Weights = weights, Rest = mesh.vertices,
                        Deltas = new Vector3[n], Shown = new Vector3[n], Skin = new Matrix4x4[nb], Near = new bool[nb], ByBone = byBone,
                    });
                }
            }
            _giveTried = 0;
            _giveNearBones = 0;
            _giveGap = float.MaxValue;
            foreach (var g in _gives)
            {
                if (g.R == null)
                    continue;
                g.WasPushed.Clear();
                foreach (int i in g.Pushed)
                {
                    g.Deltas[i] = Vector3.zero;
                    g.WasPushed.Add(i);
                }
                g.Pushed.Clear();
                float most = 0f;
                if (on && g.R.gameObject.activeInHierarchy)
                {
                    // every bone's skinning matrix (bone x bind pose); the bones near the rod: the bone or one of its
                    // children within reach of a capsule (an upper arm's first child is its twist bone by the shoulder)
                    for (int b = 0; b < g.Bones.Length; b++)
                    {
                        var bone = g.Bones[b];
                        g.Near[b] = false;
                        if (bone == null || b >= g.Bind.Length)
                            continue;
                        g.Skin[b] = bone.localToWorldMatrix * g.Bind[b];
                        if (g.ByBone[b].Length == 0)
                            continue;
                        var bp = bone.position;
                        for (int ci = -1; ci < bone.childCount && !g.Near[b]; ci++)
                        {
                            var be = ci < 0 ? bp : bone.GetChild(ci).position;
                            foreach (var c in _caps)
                                if (SegmentSegment(bp, be, c.A, c.B) < GiveBoneReach + c.R)
                                {
                                    g.Near[b] = true;
                                    break;
                                }
                        }
                    }
                    for (int b = 0; b < g.Bones.Length; b++)
                    {
                        if (!g.Near[b])
                            continue;
                        _giveNearBones++;
                        foreach (int v in g.ByBone[b])
                        {
                            _giveTried++;
                            var bw = g.Weights[v];
                            var m = Mix(g, bw);
                            var w = m.MultiplyPoint3x4(g.Rest[v]);
                            Vector3 push = Vector3.zero;
                            float pushLen = 0f;
                            foreach (var c in _caps)
                            {
                                var ab = c.B - c.A;
                                float k = Mathf.Clamp01(Vector3.Dot(w - c.A, ab) / Mathf.Max(ab.sqrMagnitude, 1e-10f));
                                var off = w - (c.A + ab * k);
                                float d = off.magnitude;
                                float x = d - (c.R + GiveMargin);
                                _giveGap = Mathf.Min(_giveGap, x);
                                if (x >= GiveSoft)
                                    continue;
                                // C1 soft contact: (soft - x)^2 / 2 soft before it, the whole way out (plus soft/2) inside
                                float p = x > 0f ? (GiveSoft - x) * (GiveSoft - x) / (2f * GiveSoft) : GiveSoft * 0.5f - x;
                                if (p <= pushLen)
                                    continue;
                                push = (d > 1e-6f ? off / d : Vector3.ProjectOnPlane(Vector3.up, ab).normalized) * p;
                                pushLen = p;
                            }
                            if (pushLen <= 0f)
                                continue;
                            // into the mesh's own space: the inverse of the vertex's skinning
                            m.m33 = 1f;
                            if (Mathf.Abs(m.determinant) < 1e-9f)
                                continue;
                            g.Deltas[v] = m.inverse.MultiplyVector(push);
                            g.Pushed.Add(v);
                            most = Mathf.Max(most, pushLen);
                        }
                    }
                }
                // sent again only when the give moved by more than GiveResend somewhere (the hold pose is nearly still;
                // a shape sent is the mesh's whole blend frame uploaded again, the give's main cost)
                bool send = false;
                foreach (int i in g.Pushed)
                    if ((g.Deltas[i] - g.Shown[i]).sqrMagnitude > GiveResend * GiveResend) { send = true; break; }
                if (!send)
                    foreach (int i in g.WasPushed)
                        if ((g.Deltas[i] - g.Shown[i]).sqrMagnitude > GiveResend * GiveResend) { send = true; break; }
                if (send)
                {
                    GiveSends++;
                    foreach (int i in g.WasPushed)
                        g.Shown[i] = g.Deltas[i];
                    foreach (int i in g.Pushed)
                        g.Shown[i] = g.Deltas[i];
                    g.Mesh.ClearBlendShapes();
                    g.Mesh.AddBlendShapeFrame("rod_give", 100f, g.Shown, null, null);
                    g.Shape = true;
                    g.R.SetBlendShapeWeight(0, 100f);
                }
                if (g.Pushed.Count > 0)
                    SleeveGaveMm = Mathf.Max(SleeveGaveMm, most * 1000f);
            }
            _giveLastMm = SleeveGaveMm;
            GiveInfo = $"{_gives.Count} cloth parts ({(on ? "on" : "off")}), {_giveNearBones} bones near the rod, {_giveTried} vertices tried, nearest {(_giveGap < 1e9f ? _giveGap * 1000f : 0f):0.0} mm from the rod's skin";
        }

        private static Matrix4x4 Mix(Give g, BoneWeight bw)
        {
            var m = Scale(g.Skin[bw.boneIndex0], bw.weight0);
            if (bw.weight1 > 0f) AddScaled(ref m, g.Skin[bw.boneIndex1], bw.weight1);
            if (bw.weight2 > 0f) AddScaled(ref m, g.Skin[bw.boneIndex2], bw.weight2);
            if (bw.weight3 > 0f) AddScaled(ref m, g.Skin[bw.boneIndex3], bw.weight3);
            return m;
        }

        private static Matrix4x4 Scale(in Matrix4x4 a, float w) => new()
        {
            m00 = a.m00 * w, m01 = a.m01 * w, m02 = a.m02 * w, m03 = a.m03 * w,
            m10 = a.m10 * w, m11 = a.m11 * w, m12 = a.m12 * w, m13 = a.m13 * w,
            m20 = a.m20 * w, m21 = a.m21 * w, m22 = a.m22 * w, m23 = a.m23 * w,
            m33 = 1f,
        };

        private static void AddScaled(ref Matrix4x4 m, in Matrix4x4 a, float w)
        {
            m.m00 += a.m00 * w; m.m01 += a.m01 * w; m.m02 += a.m02 * w; m.m03 += a.m03 * w;
            m.m10 += a.m10 * w; m.m11 += a.m11 * w; m.m12 += a.m12 * w; m.m13 += a.m13 * w;
            m.m20 += a.m20 * w; m.m21 += a.m21 * w; m.m22 += a.m22 * w; m.m23 += a.m23 * w;
        }

        /// <summary>The least distance between two segments (sampled along the first: bones are short).</summary>
        private static float SegmentSegment(Vector3 p0, Vector3 p1, Vector3 a, Vector3 b)
        {
            float best = float.MaxValue;
            for (int i = 0; i <= 8; i++)
                best = Mathf.Min(best, SegmentPoint(Vector3.Lerp(p0, p1, i / 8f), a, b));
            return best;
        }

        private static float SegmentPoint(Vector3 p, Vector3 a, Vector3 b)
        {
            var ab = b - a;
            float k = Mathf.Clamp01(Vector3.Dot(p - a, ab) / Mathf.Max(ab.sqrMagnitude, 1e-10f));
            return (p - (a + ab * k)).magnitude;
        }

        private static float HandleRadiusOf(Transform rod, Transform frame, float y)
        {
            var model = rod.childCount > 0 && rod.name == "RodModel" ? rod.GetChild(0) : rod;
            var key = (model, Mathf.RoundToInt(y * 100f));
            if (HandleRadii.TryGetValue(key, out var r))
                return r;
            var radii = new List<float>();
            var toFrame = frame.worldToLocalMatrix;
            foreach (var mf in model.GetComponentsInChildren<MeshFilter>(true))
            {
                var mesh = mf.sharedMesh;
                if (mesh == null || !mesh.isReadable)
                    continue;
                var m = toFrame * mf.transform.localToWorldMatrix;
                foreach (var v in mesh.vertices)
                {
                    var p = m.MultiplyPoint3x4(v);
                    if (Mathf.Abs(p.y - y) > 0.04f)
                        continue;
                    float rr = Mathf.Sqrt(p.x * p.x + p.z * p.z);
                    if (rr < 0.035f)
                        radii.Add(rr);
                }
            }
            if (radii.Count > 20)
            {
                radii.Sort();
                r = Mathf.Clamp(radii[(int)(radii.Count * 0.85f)], 0.008f, 0.025f);
            }
            else
                r = 0.0143f;
            HandleRadii[key] = r;
            Debug.Log($"ANGLER handle radius of {model.name} at {y * 1000f:0} mm: {r * 1000f:0.0} mm from {radii.Count} vertices");
            return r;
        }

        private static readonly Dictionary<(Transform, int, int), float> HandleTops = new();

        /// <summary>
        /// How high the handle's top stands over its axis where the thumb lies on it (2-10 cm from the reel's foot towards
        /// the tip, on the side away from the reel): the 95th percentile of the vertices within 6 mm of the top line, in the
        /// rod's frame. The Meshy handles are not round about the frame's axis (spin_kaminari: 12-15 mm on top, 20-23 under
        /// the reel's side), so the thumb lay above the top on the all-round radius. The radius when nothing is read.
        /// </summary>
        private static float HandleTopOf(Transform rod, Transform frame, float footY, Vector3 up, float radius)
        {
            var model = rod.childCount > 0 && rod.name == "RodModel" ? rod.GetChild(0) : rod;
            var upL = frame.InverseTransformDirection(up);
            upL.y = 0f;
            if (upL.sqrMagnitude < 1e-8f)
                return radius;
            upL.Normalize();
            var key = (model, Mathf.RoundToInt(footY * 100f), Mathf.RoundToInt(Mathf.Atan2(upL.x, upL.z) * Mathf.Rad2Deg / 10f));
            if (HandleTops.TryGetValue(key, out var top))
                return top;
            var sideL = new Vector3(upL.z, 0f, -upL.x);
            var heights = new List<float>();
            var toFrame = frame.worldToLocalMatrix;
            foreach (var mf in model.GetComponentsInChildren<MeshFilter>(true))
            {
                var mesh = mf.sharedMesh;
                if (mesh == null || !mesh.isReadable)
                    continue;
                var m = toFrame * mf.transform.localToWorldMatrix;
                foreach (var v in mesh.vertices)
                {
                    var p = m.MultiplyPoint3x4(v);
                    if (p.y < footY + 0.02f || p.y > footY + 0.1f || Mathf.Abs(Vector3.Dot(p, sideL)) > 0.006f)
                        continue;
                    float h = Vector3.Dot(p, upL);
                    if (h > 0f && h < 0.035f)
                        heights.Add(h);
                }
            }
            if (heights.Count > 10)
            {
                heights.Sort();
                top = Mathf.Clamp(heights[(int)(heights.Count * 0.95f)], 0.006f, 0.03f);
            }
            else
                top = radius;
            HandleTops[key] = top;
            Debug.Log($"ANGLER handle top of {model.name} 2-10 cm past the reel's foot: {top * 1000f:0.0} mm from {heights.Count} vertices (radius {radius * 1000f:0.0} mm)");
            return top;
        }

        /// <summary>The grip for the smoke: the hand's turn about the handle, the right elbow under the shoulder, each
        /// finger's bends, whether it touches and its tip's gap from the handle, the pinch's pads from the knob.</summary>
        public string GripReport()
        {
            static string V(Vector3 v) => $"{v.x:0}/{v.y:0}/{v.z:0}";
            if (_right == null || _right.Fingers.Length != 4)
                return "grip: no fingers";
            if (_clipGear && !NpcRegrip && !FirstPerson)
                return $"grip: the clips' own hands (made with {MyRod} and {MyReel}); the handle rising {_axisRise:0} deg, " +
                    $"the right wrist {V(_wristRel)} mm right/up/ahead of the shoulder, the elbow {V(_elbowRel)} mm, right wrist bent " +
                    $"{WristBend(_right):0} deg, left elbow {(_left != null ? (_left.Upper.position.y - _left.Lower.position.y) * 1000f : -1f):0} mm under the shoulder; " +
                    $"right fingers from rest {Curls(_right)}, left {(_left != null ? Curls(_left) : "-")}; in the clips' rod frame (glTF axes, mm): " +
                    $"hand_r {InRod(_right.Hand.position)}, index_01_r {InRod(_right.Fingers[0].Bones[0].position)}, hand_l {(_left != null ? InRod(_left.Hand.position) : "-")}, " +
                    $"pelvis {(ModelLibrary.Find(_model, "pelvis") is { } pv ? InRod(pv.position) : "-")}, rod scale {_clipRod.lossyScale.x:0.000}";
            string InRod(Vector3 p)
            {
                var q = _clipRod.InverseTransformPoint(p) * 1000f;
                return $"{-q.x:0.0}/{q.y:0.0}/{q.z:0.0}";
            }
            static string Curls(Arm arm)
            {
                var sb2 = new System.Text.StringBuilder();
                foreach (var f in arm.Fingers)
                    sb2.Append($"{f.Bones[0].name.Split('_')[0]} {Quaternion.Angle(f.Bones[0].localRotation, f.Rest[0]):0}/{Quaternion.Angle(f.Bones[1].localRotation, f.Rest[1]):0}/{Quaternion.Angle(f.Bones[2].localRotation, f.Rest[2]):0} ");
                if (arm.ThumbFinger is { } t)
                    sb2.Append($"thumb {Quaternion.Angle(t.Bones[0].localRotation, t.Rest[0]):0}/{Quaternion.Angle(t.Bones[1].localRotation, t.Rest[1]):0}/{Quaternion.Angle(t.Bones[2].localRotation, t.Rest[2]):0}");
                return sb2.ToString();
            }
            float drop = (_right.Upper.position.y - _right.Lower.position.y) * 1000f;
            var sb = new System.Text.StringBuilder();
            sb.Append($"grip: palm rolled {_rho:0} deg about the handle, slant {_gam:0} deg, swivel {_sw:0} deg, cost {_gripCost:0.0} (r {_handleRadius * 1000f:0.0} mm), wrist flex {_flex:0} dev {_dev:0} deg, out of reach {_reachOver:0} mm, wrist {_wristFromClip:0} mm from the clip's (terms flex {_terms[0]:0.0} dev {_terms[1]:0.0} elbow {_terms[2]:0.0} thumb {_terms[3]:0.0} reach {_terms[4]:0.0} clip {_terms[5]:0.0}; the handle rising {_axisRise:0} deg, the wrist {V(_wristRel)} mm right/up/ahead of the shoulder, the elbow {V(_elbowRel)} mm, the axis {_axisBody.x:0.00}/{_axisBody.y:0.00}/{_axisBody.z:0.00}, to the reel {_downBody.x:0.00}/{_downBody.y:0.00}/{_downBody.z:0.00}, L {_l1 * 1000f:0}+{_l2 * 1000f:0} mm), right elbow {drop:0} mm under the shoulder ({_elbowIn:0} mm in); slid {_stemSlide * 1000f:0} mm along for the stem; fingers");
            string[] names = { "index", "middle", "ring", "pinky" };
            for (int i = 0; i < 4; i++)
            {
                var f = _right.Fingers[i];
                sb.Append($" {names[i]} {f.Angle[0]:0}/{f.Angle[1]:0}/{f.Angle[2]:0}{(f.Touch ? " touch" : "")} tip {_tipGap[i]:0} mm (nearest {(_stoppedBy[i] / 10 == 0 ? "handle" : "stem")} seg {_stoppedBy[i] % 10}; segments off the handle {_segGap[i, 0, 0]:0}/{_segGap[i, 0, 1]:0}/{_segGap[i, 0, 2]:0}, the stem {_segGap[i, 1, 0]:0}/{_segGap[i, 1, 1]:0}/{_segGap[i, 1, 2]:0} mm),");
            }
            sb.Append($" thumb tip {_thumbGap:0} mm (tip {V(_thumbTip)}, root {V(_thumbRoot)}, knuckle {V(_thumbTarget)} mm along/up/across); right wrist bent {WristBend(_right):0} deg; left pinch (weight {_pinchOn:0.00}) index pad {_pinchIndex:0} mm, thumb {_pinchThumb:0} mm off the knob, left wrist bent {_leftWrist:0} deg, left forearm {_leftAxis:0} deg off the knob's axis, left fingers {LeftFingers()}, left elbow {(_left != null ? (_left.Upper.position.y - _left.Lower.position.y) * 1000f : -1f):0} mm under the shoulder, residual {_left?.Residual ?? -1f:0} mm");
            return sb.ToString();
        }


        /// <summary>Starts a pose now (the smoke: an angler by the water casts on cue).</summary>
        private (string Clip, float T)? _still;

        /// <summary>
        /// The smoke's turnaround: <paramref name="pose"/> (its hands and IK) held still on <paramref name="clip"/> at
        /// <paramref name="u"/> of its length, or at its mark: "back" (the cast's top), "pump" (the rod's highest pitch) or
        /// one of the clip's events ("release", "hook_set", "grab", "drag_turned").
        /// Null lets the angler run again (Auto from <paramref name="auto"/>). Returns the time held (s), -1 without the clip.
        /// </summary>
        public float Still(Pose pose, string? clip, float u = 0.5f, string? mark = null, bool auto = true)
        {
            if (clip == null || Clip(clip) is not { } c)
            {
                _still = null;
                Auto = auto;
                return -1f;
            }
            float t = mark switch
            {
                "back" when c.Back > 0f => c.Back,
                "release" when c.Release > 0f => c.Release,
                "pump" when c.PumpTop > 0f => c.PumpTop,
                { } e when c.Events.TryGetValue(e, out float at) => at,
                _ => u * c.Length,
            };
            Auto = false;
            _pose = pose;
            _still = (clip, Mathf.Clamp(t, 0f, c.Length));
            return _still.Value.T;
        }

        public void Begin(Pose pose)
        {
            if (pose == Pose.CastPrep)
                _power = 0.8f;
            Go(pose, 0.25f);
            _autoLeft = pose == Pose.Reel ? 10f : 0f;
        }

        /// <summary>Every renderer under this angler: its centre in the angler's space (m), size and whether it draws.</summary>
        public string Audit()
        {
            var sb = new System.Text.StringBuilder($"ANGLER renderers {name}: ");
            foreach (var r in GetComponentsInChildren<Renderer>(true))
            {
                var c = transform.InverseTransformPoint(r.bounds.center);
                sb.Append($"{r.gameObject.name}{(r.enabled && r.gameObject.activeInHierarchy ? "" : " (off)")}{(r.isVisible ? " vis" : "")} at ({c.x:0.00},{c.y:0.00},{c.z:0.00}) size {r.bounds.size.magnitude:0.00}; ");
            }
            return sb.ToString();
        }

        /// <summary>
        /// The pose the Animation made this frame against the dominant clip sampled at the same time (SampleAnimation):
        /// the angles (deg) of a few bones' local rotations and the left wrist's distance from the knob, both ways.
        /// </summary>
        public string Diagnose()
        {
            var sb = new System.Text.StringBuilder($"ANGLER diagnose {name}: ");
            ClipInfo? top = null;
            foreach (var c in _all)
                if (c.State.enabled)
                {
                    sb.Append($"{c.Name} w {c.State.weight:0.00} t {c.State.time:0.00} on {c.State.enabled}; ");
                    if (top == null || c.State.weight > top.State.weight)
                        top = c;
                }
            var bones = new[] { "pelvis", "spine_02", "clavicle_l", "upperarm_l", "lowerarm_l", "hand_l", "upperarm_r", "lowerarm_r", "thigh_l", "calf_l", "thigh_r" };
            var live = new Quaternion[bones.Length];
            var livePos = new Vector3[bones.Length];
            for (int i = 0; i < bones.Length; i++)
                if (ModelLibrary.Find(_model, bones[i]) is { } b) { live[i] = b.localRotation; livePos[i] = b.localPosition; }
            float dLive = _left != null ? Vector3.Distance(_left.Hand.position, _clipCrank.TransformPoint(_knobLocal)) : -1f;
            if (top == null)
                return sb.Append("no state enabled").ToString();
            top.State.clip.SampleAnimation(_host.gameObject, top.State.time);
            float dSample = _left != null ? Vector3.Distance(_left.Hand.position, _clipCrank.TransformPoint(_knobLocal)) : -1f;
            sb.Append($"left wrist to knob live {dLive * 1000f:0} mm, sampled {dSample * 1000f:0} mm; ");
            for (int i = 0; i < bones.Length; i++)
                if (ModelLibrary.Find(_model, bones[i]) is { } b)
                    sb.Append($"{bones[i]} {Quaternion.Angle(live[i], b.localRotation):0.0} deg {(livePos[i] - b.localPosition).magnitude * 1000f:0} mm, ");
            sb.Append($"clip legacy {top.State.clip.legacy}, wrap {top.State.wrapMode}, blend {top.State.blendMode}, layer {top.State.layer}, animation enabled {_anim.enabled} playing {_anim.isPlaying} culling {_anim.cullingType}");
            return sb.ToString();
        }

        /// <summary>
        /// The deviations in mm: the clip reel's knob from the game reel's (the gear differs: the clips hold the factory
        /// reel, the game a Meshy one), each wrist from its IK target (out of reach), the right wrist from the game's
        /// grip point by the seat.
        /// </summary>
        public string Report() =>
            $"ANGLER pose {_pose} t {_t:0.00}: gear offset (clip knob vs game knob) {_gearOffset:0} mm, " +
            $"IK right {_right?.Residual ?? -1f:0} (max {_right?.ResidualMax ?? -1f:0}) mm, left {_left?.Residual ?? -1f:0} (max {_left?.ResidualMax ?? -1f:0}) mm, " +
            $"right wrist to GripRight {_rightToGrip:0} mm, reel clip t {_reelT:0.00}; body stepped {_step * 1000f:0} mm, shoulder to target right {_right?.Distance ?? -1f:0} / arm {_right?.Length ?? -1f:0} mm, left {_left?.Distance ?? -1f:0} / {_left?.Length ?? -1f:0} mm; " +
            $"left index to the game knob {_indexKnob:0} mm (clip {_clipIndexKnob:0}), thumb {_thumbKnob:0} mm (clip {_clipThumbKnob:0}); " + GripReport() + ViewReport();

        /// <summary>
        /// The heights of the held rod (the anatomy rules' I, cm): each elbow under its shoulder, the right hand and the
        /// game reel's foot over the pelvis, the reel's foot ahead of the pelvis.
        /// </summary>
        public string HeightReport()
        {
            var pelvis = ModelLibrary.Find(_model, "pelvis");
            if (pelvis == null || _right == null || _left == null || Rod is not { } rod)
                return "heights -";
            static float Under(Arm a) => (a.Upper.position.y - a.Lower.position.y) * 100f;
            var foot = rod.ReelFootPoint;
            float ahead = Vector3.Dot(foot - pelvis.position, transform.forward) * 100f;
            return $"heights: elbow under shoulder l {Under(_left):0.0} r {Under(_right):0.0} cm, right hand over pelvis " +
                $"{(_right.Hand.position.y - pelvis.position.y) * 100f:0.0} cm, reel foot over pelvis {(foot.y - pelvis.position.y) * 100f:0.0} cm, " +
                $"{ahead:0.0} cm ahead";
        }

        /// <summary>First person: the right shoulder, elbow and wrist in the camera's space (mm; x right, y up, z ahead)
        /// and where the elbow and wrist fall on the screen (0..1 from the left and the bottom; outside: off the view).</summary>
        private string ViewReport()
        {
            if (!FirstPerson || _camera == null || _right == null)
                return "";
            var t = _camera.transform;
            string C(Vector3 p)
            {
                var q = t.InverseTransformPoint(p) * 1000f;
                return $"{q.x:0}/{q.y:0}/{q.z:0}";
            }
            string V(Vector3 p)
            {
                var v = _camera.WorldToViewportPoint(p);
                return $"{v.x:0.00}/{v.y:0.00}";
            }
            return $"; view: shoulder {C(_right.Upper.position)}, elbow {C(_right.Lower.position)} (screen {V(_right.Lower.position)}), " +
                $"wrist {C(_right.Hand.position)} (screen {V(_right.Hand.position)}), seat at {GripArms.SeatOnScreen}";
        }
    }
}

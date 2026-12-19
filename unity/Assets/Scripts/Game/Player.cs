using UnityEngine;

namespace FishingSim.Game
{
    /// <summary>
    /// The angler in first person: walks on the ground's height (no physics colliders: the map's height function is the
    /// floor), wades only into the shallows, stays inside the map, stands on the pier; mouse look while the cursor is
    /// captured.
    /// </summary>
    public sealed class Player : MonoBehaviour
    {
        public const float EyeHeight = 1.65f;
        public Camera Camera { get; private set; } = null!;
        public WorldView World { get; set; } = null!;
        public bool Frozen { get; set; }

        /// <summary>The boat the angler sits in (the body follows its seat), or null on foot.</summary>
        public Boat? Riding { get; set; }

        /// <summary>Buildings and other solids (centre, radius) the angler cannot walk into.</summary>
        public System.Collections.Generic.List<(Vector3 At, float Radius)> Solids { get; } = new();

        /// <summary>The village's buildings: walls to stop at, stairs and porches to stand on.</summary>
        public Walkmap? Grounds { get; set; }

        /// <summary>The highest step the angler climbs at once (stairs yes, a porch's edge or a railing no).</summary>
        private const float StepUp = 0.42f;

        private bool Free(float x, float z)
        {
            if (!World.Lake.IsWalkable(x, z))
                return false;
            if (Grounds != null && Grounds.Count > 0)
            {
                if (Grounds.IsBlocked(x, z))
                    return false;
                float raised = Grounds.FloorAt(x, z);
                if (raised > float.NegativeInfinity)
                {
                    var here = transform.position;
                    if (raised - FloorAt(here.x, here.z) > StepUp)
                        return false;
                }
            }
            foreach (var (at, r) in Solids)
            {
                float dx = x - at.x, dz = z - at.z;
                if (dx * dx + dz * dz < r * r)
                    return false;
            }
            return true;
        }
        public float Sensitivity { get; set; } = 2.2f;

        /// <summary>A look down added to the player's own pitch (deg; the first-person body's glance at the reel through
        /// the cast's preparation): the mouse still turns the view, the aim (Forward, level) is not touched.</summary>
        public float GlanceDown { get; set; }

        /// <summary>Limit the FPP look and the reel glance together at the toes. Orbit limits stay independent.</summary>
        internal const float BootsPitch = 65f;
        private float DownLimit => ThirdPerson ? 80f : BootsPitch;
        private float Pitch => Mathf.Clamp(_pitch + (ThirdPerson ? 0f : GlanceDown), -80f, DownLimit);

        private const float StepSpacing = 1.6f / 2.2f;
        private float _yaw, _pitch, _bobPhase, _bobAmount, _ground, _stepDistance;

        /// <summary>A footstep (true = on wood).</summary>
        public event System.Action<bool>? Step;

        private void Awake()
        {
            // the bodies' feet on the same floor the player walks on (AnglerMotion.FeetOnGround)
            AnglerMotion.GroundAt = (x, z) => World?.Lake != null ? FloorAt(x, z) : float.NaN;
            var cam = new GameObject("Camera");
            cam.transform.SetParent(transform, false);
            cam.transform.localPosition = new Vector3(0f, EyeHeight, 0f);
            Camera = cam.AddComponent<Camera>();
            Camera.nearClipPlane = 0.05f;
            Camera.farClipPlane = 1400f;
            Camera.fieldOfView = 78f;
            Camera.depthTextureMode = DepthTextureMode.Depth;
            Camera.clearFlags = CameraClearFlags.Skybox;
            cam.AddComponent<AudioListener>();
            cam.AddComponent<PostFx>();
            cam.tag = "MainCamera";
        }

        public void Place(Vector3 at, float yawDegrees)
        {
            transform.position = at;
            _ground = at.y;
            _bobPhase = _bobAmount = _stepDistance = 0f;
            _yaw = _orbitYaw = yawDegrees;
            _pitch = 5f;
            Apply();
        }

        /// <summary>Turns the view (degrees; pitch down positive) without moving.</summary>
        public void Look(float yawDegrees, float pitchDegrees)
        {
            _yaw = _orbitYaw = yawDegrees;
            _pitch = Mathf.Clamp(pitchDegrees, -80f, DownLimit);
            Apply();
        }

        public Vector3 Eye => Camera.transform.position;
        public Vector3 Forward => Camera.transform.forward;

        // ------------------------------------------------------------------ the view from behind (key C)

        /// <summary>
        /// The view from behind the angler (the user, version 0.22: a key to switch to third person). The first-person
        /// camera keeps its place at the eyes, so everything that reads it (the rod held under it, the cast's aim, the
        /// first-person body, the sound) works as before; a second camera behind the back and a little to the left draws
        /// the frame instead. Every camera but the eyes' sees the player's world body (AnglerMotion.CreatePlayerWorld:
        /// the clips 1:1 on their own rod and reel), so in this view the whole angler shows with its animations.
        /// </summary>
        public bool ThirdPerson { get; private set; }

        /// <summary>The camera behind the angler (null until third person is first switched on).</summary>
        public Camera? ThirdCamera { get; private set; }

        /// <summary>The world shown (play) or not (the login and loading screens): GameRoot.ShowWorld.</summary>
        public bool ViewOn
        {
            get => _viewOn;
            set { _viewOn = value; ShowView(); }
        }

        private bool _viewOn;

        /// <summary>
        /// The camera over the angler's right shoulder (the user's play test of 0.22: right behind the back at 2.7 m the
        /// back hid the hands, the reel and the rod): from a pivot at the head, ThirdBack behind, ThirdSide to the right and
        /// ThirdLift up in the orbit's frame, looking along the orbit, which starts ThirdPitch down so the hands and the
        /// reel at the waist are in the frame. Codex on 0.22.1: from 0.85 m right and 0.3 m up the forearm and the trunk
        /// still hid the crank, so the camera stands further out and higher, looking down past the shoulder.
        /// </summary>
        private const float ThirdBack = 2.0f, ThirdSide = 1.15f, ThirdPivot = 1.5f, ThirdLift = 0.55f, ThirdPitch = 16f;

        /// <summary>The orbit of the camera behind (degrees): its own turn, so it goes round the angler while he stands and
        /// fishes; the body turns with it only while walking or as a cast charges (BodyFollowsView).</summary>
        private float _orbitYaw, _orbitPitch = ThirdPitch;

        /// <summary>Set each frame by GameRoot: the body turns to the view behind (a cast charging aims where the view
        /// looks). Walking turns it too.</summary>
        public bool BodyFollowsView { get; set; }

        /// <summary>The orbit's turn (degrees: yaw, pitch down) for the smoke.</summary>
        public Vector2 Orbit => new(_orbitYaw, _orbitPitch);

        /// <summary>Turns the camera behind about the angler (the smoke).</summary>
        public void SetOrbit(float yaw, float pitch)
        {
            _orbitYaw = yaw;
            _orbitPitch = Mathf.Clamp(pitch, -30f, 60f);
        }

        /// <summary>The nearest the camera comes to the ground or a wall (m).</summary>
        private const float ThirdClearance = 0.3f;

        private float _thirdDistance = ThirdBack;

        /// <summary>The view from behind is not the player's any more (the user on 0.22.3); only the smoke's views of the
        /// world body (the body the anglers by the water wear) turn it on.</summary>
        public static bool ThirdPersonAllowed;

        public void SetThirdPerson(bool on)
        {
            if (on && !ThirdPersonAllowed)
                on = false;
            if (on && ThirdCamera == null)
                MakeThirdCamera();
            if (on && !ThirdPerson)
            {
                _orbitYaw = _yaw;
                _orbitPitch = ThirdPitch;
            }
            ThirdPerson = on;
            _thirdDistance = new Vector3(ThirdSide, ThirdLift, ThirdBack).magnitude;
            ShowView();
            PlaceThirdCamera(0f);
        }

        private void MakeThirdCamera()
        {
            var go = new GameObject("CameraThird");
            go.transform.SetParent(transform.parent, false);
            var cam = go.AddComponent<Camera>();
            cam.CopyFrom(Camera);
            cam.nearClipPlane = 0.05f;
            cam.enabled = false;
            go.AddComponent<PostFx>();
            Settings.Apply(cam);
            ThirdCamera = cam;
        }

        /// <summary>One of the two cameras draws (and is the scene's main camera: the forest, the water and the fish
        /// follow Camera.main); the eyes' camera keeps its AudioListener either way.</summary>
        private void ShowView()
        {
            bool third = ThirdPerson && ThirdCamera != null;
            Camera.enabled = _viewOn && !third;
            Camera.gameObject.tag = third ? "Untagged" : "MainCamera";
            if (ThirdCamera != null)
            {
                ThirdCamera.enabled = _viewOn && third;
                ThirdCamera.gameObject.tag = third ? "MainCamera" : "Untagged";
            }
        }

        private void LateUpdate()
        {
            if (ThirdPerson)
                PlaceThirdCamera(Mathf.Min(Time.deltaTime, 0.05f));
        }

        /// <summary>The camera behind the angler, turned as the eyes look: pulled in where the ground, a building's
        /// collider or the rising slope behind would come between it and the angler.</summary>
        private void PlaceThirdCamera(float dt)
        {
            if (ThirdCamera == null || World == null || World.Lake == null)
                return;
            var turn = Quaternion.Euler(_orbitPitch, _orbitYaw, 0f);
            var pivot = transform.position + Vector3.up * ThirdPivot;
            var offset = turn * new Vector3(ThirdSide, ThirdLift, -ThirdBack);
            float full = offset.magnitude;
            var back = offset / full;
            float want = full;
            if (UnityEngine.Physics.SphereCast(pivot, 0.2f, back, out var hit, full, ~0, QueryTriggerInteraction.Ignore))
                want = Mathf.Max(0.6f, hit.distance - 0.1f);
            // the ground under the way back (the terrain's height function: not every slope has a collider)
            for (int i = 1; i <= 8; i++)
            {
                float d = want * i / 8f;
                var p = pivot + back * d;
                if (p.y < FloorAt(p.x, p.z) + ThirdClearance)
                {
                    want = Mathf.Max(0.6f, d - want / 8f);
                    break;
                }
            }
            // in at once (never through a wall), out slowly
            _thirdDistance = dt <= 0f || want < _thirdDistance ? want : Mathf.MoveTowards(_thirdDistance, want, dt * 3f);
            var at = pivot + back * _thirdDistance;
            at.y = Mathf.Max(at.y, FloorAt(at.x, at.z) + ThirdClearance);
            ThirdCamera.transform.SetPositionAndRotation(at, turn);
        }

        private float FloorAt(float x, float z)
        {
            float h = World.Lake.HeightAt(x, z);
            if (Lake.OnPier(x, z))
                h = Mathf.Max(h, WorldView.PierDeck);
            if (World.Lake.TryBridgeDeck(x, z, out float deck))
                h = Mathf.Max(h, deck);
            if (Grounds != null)
                h = Mathf.Max(h, Grounds.FloorAt(x, z));
            return Mathf.Max(h, -Lake.WadeDepth);
        }

        private Fishing? _rodHere;

        /// <summary>The smoke's mouse (deg a frame) and keys (the walk's direction): the cast's lock is checked with them.</summary>
        public Vector2 SmokeLook { get; set; }
        public Vector3 SmokeMove { get; set; }

        private void Update()
        {
            if (World == null || World.Lake == null)
                return;
            float dt = Mathf.Min(Time.deltaTime, 0.05f);
            // the cast runs whole once the button is let go (0.22.6): the look and the steps wait until the bail is shut
            _rodHere ??= GetComponent<Fishing>();
            bool castLock = _rodHere != null && _rodHere.CastLocked;
            if (Cursor.lockState == CursorLockMode.Locked && !castLock)
            {
                float mx = Input.GetAxisRaw("Mouse X") * Sensitivity, my = Input.GetAxisRaw("Mouse Y") * Sensitivity;
                if (ThirdPerson)
                {
                    _orbitYaw += mx;
                    _orbitPitch = Mathf.Clamp(_orbitPitch - my, -30f, 60f);
                }
                else
                {
                    _yaw += mx;
                    _pitch = Mathf.Clamp(_pitch - my, -80f, DownLimit);
                }
            }
            if (SmokeLook != Vector2.zero && !castLock)
            {
                _yaw += SmokeLook.x;
                _orbitYaw += SmokeLook.x;
                _pitch = Mathf.Clamp(_pitch - SmokeLook.y, -80f, DownLimit);
            }
            if (Riding != null)
            {
                transform.position = Riding.Seat;
                _ground = transform.position.y;
                _bobAmount = Mathf.MoveTowards(_bobAmount, 0f, dt * 10f);
                Apply();
                return;
            }
            var move = Vector3.zero;
            if (!Frozen && !castLock)
            {
                if (Controls.Held(Act.Forward)) move.z += 1f;
                if (Controls.Held(Act.Back)) move.z -= 1f;
                if (Controls.Held(Act.Right)) move.x += 1f;
                if (Controls.Held(Act.Left)) move.x -= 1f;
                move += SmokeMove;
            }
            float speed = Controls.Held(Act.Run) ? 4.6f : 2.3f;
            if (ThirdPerson && !castLock && (move != Vector3.zero || BodyFollowsView))
                TurnToOrbit(dt);
            Walk(Quaternion.Euler(0f, ThirdPerson ? _orbitYaw : _yaw, 0f) * move.normalized * speed * dt, dt);
        }

        /// <summary>The body (and the eyes, which aim the cast) turns to where the camera behind looks.</summary>
        private void TurnToOrbit(float dt)
        {
            _yaw = Mathf.LerpAngle(_yaw, _orbitYaw, 1f - Mathf.Exp(-dt * 14f));
            Apply();
        }

        /// <summary>One step of walking by <paramref name="flat"/> (also the smoke test's walk up a house's stairs).</summary>
        public void Walk(Vector3 flat, float dt)
        {
                var start = transform.position;
            // Use the surface below the feet so a pier or bridge above the same water stays dry.
            float immersion = Mathf.Clamp01(-FloorAt(start.x, start.z) / Lake.WadeDepth);
            flat *= Mathf.SmoothStep(1f, 0.62f, immersion);
            var p = start;
            // slide along the water's edge and the map's edge: keep whichever part of the step stays walkable
            if (flat != Vector3.zero)
            {
                if (Free(p.x + flat.x, p.z + flat.z))
                    p += flat;
                else if (Mathf.Abs(flat.x) > 0.00001f && Free(p.x + flat.x, p.z))
                    p.x += flat.x;
                else if (Mathf.Abs(flat.z) > 0.00001f && Free(p.x, p.z + flat.z))
                    p.z += flat.z;
                else
                    p = SlideInShallows(p, flat);
            }
            float travelled = Vector2.Distance(new Vector2(start.x, start.z), new Vector2(p.x, p.z));
            _bobAmount = Mathf.MoveTowards(_bobAmount, travelled > 0f ? 1f : 0f, dt * 10f);
            if (travelled > 0f)
            {
                _bobPhase = Mathf.Repeat(_bobPhase + travelled * 4.4f, 2f * Mathf.PI);
                _stepDistance += travelled;
                if (_stepDistance >= StepSpacing)
                {
                    _stepDistance -= StepSpacing;
                    Step?.Invoke(Lake.OnPier(p.x, p.z) || World.Lake.TryBridgeDeck(p.x, p.z, out _));
                }
            }
            float floor = FloorAt(p.x, p.z);
            _ground = Mathf.Lerp(_ground, floor, 1f - Mathf.Exp(-dt * 14f));
            p.y = _ground;
            transform.position = p;
            Apply();
        }

        private Vector3 SlideInShallows(Vector3 at, Vector3 movement)
        {
            var lake = World.Lake;
            if (Lake.OnPier(at.x, at.z) || lake.TryBridgeDeck(at.x, at.z, out _)
                || lake.DepthAt(at.x, at.z) <= 0f
                || lake.DepthAt(at.x + movement.x, at.z + movement.z) <= Lake.WadeDepth)
                return at;

            // A depth contour can be diagonal to both world axes. Keep the requested movement along it.
            const float sample = 0.25f;
            var gradient = new Vector3(
                lake.DepthAt(at.x + sample, at.z) - lake.DepthAt(at.x - sample, at.z), 0f,
                lake.DepthAt(at.x, at.z + sample) - lake.DepthAt(at.x, at.z - sample));
            if (gradient.sqrMagnitude < 0.000001f)
                return at;

            var along = Vector3.ProjectOnPlane(movement, gradient);
            var next = at + along;
            // A curved contour can put the tangent just on the deep side. Bias that step back towards shore.
            if (lake.DepthAt(next.x, next.z) > Lake.WadeDepth)
                next -= gradient.normalized * (along.magnitude * 0.05f);
            return Free(next.x, next.z) ? next : at;
        }

        /// <summary>Optional diagnostic near dissolve. The FPP mesh already excludes the shoulders; dithering perforates visible cloth.</summary>
        public static readonly float NearCut = float.TryParse(System.Environment.GetEnvironmentVariable("FISHSIM_NEAR_CUT"),
            System.Globalization.NumberStyles.Float, System.Globalization.CultureInfo.InvariantCulture, out var cut) ? cut : 0f;

        /// <summary>First person: beyond <see cref="NearCut"/> the angler's own surfaces dissolve over this many metres (0.22.9:
        /// the Meshy body's arm swung past the eyes in the cast and the hard cut tore the sleeve across the view; 0.22.11:
        /// 28 cm speckled the cuff in the steady hold, the user saw a gap at the wrist: 6 cm).</summary>
        public static readonly float NearFade = float.TryParse(System.Environment.GetEnvironmentVariable("FISHSIM_NEAR_FADE"),
            System.Globalization.NumberStyles.Float, System.Globalization.CultureInfo.InvariantCulture, out var fade) ? fade : 0.06f;

        /// <summary>Set by the angler's motion: the cast is on (the near dissolve is used only then).</summary>
        public static bool NearCutNow;

        private void Apply()
        {
            Shader.SetGlobalFloat("_FSNearCut", ThirdPerson || !NearCutNow ? 0f : NearCut);
            Shader.SetGlobalFloat("_FSNearFade", NearFade);
            transform.rotation = Quaternion.Euler(0f, _yaw, 0f);
            Camera.transform.localRotation = Quaternion.Euler(Pitch, 0f, 0f);
            Look();
            Camera.transform.localPosition = new Vector3(0f, EyeHeight + Mathf.Sin(_bobPhase) * _bobAmount * 0.025f, 0f) + LookShift;
        }

        // ------------------------------------------------------------------ looking down: the neck bends, the body leans
        /// <summary>The first 15 deg of looking down are the eyes' alone; beyond, the neck bends (all of the rest).</summary>
        private const float EyesAlone = 15f;

        /// <summary>The neck's joint from the camera (m, the body's frame: up, back): the first-person body's eyes are 12 cm
        /// over the neck joint and 9 cm ahead of it, and the camera 6 cm ahead of the eyes (AnglerMotion.EyeBack).</summary>
        private static readonly Vector3 NeckFromCamera = new(0f, -0.12f, -0.15f);

        /// <summary>The hips' joint the body leans from (m, the player's frame).</summary>
        private static readonly Vector3 Hips = new(0f, 0.95f, -0.15f);

        /// <summary>The body's slight lean forward when looking straight down (deg), from LeanFrom on (Dostęp: slight, from
        /// about 60 deg; 14 deg carried the eyes so far forward that the rear boot left the frame at 80 deg).</summary>
        private const float LeanMost = 8f, LeanFrom = 60f;

        /// <summary>
        /// Looking down in first person (Dostęp on the review of 0.22.3: a man looking at his feet bends his neck, the eyes
        /// go forward and down round the neck's joint, and from about 60 deg the body leans a little; the camera turned in
        /// place saw only the chest from above): the camera's offset from where it stands looking ahead (the player's
        /// frame), the neck's bend and the body's lean (deg) for the first-person body to follow.
        /// </summary>
        public Vector3 LookShift { get; private set; }
        public float NeckBend { get; private set; }
        public float TorsoLean { get; private set; }

        private void Look()
        {
            float down = ThirdPerson ? 0f : Mathf.Max(0f, Pitch);
            NeckBend = Mathf.Max(0f, down - EyesAlone);
            float k = Mathf.Clamp01((down - LeanFrom) / (80f - LeanFrom));
            TorsoLean = LeanMost * k * k * (3f - 2f * k);
            var cam0 = new Vector3(0f, EyeHeight, 0f);
            var neck = cam0 + NeckFromCamera;
            var cam = neck + Quaternion.Euler(NeckBend, 0f, 0f) * -NeckFromCamera;
            cam = Hips + Quaternion.Euler(TorsoLean, 0f, 0f) * (cam - Hips);
            LookShift = cam - cam0;
        }
    }
}

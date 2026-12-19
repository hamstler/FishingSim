using UnityEngine;

namespace FishingSim.Game
{
    /// <summary>
    /// The user's posed Meshy angler with his rod and reel (Wedkarstwo/Retrieve, tools/assets/retrieve_export.py: the
    /// retrieve pose is the rest pose) brought to life: the crank turns (Kolowrotek/Korba about its hub), the rotor turns
    /// 5.2 times as fast, the spool slides in and out once per crank turn, the bail swings open on its two pivots, the
    /// rod follows the right arm during a cast. The free hand balances the throw before returning to the crank.
    /// </summary>
    public sealed class RetrieveRig : MonoBehaviour
    {
        private Transform? _korba, _rotor, _szpula, _bailPivot, _equip, _rod, _levelwind, _tip, _butt;
        private Quaternion _szpulaRot0;
        private Vector3 _spoolAxis, _levelwind0, _equipPos0;
        private Quaternion _korba0, _rotor0, _bail0, _equip0;
        private Vector3 _szpula0, _crankAxis, _rotorAxis, _bailAxis, _grip, _pivot, _knobInKorba, _leftFromKnob;
        private Quaternion _castUpper, _castLower, _castHand;
        private Vector3 _freeWrist;
        private bool _hasCastPose;
        private SkinnedMeshRenderer? _sleeve;
        private int _sleeveShape;
        private float _sleeveFull;
        private bool _baitcaster;
        private float _clock, _nextCast;
        private float _load, _drive, _follow, _entryLift;
        private Transform? _hips, _spine, _chest, _neck;
        private Vector3 _hips0, _ahead;
        private Quaternion _hipsRest, _spineRest, _chestRest, _neckRest;
        private Leg? _leftLeg, _rightLeg;
        private uint _seed;
        private Arm? _left, _right;
        private Vector3 _rightInRod;
        private Quaternion _leftRotInRoot, _rightRotInRod;

        /// <summary>Crank angle (radians), bail 0 shut .. 1 open, rod lift (degrees, + up) and the spool's stroke (m).</summary>
        public float Crank { get; set; }
        public float Bail { get; set; }
        public float Lift { get; set; }
        public float Stroke { get; set; } = 0.007f;
        /// <summary>0 on the crank knob, 1 free of the reel.</summary>
        public float ButtHold { get; set; }
        /// <summary>A local angler's own loop (<see cref="Anglers"/>): slow reeling, now and then a new cast; drawn
        /// still beyond <see cref="AnimateRange"/> from the camera.</summary>
        public bool Auto { get; set; }
        public const float AnimateRange = 70f;
        public bool Ready { get; private set; }
        /// <summary>After LateUpdate: how far each hand ended from its target (m), for the smoke test's log.</summary>
        public float LeftMiss { get; private set; }
        public float RightMiss { get; private set; }
        /// <summary>Set by the smoke test: <see cref="Trace"/> then describes the solve each frame (allocates).</summary>
        public bool Tracing { get; set; }
        public string Trace { get; private set; } = "";

        // Keep both boots planted in actor space, even when the actor itself is moved.
        private sealed class Leg
        {
            private readonly Transform _thigh, _shin, _boot;
            private readonly Quaternion _thigh0, _shin0, _boot0;
            private readonly Vector3 _ankle, _pole;
            private readonly float _a, _b;

            public Leg(Transform root, Transform thigh, Transform shin, Transform boot, Vector3 forward)
            {
                _thigh = thigh;
                _shin = shin;
                _boot = boot;
                _thigh0 = thigh.localRotation;
                _shin0 = shin.localRotation;
                _boot0 = Quaternion.Inverse(root.rotation) * boot.rotation;
                _ankle = root.InverseTransformPoint(boot.position);
                _a = Vector3.Distance(thigh.position, shin.position);
                _b = Vector3.Distance(shin.position, boot.position);
                var bend = Vector3.ProjectOnPlane(shin.position - thigh.position, boot.position - thigh.position);
                _pole = root.InverseTransformDirection(bend + forward * .045f);
            }

            public void Plant(Transform root)
            {
                _thigh.localRotation = _thigh0;
                _shin.localRotation = _shin0;
                var hip = _thigh.position;
                var ankle = root.TransformPoint(_ankle);
                var axis = (ankle - hip).normalized;
                float d = Mathf.Max(.001f, Vector3.Distance(ankle, hip));
                float along = (_a * _a - _b * _b + d * d) / (2f * d);
                var bend = Vector3.ProjectOnPlane(root.TransformDirection(_pole), axis).normalized;
                var knee = axis * along + bend * Mathf.Sqrt(Mathf.Max(0f, _a * _a - along * along));
                _thigh.rotation = Quaternion.FromToRotation(_shin.position - hip, knee) * _thigh.rotation;
                _shin.rotation = Quaternion.FromToRotation(_boot.position - _shin.position, ankle - _shin.position) * _shin.rotation;
                _boot.rotation = root.rotation * _boot0;
            }

            public float Slip(Transform root) => Vector3.Distance(_boot.position, root.TransformPoint(_ankle));
        }

        private sealed class Arm
        {
            public Transform Upper = null!, Lower = null!, Hand = null!;
            public float A, B;
            public Vector3 Pole;   // the elbow's side, in the root's space
            public Quaternion U0, L0, H0, C0;   // the posed local rotations (each frame starts from them)
            public Transform? Clavicle;         // the shoulder bone: swung forward when the hand must reach further
            public Quaternion HandInLower;      // the posed hand's turn relative to the forearm
            public Vector3 ForearmLocal;        // elbow to wrist in the forearm's own space
        }

        public static RetrieveRig? Attach(GameObject model)
        {
            var rig = model.AddComponent<RetrieveRig>();
            return rig.Bind() ? rig : null;
        }

        private Transform? Find(string name) => ModelLibrary.Find(transform, name);

        /// <summary>The thin axis of a part's mesh (a disc's axis), in <paramref name="space"/>.</summary>
        private static Vector3 ThinAxis(Transform? part, Transform space, Vector3 fallback)
        {
            if (part == null || !part.TryGetComponent<MeshFilter>(out var mf) || mf.sharedMesh == null)
                return fallback;
            var e = mf.sharedMesh.bounds.extents;
            var local = e.x <= e.y && e.x <= e.z ? Vector3.right : e.y <= e.z ? Vector3.up : Vector3.forward;
            return space.InverseTransformDirection(part.TransformDirection(local)).normalized;
        }

        private bool Bind()
        {
            _korba = Find("Kolowrotek/Korba");
            _rotor = Find("Kolowrotek/Rotor");
            _szpula = Find("Kolowrotek/Szpula");
            _equip = Find("Spinning | Retrieve equipment") ?? Find("Feeder | Retrieve equipment") ?? Find("Casting | Retrieve equipment");
            if (_equip == null)
                foreach (var t in GetComponentsInChildren<Transform>(true))
                    if (t.name.EndsWith("Retrieve equipment")) _equip = t;
            _rod = Find("Wedka");
            _tip = Find("Wedka/Szczytowka");
            _butt = Find("Wedka/Kapsel-dolnika");
            var knob = Find("Kolowrotek/Galka-korby");
            if (_korba != null)
            {
                _korba0 = _korba.localRotation;
                _crankAxis = ThinAxis(Find("Kolowrotek/Naba-korby"), _korba, Vector3.up);
            }
            if (_rotor != null)
            {
                _rotor0 = _rotor.localRotation;
                _rotorAxis = ThinAxis(Find("Kolowrotek/Kosz-rotora"), _rotor, Vector3.up);
                // the bail on a pivot through its two pins
                var p1 = Find("Kolowrotek/Sworzen-kablaka-1");
                var p2 = Find("Kolowrotek/Sworzen-kablaka--1");
                var wire = Find("Kolowrotek/Kablak");
                if (p1 != null && p2 != null && wire != null)
                {
                    _bailPivot = new GameObject("BailPivot").transform;
                    _bailPivot.SetParent(_rotor, false);
                    _bailPivot.position = (Center(p1) + Center(p2)) * 0.5f;
                    _bailAxis = _rotor.InverseTransformDirection(Center(p1) - Center(p2)).normalized;
                    wire.SetParent(_bailPivot, true);
                    if (Find("Kolowrotek/Rolka-prowadzaca") is { } roller) roller.SetParent(_bailPivot, true);
                    _bail0 = _bailPivot.localRotation;
                }
            }
            if (_szpula != null)
            {
                _szpula0 = _szpula.localPosition;
                _szpulaRot0 = _szpula.localRotation;
                // a baitcaster: the spool turns about its own axis, the level-wind slides along it
                _spoolAxis = ThinAxis(Find("Kolowrotek/Krawedz-szpuli-1") ?? Find("Kolowrotek/Rdzen-szpuli"), _szpula, Vector3.right);
                _levelwind = Find("Kolowrotek/Wodzik");
                if (_levelwind != null)
                    _levelwind0 = _levelwind.localPosition;
            }
            if (_equip != null)
            {
                _equip0 = _equip.localRotation;
                _equipPos0 = _equip.localPosition;
                _grip = _equip.InverseTransformPoint((Find("Wedka/Chwyt-dloni") ?? _equip).position);
            }
            _left = ArmOf("LeftArm", "LeftForeArm", "LeftHand");
            var rightShoulder = Find("RightArm");
            _right = ArmOf("RightArm", "RightForeArm", "RightHand");
            if (_left != null && _korba != null)
            {
                var knobAt = knob != null ? Center(knob) : _left.Hand.position;
                _knobInKorba = _korba.InverseTransformPoint(knobAt);
                _leftFromKnob = transform.InverseTransformDirection(_left.Hand.position - knobAt);
                _freeWrist = transform.InverseTransformPoint(_left.Hand.position);
                _leftRotInRoot = Quaternion.Inverse(transform.rotation) * _left.Hand.rotation;
            }
            if (_right != null && _rod != null)
            {
                _rightInRod = _rod.InverseTransformPoint(_right.Hand.position);
                _rightRotInRod = Quaternion.Inverse(_rod.rotation) * _right.Hand.rotation;
            }
            // the rod is raised from the elbow (the forearm swings it), not turned in the wrist
            if (_equip != null)
                _pivot = _equip.InverseTransformPoint(_right != null ? _right.Lower.position : (Find("Wedka/Chwyt-dloni") ?? _equip).position);
            // Work in the actor's chest frame, including on imports whose root faces either way.
            if (_right != null && rightShoulder != null)
            {
                // Cast beside the head, in a vertical plane over the throwing shoulder.
                var up = transform.up;
                var forward = _left != null
                    ? Vector3.Cross(rightShoulder.position - _left.Upper.position, up).normalized
                    : Vector3.ProjectOnPlane(_right.Hand.position - _right.Upper.position, up).normalized;
                _ahead = transform.InverseTransformDirection(forward);
                _hips = Find("Hips");
                _spine = Find("Spine02");
                _chest = Find("Spine");
                _neck = Find("neck");
                if (_hips != null && _spine != null && _chest != null && _neck != null
                    && Find("LeftUpLeg") is { } lt && Find("LeftLeg") is { } ls && Find("LeftFoot") is { } lf
                    && Find("RightUpLeg") is { } rt && Find("RightLeg") is { } rs && Find("RightFoot") is { } rf)
                {
                    _hips0 = _hips.localPosition;
                    _hipsRest = _hips.localRotation;
                    _spineRest = _spine.localRotation;
                    _chestRest = _chest.localRotation;
                    _neckRest = _neck.localRotation;
                    _leftLeg = new Leg(transform, lt, ls, lf, forward);
                    _rightLeg = new Leg(transform, rt, rs, rf, forward);
                }
                // The baitcaster already has an outward-set elbow and a different palm angle.
                bool fitted = _right.Upper != rightShoulder;
                var side = Vector3.Cross(up, forward) * (fitted ? 1f : 0.1f);
                var upper = (forward + side * 0.29f - up * 0.035f).normalized;
                var handRest = _right.Hand.rotation;
                var wristRest = _right.Hand.position;
                // Let the elbow lead out to the side and the wrist come back in beside the temple.
                var upright = Vector3.ProjectOnPlane(up - side * 0.24f, upper).normalized;
                // Slightly close the elbow past square at the top of the backswing.
                var forearm = Vector3.RotateTowards(upright, -upper, 11f * Mathf.Deg2Rad, 0f);
                // Carry the bend plane with the upper arm. The elbow then flexes about a
                // single hinge instead of twisting the cuff around the upper sleeve.
                var restPlane = Quaternion.LookRotation(_right.Lower.position - _right.Upper.position,
                    _right.Hand.position - _right.Lower.position);
                var castPlane = Quaternion.LookRotation(upper, forearm);
                _right.Upper.rotation = castPlane * Quaternion.Inverse(restPlane) * _right.Upper.rotation;
                _right.Lower.rotation = Quaternion.FromToRotation(_right.Hand.position - _right.Lower.position, forearm) * _right.Lower.rotation;
                if (_tip != null && _butt != null)
                {
                    // Compensate for the angle of each rod in the palm. Limit wrist extension
                    // and carry the entire grip so the reel and handle stay seated.
                    var rodAxis = (_tip.position - Center(_butt)).normalized;
                    var liftedAxis = _right.Hand.rotation * Quaternion.Inverse(handRest) * rodAxis;
                    float backAngle = 49f * Mathf.Deg2Rad;
                    if (fitted)
                    {
                        // The fitted wrist brings the tip farther back. Preserve its
                        // horizontal reach for both rod lengths and scaled instances.
                        float reach = Vector3.Distance(wristRest, _tip.position);
                        if (reach > _right.B)
                            backAngle = Mathf.Asin(Mathf.Sin(backAngle) - 0.68f * _right.B / reach);
                    }
                    var behind = Vector3.RotateTowards(up, -forward, backAngle, 0f);
                    var correction = Quaternion.FromToRotation(liftedAxis, behind);
                    _right.Hand.rotation = Quaternion.RotateTowards(Quaternion.identity, correction, 35f) * _right.Hand.rotation;
                }
                _castHand = _right.Hand.localRotation;
                _castUpper = _right.Upper.localRotation;
                _castLower = _right.Lower.localRotation;
                _hasCastPose = true;
                Reset(_right);
            }
            _baitcaster = _rotor == null;
            // the turns the right way round, whatever the parts' axes: the crank forwards, over the top towards the rod's
            // tip (the user, 2026-11-30), the
            // rotor clockwise seen from the front (its spin along the rod towards the tip), a baitcaster's spool
            // winding over its top towards the angler
            if (_tip != null && _butt != null)
            {
                var ahead = (_tip.position - Center(_butt)).normalized;
                var up = Vector3.ProjectOnPlane(transform.up, ahead).normalized;
                var side = Vector3.Cross(up, ahead);
                if (_korba != null)
                {
                    var spin = SpinOf(_korba, a => _korba0 * Quaternion.AngleAxis(a * Mathf.Rad2Deg, _crankAxis), Vector3.ProjectOnPlane(up, _korba.TransformDirection(_crankAxis)));
                    _crankAxis *= TopAhead(spin, up, ahead);
                }
                if (_rotor != null)
                {
                    var spin = SpinOf(_rotor, a => _rotor0 * Quaternion.AngleAxis(a * Mathf.Rad2Deg, _rotorAxis), side);
                    if (Vector3.Dot(spin, ahead) < 0f) _rotorAxis = -_rotorAxis;
                }
                else if (_szpula != null)
                {
                    var spin = SpinOf(_szpula, a => _szpulaRot0 * Quaternion.AngleAxis(a * Mathf.Rad2Deg, _spoolAxis), up);
                    _spoolAxis *= -TopAhead(spin, up, ahead);
                }
            }
            _seed = (uint)(Mathf.RoundToInt(transform.position.x * 10f) * 73856093 ^ Mathf.RoundToInt(transform.position.z * 10f) * 19349663);
            _nextCast = 6f + Hash(1) * 20f;
            Ready = _korba != null;
            Debug.Log($"RETRIEVE rig {name}: crank {_korba != null}, rotor {_rotor != null}, spool {_szpula != null}, bail {_bailPivot != null}, " +
                      $"arms {_left != null}/{_right != null}, knob {knob != null}");
            return _korba != null || _equip != null;
        }

        private float Hash(uint k)
        {
            uint h = (_seed + k * 0x9E3779B9u) * 0x85EBCA6Bu;
            h ^= h >> 13;
            h *= 0xC2B2AE35u;
            h ^= h >> 16;
            return (h & 0xFFFFFF) / 16777216f;
        }

        /// <summary>The local angler's loop: reeling at an easy pace with pauses; every 25-70 s the bail opens, the rod
        /// goes back over the right shoulder and forward, the bail shuts and the reeling goes on.</summary>
        private void Step(float dt)
        {
            _clock += dt;
            float c = _clock - _nextCast;
            if (c < 0f)
            {
                // reeling in bursts: 4 s on, 2 s still
                float phase = Mathf.Repeat(_clock + Hash(2) * 6f, 6f);
                float speed = Ease(0f, .4f, phase) * (1f - Ease(3.6f, 4f, phase)) * Ease(0f, .45f, -c);
                Crank += speed * 0.9f * Mathf.PI * 2f * dt;
                Bail = 0f;
                Lift += (4f + 4f * speed - Lift) * (1f - Mathf.Exp(-5f * dt));
                _entryLift = Lift;
                ButtHold = Mathf.MoveTowards(ButtHold, 0f, 2f * dt);
                return;
            }
            Cast(c);
            if (c > 3.2f)
            {
                _nextCast = _clock + 25f + Hash((uint)_clock) * 45f;
            }
        }

        private static float Ease(float from, float to, float t) => Mathf.SmoothStep(0f, 1f, (t - from) / (to - from));

        /// <summary>One cast, <paramref name="c"/> seconds in (3.2 s in all).</summary>
        public void Cast(float c)
        {
            Bail = _baitcaster ? 0f : Ease(.1f, .55f, c) * (1f - Ease(2.56f, 2.96f, c));
            ButtHold = Mathf.SmoothStep(0f, 1f, (c - 0.18f) / 0.40f)
                * Mathf.SmoothStep(1f, 0f, (c - 2.06f) / 0.75f);
            // The hips start the drive while the rod is still travelling backwards.
            _load = Ease(.32f, 1.36f, c) * (1f - Ease(1.38f, 1.95f, c));
            _drive = Ease(1.45f, 1.98f, c) * (1f - Ease(2.04f, 3.14f, c));
            _follow = Ease(1.62f, 2.12f, c) * (1f - Ease(2.12f, 3.18f, c));
            Lift = Mathf.Lerp(_entryLift, 2f, Ease(0f, .45f, c))
                + 80f * Ease(.45f, 1.55f, c) - 90f * Ease(1.55f, 2.05f, c)
                + 16f * Ease(2.05f, 2.85f, c) - 2f * Ease(2.85f, 3.2f, c);
        }

        /// <summary>
        /// Which way a part really turns for a positive angle, measured on the model (axes and mirrored imports make a
        /// sign in the code meaningless): a point beside the part's pivot, <paramref name="across"/> off the axis, is
        /// moved by <paramref name="turn"/>(0) and (0.05) and the spin vector worked out from its path. Returns the
        /// world spin axis (length ~1) for a positive angle.
        /// </summary>
        internal static Vector3 SpinOf(Transform part, System.Func<float, Quaternion> turn, Vector3 across)
        {
            var rest = part.localRotation;
            part.localRotation = turn(0f);
            var probe = new GameObject("SpinProbe").transform;
            probe.SetParent(part, true);
            probe.position = part.position + across.normalized * 0.03f;
            var p0 = probe.position;
            part.localRotation = turn(0.05f);
            var p1 = probe.position;
            part.localRotation = rest;
            DestroyImmediate(probe.gameObject);
            var r = p0 - part.position;
            return Vector3.Cross(r, p1 - p0) / Mathf.Max(r.sqrMagnitude * 0.05f, 1e-9f);
        }

        /// <summary>+1 when a positive angle takes the top of the circle (<paramref name="up"/>) towards
        /// <paramref name="ahead"/> (a reel's crank: over the top towards the rod's tip), else -1.</summary>
        internal static float TopAhead(Vector3 spin, Vector3 up, Vector3 ahead) => Vector3.Dot(Vector3.Cross(spin, up), ahead) >= 0f ? 1f : -1f;

        private static Vector3 Center(Transform t) =>
            t.TryGetComponent<MeshRenderer>(out var r) ? r.bounds.center : t.position;

        // The spinning and feeder exports share a sleeve whose centres are offset from
        // the imported joints. Insert pivots in bind space, keeping the skin and grip
        // exactly where the artist placed them. Other skeletons use their own joints.
        private void FitCastingPivots(ref Transform shoulder, ref Transform elbow, ref Transform wrist)
        {
            var skin = GetComponentInChildren<SkinnedMeshRenderer>();
            if (skin == null || skin.sharedMesh == null)
                return;
            var bones = skin.bones;
            var bind = skin.sharedMesh.bindposes;
            int a = System.Array.IndexOf(bones, shoulder);
            int b = System.Array.IndexOf(bones, elbow);
            int c = System.Array.IndexOf(bones, wrist);
            if (a < 0 || b < 0 || c < 0)
                return;
            var importedElbow = bind[b].inverse.MultiplyPoint3x4(Vector3.zero);
            if (Vector3.Distance(importedElbow, new Vector3(0.1922f, 1.2933f, 0.0985f)) > 0.003f)
                return;
            _sleeveShape = skin.sharedMesh.GetBlendShapeIndex("CastSleeve");
            if (_sleeveShape >= 0)
            {
                _sleeve = skin;
                _sleeveFull = skin.sharedMesh.GetBlendShapeFrameWeight(_sleeveShape, 0);
            }
            shoulder = Pivot(shoulder, a, new Vector3(0.217f, 1.44f, -0.136f));
            elbow = Pivot(elbow, b, new Vector3(0.290f, 1.195f, 0.040f));
            wrist = Pivot(wrist, c, new Vector3(0.155f, 1.224f, 0.279f));

            Transform Pivot(Transform bone, int index, Vector3 centre)
            {
                var pivot = new GameObject(bone.name + "Pivot").transform;
                pivot.SetParent(bone.parent, false);
                pivot.SetPositionAndRotation(bone.TransformPoint(bind[index].MultiplyPoint3x4(centre)), bone.rotation);
                bone.SetParent(pivot, true);
                return pivot;
            }
        }

        private Arm? ArmOf(string upper, string lower, string hand)
        {
            var u = Find(upper);
            var l = Find(lower);
            var h = Find(hand);
            if (u == null || l == null || h == null)
                return null;
            if (upper == "RightArm")
                FitCastingPivots(ref u, ref l, ref h);
            var arm = new Arm { Upper = u, Lower = l, Hand = h, A = Vector3.Distance(u.position, l.position), B = Vector3.Distance(l.position, h.position),
                U0 = u.localRotation, L0 = l.localRotation, H0 = h.localRotation, Clavicle = u.parent };
            if (arm.Clavicle != null)
                arm.C0 = arm.Clavicle.localRotation;
            var mid = (u.position + h.position) * 0.5f;
            arm.Pole = transform.InverseTransformDirection((l.position - mid).normalized);
            arm.HandInLower = Quaternion.Inverse(l.rotation) * h.rotation;
            arm.ForearmLocal = l.InverseTransformDirection(h.position - l.position).normalized;
            return arm;
        }

        private void MoveBody()
        {
            if (_leftLeg == null || _rightLeg == null || _hips == null || _spine == null || _chest == null || _neck == null)
                return;
            _hips.localPosition = _hips0;
            _hips.localRotation = _hipsRest;
            _spine.localRotation = _spineRest;
            _chest.localRotation = _chestRest;
            _neck.localRotation = _neckRest;
            var origin = _chest.position;
            var rest = _chest.rotation;
            var up = transform.up;
            var forward = transform.TransformDirection(_ahead);
            var side = Vector3.Cross(up, forward);
            float breath = Mathf.Sin(_clock * 1.65f + Hash(3) * 6.28f);
            float shift = _drive - _load;
            float turn = 16f * _load - 9f * _follow;
            float tilt = -4f * _load + 8f * _follow + .55f * breath;
            _hips.position += forward * (.052f * shift) - side * (.038f * shift)
                - up * (.014f + .034f * _load + .026f * _drive - .003f * breath);
            _hips.rotation = Quaternion.AngleAxis(7f * (_load - _drive), up) * _hips.rotation;
            _leftLeg.Plant(transform);
            _rightLeg.Plant(transform);
            var twist = Quaternion.AngleAxis(turn * .5f, up) * Quaternion.AngleAxis(tilt * .5f, side);
            _spine.rotation = twist * _spine.rotation;
            _chest.rotation = twist * _chest.rotation;
            // Eyes stay on the water. Carry the grip with the rib cage before solving either arm.
            var delta = _chest.rotation * Quaternion.Inverse(rest);
            _neck.rotation = Quaternion.Slerp(Quaternion.identity, Quaternion.Inverse(delta), .82f) * _neck.rotation;
            if (_equip != null)
            {
                _equip.position = _chest.position + delta * (_equip.position - origin);
                _equip.rotation = delta * _equip.rotation;
            }
        }

        private void LateUpdate()
        {
            if (Auto)
            {
                var cam = Camera.main;
                if (cam != null && (cam.transform.position - transform.position).sqrMagnitude > AnimateRange * AnimateRange)
                    return;
                Step(Mathf.Min(Time.deltaTime, 0.1f));
            }
            else _clock += Time.deltaTime;
            if (_korba != null)
                _korba.localRotation = _korba0 * Quaternion.AngleAxis(Crank * Mathf.Rad2Deg, _crankAxis);
            if (_rotor != null)
                _rotor.localRotation = _rotor0 * Quaternion.AngleAxis(Crank * 5.2f * Mathf.Rad2Deg, _rotorAxis);
            if (_szpula != null && _rotor != null)
                _szpula.localPosition = _szpula0 + _rotorAxis * (Stroke * Mathf.Sin(Crank));
            else if (_szpula != null)
            {
                // baitcaster: 6.3 spool turns a crank turn; the level-wind crosses the spool every few turns
                _szpula.localRotation = _szpulaRot0 * Quaternion.AngleAxis(Crank * 6.3f * Mathf.Rad2Deg, _spoolAxis);
                if (_levelwind != null && _levelwind.parent != null)
                {
                    var along = _levelwind.parent.InverseTransformDirection(_szpula.TransformDirection(_spoolAxis));
                    float tri = Mathf.PingPong(Crank / (Mathf.PI * 2f) * 0.25f, 1f) * 2f - 1f;
                    _levelwind.localPosition = _levelwind0 + along * (0.012f * tri);
                }
            }
            if (_bailPivot != null)
                _bailPivot.localRotation = _bail0 * Quaternion.AngleAxis(-Bail * 150f, _bailAxis);
            Reset(_left);
            Reset(_right);
            if (_equip != null)
            {
                // the rod raised about the right hand's grip (about the rod's own side axis)
                _equip.localRotation = _equip0;
                _equip.localPosition = _equipPos0;
                // the rod's own side: across the line from the grip to the tip, level
                var tipAt = _tip != null ? _tip.position : _equip.TransformPoint(_grip) + _equip.forward;
                var side = Vector3.Cross(tipAt - _equip.TransformPoint(_grip), Vector3.up).normalized;
                var before = _equip.TransformPoint(_pivot);
                _equip.rotation = Quaternion.AngleAxis(_hasCastPose ? Mathf.Min(Lift, 8f) : Lift, side) * _equip.rotation;
                _equip.position += before - _equip.TransformPoint(_pivot);
            }
            MoveBody();
            if (_right != null && _rod != null)
            {
                float raised = Mathf.InverseLerp(8f, 82f, Lift);
                // Restore the upper sleeve volume as the shoulder comes up.
                if (_sleeve != null && _equip != null)
                    _sleeve.SetBlendShapeWeight(_sleeveShape, raised * _sleeveFull);
                var t = _rod.TransformPoint(_rightInRod);
                Solve(_right, t, _rod.rotation * _rightRotInRod);
                if (raised > 0f && _equip != null && _hasCastPose)
                {
                    _right.Upper.localRotation = Quaternion.Slerp(_right.Upper.localRotation, _castUpper, raised);
                    _right.Lower.localRotation = Quaternion.Slerp(_right.Lower.localRotation, _castLower, raised);
                    _right.Hand.localRotation = Quaternion.Slerp(_right.Hand.localRotation, _castHand, raised);
                    // Carry the tackle through the same rotation as the palm, about its grip.
                    var rodTurn = _right.Hand.rotation * Quaternion.Inverse(_rightRotInRod);
                    _equip.rotation = rodTurn * Quaternion.Inverse(_rod.rotation) * _equip.rotation;
                    _equip.position += _right.Hand.position - _rod.TransformPoint(_rightInRod);
                    t = _rod.TransformPoint(_rightInRod);
                }
                RightMiss = Vector3.Distance(_right.Hand.position, t);
                if (Tracing)
                {
                    Trace = $"R reach {Vector3.Distance(_right.Upper.position, t):0.000}/{_right.A + _right.B:0.000}";
                    if (_leftLeg != null && _rightLeg != null)
                        Trace += $" boot mm {1000f * Mathf.Max(_leftLeg.Slip(transform), _rightLeg.Slip(transform)):0.00}";
                }
            }
            if (_left != null && _korba != null)
            {
                // the wrist goes round with the knob, the same way beside it (it was carried round the hub at the
                // wrist's own distance, so the knob slid out of the fist)
                var t = _korba.TransformPoint(_knobInKorba) + transform.TransformDirection(_leftFromKnob);
                var hand = transform.rotation * _leftRotInRoot;
                if (ButtHold > 0f)
                {
                    var forward = transform.TransformDirection(_ahead);
                    var outward = Vector3.Cross(forward, transform.up);
                    // A fixed rest target avoids carrying the crank's stop angle into the throw.
                    var free = transform.TransformPoint(_freeWrist)
                        + outward * (.10f + .045f * _load)
                        + forward * (-.065f + .055f * _load - .05f * _follow)
                        - transform.up * (.13f - .09f * _load + .055f * _follow);
                    t = Vector3.Lerp(t, free, ButtHold) + outward * (.055f * Mathf.Sin(Mathf.PI * ButtHold));
                    hand = Quaternion.AngleAxis(-12f * ButtHold, outward) * hand;
                }
                Solve(_left, t, hand);
                LeftMiss = Vector3.Distance(_left.Hand.position, t);
                if (Tracing)
                {
                    Trace += $" L reach {Vector3.Distance(_left.Upper.position, t):0.000}/{_left.A + _left.B:0.000}";
                    if (_tip != null && _butt != null && Find("Kolowrotek/Galka-korby") is { } knob)
                    {
                        var ahead = (_tip.position - Center(_butt)).normalized;
                        var up = Vector3.ProjectOnPlane(transform.up, ahead).normalized;
                        var k = Center(knob) - _korba.position;
                        Trace += $" knob ahead {Vector3.Dot(k, ahead):0.000} up {Vector3.Dot(k, up):0.000}";
                    }
                }
            }
        }

        private static void Reset(Arm? arm)
        {
            if (arm == null)
                return;
            if (arm.Clavicle != null) arm.Clavicle.localRotation = arm.C0;
            arm.Upper.localRotation = arm.U0;
            arm.Lower.localRotation = arm.L0;
            arm.Hand.localRotation = arm.H0;
        }

        /// <summary>Two-bone IK: the hand to <paramref name="target"/> with the elbow kept on its posed side.</summary>
        private void Solve(Arm arm, Vector3 target, Quaternion handRot)
        {
            // out of reach: the shoulder comes forward (the clavicle turns the upper arm's root towards the target)
            float need = Vector3.Distance(arm.Upper.position, target) - (arm.A + arm.B) * 0.985f;
            if (need > 0f && arm.Clavicle != null)
            {
                var root = arm.Clavicle.position;
                var arm0 = arm.Upper.position - root;
                float len = arm0.magnitude;
                var shoulderAxis = Vector3.Cross(arm0, target - arm.Upper.position);
                if (len > 0.01f && shoulderAxis.sqrMagnitude > 1e-8f)
                    arm.Clavicle.rotation = Quaternion.AngleAxis(Mathf.Min(need / len, 0.45f) * Mathf.Rad2Deg, shoulderAxis.normalized) * arm.Clavicle.rotation;
            }
            Vector3 a = arm.Upper.position;
            Vector3 b = arm.Lower.position;
            Vector3 c = arm.Hand.position;
            float lab = arm.A, lcb = arm.B;
            float lat = Mathf.Clamp(Vector3.Distance(a, target), 0.01f, lab + lcb - 0.001f);
            // the elbow's angle for that reach (law of cosines) and the shoulder's turn towards the target
            float cosA = Mathf.Clamp((lab * lab + lat * lat - lcb * lcb) / (2f * lab * lat), -1f, 1f);
            var toTarget = (target - a).normalized;
            // the elbow on the side where the hand's turn puts the forearm: the wrist then hardly bends
            var wantLower = handRot * Quaternion.Inverse(arm.HandInLower);
            var idealElbow = target - (wantLower * arm.ForearmLocal) * lcb;
            var pole = Vector3.ProjectOnPlane(idealElbow - a, toTarget);
            // Keep the elbow on the authored side as the wrist passes the forearm axis.
            var guide = Vector3.ProjectOnPlane(transform.TransformDirection(arm.Pole), toTarget).normalized;
            pole += guide * (.035f + Mathf.Max(0f, -Vector3.Dot(pole, guide)));
            var bendNormal = Vector3.Cross(toTarget, pole.normalized).normalized;
            if (bendNormal.sqrMagnitude < 1e-6f)
                bendNormal = Vector3.Cross(toTarget, Vector3.up).normalized;
            var elbowDir = Quaternion.AngleAxis(Mathf.Acos(cosA) * Mathf.Rad2Deg, bendNormal) * toTarget;   // towards the pole
            var elbow = a + elbowDir * lab;
            arm.Upper.rotation = Quaternion.FromToRotation(b - a, elbow - a) * arm.Upper.rotation;
            b = arm.Lower.position;
            c = arm.Hand.position;
            arm.Lower.rotation = Quaternion.FromToRotation(c - b, target - b) * arm.Lower.rotation;
            // the forearm rolled about its own axis to the hand's twist (the skin's twist then runs along it)
            var axis = (arm.Hand.position - arm.Lower.position).normalized;
            var delta = wantLower * Quaternion.Inverse(arm.Lower.rotation);
            float along = Vector3.Dot(new Vector3(delta.x, delta.y, delta.z), axis);
            float roll = Mathf.DeltaAngle(0f, 2f * Mathf.Atan2(along, delta.w) * Mathf.Rad2Deg);
            arm.Lower.rotation = Quaternion.AngleAxis(roll, axis) * arm.Lower.rotation;
            arm.Hand.rotation = handRot;
        }
    }
}

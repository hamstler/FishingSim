using UnityEngine;

namespace FishingSim.Game
{
    /// <summary>
    /// The user's posed Meshy angler with his rod and reel (Wedkarstwo/Retrieve, tools/assets/retrieve_export.py: the
    /// retrieve pose is the rest pose) brought to life: the crank turns (Kolowrotek/Korba about its hub), the rotor turns
    /// 5.2 times as fast, the spool slides in and out once per crank turn, the bail swings open on its two pivots, the
    /// rod follows the right arm during a cast. The left hand follows the knob while reeling and travels to the hip
    /// on the backswing, blending into a relaxed A stance.
    /// </summary>
    public sealed class RetrieveRig : MonoBehaviour
    {
        private Transform? _korba, _rotor, _szpula, _bailPivot, _equip, _rod, _levelwind, _tip, _butt;
        private Quaternion _szpulaRot0;
        private Vector3 _spoolAxis, _levelwind0, _equipPos0;
        private Quaternion _korba0, _rotor0, _bail0, _equip0;
        private Vector3 _szpula0, _crankAxis, _rotorAxis, _bailAxis, _grip, _pivot, _knobInKorba, _leftFromKnob;
        private Vector3 _bodyRight, _bodyForward;
        private Quaternion _relaxedUpper, _relaxedLower;
        private bool _baitcaster;
        private float _clock, _nextCast;
        private uint _seed;
        private Arm? _left, _right;
        private Vector3 _rightInRod;
        private Quaternion _leftRotInRoot, _rightRotInRod;

        /// <summary>Crank angle (radians), bail 0 shut .. 1 open, rod lift (degrees, + up) and the spool's stroke (m).</summary>
        public float Crank { get; set; }
        public float Bail { get; set; }
        public float Lift { get; set; }
        public float Stroke { get; set; } = 0.007f;
        /// <summary>0 on the crank knob, 1 in the relaxed A stance. Retains the original cast control for the rig callers.</summary>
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
            _right = ArmOf("RightArm", "RightForeArm", "RightHand");
            if (_left != null && _korba != null)
            {
                var knobAt = knob != null ? Center(knob) : _left.Hand.position;
                _knobInKorba = _korba.InverseTransformPoint(knobAt);
                _leftFromKnob = transform.InverseTransformDirection(_left.Hand.position - knobAt);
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
            if (_left != null && _right != null)
            {
                var across = Vector3.ProjectOnPlane(_right.Upper.position - _left.Upper.position, transform.up).normalized;
                _bodyRight = transform.InverseTransformDirection(across);
                _bodyForward = transform.InverseTransformDirection(Vector3.Cross(across, transform.up));
                // Retrieve assets bake the gripping pose into the skeleton. Reconstruct the relaxed
                // A stance once, with a small elbow bend and no additional axial roll at the wrist.
                var forward = transform.TransformDirection(_bodyForward);
                var upperDirection = (-transform.up - across * 0.39f).normalized;
                var lowerDirection = (-transform.up - across * 0.20f + forward * 0.15f).normalized;
                _left.Upper.rotation = Quaternion.FromToRotation(_left.Lower.position - _left.Upper.position, upperDirection) * _left.Upper.rotation;
                _left.Lower.rotation = Quaternion.FromToRotation(_left.Hand.position - _left.Lower.position, lowerDirection) * _left.Lower.rotation;
                _relaxedUpper = _left.Upper.localRotation;
                _relaxedLower = _left.Lower.localRotation;
                Reset(_left);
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
                bool reeling = Mathf.Repeat(_clock + Hash(2) * 6f, 6f) < 4f;
                Crank += (reeling ? 0.9f : 0f) * Mathf.PI * 2f * dt;
                Bail = 0f;
                Lift = Mathf.MoveTowards(Lift, reeling ? 8f : 4f, 10f * dt);
                ButtHold = Mathf.MoveTowards(ButtHold, 0f, 2f * dt);
                return;
            }
            Cast(c);
            if (c > 3.2f)
            {
                _nextCast = _clock + 25f + Hash((uint)_clock) * 45f;
                Lift = 0f;
            }
        }

        /// <summary>One cast, <paramref name="c"/> seconds in (3.2 s in all).</summary>
        public void Cast(float c)
        {
            Bail = _baitcaster ? 0f : Mathf.Clamp01(c / 0.5f) * (1f - Mathf.Clamp01((c - 2.6f) / 0.4f));
            ButtHold = Mathf.SmoothStep(0f, 1f, (c - 0.18f) / 0.55f)
                * Mathf.SmoothStep(1f, 0f, (c - 2.06f) / 0.75f);
            Lift = c < 0.6f ? 4f : c < 1.6f ? Mathf.SmoothStep(4f, 90f, (c - 0.6f) / 1f) : c < 1.95f ? Mathf.Lerp(90f, -8f, (c - 1.6f) / 0.35f)
                : Mathf.Lerp(-8f, 6f, Mathf.Clamp01((c - 1.95f) / 1.2f));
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

        private Arm? ArmOf(string upper, string lower, string hand)
        {
            var u = Find(upper);
            var l = Find(lower);
            var h = Find(hand);
            if (u == null || l == null || h == null)
                return null;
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

        private void LateUpdate()
        {
            if (Auto)
            {
                var cam = Camera.main;
                if (cam != null && (cam.transform.position - transform.position).sqrMagnitude > AnimateRange * AnimateRange)
                    return;
                Step(Mathf.Min(Time.deltaTime, 0.1f));
            }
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
                _equip.rotation = Quaternion.AngleAxis(Lift, side) * _equip.rotation;
                _equip.position += before - _equip.TransformPoint(_pivot);
            }
            if (_right != null && _rod != null)
            {
                float raised = Mathf.SmoothStep(0f, 1f, Mathf.InverseLerp(8f, 82f, Lift));
                var t = _rod.TransformPoint(_rightInRod);
                Vector3? castElbow = null;
                if (raised > 0f && _equip != null && _bodyRight.sqrMagnitude > 0.5f)
                {
                    var side = transform.TransformDirection(_bodyRight);
                    var forward = transform.TransformDirection(_bodyForward);
                    var up = transform.up;
                    var upper = (up * 0.66f + forward * 0.42f + side * 0.30f).normalized;
                    var fore = Vector3.ProjectOnPlane(up * 0.72f - forward * 0.80f + side * 0.16f, upper).normalized;
                    var elbow = _right.Upper.position + upper * _right.A;
                    t = Vector3.Lerp(t, elbow + fore * _right.B, raised);
                    // Orient the tackle with the forearm, then keep the handle at the wrist throughout the turn.
                    var from = (_rod.rotation * _rightRotInRod) * Quaternion.Inverse(_right.HandInLower) * _right.ForearmLocal;
                    var turn = Quaternion.FromToRotation(from, fore);
                    _equip.rotation = Quaternion.Slerp(Quaternion.identity, turn, raised) * _equip.rotation;
                    _equip.position += t - _rod.TransformPoint(_rightInRod);
                    castElbow = elbow;
                }
                Solve(_right, t, _rod.rotation * _rightRotInRod, castElbow, raised);
                RightMiss = Vector3.Distance(_right.Hand.position, t);
                if (Tracing) Trace = $"R reach {Vector3.Distance(_right.Upper.position, t):0.000}/{_right.A + _right.B:0.000}";
            }
            if (_left != null && _korba != null)
            {
                // the wrist goes round with the knob, the same way beside it (it was carried round the hub at the
                // wrist's own distance, so the knob slid out of the fist)
                var t = _korba.TransformPoint(_knobInKorba) + transform.TransformDirection(_leftFromKnob);
                var hand = transform.rotation * _leftRotInRoot;
                float release = _bodyRight.sqrMagnitude > 0.5f ? Mathf.Clamp01(ButtHold) : 0f;
                // While the arm is free there is no wrist target. Blend local bone rotations so
                // the elbow and hand follow their parent, even at full extension.
                if (release < 1f)
                    Solve(_left, t, hand);
                LeftMiss = Vector3.Distance(_left.Hand.position, t) * (1f - release);
                if (release > 0f)
                {
                    if (_left.Clavicle != null)
                        _left.Clavicle.localRotation = Quaternion.Slerp(_left.Clavicle.localRotation, _left.C0, release);
                    _left.Upper.localRotation = Quaternion.Slerp(_left.Upper.localRotation, _relaxedUpper, release);
                    _left.Lower.localRotation = Quaternion.Slerp(_left.Lower.localRotation, _relaxedLower, release);
                    _left.Hand.localRotation = Quaternion.Slerp(_left.Hand.localRotation, _left.H0, release);
                }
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
        private void Solve(Arm arm, Vector3 target, Quaternion handRot, Vector3? guide = null, float guideWeight = 0f)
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
            if (guide is { } elbowGoal)
                idealElbow = Vector3.Lerp(idealElbow, elbowGoal, guideWeight);
            var pole = Vector3.ProjectOnPlane(idealElbow - a, toTarget);
            if (pole.sqrMagnitude < 1e-6f)
                pole = transform.TransformDirection(arm.Pole);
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

using System.Collections.Generic;
using UnityEngine;

namespace FishingSim.Game
{
    /// <summary>
    /// The angler's arms as the user posed them in Blender (characters/angler_grip.glb, written by
    /// tools/assets/export_grip.py from the grip .blend: the Meshy fisherman's arms with finger bones, laid in the rod's
    /// own frame). The grip is read off the posed file once: each wrist's place and turn relative to the rod (the right
    /// hand on the handle, the left on the crank's knob). Then the arms hang from the body at the camera (the figure's
    /// eyes on the camera, looking ahead) and every frame each arm reaches its hand's place on the rod by two-bone IK
    /// from the shoulder, the hand taking its posed turn; so the hands stay on the rod wherever it is held (the user's
    /// framing: upright, a little right of the screen's middle, the tip on the line of sight; lifted for the cast) and
    /// the left hand goes round with the knob while reeling, keeping its turn (the knob spins in the fingers).
    /// Used instead of <see cref="AnglerArms"/> when the glb is there.
    /// </summary>
    [DefaultExecutionOrder(1000)]   // after Fishing's LateUpdate: the hands on this frame's knob, not the last one's
    public sealed class GripArms : MonoBehaviour
    {
        /// <summary>The new fisherman's arms (tools/assets/untex_grip.py + export_untex_grip.py: posed by measurement, rotations
        /// only) when they are there, else the hand-posed Meshy arms.</summary>
        public const string UntexId = "characters/angler_untex";
        public const string GripId = "characters/angler_grip";
        /// <summary>The user's posed spinning angler (Wedkarstwo/Retrieve, tools/assets/retrieve_export.py): his whole
        /// body with the hands on his own rod and reel; laid onto the player's rod by the reel seats, his rod hidden and
        /// his head folded away (the camera is at his eyes). Used first when it is there.</summary>
        public const string RetrieveId = "anglers/spinning_retrieve";
        public static string ModelId => System.IO.File.Exists(ModelLibrary.FileOf(RetrieveId)) ? RetrieveId
            : System.IO.File.Exists(ModelLibrary.FileOf(UntexId)) ? UntexId : GripId;

        /// <summary>The retrieve angler: his reel seat where he holds it in his pose, from his eyes (down, ahead),
        /// so both hands reach it as posed; read off the model by <see cref="RetrieveOnRod"/>.</summary>
        public static Vector3 RetrieveSeat = new(0f, -0.15f, 0.36f);

        /// <summary>The right wrist set this far further out from the handle's axis than the posed angler's (the
        /// player's handles are thicker than his rod's: the handle went through the thumb).</summary>
        public const float RightGripClearance = 0.012f;
        private const int ArmsLayer = 29;
        private const float CrankGripTilt = 10f;

        public Fishing Rod { get; set; } = null!;

        /// <summary>Where the reel seat (the right hand) sits in the camera's space before the shift right: low in the
        /// middle of the screen, within the arm's reach.</summary>
        public static Vector3 SeatOnScreen = new(0f, -0.197f, 0.45f);

        /// <summary>The new fisherman's arms: the seat lower and further out than first set (0.36 m ahead, 0.115 m down put
        /// the forearms a hand's breadth from the eyes: huge, low in detail, the bottom-right quarter of the screen
        /// filled), the hands at the bottom of the view with the rod rising up its middle.</summary>
        public static readonly Vector3 UntexSeat = new(0f, -0.15f, 0.415f);

        /// <summary>How far right of the screen's middle the rod stands, as a share of the screen's width (the user: 15 %).</summary>
        public const float ShiftRight = 0.15f;

        /// <summary>The angler's arms and hands are not shown (the user, 2026-11-29): only the rod with its reel,
        /// framed in the view as before (FrameOnly); the arms' model is not even loaded.</summary>
        /// <summary>Shown again (the user, 2026-11-30) now that the posed anglers from the Retrieve blends are in.</summary>
        public static bool ShowAngler = true;

        private sealed class Arm
        {
            public Transform Upper = null!, Lower = null!, Hand = null!;
            public Vector3 Offset;           // the wrist from its anchor on the rod, in the rod's frame
            public Quaternion Turn;          // the hand's turn in the rod's frame
            public Vector3 UpperRestPosition, LowerRestPosition, PalmAxis;
            public bool OnKnob;
            public Vector3 PoleLocal;        // the posed elbow's side, in the body's space (rigid arms)
            public Quaternion HandInLower;   // the posed hand's turn relative to the forearm (rigid arms)
            public Vector3 ForearmLocal;     // elbow to wrist in the forearm's own space (rigid arms)
            public Transform? Clavicle;      // swung forward when the hand must reach further (rigid arms)
            public Transform? Twist;         // half way down the forearm (retrieve_export.py): takes most of the wrist's turn
        }

        private Transform _model = null!, _frame = null!;
        private Light _fill = null!;
        private bool _rigid, _retrieve;
        private Arm? _right, _left;

        /// <summary>0 the left hand on the crank's knob .. 1 on the butt: with the bail open (the cast, the flight) the
        /// left hand has no business at the crank (the user); it takes the butt for the two-handed cast and comes back
        /// to the knob as the bail shuts.</summary>
        private float _leftFree;
        private readonly List<(Transform Bone, Quaternion AtRest)> _rest = new();

        public static GripArms? Create(Camera camera, Fishing rod)
        {
            if (rod.Frame == null)
                return null;
            bool retrieve = ModelId == RetrieveId;
            var model = retrieve ? RetrieveOnRod(rod) : ModelLibrary.Spawn(ModelId, rod.Frame);
            if (model == null)
                return null;
            // the holder keeps the old arms' name: the smoke test and the menu shots look the arms up by it
            var holder = new GameObject("AnglerArms");
            holder.transform.SetParent(camera.transform, false);
            var arms = holder.AddComponent<GripArms>();
            arms.Rod = rod;
            arms._model = model.transform;
            arms._frame = rod.Frame;
            // the measured arms are only turned (no bone moved or stretched), with the reach of their own proportions
            arms._rigid = ModelId == UntexId || retrieve;
            arms._retrieve = retrieve;
            if (arms._rigid)
                SeatOnScreen = retrieve ? RetrieveSeat : UntexSeat;
            var fill = new GameObject("Forearm fill").AddComponent<Light>();
            fill.transform.SetParent(holder.transform, false);
            fill.transform.localEulerAngles = new Vector3(-24f, 155f, 0f);
            fill.type = LightType.Directional;
            fill.color = new Color(0.83f, 0.89f, 1f);
            fill.cullingMask = 1 << ArmsLayer;
            fill.shadows = LightShadows.None;
            arms._fill = fill;
            foreach (var r in model.GetComponentsInChildren<Renderer>())
            {
                r.gameObject.layer = ArmsLayer;
                r.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
                if (r is SkinnedMeshRenderer s)
                {
                    s.updateWhenOffscreen = true;
                    if (arms._rigid && !retrieve && s.sharedMesh != null && s.sharedMesh.isReadable)
                        s.sharedMesh = SmoothNormals(s.sharedMesh);
                }
                if (arms._rigid && !retrieve)
                    r.sharedMaterials = ArmMaterials(r.sharedMaterials);
            }
            // the grip as posed (the model still lies on the rod as in the file), then the arms onto the body
            arms._right = arms.Bind("r");
            arms._left = arms.Bind("l");
            if (retrieve && arms._right != null)
            {
                var o = arms._right.Offset;
                var radial = new Vector3(o.x, 0f, o.z);   // the frame's Y is the blank's axis
                if (radial.sqrMagnitude > 1e-8f)
                    arms._right.Offset = o + radial.normalized * RightGripClearance;
            }
            arms.ToBody();
            if (arms._rigid)
                foreach (var a in new[] { arms._right, arms._left })
                    if (a != null)
                    {
                        var mid = (a.Upper.position + a.Hand.position) * 0.5f;
                        a.PoleLocal = holder.transform.InverseTransformDirection(a.Lower.position - mid);
                        a.HandInLower = Quaternion.Inverse(a.Lower.rotation) * a.Hand.rotation;
                        a.ForearmLocal = a.Lower.InverseTransformDirection(a.Hand.position - a.Lower.position).normalized;
                        a.Clavicle = a.Upper.parent;
                        if (a.Clavicle != null)
                            arms._rest.Add((a.Clavicle, a.Clavicle.localRotation));
                    }
            FrameRod(camera, rod);
            return arms;
        }

        /// <summary>
        /// The retrieve angler laid onto the player's rod: his rod's axis along the frame's +Y, his reel on its -Z side,
        /// his reel seat on the player's (ReelMount's socket); markers for the eyes (from his head, facing his rod's tip)
        /// and the knob (KnobRef) as <see cref="Bind"/> and <see cref="ToBody"/> read them; then his own rod and reel are
        /// hidden and his head folded into the neck (the camera looks out from it).
        /// </summary>
        private static GameObject? RetrieveOnRod(Fishing rod)
        {
            var model = ModelLibrary.Spawn(RetrieveId);
            if (model == null)
                return null;
            var root = model.transform;
            var head = ModelLibrary.Find(root, "Head");
            var tip = ModelLibrary.Find(root, "Wedka/Szczytowka");
            var butt = ModelLibrary.Find(root, "Wedka/Kapsel-dolnika");
            var seat = ModelLibrary.Find(root, "Wedka/Mocowanie-kolowrotka");
            var body = ModelLibrary.Find(root, "Kolowrotek/Korpus");
            var knob = ModelLibrary.Find(root, "Kolowrotek/Galka-korby");
            var equip = tip != null ? tip.parent?.parent : null;
            if (head == null || tip == null || butt == null || seat == null || body == null || knob == null || equip == null)
            {
                Object.Destroy(model);
                return null;
            }
            static Vector3 C(Transform t) => t.TryGetComponent<Renderer>(out var r) ? r.bounds.center : t.position;
            // the eyes: in front of the head joint, facing the rod's tip across the ground
            var facing = Vector3.ProjectOnPlane(tip.position - head.position, Vector3.up).normalized;
            var eyes = head.position + Vector3.up * 0.085f + facing * 0.1f;
            // the body stands upright under the eyes (tipping it back about the eyes brought the hands into view but
            // swung the shoulders up and forward: the arms ran flat across the screen, the elbows out to the side);
            // the rod is held in front at the bottom of the view (RetrieveSeat) and the arms reach it from the
            // shoulders with the elbows down (RigidReach)
            Marker(root, "Eyes", eyes);
            Marker(root, "EyesAhead", eyes + facing);
            Marker(root, "EyesUp", eyes + Vector3.up);
            Marker(root, "KnobRef", C(knob));
            // his rod onto the player's: axis, reel side, seat
            var buttAt = C(butt);
            var axis = (tip.position - buttAt).normalized;
            var seatAt = buttAt + axis * Vector3.Dot(C(seat) - buttAt, axis);
            var reelSide = Vector3.ProjectOnPlane(C(body) - seatAt, axis).normalized;
            var frame = rod.Frame!;
            root.SetParent(frame, true);
            var a = frame.InverseTransformDirection(axis);
            var sd = frame.InverseTransformDirection(reelSide);
            var turn = Quaternion.LookRotation(Vector3.up, Vector3.back) * Quaternion.Inverse(Quaternion.LookRotation(a, sd));
            root.localRotation = turn * root.localRotation;
            root.localPosition = turn * root.localPosition;
            // his seat (on the blank's axis) onto the player's socket's height on the axis
            var socket = rod.SmokeReelSeat.localPosition;
            root.localPosition += new Vector3(0f, socket.y, 0f) - frame.InverseTransformPoint(SeatPoint(butt, tip, seat));
            // his own rod and reel hidden (the player's are drawn), his head folded away
            equip.gameObject.SetActive(false);
            head.localScale = Vector3.one * 0.001f;
            Debug.Log($"GRIPARMS retrieve angler on the rod: seat {frame.InverseTransformPoint(SeatPoint(butt, tip, seat))} socket {socket}, posed seat from the eyes {RetrieveSeat}");
            return model;
        }

        private static Vector3 SeatPoint(Transform butt, Transform tip, Transform seat)
        {
            static Vector3 C(Transform t) => t.TryGetComponent<Renderer>(out var r) ? r.bounds.center : t.position;
            var b = C(butt);
            var axis = (tip.position - b).normalized;
            return b + axis * Vector3.Dot(C(seat) - b, axis);
        }

        private static void Marker(Transform root, string name, Vector3 at)
        {
            var m = new GameObject(name).transform;
            m.SetParent(root, false);
            m.position = at;
        }

        /// <summary>
        /// The scan's arms came out faceted (flat normals: every polygon its own shade, the sleeves broken into big flat
        /// plates up close): a copy whose normals are averaged over every vertex at the same place (seams included).
        /// </summary>
        private static Mesh SmoothNormals(Mesh source)
        {
            var mesh = Instantiate(source);
            mesh.name = source.name + " (smooth)";
            var v = mesh.vertices;
            var n0 = mesh.normals;
            var tris = mesh.triangles;
            var sum = new Vector3[v.Length];
            var group = new int[v.Length];
            // same place AND roughly the same facing: the sleeve's outer cloth and its lining share places with opposite
            // normals, and averaged together they cancelled to black streaks along the folds
            var first = new Dictionary<(Vector3Int, Vector3Int), int>(v.Length);
            for (int i = 0; i < v.Length; i++)
            {
                var place = new Vector3Int(Mathf.RoundToInt(v[i].x * 1e5f), Mathf.RoundToInt(v[i].y * 1e5f), Mathf.RoundToInt(v[i].z * 1e5f));
                var nn = n0.Length == v.Length ? n0[i] : Vector3.up;
                var facing = new Vector3Int(Mathf.RoundToInt(nn.x * 1.4f), Mathf.RoundToInt(nn.y * 1.4f), Mathf.RoundToInt(nn.z * 1.4f));
                if (!first.TryGetValue((place, facing), out int g))
                    first[(place, facing)] = g = i;
                group[i] = g;
            }
            for (int t = 0; t < tris.Length; t += 3)
            {
                int a = tris[t], b = tris[t + 1], c = tris[t + 2];
                var n = Vector3.Cross(v[b] - v[a], v[c] - v[a]);     // area-weighted
                sum[group[a]] += n;
                sum[group[b]] += n;
                sum[group[c]] += n;
            }
            var normals = new Vector3[v.Length];
            for (int i = 0; i < v.Length; i++)
            {
                var n = sum[group[i]];
                // a vertex whose smoothed normal turned against its own keeps its own
                var own = n0.Length == v.Length ? n0[i] : Vector3.up;
                normals[i] = n.sqrMagnitude > 1e-20f && Vector3.Dot(n, own) > 0f ? n.normalized : own;
            }
            mesh.normals = normals;
            mesh.RecalculateTangents();     // the sleeve's linen normal map needs them (glTF had none: black streaks)
            return mesh;
        }

        /// <summary>
        /// The scan has no pictures (two flat colours read as clay up close): the sleeves get the photographed rough linen
        /// (CC0, Poly Haven) with its relief, tinted to the dark olive shirt; the hands a warm skin with a soft sheen and
        /// rim. Materials are matched by their names in the file (skora, rekaw).
        /// </summary>
        private static Material[] ArmMaterials(Material[] current)
        {
            var result = new Material[current.Length];
            var shader = Materials.Find("FS/LitTex");
            for (int i = 0; i < current.Length; i++)
            {
                string name = current[i] != null ? current[i].name.ToLowerInvariant() : "";
                if (shader == null)
                {
                    result[i] = current[i];
                    continue;
                }
                var m = new Material(shader);
                if (name.Contains("rekaw"))
                {
                    m.name = "Sleeve linen";
                    var diff = Photos.Picture("rough_linen", "diff", false);
                    if (diff != null) m.SetTexture("_MainTex", diff);
                    // (no normal map: across the scan's UV seams its tangents broke into black streaks along the folds)
                    m.mainTextureScale = new Vector2(4f, 4f);
                    m.SetColor("_Color", new Color(0.42f, 0.47f, 0.34f));
                    m.SetFloat("_Glossiness", 0.12f);
                    m.SetFloat("_Rim", 0.12f);
                }
                else
                {
                    m.name = "Hand skin";
                    m.SetColor("_Color", new Color(0.5f, 0.34f, 0.26f));
                    m.SetFloat("_Glossiness", 0.42f);
                    m.SetFloat("_Spec", 0.42f);
                    m.SetFloat("_Rim", 0.1f);
                    m.SetFloat("_RimTint", 0.8f);
                }
                result[i] = m;
            }
            return result;
        }

        /// <summary>Only the rod's framing (the angler hidden: GameRoot does not even load the arms' model).</summary>
        public static void FrameOnly(Camera camera, Fishing rod)
        {
            if (rod.Frame != null)
                FrameRod(camera, rod);
        }

        private static Transform? Bone(Transform model, string side, string mine, string humanoid, string mixamo) =>
            ModelLibrary.Find(model, $"{mine}_{(side == "r" ? "P" : "L")}") ?? ModelLibrary.Find(model, (side == "r" ? "Right" : "Left") + humanoid)
            ?? ModelLibrary.Find(model, (side == "r" ? "Right" : "Left") + mixamo);

        /// <summary>One arm's grip, read while the model lies on the rod as posed.</summary>
        private Arm? Bind(string side)
        {
            var upper = Bone(_model, side, "ramie", "UpperArm", "Arm");
            var lower = Bone(_model, side, "przedramie", "LowerArm", "ForeArm");
            var hand = Bone(_model, side, "dlon", "Hand", "Hand");
            if (upper == null || lower == null || hand == null)
                return null;
            foreach (var b in new[] { upper, lower, hand })
                _rest.Add((b, b.localRotation));
            var arm = new Arm { Upper = upper, Lower = lower, Hand = hand, OnKnob = side == "l" };
            arm.Twist = ModelLibrary.Find(_model, (side == "r" ? "Right" : "Left") + "ForeArmTwist");
            if (arm.Twist != null)
                _rest.Add((arm.Twist, arm.Twist.localRotation));
            arm.UpperRestPosition = upper.localPosition;
            arm.LowerRestPosition = lower.localPosition;
            arm.Turn = Quaternion.Inverse(_frame.rotation) * hand.rotation;
            var knuckle = ModelLibrary.Find(_model, $"middle_01_{side}") ?? ModelLibrary.Find(_model, (side == "r" ? "Right" : "Left") + "HandMiddle1");
            var palm = knuckle != null ? knuckle.position - hand.position : hand.position - lower.position;
            arm.PalmAxis = hand.InverseTransformDirection(palm.normalized);
            if (arm.OnKnob)
            {
                // the knob keeps its place in the fist: the wrist's offset from where the knob was when posed (KnobRef)
                var knobRef = ModelLibrary.Find(_model, "KnobRef");
                var crankRef = ModelLibrary.Find(_model, "CrankRef");
                var knobThen = knobRef != null ? knobRef.position : crankRef != null ? crankRef.TransformPoint(Rod.GripLeft.localPosition) : hand.position;
                arm.Offset = Quaternion.Inverse(_frame.rotation) * (hand.position - knobThen);
            }
            else
                arm.Offset = _frame.InverseTransformPoint(hand.position);
            return arm;
        }

        /// <summary>The arms onto the body: the model under the camera with the figure's eyes on it, looking ahead.</summary>
        private void ToBody()
        {
            var eyes = ModelLibrary.Find(_model, "Eyes");
            var ahead = ModelLibrary.Find(_model, "EyesAhead");
            var up = ModelLibrary.Find(_model, "EyesUp");
            if (eyes == null || ahead == null || up == null)
                return;
            var e = _model.InverseTransformPoint(eyes.position);
            var f = _model.InverseTransformPoint(ahead.position) - e;
            var u = _model.InverseTransformPoint(up.position) - e;
            var turn = Quaternion.Inverse(Quaternion.LookRotation(f.normalized, u.normalized));
            _model.SetParent(transform, false);
            _model.localRotation = turn;
            _model.localPosition = -(turn * Vector3.Scale(e, _model.localScale));
        }

        /// <summary>
        /// The rod where the user wants it: upright on the screen, ShiftRight of the width right of the middle, the reel
        /// seat low (SeatOnScreen) and a fixed aim for the standard rod. Different lengths move the tip in the view.
        /// </summary>
        private static void FrameRod(Camera camera, Fishing rod)
        {
            var frame = rod.Frame!;
            float k = 2f * ShiftRight * Mathf.Tan(camera.fieldOfView * 0.5f * Mathf.Deg2Rad) * camera.aspect;
            var seat = new Vector3(k * SeatOnScreen.z, SeatOnScreen.y, SeatOnScreen.z);
            float reach = Fishing.DefaultRodLength + Fishing.ButtY - 0.1f;
            float zt = seat.z + Mathf.Sqrt(Mathf.Max(reach * reach - seat.x * seat.x - seat.y * seat.y, 0.01f));
            var along = (new Vector3(0f, 0f, zt) - seat).normalized;
            var down = Vector3.ProjectOnPlane(Vector3.down, along).normalized;
            // the rod's frame: +Y along the blank, the reel on its -Z side
            var frameTurn = Quaternion.LookRotation(-down, along);
            var rootTurn = frameTurn * Quaternion.Inverse(frame.localRotation);
            var pos = seat - rootTurn * (frame.localRotation * new Vector3(0f, 0.1f, 0f));
            rod.SetFraming(pos, rootTurn);
            Debug.Log($"GRIPARMS the reel seat at {seat}, the standard tip {zt:0.00} m ahead on the line of sight");
        }

        private void LateUpdate()
        {
            if (Rod == null || _model == null)
                return;
            bool show = Rod.RodVisible && ShowAngler;
            _model.gameObject.SetActive(show);
            _fill.enabled = show;
            if (!show)
                return;
            _fill.intensity = Mathf.Lerp(0.02f, 0.55f, Rod.Day.Light);
            foreach (var (bone, rest) in _rest)
                bone.localRotation = rest;
            if (_rigid)
            {
                // each hand exactly as posed on the rod and the knob; the arms turned to reach them, nothing moved
                if (_right != null)
                    RigidReach(_right, _frame.TransformPoint(_right.Offset), _frame.rotation * _right.Turn);
                if (_left != null && Rod.GripLeft != null)
                {
                    float want = Rod.BailOpen ? 1f : 0f;
                    _leftFree = Mathf.MoveTowards(_leftFree, want, Time.deltaTime * 4f);
                    var knobAt = Rod.GripLeft.position + _frame.rotation * _left.Offset;
                    var knobTurn = _frame.rotation * _left.Turn;
                    if (_leftFree > 0f && _right != null)
                    {
                        // the butt: the wrist a hand's width above the butt cap, on the handle's far side from the right
                        // hand's, the hand's turn the right one's rolled half round the handle
                        float t = Mathf.SmoothStep(0f, 1f, _leftFree);
                        var o = _right.Offset;
                        var buttAt = _frame.TransformPoint(new Vector3(-o.x, Fishing.ButtY + 0.07f, o.z));
                        var buttTurn = _frame.rotation * Quaternion.AngleAxis(180f, Vector3.up) * _right.Turn;
                        knobAt = Vector3.Lerp(knobAt, buttAt, t);
                        knobTurn = Quaternion.Slerp(knobTurn, buttTurn, t);
                    }
                    RigidReach(_left, knobAt, knobTurn);
                }
                return;
            }
            if (_right != null)
            {
                var roll = HandleGripRoll(_right);
                Reach(_right, HandleWrist(_right, roll), roll * _frame.rotation);
            }
            if (_left != null && Rod.GripLeft != null)
                Reach(_left, CrankWrist(_left), CrankGripRotation);
        }

        /// <summary>Two-bone IK by rotations only (the elbow on the posed side), the forearm rolled so the wrist keeps the
        /// posed twist (the skin's twist bone carries it along the forearm), the hand at its posed turn.</summary>
        private void RigidReach(Arm arm, Vector3 wrist, Quaternion handRot)
        {
            // out of reach (the knob's far side): the shoulder comes forward, the clavicle turning towards the wrist
            if (arm.Clavicle != null)
            {
                float l1r = Vector3.Distance(arm.Upper.position, arm.Lower.position), l2r = Vector3.Distance(arm.Lower.position, arm.Hand.position);
                float need = Vector3.Distance(arm.Upper.position, wrist) - (l1r + l2r) * 0.985f;
                var root = arm.Clavicle.position;
                var reachOut = arm.Upper.position - root;
                var turnAxis = Vector3.Cross(reachOut, wrist - arm.Upper.position);
                if (need > 0f && reachOut.magnitude > 0.01f && turnAxis.sqrMagnitude > 1e-8f)
                    arm.Clavicle.rotation = Quaternion.AngleAxis(Mathf.Min(need / reachOut.magnitude, 0.45f) * Mathf.Rad2Deg, turnAxis.normalized) * arm.Clavicle.rotation;
            }
            var shoulder = arm.Upper.position;
            float l1 = Vector3.Distance(shoulder, arm.Lower.position), l2 = Vector3.Distance(arm.Lower.position, arm.Hand.position);
            var to = wrist - shoulder;
            float d = Mathf.Clamp(to.magnitude, 0.02f, l1 + l2 - 0.001f);
            var dir = to.normalized;
            float cos = Mathf.Clamp((l1 * l1 + d * d - l2 * l2) / (2f * l1 * d), -1f, 1f);
            // the elbow as a person holds a rod: hanging down and a little out from the body (the anatomical pole),
            // nudged towards where the hand's turn puts the forearm so the wrist bends little
            var outward = arm.OnKnob ? -transform.right : transform.right;
            var anatomical = Vector3.ProjectOnPlane(-transform.up * 0.85f + outward * 0.45f - transform.forward * 0.05f, dir);
            var idealElbow = wrist - (handRot * Quaternion.Inverse(arm.HandInLower) * arm.ForearmLocal) * l2;
            var wristWay = Vector3.ProjectOnPlane(idealElbow - shoulder, dir);
            var bend = (anatomical.sqrMagnitude > 1e-8f ? anatomical.normalized * 0.7f : Vector3.zero)
                       + (wristWay.sqrMagnitude > 1e-8f ? wristWay.normalized * 0.3f : Vector3.zero);
            if (bend.sqrMagnitude < 1e-6f)
                bend = Vector3.ProjectOnPlane(transform.TransformDirection(arm.PoleLocal), dir);
            if (bend.sqrMagnitude < 1e-8f)
                bend = Vector3.ProjectOnPlane(-transform.up, dir);
            bend.Normalize();
            var elbow = shoulder + (dir * cos + bend * Mathf.Sqrt(1f - cos * cos)) * l1;
            arm.Upper.rotation = Quaternion.FromToRotation(arm.Lower.position - shoulder, elbow - shoulder) * arm.Upper.rotation;
            var reach = shoulder + dir * d;
            arm.Lower.rotation = Quaternion.FromToRotation(arm.Hand.position - arm.Lower.position, reach - arm.Lower.position) * arm.Lower.rotation;
            // roll the forearm about its own axis towards the posed wrist twist
            var axis = (arm.Hand.position - arm.Lower.position).normalized;
            var wantLower = handRot * Quaternion.Inverse(arm.HandInLower);
            var delta = wantLower * Quaternion.Inverse(arm.Lower.rotation);
            float along = Vector3.Dot(new Vector3(delta.x, delta.y, delta.z), axis);
            float roll = Mathf.DeltaAngle(0f, 2f * Mathf.Atan2(along, delta.w) * Mathf.Rad2Deg);
            if (arm.Twist != null)
            {
                // shared like a real forearm (the radius turns round the ulna along its length): the elbow a third,
                // the twist bone the rest, so the sleeve keeps its round section instead of flattening at one joint
                arm.Lower.rotation = Quaternion.AngleAxis(roll * 0.35f, axis) * arm.Lower.rotation;
                arm.Twist.rotation = Quaternion.AngleAxis(roll * 0.65f, axis) * arm.Twist.rotation;
            }
            else
                arm.Lower.rotation = Quaternion.AngleAxis(roll, axis) * arm.Lower.rotation;
            arm.Hand.rotation = handRot;
        }

        private Quaternion CrankGripRotation => Quaternion.AngleAxis(CrankGripTilt, transform.forward) * _frame.rotation;

        private Vector3 CrankWrist(Arm arm) => Rod.GripLeft.position + CrankGripRotation * arm.Offset;

        private Quaternion HandleGripRoll(Arm arm)
        {
            var axis = _frame.up;
            var authored = _frame.rotation * arm.Turn * arm.PalmAxis;
            var wanted = transform.up * .85f - transform.right * .35f;
            float angle = Vector3.SignedAngle(Vector3.ProjectOnPlane(authored, axis), Vector3.ProjectOnPlane(wanted, axis), axis);
            return Quaternion.AngleAxis(angle, axis);
        }

        private Vector3 HandleWrist(Arm arm, Quaternion roll) =>
            _frame.position + roll * (_frame.TransformPoint(arm.Offset) - _frame.position);

        private void Reach(Arm arm, Vector3 wrist, Quaternion gripRotation)
        {
            var desired = gripRotation * arm.Turn;
            SeatArm(arm, wrist, desired * arm.PalmAxis);
            var axis = (arm.Hand.position - arm.Lower.position).normalized;
            var difference = desired * Quaternion.Inverse(arm.Hand.rotation);
            float along = Vector3.Dot(new Vector3(difference.x, difference.y, difference.z), axis);
            float roll = Mathf.DeltaAngle(0f, 2f * Mathf.Atan2(along, difference.w) * Mathf.Rad2Deg);
            arm.Lower.rotation = Quaternion.AngleAxis(Mathf.Clamp(roll * .5f, -55f, 55f), axis) * arm.Lower.rotation;
            arm.Hand.rotation = desired;
        }

        private void SeatArm(Arm arm, Vector3 wrist, Vector3 palmDirection)
        {
            // Fit the visible wrist first. The upper sleeve can change length behind the camera.
            arm.Upper.localPosition = arm.UpperRestPosition;
            arm.Lower.localPosition = arm.LowerRestPosition;
            arm.Upper.position -= transform.forward * .065f;
            float length = Vector3.Distance(arm.Lower.position, arm.Hand.position);
            var forearm = (palmDirection + transform.forward * .045f).normalized;
            var elbow = wrist - forearm * length;
            arm.Upper.rotation = Quaternion.FromToRotation(arm.Lower.position - arm.Upper.position, elbow - arm.Upper.position) * arm.Upper.rotation;
            arm.Lower.position = elbow;
            arm.Lower.rotation = Quaternion.FromToRotation(arm.Hand.position - elbow, wrist - elbow) * arm.Lower.rotation;
        }

        public string Report()
        {
            string Off(Arm? arm, Vector3 want) => arm == null ? "-" : $"{Vector3.Distance(arm.Hand.position, want) * 1000f:F1} mm";
            string Angle(Arm? arm) => arm == null ? "-" : $"{Vector3.Angle(arm.Hand.position - arm.Lower.position, arm.Hand.rotation * arm.PalmAxis):F1} deg";
            if (_right == null && _left == null)
                return "posed arms (no bones)";
            if (_rigid)
                return $"measured arms (rotations only); right wrist {Off(_right, _right != null ? _frame.TransformPoint(_right.Offset) : default)} off its place on the handle, "
                    + $"left {Off(_left, _left != null ? Rod.GripLeft.position + _frame.rotation * _left.Offset : default)} off its place at the knob";
            return $"posed arms; right wrist {Off(_right, _right != null ? HandleWrist(_right, HandleGripRoll(_right)) : default)} off the handle, "
                + $"left {Off(_left, _left != null ? CrankWrist(_left) : default)} off the knob"
                + $"; palm angles right {Angle(_right)}, left {Angle(_left)}";
        }
    }
}

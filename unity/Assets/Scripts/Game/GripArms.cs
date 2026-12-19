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
        public static Vector3 RetrieveSeat = new(0f, -0.17f, 0.31f);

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
            public Quaternion HandInBody;    // the posed hand's turn in the body's frame (the left one hangs so at the hip)
            public float Theta = float.NaN;  // the chosen elbow angle round the shoulder-wrist line (kept steady frame to frame)
            // the last solve, for the anatomy report: elbow bend, wrist bend (deg) and the arm's clearance from the rod (m)
            public float ElbowBend, WristBend, Clearance;
        }

        private Transform _model = null!, _frame = null!;
        private Light _fill = null!;
        private bool _rigid, _retrieve;
        private Arm? _right, _left;

        /// <summary>0 the left hand on the crank's knob .. 1 on the butt: with the bail open (the cast, the flight) the
        /// left hand has no business at the crank (the user); it takes the butt for the two-handed cast and comes back
        /// to the knob as the bail shuts.</summary>
        private float _leftFree;

        /// <summary>Where the free left wrist hangs, in the camera's frame: by the hip, the arm down at the side.</summary>
        /// <summary>The wrist bend (deg) a hand held by its fingertips keeps; beyond it the hand turns about its grip.</summary>
        private const float WristEase = 12f;

        private static readonly Vector3 LeftHip = new(-0.24f, -0.74f, 0.08f);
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
            fill.cullingMask = 1 << ArmsLayer;   // Built-in; HDRP: the rendering layer below
            HdLook.LightOnly(fill, HdLook.ArmsBit, 0f);
            fill.shadows = LightShadows.None;
            arms._fill = fill;
            foreach (var r in model.GetComponentsInChildren<Renderer>())
            {
                r.gameObject.layer = ArmsLayer;
                r.renderingLayerMask = 1u | (1u << HdLook.ArmsBit);   // the sun's and the fill's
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
            // the user's pose 1:1: where his rod lies in his body's frame (the model still lies on the player's rod)
            var frameInModel = (model.transform.InverseTransformPoint(rod.Frame.position), Quaternion.Inverse(model.transform.rotation) * rod.Frame.rotation);
            arms.ToBody();
            if (arms._rigid)
                foreach (var a in new[] { arms._right, arms._left })
                    if (a != null)
                    {
                        var mid = (a.Upper.position + a.Hand.position) * 0.5f;
                        a.PoleLocal = holder.transform.InverseTransformDirection(a.Lower.position - mid);
                        a.HandInLower = Quaternion.Inverse(a.Lower.rotation) * a.Hand.rotation;
                        a.HandInBody = Quaternion.Inverse(holder.transform.rotation) * a.Hand.rotation;
                        a.ForearmLocal = a.Lower.InverseTransformDirection(a.Hand.position - a.Lower.position).normalized;
                        a.Clavicle = a.Upper.parent;
                        if (a.Clavicle != null)
                            arms._rest.Add((a.Clavicle, a.Clavicle.localRotation));
                    }
            if (retrieve)
                FramePosed(camera, rod, model.transform.TransformPoint(frameInModel.Item1), model.transform.rotation * frameInModel.Item2);
            else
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
                var m = HdLook.Ready(new Material(shader));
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
            if (_retrieve)
                _model.localPosition += ViewLift;
        }

        /// <summary>The posed angler with his rod moved up and forward in the view as one piece (the pose untouched; the
        /// head is hidden, so the eyes sitting lower than the camera shows nowhere): his reel is 47 cm under his eyes, out of
        /// a 70 deg view looking ahead, and the user wants it on the screen.</summary>
        private static readonly Vector3 ViewLift = new(0f, 0.28f, 0.1f);

        /// <summary>
        /// The rod where the user wants it: upright on the screen, ShiftRight of the width right of the middle, the reel
        /// seat low (SeatOnScreen) and a fixed aim for the standard rod. Different lengths move the tip in the view.
        /// </summary>
        /// <summary>The retrieve angler's own seat and rod direction (camera space), from his arm (Create).</summary>
        private static Vector3? AnatomicalSeat, AnatomicalAlong;

        /// <summary>
        /// The user's posed angler 1:1 (the user: the Meshy scan posed in Blender is exact, use it): the player's rod is
        /// put where his rod lies in his pose, seen from his eyes, so both hands are on it exactly as he posed them; the
        /// arms only follow the rod and the crank from there, with his own elbows as their rest.
        /// </summary>
        private static void FramePosed(Camera camera, Fishing rod, Vector3 framePosition, Quaternion frameRotation)
        {
            var frame = rod.Frame!;
            var root = frame;
            while (root.parent != null && root.parent != camera.transform)
                root = root.parent;
            var relRot = Quaternion.Inverse(root.rotation) * frame.rotation;
            var relPos = root.InverseTransformPoint(frame.position);
            var rootRot = frameRotation * Quaternion.Inverse(relRot);
            var rootPos = framePosition - rootRot * relPos;
            var localRot = Quaternion.Inverse(camera.transform.rotation) * rootRot;
            var localPos = camera.transform.InverseTransformPoint(rootPos);
            rod.SetFraming(localPos, localRot);
            var seat = camera.transform.InverseTransformPoint(frame.TransformPoint(new Vector3(0f, 0.1f, 0f)));
            var along = camera.transform.InverseTransformDirection(frame.up);
            Debug.Log($"GRIPARMS posed 1:1: the reel seat at {seat}, the rod rising {Mathf.Asin(Mathf.Clamp(along.y, -1f, 1f)) * Mathf.Rad2Deg:0} deg");
        }

        private static void FrameRod(Camera camera, Fishing rod)
        {
            var frame = rod.Frame!;
            // Widen the view without moving the grip beyond the left arm's reach.
            float k = Mathf.Min(.32f, 2f * ShiftRight * Mathf.Tan(camera.fieldOfView * 0.5f * Mathf.Deg2Rad) * camera.aspect);
            var seat = new Vector3(k * SeatOnScreen.z, SeatOnScreen.y, SeatOnScreen.z);
            float reach = Fishing.DefaultRodLength + Fishing.ButtY - 0.1f;
            float zt = seat.z + Mathf.Sqrt(Mathf.Max(reach * reach - seat.x * seat.x - seat.y * seat.y, 0.01f));
            var along = (new Vector3(0f, 0f, zt) - seat).normalized;
            if (AnatomicalSeat is { } aSeat && AnatomicalAlong is { } aAlong)
            {
                seat = aSeat;
                along = aAlong;
                zt = seat.z + along.z * reach;
            }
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
            _fill.intensity = Mathf.Lerp(0.02f, 0.55f, Rod.Day.Light) * HdLook.LuxPerUnit;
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
                    // down fast as the bail opens, up from the hip to the knob as it shuts (the user: it must rise from
                    // the hips, not come in from the wrong side of the screen)
                    _leftFree = Mathf.MoveTowards(_leftFree, want, Time.deltaTime * (want > _leftFree ? 4f : 2.5f));
                    var knobAt = Rod.GripLeft.position + _frame.rotation * _left.Offset;
                    var knobTurn = _frame.rotation * _left.Turn;
                    if (_leftFree > 0f)
                    {
                        // hanging relaxed by the left hip, out of view below the screen
                        float t = Mathf.SmoothStep(0f, 1f, _leftFree);
                        var hipAt = transform.TransformPoint(LeftHip);
                        knobAt = Vector3.Lerp(knobAt, hipAt, t);
                        knobTurn = Quaternion.Slerp(knobTurn, transform.rotation * _left.HandInBody, t);
                    }
                    RigidReach(_left, knobAt, knobTurn);   // the hand as the user posed it on the knob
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
        private void RigidReach(Arm arm, Vector3 wrist, Quaternion handRot, Vector3? pivot = null)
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
            Vector3 dir = default, elbow = default;
            float d = 0f;
            for (int pass = 0; pass < 3; pass++)
            {
                var to = wrist - shoulder;
                d = Mathf.Clamp(to.magnitude, 0.02f, l1 + l2 - 0.001f);
                dir = to.normalized;
                float cos = Mathf.Clamp((l1 * l1 + d * d - l2 * l2) / (2f * l1 * d), -1f, 1f);
                var bend = ChooseElbow(arm, shoulder, wrist, dir, cos, l1, handRot);
                elbow = shoulder + (dir * cos + bend * Mathf.Sqrt(1f - cos * cos)) * l1;
                if (pivot == null || pass == 2)
                    break;
                // a hand held by its fingertips (the crank's knob) may turn about them: the wrist is let straighten
                // towards the forearm down to WristEase, so the sleeve's cuff is not folded by a bent wrist (the user)
                var foreDir = (wrist - elbow).normalized;
                var fw = (handRot * Quaternion.Inverse(arm.HandInLower) * arm.ForearmLocal).normalized;
                float a = Vector3.Angle(fw, foreDir);
                if (a <= WristEase)
                    break;
                var q = Quaternion.Slerp(Quaternion.identity, Quaternion.FromToRotation(fw, foreDir), (a - WristEase) / a);
                handRot = q * handRot;
                wrist = pivot.Value + q * (wrist - pivot.Value);
            }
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

        /// <summary>
        /// The elbow's place round the shoulder-wrist line, chosen like a person would hold it: of 36 places, the one
        /// with the least (a) departure from the anatomical rest (the elbow low by the hip: the left one also back, so
        /// the reeling hand comes up from the hip; the right one a little out), (b) wrist bend beyond the joint's easy
        /// range (35 deg), (c) arm through the rod's handle or the reel (the upper arm and the forearm as capsules, the
        /// hand's last 8 cm left out: it holds them) and (d) jump from the last frame's place.
        /// </summary>
        private Vector3 ChooseElbow(Arm arm, Vector3 shoulder, Vector3 wrist, Vector3 dir, float cos, float l1, Quaternion handRot)
        {
            var up = transform.up;
            var u = Vector3.ProjectOnPlane(-up, dir);
            if (u.sqrMagnitude < 1e-6f) u = Vector3.ProjectOnPlane(transform.forward, dir);
            u.Normalize();
            var v = Vector3.Cross(dir, u);
            var outward = arm.OnKnob ? -transform.right : transform.right;
            var rest = _retrieve ? transform.TransformDirection(arm.PoleLocal)      // the user's own posed elbow
                : arm.OnKnob
                ? -up * 0.5f + outward * 0.85f - transform.forward * 0.1f     // the reeling arm: elbow well out from the body (the user: a freer, more natural bend)
                : -up * 0.8f + outward * 0.45f - transform.forward * 0.2f;    // the rod arm: elbow down, a little out
            var restDir = Vector3.ProjectOnPlane(rest, dir).normalized;
            float sin = Mathf.Sqrt(Mathf.Max(0f, 1f - cos * cos));
            var forearmWant = (handRot * Quaternion.Inverse(arm.HandInLower) * arm.ForearmLocal).normalized;
            // what the arm must keep out of: the handle from the butt to the blank, and the reel's body under the seat
            var hA = _frame.TransformPoint(new Vector3(0f, Rod.ButtLocal, 0f));
            var hB = _frame.TransformPoint(new Vector3(0f, Fishing.BlankStart, 0f));
            var reel = _frame.TransformPoint(new Vector3(0f, 0.1f, -0.07f));
            float best = float.MaxValue, bestTheta = 0f;
            int bestK = 0;
            for (int k = 0; k < 36; k++)
            {
                float th = k * (Mathf.PI * 2f / 36f);
                var b = u * Mathf.Cos(th) + v * Mathf.Sin(th);
                var elbow = shoulder + (dir * cos + b * sin) * l1;
                var fore = wrist - elbow;
                float foreLen = fore.magnitude;
                var foreDir = fore / Mathf.Max(foreLen, 1e-4f);
                var foreEnd = elbow + foreDir * Mathf.Max(0f, foreLen - 0.08f);
                float clear = Mathf.Min(
                    Mathf.Min(SegmentDistance(elbow, foreEnd, hA, hB) - 0.045f - 0.02f, SegmentDistance(shoulder, elbow, hA, hB) - 0.055f - 0.02f),
                    Mathf.Min(SegmentDistance(elbow, foreEnd, reel, reel) - 0.045f - 0.045f, SegmentDistance(shoulder, elbow, reel, reel) - 0.055f - 0.045f));
                float wristBend = Vector3.Angle(foreDir, forearmWant);
                float jump = float.IsNaN(arm.Theta) ? 0f : Mathf.Abs(Mathf.DeltaAngle(th * Mathf.Rad2Deg, arm.Theta * Mathf.Rad2Deg)) / 180f;
                float cost = (1f - Vector3.Dot(b, restDir))
                             + 4f * Mathf.Max(0f, wristBend - 15f) / 45f   // the wrist kept nearly straight: a bent one folds the sleeve's cuff (the user)
                             + 60f * Mathf.Max(0f, -clear)
                             + 0.3f * jump;
                _costs[k] = cost;
                if (cost < best)
                {
                    best = cost;
                    bestTheta = th;
                    bestK = k;
                    arm.WristBend = wristBend;
                    arm.Clearance = clear;
                    arm.ElbowBend = 180f - Vector3.Angle(elbow - shoulder, fore);
                }
            }
            // between the 36 places: the bottom of a parabola through the best and its neighbours (a 10 deg grid made the
            // elbow, and the whole arm with it, jump a step at a time while the hand went round with the crank)
            float cm = _costs[(bestK + 35) % 36], cp = _costs[(bestK + 1) % 36], den = cm - 2f * best + cp;
            if (den > 1e-6f)
                bestTheta += Mathf.Clamp(0.5f * (cm - cp) / den, -0.5f, 0.5f) * (Mathf.PI * 2f / 36f);
            // and eased over time, so a change of the best place swings the elbow over instead of snapping it
            if (!float.IsNaN(arm.Theta))
                bestTheta = arm.Theta + Mathf.DeltaAngle(arm.Theta * Mathf.Rad2Deg, bestTheta * Mathf.Rad2Deg) * Mathf.Deg2Rad
                            * (1f - Mathf.Exp(-Time.deltaTime * 10f));
            arm.Theta = bestTheta;
            return u * Mathf.Cos(bestTheta) + v * Mathf.Sin(bestTheta);
        }

        private readonly float[] _costs = new float[36];

        /// <summary>The shortest distance between segments p1-q1 and p2-q2.</summary>
        private static float SegmentDistance(Vector3 p1, Vector3 q1, Vector3 p2, Vector3 q2)
        {
            var d1 = q1 - p1;
            var d2 = q2 - p2;
            var r = p1 - p2;
            float a = Vector3.Dot(d1, d1), e = Vector3.Dot(d2, d2), f = Vector3.Dot(d2, r);
            float s, t;
            if (a <= 1e-8f && e <= 1e-8f)
                return r.magnitude;
            if (a <= 1e-8f)
            {
                s = 0f;
                t = Mathf.Clamp01(f / e);
            }
            else
            {
                float c = Vector3.Dot(d1, r);
                if (e <= 1e-8f)
                {
                    t = 0f;
                    s = Mathf.Clamp01(-c / a);
                }
                else
                {
                    float bb = Vector3.Dot(d1, d2), denom = a * e - bb * bb;
                    s = denom > 1e-8f ? Mathf.Clamp01((bb * f - c * e) / denom) : 0f;
                    t = (bb * s + f) / e;
                    if (t < 0f) { t = 0f; s = Mathf.Clamp01(-c / a); }
                    else if (t > 1f) { t = 1f; s = Mathf.Clamp01((bb - c) / a); }
                }
            }
            return ((p1 + d1 * s) - (p2 + d2 * t)).magnitude;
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

        /// <summary>
        /// How far the left hand is from its place on the crank's knob (m): the wrist against where the knob, as posed in
        /// the fist, puts it (rigid arms) or the crank grip's wrist (posed arms). -1 without a left arm.
        /// </summary>
        /// <summary>The left hand's bone (for the grip test), null without a left arm.</summary>
        public Transform? LeftHand => _left?.Hand;

        public float LeftKnobGap
        {
            get
            {
                if (_left == null || Rod?.GripLeft == null)
                    return -1f;
                var want = _rigid ? Rod.GripLeft.position + _frame.rotation * _left.Offset : CrankWrist(_left);
                return Vector3.Distance(_left.Hand.position, want);
            }
        }

        public string Report()
        {
            string Off(Arm? arm, Vector3 want) => arm == null ? "-" : $"{Vector3.Distance(arm.Hand.position, want) * 1000f:F1} mm";
            string Angle(Arm? arm) => arm == null ? "-" : $"{Vector3.Angle(arm.Hand.position - arm.Lower.position, arm.Hand.rotation * arm.PalmAxis):F1} deg";
            if (_right == null && _left == null)
                return "posed arms (no bones)";
            string Anatomy(Arm? arm, string name) => arm == null ? "" :
                $"; {name}: elbow bend {arm.ElbowBend:0} deg, wrist bend {arm.WristBend:0} deg, clearance from the rod {arm.Clearance * 1000f:0} mm";
            if (_rigid)
                return Anatomy(_right, "right") + Anatomy(_left, "left") + $"; measured arms (rotations only); right wrist {Off(_right, _right != null ? _frame.TransformPoint(_right.Offset) : default)} off its place on the handle, "
                    + $"left {Off(_left, _left != null ? Rod.GripLeft.position + _frame.rotation * _left.Offset : default)} off its place at the knob";
            return $"posed arms; right wrist {Off(_right, _right != null ? HandleWrist(_right, HandleGripRoll(_right)) : default)} off the handle, "
                + $"left {Off(_left, _left != null ? CrankWrist(_left) : default)} off the knob"
                + $"; palm angles right {Angle(_right)}, left {Angle(_left)}";
        }
    }
}

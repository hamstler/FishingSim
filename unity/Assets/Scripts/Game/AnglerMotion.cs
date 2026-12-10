using System.Collections.Generic;
using System.IO;
using Newtonsoft.Json.Linq;
using UnityEngine;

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
        public const string BodyId = "angler/angler_v03", ClipsId = "angler/angler_anim_v05";
        public const string ReelId = "factory/reel_spin_3000", NpcRodId = "rods/spin_kaminari";

        /// <summary>What the factory anglers load (GameRoot.ModelsFor through Anglers.ModelIds, MakeArms).</summary>
        public static readonly string[] ModelIds = { BodyId, ClipsId, ReelId, NpcRodId };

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
        }

        private sealed class Arm
        {
            public Transform Upper = null!, Lower = null!, Hand = null!;
            public Transform? Index, Thumb;
            public float Residual, ResidualMax, Distance, Length;
            public Finger[] Fingers = System.Array.Empty<Finger>();   // index, middle, ring, pinky
            public Finger? ThumbFinger;
            public float PalmSign = 1f;     // which way of (middle knuckle - wrist) x (index - pinky knuckle) the palm faces
            public float Phi;               // the hand's turn about the handle (deg), eased
            public bool HasPhi;
        }

        public Pose Current => _pose;

        /// <summary>The first-person body of the player (else an angler by the water).</summary>
        public bool FirstPerson { get; private set; }

        /// <summary>The anglers by the water run their own cycle (cast, retrieve, sometimes a fish).</summary>
        public bool Auto { get; set; }

        public Fishing? Rod { get; private set; }

        private Animation _anim = null!;
        private Transform _model = null!, _host = null!, _clipRod = null!, _clipCrank = null!, _neck = null!, _head = null!;
        private Transform? _clipKnobNode, _npcRod, _clipReel;
        private Arm? _right, _left;
        private Camera? _camera;
        private readonly Dictionary<string, ClipInfo> _clips = new();
        private readonly List<ClipInfo> _all = new();
        private Vector3 _knobLocal = new(0.0306f, 0f, 0.052f);   // the factory knob in the crank's space (Unity axes)
        private float _clipKnobAngle0, _clipKnobSign = -1f, _leftPinch = 0.09f;

        // the left index's and thumb's last joints from the knob (mm): in the reel clip (its own knob) and in the game
        private float _clipIndexKnob = -1f, _clipThumbKnob = -1f, _indexKnob = -1f, _thumbKnob = -1f;

        // the pose now and the one fading out
        private Pose _pose = Pose.Hold;
        private float _t, _fade, _fadeTime = 0.25f;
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
        private System.Random _rng = new(1);

        // deviations (mm) for the report
        private float _gearOffset, _rightToGrip, _logAt, _step;

        /// <summary>How far the first-person body may step towards the rod held out of the right arm's reach (m).</summary>
        private const float MaxStep = 0.12f;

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
            motion.Rod = rod;
            motion.Measure();
            return motion;
        }

        /// <summary>An angler by the water at <paramref name="root"/> (feet on the ground, facing +Z), with the game's rod
        /// model and the factory reel on the clips' nodes; null without the models.</summary>
        public static AnglerMotion? CreateNpc(Transform root, int seed)
        {
            if (!Ready)
                return null;
            var motion = Make(root, "FactoryAngler", firstPerson: false);
            if (motion == null)
                return null;
            motion.Auto = true;
            motion._rng = new System.Random(seed * 7919 + 17);
            motion._autoLeft = 1f + (float)motion._rng.NextDouble() * 5f;
            motion.Measure();
            motion.DressTackle();
            motion.MakeLods();
            motion.Ground();
            return motion;
        }

        private static AnglerMotion? Make(Transform parent, string name, bool firstPerson)
        {
            var body = ModelLibrary.Spawn(BodyId);
            var clipsTemplate = ModelLibrary.Template(ClipsId);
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
            motion._model = body.transform;
            motion._host = host;
            var rod = Instantiate(clipRod.gameObject, host, false);
            rod.name = "Rod";
            rod.transform.localPosition = clipRod.localPosition;
            rod.transform.localRotation = clipRod.localRotation;
            motion._clipRod = rod.transform;
            motion._clipCrank = ModelLibrary.Find(rod.transform, "Reel_Crank") ?? rod.transform;
            motion._clipKnobNode = ModelLibrary.Find(rod.transform, "Reel_Knob");
            motion._neck = ModelLibrary.Find(body.transform, "neck_01") ?? body.transform;
            motion._head = ModelLibrary.Find(body.transform, "Head") ?? motion._neck;

            motion._anim = host.GetComponent<Animation>() ?? host.gameObject.AddComponent<Animation>();
            motion._anim.playAutomatically = false;
            // always: the hands' grip is laid over the clips' pose every frame the angler is seen, and a culled Animation
            // would leave that grip on the bones to be laid over again
            motion._anim.cullingType = AnimationCullingType.AlwaysAnimate;
            var json = ModelLibrary.Json(ClipsId);
            var info = json != null ? JObject.Parse(json)["clips"] as JObject : null;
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
            if (ModelLibrary.Json(ReelId) is { } reelJson)
            {
                var r = JObject.Parse(reelJson);
                if (r["knob"] is JArray k && r["pivots"]?["Crank"] is JArray p)
                    motion._knobLocal = new Vector3(-((float)k[0] - (float)p[0]), (float)k[1] - (float)p[1], (float)k[2] - (float)p[2]);
            }

            ReadBodyFacts(body);
            Dress(body);
            foreach (var r in body.GetComponentsInChildren<SkinnedMeshRenderer>(true))
            {
                if (r.sharedMesh != null && r.sharedMesh.isReadable && Tangented.Add(r.sharedMesh))
                    r.sharedMesh.RecalculateTangents();
                r.updateWhenOffscreen = firstPerson;
                // four bones a vertex whatever the quality level (High keeps two, and the cloth then bends at the
                // joints unlike the body under it)
                r.quality = SkinQuality.Bone4;
                if (r.gameObject.name.StartsWith("Body"))
                    HideUnderSleeves(r);
                bool lod = r.gameObject.name.Contains("_LOD");
                if (firstPerson && lod)
                    r.enabled = false;
                // the head's parts, drawn in first person only when the head is shown (the hair alone is ~100k triangles)
                if (firstPerson && !lod && System.Array.IndexOf(HeadParts, r.gameObject.name) >= 0)
                    motion._headParts.Add(r);
            }
            motion._right = motion.MakeArm("r");
            motion._left = motion.MakeArm("l");
            motion.Go(Pose.Hold, 0f);
            return motion;
        }

        private static readonly HashSet<Mesh> Tangented = new();

        /// <summary>The meshes on the head (hidden with it in first person).</summary>
        private static readonly string[] HeadParts = { "Hair", "Brows", "Lashes", "Eyes", "Cornea", "Teeth", "Tongue", "Hat" };

        private readonly List<Renderer> _headParts = new();

        // the body's facts (angler_v03.json, written by angler_import.py): where the irises lie on the eye picture and
        // whether the model has a cornea of its own over a recessed iris (v03h on)
        private static Vector4 _iris = new(0.293f, 0.291f, 0.707f, 0.703f);
        private static float _irisRadius = 0.11f;
        private static bool _ownCornea;

        private static void ReadBodyFacts(GameObject body)
        {
            _ownCornea = ModelLibrary.Find(body.transform, "Cornea") != null;
            if (ModelLibrary.Json(BodyId) is not { } text)
                return;
            var j = JObject.Parse(text);
            if (j["iris"] is JArray a && a.Count == 4)
                _iris = new Vector4((float)a[0], (float)a[1], (float)a[2], (float)a[3]);
            if (j["iris_radius"] != null)
                _irisRadius = (float)j["iris_radius"]!;
        }

        /// <summary>The bodies without the skin under the sleeves, by the imported mesh.</summary>
        private static readonly Dictionary<Mesh, Mesh> Sleeved = new();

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
            var template = ModelLibrary.Template(BodyId)?.transform;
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
        /// profile), hair, brows and lashes anisotropic and alpha-clipped (FS/Hair), the eyes with a refracted iris under
        /// a clear coat (FS/Eye), clothes woven (FS/Cloth: the weave as a detail normal and a fibre sheen), the rest
        /// FS/LitTex. The pictures are glTFast's.
        /// </summary>
        private static void Dress(GameObject body)
        {
            foreach (var r in body.GetComponentsInChildren<Renderer>(true))
            {
                var mats = r.sharedMaterials;
                for (int i = 0; i < mats.Length; i++)
                    if (mats[i] != null)
                    {
                        if (MaterialFor(mats[i]) is { } m)
                            mats[i] = m;
                        else
                            r.enabled = false;  // a cornea without its graph: FS/Eye's own wet coat does instead
                    }
                r.sharedMaterials = mats;
            }
        }

        private static readonly Dictionary<string, Material> Mats = new();

        private static Material? MaterialFor(Material src)
        {
            string slot = src.name.Replace(" (Instance)", "").Trim().ToLowerInvariant();
            if (Mats.TryGetValue(slot, out var done) && done != null)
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
                "skin" => "FS/Skin",
                "eyes" => "FS/Eye",
                "cornea" => "FS/Cornea",
                "hair" or "brows" or "lashes" => "FS/Hair",
                "shirt" or "trousers" or "vest" or "hat" => "FS/Cloth",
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
                    m.SetFloat("_Thickness", 0.35f);
                    break;
                case "FS/Eye":
                    m.SetFloat("_Smooth", 0.9f);
                    m.SetVector("_Iris", _iris);
                    m.SetFloat("_IrisRadius", _irisRadius);
                    // the model's own cornea and recessed iris: the depth is in the geometry, the rim painted
                    m.SetFloat("_IrisDepth", _ownCornea ? 0f : 0.0025f);
                    m.SetFloat("_Limbal", _ownCornea ? 0.15f : 0.45f);
                    break;
                case "FS/Cornea":
                    m.SetFloat("_Smooth", 0.97f);
                    m.SetFloat("_Alpha", 0.06f);
                    break;
                case "FS/Hair":
                    m.SetFloat("_Smooth", slot == "hair" ? 0.55f : 0.35f);
                    m.SetFloat("_Aniso", slot == "hair" ? 0.8f : 0.3f);
                    m.SetFloat("_Cutoff", cutoff > 0f ? cutoff : slot == "hair" ? 0.45f : 0.4f);
                    m.SetFloat("_BumpScale", normal != null ? 1f : 0f);
                    m.SetFloat("_Cull", 0f);
                    break;
                case "FS/Cloth":
                    // the weave: the shirt plain, the trousers a twill, the vest canvas, the hat a felt (no weave)
                    m.SetFloat("_Weave", slot switch { "trousers" => 1f, "vest" => 2f, _ => 0f });
                    m.SetFloat("_Threads", slot switch { "vest" => 520f, "hat" => 1400f, _ => 900f });
                    m.SetFloat("_Detail", slot == "hat" ? 0.25f : 1f);
                    m.SetFloat("_Sheen", slot == "vest" ? 0.05f : 0.08f);
                    m.SetFloat("_Smooth", Mathf.Clamp01(1f - rough) * 0.9f);
                    m.SetFloat("_BumpScale", 1f);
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
            return Mats[slot] = HdLook.Ready(m);
        }

        /// <summary>The game's rod model on the clips' rod sections and the factory reel's parts on its nodes.</summary>
        private void DressTackle()
        {
            _clipReel = ModelLibrary.Find(_clipRod, "Reel");
            if (ModelLibrary.Spawn(NpcRodId, _clipRod) is { } rod)
            {
                _npcRod = rod.transform;
                rod.transform.localPosition = Vector3.zero;
                rod.transform.localRotation = Quaternion.identity;
                var rings = TackleLook.DressRod(rod, NpcRodId, null);
                // the clips' rod: 2.70 m, ten sections of 0.212 m from 0.25 m over the butt (Fishing's frame)
                for (int i = 0; i < 10; i++)
                    if (ModelLibrary.Find(rod.transform, $"Seg{i}") is { } seg && ModelLibrary.Find(_clipRod, $"Rod_Seg{i}") is { } joint)
                    {
                        seg.SetParent(joint, false);
                        seg.localPosition = Vector3.zero;
                        seg.localRotation = Quaternion.identity;
                        seg.name = "Model" + i;
                        TackleLook.FitLength(seg, 0.212f, i == 9);
                    }
                _ = rings;
            }
            if (ModelLibrary.Spawn(ReelId) is { } reel)
            {
                foreach (var part in new[] { "Body", "Spool", "Rotor", "Bail", "Crank" })
                    if (ModelLibrary.Find(reel.transform, part) is { } p && ModelLibrary.Find(_clipRod, "Reel_" + part) is { } node)
                    {
                        p.SetParent(node, false);
                        p.localPosition = Vector3.zero;
                        p.localRotation = Quaternion.identity;
                    }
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

        /// <summary>The factory reel has no materials: one per finish in the part's name (Body_gunmetal_L0 ...).</summary>
        private static Material? ReelMaterial(string node)
        {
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
        private void MakeLods()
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
            var group = gameObject.AddComponent<LODGroup>();
            group.SetLODs(new[]
            {
                new LOD(0.18f, levels[0].ToArray()),
                new LOD(0.06f, levels[1].ToArray()),
                new LOD(0.008f, levels[2].ToArray()),
            });
            group.RecalculateBounds();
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
            Destroy(baked);
            if (lowest < float.MaxValue)
            {
                _model.localPosition -= new Vector3(0f, lowest, 0f);
                Debug.Log($"ANGLER feet: the soles {lowest * 1000f:0} mm from the ground in the standing pose, moved onto it");
            }
        }

        // ------------------------------------------------------------------ the state machine

        private void Go(Pose pose, float fade = 0.25f)
        {
            if (pose == _pose && fade > 0f)
                return;
            System.Array.Copy(_cur, _prev, 3);
            System.Array.Copy(_curT, _prevT, 3);
            System.Array.Copy(_curW, _prevW, 3);
            _prevN = _curN;
            _fadeTime = fade;
            _fade = fade > 0f ? 1f : 0f;
            _pose = pose;
            _t = 0f;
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
            _power = Mathf.Clamp01(Mathf.Max(rod.CastPower, 0.35f));
            switch (s)
            {
                case RodState.Charging:
                    if (_pose != Pose.Cast)
                        Go(Pose.Cast, 0.15f);
                    if (rod.Swinging && _castStage == CastStage.Charge)
                        Swing();
                    break;
                case RodState.Flying:
                    // a release too quick to be seen charging still shows the stroke; the follow-through ends in the hold
                    if (entered && _pose != Pose.Cast)
                        Go(Pose.Cast, 0.1f);
                    if (_pose == Pose.Cast && _castStage == CastStage.Charge)
                        Swing();
                    break;
                case RodState.Waiting or RodState.Nibble or RodState.Bite:
                    if (_lastState == RodState.Flying && entered && !rod.Reeling)
                        Go(Pose.BailCloseCrank, 0.2f);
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
            if (_lastDrag >= 0f && Mathf.Abs(rod.DragSetting - _lastDrag) > 0.001f && !rod.Reeling
                && s is RodState.Idle or RodState.Waiting or RodState.Nibble or RodState.Bite && !IsOneShot(_pose))
                Go(rod.DragSetting > _lastDrag ? Pose.DragTighten : Pose.DragLoosen, 0.2f);
            _lastDrag = rod.DragSetting;
            _lastState = s;
        }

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
            _castStage = CastStage.Swing;
            var c = Clip("cast_overhead_p70");
            float stroke = c != null && c.Release > c.Back && c.Back > 0f ? c.Release - c.Back : 0.54f;
            _castSpeed = Mathf.Clamp(stroke / Fishing.SwingSeconds, 1f, 3f);
            _castU = 0f;
        }

        /// <summary>The anglers by the water: hold, cast, retrieve, sometimes a fish, now and then the drag.</summary>
        private void AutoStep(float dt)
        {
            float R(float a, float b) => a + (float)_rng.NextDouble() * (b - a);
            _autoLeft -= dt;
            switch (_pose)
            {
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
                    if (OneShotDone("cast_prep", 0.05f))
                        Go(Pose.Cast, 0.12f);
                    break;
                case Pose.Cast:
                    if (_castStage == CastStage.Charge && _castU >= 1f)
                    {
                        _castStage = CastStage.Swing;
                        _castSpeed = 1f;
                        _castU = 0f;
                    }
                    break;
                case Pose.BailCloseCrank:
                    if (OneShotDone("bail_close_crank", 0.1f))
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
            _t += dt;
            _curN = 1;
            Set(1, null, 0f, 0f);
            Set(2, null, 0f, 0f);
            switch (_pose)
            {
                case Pose.Hold:
                    Set(0, Clip("hold_idle"), _t, 1f);
                    break;
                case Pose.Reel:
                    Set(0, Clip("reel_loop"), ReelTime(dt), 1f);
                    break;
                case Pose.Cast:
                    EvaluateCast(dt);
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
                    _castU = Mathf.Min(1f, _castU + dt / 0.5f);
                    break;
                case CastStage.Swing:
                    _castU += dt * _castSpeed;
                    break;
                case CastStage.Follow:
                    _castU += dt;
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
                _castStage = CastStage.Follow;
                _castU = 0f;
            }
            Set(0, p35, Time(p35), w35);
            Set(1, p70, Time(p70), w70);
            Set(2, p100, Time(p100), w100);
            _curN = 3;
            // the follow-through ends in the hold (the angler) or the bail's closing (Follow does it from the rod)
            if (_castStage == CastStage.Follow && p70 != null && Time(p70) >= p70.Length - 0.05f)
                Go(Auto ? Pose.BailCloseCrank : Pose.Hold, 0.3f);
        }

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
                float turn = Mathf.Repeat((a - _clipKnobAngle0) * _clipKnobSign / (2f * Mathf.PI), 1f);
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

        private void Update()
        {
            float dt = Mathf.Min(Time.deltaTime, 0.1f);
            if (Rod != null)
            {
                Follow(Rod, dt);
                if (Rod.State == RodState.Charging && _pose == Pose.Cast && _castStage == CastStage.Charge)
                    _power = Mathf.Clamp01(Mathf.Max(Rod.CastPower, 0.35f));
            }
            else if (Auto)
                AutoStep(dt);
            Evaluate(dt);
        }

        // ------------------------------------------------------------------ first person: the hands on the game's rod

        private void LateUpdate()
        {
            if (!FirstPerson)
            {
                GripNpc();
                return;
            }
            if (Rod == null || _camera == null)
                return;
            bool show = Rod.RodVisible && GripArms.ShowAngler;
            _model.gameObject.SetActive(show);
            if (!show)
                return;
            // the head hidden (the camera is inside it); its scale is never keyed by the clips
            _head.localScale = Vector3.one * (HideHead ? 0.001f : 1f);
            foreach (var r in _headParts)
                r.enabled = !HideHead;
            // the body under the eyes: the eyes (12 cm over the neck joint, 9 cm ahead) 6 cm behind the camera
            var eyes = _neck.position + transform.rotation * new Vector3(0f, 0.12f, 0.09f);
            var want = _camera.transform.position - transform.forward * 0.06f;
            var shift = want - eyes;
            shift.y = 0f;
            _model.position += shift;
            if (Rod.Frame is not { } g)
                return;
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
                float excess = gap.magnitude - 0.97f * length;
                var level = new Vector3(gap.x, 0f, gap.z);
                if (excess > 0f && level.sqrMagnitude > 1e-6f)
                {
                    _step = Mathf.Min(excess / Mathf.Max(level.magnitude / gap.magnitude, 0.3f), MaxStep);
                    _model.position += level.normalized * _step;
                }
                else
                    _step = 0f;
            }
            if (_right != null)
            {
                var wrist = Map(_right.Hand.position);
                var rot = turn * _right.Hand.rotation;
                // the elbow down and out (the clip's elbow carried up with the rod came up into the view)
                var pole = _right.Fingers.Length == 4
                    ? _right.Upper.position + transform.TransformDirection(LowElbow)
                    : Map(_right.Lower.position) + Vector3.down * ElbowDrop + transform.right * ElbowOut;
                if (_right.Fingers.Length == 4)
                {
                    for (int i = 0; i < 4; i++)
                        _knuckles[i] = Map(_right.Fingers[i].Bones[0].position);
                    var foot = Rod.ReelFootPoint;
                    float radius = HandleRadiusOf(Rod.RodModelRoot, g, Vector3.Dot(_knuckles[1] - g.position, g.up));
                    (wrist, rot) = OnHandle(_right, wrist, rot, pole, g.position, g.up, foot, true, 1f, radius);
                    Reach(_right, wrist, rot, pole);
                    CloseOnHandle(_right, g.position, g.up, foot, radius);
                }
                else
                    Reach(_right, wrist, rot, pole);
                _rightToGrip = Vector3.Distance(_right.Hand.position, Rod.GripRight.position) * 1000f;
            }
            if (_left != null)
            {
                // the clip's knob again: the body (and the clip's reel with it) may have stepped since
                clipKnob = _clipCrank.TransformPoint(_knobLocal);
                var clipWrist = _left.Hand.position;
                float d = Vector3.Distance(clipWrist, clipKnob);
                // on the knob (as close as while cranking): the game's knob plus the clip's offset; away from it the frame map
                float onKnob = 1f - Mathf.SmoothStep(0f, 1f, Mathf.InverseLerp(_leftPinch + 0.02f, _leftPinch + 0.09f, d));
                var wrist = Vector3.Lerp(Map(clipWrist), gameKnob + turn * (clipWrist - clipKnob), onKnob);
                var rot = turn * _left.Hand.rotation;
                var pole = Map(_left.Lower.position) + Vector3.down * ElbowDrop - transform.right * 0.15f;
                Reach(_left, wrist, rot, pole);
                if (Rod.CrankPivot is { } crankNow)
                    PinchKnob(_left, wrist, rot, pole, gameKnob, crankNow.position, crankNow.right, onKnob);
                _indexKnob = _left.Index != null ? Vector3.Distance(_left.Index.position, gameKnob) * 1000f : -1f;
                _thumbKnob = _left.Thumb != null ? Vector3.Distance(_left.Thumb.position, gameKnob) * 1000f : -1f;
            }
            if (Time.unscaledTime >= _logAt && SmokeLog)
            {
                _logAt = Time.unscaledTime + 1f;
                Debug.Log(Report());
            }
        }

        /// <summary>The first-person head is shrunk away (false: shown, for the smoke's side views).</summary>
        public static bool HideHead = true;

        /// <summary>Prints the deviations every second (the smoke).</summary>
        public static bool SmokeLog;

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

        /// <summary>The crank's knob: its radius and half length (m), as the factory's and the game's reels have it.</summary>
        private const float KnobRadius = 0.008f, KnobHalf = 0.011f;

        /// <summary>The right arm's elbow lowered by the body in every pose but the cast's (the clips raise it: the user
        /// picked the cast's frames as the elbow wanted), eased in and out.</summary>
        private float _elbowWeight = 1f;

        /// <summary>Where the right elbow is pulled (from the shoulder, in the body's axes): down by the body, a little
        /// out and forward, as in the cast's frames the user picked.</summary>
        private static readonly Vector3 LowElbow = new(0.15f, -0.6f, 0.1f);

        private readonly Solid[] _solids = new Solid[4];
        private int _solidCount;
        private readonly Vector3[] _knuckles = new Vector3[4];
        private float _handleRadius = 0.0143f, _pinchIndex = -1f, _pinchThumb = -1f, _footSlide;
        private Renderer[]? _bodyRenderers;
        private static readonly Dictionary<(Transform, int), float> HandleRadii = new();

        /// <summary>The anglers by the water: the right hand on the handle with the elbow by the body, the left pinching
        /// the knob (both on the clips' own rod and the factory reel).</summary>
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
            float dt = Mathf.Min(Time.deltaTime, 0.1f);
            bool cast = _pose is Pose.CastPrep or Pose.Cast;
            _elbowWeight = Mathf.MoveTowards(_elbowWeight, cast ? 0f : 1f, dt * 3f);
            var o = _clipRod.position;
            var a = _clipRod.up;
            var foot = _clipReel != null ? _clipReel.position : o + a * 0.095f - _clipRod.forward * 0.09f;
            var rod = _npcRod != null ? _npcRod : _clipRod;
            for (int i = 0; i < 4; i++)
                _knuckles[i] = _right.Fingers[i].Bones[0].position;
            float radius = HandleRadiusOf(rod, _clipRod, Vector3.Dot(_knuckles[1] - o, a));
            var clipElbow = _right.Lower.position;
            var low = _right.Upper.position + transform.TransformDirection(LowElbow);
            var pole = Vector3.Lerp(clipElbow, low, _elbowWeight);
            var (wrist, rot) = OnHandle(_right, _right.Hand.position, _right.Hand.rotation, pole, o, a, foot, false, _elbowWeight, radius);
            Reach(_right, wrist, rot, pole);
            CloseOnHandle(_right, o, a, foot, radius);
            if (_left != null)
            {
                var knob = _clipCrank.TransformPoint(_knobLocal);
                var lw = _left.Hand.position;
                float d = Vector3.Distance(lw, knob);
                float onKnob = 1f - Mathf.SmoothStep(0f, 1f, Mathf.InverseLerp(_leftPinch + 0.02f, _leftPinch + 0.09f, d));
                PinchKnob(_left, lw, _left.Hand.rotation, _left.Lower.position, knob, _clipCrank.position, _clipCrank.right, onKnob);
            }
        }

        /// <summary>The palm's normal (towards the palm's side) from the hand's knuckles.</summary>
        private static Vector3 Palm(Arm arm)
        {
            var f = arm.Fingers[1].Bones[0].position - arm.Hand.position;
            var across = arm.Fingers[0].Bones[0].position - arm.Fingers[3].Bones[0].position;
            return (Vector3.Cross(f, across) * arm.PalmSign).normalized;
        }

        /// <summary>
        /// The right hand round the handle (axis through <paramref name="o"/> along <paramref name="a"/>): the clip's hand
        /// (its wrist on top of the handle, which raised the elbow level with the shoulder) turned about the axis until
        /// the middle and ring knuckles lie over the reel's stem, as a spinning rod is held (the stem between those two
        /// fingers, the palm on the handle's side, the fingers round under it, the thumb on top); slid along it in first
        /// person so the stem lies between them there too (the game's reel is not the clips'), and laid on the handle
        /// (the palm 13 mm off its surface). <see cref="_knuckles"/> holds the clip's four knuckles in the wrist's space.
        /// </summary>
        private (Vector3 Wrist, Quaternion Rot) OnHandle(Arm arm, Vector3 wrist, Quaternion rot, Vector3 pole, Vector3 o, Vector3 a,
            Vector3 foot, bool slide, float weight, float radius)
        {
            var centre = o + a * Vector3.Dot(wrist - o, a);
            var between = Vector3.ProjectOnPlane((_knuckles[1] + _knuckles[2]) * 0.5f - o, a);
            var down = Vector3.ProjectOnPlane(foot - o, a);
            arm.Phi = between.sqrMagnitude > 1e-8f && down.sqrMagnitude > 1e-8f ? Vector3.SignedAngle(between, down, a) : 0f;
            arm.HasPhi = true;
            var turn = Quaternion.AngleAxis(arm.Phi * weight, a);
            wrist = centre + turn * (wrist - centre);
            rot = turn * rot;
            for (int i = 0; i < 4; i++)
                _knuckles[i] = centre + turn * (_knuckles[i] - centre);
            // the reel's stem between the middle and ring fingers (first person: the game's reel is not the clips')
            _footSlide = 0f;
            if (slide)
            {
                float mid = Vector3.Dot((_knuckles[1] + _knuckles[2]) * 0.5f - o, a), at = Vector3.Dot(foot - o, a);
                _footSlide = Mathf.Clamp(at - mid, -0.06f, 0.06f);
                wrist += a * _footSlide;
                for (int i = 0; i < 4; i++)
                    _knuckles[i] += a * _footSlide;
            }
            // the palm on the handle: the nearest knuckle 13 mm (the palm's thickness under it) off the surface
            int near = 0;
            float dNear = float.MaxValue;
            for (int i = 0; i < 4; i++)
            {
                float d = Vector3.ProjectOnPlane(_knuckles[i] - o, a).magnitude;
                if (d < dNear)
                    (dNear, near) = (d, i);
            }
            var toAxis = -Vector3.ProjectOnPlane(_knuckles[near] - o, a).normalized;
            wrist += toAxis * Mathf.Clamp(dNear - (radius + 0.013f), -0.01f, 0.03f);
            return (wrist, rot);
        }

        /// <summary>Closes the right hand's fingers round the handle (and either side of the reel's stem), the thumb
        /// laid along the handle towards the tip.</summary>
        private void CloseOnHandle(Arm arm, Vector3 o, Vector3 a, Vector3 foot, float radius)
        {
            float y = Vector3.Dot(arm.Fingers[1].Bones[0].position - o, a);
            float footY = Vector3.Dot(foot - o, a);
            var down = Vector3.ProjectOnPlane(foot - o, a).normalized;
            _solidCount = 0;
            _solids[_solidCount++] = new Solid(o + a * (y - 0.12f), o + a * (y + 0.12f), radius);
            _solids[_solidCount++] = new Solid(o + a * footY + down * radius, o + a * footY + down * (radius + 0.05f), 0.004f, 0.45f);
            var palm = Palm(arm);
            foreach (var f in arm.Fingers)
                Close(f, palm, 1f);
            // the thumb along the handle on its own side, its tip 5 cm ahead of its middle joint
            if (arm.ThumbFinger is { } t)
            {
                var p2 = t.Bones[1].position;
                var side = Vector3.ProjectOnPlane(p2 - o, a).normalized;
                var target = o + a * (Vector3.Dot(p2 - o, a) + 0.05f) + side * (radius + 0.008f);
                AimThumb(t, target, -side);
            }
            _handleRadius = radius;
            for (int i = 0; i < 4; i++)
                _tipGap[i] = (Vector3.ProjectOnPlane(arm.Fingers[i].Bones[3].position - o, a).magnitude - radius - FingerRadius[2]) * 1000f;
        }

        private readonly float[] _tipGap = new float[4];

        /// <summary>
        /// The left hand pinching the crank's knob as anglers turn it: the wrist straight (the hand's middle line along
        /// the forearm, from the elbow to the knob), the palm facing the reel, the knob between the index finger's pad
        /// (hooked round it) and the thumb's, the other fingers curled loosely beside the crank's arm. The hand is turned
        /// and moved three times (the elbow follows the wrist). Blended with the clip by <paramref name="onKnob"/> (1 on
        /// the knob, 0 away from it).
        /// </summary>
        private void PinchKnob(Arm arm, Vector3 wrist, Quaternion rot, Vector3 pole, Vector3 knob, Vector3 hub, Vector3 knobAxis, float onKnob)
        {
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
            var palm = Palm(arm);
            var pad = palm;
            for (int it = 0; it < 3; it++)
            {
                var along = arm.Fingers[1].Bones[0].position - arm.Hand.position;
                var forearm = knob - arm.Lower.position;
                if (along.sqrMagnitude < 1e-10f || forearm.sqrMagnitude < 1e-10f)
                    break;
                var straight = Quaternion.LookRotation(forearm, -outward) * Quaternion.Inverse(Quaternion.LookRotation(along, palm));
                var hand = Quaternion.Slerp(rot, straight * arm.Hand.rotation, onKnob);
                arm.Hand.rotation = hand;
                palm = Palm(arm);
                Bend(index, palm, 40f, 40f, 10f);
                pad = PadNormal(index, palm);
                var centre = IndexPad(index) + pad * (KnobRadius + 0.007f);
                Reach(arm, Vector3.Lerp(wrist, arm.Hand.position + (knob - centre), onKnob), hand, pole);
                palm = Palm(arm);
            }
            _solidCount = 0;
            _solids[_solidCount++] = new Solid(knob - knobAxis * KnobHalf, knob + knobAxis * KnobHalf, KnobRadius);
            _solids[_solidCount++] = new Solid(hub, knob - outward * KnobHalf, 0.004f);
            Close(arm.Fingers[1], palm, 0.55f);
            Close(arm.Fingers[2], palm, 0.62f);
            Close(arm.Fingers[3], palm, 0.7f);
            var t = arm.ThumbFinger;
            pad = PadNormal(index, palm);
            AimThumb(t, knob + pad * (KnobRadius + 0.007f), (knob - t.Bones[2].position).normalized);
            // the clip's fingers away from the knob
            if (onKnob < 0.999f)
            {
                foreach (var f in arm.Fingers)
                    Blend(f, onKnob);
                Blend(t, onKnob);
            }
            _pinchIndex = (_solids[0].Gap(IndexPad(index)) - 0.007f) * 1000f;
            _pinchThumb = (_solids[0].Gap(t.Bones[3].position) - 0.007f) * 1000f;
            _pinchOn = onKnob;
            _leftWrist = WristBend(arm);
        }

        private float _pinchOn, _leftWrist;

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

        /// <summary>The thumb from rest, its two outer joints bent towards <paramref name="toward"/> until it is as long as
        /// the way to the target, then turned at its root so its tip lies there.</summary>
        private static void AimThumb(Finger t, Vector3 target, Vector3 toward)
        {
            for (int j = 0; j < 3; j++)
                t.Bones[j].localRotation = t.Rest[j];
            float want = Vector3.Distance(t.Bones[0].position, target);
            var axis = Vector3.Cross(t.Bones[2].position - t.Bones[1].position, toward);
            if (axis.sqrMagnitude > 1e-12f)
            {
                axis.Normalize();
                var r1 = t.Bones[1].rotation;
                var r2 = t.Bones[2].localRotation;
                float lo = 0f, hi = 1f;
                for (int i = 0; i < 10; i++)
                {
                    float mid = (lo + hi) * 0.5f;
                    BendThumb(t, axis, r1, r2, mid);
                    if (Vector3.Distance(t.Bones[3].position, t.Bones[0].position) > want) lo = mid;
                    else hi = mid;
                }
                BendThumb(t, axis, r1, r2, lo);
            }
            var from = t.Bones[3].position - t.Bones[0].position;
            var to = target - t.Bones[0].position;
            if (from.sqrMagnitude > 1e-10f && to.sqrMagnitude > 1e-10f)
                t.Bones[0].rotation = Quaternion.FromToRotation(from, to) * t.Bones[0].rotation;
        }

        private static void BendThumb(Finger t, Vector3 axis, Quaternion r1, Quaternion r2, float k)
        {
            t.Bones[1].rotation = Quaternion.AngleAxis(k * 55f, axis) * r1;
            t.Bones[2].localRotation = r2;
            t.Bones[2].rotation = Quaternion.AngleAxis(k * 70f, axis) * t.Bones[2].rotation;
        }

        /// <summary>
        /// The handle's radius where the hand holds it, measured once per rod model on its meshes in the rod's frame
        /// (the 85th percentile of the vertices' distances from the axis within 4 cm of the hand); 14.3 mm (the Meshy
        /// rods' grip) when the meshes cannot be read.
        /// </summary>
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

        /// <summary>The grip for the smoke: the hand's turn about the handle, the right elbow under the shoulder, each
        /// finger's bends, whether it touches and its tip's gap from the handle, the pinch's pads from the knob.</summary>
        public string GripReport()
        {
            if (_right == null || _right.Fingers.Length != 4)
                return "grip: no fingers";
            float drop = (_right.Upper.position.y - _right.Lower.position.y) * 1000f;
            var sb = new System.Text.StringBuilder();
            sb.Append($"grip: hand turned {_right.Phi * (FirstPerson ? 1f : _elbowWeight):0} deg about the handle (r {_handleRadius * 1000f:0.0} mm, slid {_footSlide * 1000f:0} mm), right elbow {drop:0} mm under the shoulder; fingers");
            string[] names = { "index", "middle", "ring", "pinky" };
            for (int i = 0; i < 4; i++)
            {
                var f = _right.Fingers[i];
                sb.Append($" {names[i]} {f.Angle[0]:0}/{f.Angle[1]:0}/{f.Angle[2]:0}{(f.Touch ? " touch" : "")} tip {_tipGap[i]:0} mm,");
            }
            sb.Append($" right wrist bent {WristBend(_right):0} deg; left pinch (weight {_pinchOn:0.00}) index pad {_pinchIndex:0} mm, thumb {_pinchThumb:0} mm off the knob, left wrist bent {_leftWrist:0} deg, left elbow {(_left != null ? (_left.Upper.position.y - _left.Lower.position.y) * 1000f : -1f):0} mm under the shoulder, residual {_left?.Residual ?? -1f:0} mm");
            return sb.ToString();
        }


        /// <summary>Starts a pose now (the smoke: an angler by the water casts on cue).</summary>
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
            $"left index to the game knob {_indexKnob:0} mm (clip {_clipIndexKnob:0}), thumb {_thumbKnob:0} mm (clip {_clipThumbKnob:0}); " + GripReport();
    }
}

using UnityEngine;
using FishingSim.Data;

namespace FishingSim.Game
{
    /// <summary>
    /// The float rig under the water (Godot: Bobber.BuildHookRig): the main line runs through the waggler's bottom eye on
    /// down to two split shot and the hook with its bait, <see cref="Fishing.FloatDepth"/> below the float. The shot's
    /// weight keeps that length taut: the hook hangs straight under the float in still water, trails behind it when the
    /// float is drawn or drifts (the water's drag holds the shot back), lies on the bottom where the setting is deeper
    /// than the water, and sinks into place after the cast. In the fight the same length runs taut from the float to the
    /// fish's mouth. Real size (split shot about 3 mm, the hook by its number); drawn with the line's own ribbon.
    /// </summary>
    internal sealed class FloatRig
    {
        private readonly Transform _root, _hook, _shotBulk, _shotDropper;
        private readonly LineRibbon _line;
        private readonly Vector3[] _pts = new Vector3[4];
        private readonly Material _metal, _lead, _baitPaint;
        private readonly MeshFilter _baitMesh;
        private Vector3 _hookAt, _hookVel;
        private bool _live;
        private string _bait = "";
        private readonly MeshRenderer _hookRenderer, _baitRenderer;
        // the bait factory's model of the bait on its own hook (StreamingAssets/Models/baits/<bait id>.glb), real size
        private GameObject? _model;
        private string? _modelPending;
        private float _hookLength = 0.014f, _modelHookLength;
        // the hook item's own factory model (StreamingAssets/Models/hooks/<hook id>.glb: its shape, eye and finish), real size
        private GameObject? _hookModel;
        private string? _hookModelPending;
        private string _hookId = "";
        private Renderer[] _modelOwnHook = System.Array.Empty<Renderer>();
        private float _bent;
        // see-through parts of the bait model (the mayfly's wings, glTF BLEND): in the air as made; under the water the
        // renderer's opaque material (the same pictures) takes their place, since the underwater pass and the water's
        // refraction see only opaque depth and colour, and a transparent wing below the surface vanished
        private Renderer[] _seeThrough = System.Array.Empty<Renderer>();
        private Material[][] _seeThroughAir = System.Array.Empty<Material[]>(), _seeThroughWet = System.Array.Empty<Material[]>();
        private bool _seeThroughWetNow;
        // the factory's motion data played on the bait model (free parts wriggle in the water)
        private BaitMotion? _motion;
        private bool _wireFitted;

        /// <summary>How lively the bait is, 0..1 (Fishing: BaitWear.Appeal of its freshness, 0 with a bare hook).</summary>
        public float Liveliness { get; set; } = 1f;

        /// <summary>
        /// The hook's wear (Profile.HookBent, 0 new .. HookQuality.WornOut): opens the factory model's bend by its morph
        /// target "open" (tools/equipment_factory/cad/hook_series.py: the worn-out hook, point ~45 deg out).
        /// </summary>
        public float Bent
        {
            get => _bent;
            set
            {
                _bent = value;
                if (_hookModel != null)
                    OpenHook(_hookModel, value);
            }
        }

        /// <summary>Sets a hook model's "open" blend shape from the wear; false for a model without it.</summary>
        public static bool OpenHook(GameObject model, float bent)
        {
            bool any = false;
            float share = Mathf.Clamp01(bent / Core.Methods.HookQuality.WornOut);
            foreach (var skin in model.GetComponentsInChildren<SkinnedMeshRenderer>(true))
            {
                var mesh = skin.sharedMesh;
                int shape = mesh != null ? mesh.GetBlendShapeIndex("open") : -1;
                if (shape < 0)
                    continue;
                // the full shape sits at its frame's weight: glTFast keeps glTF's 1, not Unity's usual 100 (a weight
                // of 100 threw the wire a hundred times as far)
                skin.SetBlendShapeWeight(shape, share * mesh!.GetBlendShapeFrameWeight(shape, 0));
                any = true;
            }
            return any;
        }

        [System.Serializable]
        private sealed class BaitMeta
        {
            public float hook_length_mm;
        }

        /// <summary>The smoke test's view of what is drawn: the hook model, the bait model, the bait model's own hook.</summary>
        public string Describe() =>
            $"hook model {(_hookModel != null ? _hookModel.name : _hookModelPending != null ? "loading" : "none")} ({_hookId}), "
            + $"bait model {(_model != null ? _model.name : _modelPending != null ? "loading" : "none")} ({_bait}), "
            + $"opened {(_hookModel != null ? OpenedOf(_hookModel) : "-")}, "
            + $"its own hook {(_modelOwnHook.Length == 0 ? "-" : _modelOwnHook[0].enabled ? "shown" : "hidden")}, built hook {(_hookRenderer.enabled ? "shown" : "hidden")}"
            + (_seeThrough.Length == 0 ? "" : $", see-through parts {(_seeThroughWetNow ? "opaque (under water)" : "see-through")}")
            + $", moving meshes {_motion?.Parts ?? 0}"
            + (_wireFitted && _motion != null ? System.FormattableString.Invariant($", fitted to the hook wire (held part {_motion.GapBefore:0.00} -> {_motion.GapAfter:0.00} mm from it)") : "");

        public bool Settled => _hookModelPending == null && _modelPending == null;

        private static string OpenedOf(GameObject model)
        {
            foreach (var skin in model.GetComponentsInChildren<SkinnedMeshRenderer>(true))
                if (skin.sharedMesh != null && skin.sharedMesh.GetBlendShapeIndex("open") is var shape and >= 0)
                    return $"{100f * skin.GetBlendShapeWeight(shape) / Mathf.Max(skin.sharedMesh.GetBlendShapeFrameWeight(shape, 0), 1e-6f):0}%";
            return "no shape";
        }

        /// <summary>Where the hook is (world).</summary>
        public Vector3 HookAt => _hookAt;

        /// <summary>The hook lies on the bottom (the float set deeper than the water).</summary>
        public bool OnBottom { get; private set; }

        private readonly System.Func<float, float, float> _bottomY;

        public FloatRig(Color lineColour, System.Func<float, float, float> bottomY)
        {
            _bottomY = bottomY;
            _root = new GameObject("FloatRig").transform;
            _line = LineRibbon.Create("Leader", _pts.Length);
            _line.transform.SetParent(_root, false);
            _line.Color = lineColour;
            _line.Diameter = 0.00018f;
            _metal = Materials.Lit(0.8f, 0.05f);
            _lead = Materials.Lit(0.3f, 0.2f);
            _baitPaint = Materials.Lit(0.55f, 0.1f);
            var shot = new MeshKit();
            var grey = Col.Lin(0.22f, 0.22f, 0.23f);
            shot.Blob(Vector3.zero, new Vector3(0.0016f, 0.0016f, 0.0018f), 3, 0.05f, grey, grey * 0.7f, true, 2);
            shot.Tube(new Vector3(0f, 0f, -0.0019f), new Vector3(0f, 0f, 0.0019f), 0.0003f, 0.0003f, 6, grey * 0.5f, grey * 0.5f);   // the split
            var shotMesh = shot.ToMesh("Split shot");
            _shotBulk = Part("ShotBulk", shotMesh, _lead, 1.25f);
            _shotDropper = Part("ShotDropper", shotMesh, _lead, 0.8f);
            // a J hook: the eye at the local origin, the shank down -Y, the bend and the point back up
            var hook = new MeshKit();
            var steel = Col.Lin(0.5f, 0.5f, 0.52f);
            Vector3[] curve = { new(0f, 0f, 0f), new(0f, -0.55f, 0f), new(0f, -0.82f, 0.06f), new(0f, -0.92f, 0.22f),
                new(0f, -0.84f, 0.38f), new(0f, -0.62f, 0.42f), new(0f, -0.48f, 0.38f) };
            for (int i = 1; i < curve.Length; i++)
                hook.Tube(curve[i - 1], curve[i], 0.022f, i == curve.Length - 1 ? 0.004f : 0.022f, 6, steel, steel);
            for (int i = 0; i < 10; i++)
            {
                Vector3 Ring(int n) => new Vector3(0f, 0.05f + Mathf.Cos(n * Mathf.PI / 5f) * 0.05f, Mathf.Sin(n * Mathf.PI / 5f) * 0.05f);
                hook.Tube(Ring(i), Ring(i + 1), 0.016f, 0.016f, 6, steel, steel);
            }
            _hook = Part("Hook", hook.ToMesh("Rig hook"), _metal, 1f);
            _hookRenderer = _hook.GetComponent<MeshRenderer>();
            var bait = new GameObject("Bait");
            bait.transform.SetParent(_hook, false);
            _baitMesh = bait.AddComponent<MeshFilter>();
            var br = bait.AddComponent<MeshRenderer>();
            _baitRenderer = br;
            br.sharedMaterial = _baitPaint;
            br.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
            _root.gameObject.SetActive(false);
        }

        private Transform Part(string name, Mesh mesh, Material material, float scale)
        {
            var go = new GameObject(name);
            go.transform.SetParent(_root, false);
            go.transform.localScale = Vector3.one * scale;
            go.AddComponent<MeshFilter>().sharedMesh = mesh;
            var r = go.AddComponent<MeshRenderer>();
            r.sharedMaterial = material;
            r.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
            return go.transform;
        }

        public Color LineColour { set => _line.Color = value; }

        public float LineDiameter { set => _line.Diameter = value; }

        /// <summary>The hook (its size, as HookData.RealSize: n &gt; 0 = #n, n &lt; 0 = n/0, and its own model) and the bait on it.</summary>
        public void Dress(HookData? hookItem, string baitId)
        {
            int realSize = hookItem?.RealSize ?? 10;
            string hookId = hookItem?.ItemId ?? "";
            if (hookId != _hookId)
            {
                _hookId = hookId;
                DropHookModel();
                string hid = "hooks/" + hookId;
                if (hookId.Length > 0 && System.IO.File.Exists(ModelLibrary.FileOf(hid)))
                {
                    ModelLibrary.Start(hid);
                    _hookModelPending = hid;
                }
            }
            // a #10 is about 14 mm long, a #20 6 mm, a 1/0 26 mm
            float length = realSize > 0 ? Mathf.Clamp(0.031f * Mathf.Pow(0.925f, realSize), 0.004f, 0.03f) : 0.03f + 0.004f * -realSize;
            _hook.localScale = Vector3.one * length;
            _hookLength = length;
            if (baitId == _bait)
            {
                FitModel();
                return;
            }
            _bait = baitId;
            var old = _baitMesh.sharedMesh;
            _baitMesh.sharedMesh = BaitMesh(baitId);
            if (old != null)
                Object.Destroy(old);
            DropModel();
            string id = "baits/" + baitId;
            if (System.IO.File.Exists(ModelLibrary.FileOf(id)))
            {
                ModelLibrary.Start(id);
                _modelPending = id;
            }
        }

        /// <summary>Puts the hook item's model on once it has loaded (the built hook, or the bait model's own hook, meanwhile).</summary>
        private void TakeHookModel()
        {
            if (_hookModelPending == null || !ModelLibrary.Settled(_hookModelPending))
                return;
            string id = _hookModelPending;
            _hookModelPending = null;
            var go = ModelLibrary.Spawn(id, _hook);
            if (go == null)
                return;
            foreach (var r in go.GetComponentsInChildren<Renderer>(true))
                r.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
            Face(go.transform);
            _hookModel = go;
            OpenHook(go, _bent);
            FitModel();
        }

        /// <summary>Origin at the eye (LineAttach), shank down -Y: turns a factory model so its point lies towards +Z as the
        /// built hook's does (whichever way the importer mirrored the axes).</summary>
        private static void Face(Transform t)
        {
            t.localPosition = Vector3.zero;
            t.localRotation = Quaternion.identity;
            t.localScale = Vector3.one;
            var tip = ModelLibrary.Find(t, "PointTip");
            if (tip != null)
            {
                var p = t.InverseTransformPoint(tip.position);
                t.localRotation = Quaternion.Euler(0f, -Mathf.Atan2(p.x, p.z) * Mathf.Rad2Deg, 0f);
            }
        }

        private void DropHookModel()
        {
            _hookModelPending = null;
            if (_hookModel != null)
                Object.Destroy(_hookModel);
            _hookModel = null;
        }

        /// <summary>Puts the factory's model on once it has loaded (the built bait stays meanwhile, and if it is missing).</summary>
        private void TakeModel()
        {
            if (_modelPending == null || !ModelLibrary.Settled(_modelPending))
                return;
            string id = _modelPending;
            _modelPending = null;
            var go = ModelLibrary.Spawn(id, _hook);
            if (go == null)
                return;
            foreach (var r in go.GetComponentsInChildren<Renderer>(true))
                r.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
            var meta = ModelLibrary.Json(id);
            _modelHookLength = meta != null ? JsonUtility.FromJson<BaitMeta>(meta).hook_length_mm * 0.001f : 0f;
            // the model's origin is the eye (where the line is tied), its shank down -Y like the built hook
            Face(go.transform);
            // the bait model was made on a hook of its own (node <spec>_Hook): the hook item's model takes its place
            var own = new System.Collections.Generic.List<Renderer>();
            foreach (var r in go.GetComponentsInChildren<Renderer>(true))
                if (r.name.EndsWith("_Hook"))
                    own.Add(r);
            _modelOwnHook = own.ToArray();
            FindSeeThrough(go);
            _motion = BaitMotion.Of(go);
            _model = go;
            _baitRenderer.enabled = false;
            FitModel();
        }

        /// <summary>
        /// The model is real size on its own hook. The hook in use may be another size: the whole model is scaled towards
        /// it, but by no more than a quarter either way, so the bait stays near its real size.
        /// </summary>
        private void FitModel()
        {
            if (_hookModel != null)
                _hookModel.transform.localScale = Vector3.one / _hookLength;     // real size under the hook's scale
            // the built hook only while no factory hook shows; the bait model's own hook only without the item's
            _hookRenderer.enabled = _hookModel == null && _model == null;
            foreach (var r in _modelOwnHook)
                if (r != null)
                    r.enabled = _hookModel == null;
            if (_model == null)
                return;
            var t = _model.transform;
            t.localPosition = Vector3.zero;
            t.localScale = Vector3.one / _hookLength;
            // fitted to the item hook's wire: the model at real size, what the wire holds carried onto the item hook's
            // eye -> bend -> point line (BaitMotion.Fit), the free part following its hold point
            // (not a bait on a hair: it hangs from the bend, not on the wire)
            float k = _modelHookLength > 0f ? Mathf.Clamp(_hookLength / _modelHookLength, 0.8f, 1.25f) : 1f;
            if (_hookModel != null && _motion != null && ModelLibrary.Find(t, "HairExit") == null
                && WireOf(_hookModel.transform, t) is { } to && WireOf(t, t) is { } from
                && ModelLibrary.Find(t, "BaitHeld") is { } held)
            {
                _motion.Fit(t, from, to, t.InverseTransformPoint(held.position), SurfaceOf(_hookModel, t), k);
                _wireFitted = true;
                return;
            }
            _motion?.Fit(t, null, null, Vector3.zero);
            _wireFitted = false;
            t.localScale = Vector3.one * (k / _hookLength);
            // on another pattern the bend sits elsewhere: the bait follows the item hook's bend (in the hook's units)
            if (_hookModel != null && ModelLibrary.Find(_hookModel.transform, "BendBottom") is { } hookBend
                && ModelLibrary.Find(t, "BendBottom") is { } baitBend)
                t.localPosition = _hook.InverseTransformPoint(hookBend.position) - _hook.InverseTransformPoint(baitBend.position);
        }

        /// <summary>Up to ~800 vertices of a hook model's meshes in <paramref name="space"/>'s coordinates (the fit's
        /// measure; once per fit).</summary>
        private static Vector3[] SurfaceOf(GameObject hook, Transform space)
        {
            var pts = new System.Collections.Generic.List<Vector3>();
            var vs = new System.Collections.Generic.List<Vector3>();
            foreach (var r in hook.GetComponentsInChildren<Renderer>(true))
            {
                var mesh = r is SkinnedMeshRenderer sk ? sk.sharedMesh : r.TryGetComponent<MeshFilter>(out var mf) ? mf.sharedMesh : null;
                if (mesh is not { isReadable: true })
                    continue;
                vs.Clear();
                mesh.GetVertices(vs);
                var m = space.worldToLocalMatrix * r.transform.localToWorldMatrix;
                int step = Mathf.Max(1, vs.Count / 800);
                for (int i = 0; i < vs.Count; i += step)
                    pts.Add(m.MultiplyPoint3x4(vs[i]));
            }
            return pts.ToArray();
        }

        /// <summary>The wire line eye -> bend bottom -> point of a hook (its nodes under <paramref name="hook"/>) in
        /// <paramref name="space"/>'s coordinates; null when a node is missing.</summary>
        private static Vector3[]? WireOf(Transform hook, Transform space)
        {
            var w = new Vector3[3];
            string[] names = { "LineAttach", "BendBottom", "PointTip" };
            for (int i = 0; i < 3; i++)
            {
                if (ModelLibrary.Find(hook, names[i]) is not { } n)
                    return null;
                w[i] = space.InverseTransformPoint(n.position);
            }
            return w;
        }

        /// <summary>Records the model's renderers with transparent materials and their opaque stand-ins.</summary>
        private void FindSeeThrough(GameObject go)
        {
            var rs = new System.Collections.Generic.List<Renderer>();
            var air = new System.Collections.Generic.List<Material[]>();
            var wet = new System.Collections.Generic.List<Material[]>();
            foreach (var r in go.GetComponentsInChildren<Renderer>(true))
            {
                var mats = r.sharedMaterials;
                Material? solid = null;
                bool any = false;
                foreach (var m in mats)
                {
                    if (m == null)
                        continue;
                    if (m.renderQueue > (int)UnityEngine.Rendering.RenderQueue.GeometryLast)
                        any = true;
                    else
                        solid ??= m;
                }
                if (!any || solid == null)
                    continue;
                var w = (Material[])mats.Clone();
                for (int i = 0; i < w.Length; i++)
                    if (w[i] != null && w[i].renderQueue > (int)UnityEngine.Rendering.RenderQueue.GeometryLast)
                        w[i] = solid;
                rs.Add(r);
                air.Add(mats);
                wet.Add(w);
            }
            _seeThrough = rs.ToArray();
            _seeThroughAir = air.ToArray();
            _seeThroughWet = wet.ToArray();
            _seeThroughWetNow = false;
        }

        /// <summary>The see-through parts as made in the air, opaque under the water (only on a change).</summary>
        private void WetSeeThrough(bool wet)
        {
            if (wet == _seeThroughWetNow || _seeThrough.Length == 0)
                return;
            _seeThroughWetNow = wet;
            for (int i = 0; i < _seeThrough.Length; i++)
                if (_seeThrough[i] != null)
                    _seeThrough[i].sharedMaterials = wet ? _seeThroughWet[i] : _seeThroughAir[i];
        }

        /// <summary>The bait model's see-through parts are drawn opaque now (under the water), for the smoke test.</summary>
        public bool SeeThroughOpaque => _seeThroughWetNow;

        /// <summary>How many of the bait model's renderers have see-through parts.</summary>
        public int SeeThroughParts => _seeThrough.Length;

        private void DropModel()
        {
            _modelPending = null;
            _motion?.Release();
            if (_model != null)
                Object.Destroy(_model);
            _model = null;
            _motion = null;
            _wireFitted = false;
            _modelOwnHook = System.Array.Empty<Renderer>();
            _seeThrough = System.Array.Empty<Renderer>();
            _seeThroughAir = _seeThroughWet = System.Array.Empty<Material[]>();
            _seeThroughWetNow = false;
            _baitRenderer.enabled = true;
            FitModel();
        }

        /// <summary>The bait on the bend of the hook, in the hook's units (its length = 1).</summary>
        private static Mesh BaitMesh(string id)
        {
            var k = new MeshKit();
            var at = new Vector3(0f, -0.78f, 0.2f);
            switch (id)
            {
                case "worm":
                case "rosowka":
                {
                    // a worm threaded on the shank, its ends hanging below the bend
                    var red = Col.Lin(.68f, .22f, .135f);
                    var band = Col.Lin(.84f, .40f, .25f);
                    Vector3[] body = { new(0f, -.1f, 0f), new(.05f, -.5f, .02f), new(0f, -.9f, .2f),
                        new(-.18f, -1.17f, .32f), new(-.32f, -1.46f, .34f), new(-.26f, -1.72f, .23f),
                        new(.02f, -1.95f, .14f), new(.19f, -2.22f, .16f), new(.13f, -2.45f, .25f) };
                    float r = id == "rosowka" ? .148f : .115f;
                    for (int i = 1; i < body.Length; i++)
                    {
                        var tint = i == 4 ? band : red;
                        float tail = i == body.Length - 1 ? .35f : .95f;
                        k.Tube(body[i - 1], body[i], r, r * tail, 10, tint, tint * .88f, i == body.Length - 1);
                    }
                    break;
                }
                case "maggot":
                case "ochotka":
                case "pedrak":
                {
                    // two or three maggots (bloodworms red, a grub cream and fat) hooked through the end
                    var colour = id == "ochotka" ? Col.Lin(0.55f, 0.06f, 0.05f) : Col.Lin(0.88f, 0.84f, 0.7f);
                    float size = id == "pedrak" ? 0.32f : id == "ochotka" ? 0.07f : 0.13f;
                    int n = id == "pedrak" ? 1 : id == "ochotka" ? 4 : 2;
                    for (int i = 0; i < n; i++)
                    {
                        float a = (i - (n - 1) * 0.5f) * 0.9f;
                        var dir = new Vector3(Mathf.Sin(a), -Mathf.Cos(a), 0.1f);
                        k.Blob(at + dir * size * 1.6f, new Vector3(size, size * 2.6f, size), 11 + i, 0.05f, colour, colour * 0.8f, true, 2);
                    }
                    break;
                }
                case "corn":
                case "groch":
                case "boilie":
                case "kulka_czosnkowa":
                case "kulka_plywajaca":
                case "konopie":
                case "kasza":
                {
                    var colour = id switch
                    {
                        "corn" => Col.Lin(0.95f, 0.75f, 0.12f),
                        "groch" => Col.Lin(0.6f, 0.65f, 0.25f),
                        "konopie" => Col.Lin(0.28f, 0.24f, 0.18f),
                        "kasza" => Col.Lin(0.85f, 0.8f, 0.6f),
                        _ => Col.Lin(0.7f, 0.5f, 0.3f),
                    };
                    float size = id is "boilie" or "kulka_czosnkowa" or "kulka_plywajaca" ? 0.42f : id is "konopie" or "kasza" ? 0.12f : 0.2f;
                    k.Blob(at, Vector3.one * size, 5, 0.1f, colour, colour * 0.85f, true, 2);
                    break;
                }
                default:
                {
                    // bread, paste and the rest: a soft pale lump moulded round the hook
                    var colour = id == "ciasto" ? Col.Lin(0.85f, 0.75f, 0.5f) : Col.Lin(0.9f, 0.88f, 0.82f);
                    k.Blob(at, new Vector3(0.3f, 0.36f, 0.3f), 7, 0.35f, colour, colour * 0.8f, true, 2);
                    break;
                }
            }
            return k.ToMesh("Bait " + id);
        }

        /// <summary>Hides the rig (the float out of the water, another method).</summary>
        public void Hide()
        {
            if (_root.gameObject.activeSelf)
                _root.gameObject.SetActive(false);
            _live = false;
        }

        /// <summary>
        /// One frame of the rig hanging from the float's eye <paramref name="eye"/>: the shot sinks the hook until the
        /// length <paramref name="depth"/> is taut; water drags the hook's motion (it lags behind a drawn float), the
        /// bottom stops it. <paramref name="fish"/> = the fish's mouth in the fight (the line then runs straight to it).
        /// </summary>
        public void Step(float dt, Vector3 eye, float depth, Vector3? fish, bool hanging = false, bool shot = true, Camera? view = null)
        {
            if (!_root.gameObject.activeSelf)
                _root.gameObject.SetActive(true);
            TakeHookModel();
            TakeModel();
            dt = Mathf.Min(dt, 0.05f);
            if (!_live)
            {
                _hookAt = hanging ? eye + Vector3.down * depth : eye;
                _hookVel = Vector3.zero;
                _live = true;
            }
            if (fish is { } mouth)
            {
                // the fish holds the hook: the rig runs taut from the float to its mouth
                _hookAt = mouth;
                _hookVel = Vector3.zero;
                OnBottom = false;
                _motion?.Tick(Time.time, 0f, false);
                _hook.gameObject.SetActive(false);
            }
            else
            {
                _hook.gameObject.SetActive(true);
                float water = Waves.HeightAt(_hookAt.x, _hookAt.z, Time.time);
                bool wet = _hookAt.y < water;
                WetSeeThrough(wet);
                _motion?.Tick(Time.time, Liveliness, wet);
                // gravity on the shot and hook (in the water less its buoyancy) against a quadratic drag: about
                // a third of a metre a second sinking in the water, the swing of a pendulum in the air
                var g = wet ? new Vector3(0f, -4f, 0f) : new Vector3(0f, -9.81f, 0f);
                float drag = wet ? 28f : hanging ? 1.5f : 0.6f;
                // (the drag taken implicitly: a fast-drawn float never makes it overshoot)
                _hookVel = (_hookVel + g * dt) / (1f + dt * (drag * _hookVel.magnitude + (wet ? 3f : 0.2f)));
                var next = _hookAt + _hookVel * dt;
                // the line from the float's eye: never longer than the depth setting (it pulls the hook along)
                var from = next - eye;
                if (hanging && !wet)
                    next = eye + Vector3.RotateTowards(Vector3.down, from.normalized, 1.15f, 0f) * depth;
                else if (from.magnitude > depth)
                    next = eye + from.normalized * depth;
                float bottom = _bottomY(next.x, next.z) + 0.003f;
                OnBottom = next.y <= bottom;
                if (OnBottom)
                    next.y = bottom;
                _hookVel = (next - _hookAt) / Mathf.Max(dt, 1e-4f);
                if (hanging)
                    _hookVel = Vector3.ClampMagnitude(_hookVel, 5f) / (1f + 2.2f * dt);
                if (OnBottom)
                    _hookVel *= 0.5f;           // the bed holds it
                _hookAt = next;
            }
            // the shot along the line: the bulk two thirds down, the dropper a hand above the hook
            var leader = _hookAt - eye;
            float length = leader.magnitude;
            var dir = length > 1e-4f ? leader / length : Vector3.down;
            float bulk = Mathf.Min(length * 0.62f, Mathf.Max(length - 0.45f, length * 0.4f));
            float dropper = Mathf.Max(length - 0.14f, bulk + 0.02f);
            if (dropper >= length)
                dropper = length * 0.85f;
            _pts[0] = eye;
            _pts[1] = eye + dir * bulk;
            _pts[2] = eye + dir * dropper;
            _pts[3] = _hookAt;
            var turn = Quaternion.LookRotation(dir, Mathf.Abs(dir.y) > 0.95f ? Vector3.forward : Vector3.up);
            if (_shotBulk.gameObject.activeSelf != shot) _shotBulk.gameObject.SetActive(shot);
            if (_shotDropper.gameObject.activeSelf != shot) _shotDropper.gameObject.SetActive(shot);
            _shotBulk.SetPositionAndRotation(_pts[1], turn);
            _shotDropper.SetPositionAndRotation(_pts[2], turn);
            // the hook hangs from its eye along the line, the point turned up towards the float
            // Like the float antenna, keep a small silhouette readable in
            // the hand. This changes neither the line nor underwater sizes.
            float size = _hookLength;
            if (hanging && view != null)
            {
                float z = Vector3.Dot(_hookAt - view.transform.position, view.transform.forward);
                float pixel = 2f * z * Mathf.Tan(view.fieldOfView * Mathf.Deg2Rad * .5f) / Mathf.Max(1, view.scaledPixelHeight);
                size = Mathf.Clamp(12f * pixel, _hookLength, Mathf.Max(_hookLength, .064f));
            }
            _hook.localScale = Vector3.one * size;
            _hook.SetPositionAndRotation(_hookAt, Quaternion.FromToRotation(Vector3.down, dir));
            _line.SetPositions(_pts, _pts.Length);
        }
    }
}

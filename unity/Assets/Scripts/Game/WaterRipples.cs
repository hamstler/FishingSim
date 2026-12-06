using System.Collections.Generic;
using UnityEngine;

namespace FishingSim.Game
{
    /// <summary>
    /// Dynamic ripples on the lake: the 2D wave equation (Hidden/FS/RippleSim) on a 32 m square of water a little ahead of
    /// the camera (512 px on High and Ultra, 384 Medium, 256 Low, off on the lowest quality), stepped at 60 Hz and moved
    /// with the camera in whole texels. Water.shader reads the height in its vertices and the slope in its normals
    /// (Waves.cginc ripple_height / ripple_slope). What disturbs the water: <see cref="Splash"/> (a one-off: the cast
    /// landing, a rise, an oar's catch), <see cref="Stir"/> (a continuous push this frame: the boat's hull and oars) and
    /// <see cref="Track"/>ed bodies (the float and the lure, the hooked fish): each makes rings as it moves through the
    /// surface layer, and a splash where it enters the water from the air. Visual only: nothing in the game reads it
    /// back (the float and the boat ride the wind waves of <see cref="Waves"/>).
    /// </summary>
    [DefaultExecutionOrder(1000)]
    public sealed class WaterRipples : MonoBehaviour
    {
        public const float Size = 32f;
        private const float StepDt = 1f / 60f, WaveSpeed = 0.7f, DampPerStep = 0.9965f;
        private const int MaxSources = 24, MaxSteps = 3;
        /// <summary>All disturbances times this (the rings were lost in the chop at their physical size).</summary>
        private const float Gain = 4f;

        private static WaterRipples? _instance;
        private static readonly List<Vector4> Pending = new(), Stirs = new();
        private static readonly List<Body> Bodies = new();

        private sealed class Body
        {
            public Transform T = null!;
            public float Radius, Gain, Reach;
            public bool Splashes;
            public Vector3 Last;
            public float LastRel;
            public bool Seen;
        }

        private Material? _mat;
        private RenderTexture? _a, _b;
        private int _res;
        private Vector2 _origin;
        private bool _hasOrigin;
        private float _acc;
        private readonly Vector4[] _sources = new Vector4[MaxSources];
        private readonly List<Vector4> _frame = new();

        private static readonly int TexId = Shader.PropertyToID("_RippleTex"), RectId = Shader.PropertyToID("_RippleRect"),
            TexelId = Shader.PropertyToID("_SimTexel"), ShiftId = Shader.PropertyToID("_SimShift"),
            SimRectId = Shader.PropertyToID("_SimRect"), CourantId = Shader.PropertyToID("_Courant2"),
            DampId = Shader.PropertyToID("_Damp"), SourcesId = Shader.PropertyToID("_Sources"), CountId = Shader.PropertyToID("_SourceCount");

        /// <summary>Makes the simulation once (WorldView.MakeWater) and clears it on a new map.</summary>
        public static void Ensure()
        {
            if (_instance == null)
            {
                var go = new GameObject("WaterRipples");
                DontDestroyOnLoad(go);
                _instance = go.AddComponent<WaterRipples>();
            }
            _instance.Clear();
        }

        /// <summary>The resolution for the quality setting (0 = off).</summary>
        public static int ResolutionFor(int quality) => quality switch { <= 0 => 0, 1 => 256, 2 => 384, _ => 512 };

        public static bool Running => _instance != null && _instance._res > 0;

        /// <summary>The smoke test: keep simulating but draw the water without the ripples (before/after shots).</summary>
        public static bool HiddenForShot { get; set; }

        /// <summary>The smoke test: no simulation at all (to time what it costs).</summary>
        public static bool Disabled { get; set; }

        /// <summary>A one-off splash: the water at (x, z) pushed down by `depth` metres over `radius`.</summary>
        public static void Splash(Vector3 at, float radius, float depth)
        {
            if (Pending.Count < 16)
                Pending.Add(new Vector4(at.x, at.z, Mathf.Max(radius, 0.05f), depth));
        }

        /// <summary>A push this frame: `perSecond` metres a second of depression while it lasts (the hull, an oar).</summary>
        public static void Stir(Vector3 at, float radius, float perSecond)
        {
            if (Stirs.Count < 12)
                Stirs.Add(new Vector4(at.x, at.z, Mathf.Max(radius, 0.05f), perSecond));
        }

        /// <summary>
        /// Follows a body: while it is within `reach` metres of the surface its motion through the water (relative to the
        /// wind waves) disturbs it with `gain` metres of depression per metre moved; entering from the air splashes.
        /// </summary>
        public static void Track(Transform t, float radius, float gain, float reach = 0.25f, bool splashes = true)
        {
            foreach (var b in Bodies)
                if (b.T == t)
                    return;
            Bodies.Add(new Body { T = t, Radius = radius, Gain = gain, Reach = reach, Splashes = splashes });
        }

        private void Clear()
        {
            _hasOrigin = false;
            _acc = 0f;
            _frame.Clear();
            Pending.Clear();
            Stirs.Clear();
            foreach (var b in Bodies)
                b.Seen = false;
            if (_a != null)
            {
                Blank(_a);
                Blank(_b!);
            }
        }

        private static void Blank(RenderTexture rt)
        {
            var keep = RenderTexture.active;
            RenderTexture.active = rt;
            GL.Clear(false, true, Color.clear);
            RenderTexture.active = keep;
        }

        private void Release()
        {
            if (_a != null) { _a.Release(); Destroy(_a); }
            if (_b != null) { _b.Release(); Destroy(_b); }
            _a = _b = null;
            _res = 0;
        }

        private void OnDestroy() => Release();

        private void Off()
        {
            Shader.SetGlobalVector(RectId, new Vector4(0f, 0f, 1f, 0f));
            Pending.Clear();
            Stirs.Clear();
        }

        private void LateUpdate()
        {
            var cam = Camera.main;
            int res = ResolutionFor(Settings.Quality);
            if (res != _res)
            {
                Release();
                if (res > 0)
                {
                    _a = Make(res);
                    _b = Make(res);
                    _res = res;
                    _hasOrigin = false;
                }
            }
            if (_res == 0 || cam == null || Disabled)
            {
                Off();
                return;
            }
            _mat ??= new Material(Materials.Find("Hidden/FS/RippleSim")) { name = "RippleSim" };
            float dt = Mathf.Min(Time.deltaTime, 0.1f);
            Bodies.RemoveAll(b => b.T == null);

            // where the square lies: centred a little ahead of the camera, snapped to its texels
            float texel = Size / _res;
            var fwd = cam.transform.forward;
            var flat = new Vector2(fwd.x, fwd.z);
            flat = flat.sqrMagnitude > 1e-4f ? flat.normalized : Vector2.zero;
            var centre = new Vector2(cam.transform.position.x, cam.transform.position.z) + flat * (Size * 0.3f);
            var origin = new Vector2(Mathf.Round((centre.x - Size * 0.5f) / texel) * texel, Mathf.Round((centre.y - Size * 0.5f) / texel) * texel);
            if (!_hasOrigin)
            {
                _origin = origin;
                _hasOrigin = true;
            }

            // this frame's disturbances, as metres of depression (kept until a step takes them: frames faster than
            // the 60 Hz steps would lose them)
            foreach (var s in Stirs)
                Add(new Vector4(s.x, s.y, s.z, s.w * dt));
            Stirs.Clear();
            foreach (var b in Bodies)
                Follow(b, dt);

            _acc += dt;
            int steps = Mathf.Min(Mathf.FloorToInt(_acc / StepDt), MaxSteps);
            _acc = Mathf.Min(_acc - steps * StepDt, StepDt);
            float c = WaveSpeed * StepDt / texel;
            _mat.SetVector(TexelId, new Vector4(1f / _res, _res, texel, 0f));
            _mat.SetFloat(CourantId, c * c);
            _mat.SetFloat(DampId, DampPerStep);
            for (int step = 0; step < steps; step++)
            {
                var shift = step == 0 ? (origin - _origin) / Size : Vector2.zero;
                if (shift.sqrMagnitude > 0.25f)
                {
                    // jumped far (a new place, a teleport): start calm
                    Blank(_a!);
                    shift = Vector2.zero;
                }
                int n = 0;
                if (step == 0)
                {
                    foreach (var p in Pending)
                        if (n < MaxSources)
                            _sources[n++] = p;
                    Pending.Clear();
                }
                // continuous pushes spread over this frame's steps
                foreach (var f in _frame)
                    if (n < MaxSources)
                        _sources[n++] = new Vector4(f.x, f.y, f.z, f.w / steps);
                for (int k = 0; k < n; k++)
                {
                    // no narrower than the texels (a 6 cm float fell between them): the same volume, wider
                    var q = _sources[k];
                    float r = Mathf.Max(q.z, texel * 1.3f);
                    _sources[k] = new Vector4(q.x, q.y, r, Gain * q.w * (q.z / r) * (q.z / r));
                }
                for (int k = n; k < MaxSources; k++)
                    _sources[k] = Vector4.zero;
                _mat.SetVector(ShiftId, shift);
                _mat.SetVector(SimRectId, new Vector4(origin.x, origin.y, Size, 0f));
                _mat.SetVectorArray(SourcesId, _sources);
                _mat.SetInt(CountId, n);
                Graphics.Blit(_a, _b, _mat);
                (_a, _b) = (_b, _a);
                _origin = origin;
            }
            if (steps > 0)
                _frame.Clear();
            Shader.SetGlobalTexture(TexId, _a);
            Shader.SetGlobalVector(RectId, new Vector4(_origin.x, _origin.y, Size, HiddenForShot ? 0f : 1f));
        }

        /// <summary>Adds a push to the frame's list, merging it into one nearby when the list is full.</summary>
        private void Add(Vector4 s)
        {
            if (_frame.Count < MaxSources - 8)
            {
                _frame.Add(s);
                return;
            }
            int best = 0;
            float bestD = float.MaxValue;
            for (int i = 0; i < _frame.Count; i++)
            {
                float d = new Vector2(_frame[i].x - s.x, _frame[i].y - s.y).sqrMagnitude;
                if (d < bestD) { bestD = d; best = i; }
            }
            var m = _frame[best];
            _frame[best] = new Vector4((m.x + s.x) * 0.5f, (m.y + s.y) * 0.5f, Mathf.Max(m.z, s.z), m.w + s.w);
        }

        private void Follow(Body b, float dt)
        {
            var t = b.T;
            if (!t.gameObject.activeInHierarchy)
            {
                b.Seen = false;
                return;
            }
            var p = t.position;
            float surface = Waves.HeightAt(p.x, p.z);
            float rel = p.y - surface;
            if (!b.Seen || dt <= 0f || (p - b.Last).sqrMagnitude > 4f)
            {
                b.Seen = true;
                b.Last = p;
                b.LastRel = rel;
                return;
            }
            float moved = new Vector2(p.x - b.Last.x, p.z - b.Last.z).magnitude;
            float vertical = Mathf.Abs(rel - b.LastRel);
            // entering the water from the air: a splash by the speed it came in at
            if (b.Splashes && b.LastRel > 0.03f && rel <= 0.03f)
            {
                float speed = (b.LastRel - rel) / dt;
                if (speed > 0.8f)
                    Splash(new Vector3(p.x, 0f, p.z), b.Radius * 2.5f, Mathf.Min(0.0025f * speed, 0.03f));
            }
            // in the surface layer: rings as it moves (more for bobbing than for sliding along)
            float near = rel > b.Radius ? 0f : 1f - Mathf.Clamp01(-rel / Mathf.Max(b.Reach, 0.01f));
            if (near > 0f)
            {
                float amount = b.Gain * near * (moved * 0.5f + vertical * 1.5f);
                if (amount > 1e-6f)
                    Add(new Vector4(p.x, p.z, b.Radius, amount));
            }
            b.Last = p;
            b.LastRel = rel;
        }

        /// <summary>The smoke test: the largest height (m) and slope in the simulation now, and where the square lies.</summary>
        public static (float Height, float Slope, Vector2 Origin) Stats()
        {
            if (_instance == null || _instance._a == null)
                return (0f, 0f, Vector2.zero);
            var rt = _instance._a;
            var tex = new Texture2D(rt.width, rt.height, TextureFormat.RGBAFloat, false, true);
            var keep = RenderTexture.active;
            RenderTexture.active = rt;
            tex.ReadPixels(new Rect(0, 0, rt.width, rt.height), 0, 0);
            RenderTexture.active = keep;
            float h = 0f, sl = 0f;
            foreach (var c in tex.GetPixels())
            {
                h = Mathf.Max(h, Mathf.Abs(c.r));
                sl = Mathf.Max(sl, Mathf.Sqrt(c.b * c.b + c.a * c.a));
            }
            Destroy(tex);
            return (h, sl, _instance._origin);
        }

        private static RenderTexture Make(int res)
        {
            var rt = new RenderTexture(res, res, 0, RenderTextureFormat.ARGBFloat, RenderTextureReadWrite.Linear)
            {
                name = "Ripples", wrapMode = TextureWrapMode.Clamp, filterMode = FilterMode.Bilinear,
                useMipMap = true, autoGenerateMips = true,
            };
            rt.Create();
            Blank(rt);
            return rt;
        }
    }
}

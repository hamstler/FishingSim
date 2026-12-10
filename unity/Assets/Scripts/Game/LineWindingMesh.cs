using FishingSim.Data;
using UnityEngine;

namespace FishingSim.Game
{
    /// <summary>
    /// The line wound on an empty spool (Project Precision, generator V0.2): a mesh of revolution built at run time from
    /// the spool's winding parameters (the reel's JSON "winding" block written by tools/equipment_factory/cad), never
    /// part of the spool model. Fill = line on the spool / LineCapacity, 0..1; at 0 the renderer is off (the bare metal
    /// core shows). Radius follows the volume law of Core.Physics.SpoolCapacity: rho(f) = sqrt(r^2 + f (R^2 - r^2)).
    /// The turns end in rounded shoulders short of the lips; the core's taper is followed underneath.
    /// Topology is fixed at Init; a fill change only rewrites the vertex positions (no allocation per frame).
    /// Put it under the spool's pivot (it oscillates and turns with the spool). Axis = the spool axis in that pivot's
    /// local space: the generator's +Y (towards the rod tip) arrives in Unity through glTF and glTFast as local -Z.
    /// V0.3: the mesh is built along its own local +Y and the component turns its transform onto Axis, because the
    /// FS/Tackle wound-line pattern (mode 10) reads the turns round object +Y. SetLine(line, metres) takes the
    /// equipped LineData: the fill is metres / capacity for that diameter, the material is the line's kind (mono,
    /// braid, fluoro), colour and diameter (the turns' pitch). Hundreds of metres are never geometry: only the
    /// wound body's outer radius moves, the turns are the shader's.
    /// </summary>
    public sealed class LineWindingMesh : MonoBehaviour
    {
        [Header("Winding (metres, in the spool pivot's frame)")]
        [Tooltip("Radius of the bare core at the winding's rear end.")]
        public float CoreRadius = 0.018f;
        [Tooltip("The core's radius loss towards the front end (a slight taper).")]
        public float WindingTaper = 0.00035f;
        [Tooltip("Largest wound radius (the front lip's radius less its clearance).")]
        public float MaxWindingRadius = 0.023f;
        [Tooltip("Where the turns start and end along the axis.")]
        public float StartAlong = 0.0249f, EndAlong = 0.0393f;
        public Vector3 Axis = Vector3.back;
        [Range(0f, 1f)] public float Fill;

        [Header("Mesh")]
        [Range(16, 256)] public int Segments = 96;
        [Range(8, 128)] public int AxialSteps = 48;

        private Mesh _mesh = null!;
        private MeshRenderer _renderer = null!;
        private Vector3[] _verts = null!;
        private float _builtFill = -1f;

        /// <summary>The wound line's outer radius (metres) at this fill.</summary>
        public float WoundRadius(float fill)
        {
            float r = CoreRadius - WindingTaper * 0.5f;
            float f = Mathf.Clamp01(fill);
            return Mathf.Sqrt(r * r + f * (MaxWindingRadius * MaxWindingRadius - r * r));
        }

        /// <summary>Metres of line of diameter <paramref name="diameterMm"/> this spool holds (packing 0.85, as in the game).</summary>
        public float CapacityMetres(float diameterMm)
        {
            float r = (CoreRadius - WindingTaper * 0.5f) * 1000f, R = MaxWindingRadius * 1000f;
            float w = (EndAlong - StartAlong) * 1000f;
            float volume = Mathf.PI * (R * R - r * r) * w * 0.85f;
            return volume / (Mathf.PI * diameterMm * diameterMm * 0.25f) / 1000f;
        }

        public void SetFill(float fill)
        {
            Fill = Mathf.Clamp01(fill);
            Rebuild();
        }

        /// <summary>Metres of line on the spool (clamped to this spool's capacity for that line).</summary>
        public float Metres { get; private set; }

        /// <summary>Winds <paramref name="metresOnSpool"/> of <paramref name="line"/> (its diameter sets the capacity,
        /// its kind and colour the material). Only the vertex positions change when the metres change.</summary>
        public void SetLine(LineData? line, float metresOnSpool)
        {
            Init();
            float d = Mathf.Max(line?.Diameter ?? 0.25f, 0.04f);
            float cap = CapacityMetres(d);
            Metres = Mathf.Clamp(metresOnSpool, 0f, cap);
            if (!ReferenceEquals(line, _line) || _renderer.sharedMaterial == null)
            {
                _line = line;
                _renderer.sharedMaterial = Fishing.SpoolMaterial(line);
                _renderer.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
            }
            SetFill(cap > 0f ? Metres / cap : 0f);
        }

        /// <summary>Changes only the metres (line paid out or reeled in): no new mesh, no new material.</summary>
        public void SetMetres(float metresOnSpool) => SetLine(_line, metresOnSpool);

        private LineData? _line;

        private void Awake() => Init();

        private void Init()
        {
            if (_mesh != null)
                return;
            _mesh = new Mesh { name = "LineWinding" };
            _mesh.MarkDynamic();
            if (!TryGetComponent<MeshFilter>(out var filter))
                filter = gameObject.AddComponent<MeshFilter>();
            if (!TryGetComponent(out _renderer))
                _renderer = gameObject.AddComponent<MeshRenderer>();
            filter.sharedMesh = _mesh;
            int ring = AxialSteps * 2;                 // the top run and the core run back
            _verts = new Vector3[Segments * ring];
            var tris = new int[Segments * ring * 6];
            int t = 0;
            for (int k = 0; k < Segments; k++)
            {
                int k2 = (k + 1) % Segments;
                for (int i = 0; i < ring; i++)
                {
                    int i2 = (i + 1) % ring;
                    int a = k * ring + i, b = k * ring + i2, c = k2 * ring + i, d = k2 * ring + i2;
                    tris[t++] = a; tris[t++] = b; tris[t++] = c;
                    tris[t++] = b; tris[t++] = d; tris[t++] = c;
                }
            }
            _mesh.vertices = _verts;
            _mesh.triangles = tris;
            Rebuild();
        }

        private void LateUpdate()
        {
            if (Mathf.Abs(Fill - _builtFill) > 0.002f)
                Rebuild();
        }

        private void Rebuild()
        {
            if (_mesh == null)
                return;
            _builtFill = Fill;
            // built in the mesh's own frame: +Y along the spool axis, the transform turned onto Axis (set here, so an
            // Axis changed after Awake applies too)
            transform.localRotation = Quaternion.FromToRotation(Vector3.up, Axis.sqrMagnitude > 0f ? Axis.normalized : Vector3.back);
            bool visible = Fill > 0.0005f;
            _renderer.enabled = visible;
            if (!visible)
                return;
            Vector3 ax = Vector3.up, u = Vector3.right, v = Vector3.forward;
            float rw = WoundRadius(Fill);
            float core0 = CoreRadius, core1 = CoreRadius - WindingTaper;
            float depth = rw - (core0 + core1) * 0.5f;
            float shoulder = Mathf.Clamp(depth * 0.45f, 0.00015f, 0.0012f);
            int ring = AxialSteps * 2;
            for (int k = 0; k < Segments; k++)
            {
                float a = 2f * Mathf.PI * k / Segments;
                Vector3 radial = u * Mathf.Cos(a) + v * Mathf.Sin(a);
                for (int i = 0; i < ring; i++)
                {
                    bool top = i < AxialSteps;
                    int j = top ? i : ring - 1 - i;
                    float s = (float)j / (AxialSteps - 1);
                    float along = Mathf.Lerp(StartAlong, EndAlong, s);
                    float core = Mathf.Lerp(core0, core1, s);
                    float r;
                    if (top)
                    {
                        float e = Mathf.Min(along - StartAlong, EndAlong - along);
                        float drop = e >= shoulder ? 0f : shoulder - Mathf.Sqrt(Mathf.Max(0f, shoulder * shoulder - (shoulder - e) * (shoulder - e)));
                        r = Mathf.Max(core + 0.00002f, rw - drop);
                    }
                    else
                        r = core + 0.00001f;
                    _verts[k * ring + i] = ax * along + radial * r;
                }
            }
            _mesh.SetVertices(_verts);
            _mesh.RecalculateNormals();
            _mesh.RecalculateBounds();
        }
    }
}

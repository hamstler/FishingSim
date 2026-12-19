using System.Collections.Generic;
using UnityEngine;

namespace FishingSim.Game
{
    /// <summary>
    /// The fishing line drawn as a ribbon of shaders/FishingLine (Godot: FishingRod.UpdateLine's DrawStrip): each point
    /// twice, the line's tangent in the normal, the side in the UV; the shader turns it to the camera and widens it to the
    /// line's diameter or about a pixel, whichever is wider. Buffers are made once (no allocation per frame).
    /// </summary>
    public sealed class LineRibbon : MonoBehaviour
    {
        private Mesh _mesh = null!, _twinMesh = null!;
        private MeshRenderer _renderer = null!, _twinRenderer = null!;
        private Material _material = null!;
        private Vector3[] _verts = null!, _normals = null!, _pts = null!, _warped = null!;
        private Vector2[] _uv = null!;
        private Color[] _colors = null!;
        private int _capacity, _count;
        private Color _color = Color.white;
        private static readonly int DiameterId = Shader.PropertyToID("_Diameter");
        private static readonly int BandsId = Shader.PropertyToID("_Bands");
        private static readonly int BandColorId = Shader.PropertyToID("_BandColor");

        public static LineRibbon Create(string name, int capacity)
        {
            var go = new GameObject(name);
            var r = go.AddComponent<LineRibbon>();
            r.Init(capacity);
            return r;
        }

        private void Init(int capacity)
        {
            _capacity = capacity;
            _pts = new Vector3[capacity];
            _warped = new Vector3[capacity];
            _verts = new Vector3[capacity * 2];
            _normals = new Vector3[capacity * 2];
            _uv = new Vector2[capacity * 2];
            _colors = new Color[capacity * 2];
            var tris = new int[(capacity - 1) * 6];
            for (int i = 0; i < capacity - 1; i++)
            {
                int a = i * 2;
                tris[i * 6] = a; tris[i * 6 + 1] = a + 1; tris[i * 6 + 2] = a + 2;
                tris[i * 6 + 3] = a + 1; tris[i * 6 + 4] = a + 3; tris[i * 6 + 5] = a + 2;
            }
            for (int i = 0; i < capacity; i++)
            {
                _uv[i * 2] = new Vector2(-1f, 0f);
                _uv[i * 2 + 1] = new Vector2(1f, 0f);
            }
            _material = HdLook.Ready(new Material(Materials.Find("FS/FishingLine")) { name = "FishingLine" });
            _mesh = MakeMesh(gameObject, gameObject.name, tris, out _renderer);
            // the twin: the line as the other cameras' body holds it (Warp). HDRP calls beginCameraRendering for every
            // camera of a frame (the water's planar reflection's too) before it draws any of them, so one mesh rewritten
            // per camera was drawn by all of them as the last camera left it (version 0.22: in first person the line ran
            // from the world body's rod, high over the visible one). Which renderer a camera sees is decided at its
            // culling, right after its own beginCameraRendering, so two meshes shown per camera hold.
            var twin = new GameObject(gameObject.name + "Twin");
            twin.transform.SetParent(transform, false);
            _twinMesh = MakeMesh(twin, twin.name, tris, out _twinRenderer);
            _twinRenderer.enabled = false;
        }

        private Mesh MakeMesh(GameObject go, string name, int[] tris, out MeshRenderer renderer)
        {
            var mesh = new Mesh { name = name };
            mesh.MarkDynamic();
            mesh.vertices = _verts;
            mesh.normals = _normals;
            mesh.uv = _uv;
            mesh.colors = _colors;
            mesh.triangles = tris;
            go.AddComponent<MeshFilter>().sharedMesh = mesh;
            renderer = go.AddComponent<MeshRenderer>();
            renderer.sharedMaterial = _material;
            renderer.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
            renderer.receiveShadows = false;
            return mesh;
        }

        /// <summary>The line's colour (the tension tint goes in here too).</summary>
        public Color Color { get => _color; set => _color = value; }

        /// <summary>The line's diameter in metres (LineData.Diameter is in millimetres).</summary>
        public float Diameter { set => _material.SetFloat(DiameterId, value); }

        /// <summary>Braid colour bands: their length in metres (0 = one colour) and the other colour.</summary>
        public void Bands(float metres, Color other)
        {
            _material.SetFloat(BandsId, metres);
            _material.SetColor(BandColorId, other);
        }

        /// <summary>The line through <paramref name="count"/> world points.</summary>
        public void SetPositions(Vector3[] pts, int count)
        {
            count = Mathf.Clamp(count, 2, _capacity);
            System.Array.Copy(pts, _pts, count);
            _isWarped = false;
            _count = count;
            Build(pts, count, _mesh);
        }

        private bool _isWarped;

        /// <summary>
        /// The line as another camera shows it (drawn until <see cref="Unwarp"/> or the next <see cref="SetPositions"/>):
        /// every point carried by <paramref name="map"/> (the rod's frame as that camera's body holds it against the
        /// game's) and moved by <paramref name="shift"/> weighted by its share of the length, 1 at the start fading to 0 at
        /// the end (<paramref name="atStart"/>) or 0 at the start rising to 1 at the end, so the line meets that body's tip.
        /// </summary>
        public void Warp(Matrix4x4 map, Vector3 shift, bool atStart)
        {
            int count = Mathf.Clamp(_count, 2, _capacity);
            for (int i = 0; i < count; i++)
                _warped[i] = WarpedPoint(i, map, shift, atStart);
            _isWarped = true;
            Build(_warped, count, _twinMesh);
        }

        /// <summary>
        /// The line as another camera shows it through its own points (another body's rod bends its own way: the line
        /// inside it runs through that rod's guides, not the game rod's carried over rigidly).
        /// </summary>
        public void WarpTo(Vector3[] pts, int count)
        {
            count = Mathf.Clamp(count, 2, _capacity);
            System.Array.Copy(pts, _warped, count);
            _isWarped = true;
            Build(_warped, count, _twinMesh);
        }

        /// <summary>For the camera about to be culled: its own line (the player's eyes) or the warped twin (every other
        /// camera, while <see cref="Warp"/> has drawn one).</summary>
        public void ShowFor(bool own)
        {
            bool twin = !own && _isWarped;
            _renderer.enabled = !twin;
            _twinRenderer.enabled = twin;
        }

        /// <summary>Point <paramref name="i"/> as <see cref="Warp"/> draws it.</summary>
        public Vector3 WarpedPoint(int i, Matrix4x4 map, Vector3 shift, bool atStart)
        {
            int count = Mathf.Clamp(_count, 2, _capacity);
            float total = 0f, upTo = 0f;
            for (int k = 1; k < count; k++)
            {
                float d = Vector3.Distance(_pts[k], _pts[k - 1]);
                total += d;
                if (k <= i)
                    upTo += d;
            }
            float share = total > 1e-6f ? upTo / total : (atStart ? 0f : 1f);
            return map.MultiplyPoint3x4(_pts[i]) + shift * (atStart ? 1f - share : share);
        }

        /// <summary>The line through its own points again after <see cref="Warp"/>.</summary>
        public void Unwarp()
        {
            _isWarped = false;
            ShowFor(true);
        }

        private void Build(Vector3[] pts, int count, Mesh mesh)
        {
            float along = 0f;
            for (int i = 0; i < _capacity; i++)
            {
                int k = Mathf.Min(i, count - 1);
                var p = pts[k];
                var t = k < count - 1 ? pts[k + 1] - p : p - pts[k - 1];
                if (k > 0 && k < count - 1)
                    t = pts[k + 1] - pts[k - 1];
                t = t.sqrMagnitude > 1e-10f ? t.normalized : Vector3.up;
                if (i > 0 && i < count)
                    along += Vector3.Distance(pts[k], pts[k - 1]);
                _verts[i * 2] = _verts[i * 2 + 1] = p;
                _normals[i * 2] = _normals[i * 2 + 1] = t;
                _uv[i * 2].y = _uv[i * 2 + 1].y = along;
                _colors[i * 2] = _colors[i * 2 + 1] = _color;
            }
            mesh.vertices = _verts;
            mesh.normals = _normals;
            mesh.uv = _uv;
            mesh.colors = _colors;
            // world-space points: the object stays at the origin; the bounds cover the whole line
            mesh.RecalculateBounds();
        }

        public int Count => _count;

        /// <summary>The greatest distance (m) from any of <paramref name="rings"/> to the line the camera being drawn sees
        /// (the twin while it is shown): the line runs through every guide.</summary>
        public float WorstMiss(IReadOnlyList<Transform> rings, bool ownView = false)
        {
            var pts = !ownView && _twinRenderer.enabled ? _warped : _pts;
            int count = Mathf.Clamp(_count, 2, _capacity);
            float worst = 0f;
            foreach (var r in rings)
            {
                if (r == null)
                    continue;
                var p = r.position;
                float best = float.MaxValue;
                for (int i = 1; i < count; i++)
                {
                    var a = pts[i - 1];
                    var ab = pts[i] - a;
                    float u = ab.sqrMagnitude > 1e-12f ? Mathf.Clamp01(Vector3.Dot(p - a, ab) / ab.sqrMagnitude) : 0f;
                    best = Mathf.Min(best, Vector3.Distance(p, a + ab * u));
                }
                worst = Mathf.Max(worst, best);
            }
            return worst;
        }

        /// <summary>The first point of the line the camera being drawn sees (the twin while it is shown): the smoke's check
        /// that the line leaves the tip of the rod that camera shows.</summary>
        public Vector3 ShownStart => _twinRenderer.enabled ? _warped[0] : _pts[0];

        /// <summary>Whether the twin (another body's rod) is what the camera being drawn sees.</summary>
        public bool TwinShown => _twinRenderer.enabled;
    }
}

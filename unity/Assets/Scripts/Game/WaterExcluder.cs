using System.Collections.Generic;
using UnityEngine;
using UnityEngine.Rendering;

namespace FishingSim.Game
{
    /// <summary>
    /// The water kept out of the boats' hulls ("water excluder"; the user: the waves came up through the rowboat): each
    /// hull registers its frame and its outer half-width as a table over (length, height) in that frame, measured once
    /// from its own mesh (<see cref="Measure"/>); every frame the hulls' world-to-hull matrices go to the water shader
    /// (FSWater.hlsl wa_in_hull), which discards the surface wherever it lies inside a hull: below the gunwale and within
    /// the planking. The test runs on the drawn surface's own position, so it holds on any wave, heel and pitch.
    /// HDRP's transparent pass has its stencil compare fixed (the Shader Graph's forward pass) and a depth mask would need
    /// a custom pass and the hull's inside as a closed mesh; the analytic table costs one texture read per water pixel
    /// and hull and 32 KB.
    /// </summary>
    public static class WaterExcluder
    {
        /// <summary>Hulls at once (the shader's arrays are this long).</summary>
        public const int Max = 4;
        /// <summary>The table's cells along the hull and up it (FSWater.hlsl: FS_HULL_NZ / FS_HULL_NY).</summary>
        public const int NZ = 128, NY = 32;
        /// <summary>The cut stays this far inside the hull's outer skin (the planking is 2 cm and more).</summary>
        public const float Inset = 0.015f;

        /// <summary>Smoke: the old look (no exclusion) for the before/after shots.</summary>
        public static bool Disabled;

        private sealed class Hull
        {
            public Transform Frame = null!;
            public float[] Width = null!;   // NZ x NY, row-major by height
            public Vector4 Box;             // zMin, 1/zLen, yMin, 1/yLen
            public float Length, Height;
        }

        private static readonly List<Hull> Hulls = new();
        private static Texture2D? _table;
        private static readonly Matrix4x4[] ToLocal = new Matrix4x4[Max];
        private static readonly Vector4[] Boxes = new Vector4[Max];
        private static bool _hooked, _dirty;
        private static readonly int TableId = Shader.PropertyToID("_FSHullTable");
        private static readonly int ToLocalId = Shader.PropertyToID("_FSHullToLocal");
        private static readonly int BoxId = Shader.PropertyToID("_FSHullBox");
        private static readonly int CountId = Shader.PropertyToID("_FSHullCount");

        /// <summary>The registered hulls (smoke).</summary>
        public static int Count => Hulls.Count;

        /// <summary>
        /// Registers (or re-measures) the hull whose frame is <paramref name="frame"/> (x across, y up, z along) from the
        /// meshes under <paramref name="meshes"/> (or its own mesh alone: <paramref name="children"/> false, e.g. without the
        /// oars hung under it); false when they cannot be read (the water then shows in that hull).
        /// </summary>
        public static bool Set(Transform frame, Transform meshes, bool children = true)
        {
            var w = Measure(frame, meshes, children, out var box, out float length, out float height);
            int i = Hulls.FindIndex(h => h.Frame == frame);
            if (w == null)
            {
                if (i >= 0)
                    Hulls.RemoveAt(i);
                _dirty = true;
                return false;
            }
            var hull = i >= 0 ? Hulls[i] : new Hull { Frame = frame };
            hull.Width = w;
            hull.Box = box;
            hull.Length = length;
            hull.Height = height;
            if (i < 0)
            {
                if (Hulls.Count >= Max)
                {
                    Debug.LogWarning($"WaterExcluder: more than {Max} hulls, {frame.name} keeps the water");
                    return false;
                }
                Hulls.Add(hull);
            }
            _dirty = true;
            Hook();
            return true;
        }

        public static void Remove(Transform frame)
        {
            if (Hulls.RemoveAll(h => h.Frame == frame) > 0)
                _dirty = true;
        }

        /// <summary>The hull's outer half-width at (z, y) in its frame (0 = no hull there): what the shader reads.</summary>
        public static float HalfWidth(Transform frame, float z, float y)
        {
            var h = Hulls.Find(x => x.Frame == frame);
            if (h == null)
                return 0f;
            float u = (z - h.Box.x) * h.Box.y, v = (y - h.Box.z) * h.Box.w;
            if (u < 0f || u > 1f || v < 0f || v > 1f)
                return 0f;
            float fz = Mathf.Clamp(u * NZ - 0.5f, 0f, NZ - 1f), fy = Mathf.Clamp(v * NY - 0.5f, 0f, NY - 1f);
            int z0 = (int)fz, y0 = (int)fy, z1 = Mathf.Min(z0 + 1, NZ - 1), y1 = Mathf.Min(y0 + 1, NY - 1);
            float tz = fz - z0, ty = fy - y0;
            float a = Mathf.Lerp(h.Width[y0 * NZ + z0], h.Width[y0 * NZ + z1], tz);
            float b = Mathf.Lerp(h.Width[y1 * NZ + z0], h.Width[y1 * NZ + z1], tz);
            return Mathf.Lerp(a, b, ty);
        }

        /// <summary>The hull's length and height in its frame and the box's start (smoke: where to probe).</summary>
        public static bool Extent(Transform frame, out float zMin, out float length, out float yMin, out float height)
        {
            var h = Hulls.Find(x => x.Frame == frame);
            zMin = h?.Box.x ?? 0f;
            yMin = h?.Box.z ?? 0f;
            length = h?.Length ?? 0f;
            height = h?.Height ?? 0f;
            return h != null;
        }

        /// <summary>
        /// The outer half-width table: every triangle of the meshes (in the hull's frame) sampled at ~2 cm and binned by
        /// (z, y); per cell the widest |x| less <see cref="Inset"/>; empty cells between filled ones in a column
        /// interpolated, above the gunwale and below the keel 0.
        /// </summary>
        private static float[]? Measure(Transform frame, Transform meshes, bool children, out Vector4 box, out float length, out float height)
        {
            box = default;
            length = height = 0f;
            var pts = new List<Vector3>(200000);
            var verts = new List<Vector3>();
            var tris = new List<int>();
            var filters = children ? meshes.GetComponentsInChildren<MeshFilter>(false) : meshes.GetComponents<MeshFilter>();
            foreach (var mf in filters)
            {
                var mesh = mf.sharedMesh;
                if (mesh == null || !mesh.isReadable || mf.GetComponent<Renderer>() is not { enabled: true })
                    continue;
                var m = frame.worldToLocalMatrix * mf.transform.localToWorldMatrix;
                mesh.GetVertices(verts);
                for (int s = 0; s < mesh.subMeshCount; s++)
                {
                    if (mesh.GetTopology(s) != MeshTopology.Triangles)
                        continue;
                    mesh.GetTriangles(tris, s);
                    for (int t = 0; t + 2 < tris.Count; t += 3)
                    {
                        var a = m.MultiplyPoint3x4(verts[tris[t]]);
                        var b = m.MultiplyPoint3x4(verts[tris[t + 1]]);
                        var c = m.MultiplyPoint3x4(verts[tris[t + 2]]);
                        float edge = Mathf.Max((a - b).magnitude, Mathf.Max((b - c).magnitude, (c - a).magnitude));
                        int n = Mathf.Clamp(Mathf.CeilToInt(edge / 0.02f), 1, 48);
                        for (int i = 0; i <= n; i++)
                            for (int j = 0; j <= n - i; j++)
                            {
                                float u = i / (float)n, v = j / (float)n;
                                pts.Add(a + (b - a) * u + (c - a) * v);
                            }
                    }
                }
            }
            if (pts.Count < 100)
                return null;
            var lo = pts[0];
            var hi = pts[0];
            foreach (var p in pts)
            {
                lo = Vector3.Min(lo, p);
                hi = Vector3.Max(hi, p);
            }
            length = hi.z - lo.z;
            height = hi.y - lo.y;
            if (length < 0.1f || height < 0.05f)
                return null;
            box = new Vector4(lo.z, 1f / length, lo.y, 1f / height);
            var w = new float[NZ * NY];
            for (int i = 0; i < w.Length; i++)
                w[i] = -1f;
            foreach (var p in pts)
            {
                int z = Mathf.Clamp((int)((p.z - lo.z) / length * NZ), 0, NZ - 1);
                int y = Mathf.Clamp((int)((p.y - lo.y) / height * NY), 0, NY - 1);
                ref float cell = ref w[y * NZ + z];
                cell = Mathf.Max(cell, Mathf.Abs(p.x));
            }
            for (int z = 0; z < NZ; z++)
            {
                int first = -1, last = -1;
                for (int y = 0; y < NY; y++)
                    if (w[y * NZ + z] >= 0f)
                    {
                        if (first < 0)
                            first = y;
                        last = y;
                    }
                for (int y = 0; y < NY; y++)
                {
                    ref float cell = ref w[y * NZ + z];
                    if (first < 0 || y < first || y > last)
                    {
                        cell = 0f;
                        continue;
                    }
                    if (cell < 0f)
                    {
                        int below = y - 1, above = y + 1;
                        while (w[below * NZ + z] < 0f)
                            below--;
                        while (w[above * NZ + z] < 0f)
                            above++;
                        float t = (y - below) / (float)(above - below);
                        cell = Mathf.Lerp(w[below * NZ + z], w[above * NZ + z], t);
                    }
                }
            }
            for (int i = 0; i < w.Length; i++)
                w[i] = Mathf.Max(0f, w[i] - Inset);
            return w;
        }

        private static void Hook()
        {
            if (_hooked)
                return;
            _hooked = true;
            RenderPipelineManager.beginContextRendering += (_, _) => Push();
        }

        /// <summary>The hulls' frames as they stand now (just before the frame's cameras render) and the table.</summary>
        private static void Push()
        {
            Hulls.RemoveAll(h => h.Frame == null);
            if (_dirty || _table == null)
            {
                _dirty = false;
                if (_table == null)
                    _table = new Texture2D(NZ, NY * Max, TextureFormat.RFloat, false, true)
                    {
                        name = "HullTable", filterMode = FilterMode.Bilinear, wrapMode = TextureWrapMode.Clamp,
                    };
                var data = new float[NZ * NY * Max];
                for (int i = 0; i < Hulls.Count; i++)
                    System.Array.Copy(Hulls[i].Width, 0, data, i * NZ * NY, NZ * NY);
                _table.SetPixelData(data, 0);
                _table.Apply(false, false);
                Shader.SetGlobalTexture(TableId, _table);
            }
            int count = Disabled ? 0 : Hulls.Count;
            for (int i = 0; i < Max; i++)
            {
                ToLocal[i] = i < Hulls.Count ? Hulls[i].Frame.worldToLocalMatrix : Matrix4x4.identity;
                Boxes[i] = i < Hulls.Count ? Hulls[i].Box : Vector4.zero;
            }
            Shader.SetGlobalMatrixArray(ToLocalId, ToLocal);
            Shader.SetGlobalVectorArray(BoxId, Boxes);
            Shader.SetGlobalFloat(CountId, count);
        }
    }
}

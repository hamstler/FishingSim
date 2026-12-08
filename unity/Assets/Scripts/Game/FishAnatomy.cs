using System.Collections.Generic;
using UnityEngine;

namespace FishingSim.Game
{
    /// <summary>
    /// What FS/Fish needs to know about a Meshy fish that its pictures do not say (stage 5, HDRP fish materials), worked
    /// out once per species from the model in the fish's frame (nose +Z, one unit long): where it is a thin fin (a map
    /// over the side view, z along and y up, of how thin the model is across: the fins let light through) and where its
    /// eye is (the darkest round pupil in a lighter ring on the head's side of the picture: it gets a cornea).
    /// </summary>
    internal sealed class FishAnatomy
    {
        public static readonly FishAnatomy None = new(null, Vector4.zero);

        private static readonly int FinMap = Shader.PropertyToID("_FinMap");
        private static readonly int EyeAt = Shader.PropertyToID("_Eye");
        private const int NZ = 128, NY = 96;      // the fin map: z -0.5..0.5, y -0.375..0.375 (FS/Fish reads it so)
        private const float HalfY = 0.375f;

        public Texture2D? Fins { get; }
        /// <summary>The eye's middle on the +x side (x, y, z in the fish's frame) and its radius (w; 0 = none found).</summary>
        public Vector4 Eye { get; }

        private FishAnatomy(Texture2D? fins, Vector4 eye)
        {
            Fins = fins;
            Eye = eye;
        }

        public void Apply(MaterialPropertyBlock block)
        {
            if (Fins != null)
                block.SetTexture(FinMap, Fins);
            block.SetVector(EyeAt, Eye);
        }

        private struct Tri
        {
            public Vector3 A, B, C;
            public Vector2 UA, UB, UC;
        }

        public static FishAnatomy Of(Transform holder, Renderer[] renderers, string name)
        {
            var tris = new List<Tri>();
            Texture? albedo = null;
            Vector4 st = new(1, 1, 0, 0);
            var toHolder = holder.worldToLocalMatrix;
            foreach (var r in renderers)
            {
                if (r is not MeshRenderer || !r.TryGetComponent<MeshFilter>(out var mf) || mf.sharedMesh is not { isReadable: true } mesh)
                    continue;
                if (albedo == null && r.sharedMaterial is { } mat && mat.HasProperty("_MainTex") && mat.GetTexture("_MainTex") is { } t)
                {
                    albedo = t;
                    st = mat.GetVector("_MainTex_ST");
                }
                var m = toHolder * r.transform.localToWorldMatrix;
                var v = mesh.vertices;
                var uv = mesh.uv;
                for (int i = 0; i < v.Length; i++)
                    v[i] = m.MultiplyPoint3x4(v[i]);
                bool hasUv = uv.Length == v.Length;
                for (int s = 0; s < mesh.subMeshCount; s++)
                {
                    if (mesh.GetTopology(s) != MeshTopology.Triangles)
                        continue;
                    var idx = mesh.GetTriangles(s);
                    for (int i = 0; i + 2 < idx.Length; i += 3)
                        tris.Add(new Tri
                        {
                            A = v[idx[i]], B = v[idx[i + 1]], C = v[idx[i + 2]],
                            UA = hasUv ? uv[idx[i]] : Vector2.zero, UB = hasUv ? uv[idx[i + 1]] : Vector2.zero, UC = hasUv ? uv[idx[i + 2]] : Vector2.zero,
                        });
                }
            }
            if (tris.Count == 0)
                return None;
            var fins = Fins_(tris, name);
            var eye = hasPicture(albedo) ? FindEye(tris, albedo!, st, name) : Vector4.zero;
            return new FishAnatomy(fins, eye);

            static bool hasPicture(Texture? t) => t != null && t.width > 16;
        }

        // ---------------------------------------------------------------- fins

        /// <summary>The fin map: for each cell of the side view, how far apart the model's surfaces are across (x); thin
        /// cells (under ~a fifth of the fish's thickest) are fins, 1 in the map.</summary>
        private static Texture2D Fins_(List<Tri> tris, string name)
        {
            var lo = new float[NZ * NY];
            var hi = new float[NZ * NY];
            for (int i = 0; i < lo.Length; i++) { lo[i] = float.MaxValue; hi[i] = float.MinValue; }
            foreach (var t in tris)
            {
                float minZ = Mathf.Min(t.A.z, Mathf.Min(t.B.z, t.C.z)), maxZ = Mathf.Max(t.A.z, Mathf.Max(t.B.z, t.C.z));
                float minY = Mathf.Min(t.A.y, Mathf.Min(t.B.y, t.C.y)), maxY = Mathf.Max(t.A.y, Mathf.Max(t.B.y, t.C.y));
                float minX = Mathf.Min(t.A.x, Mathf.Min(t.B.x, t.C.x)), maxX = Mathf.Max(t.A.x, Mathf.Max(t.B.x, t.C.x));
                int z0 = Cell(minZ, -0.5f, 1f, NZ), z1 = Cell(maxZ, -0.5f, 1f, NZ);
                int y0 = Cell(minY, -HalfY, 2f * HalfY, NY), y1 = Cell(maxY, -HalfY, 2f * HalfY, NY);
                if ((z1 - z0 + 1) * (y1 - y0 + 1) > 64)
                    continue;      // a long sliver would mark cells it does not cover
                for (int y = y0; y <= y1; y++)
                    for (int z = z0; z <= z1; z++)
                    {
                        int c = y * NZ + z;
                        if (minX < lo[c]) lo[c] = minX;
                        if (maxX > hi[c]) hi[c] = maxX;
                    }
            }
            var thick = new float[NZ * NY];
            float most = 0f;
            for (int i = 0; i < thick.Length; i++)
            {
                thick[i] = hi[i] >= lo[i] ? hi[i] - lo[i] : -1f;
                most = Mathf.Max(most, thick[i]);
            }
            var fin = new float[NZ * NY];
            int finCells = 0, bodyCells = 0;
            for (int i = 0; i < fin.Length; i++)
            {
                if (thick[i] < 0f)
                    continue;
                fin[i] = 1f - Mathf.SmoothStep(0f, 1f, Mathf.InverseLerp(0.12f * most, 0.24f * most, thick[i]));
                if (fin[i] > 0.5f) finCells++; else bodyCells++;
            }
            // empty cells (outside the fish) take their neighbours' value, so the filtered map has no dark rim
            var filled = (float[])fin.Clone();
            for (int y = 0; y < NY; y++)
                for (int z = 0; z < NZ; z++)
                {
                    int c = y * NZ + z;
                    if (thick[c] >= 0f)
                        continue;
                    float sum = 0f;
                    int n = 0;
                    for (int dy = -1; dy <= 1; dy++)
                        for (int dz = -1; dz <= 1; dz++)
                        {
                            int yy = y + dy, zz = z + dz;
                            if (yy < 0 || yy >= NY || zz < 0 || zz >= NZ || thick[yy * NZ + zz] < 0f)
                                continue;
                            sum += fin[yy * NZ + zz];
                            n++;
                        }
                    filled[c] = n > 0 ? sum / n : 1f;
                }
            var px = new byte[NZ * NY];
            for (int y = 0; y < NY; y++)
                for (int z = 0; z < NZ; z++)
                {
                    float sum = 0f, w = 0f;
                    for (int dy = -1; dy <= 1; dy++)
                        for (int dz = -1; dz <= 1; dz++)
                        {
                            int yy = Mathf.Clamp(y + dy, 0, NY - 1), zz = Mathf.Clamp(z + dz, 0, NZ - 1);
                            float k = dy == 0 && dz == 0 ? 4f : dy == 0 || dz == 0 ? 2f : 1f;
                            sum += filled[yy * NZ + zz] * k;
                            w += k;
                        }
                    px[y * NZ + z] = (byte)Mathf.RoundToInt(Mathf.Clamp01(sum / w) * 255f);
                }
            var tex = new Texture2D(NZ, NY, TextureFormat.R8, false, true)
            {
                name = "FinMap " + name, wrapMode = TextureWrapMode.Clamp, filterMode = FilterMode.Bilinear,
            };
            tex.SetPixelData(px, 0);
            tex.Apply(false, true);
            Debug.Log($"FISHANATOMY {name}: {tris.Count} triangles, thickest {most:0.000} of the length, fin cells {finCells}, body cells {bodyCells}");
            return tex;
        }

        private static int Cell(float v, float from, float span, int n) => Mathf.Clamp(Mathf.FloorToInt((v - from) / span * n), 0, n - 1);

        // ---------------------------------------------------------------- the eye

        private const float EyeCell = 0.005f;
        private const float EZ0 = 0.18f, EZ1 = 0.5f, EY0 = -0.14f, EY1 = 0.24f;

        /// <summary>
        /// The head's +x side as a picture of the side view (the model's picture sampled over its triangles), searched
        /// for a pupil: a dark disc in a lighter ring (several sizes). Returns (x, y, z, iris radius) or zero.
        /// </summary>
        private static Vector4 FindEye(List<Tri> tris, Texture albedo, Vector4 st, string name)
        {
            const int size = 512;
            var rt = RenderTexture.GetTemporary(size, size, 0, RenderTextureFormat.ARGB32, RenderTextureReadWrite.sRGB);
            var keep = RenderTexture.active;
            Graphics.Blit(albedo, rt);
            RenderTexture.active = rt;
            var read = new Texture2D(size, size, TextureFormat.RGBA32, false);
            read.ReadPixels(new Rect(0, 0, size, size), 0, 0, false);
            RenderTexture.active = keep;
            RenderTexture.ReleaseTemporary(rt);
            var pixels = read.GetPixels32();
            Object.Destroy(read);

            int nz = Mathf.CeilToInt((EZ1 - EZ0) / EyeCell), ny = Mathf.CeilToInt((EY1 - EY0) / EyeCell);
            var sum = new float[nz * ny];
            var count = new int[nz * ny];
            var sumX = new float[nz * ny];
            Vector3[] bary = { new(1f / 3, 1f / 3, 1f / 3), new(0.6f, 0.2f, 0.2f), new(0.2f, 0.6f, 0.2f), new(0.2f, 0.2f, 0.6f),
                new(0.45f, 0.45f, 0.1f), new(0.1f, 0.45f, 0.45f), new(0.45f, 0.1f, 0.45f) };
            foreach (var t in tris)
            {
                if (t.A.z < EZ0 - 0.02f && t.B.z < EZ0 - 0.02f && t.C.z < EZ0 - 0.02f)
                    continue;
                var nrm = Vector3.Cross(t.B - t.A, t.C - t.A);
                float len = nrm.magnitude;
                if (len < 1e-12f)
                    continue;
                nrm /= len;
                // facing +x (either winding: the side's surface, not the back or the belly)
                if (Mathf.Abs(nrm.x) < 0.45f || (t.A.x + t.B.x + t.C.x) < 0f)
                    continue;
                foreach (var b in bary)
                {
                    var p = t.A * b.x + t.B * b.y + t.C * b.z;
                    int cz = Mathf.FloorToInt((p.z - EZ0) / EyeCell), cy = Mathf.FloorToInt((p.y - EY0) / EyeCell);
                    if (cz < 0 || cz >= nz || cy < 0 || cy >= ny)
                        continue;
                    var uv = t.UA * b.x + t.UB * b.y + t.UC * b.z;
                    uv = new Vector2(uv.x * st.x + st.z, uv.y * st.y + st.w);
                    int ix = Mathf.Clamp(Mathf.FloorToInt(Mathf.Repeat(uv.x, 1f) * size), 0, size - 1);
                    int iy = Mathf.Clamp(Mathf.FloorToInt(Mathf.Repeat(uv.y, 1f) * size), 0, size - 1);
                    var c = pixels[iy * size + ix];
                    float lum = (0.3f * c.r + 0.59f * c.g + 0.11f * c.b) / 255f;
                    int k = cy * nz + cz;
                    sum[k] += lum;
                    sumX[k] += p.x;
                    count[k]++;
                }
            }
            var lumAt = new float[nz * ny];
            for (int i = 0; i < lumAt.Length; i++)
                lumAt[i] = count[i] > 0 ? sum[i] / count[i] : -1f;

            float best = 0f;
            Vector4 eye = Vector4.zero;
            float[] pupils = { 0.005f, 0.0075f, 0.0105f, 0.014f, 0.019f };
            foreach (float rp in pupils)
            {
                int reach = Mathf.CeilToInt(rp * 2.4f / EyeCell);
                for (int cy = 0; cy < ny; cy++)
                    for (int cz = 0; cz < nz; cz++)
                    {
                        if (lumAt[cy * nz + cz] < 0f)
                            continue;
                        float disc = 0f, ring = 0f;
                        int nd = 0, nr = 0, md = 0, mr = 0;
                        for (int dy = -reach; dy <= reach; dy++)
                            for (int dz = -reach; dz <= reach; dz++)
                            {
                                float d = Mathf.Sqrt(dy * dy + dz * dz) * EyeCell;
                                bool inDisc = d <= rp * 0.8f, inRing = d >= rp * 1.35f && d <= rp * 2.4f;
                                if (!inDisc && !inRing)
                                    continue;
                                int yy = cy + dy, zz = cz + dz;
                                float l = yy >= 0 && yy < ny && zz >= 0 && zz < nz ? lumAt[yy * nz + zz] : -1f;
                                if (inDisc) { md++; if (l >= 0f) { disc += l; nd++; } }
                                else { mr++; if (l >= 0f) { ring += l; nr++; } }
                            }
                        if (nd < md * 0.6f || nr < mr * 0.6f)
                            continue;
                        disc /= nd;
                        ring /= nr;
                        if (disc > 0.3f || ring - disc < 0.1f)
                            continue;
                        float z = EZ0 + (cz + 0.5f) * EyeCell, y = EY0 + (cy + 0.5f) * EyeCell;
                        // most fish carry the eye in the front fifth, above the middle
                        float prior = Mathf.Exp(-0.5f * Mathf.Pow((z - 0.4f) / 0.07f, 2f)) * (y > -0.04f ? 1f : 0.6f);
                        float score = (ring - disc) * prior;
                        if (score > best)
                        {
                            best = score;
                            int k = cy * nz + cz;
                            eye = new Vector4(sumX[k] / count[k], y, z, Mathf.Clamp(rp * 2.1f, 0.012f, 0.028f));
                        }
                    }
            }
            Debug.Log(best > 0f
                ? $"FISHANATOMY {name}: eye at z {eye.z:0.000} y {eye.y:0.000} x {eye.x:0.000}, radius {eye.w:0.000} (contrast {best:0.00})"
                : $"FISHANATOMY {name}: no eye found");
            return best > 0.06f ? eye : Vector4.zero;
        }
    }
}

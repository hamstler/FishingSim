#nullable enable
using System.Collections.Generic;
using UnityEngine;

namespace FishingSim.Game
{
    /// <summary>
    /// The reel's size printed on its spool's front face ("2500"), as real reels carry it: the digits drawn with a
    /// small stroke font into a cut-out picture (lit like the model, hidden behind what stands in front of it, unlike
    /// Unity's 3D text) on a flat quad lying on the face, upright with the reel's foot up (the models' +Z).
    /// </summary>
    internal static class SpoolLabel
    {
        // each digit as strokes in a 0..0.6 x 0..1 box (y up)
        private static readonly Dictionary<char, Vector2[][]> Glyphs = new()
        {
            ['0'] = new[] { Arc(0.3f, 0.5f, 0.27f, 0.47f, 0f, 360f) },
            ['1'] = new[] { P(0.12f, 0.78f, 0.34f, 0.98f, 0.34f, 0.02f), P(0.14f, 0.02f, 0.52f, 0.02f) },
            ['2'] = new[] { Join(Arc(0.3f, 0.72f, 0.25f, 0.25f, 160f, -40f), P(0.53f, 0.6f, 0.06f, 0.02f, 0.56f, 0.02f)) },
            ['3'] = new[] { Arc(0.3f, 0.74f, 0.24f, 0.23f, 150f, -90f), Arc(0.3f, 0.27f, 0.26f, 0.26f, 90f, -150f) },
            ['4'] = new[] { P(0.42f, 0.02f, 0.42f, 0.98f, 0.04f, 0.32f, 0.58f, 0.32f) },
            ['5'] = new[] { Join(P(0.52f, 0.98f, 0.12f, 0.98f, 0.08f, 0.55f), Arc(0.3f, 0.32f, 0.26f, 0.3f, 130f, -150f)) },
            ['6'] = new[] { Join(Arc(0.32f, 0.62f, 0.26f, 0.36f, 60f, 180f), Arc(0.3f, 0.29f, 0.25f, 0.27f, 180f, 540f)) },
            ['7'] = new[] { P(0.04f, 0.98f, 0.56f, 0.98f, 0.22f, 0.02f) },
            ['8'] = new[] { Arc(0.3f, 0.75f, 0.21f, 0.22f, 0f, 360f), Arc(0.3f, 0.27f, 0.26f, 0.26f, 0f, 360f) },
            ['9'] = new[] { Join(Arc(0.3f, 0.71f, 0.25f, 0.27f, 0f, 360f), Arc(0.28f, 0.38f, 0.26f, 0.36f, 0f, -120f)) },
        };

        private const int Height = 64, Advance = 44, Pad = 8;
        private static readonly Dictionary<string, Material> Cache = new();

        /// <summary>The size the reel is sold as (from its name), or null.</summary>
        public static string? SizeOf(Data.ReelData? reel)
        {
            if (reel == null)
                return null;
            float size = Core.Physics.SpoolCapacity.SizeFromName(reel.DisplayName, -1f);
            return size >= 500f && HasDigits(reel.DisplayName, size) ? Mathf.RoundToInt(size).ToString() : null;
        }

        private static bool HasDigits(string name, float size) => name.Contains(Mathf.RoundToInt(size).ToString());

        /// <summary>
        /// Lays the label on the spool's front face: <paramref name="spool"/> = the spool's mesh (in its parent's frame),
        /// <paramref name="axis"/> = the rotor's centre (the spool turns about local Y through it), <paramref name="radius"/>
        /// = the wound line's radius.
        /// </summary>
        public static Transform? Place(Transform parent, Mesh? spool, Vector3 axis, float radius, string text)
        {
            if (spool == null || radius <= 0.001f || text.Length == 0)
                return null;
            // the face: the frontmost points of the spool between 45 % and 95 % of the line's radius
            float face = float.MinValue;
            var verts = spool.vertices;
            foreach (var v in verts)
            {
                float dx = v.x - axis.x, dz = v.z - axis.z, r = Mathf.Sqrt(dx * dx + dz * dz);
                if (r > radius * 0.45f && r < radius * 0.95f && v.y > face)
                    face = v.y;
            }
            if (face == float.MinValue)
                return null;
            float tall = radius * 0.22f;
            float wide = tall * (text.Length * Advance + 2 * Pad) / (Height + 2 * Pad);
            float h = tall * (Height + 2f * Pad) / Height;
            var go = new GameObject("SpoolSize");
            go.transform.SetParent(parent, false);
            // centred above the drag knob, towards the foot (+Z), lying on the face (normal +Y)
            go.transform.localPosition = new Vector3(axis.x, face + 0.00025f, axis.z + radius * 0.72f);
            var mesh = new Mesh { name = "SpoolSize" };
            mesh.vertices = new[]
            {
                // seen from the front (+Y) with the foot (+Z) up, +X is to the right
                new Vector3(-wide * 0.5f, 0f, -h * 0.5f), new Vector3(wide * 0.5f, 0f, -h * 0.5f),
                new Vector3(wide * 0.5f, 0f, h * 0.5f), new Vector3(-wide * 0.5f, 0f, h * 0.5f),
            };
            mesh.uv = new[] { new Vector2(0f, 0f), new Vector2(1f, 0f), new Vector2(1f, 1f), new Vector2(0f, 1f) };
            mesh.normals = new[] { Vector3.up, Vector3.up, Vector3.up, Vector3.up };
            mesh.triangles = new[] { 0, 2, 1, 0, 3, 2 };
            mesh.RecalculateBounds();
            go.AddComponent<MeshFilter>().sharedMesh = mesh;
            var mr = go.AddComponent<MeshRenderer>();
            mr.sharedMaterial = MaterialFor(text);
            mr.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
            return go.transform;
        }

        private static Material MaterialFor(string text)
        {
            if (Cache.TryGetValue(text, out var m) && m != null)
                return m;
            m = new Material(Materials.Find("FS/LitTex")) { name = "SpoolSize " + text };
            m.SetTexture("_MainTex", Paint(text));
            m.SetFloat("_Cutoff", 0.5f);
            m.SetFloat("_Glossiness", 0.45f);
            m.SetFloat("_Cull", 0f);
            m.color = new Color(0.86f, 0.66f, 0.27f);   // gold print: reads on silver and on black spools
            Cache[text] = m;
            return m;
        }

        /// <summary>The digits in white on transparent, strokes ~7 px wide, antialiased.</summary>
        private static Texture2D Paint(string text)
        {
            int w = text.Length * Advance + 2 * Pad, h = Height + 2 * Pad;
            var segs = new List<(Vector2 A, Vector2 B)>();
            for (int i = 0; i < text.Length; i++)
            {
                if (!Glyphs.TryGetValue(text[i], out var strokes))
                    continue;
                foreach (var stroke in strokes)
                    for (int k = 0; k + 1 < stroke.Length; k++)
                        segs.Add((Px(stroke[k], i), Px(stroke[k + 1], i)));
            }
            var pixels = new Color32[w * h];
            const float half = 3.6f;
            for (int y = 0; y < h; y++)
                for (int x = 0; x < w; x++)
                {
                    var p = new Vector2(x + 0.5f, y + 0.5f);
                    float d = float.MaxValue;
                    foreach (var (a, b) in segs)
                    {
                        var ab = b - a;
                        float t = Mathf.Clamp01(Vector2.Dot(p - a, ab) / Mathf.Max(ab.sqrMagnitude, 1e-6f));
                        d = Mathf.Min(d, (a + ab * t - p).magnitude);
                    }
                    byte alpha = (byte)Mathf.RoundToInt(255f * Mathf.Clamp01(half + 0.5f - d));
                    pixels[y * w + x] = new Color32(255, 255, 255, alpha);
                }
            var tex = new Texture2D(w, h, TextureFormat.RGBA32, true) { name = "SpoolSize", wrapMode = TextureWrapMode.Clamp, anisoLevel = 4 };
            tex.SetPixels32(pixels);
            tex.Apply(true, true);
            return tex;

            static Vector2 Px(Vector2 g, int i) => new(Pad + i * Advance + 4f + g.x * 60f, Pad + g.y * Height);
        }

        private static Vector2[] P(params float[] xy)
        {
            var points = new Vector2[xy.Length / 2];
            for (int i = 0; i < points.Length; i++)
                points[i] = new Vector2(xy[2 * i], xy[2 * i + 1]);
            return points;
        }

        /// <summary>An elliptic arc from <paramref name="from"/> to <paramref name="to"/> degrees (0 = right, counter-clockwise).</summary>
        private static Vector2[] Arc(float cx, float cy, float rx, float ry, float from, float to)
        {
            int n = Mathf.Max(6, Mathf.CeilToInt(Mathf.Abs(to - from) / 12f));
            var points = new Vector2[n + 1];
            for (int i = 0; i <= n; i++)
            {
                float a = Mathf.Lerp(from, to, i / (float)n) * Mathf.Deg2Rad;
                points[i] = new Vector2(cx + rx * Mathf.Cos(a), cy + ry * Mathf.Sin(a));
            }
            return points;
        }

        private static Vector2[] Join(Vector2[] a, Vector2[] b)
        {
            var points = new Vector2[a.Length + b.Length];
            a.CopyTo(points, 0);
            b.CopyTo(points, a.Length);
            return points;
        }
    }
}

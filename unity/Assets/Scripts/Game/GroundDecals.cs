#nullable enable
using System.Collections.Generic;
using System.IO;
using UnityEngine;
using UnityEngine.Rendering.HighDefinition;

namespace FishingSim.Game
{
    /// <summary>
    /// HDRP decals on the bank by the pier (graphics overhaul stage 4a): trodden wet mud at the pier's foot, a trail of
    /// boot prints from it towards where the angler starts, and a few patches of fallen leaves on the forest floor near
    /// by. Pictures: the CC0 ground photographs already in StreamingAssets (forest_ground_04, forest_leaves_02) under a
    /// painted ragged edge; the prints are painted here. The material is HdrpProject.VariantMaterials' GroundDecal
    /// template (its keywords and passes kept by the build); the pictures are made once per run.
    /// </summary>
    public static class GroundDecals
    {
        private static Material? _mud, _leaves, _prints;
        private static bool _tried;

        /// <summary>Where the trodden mud lies (x, z): the pier's foot, or by the water at the angler's starting spot.</summary>
        public static Vector2 Foot { get; private set; } = new(0f, 7.4f);

        /// <summary>Which way the boot prints lead away from the foot (degrees, 0 = +Z).</summary>
        public static float TrailYaw { get; private set; }

        /// <summary>Adds the decals at the pier's foot, or (a map without a pier) where the angler starts
        /// (nothing without the template or the photographs).</summary>
        public static void Place(Lake lake, Transform parent, List<GameObject> parts, bool pier)
        {
            if (!Ready())
                return;
            var start = new Vector2(lake.StartPoint.x, lake.StartPoint.z);
            Vector2 foot, dir;
            if (pier)
            {
                // the prints run towards the angler's starting spot when it is on this bank, else straight up the bank
                foot = new Vector2(0f, 7.4f);
                dir = start - foot;
                dir = dir.magnitude is > 3f and < 30f ? dir.normalized : Vector2.up;
            }
            else
            {
                // the angler's own spot: the mud a step towards the water, the prints back up the bank
                float a = lake.StartYaw * Mathf.Deg2Rad;
                var toWater = new Vector2(Mathf.Sin(a), Mathf.Cos(a));
                foot = start + toWater * 0.8f;
                for (int i = 0; i < 8 && lake.HeightAt(foot.x, foot.y) < 0.12f; i++)
                    foot -= toWater * 0.3f;
                dir = -toWater;
            }
            if (lake.HeightAt(foot.x, foot.y) < 0.05f)
            {
                Debug.Log("GroundDecals: the foot of the bank is under water, no decals");
                return;
            }
            Foot = foot;
            TrailYaw = Mathf.Atan2(dir.x, dir.y) * Mathf.Rad2Deg;
            if (_mud != null)
                Add(lake, parent, parts, "DecalMud", _mud, foot, TrailYaw + 9f, new Vector2(3.4f, 2.8f));
            if (_prints != null)
            {
                var at = foot + dir * 2.7f;
                if (lake.HeightAt(at.x, at.y) > 0.05f)
                    Add(lake, parent, parts, "DecalPrints", _prints, at, TrailYaw, new Vector2(1.2f, 4.8f));
            }
            if (_leaves != null)
            {
                // fallen leaves where the forest floor reaches the bank, 6-18 m from the foot
                var rng = new System.Random(4021);
                int placed = 0;
                for (int i = 0; i < 60 && placed < 4; i++)
                {
                    float a = (float)rng.NextDouble() * Mathf.PI * 2f, r = 6f + (float)rng.NextDouble() * 12f;
                    float x = foot.x + Mathf.Sin(a) * r, z = foot.y + Mathf.Cos(a) * r;
                    float h = lake.HeightAt(x, z);
                    if (h < 0.4f || lake.GroundAt(x, z, h).Forest < 0.25f)
                        continue;
                    float size = 2.2f + (float)rng.NextDouble() * 1.4f;
                    Add(lake, parent, parts, "DecalLeaves", _leaves, new Vector2(x, z), (float)rng.NextDouble() * 360f, new Vector2(size, size));
                    placed++;
                }
            }
            Debug.Log($"GroundDecals: {Placed} decals at ({foot.x:0.0}, {foot.y:0.0}){(pier ? " by the pier" : "")}");
        }

        private static void Add(Lake lake, Transform parent, List<GameObject> parts, string name, Material mat, Vector2 at, float yaw,
            Vector2 size)
        {
            float h = lake.HeightAt(at.x, at.y);
            var go = new GameObject(name);
            go.SetActive(false);   // the projector registers with its material when enabled
            go.transform.SetParent(parent, false);
            go.transform.position = new Vector3(at.x, h + 0.7f, at.y);
            // projected straight down; the picture's up runs along the yaw
            go.transform.rotation = Quaternion.LookRotation(Vector3.down, Quaternion.Euler(0f, yaw, 0f) * Vector3.forward);
            var p = go.AddComponent<DecalProjector>();
            p.material = mat;
            p.size = new Vector3(size.x, size.y, 1.8f);
            p.pivot = new Vector3(0f, 0f, 0.9f);
            p.drawDistance = 120f;
            p.fadeScale = 0.9f;
            p.startAngleFade = 55f;   // not up the pier's posts or the boat's side
            p.endAngleFade = 75f;
            go.SetActive(true);
            parts.Add(go);
            Placed++;
        }

        /// <summary>Decals placed this run (the smoke log prints it).</summary>
        public static int Placed { get; private set; }

        private static bool Ready()
        {
            if (_tried)
                return _mud != null || _leaves != null || _prints != null;
            _tried = true;
            var template = Resources.Load<Material>("HDVariants/GroundDecal");
            if (template == null)
            {
                Debug.Log("GroundDecals: no GroundDecal template (HdrpProject.VariantMaterials)");
                return false;
            }
            _mud = PhotoDecal(template, "forest_ground_04", "GroundDecalMud", 0.42f, 0.92f, 0.6f, 11);
            _leaves = PhotoDecal(template, "forest_leaves_02", "GroundDecalLeaves", 0.95f, 0.95f, 0.22f, 23);
            _prints = PrintsDecal(template);
            if (System.Environment.GetEnvironmentVariable("FISHSIM_DECAL_RED") == "1")
                foreach (var m in new[] { _mud, _leaves, _prints })
                    m?.SetColor("_BaseColor", new Color(1f, 0f, 0f, 1f));
            return _mud != null || _leaves != null || _prints != null;
        }

        /// <summary>A ground photograph (darkened by <paramref name="shade"/>) under a ragged round edge.</summary>
        private static Material? PhotoDecal(Material template, string id, string name, float shade, float opacity, float smoothness, int seed)
        {
            const int size = 512;
            string dir = GroundLayers.Dir(id);
            string? diff = TexCache.Find(Path.Combine(dir, "diff")), nor = TexCache.Find(Path.Combine(dir, "nor"));
            if (diff == null || nor == null)
                return null;
            // painted once and cached (the photographs are 8K: decoding them took seconds of the map's loading)
            string key = $"decal_{name}_v{Version}_{TexCache.Stamp(diff)}_{TexCache.Stamp(nor)}";
            Texture2D colourTex, normalTex;
            if (TexCache.Read(key + "_a") is { } cachedA && TexCache.Read(key + "_n") is { } cachedN)
            {
                colourTex = TexCache.Make(cachedA, name + "Colour", TextureWrapMode.Clamp);
                normalTex = TexCache.Make(cachedN, name + "Normal", TextureWrapMode.Clamp);
            }
            else
            {
                var a = TexCache.Decode(diff, size, false, out int aw, out int ah);
                var n = TexCache.Decode(nor, size, true, out int nw, out int nh);
                if (a == null || n == null || aw != nw || ah != nh)
                    return null;
                for (int y = 0; y < ah; y++)
                    for (int x = 0; x < aw; x++)
                    {
                        int i = y * aw + x;
                        float u = x / (aw - 1f) * 2f - 1f, v = y / (ah - 1f) * 2f - 1f;
                        float r = Mathf.Sqrt(u * u + v * v);
                        float ragged = Fbm(u * 3.1f, v * 3.1f, seed) - 0.5f;
                        float alpha = Smooth(1f, 0.55f, r + ragged * 0.55f) * opacity;
                        var c = a[i];
                        a[i] = new Color32((byte)(c.r * shade), (byte)(c.g * shade), (byte)(c.b * shade), (byte)(alpha * 255f));
                        n[i].a = 255;
                    }
                colourTex = Texture(a, aw, ah, false, name + "Colour");
                normalTex = Texture(n, nw, nh, true, name + "Normal");
                Store(key, a, n, aw, ah);
            }
            var m = new Material(template) { name = name };
            m.SetTexture("_BaseColorMap", colourTex);
            m.SetTexture("_NormalMap", normalTex);
            m.SetFloat("_Smoothness", smoothness);
            return Maps(m);
        }

        /// <summary>A trail of boot prints pressed into wet soil, alternating left and right, 0.75 m strides.</summary>
        private static Material PrintsDecal(Material template)
        {
            const int w = 256, h = 1024;
            const float metresW = 1.2f, metresH = 4.8f;
            string key = $"decal_prints_v{Version}";
            if (TexCache.Read(key + "_a") is { } cachedA && TexCache.Read(key + "_n") is { } cachedN)
                return Prints(template, TexCache.Make(cachedA, "GroundDecalPrintsColour", TextureWrapMode.Clamp),
                    TexCache.Make(cachedN, "GroundDecalPrintsNormal", TextureWrapMode.Clamp));
            var depth = new float[w * h];
            var inside = new float[w * h];
            var prints = new List<(Vector2 At, float Turn, bool Left)>();
            var rng = new System.Random(77);
            for (int k = 0; k < 6; k++)
            {
                bool left = k % 2 == 0;
                float y = 0.45f + k * 0.75f + (float)(rng.NextDouble() - 0.5) * 0.08f;
                float x = metresW * 0.5f + (left ? -0.1f : 0.1f) + (float)(rng.NextDouble() - 0.5) * 0.04f;
                prints.Add((new Vector2(x, y), (left ? -6f : 6f) + (float)(rng.NextDouble() - 0.5) * 8f, left));
            }
            for (int py = 0; py < h; py++)
                for (int px = 0; px < w; px++)
                {
                    var p = new Vector2((px + 0.5f) / w * metresW, (py + 0.5f) / h * metresH);
                    float best = 9f;
                    float tread = 0f;
                    foreach (var (at, turn, left) in prints)
                    {
                        // into the print's frame: y along the foot (heel at -), x across
                        var d = p - at;
                        float ca = Mathf.Cos(turn * Mathf.Deg2Rad), sa = Mathf.Sin(turn * Mathf.Deg2Rad);
                        var q = new Vector2(d.x * ca - d.y * sa, d.x * sa + d.y * ca);
                        // a sole: the ball (wider) and the heel joined by the waist
                        float ball = Ellipse(q - new Vector2(left ? -0.006f : 0.006f, 0.06f), 0.048f, 0.085f);
                        float heel = Ellipse(q - new Vector2(0f, -0.1f), 0.04f, 0.048f);
                        float waist = Ellipse(q - new Vector2(0f, -0.02f), 0.034f, 0.09f);
                        float f = Mathf.Min(ball, Mathf.Min(heel, waist));
                        if (f < best)
                        {
                            best = f;
                            tread = Mathf.Sin(q.y * 260f) * 0.5f + 0.5f;
                        }
                    }
                    // best: <1 inside the sole, 1 at its edge; the soil pressed down inside, pushed up in a rim outside
                    int i = py * w + px;
                    float inner = Smooth(1.05f, 0.9f, best);
                    float rim = Smooth(1f, 1.15f, best) * Smooth(1.45f, 1.15f, best);
                    depth[i] = -inner * (0.75f + 0.25f * tread) + rim * 0.35f;
                    inside[i] = Mathf.Max(inner, rim * 0.6f);
                }
            var colour = new Color32[w * h];
            var normal = new Color32[w * h];
            float texel = metresW / w;
            const float relief = 0.012f;   // 12 mm deep
            for (int py = 0; py < h; py++)
                for (int px = 0; px < w; px++)
                {
                    int i = py * w + px;
                    float dx = (depth[py * w + Mathf.Min(px + 1, w - 1)] - depth[py * w + Mathf.Max(px - 1, 0)]) * relief / (2f * texel);
                    float dy = (depth[Mathf.Min(py + 1, h - 1) * w + px] - depth[Mathf.Max(py - 1, 0) * w + px]) * relief / (2f * texel);
                    var nn = new Vector3(-dx, -dy, 1f).normalized;
                    normal[i] = new Color32((byte)(nn.x * 127.5f + 127.5f), (byte)(nn.y * 127.5f + 127.5f), (byte)(nn.z * 127.5f + 127.5f), 255);
                    // wet dark soil in the prints, a little water left in the deepest
                    float wet = Mathf.Clamp01(-depth[i]);
                    byte r = (byte)Mathf.Lerp(78f, 40f, wet), g = (byte)Mathf.Lerp(64f, 33f, wet), b = (byte)Mathf.Lerp(50f, 27f, wet);
                    colour[i] = new Color32(r, g, b, (byte)(inside[i] * 0.85f * 255f));
                }
            Store(key, colour, normal, w, h);
            return Prints(template, Texture(colour, w, h, false, "GroundDecalPrintsColour"), Texture(normal, w, h, true, "GroundDecalPrintsNormal"));
        }

        private static Material Prints(Material template, Texture2D colour, Texture2D normal)
        {
            var m = new Material(template) { name = "GroundDecalPrints" };
            m.SetTexture("_BaseColorMap", colour);
            m.SetTexture("_NormalMap", normal);
            m.SetFloat("_Smoothness", 0.62f);
            return Maps(m);
        }

        /// <summary>Bump when a decal's picture changes (the cached ones are then painted again).</summary>
        private const int Version = 2;

        /// <summary>Block compresses and caches a decal's pictures on a worker thread.</summary>
        private static void Store(string key, Color32[] colour, Color32[] normal, int w, int h) =>
            System.Threading.Tasks.Task.Run(() =>
            {
                TexCache.Write(key + "_a", TexCache.Encode(colour, w, h, false, true));
                TexCache.Write(key + "_n", TexCache.Encode(normal, w, h, true, false));
            });

        /// <summary>The smoke test's check: every projector, its material's passes and keywords, and whether the
        /// terrain takes decals.</summary>
        public static void Report()
        {
            foreach (var p in Object.FindObjectsByType<DecalProjector>(FindObjectsSortMode.None))
            {
                var m = p.material;
                Debug.Log($"DECAL {p.name} on={p.isActiveAndEnabled} at {p.transform.position} size {p.size} " +
                    (m == null ? "no material" : $"{m.name} {m.shader.name} pass {m.FindPass("DBufferProjector")} enabled {m.GetShaderPassEnabled("DBufferProjector")} " +
                    $"keys [{string.Join(" ", m.shaderKeywords)}] map {m.GetTexture("_BaseColorMap")?.name} base {m.GetColor("_BaseColor")}"));
            }
            foreach (var r in Object.FindObjectsByType<MeshRenderer>(FindObjectsSortMode.None))
                if (r.name.StartsWith("Terrain") && r.sharedMaterial is { } t)
                    Debug.Log($"DECAL terrain material {t.shader.name} keys [{string.Join(" ", t.shaderKeywords)}] layer {r.gameObject.layer}");
        }

        private static Material Maps(Material m)
        {
            m.SetFloat("_DecalBlend", 1f);   // HDRP's global opacity (0.5 by default) left the mud barely visible
            m.EnableKeyword("_COLORMAP");
            m.EnableKeyword("_NORMALMAP");
            return m;
        }

        private static float Ellipse(Vector2 q, float rx, float ry) => Mathf.Sqrt(q.x * q.x / (rx * rx) + q.y * q.y / (ry * ry));

        private static Texture2D Texture(Color32[] px, int w, int h, bool linear, string name)
        {
            var t = new Texture2D(w, h, TextureFormat.RGBA32, true, linear) { wrapMode = TextureWrapMode.Clamp, filterMode = FilterMode.Trilinear, anisoLevel = 8, name = name };
            t.SetPixels32(px);
            t.Apply(true, true);
            return t;
        }

        private static float Smooth(float a, float b, float v)
        {
            float t = Mathf.Clamp01((v - a) / (b - a));
            return t * t * (3f - 2f * t);
        }

        private static float Hash(int x, int y, int s)
        {
            unchecked
            {
                uint h = (uint)(x * 73856093) ^ (uint)(y * 19349663) ^ (uint)(s * 83492791);
                h ^= h >> 13;
                h *= 0x5bd1e995;
                h ^= h >> 15;
                return (h & 0xFFFFFF) / (float)0xFFFFFF;
            }
        }

        private static float Fbm(float x, float y, int s)
        {
            float sum = 0f, amp = 0.5f, norm = 0f;
            for (int o = 0; o < 4; o++)
            {
                int ix = Mathf.FloorToInt(x), iy = Mathf.FloorToInt(y);
                float fx = x - ix, fy = y - iy;
                fx = fx * fx * (3f - 2f * fx);
                fy = fy * fy * (3f - 2f * fy);
                float a = Hash(ix, iy, s + o), b = Hash(ix + 1, iy, s + o), c = Hash(ix, iy + 1, s + o), d = Hash(ix + 1, iy + 1, s + o);
                sum += (a + (b - a) * fx + (c - a) * fy + (a - b - c + d) * fx * fy) * amp;
                norm += amp;
                x = x * 2.03f + 5.1f;
                y = y * 2.03f - 3.7f;
                amp *= 0.5f;
            }
            return sum / norm;
        }
    }
}

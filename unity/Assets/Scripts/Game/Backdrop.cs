#nullable enable
using System;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.Rendering;

namespace FishingSim.Game
{
    /// <summary>
    /// The land beyond the map, as the fishery's loading picture shows it: wooded foothills that close the lake in, and
    /// the location's own ranges (LocationData.Backdrop: snowy peaks, limestone walls, moorland hills, a flat-topped
    /// range...) placed by their angle from the start view. One mesh on a polar grid round the start (0.5 degrees,
    /// 260 rings from 120 m to 14 km, 1.85 % further apart each), on its own layer (the camera draws it out to 14 km while
    /// everything else ends at the view distance), with its own thinner haze (FS/Backdrop). Inside the map's raster it
    /// lies under the ground; at the raster's edge it carries on from the edge's height (a lake running out of the map
    /// keeps going until the far shore rises).
    /// </summary>
    public static class Backdrop
    {
        public const int Layer = 27;
        public const float Reach = 14000f;
        private const int Sectors = 720;
        private const int Rings = 260;
        private const float Inner = 120f;

        private enum Kind { Forest, Hills, Pasture, Rock, Limestone, Snow, Mesa, Low }

        private readonly struct Range
        {
            public readonly Kind Kind;
            public readonly float X, Z, Height, HalfLength, HalfDepth, Cos, Sin;

            public Range(Kind kind, float x, float z, float height, float width, float bearing)
            {
                Kind = kind;
                X = x;
                Z = z;
                Height = height;
                HalfLength = width * 0.5f;
                HalfDepth = kind is Kind.Mesa ? width * 0.16f : width * 0.27f;
                // the range runs across the line of sight
                Cos = MathF.Cos(bearing);
                Sin = MathF.Sin(bearing);
            }
        }

        public sealed class Data
        {
            public Vector3[] Vertices = Array.Empty<Vector3>();
            public Color[] Colours = Array.Empty<Color>();
            public int[] Triangles = Array.Empty<int>();
        }

        /// <summary>Computes the mesh's arrays (pure: safe on a worker thread).</summary>
        public static Data Compute(Lake lake)
        {
            var loc = lake.Location;
            var start = lake.ViewPoint;
            float view = lake.ViewYaw * Mathf.Deg2Rad;
            float rx0 = lake.XMin - Lake.ForestMargin, rx1 = lake.XMax + Lake.ForestMargin;
            float rz0 = lake.ZMin - Lake.ForestMargin, rz1 = lake.ZMax + Lake.ForestMargin;
            var ranges = new List<Range>();
            foreach (var entry in loc.Backdrop)
            {
                var f = entry.Split(',');
                if (f.Length < 5 || !Enum.TryParse<Kind>(f[0].Trim(), true, out var kind))
                    continue;
                float P(int i) => float.Parse(f[i], System.Globalization.CultureInfo.InvariantCulture);
                float bearing = view + P(1) * Mathf.Deg2Rad;
                float dist = P(2), height = P(3), width = P(4);
                float dx = MathF.Sin(bearing), dz = MathF.Cos(bearing);
                // never on the map: out until its foot is past the raster's edge
                float exit = Exit(start.x, start.z, dx, dz, rx0, rx1, rz0, rz1);
                float depth = kind is Kind.Mesa ? width * 0.16f : width * 0.27f;
                dist = MathF.Max(dist, exit + depth * 0.9f);
                ranges.Add(new Range(kind, start.x + dx * dist, start.z + dz * dist, height, width, bearing));
            }

            int seed = loc.DisplayName.GetHashCode() & 0xffff;
            float baseHeight = loc.BackdropBase;
            var radii = new float[Rings];
            for (int k = 0; k < Rings; k++)
                radii[k] = Inner * MathF.Pow(Reach / Inner, k / (float)(Rings - 1));
            var verts = new Vector3[Rings * Sectors];
            var colours = new Color[verts.Length];
            var inside = new bool[verts.Length];
            for (int k = 0; k < Rings; k++)
                for (int s = 0; s < Sectors; s++)
                {
                    float a = s * (MathF.PI * 2f / Sectors);
                    float x = start.x + MathF.Sin(a) * radii[k], z = start.z + MathF.Cos(a) * radii[k];
                    int i = k * Sectors + s;
                    bool inRaster = x > rx0 && x < rx1 && z > rz0 && z < rz1;
                    inside[i] = x > rx0 + 8f && x < rx1 - 8f && z > rz0 + 8f && z < rz1 - 8f;
                    if (inRaster)
                    {
                        // under the map's own ground (only the triangles crossing its edge use these)
                        verts[i] = new Vector3(x, lake.NaturalHeight(x, z) - 3f, z);
                        colours[i] = new Color(0.01f, 0.02f, 0.007f);
                        continue;
                    }
                    float cx = Mathf.Clamp(x, rx0 + 2f, rx1 - 2f), cz = Mathf.Clamp(z, rz0 + 2f, rz1 - 2f);
                    float outside = MathF.Sqrt((x - cx) * (x - cx) + (z - cz) * (z - cz));
                    float edge = lake.NaturalHeight(cx, cz);
                    var (h, colour) = Land(x, z, outside, ranges, baseHeight, seed);
                    float blend = Smooth(0f, 420f, outside);
                    h = Mathf.Lerp(edge, h, blend);
                    verts[i] = new Vector3(x, h, z);
                    colours[i] = colour;
                }

            var tris = new List<int>(Rings * Sectors * 6);
            for (int k = 0; k < Rings - 1; k++)
                for (int s = 0; s < Sectors; s++)
                {
                    int a = k * Sectors + s, b = k * Sectors + (s + 1) % Sectors;
                    int c = a + Sectors, d = b + Sectors;
                    if (inside[a] && inside[b] && inside[c] && inside[d])
                        continue;
                    // (under the water too: past the water's 4 km ring the sky showed through as a white line)
                    tris.Add(a); tris.Add(c); tris.Add(b);
                    tris.Add(b); tris.Add(c); tris.Add(d);
                }
            return new Data { Vertices = verts, Colours = colours, Triangles = tris.ToArray() };
        }

        public static GameObject Build(Data data, Transform parent)
        {
            var mesh = new Mesh { name = "Backdrop", indexFormat = IndexFormat.UInt32 };
            mesh.vertices = data.Vertices;
            mesh.colors = data.Colours;
            mesh.SetTriangles(data.Triangles, 0);
            mesh.RecalculateNormals();
            mesh.RecalculateBounds();
            var go = new GameObject("Backdrop") { layer = Layer };
            go.transform.SetParent(parent, false);
            go.AddComponent<MeshFilter>().sharedMesh = mesh;
            var r = go.AddComponent<MeshRenderer>();
            r.sharedMaterial = Materials.Backdrop();
            r.shadowCastingMode = ShadowCastingMode.Off;
            r.receiveShadows = false;
            return go;
        }

        /// <summary>How far along (dx, dz) from (x, z) the ray leaves the rectangle.</summary>
        private static float Exit(float x, float z, float dx, float dz, float x0, float x1, float z0, float z1)
        {
            float t = float.MaxValue;
            if (dx > 1e-4f) t = MathF.Min(t, (x1 - x) / dx);
            if (dx < -1e-4f) t = MathF.Min(t, (x0 - x) / dx);
            if (dz > 1e-4f) t = MathF.Min(t, (z1 - z) / dz);
            if (dz < -1e-4f) t = MathF.Min(t, (z0 - z) / dz);
            return MathF.Max(0f, t);
        }

        private static (float, Color) Land(float x, float z, float outside, List<Range> ranges, float baseHeight, int seed)
        {
            // wooded foothills closing the lake in, rising within ~0.6 km of the map's edge
            float roll = Fbm(x * 0.0011f, z * 0.0011f, seed, 4);
            float relief = Ridged(x * 0.0021f, z * 0.0021f, seed + 13, 4);
            float h = baseHeight * (0.35f + 0.75f * roll + 0.45f * relief) * Smooth(0f, 650f, outside) + 6f * Smooth(0f, 120f, outside);
            var kind = Kind.Forest;
            float top = MathF.Max(h, 1f);
            float best = 0f;
            foreach (var r in ranges)
            {
                float dx = x - r.X, dz = z - r.Z;
                // along = across the line of sight, across = towards / away from the start
                float along = (dx * r.Cos - dz * r.Sin) / r.HalfLength;
                float across = (dx * r.Sin + dz * r.Cos) / r.HalfDepth;
                float wob = Fbm(x * 0.0006f + 3.1f, z * 0.0006f, seed + 7, 3) - 0.5f;
                float rr = MathF.Sqrt(along * along + across * across) + wob * 0.35f;
                if (rr >= 1.25f)
                    continue;
                float m;
                switch (r.Kind)
                {
                    case Kind.Mesa:
                    {
                        // a long flat top with a cliff band and talus slopes below it
                        float plateau = Smooth(1.05f, 0.7f, MathF.Sqrt(along * along * 0.55f + across * across));
                        float talus = Smooth(1.25f, 0.6f, rr) * 0.55f;
                        m = r.Height * MathF.Max(plateau * (0.93f + 0.07f * Fbm(x * 0.003f, z * 0.003f, seed + 11, 2)), talus);
                        break;
                    }
                    case Kind.Hills or Kind.Pasture or Kind.Low or Kind.Forest:
                    {
                        // rounded or wooded ridges with spurs and gullies running down them
                        float bump = r.Kind == Kind.Forest ? MathF.Pow(MathF.Max(0f, 1f - rr / 1.25f), 1.15f) : MathF.Exp(-rr * rr * 2.2f);
                        float swell = 0.7f + 0.45f * Fbm(x * 0.0014f, z * 0.0014f, seed + 5, 4);
                        float spurs = Ridged(x * 0.0024f, z * 0.0024f, seed + 17, 5);
                        m = r.Height * bump * (swell + (r.Kind == Kind.Low ? 0f : 0.45f * spurs - 0.15f));
                        break;
                    }
                    default:
                    {
                        // peaks: a pointed body with ridged crags and gullies
                        // (limestone: steeper walls; snow: a broad massif of several summits)
                        float body = r.Kind == Kind.Limestone
                            ? Smooth(1.1f, 0.55f, rr) * (0.75f + 0.25f * MathF.Max(0f, 1f - rr))   // walls round a high top
                            : MathF.Pow(MathF.Max(0f, 1f - rr / 1.2f), r.Kind == Kind.Snow ? 1.1f : 1.35f);
                        float crag = Ridged(x * 0.0016f, z * 0.0016f, seed + 3, 5);
                        m = r.Height * body * (r.Kind == Kind.Snow ? 0.5f + 0.7f * crag : r.Kind == Kind.Limestone ? 0.42f + 0.9f * crag : 0.62f + 0.55f * crag);
                        break;
                    }
                }
                if (m > best)
                {
                    best = m;
                    if (m > h * 0.8f)
                        kind = r.Kind;
                    top = r.Height;
                }
                // ranges join smoothly with the foothills
                h = SmoothMax(h, m, 40f + 0.04f * m);
            }
            return (h, Colour(kind, h, top, x, z, seed).linear);
        }

        private static Color Colour(Kind kind, float h, float top, float x, float z, int seed)
        {
            float n = Fbm(x * 0.004f, z * 0.004f, seed + 21, 3);
            float fine = Fbm(x * 0.02f, z * 0.02f, seed + 23, 2);
            var forest = Color.Lerp(new Color(0.06f, 0.1f, 0.05f), new Color(0.13f, 0.19f, 0.08f), n);
            float t = h / MathF.Max(top, 1f);
            switch (kind)
            {
                case Kind.Hills:
                {
                    // moorland: olive and rust heather, greener in the hollows, trees only low down
                    var moor = Color.Lerp(new Color(0.24f, 0.22f, 0.11f), new Color(0.33f, 0.25f, 0.13f), n);
                    moor = Color.Lerp(moor, new Color(0.17f, 0.2f, 0.09f), fine * 0.6f);
                    return Color.Lerp(forest, moor, Smooth(0.18f, 0.4f, t + 0.15f * (n - 0.5f)));
                }
                case Kind.Pasture:
                {
                    var grass = Color.Lerp(new Color(0.2f, 0.3f, 0.1f), new Color(0.28f, 0.36f, 0.14f), n);
                    return Color.Lerp(grass, forest, Smooth(0.55f, 0.75f, fine) * 0.8f);
                }
                case Kind.Rock or Kind.Limestone or Kind.Snow or Kind.Mesa:
                {
                    var rock = kind == Kind.Limestone
                        ? Color.Lerp(new Color(0.3f, 0.29f, 0.26f), new Color(0.42f, 0.4f, 0.36f), fine)
                        : kind == Kind.Mesa
                            ? Color.Lerp(new Color(0.3f, 0.28f, 0.24f), new Color(0.42f, 0.39f, 0.34f), fine)
                            : Color.Lerp(new Color(0.27f, 0.27f, 0.26f), new Color(0.4f, 0.39f, 0.37f), fine);
                    // layered rock: lighter and darker beds across the faces
                    if (kind is Kind.Mesa or Kind.Limestone)
                        rock *= 0.82f + 0.3f * (0.5f + 0.5f * MathF.Sin(h * (kind == Kind.Mesa ? 0.09f : 0.05f) + 2.5f * n));
                    float treeline = kind == Kind.Mesa ? 0.62f : kind == Kind.Limestone ? 0.42f : 0.38f;
                    var c = Color.Lerp(forest, rock, Smooth(treeline - 0.08f, treeline + 0.08f, t + 0.2f * (n - 0.5f)));
                    if (kind == Kind.Snow)
                        c = Color.Lerp(c, new Color(0.66f, 0.68f, 0.72f), Smooth(0.66f, 0.8f, t + 0.25f * (fine - 0.5f)));
                    else if (kind == Kind.Rock)
                        c = Color.Lerp(c, new Color(0.82f, 0.84f, 0.88f), Smooth(0.86f, 0.94f, t + 0.3f * (fine - 0.5f)) * 0.8f);
                    return c;
                }
                default:
                    return forest;
            }
        }

        private static float SmoothMax(float a, float b, float k)
        {
            float h = Mathf.Clamp01(0.5f + 0.5f * (b - a) / k);
            return Mathf.Lerp(a, b, h) + k * h * (1f - h);
        }

        private static float Smooth(float a, float b, float v)
        {
            float t = Mathf.Clamp01((v - a) / (b - a));
            return t * t * (3f - 2f * t);
        }

        private static float Hash(int x, int z, int s)
        {
            unchecked
            {
                uint h = (uint)(x * 73856093) ^ (uint)(z * 19349663) ^ (uint)(s * 83492791);
                h ^= h >> 13;
                h *= 0x5bd1e995;
                h ^= h >> 15;
                return (h & 0xFFFFFF) / (float)0xFFFFFF;
            }
        }

        private static float Value(float x, float z, int s)
        {
            int ix = (int)MathF.Floor(x), iz = (int)MathF.Floor(z);
            float fx = x - ix, fz = z - iz;
            fx = fx * fx * (3f - 2f * fx);
            fz = fz * fz * (3f - 2f * fz);
            float a = Hash(ix, iz, s), b = Hash(ix + 1, iz, s), c = Hash(ix, iz + 1, s), d = Hash(ix + 1, iz + 1, s);
            return a + (b - a) * fx + (c - a) * fz + (a - b - c + d) * fx * fz;
        }

        private static float Fbm(float x, float z, int s, int octaves)
        {
            float sum = 0f, amp = 0.5f, norm = 0f;
            for (int o = 0; o < octaves; o++)
            {
                sum += Value(x, z, s + o * 17) * amp;
                norm += amp;
                x = x * 2.03f + 5.1f;
                z = z * 2.03f - 3.7f;
                amp *= 0.5f;
            }
            return sum / norm;
        }

        /// <summary>Ridged noise (0..1): sharp crests along the noise's middle line.</summary>
        private static float Ridged(float x, float z, int s, int octaves)
        {
            float sum = 0f, amp = 0.5f, norm = 0f, weight = 1f;
            for (int o = 0; o < octaves; o++)
            {
                float v = 1f - MathF.Abs(Value(x, z, s + o * 31) * 2f - 1f);
                v *= v * weight;
                weight = Mathf.Clamp01(v * 1.5f);
                sum += v * amp;
                norm += amp;
                x = x * 2.1f + 1.3f;
                z = z * 2.1f - 7.9f;
                amp *= 0.5f;
            }
            return sum / norm;
        }
    }
}

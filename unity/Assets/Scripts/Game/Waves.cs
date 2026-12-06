using System;
using UnityEngine;

namespace FishingSim.Game
{
    /// <summary>
    /// The lake's wind waves, computed here and drawn by Waves.cginc: a JONSWAP spectrum for the wind speed and the
    /// map's open fetch (a pond grows short choppy waves, a long lake longer ones), cut into 16 Gerstner components on a
    /// fixed ladder of wavelengths, in pairs crossing either side of the wind (the shorter, the wider). The first
    /// <see cref="VertexWaves"/> move the water mesh, the rest only shape the light. Each point also reads the wave map
    /// (depth and its own fetch, baked once per map by <see cref="SetMap"/>): waves are small under the lee shore and
    /// grow downwind, and in the shallows the long ones feel the bottom, swell a little and die out, so no crest runs
    /// through the beach. <see cref="HeightAt"/> mirrors the vertex shader exactly: the float, the boat and the line ride
    /// these very waves.
    /// </summary>
    public static class Waves
    {
        public const int Count = 16;
        public const int VertexWaves = 8;
        /// <summary>The game's wind, 0..1 (DayCycle).</summary>
        public static float Wind = 0.3f;
        /// <summary>Where the waves run to (the wind blows from the opposite side).</summary>
        public static Vector2 Direction = new(0.8f, 0.6f);
        /// <summary>Gerstner steepness: the horizontal swing as a share of the height (capped so crests never loop).</summary>
        public static float Chop = 1.4f;
        /// <summary>Seconds of water time (the shaders' _WaterTime).</summary>
        public static float Time;

        /// <summary>The wind speed 10 m over the water, m/s.</summary>
        public static float WindSpeed => 0.6f + 11.4f * Mathf.Clamp01(Wind);
        /// <summary>Significant wave height (m) of the open water now.</summary>
        public static float SignificantHeight { get; private set; }
        /// <summary>Peak wavelength (m) of the open water now.</summary>
        public static float PeakLength { get; private set; }
        /// <summary>The open water's fetch (m) on this map, along the wind.</summary>
        public static float OpenFetch { get; private set; } = 800f;
        /// <summary>A typical crest height (the shaders' _WaterAmp: foam, crests, the shore's swash film).</summary>
        public static float Amplitude { get; private set; } = 0.03f;

        private const float G = 9.81f;
        /// <summary>The wave map's fetch channel covers 0..FetchRange metres.</summary>
        public const float FetchRange = 3000f;

        // per wave: direction, wavenumber, phase (_WaveK) and amplitude, horizontal swing, 1/fetch needed, 0 (_WaveA)
        private static readonly Vector4[] K = new Vector4[Count], A = new Vector4[Count];
        private static readonly float[] _length = new float[Count], _angle = new float[Count], _smooth = new float[Count], _energy = new float[Count];
        private static readonly double[] _phase = new double[Count];
        private static float _spectrumWind = -1f, _spectrumFetch = -1f;

        // the wave map (bilinear, clamped: as the GPU reads it)
        private static ushort[]? _map;
        private static int _mw, _mh;
        private static Vector4 _rect = new(-1e6f, -1e6f, 2e6f, 2e6f);
        private static float _maxDepth = 16f;
        private static Texture2D? _mapTex, _blank;

        private static readonly int TimeId = Shader.PropertyToID("_WaterTime"), AmpId = Shader.PropertyToID("_WaterAmp"),
            DirId = Shader.PropertyToID("_WaterDir"), ChopId = Shader.PropertyToID("_WaterChop"),
            KId = Shader.PropertyToID("_WaveK"), AId = Shader.PropertyToID("_WaveA"),
            MapId = Shader.PropertyToID("_WaveMap"), RectId = Shader.PropertyToID("_WaveMapRect"),
            ParamsId = Shader.PropertyToID("_WaveMapParams");

        static Waves()
        {
            Ladder(6f, 1);
        }

        /// <summary>
        /// The wavelength ladder for a map: 8 rungs of x0.7 down from a little above the longest peak the map's
        /// strongest wind raises, two waves on each rung running either side of the wind at slightly different lengths
        /// (crossing, they break the crests into short ones as a wind sea has; one wave a rung drew long parallel
        /// stripes), each nudged and turned by the map's seed, so the pattern differs from map to map and never repeats
        /// on a short period. Fixed while the map is open (changing wavelengths would slide the far water).
        /// </summary>
        private static void Ladder(float top, int seed)
        {
            var rng = new System.Random(seed * 7919 + 17);
            float l = top;
            for (int rung = 0; rung < Count / 2; rung++)
            {
                // spreading round the wind: tighter for the long waves, wider for the short chop
                float spread = Mathf.Lerp(0.5f, 0.95f, rung / (Count / 2 - 1f));
                float skew = (float)(rng.NextDouble() - 0.5) * 0.5f;
                for (int side = 0; side < 2; side++)
                {
                    int i = rung * 2 + side;
                    _length[i] = l * (side == 0 ? 1.04f : 0.95f) * (0.97f + 0.06f * (float)rng.NextDouble());
                    _angle[i] = skew + (side == 0 ? 1f : -1f) * spread * (0.55f + 0.45f * (float)rng.NextDouble());
                    _phase[i] = rng.NextDouble() * Math.PI * 2.0;
                }
                l *= 0.7f;
            }
            _spectrumWind = -1f;
        }

        /// <summary>Fetch-limited JONSWAP: peak frequency (Hz) and significant height (m) for wind U over fetch F.</summary>
        private static (float Fp, float Hs) Jonswap(float u, float fetch)
        {
            float x = Mathf.Max(G * fetch / (u * u), 1f);
            float fp = 3.5f * G / u * Mathf.Pow(x, -0.33f);
            fp = Mathf.Max(fp, 0.14f * G / u);                     // never past a fully developed sea (Pierson-Moskowitz)
            float hs = Mathf.Min(0.0016f * Mathf.Sqrt(x) * u * u / G, 0.21f * u * u / G);
            return (fp, hs);
        }

        private static float LengthOf(float f) => G / (2f * Mathf.PI * f * f);

        /// <summary>Spreads the current wind's spectrum over the ladder (amplitudes, swings, the fetch each wave needs).</summary>
        private static void Spectrum()
        {
            float u = WindSpeed;
            var (fp, hs) = Jonswap(u, OpenFetch);
            SignificantHeight = hs;
            PeakLength = LengthOf(fp);
            float alpha = 0.076f * Mathf.Pow(Mathf.Max(G * OpenFetch / (u * u), 1f), -0.22f);
            float sum = 0f;
            var e = _energy;
            for (int i = 0; i < Count; i++)
            {
                float k = 2f * Mathf.PI / _length[i];
                float f = Mathf.Sqrt(G * k) / (2f * Mathf.PI);
                float sigma = f <= fp ? 0.07f : 0.09f;
                float r = Mathf.Exp(-(f - fp) * (f - fp) / (2f * sigma * sigma * fp * fp));
                // a milder peak than the open sea's 3.3: a lake's short fetch and gusts spread it, and on 12 rungs a
                // sharp peak left one or two waves alone (the water ran in regular stripes)
                float s = alpha * G * G * Mathf.Pow(2f * Mathf.PI, -4f) * Mathf.Pow(f, -5f) * Mathf.Exp(-1.25f * Mathf.Pow(fp / f, 4f)) * Mathf.Pow(1.6f, r);
                e[i] = s * f * 0.089f;                               // half the band each rung stands for (a log ladder)
            }
            // each rung also stands for the energy between it and its neighbours (the same side's wave a rung up and down)
            for (int i = 0; i < Count; i++)
            {
                float lo = i > 1 ? e[i - 2] : e[i], hi = i + 2 < Count ? e[i + 2] : e[i];
                _smooth[i] = 0.25f * lo + 0.5f * e[i] + 0.25f * hi;
            }
            for (int i = 0; i < Count; i++)
            {
                e[i] = _smooth[i];
                sum += e[i];
            }
            // scaled to the fetch-limited Hs = 4 sqrt(m0)
            float scale = sum > 1e-12f ? (hs / 4f) * (hs / 4f) / sum : 0f;
            float vertexSq = 0f;
            for (int i = 0; i < Count; i++)
            {
                float a = Mathf.Sqrt(2f * e[i] * scale);
                // the light-only chop is drawn on top of the ripple maps and steepened near the camera by Water.shader:
                // at full strength it glittered as hard bright lines
                if (i >= VertexWaves)
                    a *= 0.5f;
                float k = 2f * Mathf.PI / _length[i];
                // the horizontal swing: Chop x height, but the vertex waves together never fold (sum of k x swing < 0.85)
                float swing = Mathf.Min(Chop * a, 0.85f / (k * (i < VertexWaves ? VertexWaves : Count - VertexWaves)));
                // the fetch this wave needs to grow fully: where the fetch-limited peak falls to its frequency
                float f = Mathf.Sqrt(G * k) / (2f * Mathf.PI);
                float need = u * u / G * Mathf.Pow(3.5f * G / (u * f), 1f / 0.33f);
                A[i] = new Vector4(a, swing, 1f / Mathf.Clamp(need, 2f, 1e5f), 0f);
                if (i < VertexWaves)
                    vertexSq += a * a;
            }
            Amplitude = Mathf.Max(1.4f * Mathf.Sqrt(vertexSq), 0.004f);
            _spectrumWind = Wind;
            _spectrumFetch = OpenFetch;
        }

        /// <summary>Once a frame: advances the phases and sets the shaders' globals.</summary>
        public static void Push(float dt)
        {
            Time += dt;
            if (Mathf.Abs(Wind - _spectrumWind) > 0.002f || _spectrumFetch != OpenFetch)
                Spectrum();
            var w = Direction.normalized;
            for (int i = 0; i < Count; i++)
            {
                float k = 2f * Mathf.PI / _length[i];
                double omega = Math.Sqrt(G * k);
                _phase[i] = (_phase[i] - omega * dt) % (Math.PI * 2.0);
                float c = Mathf.Cos(_angle[i]), s = Mathf.Sin(_angle[i]);
                K[i] = new Vector4(w.x * c - w.y * s, w.x * s + w.y * c, k, (float)_phase[i]);
            }
            Shader.SetGlobalFloat(TimeId, Time);
            Shader.SetGlobalFloat(AmpId, Amplitude);
            Shader.SetGlobalVector(DirId, new Vector4(w.x, w.y, 0f, 0f));
            Shader.SetGlobalFloat(ChopId, Chop);
            Shader.SetGlobalVectorArray(KId, K);
            Shader.SetGlobalVectorArray(AId, A);
            if (_mapTex == null)
            {
                // no map yet: deep open water everywhere
                if (_blank == null)
                {
                    _blank = new Texture2D(1, 1, TextureFormat.RG32, false, true) { name = "WaveMapBlank" };
                    _blank.SetPixelData(new ushort[] { ushort.MaxValue, ushort.MaxValue }, 0);
                    _blank.Apply(false, true);
                }
                Shader.SetGlobalTexture(MapId, _blank);
                Shader.SetGlobalVector(RectId, new Vector4(-1e6f, -1e6f, 2e6f, 2e6f));
                Shader.SetGlobalVector(ParamsId, new Vector4(_maxDepth, FetchRange, 0f, 0f));
            }
        }

        /// <summary>
        /// The map's wave map from WorldView's depth raster (depth / maxDepth as 16 bits, cells of `cell` metres from
        /// (x0, z0)): the fetch of every water cell measured upwind to the shore (water reaching past the map's edge
        /// goes on for another 1.5 km), smoothed, and the open fetch (the 80th percentile over the water) that sets the
        /// spectrum. Also lays out the wavelength ladder for the map.
        /// </summary>
        public static void SetMap(ushort[] depth, int w, int h, float x0, float z0, float cell, float maxDepth, int seed)
        {
            var dir = Direction.normalized;
            var fetch = new float[w * h];
            // cells in the order the waves reach them: each takes the fetch of the cell one step upwind (nearest)
            var order = new int[w * h];
            var key = new float[w * h];
            for (int j = 0; j < h; j++)
                for (int i = 0; i < w; i++)
                {
                    int n = j * w + i;
                    order[n] = n;
                    key[n] = (i * dir.x + j * dir.y) * cell;
                }
            Array.Sort(key, order);
            foreach (int n in order)
            {
                if (depth[n] == 0)
                {
                    fetch[n] = 0f;
                    continue;
                }
                int i = n % w, j = n / w;
                float ui = i - dir.x, uj = j - dir.y;
                int ni = Mathf.RoundToInt(ui), nj = Mathf.RoundToInt(uj);
                if (ni < 0 || nj < 0 || ni >= w || nj >= h)
                    fetch[n] = cell + 1500f;
                else
                    fetch[n] = cell + fetch[nj * w + ni];
            }
            // two passes of a 3x3 blur over the water (the nearest-cell steps drew stairs); land stays 0
            var tmp = new float[w * h];
            for (int pass = 0; pass < 2; pass++)
            {
                for (int j = 0; j < h; j++)
                    for (int i = 0; i < w; i++)
                    {
                        int n = j * w + i;
                        if (depth[n] == 0)
                        {
                            tmp[n] = 0f;
                            continue;
                        }
                        float s = 0f, c = 0f;
                        for (int dj = -1; dj <= 1; dj++)
                            for (int di = -1; di <= 1; di++)
                            {
                                int a = Mathf.Clamp(i + di, 0, w - 1), b = Mathf.Clamp(j + dj, 0, h - 1);
                                int m = b * w + a;
                                if (depth[m] == 0)
                                    continue;
                                s += fetch[m];
                                c += 1f;
                            }
                        tmp[n] = s / c;
                    }
                (fetch, tmp) = (tmp, fetch);
            }
            int water = 0;
            for (int n = 0; n < fetch.Length; n++)
                if (depth[n] != 0)
                    tmp[water++] = fetch[n];
            float open = 400f;
            if (water > 0)
            {
                Array.Sort(tmp, 0, water);
                open = tmp[Mathf.Min(water - 1, (int)(water * 0.8f))];
            }
            OpenFetch = Mathf.Clamp(open, 30f, FetchRange);
            var map = new ushort[w * h * 2];
            for (int n = 0; n < w * h; n++)
            {
                map[n * 2] = depth[n];
                map[n * 2 + 1] = (ushort)Mathf.RoundToInt(Mathf.Clamp01(fetch[n] / FetchRange) * ushort.MaxValue);
            }
            _map = map;
            _mw = w;
            _mh = h;
            _rect = new Vector4(x0, z0, w * cell, h * cell);
            _maxDepth = maxDepth;
            if (_mapTex != null)
                UnityEngine.Object.Destroy(_mapTex);
            _mapTex = new Texture2D(w, h, TextureFormat.RG32, false, true)
            {
                name = "WaveMap", wrapMode = TextureWrapMode.Clamp, filterMode = FilterMode.Bilinear,
            };
            _mapTex.SetPixelData(map, 0);
            _mapTex.Apply(false, true);
            Shader.SetGlobalTexture(MapId, _mapTex);
            Shader.SetGlobalVector(RectId, _rect);
            Shader.SetGlobalVector(ParamsId, new Vector4(_maxDepth, FetchRange, 0f, 0f));
            // the ladder: from 1.3x the peak of the strongest wind over this open fetch
            float top = Mathf.Clamp(LengthOf(Jonswap(12f, OpenFetch).Fp) * 1.3f, 1.2f, 14f);
            Ladder(top, seed);
            Spectrum();
            Debug.Log($"Waves: open fetch {OpenFetch:F0} m, longest wave {top:F1} m, peak now {PeakLength:F2} m, Hs {SignificantHeight * 100f:F1} cm");
        }

        /// <summary>Depth (m) and fetch (m) at a point, read as the GPU reads the wave map (bilinear, clamped).</summary>
        public static Vector2 SiteAt(float x, float z)
        {
            if (_map == null)
                return new Vector2(_maxDepth, FetchRange);
            float u = (x - _rect.x) / _rect.z * _mw - 0.5f, v = (z - _rect.y) / _rect.w * _mh - 0.5f;
            int i0 = Mathf.FloorToInt(u), j0 = Mathf.FloorToInt(v);
            float fu = u - i0, fv = v - j0;
            int i1 = Mathf.Clamp(i0 + 1, 0, _mw - 1), j1 = Mathf.Clamp(j0 + 1, 0, _mh - 1);
            i0 = Mathf.Clamp(i0, 0, _mw - 1);
            j0 = Mathf.Clamp(j0, 0, _mh - 1);
            float D(int i, int j, int c) => _map[(j * _mw + i) * 2 + c] / 65535f;
            float d = Mathf.Lerp(Mathf.Lerp(D(i0, j0, 0), D(i1, j0, 0), fu), Mathf.Lerp(D(i0, j1, 0), D(i1, j1, 0), fu), fv);
            float f = Mathf.Lerp(Mathf.Lerp(D(i0, j0, 1), D(i1, j0, 1), fu), Mathf.Lerp(D(i0, j1, 1), D(i1, j1, 1), fu), fv);
            return new Vector2(d * _maxDepth, f * FetchRange);
        }

        /// <summary>
        /// How much of wave i stands at a site (Waves.cginc wave_scale): the fetch it needs to grow, then the bottom: a
        /// wave feels it below kh ~ 1, swells a little (shoaling) and fades out towards the waterline (a trace is kept
        /// for the swash on the beach).
        /// </summary>
        private static float Scale(int i, Vector2 site)
        {
            float grown = Mathf.Sqrt(Mathf.Clamp01(Mathf.Max(site.y, 6f) * A[i].z));
            float kh = K[i].z * site.x;
            float s = Mathf.Clamp01(kh * 1.25f);
            float bottom = s * s * (3f - 2f * s) * (1f + 0.9f * s * (1f - s));
            return grown * Mathf.Max(bottom, 0.08f);
        }

        private static Vector3 Gerstner(Vector2 p)
        {
            var site = SiteAt(p.x, p.y);
            var d = Vector3.zero;
            for (int i = 0; i < VertexWaves; i++)
            {
                float s = Scale(i, site);
                float f = K[i].z * (K[i].x * p.x + K[i].y * p.y) + K[i].w;
                float cs = Mathf.Cos(f), sn = Mathf.Sin(f);
                d.x += K[i].x * A[i].y * s * cs;
                d.z += K[i].y * A[i].y * s * cs;
                d.y += A[i].x * s * sn;
            }
            return d;
        }

        /// <summary>The water's height over the world point (x, z) (one step back to the rest point, as water_height()).</summary>
        public static float HeightAt(float x, float z, float unusedTime = 0f)
        {
            var p = new Vector2(x, z);
            var g = Gerstner(p);
            var rest = p - new Vector2(g.x, g.z);
            return Gerstner(rest).y;
        }
    }
}

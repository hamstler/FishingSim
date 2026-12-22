using System;
using System.Collections.Generic;
using FishingSim.Compat;
using FishingSim.Data;

namespace FishingSim.Game;

/// <summary>
/// The map's shape: the lake's outline and depth, the land's height (hills, knolls, hollows, the mountain rim), the
/// ground's colour and where the angler may walk. A port of the Godot game's World/LakeBed (its maths, unchanged) without
/// the village layout; pure, so it can be computed off the main thread.
/// </summary>
public sealed class Lake
{
    public float XMin => _terrain?.XMin ?? -190f;
    public float XMax => _terrain?.XMax ?? 190f;
    public float ZMin => _terrain?.ZMin ?? -220f;
    public float ZMax => _terrain?.ZMax ?? 100f;
    public float Width => XMax - XMin;
    public float Length => ZMax - ZMin;
    public const float ForestMargin = 35f;
    public const float ShoreTaper = 6f;
    public const float WadeDepth = 0.5f;

    public static readonly string[] LocationPaths =
    {
        "res://data/locations/jezioro.tres",
        "res://data/locations/staw.tres",
        "res://data/locations/zatoka.tres",
        "res://data/locations/gory.tres",
        "res://data/locations/starorzecze.tres",
        "res://data/locations/jezioro_brzosz.tres",
        "res://data/locations/wyrobisko.tres",
        "res://data/locations/pojezierze.tres",
        "res://data/locations/rozlewisko.tres",
        "res://data/locations/zapora.tres",
    };

    private readonly Noise _noise = new(1234, 0.01f);
    private readonly LakeTerrain? _terrain;
    internal bool HasBakedTerrain => _terrain != null;
    internal bool HasAuthoredHabitats => _terrain?.HasHabitats == true;
    internal float ChartDepth => _terrain?.MaxDepth ?? Location.MaxDepth;
    internal float TerrainStep => _terrain?.Step ?? 2.5f;
    /// <summary>World metres per baked metre of this map's terrain (1 without one).</summary>
    internal float WorldScale => _terrain?.Scale ?? 1f;
    private readonly List<(float X, float Z, float Rx, float Rz)> _lobes = new();
    private readonly List<(float X, float Z, float R)> _islands = new();
    private readonly List<(Vector2 P, float R)> _flat = new();
    private readonly List<(Vector2 C, float R, float H)> _pads = new();
    private readonly List<(Vector2 A, Vector2 B)> _paths = new();
    private readonly List<(Vector2 A, Vector2 B, float Half)> _cobbles = new();
    private readonly List<(float X, float Z, float R)> _reach = new();
    private readonly List<(float X, float Z, float Cos, float Sin, float HalfLength, float Deck)> _bridges = new();

    /// <summary>How far from the water the angler may walk (the user: at most 10 m) where nothing else is worth going to.</summary>
    public const float ShoreReach = 10f;

    /// <summary>The village's buildings and props (LocationData.Buildings).</summary>
    public List<BuildingSpec> Specs { get; } = new();
    public float PlazaHeight { get; private set; } = 1.25f;

    public LocationData Location { get; }

    public Lake(LocationData loc) : this(loc, null) { }

    internal Lake(LocationData loc, LakeTerrain? terrain)
    {
        Location = loc;
        _terrain = terrain;
        foreach (var entry in loc.Lobes)
            if (LocationData.Numbers(entry) is { Length: >= 4 } n)
                _lobes.Add((n[0], n[1], n[2], n[3]));
        foreach (var entry in loc.Islands)
            if (LocationData.Numbers(entry) is { Length: >= 3 } n)
                _islands.Add((n[0], n[1], n[2]));
        foreach (var entry in loc.Landmarks)
            if (entry.StartsWith("bridge,", StringComparison.Ordinal) &&
                LocationData.Numbers(entry.Substring(7)) is { Length: >= 4 } bridge && bridge[3] > 0f)
            {
                float angle = bridge[2] * MathF.PI / 180f;
                _bridges.Add((bridge[0], bridge[1], MathF.Cos(angle), MathF.Sin(angle), bridge[3] * 0.5f, 0.93f));
            }
        _flat.Add((loc.PlazaCenter, 14f));
        Specs.AddRange(loc.BuildingSpecs());
        foreach (var spec in Specs)
            _flat.Add((spec.Position, spec.PadRadius + 2f));
        // Level pads under the square and every building (World/LakeBed.LayoutFor), and the paths: pier to square,
        // streets, each door to the nearest street.
        var plaza = loc.PlazaCenter;
        PlazaHeight = MathF.Max(NaturalHeight(plaza.X, plaza.Y), 1.25f);
        _pads.Add((plaza, 6f, PlazaHeight));
        foreach (var spec in Specs)
            if (spec.PadRadius > 0f)
            {
                var p = spec.Position;
                float ground = VillageGround(p.X, p.Y, NaturalHeight(p.X, p.Y));
                _pads.Add((p, spec.PadRadius, MathF.Max(ground, 1.25f)));
            }
        _paths.Add((new Vector2(0f, 6f), plaza));
        var streets = new List<(Vector2, Vector2)>();
        foreach (var entry in loc.Streets)
            if (LocationData.Numbers(entry) is { Length: >= 4 } n)
                streets.Add((new Vector2(n[0], n[1]), new Vector2(n[2], n[3])));
        _paths.AddRange(streets);
        // cobbled: the streets (1.6 m either side) and every door's path to its street (0.9 m), the square whole
        foreach (var (a, b) in streets)
            _cobbles.Add((a, b, 1.6f));
        foreach (var spec in Specs)
        {
            if (!spec.IsFunctional && !spec.IsDwelling)
                continue;
            var door = spec.DoorPoint(plaza);
            var to = plaza;
            float best = door.DistanceTo(plaza);
            foreach (var (a, b) in streets)
            {
                var q = Closest(a, b, door);
                if (door.DistanceTo(q) < best)
                    (best, to) = (door.DistanceTo(q), q);
            }
            _paths.Add((to, door));
            _cobbles.Add((to, door, 0.9f));
        }

        // what may be visited further from the water: the square, every building with a margin round it, the map's sights
        _reach.Add((plaza.X, plaza.Y, 24f));
        foreach (var spec in Specs)
            _reach.Add((spec.Position.X, spec.Position.Y, spec.PadRadius + 9f));
        foreach (var entry in loc.Landmarks)
        {
            var parts = entry.Split(',');
            if (parts.Length >= 3 && float.TryParse(parts[1], System.Globalization.NumberStyles.Float, System.Globalization.CultureInfo.InvariantCulture, out float lx)
                && float.TryParse(parts[2], System.Globalization.NumberStyles.Float, System.Globalization.CultureInfo.InvariantCulture, out float lz))
                _reach.Add((lx, lz, parts[0].Trim() == "dike" ? 40f : 18f));
        }
    }

    /// <summary>
    /// The playable ground: within <see cref="ShoreReach"/> of the water, on the paths (the pier to the square, the
    /// streets, the doors), on the square, round the buildings and the map's sights. The rest is scenery.
    /// </summary>
    public bool InReach(float x, float z)
    {
        if (InsideMetres(x, z) >= -ShoreReach)
            return true;
        foreach (var (rx, rz, r) in _reach)
            if ((x - rx) * (x - rx) + (z - rz) * (z - rz) <= r * r)
                return true;
        return PathDistance(x, z) <= 3.5f;
    }

    private static Vector2 Closest(Vector2 a, Vector2 b, Vector2 p)
    {
        var ab = b - a;
        float t = Math.Clamp((p - a).Dot(ab) / MathF.Max(ab.Dot(ab), 1e-6f), 0f, 1f);
        return a + ab * t;
    }

    /// <summary>True on or near a building's pad, the square or a path: no trees, bushes or stones there.</summary>
    public bool Built(float x, float z, float margin = 3f)
    {
        var p = new Vector2(x, z);
        foreach (var (c, r, _) in _pads)
            if (p.DistanceTo(c) < r + margin)
                return true;
        return PathDistance(x, z) < 2.2f;
    }

    /// <summary>Whether a village item without a pad (a street lamp, a signpost, a well...) stands within r metres.</summary>
    public bool NearItem(float x, float z, float r)
    {
        var p = new Vector2(x, z);
        foreach (var spec in Specs)
            if (spec.PadRadius <= 0f && p.DistanceTo(spec.Position) < r)
                return true;
        return false;
    }

    /// <summary>Signed distance (m) to the nearest building pad's edge (negative on a pad).</summary>
    public float PadDistance(float x, float z)
    {
        var p = new Vector2(x, z);
        float best = float.MaxValue;
        foreach (var (c, r, _) in _pads)
            best = MathF.Min(best, p.DistanceTo(c) - r);
        return best;
    }

    /// <summary>
    /// How much of the photographed grounds lies at a point (LakeBed.GroundAt): x sand, y path, z forest floor,
    /// w lake bed; the meadow is the rest, rock and snow come from slope and height in the terrain shader.
    /// </summary>
    public (float Sand, float Path, float Forest, float Bed) GroundAt(float x, float z, float h)
    {
        float gravel = 0f, wetland = 0f;
        bool authored = _terrain != null && _terrain.TryHabitat(x, z, out _, out gravel, out wetland);
        if (!authored)
            gravel = 1f;
        float bottomSand = gravel * (1f - Smooth(0.25f, 1.6f, -h));
        if (h <= -0.3f)
            return (bottomSand, 0f, 0f, 1f - bottomSand);
        float sand = (1f - Smooth(0.5f, authored ? 0.95f + gravel * 1.15f : 1.25f, h)) * gravel;
        float path = h > 0.25f ? (1f - Smooth(0.8f, 2.0f, PathDistance(x, z))) * 0.95f * Smooth(0.25f, 0.6f, h) : 0f;
        path = MathF.Max(path, (1f - Smooth(-2.5f, 0.8f, PadDistance(x, z))) * 0.5f * Smooth(0.6f, 1.2f, h));
        float threshold = -0.08f + (1f - Location.TreeDensity) * 0.5f;
        float forest = Smooth(threshold - 0.04f, threshold + 0.14f, ForestDensity(x, z)) * Smooth(1.2f, 2.6f, h) * 0.95f;
        forest *= 1f - path;
        sand *= 1f - path;
        float sum = sand + path + forest;
        if (sum > 1f)
        {
            sand /= sum;
            path /= sum;
            forest /= sum;
        }
        float bed = wetland * (1f - Smooth(0.05f, 0.8f, h)) * (1f - sand - path - forest);
        float dry = Smooth(-0.3f, 0.35f, h);
        return (bottomSand + (sand - bottomSand) * dry, path * dry, forest * dry,
            (1f - bottomSand) * (1f - dry) + bed * dry);
    }

    /// <summary>
    /// How much of a point is cobbled (0..1): the village's streets, the paths from the doors and the square (the
    /// user: cobbled paths from door to door); the lane from the pier to the square stays earth. The terrain shader
    /// lays the stones (rounded fieldstones on the streets, arcs round the square).
    /// </summary>
    public float CobbleAt(float x, float z, float h)
    {
        if (h < 0.4f)
            return 0f;
        float inland = -InsideMetres(x,z);
        if (inland <= 5f) return 0f;
        var plaza = Location.PlazaCenter;
        float c = 1f - Smooth(6.5f, 7.5f, new Vector2(x, z).DistanceTo(plaza));
        foreach (var (a, b, half) in _cobbles)
            c = MathF.Max(c, 1f - Smooth(half - 0.25f, half + 0.25f, SegmentDistance(x, z, a.X, a.Y, b.X, b.Y)));
        return c * Smooth(5f, 9f, inland);
    }

    /// <summary>Distance (m) to the nearest path or street.</summary>
    public float PathDistance(float x, float z)
    {
        float best = float.MaxValue;
        foreach (var (a, b) in _paths)
            best = MathF.Min(best, SegmentDistance(x, z, a.X, a.Y, b.X, b.Y));
        return best;
    }

    /// <summary>The ground eases part way to the square's level near the village (LakeBed.VillageGround).</summary>
    private float VillageGround(float x, float z, float h)
    {
        float d = new Vector2(x, z).DistanceTo(Location.PlazaCenter);
        if (d > 70f)
            return h;
        float w = (1f - Smooth(18f, 55f, d)) * 0.55f * Smooth(5f, 14f, -InsideMetres(x, z));
        return h + (PlazaHeight - h) * w;
    }

    public float ForestDensity(float x, float z)
    {
        float local = _noise.Get(x * 1.2f + 99f, z * 1.2f + 99f);
        if (_terrain != null && _terrain.TryHabitat(x, z, out float forest, out _, out _))
            return (forest - 0.43f) * 1.5f + local * 0.35f;
        return local;
    }

    internal float WetlandAt(float x, float z) =>
        _terrain != null && _terrain.TryHabitat(x, z, out _, out _, out float wetland) ? wetland : -1f;

    internal bool TryShorePoint(Random rng, out float x, out float z)
    {
        x = z = 0f;
        return _terrain != null && _terrain.TryShorePoint(rng, out x, out z);
    }
    public float NoiseAt(float x, float z) => _noise.Get(x, z);

    /// <summary>Signed distance (m) from the waterline: positive inside the lake, negative on land.</summary>
    public float InsideMetres(float x, float z)
    {
        if (_terrain != null && _terrain.TryShore(x, z, out float shore))
            return shore;
        var loc = Location;
        float dx = MathF.Abs(x / loc.OutlineRx);
        float dz = MathF.Abs((z - loc.OutlineCz) / loc.OutlineRz);
        float p = 2f * MathF.Max(loc.Squareness, 1f);
        float e = MathF.Pow(MathF.Pow(dx, p) + MathF.Pow(dz, p), 1f / p);
        e += _noise.Get(x * 2f, z * 2f) * 0.06f * Smooth(8f, 40f, MathF.Abs(x));
        float inside = (1f - e) * MathF.Min(loc.OutlineRx, loc.OutlineRz);
        foreach (var (lx0, lz0, rx, rz) in _lobes)
        {
            float lx = (x - lx0) / rx, lz = (z - lz0) / rz;
            float le = MathF.Sqrt(lx * lx + lz * lz) + _noise.Get(x * 2.3f + 50f, z * 2.3f) * 0.08f;
            inside = MathF.Max(inside, (1f - le) * MathF.Min(rx, rz));
        }
        foreach (var (ix, iz, r) in _islands)
        {
            float d = MathF.Sqrt((x - ix) * (x - ix) + (z - iz) * (z - iz)) + _noise.Get(x * 4f, z * 4f + 90f) * r * 0.25f;
            inside = MathF.Min(inside, d - r);
        }
        return inside;
    }

    public float DepthAt(float x, float z)
    {
        if (_terrain != null && _terrain.TryHeight(x, z, out float height))
            return MathF.Max(0f, -height);
        var loc = Location;
        float inside = InsideMetres(x, z);
        if (inside <= 0f)
            return 0f;
        float lin = 0.6f + inside * loc.Slope;
        const float k = 3f;
        float hh = MathF.Max(k - MathF.Abs(lin - loc.MaxDepth), 0f) / k;
        float d = MathF.Min(lin, loc.MaxDepth) - hh * hh * k * 0.25f;
        float hx = x - loc.HolePos.X, hz = z - loc.HolePos.Y;
        d += loc.HoleDepth * MathF.Exp(-(hx * hx + hz * hz) / (2f * loc.HoleRadius * loc.HoleRadius));
        float bx = x - loc.BarPos.X, bz = z - loc.BarPos.Y;
        d -= loc.BarHeight * MathF.Exp(-(bx * bx + bz * bz) / (2f * loc.BarRadius * loc.BarRadius));
        d = MathF.Max(d, 0.5f);
        return d * Smooth(0f, 1f, Math.Clamp(inside / ShoreTaper, 0f, 1f));
    }

    public float PlayDistance(float x, float z)
    {
        float r = MathF.Min(60f, MathF.Min(Width, Length) * 0.5f);
        float cx = (XMin + XMax) * 0.5f, cz = (ZMin + ZMax) * 0.5f;
        float qx = MathF.Abs(x - cx) - Width * 0.5f + r, qz = MathF.Abs(z - cz) - Length * 0.5f + r;
        float outside = MathF.Sqrt(MathF.Max(qx, 0f) * MathF.Max(qx, 0f) + MathF.Max(qz, 0f) * MathF.Max(qz, 0f));
        return outside + MathF.Min(MathF.Max(qx, qz), 0f) - r + _noise.Get(x * 0.8f + 300f, z * 0.8f) * 7f;
    }

    private static float Hash(int x, int z, int k, int seed)
    {
        unchecked
        {
            uint h = (uint)(x * 73856093) ^ (uint)(z * 19349663) ^ (uint)(k * 83492791) ^ (uint)(seed * 2654435761u);
            h ^= h >> 13;
            h *= 0x5bd1e995;
            h ^= h >> 15;
            return (h & 0xFFFFFF) / (float)0xFFFFFF;
        }
    }

    public int Seed
    {
        get
        {
            int h = 17;
            foreach (char c in Location.SeedKey)
                h = unchecked(h * 31 + c);
            return h;
        }
    }

    /// <summary>Domes on a grid of cells (hills, knolls, hollows share the shape, differ in size and odds).</summary>
    private float Domes(float x, float z, float cell, int seed, float odds, float rMin, float rSpan, float stretchMin,
        Func<float, float, float> height, bool max)
    {
        int cx = (int)MathF.Floor(x / cell), cz = (int)MathF.Floor(z / cell);
        float h = 0f;
        for (int dz = -1; dz <= 1; dz++)
            for (int dx = -1; dx <= 1; dx++)
            {
                int ix = cx + dx, iz = cz + dz;
                if (Hash(ix, iz, 1, seed) > odds)
                    continue;
                float hx = (ix + Hash(ix, iz, 2, seed)) * cell, hz = (iz + Hash(ix, iz, 3, seed)) * cell;
                float radius = rMin + rSpan * Hash(ix, iz, 4, seed);
                float a = Hash(ix, iz, 6, seed) * MathF.PI, stretch = stretchMin + (1f - stretchMin) * Hash(ix, iz, 7, seed);
                float px = x - hx, pz = z - hz;
                float u = (px * MathF.Cos(a) + pz * MathF.Sin(a)) / radius;
                float v = (-px * MathF.Sin(a) + pz * MathF.Cos(a)) / (radius * stretch);
                float d2 = u * u + v * v;
                if (d2 >= 1f)
                    continue;
                float top = height(Hash(ix, iz, 5, seed), radius * stretch);
                float k = 1f - d2;
                if (max)
                    h = MathF.Max(h, top * k * k * (3f - 2f * k));
                else
                    h += top * k * k;
            }
        return h;
    }

    public float HillsAt(float x, float z)
    {
        float scale = 0.45f + 0.55f * Location.HillScale;
        return Domes(x, z, 46f, Seed, 0.75f, 12f, 26f, 0.55f,
            (r, size) => MathF.Min((1.2f + 8f * MathF.Pow(r, 1.5f)) * scale, 0.45f * size), false);
    }

    public float KnollsAt(float x, float z) => Domes(x, z, 19f, Seed + 7121, 0.66f, 5f, 8f, 0.5f,
        (r, size) => MathF.Min(0.4f + 1.6f * r, 0.25f * size), false);

    public float HollowsAt(float x, float z) => Domes(x, z, 31f, Seed + 3307, 0.5f, 6f, 12f, 0.55f,
        (r, size) => MathF.Min(0.5f + 2.2f * r, 0.22f * size), true);

    private float Unflattened(float x, float z)
    {
        float k = 1f;
        var p = new Vector2(x, z);
        foreach (var (c, r) in _flat)
            k = MathF.Min(k, Smooth(r, r + 12f, p.DistanceTo(c)));
        return k;
    }

    private float VillageShare(float x, float z) =>
        1f - Smooth(30f, 70f, new Vector2(x, z).DistanceTo(Location.PlazaCenter));

    /// <summary>The ground's height (negative = the lake bed under the water level 0), levelled under the village.</summary>
    public float HeightAt(float x, float z)
    {
        float h = NaturalHeight(x, z);
        // The same relief drives the mesh, footsteps and scatter. Fade at
        // the waterline and paths, then let the existing pads flatten it.
        if (h > .015f && h < 3.8f && !OnPier(x, z))
        {
            float bank = Smooth(.015f, .32f, h) * (1f - Smooth(1.7f, 3.8f, h));
            if (bank > 0f)
            {
                float ridges = _noise.Get(13f * x + 117f, 13f * z - 39f);
                float folds = _noise.Get(31f * x - 94f, 31f * z + 52f);
                float relief = .085f + .38f * ridges + .14f * folds;
                h += MathF.Max(-.42f * h, relief) * bank * Smooth(1.2f, 3.8f, PathDistance(x, z));
            }
        }
        if (h < 0f || _pads.Count == 0)
            return h;
        h = VillageGround(x, z, h);
        var p = new Vector2(x, z);
        foreach (var (c, r, height) in _pads)
        {
            float d = p.DistanceTo(c);
            float t = 1f - Smooth(r * 0.75f, r * 1.6f, d);
            if (t > 0f)
                h += (height - h) * t;
        }
        return h;
    }

    /// <summary>Terrain height without the levelled pads.</summary>
    public float NaturalHeight(float x, float z)
    {
        if (_terrain != null && _terrain.TryHeight(x, z, out float height))
            return height;
        var loc = Location;
        float inside = InsideMetres(x, z);
        if (inside > 0f)
            return -DepthAt(x, z);
        float sd = -inside;
        float hill = loc.HillScale;
        float h = 1.05f * Smooth(0f, 4f, sd);
        h += 0.045f * MathF.Pow(Math.Clamp(sd - 8f, 0f, 90f), 1.25f) * hill;
        h += _noise.Get(x * 1.5f, z * 1.5f) * 3f * hill * Math.Clamp(sd / 40f, 0f, 1f);
        h += _noise.Get(x * 8f, z * 8f) * 0.4f * Math.Clamp(sd / 10f, 0f, 1f);
        h += _noise.Get(x * 3.6f + 51f, z * 3.6f - 17f) * 1.6f * Math.Clamp((sd - 4f) / 16f, 0f, 1f);
        float free = Unflattened(x, z);
        float village = VillageShare(x, z);
        h += HillsAt(x, z) * Smooth(8f, 30f, sd) * free * (1f - 0.5f * village);
        h += KnollsAt(x, z) * Smooth(4f, 12f, sd) * (0.35f + 0.65f * free);
        float hollow = HollowsAt(x, z) * Smooth(9f, 22f, sd) * free * (1f - 0.4f * village);
        h = MathF.Max(h - hollow, MathF.Min(h, 0.9f));
        return h + (1.8f - h) * Smooth(22f, 48f, sd)
            + loc.BankRelief(x, z) * Smooth(0f, 5f, sd) * free;
    }

    /// <summary>The pier is left out for now (the user: every map different, no shared pier); its code stays.</summary>
    public static bool PierBuilt = false;

    public static bool OnPier(float x, float z) => PierBuilt && MathF.Abs(x) <= 1.6f && z >= -4.2f && z <= 6.2f;

    private UnityEngine.Vector3? _start;

    /// <summary>
    /// Where the angler starts: on the bank where the shore crosses the map's middle line (x = 0, the old pier's
    /// root), facing the water (yaw 180). Searched outwards along +z, then a little to either side.
    /// </summary>
    public UnityEngine.Vector3 StartPoint => _start ??= FindStart();

    private float? _startYaw;

    /// <summary>
    /// Which way the angler looks at the start (degrees, 0 = +Z): the location's StartYaw, else towards the lake's middle
    /// (the water's centroid within 450 m of the start, nearer water weighing more).
    /// </summary>
    public float StartYaw => _startYaw ??= FindStartYaw();

    private float FindStartYaw()
    {
        if (Location.StartYaw < 900f)
            return Location.StartYaw;
        var start = StartPoint;
        float sx = 0f, sz = 0f;
        for (float x = -450f; x <= 450f; x += 15f)
            for (float z = -450f; z <= 450f; z += 15f)
            {
                float dx = x - start.x, dz = z - start.z, d = MathF.Sqrt(dx * dx + dz * dz);
                if (d < 450f && d > 20f && DepthAt(x, z) > 0.5f)
                {
                    float w = 1f / (60f + d);
                    sx += dx / d * w;
                    sz += dz / d * w;
                }
            }
        return sx == 0f && sz == 0f ? 180f : MathF.Atan2(sx, sz) * 180f / MathF.PI;
    }

    private (UnityEngine.Vector3 At, float Yaw)? _view;

    /// <summary>Where the loading picture is seen from (LocationData.Viewpoint, on the nearest dry bank), else the start.</summary>
    public UnityEngine.Vector3 ViewPoint => (_view ??= FindView()).At;

    /// <summary>The loading picture's direction from ViewPoint (degrees, 0 = +Z).</summary>
    public float ViewYaw => (_view ??= FindView()).Yaw;

    private (UnityEngine.Vector3, float) FindView()
    {
        var f = Location.Viewpoint.Split(',');
        var inv = System.Globalization.CultureInfo.InvariantCulture;
        if (f.Length < 3 || !float.TryParse(f[0], System.Globalization.NumberStyles.Float, inv, out float vx)
            || !float.TryParse(f[1], System.Globalization.NumberStyles.Float, inv, out float vz)
            || !float.TryParse(f[2], System.Globalization.NumberStyles.Float, inv, out float yaw))
            return (StartPoint, StartYaw);
        // the nearest dry, walkable bank round the authored spot
        for (float r = 0f; r < 60f; r += 1f)
            for (int k = 0; k < (r == 0f ? 1 : 24); k++)
            {
                float a = k * MathF.PI / 12f;
                float x = vx + MathF.Sin(a) * r, z = vz + MathF.Cos(a) * r;
                float h = HeightAt(x, z);
                if (h > 0.15f && IsWalkable(x, z))
                    return (new UnityEngine.Vector3(x, h, z), yaw);
            }
        return (new UnityEngine.Vector3(vx, MathF.Max(HeightAt(vx, vz), 0f), vz), yaw);
    }

    private UnityEngine.Vector3 FindStart()
    {
        // A curved bank may run parallel to Z. Follow the dry approach to the square instead.
        if (HasBakedTerrain)
        {
            var plaza=Location.PlazaCenter;
            float radius=MathF.Max(1f,MathF.Sqrt(plaza.X*plaza.X+plaza.Y*plaza.Y));
            for (float d=1.5f; d<=9f; d+=.25f)
            {
                float px=plaza.X*d/radius, pz=plaza.Y*d/radius;
                float height=HeightAt(px,pz);
                if (height>.19f && IsWalkable(px,pz)) return new UnityEngine.Vector3(px,height,pz);
            }
        }
        foreach (float x in new[] { 0f, 2f, -2f, 4f, -4f, 7f, -7f, 11f, -11f })
            for (float z = -10f; z < 60f; z += 0.25f)
            {
                float h = HeightAt(x, z);
                if (h > 0.18f && IsWalkable(x, z) && HeightAt(x, z + 1.2f) > h - 0.05f)
                    return new UnityEngine.Vector3(x, h, z + 0.8f);
            }
        return new UnityEngine.Vector3(0f, MathF.Max(HeightAt(0f, 6f), 0f), 6f);
    }

    public bool TryBridgeDeck(float x, float z, out float height)
    {
        foreach (var bridge in _bridges)
        {
            float dx = x - bridge.X, dz = z - bridge.Z;
            if (MathF.Abs(dx * bridge.Cos - dz * bridge.Sin) <= bridge.HalfLength &&
                MathF.Abs(dx * bridge.Sin + dz * bridge.Cos) <= 1.05f)
            {
                height = bridge.Deck;
                return true;
            }
        }
        height = 0f;
        return false;
    }

    /// <summary>True where the angler may stand: on land, in the shallows, or on the pier.</summary>
    public bool IsWalkable(float x, float z, float wadeLimit = WadeDepth)
    {
        if (OnPier(x, z) || TryBridgeDeck(x, z, out _))
            return true;
        if (PlayDistance(x, z) > 0f || !InReach(x, z))
            return false;
        return DepthAt(x, z) <= wadeLimit;
    }

    /// <summary>True where trees grow: forest noise over the threshold, dry ground, inside the rim.</summary>
    public bool IsForest(float x, float z, float h)
    {
        float threshold = -0.08f + (1f - Location.TreeDensity) * 0.5f;
        return h > 1.6f && h < Location.RockLine + 6f && ForestDensity(x, z) > threshold;
    }

    public Color ColorAt(float x, float z, float h)
    {
        var loc = Location;
        float n = _noise.Get(x * 5f, z * 5f) * 0.08f;
        Color c;
        if (h < 0f)
            c = loc.SandColor.Lerp(new Color(0.12f, 0.11f, 0.09f), Math.Clamp(-h / 7f, 0f, 1f));
        else if (h < 0.6f)
            c = loc.SandColor;
        else if (h < 2f)
            c = loc.SandColor.Lerp(loc.GrassColor, (h - 0.6f) / 1.4f);
        else
        {
            c = loc.GrassColor.Lerp(loc.DarkGrassColor, Math.Clamp((h - 2f) / 6f, 0f, 1f));
            if (IsForest(x, z, h))
                c = c.Lerp(new Color(0.16f, 0.17f, 0.09f), 0.55f);
            c = c.Lerp(new Color(0.45f, 0.43f, 0.40f), Math.Clamp((h - loc.RockLine) / 5f, 0f, 1f));
            c = c.Lerp(new Color(0.93f, 0.95f, 0.98f), Math.Clamp((h - loc.SnowLine) / 8f, 0f, 1f));
        }
        // Trodden paths and streets.
        float path = 1f - Smooth(0.9f, 1.9f, PathDistance(x, z));
        if (h >= 0.5f && path > 0f)
            c = c.Lerp(loc.PathColor, path * 0.92f);
        return new Color(c.R + n, c.G + n, c.B + n);
    }

    private static float SegmentDistance(float px, float pz, float ax, float az, float bx, float bz)
    {
        float vx = bx - ax, vz = bz - az;
        float t = Math.Clamp(((px - ax) * vx + (pz - az) * vz) / (vx * vx + vz * vz), 0f, 1f);
        float dx = px - (ax + vx * t), dz = pz - (az + vz * t);
        return MathF.Sqrt(dx * dx + dz * dz);
    }

    public static float Smooth(float from, float to, float x)
    {
        float t = Math.Clamp((x - from) / (to - from), 0f, 1f);
        return t * t * (3f - 2f * t);
    }
}

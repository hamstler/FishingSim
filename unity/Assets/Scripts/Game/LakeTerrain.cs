using System;
using System.IO;

namespace FishingSim.Game;

/// <summary>The baked height and signed shore distance in metres on the same grid.</summary>
internal sealed class LakeTerrain
{
    private readonly int _xMin, _zMin, _step, _width, _height;
    private readonly float[] _heightMetres, _shoreMetres;
    private readonly byte[] _habitats;
    private readonly int[] _shoreCells;
    public bool HasHabitats => _habitats.Length > 0;
    public float MaxDepth { get; }
    /// <summary>The grid's spacing in world metres.</summary>
    public float Step => _step * Scale;
    /// <summary>
    /// World metres per baked metre across the ground (heights and depths keep their metres): the user wanted every
    /// map 30 % smaller in area with all its features, so the baked fisheries are read shrunk about the pier (0, 0).
    /// Worked out per map so that the playable rectangle (inside the 35 m forest margin, which stays 35 m) has
    /// <see cref="AreaShare"/> of its baked area.
    /// </summary>
    public float Scale { get; }
    public const float AreaShare = 0.7f;
    // The baked grid includes the forest margin on all four sides of the playable rectangle.
    public float XMin => _xMin * Scale + Lake.ForestMargin;
    public float XMax => (_xMin + (float)(_width - 1) * _step) * Scale - Lake.ForestMargin;
    public float ZMin => _zMin * Scale + Lake.ForestMargin;
    public float ZMax => (_zMin + (float)(_height - 1) * _step) * Scale - Lake.ForestMargin;

    private LakeTerrain(BinaryReader source)
    {
        uint format = source.ReadUInt32();
        bool hasHabitats = format == 0x32484646; // FFH2
        if (!hasHabitats && format != 0x31484646)
            throw new InvalidDataException("Unknown terrain format");
        _xMin = source.ReadInt32();
        _zMin = source.ReadInt32();
        _step = source.ReadInt32();
        _width = source.ReadInt32();
        _height = source.ReadInt32();
        if (_step is < 1 or > 16 || _width is < 2 or > 2049 || _height is < 2 or > 2049)
            throw new InvalidDataException("Invalid terrain dimensions");
        Scale = 1f;
        if (XMax <= XMin || ZMax <= ZMin)
            throw new InvalidDataException("Terrain does not cover a playable area inside its forest margin");
        Scale = ScaleFor((_width - 1) * _step, (_height - 1) * _step, AreaShare);
        int count = _width * _height;
        if (source.BaseStream.Length - source.BaseStream.Position != count * (hasHabitats ? 11L : 8L))
            throw new InvalidDataException("Incomplete terrain raster");
        _heightMetres = ReadGrid(count);
        _shoreMetres = ReadGrid(count);
        SmoothShore();
        foreach (float height in _heightMetres)
            MaxDepth = Math.Max(MaxDepth, -height);
        _habitats = hasHabitats ? source.ReadBytes(count * 3) : Array.Empty<byte>();
        if (hasHabitats)
        {
            var cells = new System.Collections.Generic.List<int>();
            for (int i = 0; i < count; i++)
                if (_shoreMetres[i] is > -3f and < 20f && _heightMetres[i] is > -4f and < 1.5f)
                    cells.Add(i);
            _shoreCells = cells.ToArray();
        }
        else
            _shoreCells = Array.Empty<int>();

        float[] ReadGrid(int length)
        {
            var values = new float[length];
            for (int i = 0; i < length; i++)
            {
                float value = source.ReadSingle();
                if (float.IsNaN(value) || float.IsInfinity(value))
                    throw new InvalidDataException("Invalid terrain sample");
                values[i] = value;
            }
            return values;
        }
    }

    public static LakeTerrain? Load(string streamingAssetsPath, string locationPath)
    {
        string id = Path.GetFileNameWithoutExtension(locationPath);
        string file = Path.Combine(streamingAssetsPath, "Terrain", id, "surface.ffh");
        if (!File.Exists(file))
            return null;
        using var reader = new BinaryReader(File.OpenRead(file));
        return new LakeTerrain(reader);
    }

    /// <summary>The scale s for which (W s - 2m)(H s - 2m) = share (W - 2m)(H - 2m), m = the forest margin.</summary>
    private static float ScaleFor(float w, float h, float share)
    {
        float m2 = 2f * Lake.ForestMargin;
        if (w <= m2 || h <= m2)
            return 1f;
        float target = share * (w - m2) * (h - m2);
        // w h s^2 - m2 (w + h) s + m2^2 - target = 0, the larger root
        float a = w * h, b = -m2 * (w + h), c = m2 * m2 - target;
        return (-b + MathF.Sqrt(b * b - 4f * a * c)) / (2f * a);
    }

    public bool TryHeight(float x, float z, out float value)
    {
        value = 0f;
        if (!TryCell(x / Scale, z / Scale, out int i, out float tx, out float tz))
            return false;
        float height = Sample(_heightMetres, i, tx, tz);
        float shore = Sample(_shoreMetres, i, tx, tz) * Scale;
        // The source DEM and the estimated lake bed can differ by metres at the raster's first wet sample.
        // Give both sides the same grade at the waterline and blend back into the original relief.
        float width = shore > 0f ? 12f : 7f;
        if (Math.Abs(shore) >= width)
        {
            value = height;
            return true;
        }
        float t = Math.Clamp((Math.Abs(shore) - 2f) / (width - 2f), 0f, 1f);
        t = t * t * (3f - 2f * t);
        // Keep a connected berth at the existing mooring, where the boat needs more depth than a wader.
        if (shore > 0f && height < -0.65f)
        {
            float dx = x - Boat.Mooring.x, dz = z - (Boat.Mooring.z - 2f);
            float berth = Math.Clamp(1f - (dx * dx + dz * dz) / 9f, 0f, 1f);
            float submerged = Math.Clamp((shore - 0.25f) * 2f, 0f, 1f);
            float clearance = Math.Clamp((-height - 0.65f) / 0.3f, 0f, 1f);
            t += (1f - t) * 0.8f * berth * berth * submerged * clearance;
        }
        float grade = -shore * 0.20f;
        value = grade + (height - grade) * t;
        return true;
    }

    public bool TryShore(float x, float z, out float value)
    {
        bool found = TrySample(_shoreMetres, x / Scale, z / Scale, out value);
        value *= Scale;
        return found;
    }

    private void SmoothShore()
    {
        // Filter the signed distances, not a binary mask. Preserve small coves and islands
        // while taking out the one-cell corners left by the land-cover raster.
        var source = (float[])_shoreMetres.Clone();
        for (int z = 1; z < _height - 1; z++)
            for (int x = 1; x < _width - 1; x++)
            {
                int i = z * _width + x;
                float centre = source[i];
                if (Math.Abs(centre) > 4f * _step)
                    continue;
                float cross = source[i - 1] + source[i + 1] + source[i - _width] + source[i + _width];
                float corners = source[i - _width - 1] + source[i - _width + 1]
                    + source[i + _width - 1] + source[i + _width + 1];
                float weight = Math.Clamp(4f - Math.Abs(centre) / _step, 0f, 1f);
                _shoreMetres[i] += ((2f * cross + corners) / 20f - 0.6f * centre) * weight;
            }
    }

    public bool TryHabitat(float x, float z, out float woodland, out float gravel, out float wetland)
    {
        woodland = gravel = wetland = 0f;
        if (_habitats.Length == 0 || !TryCell(x / Scale, z / Scale, out int i, out float tx, out float tz))
            return false;

        float Channel(int c) => Blend(_habitats[i * 3 + c], _habitats[(i + 1) * 3 + c],
            _habitats[(i + _width) * 3 + c], _habitats[(i + _width + 1) * 3 + c], tx, tz) / 255f;
        woodland = Channel(0);
        gravel = Channel(1);
        wetland = Channel(2);
        return true;
    }

    public bool TryShorePoint(Random rng, out float x, out float z)
    {
        x = z = 0f;
        if (_shoreCells.Length == 0)
            return false;
        int i = _shoreCells[rng.Next(_shoreCells.Length)];
        x = (_xMin + (i % _width + (float)rng.NextDouble() - 0.5f) * _step) * Scale;
        z = (_zMin + (i / _width + (float)rng.NextDouble() - 0.5f) * _step) * Scale;
        return true;
    }

    private bool TrySample(float[] values, float x, float z, out float value)
    {
        value = 0f;
        if (!TryCell(x, z, out int i, out float tx, out float tz))
            return false;
        value = Sample(values, i, tx, tz);
        return true;
    }

    private float Sample(float[] values, int i, float tx, float tz) =>
        Blend(values[i], values[i + 1], values[i + _width], values[i + _width + 1], tx, tz);

    private bool TryCell(float x, float z, out int i, out float tx, out float tz)
    {
        float u = (x - _xMin) / _step;
        float v = (z - _zMin) / _step;
        if (u < 0f || v < 0f || u > _width - 1 || v > _height - 1)
        {
            i = 0;
            tx = tz = 0f;
            return false;
        }
        int col = Math.Min((int)u, _width - 2);
        int row = Math.Min((int)v, _height - 2);
        i = row * _width + col;
        tx = u - col;
        tz = v - row;
        return true;
    }

    private static float Blend(float a, float b, float c, float d, float tx, float tz)
    {
        float near = a + (b - a) * tx, far = c + (d - c) * tx;
        return near + (far - near) * tz;
    }
}

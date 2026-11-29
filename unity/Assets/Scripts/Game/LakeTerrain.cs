using System;
using System.IO;

namespace FishingSim.Game;

/// <summary>The baked height and signed shore distance in metres on the same grid.</summary>
internal sealed class LakeTerrain
{
    private readonly int _xMin, _zMin, _step, _width, _height;
    private readonly float[] _heightMetres, _shoreMetres;

    private LakeTerrain(BinaryReader source)
    {
        if (source.ReadUInt32() != 0x31484646) // FFH1
            throw new InvalidDataException("Unknown terrain format");
        _xMin = source.ReadInt32();
        _zMin = source.ReadInt32();
        _step = source.ReadInt32();
        _width = source.ReadInt32();
        _height = source.ReadInt32();
        if (_step is < 1 or > 16 || _width is < 2 or > 2049 || _height is < 2 or > 2049)
            throw new InvalidDataException("Invalid terrain dimensions");
        int count = _width * _height;
        if (source.BaseStream.Length - source.BaseStream.Position != count * 8L)
            throw new InvalidDataException("Incomplete terrain raster");
        _heightMetres = ReadGrid(count);
        _shoreMetres = ReadGrid(count);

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

    public bool TryHeight(float x, float z, out float value) => TrySample(_heightMetres, x, z, out value);
    public bool TryShore(float x, float z, out float value) => TrySample(_shoreMetres, x, z, out value);

    private bool TrySample(float[] values, float x, float z, out float value)
    {
        float u = (x - _xMin) / _step;
        float v = (z - _zMin) / _step;
        if (u < 0f || v < 0f || u > _width - 1 || v > _height - 1)
        {
            value = 0f;
            return false;
        }
        int col = Math.Min((int)u, _width - 2);
        int row = Math.Min((int)v, _height - 2);
        int i = row * _width + col;
        float tx = u - col, tz = v - row;
        float a = values[i] + (values[i + 1] - values[i]) * tx;
        float b = values[i + _width] + (values[i + _width + 1] - values[i + _width]) * tx;
        value = a + (b - a) * tz;
        return true;
    }
}

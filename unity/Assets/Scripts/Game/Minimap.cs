using System;
using System.Threading;
using UnityEngine;

namespace FishingSim.Game
{
    /// <summary>
    /// The HUD's round minimap (the Godot game's UI/Minimap): the fishery's topographic chart (GameRoot.BakeLakeChart:
    /// land by height with hill shading and contours, the lake by depth with a contour every metre) cut round the
    /// angler and turned with the view, so straight ahead is up. Painted on its own worker thread into one of two
    /// pixel buffers (the other one is on the screen), RefreshHz times a second; the main thread only uploads a
    /// finished buffer (Texture2D.SetPixels32 into the same texture) and hands the next pose over: nothing is allocated
    /// per frame. The pose each picture was painted for is kept with it (<see cref="ShownAt"/>, <see cref="ShownYaw"/>),
    /// so the markers drawn over it stand where the picture puts them.
    /// </summary>
    public sealed class Minimap : IDisposable
    {
        public const int Size = 256;
        public const float RefreshHz = 18f;

        /// <summary>Metres from the angler to the map's rim.</summary>
        public float Radius { get; set; } = 70f;

        private readonly Color32[] _a = new Color32[Size * Size], _b = new Color32[Size * Size];
        private Color32[] _front, _back;
        private readonly object _sync = new();
        private readonly AutoResetEvent _go = new(false);
        private Thread? _thread;
        private volatile bool _quit, _busy, _ready;

        // the chart painted from (replaced when a map loads) and the job's pose
        private Color32[]? _src;
        private int _sw, _sh;
        private float _sx0, _sz0, _sdx, _sdz;
        private float _jx, _jz, _jyaw, _jr;
        private float _bx, _bz, _byaw, _br;
        private float _next;

        public Texture2D? Texture { get; private set; }

        /// <summary>The pose of the picture on the screen (world x/z, yaw in degrees, radius in metres).</summary>
        public Vector2 ShownAt { get; private set; }
        public float ShownYaw { get; private set; }
        public float ShownRadius { get; private set; } = 70f;

        /// <summary>Pictures painted and shown so far (the smoke reads the rate).</summary>
        public int Frames { get; private set; }

        public bool HasSource => _src != null;

        public Minimap()
        {
            _front = _a;
            _back = _b;
            Application.quitting += Dispose;
        }

        /// <summary>The chart to paint from: its pixels (row 0 = ZMin), the world's corner and metres per pixel.</summary>
        public void SetSource(Color32[] pixels, int width, int height, float xMin, float zMin, float dx, float dz)
        {
            lock (_sync)
            {
                _src = pixels;
                _sw = width;
                _sh = height;
                _sx0 = xMin;
                _sz0 = zMin;
                _sdx = dx;
                _sdz = dz;
            }
        }

        /// <summary>Main thread, once a frame: shows a finished picture and starts the next one when it is time.</summary>
        public void Tick(Vector3 at, float yawDegrees)
        {
            if (Texture == null)
            {
                Texture = new Texture2D(Size, Size, TextureFormat.RGBA32, false)
                    { name = "Minimapa", wrapMode = TextureWrapMode.Clamp, filterMode = FilterMode.Bilinear, hideFlags = HideFlags.HideAndDontSave };
                Texture.SetPixels32(_front);
                Texture.Apply(false);
            }
            if (_ready)
            {
                (_front, _back) = (_back, _front);
                ShownAt = new Vector2(_bx, _bz);
                ShownYaw = _byaw;
                ShownRadius = _br;
                Texture.SetPixels32(_front);
                Texture.Apply(false);
                Frames++;
                _ready = false;
            }
            float now = Time.unscaledTime;
            if (_busy || _src == null || now < _next)
                return;
            _next = now + 1f / RefreshHz;
            _jx = at.x;
            _jz = at.z;
            _jyaw = yawDegrees;
            _jr = Radius;
            _busy = true;
            if (_thread == null)
            {
                _thread = new Thread(Run) { IsBackground = true, Name = "Minimapa", Priority = System.Threading.ThreadPriority.BelowNormal };
                _thread.Start();
            }
            _go.Set();
        }

        private void Run()
        {
            while (true)
            {
                _go.WaitOne();
                if (_quit)
                    return;
                try
                {
                    Paint();
                }
                catch (Exception e)
                {
                    Debug.LogWarning($"MINIMAP paint failed: {e.Message}");
                }
                _busy = false;
            }
        }

        private void Paint()
        {
            Color32[]? src;
            int sw, sh;
            float sx0, sz0, sdx, sdz;
            lock (_sync)
            {
                src = _src;
                sw = _sw;
                sh = _sh;
                sx0 = _sx0;
                sz0 = _sz0;
                sdx = _sdx;
                sdz = _sdz;
            }
            if (src == null)
                return;
            float cx = _jx, cz = _jz, yaw = _jyaw * Mathf.Deg2Rad, radius = _jr;
            // straight ahead is up: the world point under (u, v) is centre + right u R + forward v R
            float fx = Mathf.Sin(yaw), fz = Mathf.Cos(yaw), rx = fz, rz = -fx;
            var outside = new Color32(18, 26, 26, 255);
            var dst = _back;
            const float half = Size * 0.5f;
            for (int py = 0; py < Size; py++)
            {
                float v = (py + 0.5f - half) / half;
                for (int px = 0; px < Size; px++)
                {
                    float u = (px + 0.5f - half) / half;
                    float rr = Mathf.Sqrt(u * u + v * v);
                    int i = py * Size + px;
                    if (rr > 1f)
                    {
                        dst[i] = default;
                        continue;
                    }
                    float wx = cx + (rx * u + fx * v) * radius, wz = cz + (rz * u + fz * v) * radius;
                    // bilinear over the chart's pixels (their centres at corner + (i + 0.5) step)
                    float gx = (wx - sx0) / sdx - 0.5f, gz = (wz - sz0) / sdz - 0.5f;
                    Color32 c;
                    if (gx < 0f || gz < 0f || gx > sw - 1 || gz > sh - 1)
                        c = outside;
                    else
                    {
                        int x0 = (int)gx, z0 = (int)gz;
                        int x1 = Math.Min(x0 + 1, sw - 1), z1 = Math.Min(z0 + 1, sh - 1);
                        float tx = gx - x0, tz = gz - z0;
                        var c00 = src[z0 * sw + x0];
                        var c10 = src[z0 * sw + x1];
                        var c01 = src[z1 * sw + x0];
                        var c11 = src[z1 * sw + x1];
                        c = new Color32(
                            Mix(c00.r, c10.r, c01.r, c11.r, tx, tz),
                            Mix(c00.g, c10.g, c01.g, c11.g, tx, tz),
                            Mix(c00.b, c10.b, c01.b, c11.b, tx, tz), 255);
                    }
                    // a soft dark rim and a clean edge (2 px of anti-aliasing)
                    float shade = 1f - 0.28f * Mathf.Clamp01((rr - 0.78f) / 0.22f);
                    float alpha = Mathf.Clamp01((1f - rr) * half * 0.5f);
                    dst[i] = new Color32((byte)(c.r * shade), (byte)(c.g * shade), (byte)(c.b * shade), (byte)(alpha * 235f));
                }
            }
            _bx = cx;
            _bz = cz;
            _byaw = _jyaw;
            _br = radius;
            _ready = true;
        }

        private static byte Mix(byte a, byte b, byte c, byte d, float tx, float tz)
        {
            float top = a + (b - a) * tx, bottom = c + (d - c) * tx;
            return (byte)(top + (bottom - top) * tz);
        }

        /// <summary>
        /// Where a world point lies on the map drawn in <paramref name="area"/> for the picture's pose (screen pixels);
        /// <paramref name="inside"/> false past the rim, where the point is pinned to the rim in its direction.
        /// </summary>
        public static Vector2 Project(Vector3 world, Vector2 centre, float yawDegrees, float radius, Rect area, out bool inside)
        {
            float yaw = yawDegrees * Mathf.Deg2Rad;
            float fx = Mathf.Sin(yaw), fz = Mathf.Cos(yaw);
            float dx = world.x - centre.x, dz = world.z - centre.y;
            float u = (dx * fz - dz * fx) / radius, v = (dx * fx + dz * fz) / radius;
            float len = Mathf.Sqrt(u * u + v * v);
            inside = len <= 1f;
            if (len > 0.92f)
            {
                u *= 0.92f / len;
                v *= 0.92f / len;
            }
            return new Vector2(area.center.x + u * area.width * 0.5f, area.center.y - v * area.height * 0.5f);
        }

        /// <summary>The world point (x, z) under the middle of the shown picture's pixel (px, py) (row 0 = the bottom row).</summary>
        public Vector2 WorldAt(int px, int py)
        {
            const float half = Size * 0.5f;
            float u = (px + 0.5f - half) / half, v = (py + 0.5f - half) / half;
            float yaw = ShownYaw * Mathf.Deg2Rad, fx = Mathf.Sin(yaw), fz = Mathf.Cos(yaw);
            return new Vector2(ShownAt.x + (fz * u + fx * v) * ShownRadius, ShownAt.y + (-fx * u + fz * v) * ShownRadius);
        }

        /// <summary>The chart's colour at a world point, read as the painter reads it (the smoke compares the two).</summary>
        public Color32 SourceAt(float x, float z)
        {
            var src = _src;
            if (src == null)
                return default;
            float gx = (x - _sx0) / _sdx - 0.5f, gz = (z - _sz0) / _sdz - 0.5f;
            if (gx < 0f || gz < 0f || gx > _sw - 1 || gz > _sh - 1)
                return new Color32(18, 26, 26, 255);
            int x0 = (int)gx, z0 = (int)gz;
            int x1 = Math.Min(x0 + 1, _sw - 1), z1 = Math.Min(z0 + 1, _sh - 1);
            float tx = gx - x0, tz = gz - z0;
            Color32 c00 = src[z0 * _sw + x0], c10 = src[z0 * _sw + x1], c01 = src[z1 * _sw + x0], c11 = src[z1 * _sw + x1];
            return new Color32(Mix(c00.r, c10.r, c01.r, c11.r, tx, tz), Mix(c00.g, c10.g, c01.g, c11.g, tx, tz),
                Mix(c00.b, c10.b, c01.b, c11.b, tx, tz), 255);
        }

        /// <summary>The colour the picture on the screen has at its middle (the smoke: the angler's own ground).</summary>
        public Color32 CentrePixel => _front[(Size / 2) * Size + Size / 2];

        public void Dispose()
        {
            _quit = true;
            _go.Set();
            Application.quitting -= Dispose;
        }
    }
}

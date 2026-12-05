using System;
using System.Collections.Generic;
using System.IO;
using UnityEngine;

namespace FishingSim.Game
{
    /// <summary>
    /// Where people can stand round and on the village's Meshy buildings (the user: nobody inside the walls, the stairs
    /// walkable). Each model is measured once with raycasts against temporary MeshColliders on a 0.25 m grid in its
    /// building's own frame: a cell is blocked when a ray cast up from just above its floor first meets the shell from
    /// inside (a backface: the house's interior) or anything below head height; its floor is the first upward-facing
    /// surface a ray cast down from 1.7 m meets (porches, steps, stairs). Cached on disk per model, size and file.
    /// </summary>
    public sealed class Walkmap
    {
        private const float Cell = 0.25f;
        private const float Head = 1.8f;
        private const short Blocked = short.MinValue, NoFloor = short.MinValue + 1;
        private const int Version = 1;

        public sealed class Grid
        {
            public float X0, Z0, FrontZ;
            public int W, H;
            public short[] Cells = Array.Empty<short>();   // floor in cm above the holder, NoFloor or Blocked
            public float Radius;

            public short At(float lx, float lz)
            {
                int i = Mathf.FloorToInt((lx - X0) / Cell), j = Mathf.FloorToInt((lz - Z0) / Cell);
                if (i < 0 || j < 0 || i >= W || j >= H)
                    return NoFloor;
                return Cells[j * W + i];
            }
        }

        private readonly struct Placed
        {
            public readonly Vector3 At;
            public readonly float Cos, Sin, R2;
            public readonly Grid G;

            public Placed(Vector3 at, float yawDegrees, Grid g)
            {
                At = at;
                Cos = Mathf.Cos(yawDegrees * Mathf.Deg2Rad);
                Sin = Mathf.Sin(yawDegrees * Mathf.Deg2Rad);
                G = g;
                R2 = g.Radius * g.Radius;
            }
        }

        private static readonly Dictionary<string, Grid?> Cache = new();
        private readonly List<Placed> _placed = new();

        public void Clear() => _placed.Clear();

        public int Count => _placed.Count;

        public void Add(Transform holder, Grid g) => _placed.Add(new Placed(holder.position, holder.eulerAngles.y, g));

        private short Sample(float x, float z, out float baseY)
        {
            short best = NoFloor;
            baseY = 0f;
            foreach (var p in _placed)
            {
                float dx = x - p.At.x, dz = z - p.At.z;
                if (dx * dx + dz * dz > p.R2)
                    continue;
                // world -> the holder's frame (Unity yaw: x' = x cos + z sin, z' = -x sin + z cos)
                float lx = dx * p.Cos - dz * p.Sin, lz = dx * p.Sin + dz * p.Cos;
                short c = p.G.At(lx, lz);
                if (c == Blocked)
                    return Blocked;
                if (c > best)
                {
                    best = c;
                    baseY = p.At.y;
                }
            }
            return best;
        }

        /// <summary>Inside a building's walls or under something at head height.</summary>
        public bool IsBlocked(float x, float z) => _placed.Count > 0 && Sample(x, z, out _) == Blocked;

        /// <summary>The building floor (a porch, a step) under the point, or -infinity.</summary>
        public float FloorAt(float x, float z)
        {
            if (_placed.Count == 0)
                return float.NegativeInfinity;
            short c = Sample(x, z, out float y);
            return c <= NoFloor ? float.NegativeInfinity : y + c * 0.01f;
        }

        // ------------------------------------------------------------------ measuring a model
        /// <summary>
        /// The grid of a model as <paramref name="place"/> lays it under a holder at the origin (yaw 0), or null without
        /// readable meshes.
        /// </summary>
        public static Grid? For(string id, float scale, Action<Transform> place)
        {
            string key = id + "@" + scale.ToString("0.000", System.Globalization.CultureInfo.InvariantCulture);
            if (Cache.TryGetValue(key, out var known))
                return known;
            string file = CacheFile(id, scale);
            Grid? g = file != null ? Read(file) : null;
            if (g == null)
            {
                g = Measure(id, place);
                if (g != null && file != null)
                    Write(file, g);
            }
            Cache[key] = g;
            if (g != null && Environment.GetEnvironmentVariable("FISHSIM_WALKMAP_DUMP") is { Length: > 0 } dump)
                Dump(g, Path.Combine(dump, "walk_" + id.Replace('/', '_') + ".png"));
            return g;
        }

        /// <summary>A picture of the grid (front = +Z up): red blocked, green floors (brighter higher), grey ground.</summary>
        private static void Dump(Grid g, string file)
        {
            const int px = 4;
            var tex = new Texture2D(g.W * px, g.H * px);
            for (int j = 0; j < g.H; j++)
                for (int i = 0; i < g.W; i++)
                {
                    short c = g.Cells[j * g.W + i];
                    var col = c == Blocked ? new Color(0.8f, 0.15f, 0.1f)
                        : c == NoFloor ? new Color(0.25f, 0.25f, 0.25f)
                        : new Color(0.1f, 0.3f + Mathf.Clamp01(c / 150f) * 0.7f, 0.1f);
                    bool origin = Mathf.Abs(g.X0 + (i + 0.5f) * Cell) < Cell && Mathf.Abs(g.Z0 + (j + 0.5f) * Cell) < Cell;
                    for (int y = 0; y < px; y++)
                        for (int x = 0; x < px; x++)
                            tex.SetPixel(i * px + x, j * px + y, origin ? Color.white : col);
                }
            tex.Apply();
            try
            {
                Directory.CreateDirectory(Path.GetDirectoryName(file)!);
                File.WriteAllBytes(file, tex.EncodeToPNG());
            }
            catch (Exception e)
            {
                Debug.LogWarning($"Walkmap dump: {e.Message}");
            }
            UnityEngine.Object.Destroy(tex);
        }

        private static string? CacheFile(string id, float scale)
        {
            try
            {
                var f = new FileInfo(ModelLibrary.FileOf(id));
                if (!f.Exists)
                    return null;
                string dir = Path.Combine(Application.persistentDataPath, "walkcache");
                Directory.CreateDirectory(dir);
                return Path.Combine(dir, $"{id.Replace('/', '_')}_{Mathf.RoundToInt(scale * 1000f)}_{f.Length}_v{Version}.bin");
            }
            catch (Exception)
            {
                return null;
            }
        }

        private static Grid? Read(string file)
        {
            try
            {
                if (!File.Exists(file))
                    return null;
                using var r = new BinaryReader(File.OpenRead(file));
                var g = new Grid { X0 = r.ReadSingle(), Z0 = r.ReadSingle(), FrontZ = r.ReadSingle(), Radius = r.ReadSingle(), W = r.ReadInt32(), H = r.ReadInt32() };
                g.Cells = new short[g.W * g.H];
                for (int i = 0; i < g.Cells.Length; i++)
                    g.Cells[i] = r.ReadInt16();
                return g;
            }
            catch (Exception)
            {
                return null;
            }
        }

        private static void Write(string file, Grid g)
        {
            try
            {
                using var w = new BinaryWriter(File.Create(file));
                w.Write(g.X0); w.Write(g.Z0); w.Write(g.FrontZ); w.Write(g.Radius); w.Write(g.W); w.Write(g.H);
                foreach (var c in g.Cells)
                    w.Write(c);
            }
            catch (Exception e)
            {
                Debug.LogWarning($"Walkmap cache: {e.Message}");
            }
        }

        private static Grid? Measure(string id, Action<Transform> place)
        {
            var t0 = Time.realtimeSinceStartup;
            var root = new GameObject("WalkmapProbe").transform;
            var origin = new Vector3(0f, -10000f, 0f);
            root.position = origin;
            bool backfaces = Physics.queriesHitBackfaces;
            try
            {
                place(root);
                var colliders = new List<MeshCollider>();
                var bounds = new Bounds();
                bool any = false;
                foreach (var mf in root.GetComponentsInChildren<MeshFilter>())
                {
                    var mesh = mf.sharedMesh;
                    if (mesh == null || !mesh.isReadable)
                        continue;
                    var mc = mf.gameObject.AddComponent<MeshCollider>();
                    mc.sharedMesh = mesh;
                    colliders.Add(mc);
                    var rb = mf.GetComponent<Renderer>() is { } r ? r.bounds : new Bounds(mf.transform.position, Vector3.zero);
                    if (any) bounds.Encapsulate(rb); else bounds = rb;
                    any = true;
                }
                if (colliders.Count == 0)
                    return null;
                Physics.SyncTransforms();
                Physics.queriesHitBackfaces = true;
                var min = bounds.min - origin;
                var max = bounds.max - origin;
                var g = new Grid
                {
                    X0 = Mathf.Floor((min.x - 0.5f) / Cell) * Cell,
                    Z0 = Mathf.Floor((min.z - 0.5f) / Cell) * Cell,
                    FrontZ = max.z,
                };
                g.W = Mathf.CeilToInt((max.x + 0.5f - g.X0) / Cell);
                g.H = Mathf.CeilToInt((max.z + 0.5f - g.Z0) / Cell);
                g.Cells = new short[g.W * g.H];
                float rx = Mathf.Max(Mathf.Abs(g.X0), Mathf.Abs(g.X0 + g.W * Cell));
                float rz = Mathf.Max(Mathf.Abs(g.Z0), Mathf.Abs(g.Z0 + g.H * Cell));
                g.Radius = Mathf.Sqrt(rx * rx + rz * rz);
                for (int j = 0; j < g.H; j++)
                    for (int i = 0; i < g.W; i++)
                    {
                        var p = origin + new Vector3(g.X0 + (i + 0.5f) * Cell, 0f, g.Z0 + (j + 0.5f) * Cell);
                        g.Cells[j * g.W + i] = Probe(p, origin.y);
                    }
                int blocked = 0, floors = 0;
                foreach (var c in g.Cells)
                    if (c == Blocked) blocked++;
                    else if (c != NoFloor) floors++;
                Debug.Log($"Walkmap {id}: {g.W}x{g.H} cells, {blocked} blocked, {floors} raised floors, {(Time.realtimeSinceStartup - t0) * 1000f:0} ms");
                return g;
            }
            catch (Exception e)
            {
                Debug.LogWarning($"Walkmap {id}: {e.Message}");
                return null;
            }
            finally
            {
                Physics.queriesHitBackfaces = backfaces;
                MeshData.Clear();
                UnityEngine.Object.Destroy(root.gameObject);
            }
        }

        private static readonly Dictionary<Mesh, (Vector3[] V, int[] T)> MeshData = new();

        /// <summary>
        /// The hit triangle's own normal (outwards as the model was made), whichever side the ray came from: the hit's
        /// normal may be turned to face the ray on a backface.
        /// </summary>
        private static Vector3 FaceNormal(RaycastHit hit)
        {
            if (hit.collider is not MeshCollider mc || mc.sharedMesh == null || hit.triangleIndex < 0)
                return hit.normal;
            var mesh = mc.sharedMesh;
            if (!MeshData.TryGetValue(mesh, out var d))
                MeshData[mesh] = d = (mesh.vertices, mesh.triangles);
            int k = hit.triangleIndex * 3;
            if (k + 2 >= d.T.Length)
                return hit.normal;
            var t = mc.transform;
            var a = t.TransformPoint(d.V[d.T[k]]);
            var b = t.TransformPoint(d.V[d.T[k + 1]]);
            var c = t.TransformPoint(d.V[d.T[k + 2]]);
            // Unity's front faces are clockwise seen from the front
            return Vector3.Cross(b - a, c - a).normalized;
        }

        /// <summary>One cell: blocked, no floor (the ground), or the floor's height in cm above the holder.</summary>
        private static short Probe(Vector3 column, float baseY)
        {
            float floor = 0f;
            bool raised = false;
            var top = new Vector3(column.x, baseY + 1.7f, column.z);
            if (Physics.Raycast(top, Vector3.down, out var down, 1.9f))
            {
                var n = FaceNormal(down);
                if (n.y < 0f)
                    return Blocked;   // a face seen from behind: started inside the shell
                if (n.y > 0.6f && down.point.y - baseY > 0.06f)
                {
                    floor = down.point.y - baseY;
                    raised = true;
                }
                else if (n.y <= 0.6f && down.point.y - baseY > 0.45f)
                    return Blocked;   // a steep face at knee height: a railing's slope, a rock, a roof come down low
            }
            // above the floor: the first thing a ray up meets must be higher than a head and seen from outside
            foreach (float lift in new[] { 0.3f, 1.1f })
            {
                var from = new Vector3(column.x, baseY + floor + lift, column.z);
                if (Physics.Raycast(from, Vector3.up, out var up, 40f))
                {
                    if (FaceNormal(up).y > 0f)
                        return Blocked;   // the inside of the shell (its roof seen from below as a backface)
                    if (up.point.y - (baseY + floor) < Head)
                        return Blocked;
                }
            }
            return raised ? (short)Mathf.Clamp(Mathf.RoundToInt(floor * 100f), -30000, 30000) : NoFloor;
        }
    }
}

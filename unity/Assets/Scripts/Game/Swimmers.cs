using System;
using System.Collections.Generic;
using FishingSim.Core;
using FishingSim.Core.FishAI;
using FishingSim.Data;
using UnityEngine;
using Mathf = UnityEngine.Mathf;
using Vec2 = System.Numerics.Vector2;

namespace FishingSim.Game
{
    /// <summary>
    /// The fish you can see in the lake (World/FishPopulation): schools per species by the map's abundance swimming in
    /// Core's FishSwimModel, spooked by the angler; only the 28 nearest the angler can really see are drawn (through the
    /// surface: Fresnel glare vs. what comes up through the water), each wearing the species' model. Every fish keeps its
    /// whole body in the water (FishSwimModel: the bed under its nose, middle and tail, its back under the waves), sized
    /// from its model. While fewer than NearTarget fish swim within sight range of the angler, schools left 40 m or more
    /// away move to a spot 8-36 m round them that the angler cannot see into (the shallows, weed beds and the pier
    /// first), so the water near the angler stays alive wherever they walk or row.
    /// </summary>
    public sealed class Swimmers : MonoBehaviour
    {
        public const int MaxFish = 240, MaxShown = 28;
        public const float VisibleRange = 28f, VisibleDepth = 1.8f, ViewScale = 1.4f, MinShownLength = 0.16f, MinSight = 0.08f;

        /// <summary>A school with no fish nearer the angler than RecycleRange moves to RecycleNear..RecycleFar round them
        /// while fewer than NearTarget fish swim within VisibleRange.</summary>
        public const float RecycleRange = 40f, RecycleNear = 13f, RecycleFar = 36f;
        public const int NearTarget = 60;

        /// <summary>Half a fish's height (fins included) over its length until its model is measured.</summary>
        private const float DefaultHalfHeight = 0.17f;

        public Transform? Watcher { get; set; }
        public DayCycle? Day { get; set; }

        /// <summary>A fish rose at (x, z): species, x, z (FishingRod.NoteRise, the plop).</summary>
        public event Action<string, float, float>? Risen;
        public float Clarity { get; set; } = 3f;

        private FishSwimModel? _model;
        private Lake? _lake;
        private readonly IRng _rng = new SystemRng(4242);
        private readonly Dictionary<string, FishSpecies> _byName = new();
        private readonly Dictionary<int, GameObject> _shown = new();
        private readonly Dictionary<int, float> _seen = new();
        private readonly (float Dist, FishAgent? Agent)[] _nearest = new (float, FishAgent?)[MaxShown];
        private readonly List<int> _drop = new();
        private readonly List<(FishSpecies Species, List<FishAgent> Fish)> _schools = new();
        private readonly Dictionary<string, float> _halfHeight = new();
        private readonly List<FishSpecies> _unmeasured = new();
        private int _nextSchool;
        private float _recycleDue;
        private float _clock;
        private Vector3 _lastWatcher;

        // The steering model samples the nose and tail as well as the centre.
        // Taper usable depth offshore so larger fish turn back earlier.
        internal (int count, float nearest) SmokeShoreDistance()
        {
            float nearest = float.PositiveInfinity;
            int count = 0;
            if (_model != null && _lake != null)
                foreach (var fish in _model.Agents)
                    if (!fish.Hooked)
                    {
                        nearest = Mathf.Min(nearest, _lake.InsideMetres(fish.Position.X,fish.Position.Y));
                        count++;
                    }
            return (count,nearest);
        }

        private static float SwimDepth(Lake lake, float x, float z)
        {
            float shore = lake.InsideMetres(x, z);
            return shore <= 4f ? 0f : Mathf.Min(lake.DepthAt(x, z), (shore - 4f) * .32f);
        }

        private sealed class Water : IWaterVolume
        {
            private readonly Lake _lake;
            public Water(Lake lake) => _lake = lake;
            public float DepthAt(float x, float z) => SwimDepth(_lake, x, z);
        }

        public void Populate(Lake lake, IReadOnlyList<FishSpecies> species)
        {
            foreach (var go in _shown.Values)
                Destroy(go);
            _shown.Clear();
            _seen.Clear();
            _byName.Clear();
            _schools.Clear();
            _unmeasured.Clear();
            _nextSchool = 0;
            _lake = lake;
            _model = new FishSwimModel(new Water(lake), _rng) { SurfaceMargin = SurfaceMargin() };
            float total = 0f;
            foreach (var sp in species)
            {
                _byName[sp.SpeciesName] = sp;
                total += Mathf.Max(lake.Location.AbundanceOf(sp.SpeciesName), 0f);
            }
            if (total <= 0f)
                return;
            int school = 0;
            foreach (var sp in species)
            {
                float abundance = lake.Location.AbundanceOf(sp.SpeciesName);
                if (abundance <= 0f)
                    continue;
                ModelLibrary.Start("fish/" + Id(sp));
                float ratio = HalfHeightOf(sp);
                int budget = _model.Agents.Count + Math.Max(2, (int)MathF.Round(MaxFish * abundance / total));
                bool shoaling = sp.MaxWeight < 4f;
                int schools = Math.Max(1, (int)MathF.Round(abundance * (shoaling ? 3f : 4f)));
                for (int s = 0; s < schools && _model.Agents.Count < budget; s++, school++)
                {
                    if (!FindWater(sp, s % 2 == 0, out var centre))
                        continue;
                    var members = new List<FishAgent>();
                    int size = shoaling ? 4 + (int)_rng.Range(0f, 5f) : 1 + (int)_rng.Range(0f, 2f);
                    for (int k = 0; k < size && _model.Agents.Count < budget; k++)
                    {
                        float weight = sp.MinWeight + (sp.MaxWeight - sp.MinWeight) * MathF.Pow(_rng.NextFloat(), 2.2f);
                        float length = LengthOf(sp, weight) * ViewScale;
                        var p = centre + new Vec2(_rng.Range(-1.5f, 1.5f), _rng.Range(-1.5f, 1.5f));
                        if (SwimDepth(lake, p.X, p.Y) < _model.NeedDepth(length, length * ratio) + 0.1f)
                            p = centre;
                        var a = _model.Spawn(sp.SpeciesName, weight, p, school, sp.MinDepth, sp.MaxDepth, 0.35f + 0.25f * sp.Aggression,
                                             length, length * ratio);
                        a.Home = centre;
                        members.Add(a);
                    }
                    if (members.Count > 0)
                        _schools.Add((sp, members));
                }
            }
        }

        /// <summary>The waves' troughs under the rest level (a typical crest, at least 4 cm).</summary>
        private static float SurfaceMargin() => Mathf.Clamp(Waves.Amplitude * 1.1f, 0.04f, 0.3f);

        /// <summary>Half the fish's height over its length: from its model's box once it is loaded (fins included).</summary>
        private float HalfHeightOf(FishSpecies sp)
        {
            if (_halfHeight.TryGetValue(sp.SpeciesName, out float r))
                return r;
            string id = "fish/" + Id(sp);
            if (!ModelLibrary.Has(id))
            {
                if (!_unmeasured.Contains(sp))
                    _unmeasured.Add(sp);
                return DefaultHalfHeight;
            }
            var b = ModelLibrary.BoundsOf(id);
            r = b.size.z > 1e-3f ? Mathf.Clamp(0.5f * b.size.y / b.size.z, 0.05f, 0.45f) : DefaultHalfHeight;
            return _halfHeight[sp.SpeciesName] = r;
        }

        /// <summary>A species' model came in: its fish get their measured height (one species a frame).</summary>
        private void MeasureLoaded()
        {
            for (int i = _unmeasured.Count - 1; i >= 0; i--)
            {
                var sp = _unmeasured[i];
                if (!ModelLibrary.Has("fish/" + Id(sp)))
                    continue;
                _unmeasured.RemoveAt(i);
                float r = HalfHeightOf(sp);
                foreach (var a in _model!.Agents)
                    if (a.Species == sp.SpeciesName)
                        a.HalfHeight = a.Length * r;
                return;
            }
        }

        /// <summary>Schools far behind the angler come to the water round them: a few schools checked a quarter second.</summary>
        private void Recycle(float dt, Vector3 w, Vector3 eye)
        {
            _recycleDue -= dt;
            if (_recycleDue > 0f || _schools.Count == 0 || InRangeCount >= NearTarget)
                return;
            _recycleDue = 0.25f;
            for (int n = 0; n < 4; n++)
            {
                _nextSchool = (_nextSchool + 1) % _schools.Count;
                var (sp, fish) = _schools[_nextSchool];
                bool away = true;
                foreach (var a in fish)
                {
                    float dx = a.Position.X - w.x, dz = a.Position.Y - w.z;
                    if (a.Hooked || dx * dx + dz * dz < RecycleRange * RecycleRange || _shown.ContainsKey(a.Id))
                    {
                        away = false;
                        break;
                    }
                }
                if (!away)
                    continue;
                float biggest = 0f;
                foreach (var a in fish)
                    biggest = Mathf.Max(biggest, _model!.NeedDepth(a));
                if (FindSpotNear(sp, biggest, w, eye, out var centre))
                    _model!.MoveSchool(fish, centre);
            }
        }

        /// <summary>A spot 8-36 m round the angler deep enough for the school's biggest fish and inside the species'
        /// band, where the angler's eye sees nothing of a fish 1 m down (the surface's glare: no school appears in
        /// view); the shallows, weed beds and the pier first.</summary>
        private bool FindSpotNear(FishSpecies sp, float need, Vector3 w, Vector3 eye, out Vec2 point)
        {
            point = default;
            float best = 0f;
            for (int i = 0; i < 20; i++)
            {
                float ang = _rng.Range(0f, 2f * MathF.PI), r = _rng.Range(RecycleNear, RecycleFar);
                float x = w.x + MathF.Sin(ang) * r, z = w.z + MathF.Cos(ang) * r;
                float d = SwimDepth(_lake!, x, z);
                if (d < MathF.Max(sp.MinDepth, need + 0.25f) || d > sp.MaxDepth + 2f)
                    continue;
                if (Sight(eye, new Vector3(x, -1f, z), 1f, Clarity) > MinSight * 0.5f)
                    continue;
                float score = SpotScore(x, z, d);
                if (score > best)
                {
                    best = score;
                    point = new Vec2(x, z);
                }
            }
            return best > 0f;
        }

        private static string Id(FishSpecies sp) => System.IO.Path.GetFileNameWithoutExtension(sp.ResourcePath);

        /// <summary>How much a school likes a spot with <paramref name="d"/> m of water (with some chance for any):
        /// the shallows most (where fish can be seen), weed beds, the pier's posts and shade.</summary>
        private float SpotScore(float x, float z, float d)
        {
            float score = 1f;
            if (d < 2.5f)
                score += 2f;
            if (d < 1.8f)
                score += 1f;
            foreach (var (bx, bz, br) in Forest.WeedBeds)
                if ((x - bx) * (x - bx) + (z - bz) * (z - bz) < (br + 5f) * (br + 5f))
                {
                    score += 2f;
                    break;
                }
            if (x * x + (z + 2f) * (z + 2f) < 18f * 18f)
                score += 1f;
            return score * (0.5f + _rng.NextFloat());
        }

        /// <summary>A school's first spot: half of them round the pier (the best of 30 spots by SpotScore), the rest
        /// anywhere in the lake; deep enough for a middling fish of the species and inside its band.</summary>
        private bool FindWater(FishSpecies sp, bool nearPier, out Vec2 point)
        {
            float length = LengthOf(sp, sp.MinWeight + 0.3f * (sp.MaxWeight - sp.MinWeight)) * ViewScale;
            float need = MathF.Max(sp.MinDepth, _model!.NeedDepth(length, length * HalfHeightOf(sp)) + 0.2f);
            point = default;
            float best = 0f;
            for (int attempt = 0; attempt < 80; attempt++)
            {
                bool near = nearPier && attempt < 50;
                float x = near ? _rng.Range(-35f, 35f) : _rng.Range(-120f, 120f);
                float z = near ? _rng.Range(-30f, -2f) : _rng.Range(-150f, -2f);
                float d = SwimDepth(_lake!, x, z);
                if (d < need || d > sp.MaxDepth + 2f)
                    continue;
                if (!near)
                {
                    point = new Vec2(x, z);
                    return true;
                }
                float score = SpotScore(x, z, d);
                if (score > best)
                {
                    best = score;
                    point = new Vec2(x, z);
                }
                if (attempt >= 30 && best > 0f)
                    return true;
            }
            return best > 0f;
        }

        public static float Sight(Vector3 eye, Vector3 fish, float depth, float clarity)
        {
            float h = MathF.Max(eye.y, 0.3f);
            float across = new Vector2(fish.x - eye.x, fish.z - eye.z).magnitude;
            float cosI = h / MathF.Sqrt(h * h + across * across);
            float fresnel = 0.02f + 0.98f * MathF.Pow(1f - cosI, 5f);
            float sinT = MathF.Sqrt(MathF.Max(0f, 1f - cosI * cosI)) / 1.33f;
            float cosT = MathF.Sqrt(MathF.Max(0f, 1f - sinT * sinT));
            float path = MathF.Max(depth, 0f) / MathF.Max(cosT, 0.2f);
            return MathF.Max(0f, (1f - fresnel) * MathF.Exp(-path * 1.4f / MathF.Max(clarity, 0.3f)) - 0.5f * fresnel);
        }

        private float LengthOf(FishAgent a) => _byName.TryGetValue(a.Species, out var sp) ? LengthOf(sp, a.Weight) : 0.3f;
        private static float LengthOf(FishSpecies sp, float weight) => sp.LengthRef * Mathf.Pow(Mathf.Max(weight, 0.005f), 0.33f);

        // ---------------------------------------------------------------- rise rings (World/RiseRings)
        private const int RingPool = 10;
        private const float RingLife = 2.2f, RingRange = 45f;
        private readonly MeshRenderer[] _rings = new MeshRenderer[RingPool];
        private readonly float[] _ringAge = new float[RingPool];
        private MaterialPropertyBlock? _ringProps;
        private Material? _ringMat;
        private float _ringDue = 2f;
        private readonly System.Random _ringRng = new(4242);

        private void MakeRings()
        {
            _ringMat = HdLook.Ready(new Material(Shader.Find("FS/RiseRing")) { name = "RiseRing" });
            _ringProps = new MaterialPropertyBlock();
            var mesh = new Mesh { name = "RiseRing" };
            var v = new List<Vector3>();
            var uv = new List<Vector2>();
            var t = new List<int>();
            const int n = 4;
            for (int j = 0; j <= n; j++)
                for (int i = 0; i <= n; i++)
                {
                    v.Add(new Vector3(i / (float)n - 0.5f, 0f, j / (float)n - 0.5f));
                    uv.Add(new Vector2(i / (float)n, j / (float)n));
                }
            for (int j = 0; j < n; j++)
                for (int i = 0; i < n; i++)
                {
                    int a = j * (n + 1) + i;
                    t.AddRange(new[] { a, a + n + 1, a + 1, a + 1, a + n + 1, a + n + 2 });
                }
            mesh.SetVertices(v);
            mesh.SetUVs(0, uv);
            mesh.SetTriangles(t, 0);
            mesh.bounds = new Bounds(Vector3.zero, new Vector3(1f, 2f, 1f));
            for (int i = 0; i < RingPool; i++)
            {
                var go = new GameObject("RiseRing");
                go.transform.SetParent(transform, false);
                go.AddComponent<MeshFilter>().sharedMesh = mesh;
                var r = go.AddComponent<MeshRenderer>();
                r.sharedMaterial = _ringMat;
                r.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
                r.receiveShadows = false;
                r.enabled = false;
                _rings[i] = r;
                _ringAge[i] = 1f;
            }
        }

        public void RingAt(float x, float z, float size, float age = 0f)
        {
            if (_rings[0] == null)
                MakeRings();
            int slot = 0;
            for (int i = 1; i < RingPool; i++)
                if (_ringAge[i] > _ringAge[slot])
                    slot = i;
            _rings[slot].transform.SetPositionAndRotation(new Vector3(x, 0.02f, z), Quaternion.identity);
            _rings[slot].transform.localScale = new Vector3(size, 1f, size);
            _ringAge[slot] = age;
            _rings[slot].enabled = true;
            if (age <= 0f)
                WaterRipples.Splash(new Vector3(x, 0f, z), 0.06f + size * 0.04f, 0.006f);
        }

        private void UpdateRings(float dt, Vector3 eye)
        {
            if (_rings[0] == null)
                MakeRings();
            for (int i = 0; i < RingPool; i++)
            {
                if (_ringAge[i] >= 1f)
                    continue;
                _ringAge[i] += dt / RingLife;
                if (_ringAge[i] >= 1f)
                {
                    _rings[i].enabled = false;
                    continue;
                }
                _ringProps!.SetFloat("_Age", _ringAge[i]);
                _rings[i].SetPropertyBlock(_ringProps);
            }
            _ringDue -= dt;
            if (_ringDue > 0f || Day == null || _model == null || _model.Agents.Count == 0)
                return;
            float rate = Core.Methods.Rises.PerMinute(Day.Hour, Day.Weather, Day.Wind);
            _ringDue = -MathF.Log(1f - (float)_ringRng.NextDouble() * 0.999f) * 60f / MathF.Max(rate, 0.05f);
            _ringMat!.SetFloat("_Light", 0.25f + 0.75f * (1f - Day.Night));
            var agents = _model.Agents;
            for (int tries = 0; tries < 12; tries++)
            {
                var a = agents[_ringRng.Next(agents.Count)];
                if (a.Hooked || a.Fear > 0f || !Core.Methods.Rises.Riser(Core.Methods.FeedingHabits.LayerOf(a.Species)))
                    continue;
                float dx = a.Position.X - eye.x, dz = a.Position.Y - eye.z;
                if (dx * dx + dz * dz > RingRange * RingRange)
                    continue;
                RingAt(a.Position.X, a.Position.Y, 1.4f + 0.8f * MathF.Min(a.Weight, 2f));
                Risen?.Invoke(a.Species, a.Position.X, a.Position.Y);
                return;
            }
        }

        private void Update()
        {
            if (_model == null || Watcher == null || _lake == null)
                return;
            UpdateRings(Mathf.Min(Time.deltaTime, 0.1f), Watcher.position);
            float dt = Mathf.Min(Time.deltaTime, 0.05f);
            var w = Watcher.position;
            float speed = (w - _lastWatcher).magnitude / Mathf.Max(Time.deltaTime, 1e-4f);
            _lastWatcher = w;
            _model.SurfaceMargin = SurfaceMargin();
            var cam = Camera.main;
            var eye = cam != null ? cam.transform.position : w + Vector3.up * 1.6f;
            MeasureLoaded();
            Recycle(dt, w, eye);
            _model.Step(dt, new Vec2(w.x, w.z), Mathf.Min(speed, 8f));

            int shown = 0, inRange = 0;
            foreach (var a in _model.Agents)
            {
                if (a.Hooked)
                    continue;
                float dist = new Vector2(a.Position.X - w.x, a.Position.Y - w.z).magnitude;
                if (dist > VisibleRange)
                    continue;
                inRange++;
                float len = LengthOf(a);
                var at = new Vector3(a.Position.X, -a.Depth, a.Position.Y);
                if (a.Depth < VisibleDepth + len * 1.5f && Sight(eye, at, a.Depth, Clarity) > MinSight && len * ViewScale >= MinShownLength)
                    Insert(dist, a, ref shown);
            }
            InRangeCount = inRange;
            _clock += dt;
            bool madeOne = false;
            int drawn = 0;
            for (int i = 0; i < shown; i++)
            {
                var a = _nearest[i].Agent!;
                if (!_shown.TryGetValue(a.Id, out var go))
                {
                    if (madeOne || !_byName.TryGetValue(a.Species, out var sp))
                        continue;
                    string id = Id(sp);
                    if (!ModelLibrary.Has("fish/" + id))
                        continue;
                    go = ModelLibrary.Fish(id);
                    if (go == null)
                        continue;
                    go.transform.SetParent(transform, false);
                    go.transform.localScale = Vector3.one * LengthOf(a) * ViewScale;
                    _shown[a.Id] = go;
                    madeOne = true;
                }
                go.SetActive(true);
                // the tail beats faster and wider the faster the fish goes (FS/Fish bends the body); the whole body only
                // yaws a little with each beat
                if (go.TryGetComponent<FishSwim>(out var swim))
                {
                    float effort = Mathf.Clamp01(a.Speed / 1.5f);
                    swim.Frequency = 0.9f + 4.5f * effort;
                    swim.Amplitude = 0.03f + 0.06f * effort;
                }
                float sway = Mathf.Sin(_clock * (4f + Mathf.Min(a.Speed, 2f) * 4f) + a.Id) * (1.5f + a.Speed * 2f);
                // the back under the waves over the nose, middle and tail now (a trough can be deeper than the model's margin), never at the
                // price of the belly in the bed
                float hx = Mathf.Sin(a.Heading) * a.Length * 0.5f, hz = Mathf.Cos(a.Heading) * a.Length * 0.5f;
                float surface = Mathf.Min(Waves.HeightAt(a.Position.X, a.Position.Y),
                    Mathf.Min(Waves.HeightAt(a.Position.X + hx, a.Position.Y + hz), Waves.HeightAt(a.Position.X - hx, a.Position.Y - hz)));
                float y = Mathf.Min(-a.Depth, surface - a.HalfHeight - 0.02f);
                y = Mathf.Max(y, -a.Bed + a.HalfHeight + 0.5f * FishSwimModel.Clearance(a));
                go.transform.SetPositionAndRotation(new Vector3(a.Position.X, y, a.Position.Y), Quaternion.Euler(0f, a.Heading * Mathf.Rad2Deg + sway, 0f));
                _seen[a.Id] = _clock;
                drawn++;
            }
            ShownCount = drawn;
            _drop.Clear();
            foreach (var (id, go) in _shown)
            {
                if (_seen.TryGetValue(id, out float seen) && seen >= _clock)
                    continue;
                go.SetActive(false);
                if (_clock - seen > 4f)
                    _drop.Add(id);
            }
            foreach (int id in _drop)
            {
                if (_shown.Remove(id, out var go))
                    Destroy(go);
                _seen.Remove(id);
            }
        }

        // ---------------------------------------------------------------- for the smoke test (lakefish)
        /// <summary>The fish swimming in the lake (agents), those within VisibleRange of the angler, those drawn now.</summary>
        public int AgentCount => _model?.Agents.Count ?? 0;
        public int InRangeCount { get; private set; }
        public int ShownCount { get; private set; }

        public struct FishAudit
        {
            /// <summary>Shown fish checked; of them, how many reach into the bed / out of the water (over 1 cm).</summary>
            public int Fish, IntoBed, OutOfWater;
            /// <summary>The deepest point into the bed and the highest out of the water (m; negative = clear of it).</summary>
            public float WorstBed, WorstTop;
            /// <summary>The fish whose lowest point is nearest the bed, and that gap (m).</summary>
            public Vector3 Nearest;
            public float NearestGap;
        }

        private static readonly Dictionary<Mesh, Vector3[]> AuditPoints = new();

        /// <summary>Every shown fish's model (a few hundred of its vertices as drawn, or its box's corners for a mesh
        /// that cannot be read) against the lake bed (Lake.HeightAt, what the terrain mesh is made of) and the waves.</summary>
        public FishAudit Audit()
        {
            var r = new FishAudit { WorstBed = float.MinValue, WorstTop = float.MinValue, NearestGap = float.MaxValue };
            if (_lake == null)
                return r;
            foreach (var go in _shown.Values)
            {
                if (go == null || !go.activeSelf)
                    continue;
                float bed = float.MinValue, top = float.MinValue;
                foreach (var mf in go.GetComponentsInChildren<MeshFilter>())
                {
                    var mesh = mf.sharedMesh;
                    if (mesh == null)
                        continue;
                    if (!AuditPoints.TryGetValue(mesh, out var pts))
                    {
                        if (mesh.isReadable)
                        {
                            var all = mesh.vertices;
                            int step = Math.Max(1, all.Length / 500);
                            pts = new Vector3[(all.Length + step - 1) / step];
                            for (int i = 0, k = 0; i < all.Length; i += step, k++)
                                pts[k] = all[i];
                        }
                        else
                        {
                            var b = mesh.bounds;
                            pts = new Vector3[8];
                            for (int i = 0; i < 8; i++)
                                pts[i] = b.center + Vector3.Scale(b.extents, new Vector3((i & 1) == 0 ? -1 : 1, (i & 2) == 0 ? -1 : 1, (i & 4) == 0 ? -1 : 1));
                        }
                        AuditPoints[mesh] = pts;
                    }
                    var m = mf.transform.localToWorldMatrix;
                    foreach (var v in pts)
                    {
                        var p = m.MultiplyPoint3x4(v);
                        bed = Mathf.Max(bed, _lake.HeightAt(p.x, p.z) - p.y);
                        top = Mathf.Max(top, p.y - Waves.HeightAt(p.x, p.z));
                    }
                }
                if (bed == float.MinValue)
                    continue;
                r.Fish++;
                if (bed > 0.01f)
                    r.IntoBed++;
                if (top > 0.01f)
                    r.OutOfWater++;
                r.WorstBed = Mathf.Max(r.WorstBed, bed);
                r.WorstTop = Mathf.Max(r.WorstTop, top);
                if (-bed < r.NearestGap)
                {
                    r.NearestGap = -bed;
                    r.Nearest = go.transform.position;
                }
            }
            return r;
        }

        /// <summary>Keeps the MaxShown nearest, sorted, without allocating.</summary>
        private void Insert(float dist, FishAgent a, ref int count)
        {
            int i;
            if (count < MaxShown)
                i = count++;
            else
            {
                i = MaxShown - 1;
                if (_nearest[i].Dist <= dist)
                    return;
            }
            while (i > 0 && _nearest[i - 1].Dist > dist)
            {
                _nearest[i] = _nearest[i - 1];
                i--;
            }
            _nearest[i] = (dist, a);
        }
    }
}

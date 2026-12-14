using System.Collections.Generic;
using System.IO;
using UnityEngine;

namespace FishingSim.Game
{
    /// <summary>
    /// The anglers by the water: seven factory anglers standing for a multiplayer session (0.22.3; the player's two bodies,
    /// each its own look, factory gear and method, a name over its head), 25-60 m apart round the shore, away from the
    /// pier, on level dry bank facing the water, the rig out where it was cast and the line through the rod's guides;
    /// without the factory files three of the older figures (the Meshy fisherman, the Retrieve rigs) with a red float.
    /// </summary>
    [DefaultExecutionOrder(100)]
    public sealed class Anglers : MonoBehaviour
    {
        private static readonly Vector3 FishermanHands = new(0.02f, 1.087f, 0.244f);
        private const float FishermanModelHeight = 1.904f, RodModelLength = 1.904f, RodGripX = 0.38f, RodBlankY = 0.13f, RodBottomY = -0.162f;

        public List<(Vector3 Seat, Vector3 Float)> Spots { get; } = new();
        public List<(Vector3 At, float Radius)> Solids { get; } = new();

        /// <summary>The user's posed anglers with their own rods and reels (Wedkarstwo/Retrieve): used when present,
        /// one kind after another, each reeling and casting by itself (<see cref="RetrieveRig.Auto"/>).</summary>
        public static readonly string[] RetrieveIds = { "anglers/spinning_retrieve", "anglers/feeder_retrieve", "anglers/casting_retrieve" };

        private static readonly string[] OldModelIds = { "meshy_fisherman", "meshy_spinning_rod",
            "anglers/spinning_retrieve", "anglers/feeder_retrieve", "anglers/casting_retrieve" };

        /// <summary>
        /// The session's anglers (the user on 0.22.3: seven anglers by the water standing for a multiplayer session, other
        /// players' figures, not villagers): the player's two bodies 4 to 3, each its own clothes, hat, height, factory
        /// rod (2.70 m: the clips' rod's sections) and reel, and method. The names are made up (no real people).
        /// </summary>
        private sealed record Who(string Name, bool Female, AnglerMotion.Method Method, string Rod, string Reel,
            Color Shirt, Color Vest, Color Trousers, bool Hat, float Height, Color Float);

        private static readonly Who[] Cast =
        {
            new("Okoniarz_Zbych", false, AnglerMotion.Method.Spinning, "factory/rod_esox_270", "factory/reel_r001_hokuto_szczyt_c2500s",
                new Color(0.55f, 0.75f, 1.45f), new Color(0.55f, 0.55f, 0.55f), new Color(0.75f, 0.75f, 0.7f), true, 1.02f, Color.red),
            new("ZielonySpławik", true, AnglerMotion.Method.Float, "factory/rod_wierzba_270", "factory/reel_r009_fjordline_pstrag_c2000s",
                new Color(0.6f, 1.35f, 0.6f), new Color(1.35f, 1.15f, 0.8f), new Color(0.6f, 0.7f, 1.0f), false, 0.97f, new Color(1f, 0.45f, 0.1f)),
            new("Karp_z_Mulistego", false, AnglerMotion.Method.Bottom, "factory/rod_picker_plus_270", "factory/reel_r018_borealis_luz_fb_2500",
                new Color(1.5f, 0.75f, 0.45f), new Color(0.5f, 0.6f, 0.45f), new Color(1.1f, 0.95f, 0.7f), false, 1.05f, Color.yellow),
            new("Leszcz_Nocą", false, AnglerMotion.Method.Float, "factory/rod_klen_270", "factory/reel_r051_ostoja_pajak_br_lt2500",
                new Color(1.2f, 1.2f, 1.25f), new Color(0.6f, 0.55f, 1.2f), new Color(0.45f, 0.45f, 0.5f), true, 0.95f, new Color(0.9f, 0.1f, 0.6f)),
            new("Jaźwiec77", true, AnglerMotion.Method.Spinning, "factory/rod_kurogane_jig_270", "factory/reel_r028_fjordline_strzala_4000",
                new Color(1.5f, 0.5f, 0.5f), new Color(1.25f, 1.25f, 1.2f), new Color(1.0f, 0.9f, 0.75f), false, 1.0f, Color.red),
            new("Brzana_PL", false, AnglerMotion.Method.Bottom, "factory/rod_gruntowka_270", "factory/reel_r017_fjordline_bieg_fb_4000",
                new Color(0.6f, 0.65f, 0.75f), new Color(0.4f, 0.35f, 0.3f), new Color(0.55f, 0.55f, 0.6f), true, 0.99f, Color.yellow),
            new("SrebrnaUklejka", true, AnglerMotion.Method.Float, "factory/rod_skerry_270", "factory/reel_r001_hokuto_szczyt_1000",
                new Color(1.25f, 0.8f, 1.5f), new Color(0.6f, 1.0f, 0.95f), new Color(0.85f, 0.75f, 0.65f), false, 0.94f, new Color(0.1f, 0.85f, 0.3f)),
        };

        /// <summary>How many anglers stand by the water.</summary>
        public const int Count = 7;

        /// <summary>The factory anglers (AnglerMotion) when their files are there, else the Meshy / Retrieve figures (the fallback).</summary>
        public static string[] ModelIds
        {
            get
            {
                if (!AnglerMotion.Present)
                    return OldModelIds;
                var ids = new List<string>(AnglerMotion.ModelIds);
                if (AnglerMotion.BothBodies)
                    ids.AddRange(new[] { AnglerMotion.MaleBodyId, AnglerMotion.MaleClipsId, AnglerMotion.FemaleBodyId, AnglerMotion.FemaleClipsId });
                // their own gear only when they stand there (FISHSIM_ANGLERS=0: the memory without them, gear included)
                foreach (var w in None ? System.Array.Empty<Who>() : Cast)
                    if (File.Exists(ModelLibrary.FileOf(w.Rod)) && File.Exists(ModelLibrary.FileOf(w.Reel)))
                    {
                        ids.Add(w.Rod);
                        ids.Add(w.Reel);
                    }
                var seen = new HashSet<string>();
                ids.RemoveAll(id => !seen.Add(id));
                return ids.ToArray();
            }
        }

        /// <summary>FISHSIM_ANGLERS=0 leaves the shore empty (the smoke measures the memory without them).</summary>
        /// <summary>How far from the player's start (m) the anglers may stand along the shore.</summary>
        private const float ShoreReach = 600f;

        /// <summary>The world's and the village's solids (trees, rocks, buildings): an angler stands clear of them.</summary>
        public IReadOnlyList<(Vector3 At, float Radius)>? Avoid { get; set; }

        private bool Clear(Vector2 p)
        {
            if (Avoid == null)
                return true;
            foreach (var (at, r) in Avoid)
                if (Vector2.Distance(new Vector2(at.x, at.z), p) < r + 0.6f)
                    return false;
            return true;
        }

        public static bool None => System.Environment.GetEnvironmentVariable("FISHSIM_ANGLERS") == "0";

        /// <summary>The names over the anglers are drawn (GameRoot: playing, no panel open).</summary>
        public static bool ShowNames;

        /// <summary>The player's rod (GameRoot): an angler's catch counts the swim fished there.</summary>
        public Fishing? Rod { get; set; }

        /// <summary>One angler by the water and its rig: the float, the lure or the feeder at the line's end.</summary>
        public sealed class Angler
        {
            public string Name = "";
            public AnglerMotion Motion = null!;
            public Transform Root = null!;
            public Vector3 Shore, ToWater, Target, End;
            public float CastDistance;
            public Transform? Rig;
            public LineRibbon Line = null!;
            public bool WasIn = true;
            /// <summary>The rig lies on the water this frame (cast out, not in the air or at the tip).</summary>
            public bool InWater;
            public float FlightT = -1f, Bob;
            public int Catches;
            public readonly List<Transform> Guides = new();
            public Vector3[] Points = new Vector3[48];
        }

        public List<Angler> Players { get; } = new();

        public void Build(Lake lake)
        {
            foreach (Transform c in transform)
                Destroy(c.gameObject);
            foreach (var a in Players)
                if (a.Line != null)
                    Destroy(a.Line.gameObject);
            Players.Clear();
            Spots.Clear();
            Solids.Clear();
            Fishing.OtherFloats.Clear();
            _lake = lake;
            var loc = lake.Location;
            var rng = new System.Random(loc.SeedKey.Length * 7919 + 17);
            float R(float a, float b) => a + (float)rng.NextDouble() * (b - a);
            float cx = 0f, cz = loc.OutlineCz, rx = loc.OutlineRx, rz = loc.OutlineRz;
            bool Level(float x, float z, float radius, float tol)
            {
                float h = lake.HeightAt(x, z);
                for (int k = 0; k < 8; k++)
                {
                    float a = k * Mathf.PI * 2f / 8f;
                    foreach (float r in new[] { radius * 0.5f, radius })
                        if (Mathf.Abs(lake.HeightAt(x + Mathf.Cos(a) * r, z + Mathf.Sin(a) * r) - h) > tol)
                            return false;
                }
                return true;
            }
            bool factory = AnglerMotion.Present;
            // FISHSIM_ANGLERS=0: none (the smoke's memory without them)
            int want = None ? 0 : factory ? Count : 3;
            // the spots (0.22.3): the shore within ShoreReach of the player's start, every 5 m, a land cell with water next
            // to it; from it, the first level, dry, free place 1.5-10 m back from the water (none by the pier, at the
            // player's place, on built ground or a path) with water at least 0.8 m deep 9 m out; then the anglers take a
            // chain along the shore 30-36 m apart, never more than 60 m from the one before, nearest the start (round the
            // whole lake only every ninth try held a spot: two anglers stood 560-730 m off the rest)
            var found = new List<(Vector2 Seat, Vector2 Waterline, Vector2 Dir, float Angle)>();
            var start0 = lake.StartPoint;
            var st0 = new Vector2(start0.x, start0.z);
            {
                const float cell = 5f;
                int n = Mathf.CeilToInt(ShoreReach / cell);
                var dirs = new[] { new Vector2(1f, 0f), new Vector2(-1f, 0f), new Vector2(0f, 1f), new Vector2(0f, -1f) };
                for (int ix = -n; ix <= n; ix++)
                    for (int iz = -n; iz <= n; iz++)
                    {
                        var p0 = st0 + new Vector2(ix, iz) * cell;
                        if (Vector2.Distance(p0, st0) > ShoreReach || Vector2.Distance(p0, st0) < 30f || lake.DepthAt(p0.x, p0.y) > 0f)
                            continue;
                        Vector2? toWater = null;
                        foreach (var d in dirs)
                            if (lake.DepthAt(p0.x + d.x * cell, p0.y + d.y * cell) > 0f)
                            {
                                toWater = d;
                                break;
                            }
                        if (toWater is not Vector2 tw)
                            continue;
                        // the true waterline and the shore's normal (across the depth's slope)
                        var wl = p0;
                        for (float dd = 0f; dd <= cell; dd += 0.25f)
                            if (lake.DepthAt(p0.x + tw.x * dd, p0.y + tw.y * dd) > 0f)
                            {
                                wl = p0 + tw * dd;
                                break;
                            }
                        float gx = lake.DepthAt(wl.x + 1.5f, wl.y) - lake.DepthAt(wl.x - 1.5f, wl.y);
                        float gz = lake.DepthAt(wl.x, wl.y + 1.5f) - lake.DepthAt(wl.x, wl.y - 1.5f);
                        var waterDir = new Vector2(gx, gz).sqrMagnitude > 1e-6f ? new Vector2(gx, gz).normalized : tw;
                        if (Mathf.Abs(wl.x) < 40f && wl.y > -40f)
                            continue;   // the pier
                        Vector2? spot = null;
                        for (float back = 1.5f; back <= 10f && spot == null; back += 0.5f)
                        {
                            var p = wl - waterDir * back;
                            if (lake.IsWalkable(p.x, p.y) && lake.DepthAt(p.x, p.y) <= 0f && !lake.Built(p.x, p.y, 3f) && lake.PathDistance(p.x, p.y) > 2.5f
                                && lake.HeightAt(p.x, p.y) <= 2.5f && Level(p.x, p.y, 2.5f, 0.35f) && Clear(p))
                                spot = p;
                        }
                        if (spot is not Vector2 stp)
                            continue;
                        var probe = wl + waterDir * 9f;
                        if (lake.DepthAt(probe.x, probe.y) < 0.8f)
                            continue;
                        found.Add((stp, wl, -waterDir, Mathf.Atan2(stp.y - cz, stp.x - cx)));
                    }
                found.Sort((a, b) => a.Angle.CompareTo(b.Angle));
            }
            // the chain: from each spot as the first, the next one 30-36 m on round the shore (the nearest to 33 m), the
            // chain broken where none is within 60 m; the full chain whose anglers stand nearest the start on average
            var chain = new List<int>();
            {
                float bestScore = float.MaxValue;
                var tryChain = new List<int>();
                for (int s0 = 0; s0 < found.Count; s0++)
                {
                    tryChain.Clear();
                    tryChain.Add(s0);
                    int at = s0;
                    while (tryChain.Count < want)
                    {
                        int next = -1;
                        float nextErr = float.MaxValue;
                        for (int step = 1; step < found.Count; step++)
                        {
                            int c = (at + step) % found.Count;
                            if (c == s0)
                                break;
                            float d = Vector2.Distance(found[at].Seat, found[c].Seat);
                            if (d > 60f && step > 40)
                                break;
                            bool clear = true;
                            foreach (int q in tryChain)
                                if (Vector2.Distance(found[q].Seat, found[c].Seat) < 25f)
                                    clear = false;
                            if (!clear || d < 27f || d > 60f)
                                continue;
                            float err = Mathf.Abs(d - 33f);
                            if (err < nextErr)
                            {
                                nextErr = err;
                                next = c;
                            }
                            if (d > 36f && next >= 0)
                                break;
                        }
                        if (next < 0)
                            break;
                        tryChain.Add(next);
                        at = next;
                    }
                    float score = 0f;
                    foreach (int q in tryChain)
                        score += Vector2.Distance(found[q].Seat, st0);
                    score = score / tryChain.Count + (want - tryChain.Count) * 10000f;
                    if (score < bestScore)
                    {
                        bestScore = score;
                        chain.Clear();
                        chain.AddRange(tryChain);
                    }
                }
            }
            {
                var gaps = new System.Text.StringBuilder();
                for (int k = 1; k < chain.Count; k++)
                    gaps.Append(Vector2.Distance(found[chain[k - 1]].Seat, found[chain[k]].Seat).ToString("0")).Append(' ');
                Debug.Log($"ANGLERS {found.Count} shore spots within {ShoreReach:0} m of the start, the chain of {chain.Count}: gaps (m) {gaps}");
            }
            int take = chain.Count;
            for (int k = 0; k < take; k++)
            {
                var (seat, waterline, dir, _) = found[chain[k]];
                var toWater = -dir;
                float castOut = !factory ? R(9f, 13f) : Cast[Spots.Count % Cast.Length].Method switch
                {
                    AnglerMotion.Method.Spinning => R(16f, 26f),
                    AnglerMotion.Method.Bottom => R(18f, 28f),
                    _ => R(9f, 14f),
                };
                var floatAt = seat + toWater * (Vector2.Distance(seat, waterline) + castOut);
                for (int kk = 0; kk < 8 && lake.DepthAt(floatAt.x, floatAt.y) < 0.8f; kk++)
                    floatAt = seat + toWater * (Vector2.Distance(seat, waterline) + (castOut *= 0.8f));
                if (lake.DepthAt(floatAt.x, floatAt.y) < 0.8f)
                    continue;
                float h = lake.HeightAt(seat.x, seat.y);
                var root = new GameObject("Angler").transform;
                root.SetParent(transform, false);
                root.SetPositionAndRotation(new Vector3(seat.x, h, seat.y), Quaternion.Euler(0f, Mathf.Atan2(toWater.x, toWater.y) * Mathf.Rad2Deg, 0f));
                AnglerMotion? motion = null;
                if (factory)
                    motion = AnglerMotion.BothBodies ? Player(root, Spots.Count) : AnglerMotion.CreateNpc(root, Spots.Count);
                if (motion == null && !Factory(root, Spots.Count) && !Retrieving(root, Spots.Count) && !Standing(root))
                {
                    Destroy(root.gameObject);
                    return;
                }
                var at3 = new Vector3(floatAt.x, 0f, floatAt.y);
                if (motion != null)
                {
                    var who = Cast[Spots.Count % Cast.Length];
                    var a = new Angler
                    {
                        Name = AnglerMotion.BothBodies ? who.Name : "",
                        Motion = motion,
                        Root = root,
                        Shore = new Vector3(waterline.x, 0f, waterline.y),
                        ToWater = new Vector3(toWater.x, 0f, toWater.y),
                        Target = at3,
                        CastDistance = Vector2.Distance(seat, floatAt),
                        Bob = R(0f, 6f),
                    };
                    a.Rig = MakeRig(motion.Fishes, who.Float);
                    a.Line = LineRibbon.Create("AnglerLine", a.Points.Length);
                    a.Line.Diameter = motion.Fishes == AnglerMotion.Method.Spinning ? 0.00018f : 0.00016f;
                    a.Line.Color = new Color(0.82f, 0.86f, 0.84f, 0.75f);
                    motion.Landed += m => Caught(m);
                    Players.Add(a);
                }
                else
                {
                    var bob = new MeshKit();
                    bob.Tube(new Vector3(0f, -0.05f, 0f), new Vector3(0f, 0.08f, 0f), 0.025f, 0.012f, 8, Col.Lin(0.9f, 0.18f, 0.12f), Col.Lin(0.95f, 0.85f, 0.2f), true);
                    var bobGo = new GameObject("Float");
                    bobGo.transform.SetParent(transform, false);
                    bobGo.transform.position = new Vector3(floatAt.x, 0.03f, floatAt.y);
                    bobGo.AddComponent<MeshFilter>().sharedMesh = bob.ToMesh("Float");
                    bobGo.AddComponent<MeshRenderer>().sharedMaterial = Materials.Lit(0.4f, 0f);
                }
                Solids.Add((root.position, 0.45f));
                Spots.Add((root.position, at3));
            }
            Debug.Log($"ANGLERS {Spots.Count} by the water on {loc.SeedKey}" + (Players.Count > 0
                ? ": " + string.Join(", ", Players.ConvertAll(p => $"{p.Name} ({(p.Motion.IsFemale ? "F" : "M")}, {p.Motion.Fishes}, {p.Motion.RodModel.Replace("factory/", "")} + {p.Motion.ReelModel.Replace("factory/", "")}, cast {p.CastDistance:0} m)"))
                : ""));
        }

        private Lake? _lake;

        /// <summary>
        /// The rig's place checked on the lake as it is now: the anglers were seated by the lake's outline before its
        /// terrain had loaded, and a place the outline put 0.8 m deep could lie on the terrain's land (an angler's line
        /// ended in the grass 11 m out: Dostęp on 0.22.3, the anglers smoke). Not on water, it comes nearer the angler
        /// and turns up to 40 deg either way until it is.
        /// </summary>
        private void WaterTarget(Angler a)
        {
            if (_lake == null || _lake.DepthAt(a.Target.x, a.Target.z) >= 0.5f)
                return;
            var seat = a.Root.position;
            seat.y = 0f;
            float far = a.CastDistance;
            foreach (float share in new[] { 1f, 0.85f, 0.7f, 0.55f, 0.4f })
                foreach (float deg in new[] { 0f, 12f, -12f, 25f, -25f, 40f, -40f })
                {
                    var dir = Quaternion.AngleAxis(deg, Vector3.up) * a.ToWater;
                    var at = seat + dir * (far * share);
                    if (_lake.DepthAt(at.x, at.z) >= 0.8f)
                    {
                        a.Target = new Vector3(at.x, 0f, at.z);
                        a.CastDistance = far * share;
                        return;
                    }
                }
        }

        /// <summary>The rig at an angler's line end: a float (its own colour), a feeder (lead grey, on the bottom) or a lure
        /// (hidden under the surface: the line ends at the water).</summary>
        private Transform MakeRig(AnglerMotion.Method method, Color top)
        {
            var kit = new MeshKit();
            if (method == AnglerMotion.Method.Float)
            {
                kit.Tube(new Vector3(0f, -0.06f, 0f), new Vector3(0f, 0.02f, 0f), 0.006f, 0.014f, 10, Col.Lin(0.95f, 0.95f, 0.92f), Col.Lin(top.r, top.g, top.b), true);
                kit.Tube(new Vector3(0f, 0.02f, 0f), new Vector3(0f, 0.11f, 0f), 0.014f, 0.003f, 10, Col.Lin(top.r, top.g, top.b), Col.Lin(top.r, top.g, top.b), true);
            }
            else
                kit.Tube(new Vector3(0f, -0.03f, 0f), new Vector3(0f, 0.03f, 0f), 0.012f, 0.012f, 8, Col.Lin(0.25f, 0.27f, 0.28f), Col.Lin(0.35f, 0.36f, 0.36f), true);
            var go = new GameObject(method == AnglerMotion.Method.Float ? "Float" : method == AnglerMotion.Method.Bottom ? "Feeder" : "Lure");
            go.transform.SetParent(transform, false);
            go.AddComponent<MeshFilter>().sharedMesh = kit.ToMesh(go.name);
            go.AddComponent<MeshRenderer>().sharedMaterial = Materials.Lit(0.4f, 0f);
            return go.transform;
        }

        /// <summary>An angler landed a fish: the water there counts as fished (SwimPressure, as the player's catches).</summary>
        private void Caught(AnglerMotion m)
        {
            foreach (var a in Players)
                if (a.Motion == m)
                {
                    a.Catches++;
                    Rod?.OtherAnglerCaught(a.Target);
                }
        }

        private void Update()
        {
            if (_lake == null)
                return;
            Fishing.OtherFloats.Clear();
            float dt = Mathf.Min(Time.deltaTime, 0.1f);
            foreach (var a in Players)
            {
                var m = a.Motion;
                if (m == null)
                    continue;
                // the cast leaves: the rig flies from the tip to its place (1.1 s)
                if (a.WasIn && !m.LineIn)
                {
                    a.FlightT = 0f;
                    WaterTarget(a);
                }
                a.WasIn = m.LineIn;
                if (!m.LineIn && a.FlightT < 0f && (m.Waiting || m.PoseNow == AnglerMotion.Pose.BailCloseCrank))
                {
                    WaterTarget(a);
                    a.End = a.Target;
                }
                if (!m.LineIn)
                    Fishing.OtherFloats.Add((a.End, a.Name));
            }
        }

        private void LateUpdate()
        {
            var cam = Camera.main;
            float dt = Mathf.Min(Time.deltaTime, 0.1f);
            foreach (var a in Players)
            {
                var m = a.Motion;
                if (m == null || a.Line == null)
                    continue;
                var tipV = m.TipPoint;
                if (tipV is not Vector3 tip)
                {
                    a.Line.gameObject.SetActive(false);
                    continue;
                }
                float dist = cam != null ? Vector3.Distance(cam.transform.position, a.Root.position) : 0f;
                bool show = dist < 140f;
                a.Line.gameObject.SetActive(show);
                a.Bob += dt;
                // where the rig is now
                bool inWater;
                if (m.LineIn)
                {
                    a.End = tip + Vector3.down * (m.Fishes == AnglerMotion.Method.Float ? 0.6f : 0.35f);
                    inWater = false;
                    a.FlightT = -1f;
                }
                else if (a.FlightT >= 0f)
                {
                    a.FlightT += dt / 1.1f;
                    float t = Mathf.Clamp01(a.FlightT);
                    a.End = Vector3.Lerp(tip, a.Target, t) + Vector3.up * (Mathf.Sin(t * Mathf.PI) * 0.18f * a.CastDistance);
                    inWater = t >= 1f;
                    if (t >= 1f)
                    {
                        a.FlightT = -1f;
                        a.End = a.Target;
                    }
                }
                else
                {
                    inWater = true;
                    // drawn in by the reel (the retrieve, the fight) towards the bank: there at the step's end
                    if (m.PoseNow is AnglerMotion.Pose.Reel or AnglerMotion.Pose.FightHold or AnglerMotion.Pose.FightPump or AnglerMotion.Pose.Strike)
                    {
                        var bank = a.Shore + a.ToWater * 1.2f;
                        var to = bank - a.End;
                        to.y = 0f;
                        float left = Mathf.Max(m.StepLeft, 0.4f);
                        var next = a.End + to * Mathf.Min(1f, dt / left);
                        // never drawn over land (a bar between the float and the bank: the line's end lay in the grass,
                        // the anglers smoke r9): there it stays until the next cast lifts it
                        if (_lake == null || _lake.DepthAt(next.x, next.z) >= 0.1f)
                            a.End = next;
                        if (m.Fighting)
                        {
                            var side = a.End + Vector3.Cross(Vector3.up, a.ToWater) * (Mathf.Sin(a.Bob * 1.7f) * 0.6f * dt);
                            if (_lake == null || _lake.DepthAt(side.x, side.z) >= 0.1f)
                                a.End = side;
                        }
                    }
                    a.End.y = 0f;
                }
                // a rig "on the water" over land (the spinning anglers cast again without their rig coming in: it stayed
                // where the lake's outline, not its terrain, had it; the anglers smoke r10): to a place on the water
                if (inWater && _lake != null && _lake.DepthAt(a.End.x, a.End.z) < 0.1f)
                {
                    WaterTarget(a);
                    if (_lake.DepthAt(a.Target.x, a.Target.z) >= 0.1f)
                        a.End = a.Target;
                    else
                        inWater = false;
                }
                a.InWater = inWater;
                if (a.Rig != null)
                {
                    bool showRig = show && (m.Fishes == AnglerMotion.Method.Float || !inWater);
                    if (a.Rig.gameObject.activeSelf != showRig)
                        a.Rig.gameObject.SetActive(showRig);
                    if (showRig)
                    {
                        var p = a.End;
                        if (inWater)
                            p.y = 0.01f + Mathf.Sin(a.Bob * 2.1f) * 0.006f - (m.Fighting && m.Fishes == AnglerMotion.Method.Float ? 0.12f : 0f);
                        a.Rig.position = p;
                        a.Rig.rotation = Quaternion.identity;
                    }
                }
                if (!show)
                    continue;
                // the line: from the spool through every guide to the tip, then to the rig (sagging when slack)
                int n = 0;
                if (m.SpoolNode is { } spool)
                    a.Points[n++] = spool.position;
                foreach (var g in m.ClipGuides)
                    if (n < a.Points.Length - 14)
                        a.Points[n++] = g.position;
                a.Points[n++] = tip;
                var end = inWater ? new Vector3(a.End.x, 0.005f, a.End.z) : a.End;
                float span = Vector3.Distance(tip, end);
                float sag = m.LineIn ? 0f : m.Waiting ? 0.04f * span : 0.015f * span;
                const int segs = 12;
                for (int k = 1; k <= segs; k++)
                {
                    float t = k / (float)segs;
                    var p = Vector3.Lerp(tip, end, t) + Vector3.down * (sag * 4f * t * (1f - t));
                    if (inWater && p.y < 0.005f)
                        p.y = 0.005f;
                    a.Points[n++] = p;
                }
                a.Line.SetPositions(a.Points, n);
            }
        }

        /// <summary>The names over the anglers (other players' names in a session): small, fading out from 35 to 60 m.</summary>
        private void OnGUI()
        {
            if (!ShowNames || Event.current.type != EventType.Repaint)
                return;
            var cam = Camera.main;
            if (cam == null)
                return;
            GUI.depth = 10;
            _nameStyle ??= new GUIStyle(GUI.skin.label) { alignment = TextAnchor.MiddleCenter, fontSize = 14, fontStyle = FontStyle.Bold };
            float scale = Screen.height / 1080f;
            _nameStyle.fontSize = Mathf.RoundToInt(15f * Mathf.Max(0.8f, scale));
            foreach (var a in Players)
            {
                if (string.IsNullOrEmpty(a.Name) || a.Motion == null)
                    continue;
                var head = a.Root.position + Vector3.up * (2.05f * a.Root.localScale.y);
                float d = Vector3.Distance(cam.transform.position, head);
                float alpha = 1f - Mathf.InverseLerp(35f, 60f, d);
                if (alpha <= 0.01f)
                    continue;
                var sp = cam.WorldToScreenPoint(head);
                if (sp.z <= 0.2f)
                    continue;
                float x = sp.x, y = Screen.height - sp.y;
                var size = _nameStyle.CalcSize(new GUIContent(a.Name));
                var r = new Rect(x - size.x / 2f, y - size.y, size.x, size.y);
                var old = GUI.color;
                GUI.color = new Color(0f, 0f, 0f, 0.55f * alpha);
                GUI.Label(new Rect(r.x + 1.5f, r.y + 1.5f, r.width, r.height), a.Name, _nameStyle);
                GUI.color = new Color(0.94f, 0.92f, 0.82f, 0.9f * alpha);
                GUI.Label(r, a.Name, _nameStyle);
                GUI.color = old;
            }
        }

        private GUIStyle? _nameStyle;

        /// <summary>The factory angler (V0.3 body, V0.5 clips) casting and retrieving by himself, feet on the ground,
        /// facing the water (+Z); false without the models (the older figures follow).</summary>
        private static bool Factory(Transform root, int index) => AnglerMotion.CreateNpc(root, index) != null;

        /// <summary>One of the session's anglers (<see cref="Cast"/>): its body, gear, look and method.</summary>
        private AnglerMotion? Player(Transform root, int index)
        {
            var who = Cast[index % Cast.Length];
            var m = AnglerMotion.CreateNpc(root, index + 1, who.Female, who.Rod, who.Reel);
            if (m == null)
                return null;
            m.Fishes = who.Method;
            m.Outfit(who.Shirt, who.Vest, who.Trousers, who.Hat);
            root.localScale = Vector3.one * who.Height;
            return m;
        }

        /// <summary>One of the posed retrieve anglers, feet on the ground, his rod's tip towards the water (+Z).</summary>
        private static bool Retrieving(Transform root, int index)
        {
            var id = RetrieveIds[index % RetrieveIds.Length];
            if (!ModelLibrary.Has(id) || ModelLibrary.Spawn(id) is not { } man)
                return false;
            man.transform.SetParent(root, false);
            var tip = ModelLibrary.Find(man.transform, "Wedka/Szczytowka");
            if (tip != null)
            {
                var way = root.InverseTransformDirection(Vector3.ProjectOnPlane(tip.position - man.transform.position, Vector3.up));
                man.transform.localRotation = Quaternion.FromToRotation(new Vector3(way.x, 0f, way.z).normalized, Vector3.forward);
            }
            foreach (var r in man.GetComponentsInChildren<SkinnedMeshRenderer>())
                r.updateWhenOffscreen = false;
            var rig = RetrieveRig.Attach(man);
            if (rig != null)
                rig.Auto = true;
            return true;
        }

        /// <summary>Scenery.StandingAngler: the man 1.8 m tall, the rod 1.7 m held by its reel seat at his hands.</summary>
        private static bool Standing(Transform root)
        {
            const float height = 1.8f, rodLength = 1.7f;
            var man = ModelLibrary.Spawn("meshy_fisherman");
            var rod = ModelLibrary.Spawn("meshy_spinning_rod");
            if (man == null || rod == null)
            {
                if (man != null) Destroy(man);
                if (rod != null) Destroy(rod);
                return false;
            }
            // PropAsset.Create: scaled to its height, centred on x/z, feet on the ground
            var mb = ModelLibrary.BoundsOf("meshy_fisherman");
            float km = height / Mathf.Max(mb.size.y, 0.001f);
            var manHolder = new GameObject("Fisherman").transform;
            manHolder.SetParent(root, false);
            man.transform.SetParent(manHolder, false);
            man.transform.localScale = Vector3.one * km;
            man.transform.localPosition = new Vector3(-mb.center.x * km, -mb.min.y * km, -mb.center.z * km);

            float k = rodLength / RodModelLength;
            var rbnd = ModelLibrary.BoundsOf("meshy_spinning_rod");
            var rodHolder = new GameObject("Rod").transform;
            rodHolder.SetParent(root, false);
            rod.transform.SetParent(rodHolder, false);
            rod.transform.localScale = Vector3.one * k;
            rod.transform.localPosition = new Vector3(-rbnd.center.x * k, -rbnd.min.y * k, -rbnd.center.z * k);
            // the rod lies along x (glTF mirrored: tip at +x, butt at -x), the reel below; the tip to the water rising 25 deg
            var hands = new Vector3(-FishermanHands.x, FishermanHands.y, FishermanHands.z) * (height / FishermanModelHeight);
            var tipWay = new Vector3(0f, Mathf.Sin(25f * Mathf.Deg2Rad), Mathf.Cos(25f * Mathf.Deg2Rad));
            var x = tipWay;
            var y = (Vector3.up - tipWay * Vector3.Dot(Vector3.up, tipWay)).normalized;
            var rot = Quaternion.LookRotation(Vector3.Cross(x, y), y);
            var grip = new Vector3(-RodGripX * k, (RodBlankY - RodBottomY) * k, 0f);
            rodHolder.localRotation = rot;
            rodHolder.localPosition = hands - rot * grip;
            return true;
        }
    }
}

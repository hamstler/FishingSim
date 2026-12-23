using System.Collections.Generic;
using System.Linq;
using FishingSim.Core;
using FishingSim.Core.Camp;
using FishingSim.Data;
using UnityEngine;
using Mathf = UnityEngine.Mathf;

namespace FishingSim.Game
{
    /// <summary>
    /// Camp life (Core/Camp): digging for worms with the shovel, sweeping insects with the net, the lift net for live
    /// bait, forest pickings (porcini, chanterelles, blueberries round the trees, growing back after a game day), the
    /// angler's campfire by the pier and the village hearth, and the village notice board.
    /// </summary>
    public sealed class Camp : MonoBehaviour
    {
        public sealed class Patch
        {
            public ForageKind Kind;
            public Vector3 At;
            public GameObject Shape = null!;
            public float PickedAt = -1000f;
        }

        public List<Patch> Patches { get; } = new();
        public List<Campfire> Fires { get; } = new();
        public Vector3 Board { get; private set; }

        private readonly List<Vector3> _dug = new();
        private readonly SystemRng _rng = new();
        private float _liftDownAt = -1f;
        private Vector3 _liftAt;

        public bool LiftDown => _liftDownAt >= 0f;

        public void Build(Lake lake)
        {
            foreach (Transform c in transform)
                Destroy(c.gameObject);
            Patches.Clear();
            Fires.Clear();
            _dug.Clear();
            _liftDownAt = -1f;
            // the angler's campfire on dry ground near the pier, the village hearth by the square
            // (4 m up within 14 m was met on none of the fisheries tried: then any dry bank within 24 m)
            if ((Spot(lake, new Vector3(0f, 0f, 7f), 4f, 14f) ?? Spot(lake, new Vector3(0f, 0f, 9f), 1.5f, 24f)) is { } camp)
            {
                Fires.Add(Campfire.Create(transform, camp, "Twoje ognisko", true));
                Pitch(lake, camp);
            }
            var plaza = lake.Location.PlazaCenter;
            if (Spot(lake, new Vector3(plaza.X + 7f, 0f, plaza.Y + 5f), 0f, 10f, allowBuilt: true) is { } hearth)
                Fires.Add(Campfire.Create(transform, hearth, "Ognisko we wsi", true));
            // the notice board on the square
            var board = new Vector3(plaza.X - 4f, 0f, plaza.Y + 2f);
            board.y = lake.HeightAt(board.x, board.z);
            Board = board;
            BuiltBoard(board,Quaternion.LookRotation(new Vector3(plaza.X-board.x,0f,plaza.Y-board.z)));
            // forest pickings round the trees inside the map
            var rng = new System.Random(lake.Location.SeedKey.Length * 7919);
            for (int tries = 0; tries < 4000 && Patches.Count < 42; tries++)
            {
                float x = Mathf.Lerp(lake.XMin + 20f, lake.XMax - 20f, (float)rng.NextDouble());
                float z = Mathf.Lerp(lake.ZMin + 20f, lake.ZMax - 10f, (float)rng.NextDouble());
                float h = lake.HeightAt(x, z);
                if (h < 1.3f || lake.PlayDistance(x, z) > -15f || lake.Built(x, z) || !lake.IsForest(x, z, h))
                    continue;
                var kind = Foraging.KindFor(0.8f, (float)rng.NextDouble(), _rng);
                var at = new Vector3(x, h, z);
                Patches.Add(new Patch { Kind = kind, At = at, Shape = ForageShape(kind, at, rng.Next()) });
            }
        }

        /// <summary>
        /// The angler's camp round the fire (the user's Meshy props): a tripod with the cooking pot over it, a kettle and a
        /// pan with fish by the stones, a tent behind the seat logs, a folding chair facing the water with a thermos and a
        /// mug, the backpack, a rolled sleeping bag, the tackle box with a lantern, the worm tin, the groundbait bucket,
        /// split firewood, a rod rack and the shovel, insect net and lift net laid on the grass. A piece whose ground is
        /// wet, built on or off the walkable bank is left out.
        /// </summary>
        private void Pitch(Lake lake, Vector3 fire)
        {
            var root = new GameObject("CampGear").transform;
            root.SetParent(transform, false);
            // (id, angle round the fire in radians, metres out, yaw towards the fire + this, the turn inside the holder)
            (string Id, float Angle, float Out, float Yaw, Quaternion Turn)[] gear =
            {
                ("props/campfire_tripod", 0f, 0f, 0f, Quaternion.identity),
                ("props/enamel_kettle", -0.6f, 0.9f, 40f, Quaternion.identity),
                ("props/frying_pan_fish", 3.7f, 0.95f, 80f, Quaternion.identity),
                ("props/camping_tent", 1.57f, 4.3f, 0f, Quaternion.identity),
                ("props/camp_chair", 4.3f, 1.9f, 0f, Quaternion.identity),
                ("props/thermos", 4.65f, 2.05f, 0f, Quaternion.identity),
                ("props/enamel_mug", 4.78f, 2.0f, 30f, Quaternion.identity),
                ("props/angler_backpack", 1.05f, 3.1f, 20f, Quaternion.identity),
                ("props/sleeping_bag", 2.05f, 3.3f, 90f, Quaternion.identity),
                ("props/tackle_box", 5.15f, 2.3f, 10f, Quaternion.identity),
                ("props/hurricane_lantern", 5.45f, 2.25f, 0f, Quaternion.identity),
                ("props/worm_tin", 5.75f, 2.0f, 0f, Quaternion.identity),
                ("props/groundbait_bucket", 5.95f, 2.45f, 0f, Quaternion.identity),
                ("props/firewood_stack", 3.15f, 3.0f, 90f, Quaternion.identity),
                ("props/rod_rack", 0.45f, 3.6f, 0f, Quaternion.identity),
                ("props/shovel", 3.55f, 2.4f, 70f, Quaternion.Euler(90f, 0f, 0f)),
                ("props/insect_net", 2.75f, 2.6f, 20f, Quaternion.Euler(90f, 0f, 0f)),
                ("props/lift_net", 0.1f, 2.7f, 0f, Quaternion.identity),
            };
            int placedCount = 0;
            foreach (var (id, angle, distance, yaw, turn) in gear)
            {
                var p = fire + new Vector3(Mathf.Cos(angle), 0f, Mathf.Sin(angle)) * distance;
                float h = lake.HeightAt(p.x, p.z);
                if (distance > 0f && (h < 1.05f || !lake.IsWalkable(p.x, p.z) || lake.Built(p.x, p.z, 0.5f) || Lake.OnPier(p.x, p.z)))
                    continue;
                // facing the fire (the tent's door, the chair, the backpack's straps away from it)
                float face = distance > 0f ? Mathf.Atan2(-Mathf.Cos(angle), -Mathf.Sin(angle)) * Mathf.Rad2Deg : 0f;
                var at = new Vector3(p.x, distance > 0f ? h : fire.y, p.z);
                var placed = Dressing.PlaceMeshy(root, id, at, face + yaw, turn, id == "props/camping_tent" || id == "props/campfire_tripod" ? 120f : 45f);
                if (placed != null)
                    placedCount++;
                // the pot hangs from the tripod's chain over the flames
                if (placed != null && id == "props/campfire_tripod")
                    Dressing.PlaceMeshy(root, "props/cooking_pot", fire + Vector3.up * 0.42f, 0f, Quaternion.identity, 45f);
            }
            Debug.Log($"Camp gear: {placedCount} of {gear.Length} pieces round the fire at {fire}");
        }

        private void BuiltBoard(Vector3 board, Quaternion facing)
        {
            var k = new MeshKit();
            var wood = Col.Lin(0.36f, 0.27f, 0.18f);
            var trim=Col.Lin(.53f,.36f,.20f);
            var dark=Col.Lin(.22f,.15f,.10f);
            var slate=Col.Lin(.25f,.28f,.29f);
            void Beam(float x,float y,float z,float w,float h,float d,Color c,float pitch=0)
                => k.Box(new Vector3(x,y,z),new Vector3(w,h,d),Quaternion.Euler(pitch,0,0),c);
            Beam(0,1.52f,-.044f,1.94f,1.21f,.075f,dark);
            for(int j=0;j<12;j++)
                Beam((j-5.5f)*.16f,1.52f,.01f,.157f,1.18f,.04f,wood*(.87f+.09f*(j%4)));
            for(int side=-1;side<=1;side+=2)
            {
                Beam(side*1.01f,1.06f,0,.146f,2.52f,.16f,trim);
                Beam(side*1.01f,.15f,0,.19f,.42f,.20f,slate);
                Beam(0,2.37f,side*.205f,2.44f,.083f,.49f,slate,side*23f);
                Beam(0,2.257f,side*.432f,2.48f,.10f,.071f,trim);
                for(int j=0;j<3;j++)
                    Beam(0,2.49f-.058f*j,side*(.08f+.14f*j),2.46f,.04f,.17f,slate*(1f+.12f*j),side*18f);
            }
            Beam(0,2.546f,0,2.51f,.076f,.12f,dark);
            Beam(0,.92f,.015f,2.24f,.105f,.23f,trim);
            Beam(0,2.121f,.01f,2.1f,.30f,.164f,Col.Lin(.09f,.23f,.22f));
            // Hand-set brass lettering faces the square, front is local +Z.
            string[] title={"01110/10001/10001/10001/10001/10001/01110",
                "01111/10000/10000/10111/10001/10001/01110",
                "01000/01000/01110/11000/01000/01000/01111",
                "01110/10001/10001/10001/10001/10001/01110",
                "01111/10000/10000/01110/00001/00001/11110",
                "11111/00001/00010/00100/01000/10000/11111",
                "11111/10000/10000/11110/10000/10000/11111",
                "10001/11001/11001/10101/10011/10011/10001",
                "11111/00100/00100/00100/00100/00100/11111",
                "01110/10001/10001/11111/10001/10001/10001"};
            for(int j=0;j<title.Length;j++)
            for(int row=0;row<7;row++)
            for(int col=0;col<5;col++)
            {
                if(title[j][row*6+col]!='1') continue;
                int start=col;
                while(col<4 && title[j][row*6+col+1]=='1') col++;
                Beam((4.5f-j)*.171f+(2f-(start+col)*.5f)*.024f,2.12f+(3-row)*.025f,.101f,
                    (col-start+1)*.024f,.025f,.014f,Col.Lin(.99f,.85f,.54f));
            }
            var notes = new MeshKit();
            // yellowed sheets of different ages, each with lines of ink and a pin (one plain white was a flat colour)
            var papers = new[] { Col.Lin(0.78f, 0.72f, 0.56f), Col.Lin(0.7f, 0.62f, 0.44f), Col.Lin(0.82f, 0.78f, 0.66f), Col.Lin(0.66f, 0.6f, 0.47f), Col.Lin(0.76f, 0.68f, 0.5f) };
            var ink = Col.Lin(0.16f, 0.14f, 0.13f);
            for (int i = 0; i < 8; i++)
            {
                var at = new Vector3(-.65f + i%4*.43f, 1.23f + (i/4)*.465f + (i%2)*.027f, .046f);
                var turn = Quaternion.Euler(0, 0, (i*7)%13-6);
                notes.Box(at, new Vector3(0.32f, 0.39f, 0.01f), turn, papers[i%papers.Length]);
                var seal=at+turn*new Vector3(.093f,-.135f,.008f);
                var wax=Col.Lin(.57f,.105f,.054f);
                notes.Tube(seal,seal+Vector3.forward*.005f,.024f,.024f,10,wax,wax,true);
                for (int line = 0; line < 7; line++)
                {
                    float w = line == 0 ? 0.12f : 0.17f - 0.04f * ((line * 7 + i * 3) % 3) / 2f;
                    float x = line == 0 ? 0f : -0.085f + w / 2f;
                    notes.Box(at + turn * new Vector3(x, 0.1f - line * 0.03f - (line > 0 ? 0.015f : 0f), 0f), new Vector3(w, line == 0 ? 0.014f : 0.007f, 0.013f), turn, ink * (line == 0 ? 1f : 1.6f));
                }
                notes.Box(at + turn * new Vector3(0f, 0.164f, .009f), new Vector3(0.018f, 0.018f, 0.02f), turn, Col.Lin(.76f,.19f,.08f));
            }
            // weathered planks for the board, linen-grained paper for the notes (no flat colours)
            var boardGo = Shape(transform, "NoticeBoard", k, board, facing, "weathered_brown_planks");
            Shape(boardGo.transform, "Notes", notes, board, facing, "rough_linen");
        }

        private static Vector3? Spot(Lake lake, Vector3 around, float minH, float radius, bool allowBuilt = false)
        {
            for (float r = 0f; r <= radius; r += 1f)
                for (int k = 0; k < 12; k++)
                {
                    float a = k / 12f * Mathf.PI * 2f;
                    float x = around.x + Mathf.Cos(a) * r, z = around.z + Mathf.Sin(a) * r;
                    float h = lake.HeightAt(x, z);
                    if (h > Mathf.Max(minH, 1.05f) && lake.IsWalkable(x, z) && (allowBuilt || !lake.Built(x, z, 1f)) && !Lake.OnPier(x, z))
                        return new Vector3(x, h, z);
                }
            return null;
        }

        /// <summary>A built shape in a photographed set, its colours from the mesh (the flat material only without the set).</summary>
        private GameObject Shape(Transform parent, string name, MeshKit k, Vector3 at, Quaternion rot, string set)
        {
            var go = new GameObject(name);
            go.transform.SetParent(parent, false);
            go.transform.SetPositionAndRotation(at, rot);
            go.AddComponent<MeshFilter>().sharedMesh = k.ToMesh(name);
            var mr = go.AddComponent<MeshRenderer>();
            var photo = Photos.Weathered(set, Color.white, 0.9f, weathering: 0.6f, moss: 0.15f, twoSided: true, normal: 1.3f, vertexColour: true, grain: 1f);
            mr.sharedMaterial = photo ?? Materials.Lit(0.2f, 0.2f);
            if (photo != null)
            {
                var block = new MaterialPropertyBlock();
                block.SetFloat("_BaseY", at.y);
                mr.SetPropertyBlock(block);
            }
            return go;
        }

        private GameObject ForageShape(ForageKind kind, Vector3 at, int seed)
        {
            var k = new MeshKit();
            var rng = new System.Random(seed);
            // the user's Meshy porcini, chanterelles and blueberry bush when loaded
            string model = kind switch { ForageKind.Porcini => "props/porcini", ForageKind.Blueberry => "props/blueberry_bush", _ => "props/chanterelles" };
            if (Dressing.PlaceMeshy(transform, model, at - Vector3.up * 0.02f, (float)rng.NextDouble() * 360f, Quaternion.identity, 40f) is { } placed)
            {
                placed.name = "Forage" + kind;
                return placed.gameObject;
            }
            switch (kind)
            {
                case ForageKind.Blueberry:
                    k.Blob(new Vector3(0f, 0.18f, 0f), new Vector3(0.45f, 0.22f, 0.45f), seed, 0.5f, Col.Lin(0.2f, 0.32f, 0.12f), Col.Lin(0.08f, 0.14f, 0.05f), true, 1);
                    for (int i = 0; i < 14; i++)
                        k.Blob(new Vector3((float)rng.NextDouble() - 0.5f, 0.22f + (float)rng.NextDouble() * 0.15f, (float)rng.NextDouble() - 0.5f) * 0.8f,
                            Vector3.one * 0.025f, i, 0f, Col.Lin(0.15f, 0.2f, 0.45f), Col.Lin(0.05f, 0.07f, 0.2f), true, 0);
                    break;
                default:
                {
                    bool porcini = kind == ForageKind.Porcini;
                    var cap = porcini ? Col.Lin(0.45f, 0.28f, 0.14f) : Col.Lin(0.92f, 0.62f, 0.12f);
                    var stem = porcini ? Col.Lin(0.85f, 0.8f, 0.68f) : Col.Lin(0.92f, 0.7f, 0.25f);
                    for (int i = 0; i < 3; i++)
                    {
                        var c = new Vector3((float)rng.NextDouble() - 0.5f, 0f, (float)rng.NextDouble() - 0.5f) * 0.4f;
                        float s = 0.6f + (float)rng.NextDouble() * 0.5f;
                        k.Tube(c, c + Vector3.up * 0.09f * s, (porcini ? 0.03f : 0.012f) * s, (porcini ? 0.022f : 0.02f) * s, 8, stem, stem, false);
                        k.Blob(c + Vector3.up * 0.1f * s, new Vector3(0.06f, porcini ? 0.035f : 0.02f, 0.06f) * s, i, 0.1f, cap, cap * 0.6f, true, 1);
                    }
                    break;
                }
            }
            return Shape(transform, "Forage" + kind, k, at, Quaternion.Euler(0f, (float)rng.NextDouble() * 360f, 0f),
                kind == ForageKind.Blueberry ? "forest_leaves_02" : "medieval_wall_01");
        }

        /// <summary>Patches grow back after a game day.</summary>
        public void Regrow(float clock)
        {
            foreach (var p in Patches)
                p.Shape.SetActive(Foraging.Regrown(p.PickedAt, clock));
        }

        public Patch? NearPatch(Vector3 at, float clock) =>
            Patches.Where(p => Foraging.Regrown(p.PickedAt, clock) && Vector3.Distance(p.At, at) < 1.8f)
                .OrderBy(p => Vector3.Distance(p.At, at)).FirstOrDefault();

        public string Pick(Patch p, Profile profile, bool wet)
        {
            var haul = Foraging.Pick(p.Kind, wet, _rng);
            foreach (var (id, n) in haul.Baits)
                profile.Pantry[id] = profile.Pantry.GetValueOrDefault(id) + n;
            p.PickedAt = profile.Clock;
            p.Shape.SetActive(false);
            return haul.Message;
        }

        // ------------------------------------------------------------------ tools
        public GroundKind GroundAt(Lake lake, float x, float z)
        {
            float h = lake.HeightAt(x, z);
            if (h < 0.03f) return GroundKind.Water;
            if (h > lake.Location.RockLine) return GroundKind.Rock;
            if (lake.PathDistance(x, z) < 1.2f) return GroundKind.Path;
            if (h < 0.7f) return GroundKind.Sand;
            if (h < 1.3f) return GroundKind.Mud;
            return lake.IsForest(x, z, h) ? GroundKind.Forest : GroundKind.Meadow;
        }

        public string Dig(Lake lake, Vector3 at, float hour, Weather weather, Profile profile)
        {
            var ground = GroundAt(lake, at.x, at.z);
            if (!Digging.CanDig(ground))
                return ground switch { GroundKind.Water => "Tu jest woda.", GroundKind.Rock => "Skała: łopata nie wejdzie.", _ => "Ubita ścieżka: tu nic nie ma." };
            bool used = _dug.Any(d => Vector3.Distance(d, at) < 1.2f);
            _dug.Add(at);
            var haul = Digging.Dig(ground, hour, weather, used, _rng);
            Add(profile, haul);
            return haul.Message;
        }

        public string Sweep(Lake lake, Vector3 at, float hour, Weather weather, Profile profile)
        {
            var ground = GroundAt(lake, at.x, at.z);
            bool nearWater = lake.InsideMetres(at.x, at.z) > -6f;
            bool nearTrees = lake.IsForest(at.x, at.z, lake.HeightAt(at.x, at.z)) || lake.ForestDensity(at.x, at.z) > -0.2f;
            float swarm = nearWater ? Sweeping.MayflyActivity(hour, weather) : 0f;
            var haul = Sweeping.Sweep(new SweepContext(ground, nearWater, nearTrees, hour, weather, swarm), _rng);
            Add(profile, haul);
            return haul.Message;
        }

        /// <summary>Lowers the lift net into the water ahead, or lifts it.</summary>
        public string LiftNet(Lake lake, Vector3 ahead, float hour, Weather weather, Profile profile)
        {
            if (_liftDownAt < 0f)
            {
                float depth = lake.DepthAt(ahead.x, ahead.z);
                if (depth < LiftNetting.MinDepth)
                    return "Za płytko: podrywkę opuść do wody (z pomostu albo z płycizny).";
                _liftDownAt = Time.time;
                _liftAt = ahead;
                return "Podrywka w wodzie. Podnieś ją za chwilę (ten sam klawisz).";
            }
            float soak = Time.time - _liftDownAt;
            _liftDownAt = -1f;
            var c = new LiftContext(soak, lake.DepthAt(_liftAt.x, _liftAt.z), hour, weather, 0.3f, false);
            var haul = LiftNetting.Lift(c, _rng);
            Add(profile, haul);
            return haul.Message;
        }

        private static void Add(Profile profile, Haul haul)
        {
            foreach (var (id, n) in haul.Baits)
                profile.Baits[id] = profile.BaitCount(id) + n;
        }

        // ------------------------------------------------------------------ notice board
        public static List<VillageRequest> Notices(Lake lake, Profile profile, int place)
        {
            var fish = Tackle.AllSpecies.Select(sp => new RequestFish(sp.SpeciesName, sp.LegalWeight, sp.MaxWeight, sp.PricePerKg,
                    lake.Location.AbundanceOf(sp.SpeciesName) * sp.Rarity))
                .Where(f => f.Commonness > 0.05f).ToList();
            bool smokehouse = lake.Specs.Exists(spec => spec.Kind == BuildingKind.Smokehouse);
            return NoticeBoard.Daily((int)(profile.Clock / 24f), place, fish, smokehouse);
        }
    }
}

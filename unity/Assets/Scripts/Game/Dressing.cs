using System.Collections.Generic;
using FishingSim.Data;
using UnityEngine;

namespace FishingSim.Game
{
    /// <summary>
    /// The everyday things of the village and the fishery, Poly Haven's CC0 scans at their real size (the user: free
    /// models in the game's realistic style): barrels, crates and baskets at the trades, fish knives and boards at the fish
    /// buyer and the market, benches, stools, brooms, ladders and an axe in a stump at the houses, picnic tables on the
    /// square, a life jacket, a bucket and a hat on the pier, mossy rocks, dead trunks, roots, ferns, nettles and shrubs round
    /// the village. Every piece stands on free, dry ground outside the walls (Village.Walk) and off the door paths;
    /// the larger ones are solids for the angler and the people. Missing models are skipped.
    /// </summary>
    public static class Dressing
    {
        public static readonly string[] ModelIds =
        {
            "wooden_barrels_01", "wooden_crate_02", "wooden_bucket_02", "wicker_basket_02", "fish_knife", "wooden_cutting_board",
            "wooden_picnic_table", "painted_wooden_bench", "folding_wooden_stool", "wooden_stool_01", "wooden_stool_02",
            "wooden_ladder", "hatchet", "wooden_axe_02", "wooden_axe_03", "rusted_spade_01", "picke_dirty_01", "wooden_broom",
            "watering_can_metal_01", "vintage_oil_lamp", "Lantern_01", "pot_enamel_01", "jug_01", "wooden_bowl_01",
            "fishermans_hat", "life_jacket", "seadogs_compass", "vintage_binocular",
            "dead_tree_trunk", "rock_moss_set_01", "rock_moss_set_02", "tree_stump_02", "dead_tree_trunk_02", "dry_branches_medium_01", "fern_02",
            "moss_01", "pine_roots", "nettle_plant", "shrub_03", "stone_01",
        };

        /// <summary>
        /// The user's Meshy props (meshy-7.1, shrunk into assets/models/props by tools/assets/meshy_fish.py --file): any
        /// scale in the file, so each has its real longest side here, in metres. Camp.cs places the camp's and the
        /// forest's (fire, tent, mushrooms, notice board) through <see cref="PlaceMeshy"/>.
        /// </summary>
        public static readonly Dictionary<string, float> MeshySize = new()
        {
            // the angler's camp
            ["props/campfire_tripod"] = 1.45f, ["props/cooking_pot"] = 0.32f, ["props/enamel_kettle"] = 0.27f, ["props/frying_pan_fish"] = 0.46f,
            ["props/enamel_mug"] = 0.12f, ["props/thermos"] = 0.33f, ["props/camp_chair"] = 0.9f, ["props/camping_tent"] = 2.3f,
            ["props/angler_backpack"] = 0.62f, ["props/sleeping_bag"] = 0.46f, ["props/hurricane_lantern"] = 0.33f, ["props/tackle_box"] = 0.42f,
            ["props/worm_tin"] = 0.14f, ["props/groundbait_bucket"] = 0.38f, ["props/firewood_stack"] = 1.6f, ["props/rod_rack"] = 1.6f,
            ["props/shovel"] = 1.1f, ["props/insect_net"] = 1.45f, ["props/lift_net"] = 1.2f, ["props/pitchfork"] = 1.5f,
            // the village
            ["props/notice_board"] = 2.2f, ["props/hand_cart"] = 2.2f, ["props/wheelbarrow"] = 1.5f, ["props/milk_churn"] = 0.62f,
            ["props/sawhorse"] = 1.3f, ["props/chopping_block"] = 0.55f, ["props/beehive"] = 0.9f, ["props/mailbox"] = 1.25f,
            ["props/fish_crate_ice"] = 0.65f, ["props/wicker_fish_trap"] = 0.8f, ["props/crayfish_trap"] = 0.55f, ["props/fish_drying_rack"] = 2.2f,
            ["props/net_rack"] = 3f, ["props/roadside_shrine"] = 2.4f, ["props/hand_water_pump"] = 1.3f, ["props/duck_nest_box"] = 1.9f,
            // the pier and the shore
            ["props/lifebuoy"] = 0.75f, ["props/rope_coil"] = 0.6f, ["props/anchor_iron"] = 0.7f, ["props/mooring_post"] = 1.4f,
            ["props/canoe"] = 4.8f, ["props/shore_stones"] = 1.2f, ["props/marker_buoy"] = 0.8f,
            ["props/mallard_duck"] = 0.55f, ["props/mute_swan"] = 1.35f, ["props/grey_heron"] = 0.95f,
            // the forest
            ["props/porcini"] = 0.3f, ["props/chanterelles"] = 0.28f, ["props/blueberry_bush"] = 0.4f,
            ["props/fallen_log"] = 3.2f, ["props/boulder_granite"] = 1.8f, ["props/tree_stump_roots"] = 0.9f, ["props/anthill"] = 0.9f,
            ["props/birch_stump"] = 1f, ["props/stone_cairn"] = 1.1f, ["props/hunting_stand"] = 4.6f,
        };

        /// <summary>The Meshy props' model ids, for the map's loading list.</summary>
        public static IEnumerable<string> MeshyProps => MeshySize.Keys;

        /// <summary>
        /// A Meshy prop at its real size under a new holder at <paramref name="at"/> (its bottom there), turned by
        /// <paramref name="turn"/> inside the holder and by <paramref name="yaw"/> with it; null while it is not loaded.
        /// </summary>
        public static Transform? PlaceMeshy(Transform parent, string id, Vector3 at, float yaw, Quaternion turn, float range)
        {
            if (!MeshySize.TryGetValue(id, out float metres) || !ModelLibrary.Has(id))
                return null;
            var holder = new GameObject(id).transform;
            holder.SetParent(parent, false);
            holder.SetPositionAndRotation(at, Quaternion.Euler(0f, yaw, 0f));
            if (ModelFit.Place(id, holder, metres, turn, ModelFit.Anchor.Bottom, "Model") == null)
            {
                Object.Destroy(holder.gameObject);
                return null;
            }
            Visible(holder, range);
            if (LiesOnGround.Contains(id))
                GroundClear.Add(holder, round: id is "props/canoe" or "props/fallen_log" ? 0.9f : 0.6f);
            return holder;
        }

        /// <summary>
        /// The Meshy props with a closed footprint on the ground: the meadow grass and small plants keep off them
        /// (<see cref="GroundClear"/>; the user saw grass through the canoe). Frames on legs (racks, the chair, the cart),
        /// things on the pier or in the water and the forest pickings are left out: grass between their legs is right.
        /// </summary>
        private static readonly HashSet<string> LiesOnGround = new()
        {
            "props/canoe", "props/shore_stones", "props/camping_tent", "props/sleeping_bag", "props/angler_backpack", "props/tackle_box",
            "props/groundbait_bucket", "props/firewood_stack", "props/enamel_kettle", "props/frying_pan_fish", "props/worm_tin",
            "props/milk_churn", "props/chopping_block", "props/fish_crate_ice", "props/wicker_fish_trap", "props/crayfish_trap",
            "props/fallen_log", "props/boulder_granite", "props/tree_stump_roots", "props/anthill", "props/birch_stump", "props/stone_cairn",
        };

        /// <summary>Poly Haven scans that lie on the ground like <see cref="LiesOnGround"/> (logs, stumps, stones).</summary>
        private static readonly HashSet<string> ScansOnGround = new()
            { "rock_moss_set_01", "rock_moss_set_02", "dead_tree_trunk_02", "tree_stump_02", "stone_01" };

        private static readonly HashSet<string> Plants = new() { "fern_02", "nettle_plant", "shrub_03", "moss_01" };

        private static Lake _lake = null!;
        private static Village _village = null!;
        private static Transform _root = null!;
        private static System.Random _rng = null!;
        private static readonly List<(Vector3 At, float R)> Taken = new();

        public static void Build(Village village, Lake lake, Transform parent)
        {
            _lake = lake;
            _village = village;
            _rng = new System.Random(lake.Location.SeedKey.GetHashCode() ^ 0x5eed);
            Taken.Clear();
            var root = new GameObject("Dressing").transform;
            root.SetParent(parent, false);
            _root = root;
            var plaza = new Vector3(lake.Location.PlazaCenter.X, 0f, lake.Location.PlazaCenter.Y);
            int placed = 0;
            foreach (var spec in lake.Specs)
            {
                var at = new Vector3(spec.Position.X, 0f, spec.Position.Y);
                float yaw = spec.FacingYaw(lake.Location.PlazaCenter) * Mathf.Rad2Deg;
                var rot = Quaternion.Euler(0f, yaw, 0f);
                float reach = spec.DoorPoint(lake.Location.PlazaCenter).DistanceTo(spec.Position);
                // beside the door, along the front: local x either side, a little in front of the wall
                Vector3 Front(float side, float back) => at + rot * new Vector3(side, 0f, reach - back);
                switch (spec.Kind)
                {
                    case BuildingKind.FishBuyer:
                    case BuildingKind.Market:
                        placed += Group(Front(-3.2f, 1.6f), rot, ("wooden_barrels_01", 0f, 0f, 0f, 1.6f), ("wooden_crate_02", 1.9f, 0.4f, 8f, 0.6f));
                        placed += Table(Front(3.4f, 1.4f), yaw + 90f, "wooden_cutting_board", "fish_knife",
                            ModelLibrary.Has("props/fish_crate_ice") ? "props/fish_crate_ice" : "wooden_bucket_02");
                        // a willow fish trap and a crayfish trap by the wall
                        placed += Group(Front(-5f, 1.3f), rot, ("props/wicker_fish_trap", 0f, 0f, 70f, 0f), ("props/crayfish_trap", 0.9f, 0.4f, 15f, 0f));
                        break;
                    case BuildingKind.Tackle:
                    case BuildingKind.General:
                    case BuildingKind.Bait:
                        placed += Group(Front(-3f, 1.5f), rot, ("wooden_crate_02", 0f, 0f, 0f, 0.6f), ("wicker_basket_02", 1.1f, 0.3f, 30f, 0f),
                            ("wooden_bucket_02", 0.6f, -0.7f, 0f, 0f));
                        placed += Group(Front(3f, 1.5f), rot, ("painted_wooden_bench", 0f, 0f, 180f, 0.6f));
                        // the trade's goods outside: a groundbait bucket and a crayfish trap
                        placed += Group(Front(4.8f, 1.3f), rot, ("props/groundbait_bucket", 0f, 0f, 0f, 0f), ("props/crayfish_trap", 0.8f, 0.3f, 25f, 0f));
                        break;
                    case BuildingKind.Office:
                        placed += Table(Front(3.6f, 1.6f), yaw + 90f, "seadogs_compass", "vintage_binocular", "Lantern_01");
                        placed += Group(Front(-3.4f, 1.5f), rot, ("painted_wooden_bench", 0f, 0f, 180f, 0.6f));
                        break;
                    case BuildingKind.Smokehouse:
                        placed += Group(Front(-2.2f, 1.2f), rot, ("wooden_barrels_01", 0f, 0f, 90f, 1.6f));
                        // fish drying on a rack, split wood for the smoke
                        placed += Group(Front(3.4f, 0.8f), rot, ("props/fish_drying_rack", 0f, 0f, 0f, 0.6f));
                        placed += Group(Front(-4.6f, 1.2f), rot, ("props/firewood_stack", 0f, 0f, 90f, 0.8f), ("props/chopping_block", 1.4f, -0.5f, 0f, 0.3f));
                        break;
                    case BuildingKind.House:
                    case BuildingKind.Cabin:
                    case BuildingKind.RedHouse:
                    case BuildingKind.StoneHouse:
                        placed += Group(Front(-2.6f, 1.4f), rot, ("painted_wooden_bench", 0f, 0f, 180f, 0.6f), ("wooden_broom", 1.0f, 0.2f, 0f, 0f));
                        if (_rng.Next(2) == 0)
                            placed += Group(Front(-1.6f, -0.4f), rot, ("props/mailbox", 0f, 0f, 180f, 0.2f));
                        switch (_rng.Next(6))
                        {
                            case 3:
                                placed += Group(Front(3f, 1.2f), rot, ("props/wheelbarrow", 0f, 0f, 35f, 0.5f), ("props/milk_churn", 1.3f, 0.4f, 0f, 0.25f));
                                break;
                            case 4:
                                placed += Group(Front(3.2f, 1.2f), rot, ("props/sawhorse", 0f, 0f, 10f, 0.5f), ("props/chopping_block", 1.5f, 0.3f, 0f, 0.3f));
                                break;
                            case 5:
                                placed += Group(Front(3.4f, 1.4f), rot, ("props/beehive", 0f, 0f, 180f, 0.4f), ("props/beehive", 1.2f, 0.1f, 175f, 0.4f));
                                break;
                            case 0:
                                placed += Group(Front(3f, 1.2f), rot, ("tree_stump_02", 0f, 0f, 0f, 0.7f, false), ("wooden_axe_02", 0f, 0f, 0f, 0f, true),
                                    ("hatchet", 1.1f, 0.3f, 50f, 0f, false));
                                break;
                            case 1:
                                placed += Group(Front(3f, 1.2f), rot, ("watering_can_metal_01", 0f, 0f, 20f, 0f), ("rusted_spade_01", 0.7f, -0.2f, 80f, 0f),
                                    ("wooden_bucket_02", 1.3f, 0.3f, 0f, 0f));
                                break;
                            default:
                                placed += Group(Front(3f, 1.2f), rot, ("folding_wooden_stool", 0f, 0f, 15f, 0f), ("pot_enamel_01", 0.6f, 0.4f, 0f, 0f),
                                    ("wooden_stool_02", 1.1f, -0.2f, 40f, 0f));
                                break;
                        }
                        break;
                    case BuildingKind.Barn:
                        placed += Group(Front(-4f, 1.5f), rot, ("wooden_ladder", 0f, 0f, 90f, 0.6f), ("picke_dirty_01", 1.4f, 0.4f, 70f, 0f));
                        placed += Group(Front(4.2f, 1.6f), rot, ("props/hand_cart", 0f, 0f, 80f, 0.9f), ("props/milk_churn", 1.8f, 0.4f, 0f, 0.25f));
                        break;
                    case BuildingKind.Well:
                        placed += Group(at + (plaza - at).normalized * 1.9f + rot * Vector3.right * 1.2f, rot, ("wooden_bucket_02", 0f, 0f, 0f, 0f));
                        break;
                }
            }
            // picnic tables round the square, with a jug, a bowl and a lamp on one
            for (int i = 0; i < 2; i++)
            {
                float a = (float)_rng.NextDouble() * Mathf.PI * 2f;
                for (int tries = 0; tries < 8; tries++, a += 0.8f)
                {
                    var p = plaza + new Vector3(Mathf.Cos(a), 0f, Mathf.Sin(a)) * 9.5f;
                    int n = Table(p, a * Mathf.Rad2Deg, i == 0 ? "jug_01" : "wooden_bowl_01", i == 0 ? "vintage_oil_lamp" : "fishermans_hat", null, "wooden_picnic_table");
                    if (n > 0)
                    {
                        placed += n;
                        break;
                    }
                }
            }
            if (Lake.PierBuilt)
                placed += Pier();
            placed += Nature(plaza);
            placed += Shore();
            // a wayside shrine at the village's edge, a hand pump by the square
            for (int tries = 0; tries < 24; tries++)
            {
                float a = (float)_rng.NextDouble() * Mathf.PI * 2f;
                var p = plaza + new Vector3(Mathf.Cos(a), 0f, Mathf.Sin(a)) * (16f + tries * 0.5f);
                if (_lake.PathDistance(p.x, p.z) < 2.5f && _lake.PathDistance(p.x, p.z) > 1.4f && Free(p, 0.8f)
                    && Put("props/roadside_shrine", p, a * Mathf.Rad2Deg + 180f, 0.4f) != null)
                {
                    placed++;
                    break;
                }
            }
            for (int tries = 0; tries < 16; tries++)
            {
                float a = (float)_rng.NextDouble() * Mathf.PI * 2f;
                var p = plaza + new Vector3(Mathf.Cos(a), 0f, Mathf.Sin(a)) * 6.5f;
                if (Free(p, 0.5f) && Put("props/hand_water_pump", p, a * Mathf.Rad2Deg + 180f, 0.3f) != null)
                {
                    placed++;
                    break;
                }
            }
            Debug.Log($"Dressing: {placed} pieces");
        }

        // ------------------------------------------------------------------ placing
        private static bool Free(Vector3 p, float r)
        {
            if (!_lake.IsWalkable(p.x, p.z, 0f) || _lake.HeightAt(p.x, p.z) < 0.35f || Lake.OnPier(p.x, p.z))
                return false;
            if (_lake.CobbleAt(p.x, p.z, _lake.HeightAt(p.x, p.z)) > 0.5f && r > 0.3f)
                return false;   // keep the door paths and streets clear for walking
            for (int k = 0; k < 5; k++)
            {
                var q = p + (k == 0 ? Vector3.zero : new Vector3(k == 1 ? r : k == 2 ? -r : 0f, 0f, k == 3 ? r : k == 4 ? -r : 0f));
                if (_village.Walk.IsBlocked(q.x, q.z))
                    return false;
            }
            foreach (var (at, tr) in Taken)
                if (Flat(at, p) < (r + tr) * (r + tr))
                    return false;
            // posts (lamps, signposts) have a small solid round their middle, but the model reaches a metre out (an arm)
            foreach (var (at, sr) in _village.Solids)
            {
                float clear = r + Mathf.Max(sr, 1.1f);
                if (Flat(at, p) < clear * clear)
                    return false;
            }
            return true;
        }

        /// <summary>Squared distance on the ground (the village stands tens of metres above the water's level).</summary>
        private static float Flat(Vector3 a, Vector3 b) => (a.x - b.x) * (a.x - b.x) + (a.z - b.z) * (a.z - b.z);

        /// <summary>One model at its real size, its bottom on the ground (or on <paramref name="onTop"/>).</summary>
        private static Transform? Put(string id, Vector3 at, float yaw, float solid, Transform? onTop = null)
        {
            if (!ModelLibrary.Has(id))
                return null;
            if (MeshySize.ContainsKey(id))
                return PutMeshy(id, at, yaw, solid, onTop, Quaternion.identity);
            var b = ModelLibrary.BoundsOf(id);
            var holder = new GameObject(id).transform;
            holder.SetParent(_root, false);
            float ground = _lake.HeightAt(at.x, at.z);
            if (onTop != null)
            {
                var tb = new Bounds(onTop.position, Vector3.zero);
                foreach (var rr in onTop.GetComponentsInChildren<Renderer>())
                    tb.Encapsulate(rr.bounds);
                ground = tb.max.y;
            }
            holder.SetPositionAndRotation(new Vector3(at.x, ground, at.z), Quaternion.Euler(0f, yaw, 0f));
            var model = ModelLibrary.Spawn(id, holder);
            if (model == null)
                return null;
            model.transform.localPosition = new Vector3(-b.center.x, -b.min.y - (onTop != null ? 0f : 0.01f), -b.center.z);
            if (Plants.Contains(id))
            {
                // the scans' leaves are lit flat and bright next to the game's own foliage: darker and calmer, like it
                var block = new MaterialPropertyBlock();
                foreach (var rend in model.GetComponentsInChildren<Renderer>())
                {
                    rend.GetPropertyBlock(block);
                    block.SetColor("baseColorFactor", new Color(0.64f, 0.66f, 0.52f, 1f));
                    rend.SetPropertyBlock(block);
                    rend.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
                }
            }
            float r = Mathf.Max(b.size.x, b.size.z) * 0.5f;
            Taken.Add((holder.position, Mathf.Max(r, 0.15f)));
            if (onTop == null && ScansOnGround.Contains(id))
                GroundClear.Add(holder);
            if (solid > 0f)
                _village.Solids.Add((holder.position, solid));
            if (r > 0.6f || b.size.y > 1f)
                Visible(holder, 120f);
            else
                Visible(holder, 45f);
            return holder;
        }

        /// <summary><see cref="Put"/> for a Meshy prop (scaled to its real size by <see cref="ModelFit"/>).</summary>
        private static Transform? PutMeshy(string id, Vector3 at, float yaw, float solid, Transform? onTop, Quaternion turn)
        {
            float ground = _lake.HeightAt(at.x, at.z) - 0.01f;
            if (onTop != null)
            {
                var tb = new Bounds(onTop.position, Vector3.zero);
                foreach (var rr in onTop.GetComponentsInChildren<Renderer>())
                    tb.Encapsulate(rr.bounds);
                ground = tb.max.y;
            }
            var holder = PlaceMeshy(_root, id, new Vector3(at.x, ground, at.z), yaw, turn, MeshySize[id] > 1.2f ? 120f : 45f);
            if (holder == null)
                return null;
            var b = new Bounds(holder.position, Vector3.zero);
            foreach (var rr in holder.GetComponentsInChildren<Renderer>())
                b.Encapsulate(rr.bounds);
            Taken.Add((holder.position, Mathf.Max(Mathf.Max(b.size.x, b.size.z) * 0.5f, 0.15f)));
            if (solid > 0f)
                _village.Solids.Add((holder.position, solid));
            return holder;
        }

        /// <summary>Small things are drawn only near (the props' LOD rule: a crate across the lake is a few pixels).</summary>
        private static void Visible(Transform t, float range)
        {
            var lod = t.gameObject.AddComponent<LODGroup>();
            var renderers = t.GetComponentsInChildren<Renderer>();
            lod.SetLODs(new[] { new LOD(0.01f, renderers) });
            lod.RecalculateBounds();
            // the share of the screen's height the thing takes at that distance (70 degrees of view)
            float size = Mathf.Max(lod.size, 0.2f);
            lod.SetLODs(new[] { new LOD(Mathf.Clamp(size / (range * 1.4f), 0.001f, 0.5f), renderers) });
        }

        /// <summary>
        /// A small group in the building's frame: (id, metres right, metres back, extra yaw, solid radius, on the previous
        /// piece). Placed only where the anchor and every piece are free.
        /// </summary>
        private static int Group(Vector3 anchor, Quaternion rot, params (string Id, float Right, float Back, float Yaw, float Solid, bool OnPrev)[] parts)
        {
            if (!Free(anchor, 0.6f))
                return 0;
            int n = 0;
            Transform? prev = null;
            foreach (var (id, right, back, yaw, solid, onPrev) in parts)
            {
                var p = anchor + rot * new Vector3(right, 0f, -back);
                if (!onPrev && !Free(p, 0.3f))
                    continue;
                var t = Put(id, p, rot.eulerAngles.y + yaw + (float)(_rng.NextDouble() - 0.5) * 12f, solid, onPrev ? prev : null);
                if (onPrev && t != null)
                    t.localRotation *= Quaternion.Euler(0f, 0f, 75f);   // an axe driven into the block
                if (t != null)
                {
                    prev = t;
                    n++;
                }
            }
            return n;
        }

        private static int Group(Vector3 anchor, Quaternion rot, params (string Id, float Right, float Back, float Yaw, float Solid)[] parts)
        {
            var full = new (string, float, float, float, float, bool)[parts.Length];
            for (int i = 0; i < parts.Length; i++)
                full[i] = (parts[i].Id, parts[i].Right, parts[i].Back, parts[i].Yaw, parts[i].Solid, false);
            return Group(anchor, rot, full);
        }

        /// <summary>A picnic table with up to three things on it.</summary>
        private static int Table(Vector3 at, float yaw, string? a, string? b, string? c, string table = "wooden_picnic_table")
        {
            if (!Free(at, 1.4f))
                return 0;
            var t = Put(table, at, yaw, 1.1f);
            if (t == null)
                return 0;
            int n = 1;
            var rot = Quaternion.Euler(0f, yaw, 0f);
            float[] along = { -0.5f, 0.1f, 0.6f };
            string?[] ids = { a, b, c };
            for (int i = 0; i < 3; i++)
            {
                if (ids[i] is not { } id)
                    continue;
                if (Put(id, at + rot * new Vector3(along[i], 0f, 0.05f * (i - 1)), yaw + (float)_rng.NextDouble() * 60f - 30f, 0f, t) != null)
                    n++;
            }
            return n;
        }

        // ------------------------------------------------------------------ the pier
        private static int Pier()
        {
            int n = 0;
            float deck = WorldView.PierDeck;
            void OnDeck(string id, float x, float z, float yaw)
            {
                if (!ModelLibrary.Has(id))
                    return;
                var b = ModelLibrary.BoundsOf(id);
                var holder = new GameObject(id).transform;
                holder.SetParent(_root, false);
                holder.SetPositionAndRotation(new Vector3(x, deck, z), Quaternion.Euler(0f, yaw, 0f));
                var m = ModelLibrary.Spawn(id, holder);
                if (m == null)
                    return;
                m.transform.localPosition = new Vector3(-b.center.x, -b.min.y, -b.center.z);
                Visible(holder, 60f);
                n++;
            }
            // by the railing near the shore end, out of the walking line
            OnDeck("life_jacket", 1.25f, 4.6f, 80f);
            OnDeck("wooden_bucket_02", -1.3f, 3.9f, 0f);
            OnDeck("wooden_crate_02", -1.25f, 5.1f, 92f);
            OnDeck("fishermans_hat", -1.2f, 5.12f + 0.0f, 30f);
            if (ModelLibrary.Has("fishermans_hat") && _root.Find("fishermans_hat") is { } hat && _root.Find("wooden_crate_02") is { } crate)
            {
                // the hat lies on the crate
                var cb = new Bounds(crate.position, Vector3.zero);
                foreach (var r in crate.GetComponentsInChildren<Renderer>())
                    cb.Encapsulate(r.bounds);
                hat.position = new Vector3(cb.center.x, cb.max.y, cb.center.z);
            }
            // the Meshy deck gear: a lifebuoy and a coil of mooring rope lying by the railing, an old anchor
            void Lying(string id, float x, float z, float yaw, Quaternion turn)
            {
                if (PlaceMeshy(_root, id, new Vector3(x, deck, z), yaw, turn, 60f) != null)
                    n++;
            }
            Lying("props/lifebuoy", 1.15f, 2.7f, 20f, Quaternion.Euler(90f, 0f, 0f));
            Lying("props/rope_coil", -1.15f, 2.3f, 0f, Quaternion.identity);
            Lying("props/anchor_iron", -1.2f, 0.9f, 15f, Quaternion.Euler(0f, 0f, 90f));
            // mooring piles in the water beside the pier, from the bed to above the deck (clear of the moored rowboat)
            foreach (var (x, z) in new[] { (2.2f, 1.6f), (-2.2f, -2.4f) })
            {
                float bed = _lake.HeightAt(x, z);
                if (bed > -0.1f || !ModelLibrary.Has("props/mooring_post"))
                    continue;
                var pile = new GameObject("props/mooring_post").transform;
                pile.SetParent(_root, false);
                pile.position = new Vector3(x, bed - 0.2f, z);
                if (ModelFit.Place("props/mooring_post", pile, deck + 0.75f - bed, Quaternion.identity, ModelFit.Anchor.Bottom, "Model") != null)
                {
                    Visible(pile, 120f);
                    n++;
                }
            }
            return n;
        }

        // ------------------------------------------------------------------ the shore and the water
        /// <summary>
        /// A canoe drawn up on the beach, heaps of shore stones, a net drying on its rack, a grey heron wading in the
        /// shallows, mallards and a swan riding the waves off the reeds and orange marker buoys in deep water.
        /// </summary>
        private static int Shore()
        {
            int n = 0;
            (string Id, int Count, float MinH, float MaxH, float Solid)[] land =
            {
                ("props/canoe", 1, 0.35f, 1.1f, 1.2f), ("props/net_rack", 1, 0.45f, 1.6f, 1.2f), ("props/shore_stones", 5, 0.35f, 1f, 0.5f),
            };
            foreach (var (id, count, minH, maxH, solid) in land)
            {
                if (!ModelLibrary.Has(id))
                    continue;
                int done = 0;
                for (int tries = 0; tries < 600 && done < count; tries++)
                {
                    // near the pier for the canoe and the rack (where the angler starts), anywhere along the shore for stones
                    float spread = id == "props/shore_stones" ? 140f : 40f;
                    var p = new Vector3((float)(_rng.NextDouble() * 2 - 1) * spread, 0f, (float)(_rng.NextDouble() * 2 - 1) * spread + 8f);
                    float h = _lake.HeightAt(p.x, p.z);
                    if (h < minH || h > maxH || Mathf.Abs(p.x) < 5f && p.z > -6f && p.z < 12f || _lake.PlayDistance(p.x, p.z) > -6f || !Free(p, solid + 0.3f))
                        continue;
                    // lengthwise along the water's edge: across the slope
                    float gx = _lake.HeightAt(p.x + 1f, p.z) - _lake.HeightAt(p.x - 1f, p.z), gz = _lake.HeightAt(p.x, p.z + 1f) - _lake.HeightAt(p.x, p.z - 1f);
                    float yaw = Mathf.Atan2(gx, gz) * Mathf.Rad2Deg + 90f + (float)(_rng.NextDouble() - 0.5) * 30f;
                    if (Put(id, p, yaw, solid) != null)
                    {
                        done++;
                        n++;
                    }
                }
            }
            (string Id, int Count, float MinDepth, float MaxDepth, bool Floats)[] water =
            {
                ("props/grey_heron", 2, 0.06f, 0.22f, false), ("props/mallard_duck", 5, 0.4f, 2f, true), ("props/mute_swan", 2, 0.8f, 3f, true),
                ("props/marker_buoy", 3, 3f, 8f, true),
            };
            var spots = new List<Vector3>();
            foreach (var (id, count, minD, maxD, floats) in water)
            {
                if (!ModelLibrary.Has(id))
                    continue;
                int done = 0;
                for (int tries = 0; tries < 1500 && done < count; tries++)
                {
                    float x = Mathf.Lerp(_lake.XMin, _lake.XMax, (float)_rng.NextDouble()), z = Mathf.Lerp(_lake.ZMin, _lake.ZMax, (float)_rng.NextDouble());
                    float depth = _lake.DepthAt(x, z);
                    if (depth < minD || depth > maxD || _lake.PlayDistance(x, z) > -10f || Mathf.Abs(x) < 8f && z > -14f && z < 10f)
                        continue;
                    var p = new Vector3(x, 0f, z);
                    bool crowded = false;
                    foreach (var s in spots)
                        if (Flat(s, p) < 64f)
                            crowded = true;
                    if (crowded)
                        continue;
                    float yaw = (float)_rng.NextDouble() * 360f;
                    var holder = PlaceMeshy(_root, id, floats ? p : new Vector3(x, -depth, z), yaw, Quaternion.identity, id == "props/marker_buoy" ? 160f : 70f);
                    if (holder == null)
                        continue;
                    if (floats)
                    {
                        var f = holder.gameObject.AddComponent<Floater>();
                        f.Draft = id switch { "props/marker_buoy" => 0.3f, "props/mute_swan" => 0.12f, _ => 0.06f };
                        f.Turn = id == "props/marker_buoy" ? 0f : ((float)_rng.NextDouble() - 0.5f) * 6f;
                        f.Phase = (float)_rng.NextDouble() * 10f;
                    }
                    spots.Add(p);
                    done++;
                    n++;
                }
            }
            return n;
        }

        // ------------------------------------------------------------------ nature round the village
        private static int Nature(Vector3 plaza)
        {
            (string Id, int Count, float Solid, float Min, float Max)[] kinds =
            {
                ("rock_moss_set_01", 3, 2.2f, 40f, 110f), ("rock_moss_set_02", 3, 2f, 40f, 110f),
                ("dead_tree_trunk_02", 5, 0.5f, 30f, 110f), ("tree_stump_02", 6, 0.5f, 25f, 100f),
                ("pine_roots", 4, 0f, 30f, 100f), ("dry_branches_medium_01", 8, 0f, 25f, 100f),
                ("fern_02", 24, 0f, 22f, 100f), ("moss_01", 12, 0f, 22f, 90f), ("nettle_plant", 14, 0f, 18f, 70f),
                ("shrub_03", 14, 0f, 20f, 90f), ("stone_01", 10, 0f, 15f, 80f),
                // the user's Meshy nature props
                ("props/fallen_log", 4, 0.7f, 30f, 110f), ("props/boulder_granite", 3, 1f, 35f, 110f), ("props/tree_stump_roots", 4, 0.4f, 25f, 100f),
                ("props/anthill", 3, 0.5f, 35f, 110f), ("props/birch_stump", 3, 0.35f, 25f, 100f), ("props/stone_cairn", 1, 0.4f, 30f, 90f),
                ("props/hunting_stand", 1, 1.5f, 50f, 110f), ("props/duck_nest_box", 1, 0.2f, 20f, 100f),
            };
            int n = 0;
            foreach (var (id, count, solid, min, max) in kinds)
            {
                if (!ModelLibrary.Has(id))
                    continue;
                int done = 0;
                for (int tries = 0; tries < count * 30 && done < count; tries++)
                {
                    float a = (float)_rng.NextDouble() * Mathf.PI * 2f, d = min + (float)_rng.NextDouble() * (max - min);
                    var p = plaza + new Vector3(Mathf.Cos(a), 0f, Mathf.Sin(a)) * d;
                    float h = _lake.HeightAt(p.x, p.z);
                    // the forest's edge and the meadows, off the paths and pads, clear of other things
                    if (!_lake.InReach(p.x, p.z) || _lake.PathDistance(p.x, p.z) < 2.5f || _lake.PadDistance(p.x, p.z) < 2f
                        || _lake.NearItem(p.x, p.z, 2f) || !Free(p, Mathf.Max(solid, 0.4f)))
                        continue;
                    if (id is "fern_02" or "moss_01" or "pine_roots" or "dead_tree_trunk_02" or "props/fallen_log" or "props/anthill" or "props/tree_stump_roots"
                        && _lake.ForestDensity(p.x, p.z) < 0.25f && h > 0f)
                        continue;   // forest floor things under the trees
                    if (id == "props/duck_nest_box" && _lake.InsideMetres(p.x, p.z) < -12f)
                        continue;   // a nest box on its pole stands near the water
                    if (Put(id, p, (float)_rng.NextDouble() * 360f, solid) is { } t)
                    {
                        float s = id == "props/hunting_stand" ? 1f : 0.85f + (float)_rng.NextDouble() * 0.3f;
                        t.localScale = Vector3.one * s;
                        done++;
                        n++;
                    }
                }
            }
            return n;
        }
    }

    /// <summary>
    /// A thing riding the waves (Waves.HeightAt, the same sea the water shader draws): a duck, a swan or a buoy, its
    /// bottom <see cref="Draft"/> under the surface, slowly turning (degrees a second) and rocking with the swell.
    /// </summary>
    public sealed class Floater : MonoBehaviour
    {
        public float Draft, Turn, Phase;
        private Vector3 _at;
        private float _yaw;

        private void Start()
        {
            _at = transform.position;
            _yaw = transform.eulerAngles.y;
        }

        private void Update()
        {
            float t = Time.time + Phase;
            float h = Waves.HeightAt(_at.x, _at.z);
            float sx = Waves.HeightAt(_at.x + 0.4f, _at.z) - h, sz = Waves.HeightAt(_at.x, _at.z + 0.4f) - h;
            _yaw += Turn * Time.deltaTime * Mathf.Sin(t * 0.13f);
            transform.SetPositionAndRotation(new Vector3(_at.x, h - Draft, _at.z),
                Quaternion.Euler(Mathf.Atan(sz / 0.4f) * Mathf.Rad2Deg, _yaw, -Mathf.Atan(sx / 0.4f) * Mathf.Rad2Deg));
        }
    }
}

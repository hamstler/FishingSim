using System.Collections.Generic;
using System.Linq;
using FishingSim.Data;
using UnityEngine;
using Mathf = UnityEngine.Mathf;

namespace FishingSim.Game
{
    /// <summary>
    /// The map's village from LocationData.Buildings: the user's Meshy buildings (World/Props/BuildingFactory's table:
    /// model, size, extra yaw), tents, stalls, woodpiles, carts and drying racks built from shapes, warm lamps at the
    /// doors by night, and the doors of the trades the angler can visit (E).
    /// </summary>
    public sealed class Village : MonoBehaviour
    {
        private readonly struct Look
        {
            public readonly string Id;
            public readonly float Size, Yaw;
            public readonly bool ByHeight;
            public readonly string? Sign;

            public Look(string id, float size, bool byHeight, float yaw, string? sign = null)
            {
                Id = id;
                Size = size;
                ByHeight = byHeight;
                Yaw = yaw;
                Sign = sign;
            }
        }

        private static readonly Dictionary<BuildingKind, Look> Meshy = new()
        {
            [BuildingKind.Tackle] = new("buildings/kram_wedkarski", 10f, false, 0f, "KRAM WĘDKARSKI"),
            [BuildingKind.General] = new("buildings/kram_wedkarski", 10f, false, 0f, "KRAM I PRZYNĘTY"),
            [BuildingKind.Bait] = new("buildings/kram_z_przynetami", 7f, false, 0f, "PRZYNĘTY"),
            [BuildingKind.FishBuyer] = new("buildings/skup_ryb", 8f, false, 0f, "SKUP RYB"),
            [BuildingKind.Market] = new("buildings/targ_rybny", 9f, false, 0f, "TARG RYBNY"),
            [BuildingKind.Office] = new("buildings/gildia_wedkarzy", 12f, false, 0f, "GILDIA WĘDKARZY"),
            [BuildingKind.BusStop] = new("buildings/postoj_wozow", 5f, false, 0f),
            [BuildingKind.Smokehouse] = new("buildings/wedzarnia", 4.2f, false, 0f),
            [BuildingKind.House] = new("buildings/dom_mur_pruski", 12f, false, 0f),
            [BuildingKind.Cabin] = new("buildings/chata_z_bali", 9f, false, 0f),
            [BuildingKind.RedHouse] = new("buildings/czerwony_dom_skandynawski", 11f, false, 0f),
            [BuildingKind.StoneHouse] = new("buildings/kamienny_dom_lupek", 10f, false, 0f),
            [BuildingKind.Barn] = new("buildings/stodola", 16f, false, -90f),
            [BuildingKind.Windmill] = new("buildings/wiatrak_kozlak", 14f, true, -90f),
            [BuildingKind.Boathouse] = new("buildings/szopa_na_lodzie", 10f, false, 0f),
            [BuildingKind.Well] = new("buildings/studnia_z_daszkiem", 3.2f, true, 0f),
        };

        /// <summary>A place the angler can use: its kind, its door (where E works) and its sign.</summary>
        public readonly struct Door
        {
            public readonly BuildingKind Kind;
            public readonly Vector3 At;
            public readonly string Name;

            public Door(BuildingKind kind, Vector3 at, string name)
            {
                Kind = kind;
                At = at;
                Name = name;
            }
        }

        public List<Door> Doors { get; } = new();
        public List<Light> Lamps { get; } = new();
        public List<(Vector3 At, float Radius)> Solids { get; } = new();

        /// <summary>The Meshy buildings' walls and floors (stairs, porches) for the angler and the people.</summary>
        public Walkmap Walk { get; } = new();

        /// <summary>
        /// Puts the doors in front of the Meshy models (BuildingSpec.ModelReach: the model's half depth + 1.3 m), so the
        /// door paths, the keepers and the E prompts end outside the walls (the fixed 5.2 m lay inside the deeper models).
        /// Call once the models are loaded, before the map is built.
        /// </summary>
        public static void RegisterReach()
        {
            foreach (var (kind, look) in Meshy)
            {
                if (!ModelLibrary.Has(look.Id))
                {
                    BuildingSpec.ModelReach.Remove(kind);
                    continue;
                }
                var (_, d, k) = Fit(look);
                BuildingSpec.ModelReach[kind] = d * k * 0.5f + 1.3f;
            }
        }

        private static (float W, float D, float K) Fit(Look look)
        {
            var b = ModelLibrary.BoundsOf(look.Id);
            bool across = Mathf.Abs(Mathf.Sin(look.Yaw * Mathf.Deg2Rad)) > 0.7f;
            float w = across ? b.size.z : b.size.x, d = across ? b.size.x : b.size.z;
            float k = look.ByHeight ? look.Size / Mathf.Max(b.size.y, 1e-3f) : look.Size / Mathf.Max(Mathf.Max(w, d), 1e-3f);
            return (w, d, k);
        }

        private Material _lit = null!;

        /// <summary>The Meshy buildings this map's village needs (loaded before it is built).</summary>
        public static IEnumerable<string> ModelIds(Lake lake) =>
            lake.Specs.Where(s => Meshy.ContainsKey(s.Kind)).Select(s => Meshy[s.Kind].Id).Distinct();

        public void Build(Lake lake)
        {
            foreach (Transform c in transform)
                Destroy(c.gameObject);
            Doors.Clear();
            Lamps.Clear();
            Solids.Clear();
            Walk.Clear();
            RegisterReach();
            _lit = Materials.Lit(0.15f, 0.3f);
            var plaza = lake.Location.PlazaCenter;
            foreach (var spec in lake.Specs)
            {
                var p = spec.Position;
                var at = new Vector3(p.X, lake.HeightAt(p.X, p.Y), p.Y);
                float yaw = spec.FacingYaw(plaza) * Mathf.Rad2Deg;
                var holder = new GameObject(spec.Kind.ToString()).transform;
                holder.SetParent(transform, false);
                holder.SetPositionAndRotation(at, Quaternion.Euler(0f, yaw, 0f));
                if (Meshy.TryGetValue(spec.Kind, out var look) && ModelLibrary.Has(look.Id))
                    Model(holder, look, spec);
                else
                    Shape(holder, spec);
                if (spec.IsFunctional || spec.Kind == BuildingKind.Smokehouse)
                {
                    var d = spec.DoorPoint(plaza);
                    var door = new Vector3(d.X, lake.HeightAt(d.X, d.Y), d.Y);
                    Doors.Add(new Door(spec.Kind, door, look.Sign ?? Name(spec.Kind)));
                    Lamp(holder, door);
                }
            }
            try
            {
                Dressing.Build(this, lake, transform);
            }
            catch (System.Exception e)
            {
                Debug.LogException(e);   // the village stands without its odds and ends
            }
        }

        private static string Name(BuildingKind k) => k switch
        {
            BuildingKind.Tackle => "Kram wędkarski",
            BuildingKind.General => "Kram",
            BuildingKind.Bait => "Przynęty",
            BuildingKind.FishBuyer => "Skup ryb",
            BuildingKind.Market => "Targ rybny",
            BuildingKind.Office => "Gildia wędkarzy",
            BuildingKind.BusStop => "Postój wozów",
            BuildingKind.Smokehouse => "Wędzarnia",
            _ => k.ToString(),
        };

        private void Model(Transform holder, Look look, BuildingSpec spec)
        {
            var (w, d, k) = Fit(look);
            if (Place(holder, look, k) == null)
                return;
            // walls and floors measured from the model itself; the old circle only when its meshes cannot be read
            if (Walkmap.For(look.Id, k, probe => Place(probe, look, k)) is { } grid)
                Walk.Add(holder, grid);
            else
                Solids.Add((holder.position, Mathf.Min(w, d) * k * 0.43f));
        }

        private static GameObject? Place(Transform holder, Look look, float k)
        {
            var b = ModelLibrary.BoundsOf(look.Id);
            var model = ModelLibrary.Spawn(look.Id, holder);
            if (model == null)
                return null;
            // glTF is mirrored on its way into Unity (x flipped), so the Godot table's extra yaw turns the other way
            model.transform.localRotation = Quaternion.Euler(0f, -look.Yaw, 0f);
            model.transform.localScale = Vector3.one * k;
            var centre = Quaternion.Euler(0f, -look.Yaw, 0f) * new Vector3(b.center.x, b.min.y, b.center.z) * k;
            model.transform.localPosition = new Vector3(-centre.x, -centre.y - 0.05f, -centre.z);
            return model;
        }

        /// <summary>
        /// A sheet of canvas from corner a over b and c to d (Quad's order), <paramref name="nu"/> x <paramref name="nv"/>
        /// quads, sagging <paramref name="sag"/> metres inwards in the middle, with soft creases and darker, dirtier hems.
        /// </summary>
        private static void Cloth(MeshKit k, Vector3 a, Vector3 b, Vector3 c, Vector3 d, int nu, int nv, float sag, Color col, int seed, float panel,
                                  Color? stripe = null)
        {
            var rng = new System.Random(seed);
            var n0 = Vector3.Cross(b - a, d - a).normalized;
            float ph1 = (float)rng.NextDouble() * 6.28f, ph2 = (float)rng.NextDouble() * 6.28f;
            Vector3 At(float u, float v)
            {
                var p = Vector3.Lerp(Vector3.Lerp(a, b, u), Vector3.Lerp(d, c, u), v);
                float hang = Mathf.Sin(Mathf.PI * u) * Mathf.Sin(Mathf.PI * Mathf.Clamp01(v * 0.85f + 0.15f));
                float crease = 0.1f * Mathf.Sin(u * 9f + v * 3f + ph1) * Mathf.Sin(v * 7f - u * 2f + ph2) * Mathf.Sin(Mathf.PI * v);
                return p - n0 * sag * (hang + crease);
            }
            int start = k.Count;
            for (int j = 0; j <= nv; j++)
                for (int i = 0; i <= nu; i++)
                {
                    float u = i / (float)nu, v = j / (float)nv;
                    const float e = 0.01f;
                    var du = At(Mathf.Min(u + e, 1f), v) - At(Mathf.Max(u - e, 0f), v);
                    var dv = At(u, Mathf.Min(v + e, 1f)) - At(u, Mathf.Max(v - e, 0f));
                    var n = Vector3.Cross(du, dv).normalized;
                    // hems darker and dirtier, the cloth's colour wandering a little
                    float edge = Mathf.Min(Mathf.Min(u, 1f - u), Mathf.Min(v, 1f - v));
                    // sewn from panels a little different in shade (patched, faded unevenly), darker along the seams
                    float along = u * (b - a).magnitude / panel;
                    int strip = Mathf.FloorToInt(along);
                    float seam = Mathf.Abs(along - Mathf.Round(along));
                    float panelShade = 0.88f + 0.2f * Mathf.Abs(Mathf.Sin(strip * 12.9898f + seed * 0.001f));
                    var tone = stripe != null && (strip & 1) == 1 ? stripe.Value : col;
                    float shade = panelShade * Mathf.Lerp(0.66f, 1f, Mathf.Clamp01(seam * 8f)) * (0.95f + 0.06f * (float)rng.NextDouble())
                                  * Mathf.Lerp(0.78f, 1f, Mathf.Clamp01(edge * 8f)) * Mathf.Lerp(0.8f, 1f, v);
                    k.Add(At(u, v), n, new Color(tone.r * shade, tone.g * shade, tone.b * shade, tone.a));
                }
            for (int j = 0; j < nv; j++)
                for (int i = 0; i < nu; i++)
                {
                    int p00 = start + j * (nu + 1) + i, p10 = p00 + 1, p01 = p00 + nu + 1, p11 = p01 + 1;
                    k.Tri(p00, p10, p11);
                    k.Tri(p00, p11, p01);
                }
        }

        /// <summary>A scanned model at its real size under the holder, its bottom at <paramref name="at"/> (holder space).</summary>
        private static void Real(string id, Transform holder, Vector3 at, float yaw)
        {
            var b = ModelLibrary.BoundsOf(id);
            var t = new GameObject(id).transform;
            t.SetParent(holder, false);
            t.localPosition = at;
            t.localRotation = Quaternion.Euler(0f, yaw, 0f);
            if (ModelLibrary.Spawn(id, t) is { } m)
                m.transform.localPosition = new Vector3(-b.center.x, -b.min.y, -b.center.z);
        }

        private void Lamp(Transform holder, Vector3 door)
        {
            var go = new GameObject("DoorLamp");
            go.transform.SetParent(holder, true);
            go.transform.position = door + Vector3.up * 2.4f;
            var l = go.AddComponent<Light>();
            l.type = LightType.Point;
            l.color = new Color(1f, 0.72f, 0.42f);
            l.range = 9f;
            l.intensity = 0f;
            l.shadows = LightShadows.None;
            Lamps.Add(l);
        }

        /// <summary>Lamps glow from dusk to dawn.</summary>
        public void SetNight(float night)
        {
            foreach (var l in Lamps)
            {
                l.intensity = night * 1.6f;
                l.enabled = night > 0.02f;
            }
        }

        /// <summary>The user's Meshy fish stalls (one generated group, cut into three and turned to face +Z).</summary>
        public static readonly string[] StallModels = { "props/stall_red", "props/stall_grey", "props/stall_yellow" };

        // ------------------------------------------------------------------ small things built from shapes
        private void Shape(Transform holder, BuildingSpec spec)
        {
            var k = new MeshKit();
            var sheet = new MeshKit();   // the cloth parts: woven hessian instead of planks
            var wood = Col.Lin(0.42f, 0.32f, 0.22f);
            var dark = Col.Lin(0.34f, 0.27f, 0.19f);   // weathered grey-brown poles (near black read as a flat colour)
            var canvas = Col.Lin(0.66f, 0.6f, 0.48f);
            var red = Col.Lin(0.46f, 0.27f, 0.2f);    // a faded, weathered madder, not a fresh paint
            var green = Col.Lin(0.4f, 0.43f, 0.33f);
            var rng = new System.Random((int)(spec.Position.X * 13 + spec.Position.Y * 7));
            switch (spec.Kind)
            {
                case BuildingKind.Tent:
                case BuildingKind.MarketTent:
                {
                    float s = spec.Kind == BuildingKind.Tent ? 1f : 1.4f;
                    double pick = rng.NextDouble();
                    var c = pick < 0.45 ? canvas : pick < 0.75 ? green : red;
                    // a ridge tent: two sloping roof planes and gables
                    Vector3 P(float x, float y, float z) => new Vector3(x, y, z) * s;
                    // canvas sagging between the poles, creased (a flat quad read as one solid colour)
                    Cloth(sheet, P(-1.5f, 0, -2f), P(-1.5f, 0, 2f), P(0, 2f, 2f), P(0, 2f, -2f), 24, 10, 0.1f * s, c, rng.Next(), 0.75f * s);
                    Cloth(sheet, P(1.5f, 0, 2f), P(1.5f, 0, -2f), P(0, 2f, -2f), P(0, 2f, 2f), 24, 10, 0.1f * s, c * 0.95f, rng.Next(), 0.75f * s);
                    int a = sheet.Add(P(-1.5f, 0, -2f), Vector3.back, c * 0.8f); sheet.Add(P(0, 2f, -2f), Vector3.back, c * 0.8f); sheet.Add(P(1.5f, 0, -2f), Vector3.back, c * 0.8f);
                    sheet.Tri(a, a + 1, a + 2);
                    k.Tube(P(0, 0, 2.05f), P(0, 2.1f, 2.05f), 0.05f, 0.04f, 6, dark, dark, true);
                    k.Tube(P(0, 0, -2.05f), P(0, 2.1f, -2.05f), 0.05f, 0.04f, 6, dark, dark, true);
                    break;
                }
                case BuildingKind.Stall when ModelFit.Place(StallModels[(int)(((uint)rng.Next()) % StallModels.Length)], holder, 3.1f,
                                                            Quaternion.identity, ModelFit.Anchor.Bottom, "StallModel") != null:
                    // the user's Meshy fish stalls (red with nets and floats, grey "Fersk fisk", yellow with barrels): a little
                    // shed with a sloping counter of fish on ice in front, the counter towards the street (+Z)
                    Solids.Add((holder.position, 1.2f));
                    return;
                case BuildingKind.Stall:
                    k.Box(new Vector3(0, 0.45f, 0), new Vector3(2.4f, 0.9f, 1f), Quaternion.identity, wood);
                    foreach (float x in new[] { -1.1f, 1.1f })
                        foreach (float z in new[] { -0.45f, 0.45f })
                            k.Tube(new Vector3(x, 0, z), new Vector3(x, 2.2f, z), 0.04f, 0.04f, 6, dark, dark, true);
                    Cloth(sheet, new Vector3(-1.4f, 2.1f, -0.8f), new Vector3(-1.4f, 2.3f, 0.8f), new Vector3(1.4f, 2.3f, 0.8f), new Vector3(1.4f, 2.1f, -0.8f), 28, 8, 0.07f,
                        rng.NextDouble() < 0.5 ? red : green, rng.Next(), 0.4f, canvas);   // an awning of sewn stripes
                    for (int i = 0; i < 6; i++)
                        k.Blob(new Vector3(-0.9f + i * 0.36f, 0.98f, 0f), new Vector3(0.14f, 0.09f, 0.14f), i, 0.3f,
                            Col.Lin(0.55f + (float)rng.NextDouble() * 0.3f, 0.45f, 0.25f), Col.Lin(0.3f, 0.25f, 0.15f), true, 1);
                    break;
                case BuildingKind.Woodpile:
                    for (int row = 0; row < 4; row++)
                        for (int i = 0; i < 8 - row; i++)
                        {
                            float x = -1.2f + i * 0.3f + row * 0.15f, y = 0.14f + row * 0.26f;
                            k.Tube(new Vector3(x, y, -0.5f), new Vector3(x, y, 0.5f), 0.13f, 0.13f, 8, wood, wood, true);
                        }
                    break;
                case BuildingKind.Cart when ModelLibrary.Has("wooden_crate_02"):
                    // goods waiting for the carter (Poly Haven scans; the box-and-disc cart was too crude and no free CC0 cart
                    // exists): crates stacked, a basket and a bucket beside them (wooden_barrels_01 scatters broken staves)
                    Real("wooden_crate_02", holder, new Vector3(-0.32f, 0f, 0f), -8f);
                    Real("wooden_crate_02", holder, new Vector3(0.36f, 0f, 0.12f), 6f);
                    Real("wooden_crate_02", holder, new Vector3(0.02f, 0.53f, 0.05f), 14f);
                    if (ModelLibrary.Has("wicker_basket_02"))
                        Real("wicker_basket_02", holder, new Vector3(1.05f, 0f, 0.3f), 40f);
                    if (ModelLibrary.Has("wooden_bucket_02"))
                        Real("wooden_bucket_02", holder, new Vector3(-1f, 0f, 0.35f), 0f);
                    Solids.Add((holder.position, 1.2f));
                    return;
                case BuildingKind.Cart:
                    k.Box(new Vector3(0, 0.75f, 0), new Vector3(1.4f, 0.12f, 2.4f), Quaternion.identity, wood);
                    k.Box(new Vector3(0.68f, 0.98f, 0), new Vector3(0.06f, 0.4f, 2.4f), Quaternion.identity, wood);
                    k.Box(new Vector3(-0.68f, 0.98f, 0), new Vector3(0.06f, 0.4f, 2.4f), Quaternion.identity, wood);
                    foreach (float x in new[] { -0.8f, 0.8f })
                        k.Tube(new Vector3(x, 0.5f, -0.02f), new Vector3(x, 0.5f, 0.02f), 0.5f, 0.5f, 14, dark, dark, true);
                    k.Tube(new Vector3(0, 0.7f, 1.2f), new Vector3(0, 0.45f, 3f), 0.05f, 0.04f, 6, wood, wood, true);
                    break;
                case BuildingKind.DryingRack:
                    foreach (float x in new[] { -1.4f, 1.4f })
                        k.Tube(new Vector3(x, 0, 0), new Vector3(x, 1.9f, 0), 0.06f, 0.05f, 6, dark, dark, true);
                    k.Tube(new Vector3(-1.5f, 1.8f, 0), new Vector3(1.5f, 1.8f, 0), 0.04f, 0.04f, 6, wood, wood, true);
                    // fishing nets thrown over the bar to dry, hanging down both sides (were five flat painted boards)
                    // three nets of different age and length, a gap between them, each sagging and folded
                    var nets = new[] { Col.Lin(0.46f, 0.42f, 0.33f), Col.Lin(0.36f, 0.38f, 0.32f), Col.Lin(0.52f, 0.46f, 0.36f) };
                    for (int n = 0; n < 3; n++)
                    {
                        float x0 = -1.25f + n * 0.85f, x1 = x0 + 0.72f, low = 0.75f + 0.25f * ((n * 7) % 3);
                        Cloth(sheet, new Vector3(x0, low, 0.16f), new Vector3(x1, low + 0.06f, 0.16f), new Vector3(x1, 1.82f, 0.02f), new Vector3(x0, 1.82f, 0.02f),
                              8, 8, 0.05f, nets[n], rng.Next(), 0.24f);
                        Cloth(sheet, new Vector3(x1, low + 0.3f, -0.14f), new Vector3(x0, low + 0.25f, -0.14f), new Vector3(x0, 1.82f, -0.02f), new Vector3(x1, 1.82f, -0.02f),
                              8, 8, 0.04f, nets[n] * 0.9f, rng.Next(), 0.24f);
                    }
                    break;
                case BuildingKind.Bench when ModelLibrary.Has("painted_wooden_bench"):
                    Real("painted_wooden_bench", holder, Vector3.zero, 0f);
                    Solids.Add((holder.position, 0.5f));
                    return;
                case BuildingKind.Bench:
                    k.Box(new Vector3(0, 0.45f, 0), new Vector3(1.6f, 0.06f, 0.4f), Quaternion.identity, wood);
                    foreach (float x in new[] { -0.7f, 0.7f })
                        k.Box(new Vector3(x, 0.22f, 0), new Vector3(0.08f, 0.45f, 0.35f), Quaternion.identity, dark);
                    break;
                case BuildingKind.Crates when ModelLibrary.Has("wooden_crate_02"):
                    // Poly Haven's scanned crates, two on the ground and one on top
                    Real("wooden_crate_02", holder, new Vector3(-0.62f, 0f, 0f), 4f);
                    Real("wooden_crate_02", holder, new Vector3(0.62f, 0f, 0.05f), -6f);
                    Real("wooden_crate_02", holder, new Vector3(0f, 0.53f, 0f), 12f);
                    Solids.Add((holder.position, 1f));
                    return;
                case BuildingKind.Crates:
                    for (int i = 0; i < 3; i++)
                        k.Box(new Vector3(i * 0.7f - 0.7f, 0.3f + (i == 1 ? 0.6f : 0f), 0), new Vector3(0.6f, 0.6f, 0.6f), Quaternion.Euler(0, i * 17, 0), wood);
                    break;
                case BuildingKind.Haystack:
                    k.Blob(new Vector3(0, 1f, 0), new Vector3(1.6f, 1.3f, 1.6f), 5, 0.25f, Col.Lin(0.75f, 0.62f, 0.32f), Col.Lin(0.45f, 0.36f, 0.18f), true, 2);
                    break;
                case BuildingKind.Lamp when ModelFit.Place("props/street_lamp", holder, 3f, Quaternion.identity, ModelFit.Anchor.Bottom, "StreetLamp") is { } lampModel:
                {
                    // the user's Meshy lantern on its wooden post (3 m): the light hangs in the lantern, on the arm's side
                    var b = new Bounds(holder.position, Vector3.zero);
                    foreach (var r in lampModel.GetComponentsInChildren<Renderer>())
                        b.Encapsulate(r.bounds);
                    var side = b.center - holder.position;
                    side.y = 0f;
                    Lamp(holder, holder.position + side * 2f + Vector3.up * (b.size.y - 0.6f - 2.4f));   // Lamp lifts it 2.4 m
                    Solids.Add((holder.position, 0.25f));
                    return;
                }
                case BuildingKind.Lamp:
                    k.Tube(Vector3.zero, new Vector3(0, 2.6f, 0), 0.06f, 0.05f, 6, dark, dark, true);
                    k.Box(new Vector3(0, 2.75f, 0), new Vector3(0.25f, 0.3f, 0.25f), Quaternion.identity, Col.Lin(0.9f, 0.75f, 0.4f));
                    Lamp(holder, holder.position + Vector3.up * 0.3f);
                    break;
                case BuildingKind.Signpost when ModelFit.Place("props/signpost", holder, 2.4f, Quaternion.identity, ModelFit.Anchor.Bottom, "Signpost") != null:
                    // the user's Meshy signpost: an old post with a little roof and three arrow boards
                    Solids.Add((holder.position, 0.25f));
                    return;
                case BuildingKind.Signpost:
                    k.Tube(Vector3.zero, new Vector3(0, 2.2f, 0), 0.06f, 0.05f, 6, dark, dark, true);
                    k.Box(new Vector3(0.35f, 1.9f, 0), new Vector3(0.8f, 0.22f, 0.05f), Quaternion.identity, wood);
                    break;
                case BuildingKind.Fence:
                    for (int i = 0; i < 6; i++)
                        k.Tube(new Vector3(i * 1.2f - 3f, 0, 0), new Vector3(i * 1.2f - 3f, 1.1f, 0), 0.05f, 0.05f, 6, dark, dark, true);
                    k.Box(new Vector3(0, 0.95f, 0), new Vector3(7f, 0.08f, 0.04f), Quaternion.identity, wood);
                    k.Box(new Vector3(0, 0.5f, 0), new Vector3(7f, 0.08f, 0.04f), Quaternion.identity, wood);
                    break;
                case BuildingKind.Boat:
                    k.Blob(new Vector3(0, 0.25f, 0), new Vector3(0.7f, 0.3f, 2.1f), 2, 0f, Col.Lin(0.85f, 0.85f, 0.82f), Col.Lin(0.2f, 0.18f, 0.15f), true, 2);
                    break;
                default:
                    return;   // villagers are placed by the people (Npcs)
            }
            Dress(holder, k, spec, false);
            if (sheet.Count > 0)
                Dress(holder, sheet, spec, true);
            if (spec.PadRadius > 2f)
                Solids.Add((holder.position, spec.PadRadius * 0.4f));
            else if (spec.Kind is BuildingKind.Lamp or BuildingKind.Signpost)
                Solids.Add((holder.position, 0.25f));   // the angler walked into the posts (the camera ended inside one)
        }

        private void Dress(Transform holder, MeshKit k, BuildingSpec spec, bool cloth)
        {
            var go = new GameObject(cloth ? "Cloth" : "Shape");
            go.transform.SetParent(holder, false);
            go.AddComponent<MeshFilter>().sharedMesh = k.ToMesh(spec.Kind.ToString());
            // every prop in a photographed set (the user: no models of one flat colour): canvas for the tents, straw for
            // the haystack, bark for the woodpile, weathered planks for the rest; their colours from the mesh, the grain
            // from the photo
            var mr = go.AddComponent<MeshRenderer>();
            string set = cloth ? "hessian_230" : spec.Kind switch
            {
                BuildingKind.Haystack => "reed_roof_04",
                BuildingKind.Woodpile => "pine_bark",
                _ => "weathered_brown_planks",
            };
            var weathered = Photos.Weathered(set, Color.white, cloth ? 0.95f : 0.88f, scale: cloth ? 1.6f : 1f, weathering: cloth ? 1f : 0.5f,
                                moss: cloth ? 0.08f : 0.25f, twoSided: true, normal: cloth ? 2f : 1.3f, vertexColour: true, grain: 1f)
                            ?? Photos.Weathered("weathered_brown_planks", Color.white, 0.88f, weathering: 0.35f, moss: 0.25f, twoSided: true, vertexColour: true);
            mr.sharedMaterial = weathered ?? _lit;
            if (weathered != null)
            {
                var block = new MaterialPropertyBlock();
                block.SetFloat("_BaseY", holder.position.y);
                mr.SetPropertyBlock(block);
            }
        }
    }
}

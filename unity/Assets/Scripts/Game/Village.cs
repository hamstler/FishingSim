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
            [BuildingKind.Smokehouse] = new(System.IO.File.Exists(ModelLibrary.FileOf("buildings/wedzarnia_deski"))
                ? "buildings/wedzarnia_deski" : "buildings/wedzarnia", 4.2f, false, 0f),
            [BuildingKind.House] = new("buildings/dom_mur_pruski", 12f, false, 0f),
            [BuildingKind.Cabin] = new("buildings/chata_z_bali", 9f, false, 0f),
            [BuildingKind.RedHouse] = new("buildings/czerwony_dom_skandynawski", 11f, false, 0f),
            [BuildingKind.StoneHouse] = new("buildings/kamienny_dom_lupek", 10f, false, 0f),
            [BuildingKind.Barn] = new("buildings/stodola", 16f, false, -90f),
            [BuildingKind.Windmill] = new("buildings/wiatrak_kozlak", 14f, true, -90f),
            [BuildingKind.Boathouse] = new("buildings/szopa_na_lodzie", 10f, false, 0f),
            [BuildingKind.Well] = new("buildings/studnia_z_daszkiem", 3.2f, true, 0f),
        };

        static Village()
        {
            if (System.Environment.GetEnvironmentVariable("FISHSIM_OLD_VILLAGE")=="1") return;
            foreach (var kind in Meshy.Keys.ToArray())
            {
                var old=Meshy[kind];
                if (kind==BuildingKind.Smokehouse) continue;
                string id=old.Id+"_deski";
                if (System.IO.File.Exists(ModelLibrary.FileOf(id)) && System.IO.File.Exists(ModelLibrary.FileOf(LodId(id))))
                    Meshy[kind]=new Look(id,old.Size,old.ByHeight,0f,old.Sign);
            }
        }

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
            lake.Specs.Where(s => Meshy.ContainsKey(s.Kind)).Select(s => Meshy[s.Kind].Id).Distinct()
                .SelectMany(id => new[] { id, LodId(id) });

        /// <summary>The building's far copy: the earlier collapsed model (20-60 k triangles, 1K pictures; assets/unity_lite).</summary>
        private static string LodId(string id) => "buildings_lod/" + id.Substring(id.IndexOf('/') + 1);

        /// <summary>Screen height share below which a building is drawn from its far copy (about 35 m for a house).</summary>
        private const float FullDetailScreen = 0.3f;
        internal const float TimberDetail = .105f;

        /// <summary>
        /// A LODGroup with the far copy: the full Meshy buildings (0.45-1 M triangles each, every one casting into each
        /// shadow cascade) made the land view of a village 2-3 times as slow to draw as the lake.
        /// </summary>
        private static void AddFarCopy(GameObject model, string id)
        {
            var full = model.GetComponentsInChildren<Renderer>();
            if (full.Length == 0 || ModelLibrary.Spawn(LodId(id), model.transform) is not { } far)
                return;
            // the two copies come from the same scan: the far one's box laid on the full one's (each centred in its own)
            var bf = ModelLibrary.BoundsOf(id);
            var bl = ModelLibrary.BoundsOf(LodId(id));
            float s = bl.size.y > 1e-4f ? bf.size.y / bl.size.y : 1f;
            far.transform.localRotation = Quaternion.identity;
            far.transform.localScale = Vector3.one * s;
            far.transform.localPosition = bf.center - bl.center * s;
            var group = model.AddComponent<LODGroup>();
            group.SetLODs(new[] { new LOD(id.EndsWith("_deski", System.StringComparison.Ordinal) ? TimberDetail : FullDetailScreen, full), new LOD(0.002f, far.GetComponentsInChildren<Renderer>()) });
            group.RecalculateBounds();
        }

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

        // A single finish for the close scan and its distant proxy. Keep the source
        // colour and use the same DXT5nm decoding as the other imported FS materials.
        private static readonly Dictionary<Material, Material> Finishes = new();
        private static Material Surface(Material source)
        {
            if (Finishes.TryGetValue(source,out var found)) return found;
            Texture? Picture(params string[] slots)
            {
                foreach (string key in slots)
                    if (source.HasProperty(key) && source.GetTexture(key) is { } t) return t;
                return null;
            }
            if (Picture("baseColorTexture","_BaseColorMap","_BaseMap","_MainTex") is not Texture2D colour)
                return source;
            var normal = Picture("normalTexture","_NormalMap","_BumpMap");
            var shader = Shader.Find("FS/LitTex");
            if (shader == null) return source;
            var mat = new Material(shader) { name = source.name + " | village" };
            mat.SetTexture("_MainTex",colour);
            mat.SetColor("_Color",new Color(1.03f,1.02f,1f));
            if (normal != null) mat.SetTexture("_BumpMap",normal);
            mat.SetFloat("_BumpScale",normal != null ? .32f : 0f);
            mat.SetFloat("_Glossiness",.23f);
            mat.SetFloat("_Cull",0f);
            mat.SetFloat("_Cutoff",0f);
            return Finishes[source]=HdLook.Ready(mat);
        }

        private static Material Boards(Material source)
        {
            // UVs in metres: separate board strips and a continuous roof.
            var wood = "weathered_brown_planks";
            Material? surface = source.name.Replace(" (Instance)","") switch
            {
                "Red" => Photos.Weathered(wood,new Color(1.34f,.45f,.34f),.84f,false,weathering:.38f,moss:.02f,normal:.51f,surface:2),
                "Green" => Photos.Weathered(wood,new Color(.51f,.94f,.7f),.81f,false,weathering:.4f,moss:.02f,normal:.5f,surface:2),
                "Blue" => Photos.Weathered(wood,new Color(.47f,.84f,1.12f),.81f,false,weathering:.4f,moss:.02f,normal:.5f,surface:2),
                "Distance" => Photos.Weathered(wood,Color.white,.84f,false,weathering:.25f,moss:0f,normal:.1f,vertexColour:true,grain:.25f),
                "Oak" => Photos.Weathered(wood,new Color(.72f,.66f,.59f),.84f,false,weathering:.58f,moss:.02f,normal:.62f,surface:2),
                "Cedar" => Photos.Weathered(wood,new Color(1.08f,1.04f,.93f),.8f,false,weathering:.52f,moss:.04f,normal:.61f,surface:2),
                "Honey" => Photos.Weathered(wood,new Color(1.23f,1.13f,.95f),.79f,false,weathering:.4f,moss:.02f,normal:.61f,surface:2),
                "Plaster" => Photos.Weathered("medieval_wall_01",new Color(.89f,.92f,.97f),.92f,true,1.24f,.68f,.08f,normal:.55f,surface:3),
                "Lime" => Photos.Weathered("white_planks_clean",new Color(.92f,.86f,.73f),.84f,false,weathering:.58f,moss:.03f,normal:.37f,surface:3),
                "Stone" => Photos.Weathered("stone_wall",new Color(.78f,.8f,.82f),.9f,true,.72f,.7f,.28f,normal:.68f,surface:3),
                "Slate" => Photos.Weathered("roof_slates_02",new Color(.64f,.69f,.73f),.8f,false,1f,.56f,.2f,normal:.66f,surface:3),
                _ => null
            };
            return surface ?? source;
        }

        internal static Material SmokeSource(Material finish)
        {
            foreach(var pair in Finishes) if(pair.Value==finish) return pair.Key;
            return finish;
        }

        private static void Finish(GameObject model, bool joinery)
        {
            foreach (var renderer in model.GetComponentsInChildren<Renderer>(true))
            {
                var slots=renderer.sharedMaterials;
                for (int i=0;i<slots.Length;i++)
                {
                    if (slots[i]==null) continue;
                    slots[i]=joinery ? Boards(slots[i]) : Surface(slots[i]);
                }
                renderer.sharedMaterials=slots;
            }
        }

        private void Model(Transform holder, Look look, BuildingSpec spec)
        {
            var (w, d, k) = Fit(look);
            if (Place(holder, look, k) is not { } model)
                return;
            AddFarCopy(model, look.Id);
            Finish(model,look.Id.EndsWith("_deski",System.StringComparison.Ordinal));
            if (look.Id.EndsWith("_deski",System.StringComparison.Ordinal))
                Merchandise(holder,model.transform,spec.Kind);
            // walls and floors measured from the model itself; the old circle only when its meshes cannot be read
            if (Walkmap.For(look.Id, k, probe => Place(probe, look, k)) is { } grid)
                Walk.Add(holder, grid);
            else
                Solids.Add((holder.position, Mathf.Min(w, d) * k * 0.43f));
        }

        // Counter coordinates in the same metre frame as village_build.py.
        // Keep displays outside both building LODs and the walkable mesh.
        private static void Merchandise(Transform holder, Transform model, BuildingKind kind)
        {
            float front=kind switch
            {
                BuildingKind.Tackle or BuildingKind.General => 2f,
                BuildingKind.Bait => 1.75f,
                BuildingKind.Market => 2.55f,
                BuildingKind.FishBuyer => 2.35f,
                _ => 0f
            };
            if (front==0f) return;
            var stand=new GameObject("Merchandise").transform;
            stand.SetParent(holder,false);
            stand.localPosition=model.localPosition;
            stand.localRotation=model.localRotation;
            stand.localScale=model.localScale;
            void Show(string id,float length,float x,float y,float z,float roll=0)
            {
                var item=ModelFit.Place(id,stand,length,Quaternion.Euler(0,0,roll),ModelFit.Anchor.Bottom);
                if (item!=null) item.localPosition=new Vector3(x,y,z);
            }
            if (kind is BuildingKind.Tackle or BuildingKind.General)
            {
                // Reuse the factory rods and reels already resident for the anglers.
                var rack=new MeshKit();
                var oak=Col.Lin(.42f,.27f,.15f);
                var brass=Col.Lin(.79f,.56f,.27f);
                foreach(int side in new[]{-1,1})
                {
                    // Pale slats behind the dark graphite tips, clear of the counter goods.
                    for(int slat=0;slat<6;slat++)
                    {
                        var ash=Col.Lin(.80f,.715f,.56f)*(1f-(slat%3)*.035f);
                        rack.Box(new Vector3(side*2.34f,1.56f+slat*.207f,front-.24f),
                            new Vector3(2.84f,.204f,.043f),Quaternion.identity,ash);
                    }
                    foreach(float x in new[]{1.14f,3.54f})
                        rack.Box(new Vector3(side*x,2.66f,front),new Vector3(.076f,.068f,.50f),Quaternion.identity,oak);
                    foreach(float h in new[]{1.44f,2.71f})
                        rack.Box(new Vector3(side*2.34f,h,front-.24f),new Vector3(2.90f,.063f,.084f),Quaternion.identity,oak);
                    foreach(float x in new[]{1.14f,3.54f})
                    {
                        rack.Box(new Vector3(side*x,1.94f,front+.23f),new Vector3(.087f,1.53f,.087f),Quaternion.identity,oak);
                        rack.Box(new Vector3(side*x,1.21f,front+.18f),new Vector3(.21f,.047f,.32f),Quaternion.identity,oak);
                        for(int j=0;j<3;j++)
                            rack.Box(new Vector3(side*x,1.65f+j*.43f,front+.31f),new Vector3(.041f,.036f,.19f),Quaternion.identity,brass);
                    }
                }
                var support=new GameObject("Rod stands");
                support.transform.SetParent(stand,false);
                support.AddComponent<MeshFilter>().sharedMesh=rack.ToMesh("Rod stands");
                support.AddComponent<MeshRenderer>().sharedMaterial=
                    Photos.Weathered("weathered_brown_planks",Color.white,.81f,true,weathering:.28f,
                        moss:0f,normal:.36f,vertexColour:true,grain:.72f) ?? Materials.Lit(.22f,.13f);
                var rods=new[]{"esox","wierzba","picker_plus","raiden","skerry","klen"};
                for(int j=0;j<rods.Length;j++)
                {
                    int side=j<3 ? -1 : 1;
                    Show("factory/rod_"+rods[j]+"_270",2.70f,side*2.34f,1.67f+j%3*.43f,front+.33f,side*90f);
                }
                Show("factory/reel_r001_hokuto_szczyt_c2500s",.20f,-2.5f,1.374f,front);
                Show("factory/reel_r009_fjordline_pstrag_c2000s",.21f,2.5f,1.374f,front);
                Show("props/tackle_box",.47f,-1.5f,1.374f,front);
                Show("props/groundbait_bucket",.36f,1.5f,1.374f,front);
            }
            else if (kind==BuildingKind.Bait)
            {
                for(int j=-2;j<=2;j++)
                {
                    if (j==0) continue;
                    Show("props/groundbait_bucket",.34f,j,1.374f,front);
                    Show("props/worm_tin",.15f,j+.27f,1.374f,front);
                }
            }
            else
            {
                for(int j=-2;j<=2;j++)
                    if (j!=0) Show("props/fish_crate_ice",.72f,j+(kind==BuildingKind.FishBuyer?.5f:0f),1.374f,front);
            }
            if (stand.childCount>0) Dressing.Visible(stand,26f);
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
            HdLook.Lamp(l);
            Lamps.Add(l);
        }

        /// <summary>Lamps glow from dusk to dawn.</summary>
        public void SetNight(float night)
        {
            foreach (var l in Lamps)
            {
                l.intensity = HdLook.Lumen(night * 1.6f);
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
                case BuildingKind.Woodpile or BuildingKind.Cart or BuildingKind.DryingRack or BuildingKind.Fence
                     or BuildingKind.Haystack or BuildingKind.Boat:
                    // left out (the user): built from simple shapes or stood in for by mismatched free scans, their
                    // textures did not fit the Meshy village; the places stay empty until there are proper models
                    return;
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
